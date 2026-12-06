from PIL import Image


def release_image(image: Image.Image) -> None:
    """Release an in-memory capture after extraction has completed."""
    image.close()
