from pathlib import Path

import pytest

from scripts.eval_ocr import edit_distance, pair_eval_files, variants


def test_eval_pairs_images_and_truth_by_basename() -> None:
    pairs = pair_eval_files(
        [Path("images/02_code.png"), Path("images/01_docs.png")],
        [Path("truth/01_docs.txt"), Path("truth/02_code.txt")],
    )

    assert [(pair.image_path.stem, pair.truth_path.stem) for pair in pairs] == [
        ("01_docs", "01_docs"),
        ("02_code", "02_code"),
    ]


def test_eval_fails_clearly_for_missing_ground_truth() -> None:
    with pytest.raises(ValueError, match="missing ground-truth .txt for: 01_code.png"):
        pair_eval_files([Path("images/01_code.png")], [])


def test_eval_fails_clearly_for_truth_without_screenshot() -> None:
    with pytest.raises(ValueError, match="missing screenshot for: 01_docs.txt"):
        pair_eval_files([], [Path("truth/01_docs.txt")])


def test_edit_distance_handles_character_and_word_sequences() -> None:
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance(["one", "two"], ["one", "three"]) == 1


def test_variants_change_one_baseline_setting_at_a_time() -> None:
    named = {variant.name: variant for variant in variants()}

    assert named["baseline"].psm == 11
    assert named["content_crop"].content_crop
    assert named["psm_3"].psm == 3
    assert named["psm_6"].psm == 6
    assert named["adaptive_threshold"].preprocess_variant == "adaptive_threshold"
    assert named["denoise"].preprocess_variant == "denoise"
    assert named["sharpen"].preprocess_variant == "sharpen"
    assert named["upscale_1_5x"].upscale_factor == 1.5
    assert named["layout_preserving"].layout_preserving
