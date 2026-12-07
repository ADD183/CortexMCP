import argparse
import re
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from PIL import Image

from cortex.config import get_settings
from cortex.extract.ocr import TesseractExtractor

IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff"}
PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class FixturePair:
    image_path: Path
    truth_path: Path


@dataclass(frozen=True)
class OCRVariant:
    name: str
    psm: int = 11
    preprocess_variant: str = "baseline"
    upscale_factor: float | None = None
    content_crop: bool = False
    layout_preserving: bool = False


@dataclass(frozen=True)
class OCRMetrics:
    character_error_rate: float
    word_error_rate: float
    mean_runtime_ms: float


def _unique_by_stem(
    paths: Sequence[Path],
    *,
    label: str,
) -> dict[str, Path]:
    result: dict[str, Path] = {}
    duplicates: list[str] = []
    for path in paths:
        key = path.stem.casefold()
        if key in result:
            duplicates.append(path.stem)
        else:
            result[key] = path
    if duplicates:
        raise ValueError(f"duplicate {label} basenames: {', '.join(sorted(duplicates))}")
    return result


def pair_eval_files(
    image_files: Sequence[Path],
    truth_files: Sequence[Path],
) -> list[FixturePair]:
    images = _unique_by_stem(image_files, label="image")
    truths = _unique_by_stem(truth_files, label="ground-truth")
    missing_truth = sorted(images.keys() - truths.keys())
    missing_images = sorted(truths.keys() - images.keys())
    if missing_truth or missing_images:
        details = []
        if missing_truth:
            details.append(
                "missing ground-truth .txt for: "
                + ", ".join(images[key].name for key in missing_truth)
            )
        if missing_images:
            details.append(
                "missing screenshot for: "
                + ", ".join(truths[key].name for key in missing_images)
            )
        raise ValueError("; ".join(details))
    if not images:
        raise ValueError("no OCR evaluation image/truth pairs were found")
    return [
        FixturePair(images[key], truths[key])
        for key in sorted(images)
    ]


def load_eval_pairs(images_dir: Path, truth_dir: Path) -> list[FixturePair]:
    if not images_dir.is_dir():
        raise FileNotFoundError(f"OCR screenshot directory not found: {images_dir}")
    if not truth_dir.is_dir():
        raise FileNotFoundError(f"OCR ground-truth directory not found: {truth_dir}")
    image_files = sorted(
        path
        for path in images_dir.iterdir()
        if path.is_file() and path.suffix.casefold() in IMAGE_SUFFIXES
    )
    truth_files = sorted(
        path
        for path in truth_dir.iterdir()
        if path.is_file() and path.suffix.casefold() == ".txt"
    )
    return pair_eval_files(image_files, truth_files)


def variants() -> tuple[OCRVariant, ...]:
    return (
        OCRVariant("baseline"),
        OCRVariant("content_crop", content_crop=True),
        OCRVariant("psm_3", psm=3),
        OCRVariant("psm_6", psm=6),
        OCRVariant("adaptive_threshold", preprocess_variant="adaptive_threshold"),
        OCRVariant("denoise", preprocess_variant="denoise"),
        OCRVariant("sharpen", preprocess_variant="sharpen"),
        OCRVariant("upscale_1x", upscale_factor=1.0),
        OCRVariant("upscale_1_5x", upscale_factor=1.5),
        OCRVariant("upscale_2x", upscale_factor=2.0),
        OCRVariant("layout_preserving", layout_preserving=True),
    )


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).casefold()


def edit_distance(left: Sequence[str], right: Sequence[str]) -> int:
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for left_index, left_item in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_item in enumerate(right, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[right_index] + 1,
                    previous[right_index - 1] + (left_item != right_item),
                )
            )
        previous = current
    return previous[-1]


def _measure_variant(
    variant: OCRVariant,
    pairs: Sequence[FixturePair],
    *,
    tesseract_cmd: str,
    crop_top_fraction: float,
    crop_bottom_fraction: float,
) -> OCRMetrics:
    extractor = TesseractExtractor(
        tesseract_cmd,
        psm=variant.psm,
        preprocess_variant=variant.preprocess_variant,
        upscale_target_width=1600,
        upscale_factor=variant.upscale_factor,
        content_crop=variant.content_crop,
        crop_top_fraction=crop_top_fraction,
        crop_bottom_fraction=crop_bottom_fraction,
        layout_preserving=variant.layout_preserving,
    )
    character_errors = 0
    character_count = 0
    word_errors = 0
    word_count = 0
    runtime_seconds = 0.0
    for pair in pairs:
        truth = pair.truth_path.read_text(encoding="utf-8")
        with Image.open(pair.image_path) as image:
            started = perf_counter()
            result = extractor.extract(image)
            runtime_seconds += perf_counter() - started
        normalized_truth = _normalize(truth)
        normalized_result = _normalize(result.text)
        character_errors += edit_distance(normalized_truth, normalized_result)
        character_count += len(normalized_truth)
        truth_words = normalized_truth.split()
        result_words = normalized_result.split()
        word_errors += edit_distance(truth_words, result_words)
        word_count += len(truth_words)

    return OCRMetrics(
        character_error_rate=character_errors / max(character_count, 1),
        word_error_rate=word_errors / max(word_count, 1),
        mean_runtime_ms=runtime_seconds * 1000 / len(pairs),
    )


def _parse_fraction(value: str) -> float:
    try:
        fraction = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("crop fractions must be numbers") from exc
    if not 0 <= fraction < 1:
        raise argparse.ArgumentTypeError("crop fractions must be in [0, 1)")
    return fraction


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Measure local Tesseract OCR variants against labelled fixtures."
    )
    parser.add_argument(
        "--images-dir",
        type=Path,
        default=PROJECT_ROOT / "tests" / "ocr_eval" / "images",
    )
    parser.add_argument(
        "--truth-dir",
        type=Path,
        default=PROJECT_ROOT / "tests" / "ocr_eval" / "truth",
    )
    parser.add_argument("--crop-top", type=_parse_fraction, default=0.08)
    parser.add_argument("--crop-bottom", type=_parse_fraction, default=0.08)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.crop_top + args.crop_bottom >= 1:
        print("FAIL: crop fractions leave no image content", file=sys.stderr)
        return 2
    try:
        pairs = load_eval_pairs(args.images_dir, args.truth_dir)
        settings = get_settings()
        tesseract_cmd = settings.tesseract_cmd or shutil.which("tesseract")
        if not tesseract_cmd:
            raise RuntimeError("Tesseract executable was not found")
        print(
            f"Paired {len(pairs)} screenshots with matching ground-truth files."
        )
        print(f"{'variant':<24} {'CER':>10} {'WER':>10} {'mean_ms/image':>16}")
        for variant in variants():
            metrics = _measure_variant(
                variant,
                pairs,
                tesseract_cmd=tesseract_cmd,
                crop_top_fraction=args.crop_top,
                crop_bottom_fraction=args.crop_bottom,
            )
            print(
                f"{variant.name:<24} "
                f"{metrics.character_error_rate * 100:9.2f}% "
                f"{metrics.word_error_rate * 100:9.2f}% "
                f"{metrics.mean_runtime_ms:16.1f}"
            )
        return 0
    except (FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
        print(f"FAIL: OCR evaluation unavailable: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
