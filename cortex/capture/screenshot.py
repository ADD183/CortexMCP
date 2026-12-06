from typing import Protocol

from PIL import Image


class MemoryScreenshot(Protocol):
    def capture(self) -> Image.Image:
        """Capture one frame into memory and never write it to disk."""


class ActiveMonitorScreenshot:
    def capture(self) -> Image.Image:
        import mss

        with mss.mss() as server:
            monitor = server.monitors[1]
            pixels = server.grab(monitor)
            return Image.frombytes(
                "RGB",
                pixels.size,
                pixels.rgb,
                "raw",
                "RGB",
            )
