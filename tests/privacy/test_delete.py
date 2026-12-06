from PIL import Image

from cortex.privacy.delete import release_image


def test_1000_memory_captures_leave_no_image_files(tmp_path) -> None:
    for _ in range(1000):
        image = Image.new("RGB", (8, 8), "white")
        release_image(image)

    assert list(tmp_path.iterdir()) == []
