import logging
import math
import shutil
from collections import defaultdict
from collections.abc import Sequence

from PIL import Image, ImageEnhance, ImageOps

from cortex.models import ExtractionResult

logger = logging.getLogger(__name__)
PREPROCESS_VARIANTS = frozenset(
    {"baseline", "adaptive_threshold", "denoise", "sharpen"}
)
CropBox = tuple[float, float, float, float]


def _crop_image(image: Image.Image, crop_box: CropBox | None) -> Image.Image:
    if crop_box is None:
        return image.copy()
    left, top, right, bottom = crop_box
    if not (
        0 <= left < right <= 1
        and 0 <= top < bottom <= 1
    ):
        raise ValueError("OCR crop coordinates must be normalized and ordered")
    width, height = image.size
    bounds = (
        round(left * width),
        round(top * height),
        round(right * width),
        round(bottom * height),
    )
    if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
        raise ValueError("OCR crop must contain at least one pixel")
    return image.crop(bounds)


def preprocess_for_ocr(
    image: Image.Image,
    *,
    variant: str = "baseline",
    upscale_target_width: int = 1600,
    upscale_factor: float | None = None,
    crop_box: CropBox | None = None,
) -> Image.Image:
    if variant not in PREPROCESS_VARIANTS:
        raise ValueError(f"unknown OCR preprocessing variant: {variant}")
    if upscale_target_width < 1:
        raise ValueError("OCR target width must be positive")
    if upscale_factor is not None and (
        not math.isfinite(upscale_factor) or upscale_factor < 1
    ):
        raise ValueError("OCR upscale factor must be at least 1")

    cropped = _crop_image(image, crop_box)
    try:
        gray = ImageOps.grayscale(cropped)
    finally:
        cropped.close()

    width, height = gray.size
    if upscale_factor is not None:
        size = (
            max(1, round(width * upscale_factor)),
            max(1, round(height * upscale_factor)),
        )
        if size != gray.size:
            resized = gray.resize(size, resample=Image.Resampling.LANCZOS)
            gray.close()
            gray = resized
    elif width < upscale_target_width:
        scale = max(1, upscale_target_width // max(width, 1))
        if scale > 1:
            resized = gray.resize(
                (width * scale, height * scale),
                resample=Image.Resampling.LANCZOS,
            )
            gray.close()
            gray = resized

    if variant == "denoise":
        import cv2
        import numpy as np

        denoised = cv2.fastNlMeansDenoising(
            np.asarray(gray),
            None,
            h=10,
            templateWindowSize=7,
            searchWindowSize=21,
        )
        processed = Image.fromarray(denoised)
        gray.close()
        gray = processed

    contrasted = ImageEnhance.Contrast(gray).enhance(1.35)
    gray.close()
    if variant == "adaptive_threshold":
        import cv2
        import numpy as np

        array = np.asarray(contrasted)
        block_size = min(31, min(array.shape))
        if block_size % 2 == 0:
            block_size -= 1
        if block_size < 3:
            contrasted.close()
            raise ValueError("image is too small for adaptive OCR thresholding")
        thresholded = cv2.adaptiveThreshold(
            array,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size,
            11,
        )
        contrasted.close()
        return Image.fromarray(thresholded)
    if variant == "sharpen":
        sharpened = ImageEnhance.Sharpness(contrasted).enhance(1.5)
        contrasted.close()
        return sharpened
    return contrasted


def _format_words(
    data: dict[str, Sequence[object]],
    layout_preserving: bool,
) -> tuple[str, list[tuple[str, float]]]:
    words: list[str] = []
    confidences: list[tuple[str, float]] = []
    lines: dict[tuple[int, int, int], list[str]] = defaultdict(list)

    def item(data_key: str, index: int, default: int = 0) -> int:
        values = data.get(data_key, ())
        if index >= len(values):
            return default
        try:
            return int(values[index])
        except (TypeError, ValueError):
            return default

    raw_words = data.get("text", ())
    raw_confidences = data.get("conf", ())
    for index, raw_word in enumerate(raw_words):
        word = str(raw_word).strip()
        if not word:
            continue
        words.append(word)
        if layout_preserving:
            line_id = (
                item("block_num", index),
                item("par_num", index),
                item("line_num", index),
            )
            lines[line_id].append(word)
        if index < len(raw_confidences):
            try:
                confidence = float(raw_confidences[index])
            except (TypeError, ValueError):
                continue
            if confidence >= 0:
                confidences.append((word, confidence))

    if not layout_preserving:
        return " ".join(words), confidences
    return "\n".join(" ".join(line) for line in lines.values()), confidences


class TesseractExtractor:
    def __init__(
        self,
        tesseract_cmd: str = "",
        *,
        psm: int = 11,
        preprocess_variant: str = "baseline",
        upscale_target_width: int = 1600,
        upscale_factor: float | None = None,
        content_crop: bool = False,
        crop_top_fraction: float = 0.08,
        crop_bottom_fraction: float = 0.08,
        layout_preserving: bool = False,
        low_confidence_word_threshold: float = 40.0,
    ) -> None:
        if not 0 <= psm <= 13:
            raise ValueError("Tesseract PSM must be between 0 and 13")
        if preprocess_variant not in PREPROCESS_VARIANTS:
            raise ValueError(
                f"unknown OCR preprocessing variant: {preprocess_variant}"
            )
        if upscale_target_width < 1:
            raise ValueError("OCR target width must be positive")
        if upscale_factor is not None and (
            not math.isfinite(upscale_factor) or upscale_factor < 1
        ):
            raise ValueError("OCR upscale factor must be at least 1")
        if not 0 <= crop_top_fraction < 1 or not 0 <= crop_bottom_fraction < 1:
            raise ValueError("OCR crop fractions must be between 0 and 1")
        if crop_top_fraction + crop_bottom_fraction >= 1:
            raise ValueError("OCR top and bottom crop fractions leave no content")
        if not 0 <= low_confidence_word_threshold <= 100:
            raise ValueError("OCR word confidence threshold must be between 0 and 100")

        self.tesseract_cmd = tesseract_cmd
        self.psm = psm
        self.preprocess_variant = preprocess_variant
        self.upscale_target_width = upscale_target_width
        self.upscale_factor = upscale_factor
        self.content_crop = content_crop
        self.crop_top_fraction = crop_top_fraction
        self.crop_bottom_fraction = crop_bottom_fraction
        self.layout_preserving = layout_preserving
        self.low_confidence_word_threshold = low_confidence_word_threshold

    def _crop_box(self) -> CropBox | None:
        if not self.content_crop:
            return None
        return (
            0.0,
            self.crop_top_fraction,
            1.0,
            1.0 - self.crop_bottom_fraction,
        )

    def extract(self, image: object) -> ExtractionResult:
        if not isinstance(image, Image.Image):
            return ExtractionResult(
                text="",
                method="ocr",
                confidence=0.0,
                low_confidence_word_ratio=1.0,
                text_density=0.0,
            )

        import pytesseract

        command = self.tesseract_cmd or shutil.which("tesseract")
        if not command:
            logger.warning("OCR skipped; Tesseract executable is unavailable")
            return ExtractionResult(
                text="",
                method="ocr",
                confidence=0.0,
                low_confidence_word_ratio=1.0,
                text_density=0.0,
            )

        pytesseract.pytesseract.tesseract_cmd = command
        try:
            prepared = preprocess_for_ocr(
                image,
                variant=self.preprocess_variant,
                upscale_target_width=self.upscale_target_width,
                upscale_factor=self.upscale_factor,
                crop_box=self._crop_box(),
            )
            try:
                data = pytesseract.image_to_data(
                    prepared,
                    output_type=pytesseract.Output.DICT,
                    config=f"--psm {self.psm}",
                )
            finally:
                prepared.close()

            text, word_confidences = _format_words(data, self.layout_preserving)
            confidences = [confidence for _, confidence in word_confidences]
            average_confidence = (
                sum(confidences) / len(confidences) if confidences else 0.0
            )
            low_confidence_ratio = (
                sum(
                    confidence < self.low_confidence_word_threshold
                    for confidence in confidences
                )
                / len(confidences)
                if confidences
                else 1.0
            )
            megapixels = max((image.width * image.height) / 1_000_000, 0.000001)
            text_density = len(text.replace("\n", " ")) / megapixels
            return ExtractionResult(
                text=text,
                method="ocr",
                confidence=round(average_confidence / 100.0, 4),
                low_confidence_word_ratio=round(low_confidence_ratio, 4),
                text_density=round(text_density, 2),
            )
        except (OSError, RuntimeError, pytesseract.TesseractNotFoundError):
            logger.warning("OCR skipped after a Tesseract failure")
            return ExtractionResult(
                text="",
                method="ocr",
                confidence=0.0,
                low_confidence_word_ratio=1.0,
                text_density=0.0,
            )
