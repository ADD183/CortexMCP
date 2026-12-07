from PIL import Image

from cortex.extract.ocr import _format_words, preprocess_for_ocr


def test_ocr_preprocessing_never_writes_a_file(tmp_path) -> None:
    image = Image.new("RGB", (800, 600), "white")

    prepared = preprocess_for_ocr(image)

    assert prepared.mode == "L"
    assert prepared.size == (1600, 1200)
    assert list(tmp_path.iterdir()) == []


def test_layout_preserving_formatter_keeps_lines_and_word_confidences() -> None:
    text, confidences = _format_words(
        {
            "text": ["synthetic", "line", "second"],
            "conf": ["90", "30", "80"],
            "block_num": [1, 1, 1],
            "par_num": [1, 1, 1],
            "line_num": [1, 1, 2],
        },
        layout_preserving=True,
    )

    assert text == "synthetic line\nsecond"
    assert confidences == [("synthetic", 90.0), ("line", 30.0), ("second", 80.0)]
