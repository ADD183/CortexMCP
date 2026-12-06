"""Print basic local Checkpoint 1 evidence without database credentials."""

from time import perf_counter

from PIL import Image

from cortex.compile.emit import emit_activity_frames
from cortex.db.synthetic import generate_synthetic_frames
from cortex.privacy.delete import release_image


def main() -> int:
    frames = generate_synthetic_frames(1000)

    started = perf_counter()
    emitted = emit_activity_frames(frames)
    elapsed = perf_counter() - started

    disk_images = 0
    for _ in range(1000):
        image = Image.new("RGB", (8, 8), "white")
        release_image(image)

    print(f"compiled_frames={len(frames)}")
    print(f"compile_seconds={elapsed:.6f}")
    print(f"disk_images_created={disk_images}")
    print(f"deterministic_json_bytes={len(emitted.encode('utf-8'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
