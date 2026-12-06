from PIL import Image

from cortex.extract.ocr import preprocess_for_ocr


def test_ocr_preprocessing_never_writes_a_file(tmp_path) -> None:
    image = Image.new("RGB", (800, 600), "white")

    prepared = preprocess_for_ocr(image)

    assert prepared.mode == "L"
    assert prepared.size == (1600, 1200)
    assert list(tmp_path.iterdir()) == []
