from PIL import Image

from cortex.extract.routing import ExtractionRouter
from cortex.models import ExtractionResult


class StubExtractor:
    def __init__(self, result: ExtractionResult) -> None:
        self.result = result
        self.calls = 0

    def extract(self, _image: object) -> ExtractionResult:
        self.calls += 1
        return self.result


def test_router_prefers_ocr_for_dense_text() -> None:
    ocr = StubExtractor(ExtractionResult(text="A" * 100, method="ocr", confidence=0.9))
    vision = StubExtractor(ExtractionResult(text="visual description", method="vision"))
    image = Image.new("RGB", (200, 200), "white")

    result = ExtractionRouter(ocr, vision).extract(image)

    assert result.method == "ocr"
    assert ocr.calls == 1
    assert vision.calls == 0


def test_router_uses_vision_for_sparse_text() -> None:
    ocr = StubExtractor(ExtractionResult(text="small", method="ocr", confidence=0.2))
    vision = StubExtractor(ExtractionResult(text="chart description", method="vision"))

    result = ExtractionRouter(ocr, vision).extract(
        Image.new("RGB", (200, 200), "white")
    )

    assert result.method == "vision"
    assert vision.calls == 1
