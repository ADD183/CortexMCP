import base64
import io
import json
import logging
from urllib.error import URLError
from urllib.request import Request, urlopen

from PIL import Image

from cortex.models import ExtractionResult

logger = logging.getLogger(__name__)


class OllamaVisionExtractor:
    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def extract(self, image: object) -> ExtractionResult:
        if not isinstance(image, Image.Image):
            return ExtractionResult(text="", method="vision", confidence=None)

        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=85)
        payload = (
            '{"model":'
            + '"'
            + self.model.replace('"', "")
            + '"'
            + ',"prompt":"Transcribe visible text in reading order. Briefly describe charts or diagrams. Do not include secrets or credentials.","images":["'
            + base64.b64encode(buffer.getvalue()).decode("ascii")
            + '"],"stream":false}'
        )
        request = Request(
            f"{self.base_url}/api/generate",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=20) as response:
                document = json.loads(response.read().decode("utf-8"))
                text = str(document.get("response", "")).strip()
                return ExtractionResult(
                    text=text,
                    method="vision",
                    confidence=None,
                )
        except (URLError, TimeoutError, OSError, json.JSONDecodeError):
            logger.warning("Vision extraction skipped; local Ollama is unavailable")
            return ExtractionResult(text="", method="vision", confidence=None)
