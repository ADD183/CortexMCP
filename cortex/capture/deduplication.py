from PIL import Image


def perceptual_hash(image: Image.Image) -> str:
    import imagehash

    return str(imagehash.phash(image.convert("RGB"), hash_size=16))


class PerceptualDedupe:
    def __init__(self) -> None:
        self._last_hash: str | None = None

    def is_duplicate(self, image: Image.Image) -> bool:
        image_hash = perceptual_hash(image)
        if image_hash == self._last_hash:
            return True
        self._last_hash = image_hash
        return False
