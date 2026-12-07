from PIL import Image

from cortex.models import ExtractionResult, Extractor


def looks_chart_like(image: Image.Image) -> bool:
    """Heuristic fallback: charts tend to contain sparse text but strong edges."""
    try:
        import cv2
        import numpy as np

        gray = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
        edges = cv2.Canny(gray, 100, 200)
        edge_ratio = float((edges > 0).sum()) / max(edges.size, 1)
        return edge_ratio > 0.12
    except (ImportError, ValueError):
        return False


class ExtractionRouter:
    def __init__(
        self,
        ocr: Extractor,
        vision: Extractor,
        sparse_character_threshold: int = 40,
        sparse_text_density_threshold: float = 50.0,
        mean_confidence_threshold: float = 0.50,
        low_confidence_word_ratio_threshold: float = 0.35,
    ) -> None:
        if sparse_character_threshold < 0:
            raise ValueError("sparse character threshold cannot be negative")
        if sparse_text_density_threshold < 0:
            raise ValueError("sparse text density threshold cannot be negative")
        if not 0 <= mean_confidence_threshold <= 1:
            raise ValueError("mean OCR confidence threshold must be between 0 and 1")
        if not 0 <= low_confidence_word_ratio_threshold <= 1:
            raise ValueError("low-confidence word ratio threshold must be between 0 and 1")
        self.ocr = ocr
        self.vision = vision
        self.sparse_character_threshold = sparse_character_threshold
        self.sparse_text_density_threshold = sparse_text_density_threshold
        self.mean_confidence_threshold = mean_confidence_threshold
        self.low_confidence_word_ratio_threshold = (
            low_confidence_word_ratio_threshold
        )

    def should_use_vision(
        self,
        ocr_result: ExtractionResult,
        *,
        chart_like: bool = False,
    ) -> bool:
        return should_route_to_vision(
            ocr_result,
            chart_like=chart_like,
            sparse_character_threshold=self.sparse_character_threshold,
            sparse_text_density_threshold=self.sparse_text_density_threshold,
            mean_confidence_threshold=self.mean_confidence_threshold,
            low_confidence_word_ratio_threshold=(
                self.low_confidence_word_ratio_threshold
            ),
        )

    def extract(self, image: object) -> ExtractionResult:
        if not isinstance(image, Image.Image):
            return ExtractionResult(text="", method="none", confidence=0.0)

        ocr_result = self.ocr.extract(image)
        if not self.should_use_vision(
            ocr_result,
            chart_like=looks_chart_like(image),
        ):
            return ocr_result
        return self.vision.extract(image)


def should_route_to_vision(
    ocr_result: ExtractionResult,
    *,
    chart_like: bool = False,
    sparse_character_threshold: int = 40,
    sparse_text_density_threshold: float = 50.0,
    mean_confidence_threshold: float = 0.50,
    low_confidence_word_ratio_threshold: float = 0.35,
) -> bool:
    """Route sparse or weak OCR to vision using measurable OCR signals.

    Density is recognized characters per megapixel. Defaults route when fewer
    than 40 characters or 50 characters/MP are found, mean confidence is below
    0.50, or at least 35% of recognized words score below 40/100.
    """
    text = ocr_result.text.strip()
    sparse_text = len(text) < sparse_character_threshold
    sparse_density = (
        ocr_result.text_density is not None
        and ocr_result.text_density < sparse_text_density_threshold
    )
    low_mean_confidence = (
        ocr_result.confidence is not None
        and ocr_result.confidence < mean_confidence_threshold
    )
    many_low_confidence_words = (
        ocr_result.low_confidence_word_ratio is not None
        and ocr_result.low_confidence_word_ratio
        >= low_confidence_word_ratio_threshold
    )
    return (
        chart_like
        or sparse_text
        or sparse_density
        or low_mean_confidence
        or many_low_confidence_words
    )
