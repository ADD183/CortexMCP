from PIL import Image

from cortex.capture.deduplication import PerceptualDedupe


def test_perceptual_dedupe_rejects_identical_memory_images() -> None:
    dedupe = PerceptualDedupe()
    image = Image.new("RGB", (32, 32), "white")

    assert dedupe.is_duplicate(image) is False
    assert dedupe.is_duplicate(image.copy()) is True
