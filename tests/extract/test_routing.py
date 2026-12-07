from cortex.extract.routing import should_route_to_vision
from cortex.models import ExtractionResult


def test_router_keeps_dense_high_confidence_text_on_ocr() -> None:
    result = ExtractionResult(
        text="synthetic documentation text " * 20,
        method="ocr",
        confidence=0.92,
        low_confidence_word_ratio=0.05,
        text_density=420.0,
    )

    assert should_route_to_vision(result) is False


def test_router_sends_sparse_low_density_text_to_vision() -> None:
    result = ExtractionResult(
        text="synthetic heading",
        method="ocr",
        confidence=0.88,
        low_confidence_word_ratio=0.0,
        text_density=12.0,
    )

    assert should_route_to_vision(result) is True


def test_router_catches_long_but_low_confidence_ocr_text() -> None:
    result = ExtractionResult(
        text="synthetic noisy OCR tokens " * 20,
        method="ocr",
        confidence=0.42,
        low_confidence_word_ratio=0.48,
        text_density=300.0,
    )

    assert should_route_to_vision(result) is True


def test_router_uses_low_confidence_word_ratio_even_with_good_mean() -> None:
    result = ExtractionResult(
        text="synthetic mixed-quality text " * 10,
        method="ocr",
        confidence=0.76,
        low_confidence_word_ratio=0.40,
        text_density=260.0,
    )

    assert should_route_to_vision(result) is True


def test_router_uses_chart_signal_without_screen_fixture() -> None:
    result = ExtractionResult(
        text="synthetic chart labels and values",
        method="ocr",
        confidence=0.91,
        low_confidence_word_ratio=0.0,
        text_density=120.0,
    )

    assert should_route_to_vision(result, chart_like=True) is True
