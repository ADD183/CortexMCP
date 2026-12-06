import logging
import shutil

from PIL import Image, ImageEnhance, ImageOps

from cortex.models import ExtractionResult

logger = logging.getLogger(__name__)


def preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """Upscale small text and improve contrast entirely in memory."""
    gray = ImageOps.grayscale(image)
    width, height = gray.size
    if width < 1600:
        scale = max(1, 1600 // max(width, 1))
        gray = gray.resize(
            (width * scale, height * scale),
            resample=Image.Resampling.LANCZOS,
        )
    return ImageEnhance.Contrast(gray).enhance(1.35)


class TesseractExtractor:
    def __init__(self, tesseract_cmd: str = "") -> None:
        self.tesseract_cmd = tesseract_cmd

    def extract(self, image: object) -> ExtractionResult:
        if not isinstance(image, Image.Image):
            return ExtractionResult(text="", method="ocr", confidence=0.0)

        import pytesseract

        command = self.tesseract_cmd or shutil.which("tesseract")
        if not command:
            logger.warning("OCR skipped; Tesseract executable is unavailable")
            return ExtractionResult(text="", method="ocr", confidence=0.0)

        pytesseract.pytesseract.tesseract_cmd = command
        try:
            prepared = preprocess_for_ocr(image)
            data = pytesseract.image_to_data(
                prepared,
                output_type=pytesseract.Output.DICT,
                config="--psm 11",
            )
            words = [
                str(word).strip() for word in data.get("text", []) if str(word).strip()
            ]
            confidences = [
                float(value)
                for value in data.get("conf", [])
                if str(value).strip() not in {"", "-1"}
            ]
            average_confidence = (
                sum(confidences) / len(confidences) if confidences else 0.0
            )
            return ExtractionResult(
                text=" ".join(words),
                method="ocr",
                confidence=round(average_confidence / 100.0, 4),
            )
        except (OSError, RuntimeError, pytesseract.TesseractNotFoundError):
            logger.warning("OCR skipped after a Tesseract failure")
            return ExtractionResult(text="", method="ocr", confidence=0.0)
