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
    ) -> None:
        self.ocr = ocr
        self.vision = vision
        self.sparse_character_threshold = sparse_character_threshold

    def extract(self, image: object) -> ExtractionResult:
        if not isinstance(image, Image.Image):
            return ExtractionResult(text="", method="none", confidence=0.0)

        ocr_result = self.ocr.extract(image)
        low_confidence_noise = (
            ocr_result.confidence is not None
            and ocr_result.confidence < 0.25
            and len(ocr_result.text.strip()) < 100
        )
        should_use_vision = (
            len(ocr_result.text.strip()) < self.sparse_character_threshold
            or looks_chart_like(image)
            or low_confidence_noise
        )
        if not should_use_vision:
            return ocr_result
        return self.vision.extract(image)
