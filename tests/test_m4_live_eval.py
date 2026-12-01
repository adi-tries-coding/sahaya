import json
from pathlib import Path

from app.db.session import dispose_engine, dispose_engine_sync
from app.services.language import IndicXlitProvider, LanguagePipeline

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evaluation" / "datasets" / "indic_live_m4.json"


def test_m4_live_dataset_covers_required_groups():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    groups = {row["group"] for row in data["conversations"]}
    assert {
        "english",
        "hi_native",
        "hi_roman",
        "kn_native",
        "kn_roman",
        "code_mix",
        "multi_turn",
    } <= groups
    assert data["version"].startswith("m4")
    assert "evaluation/baseline/" in data["do_not_overwrite"]
    assert "evaluation/results/m3_2026-10-21.md" in data["do_not_overwrite"]
    for dim in data["rubric"]["dimensions"]:
        assert dim["id"]
    human_blank_ok = all("turns" in row and row["turns"] for row in data["conversations"])
    assert human_blank_ok


def test_indicxlit_engine_is_not_loaded_in_tests():
    provider = IndicXlitProvider()
    assert provider._load() is None
    assert provider._engine is None


def test_original_text_survives_current_pipeline():
    text = "Mujhe bahut pareshan ho raha hai college ki wajah se"
    hub = LanguagePipeline().to_english_hub(text)
    assert hub.original_text == text
    assert hub.xlit_path in {"lexicon", "unchanged", "disabled", "skipped_english"}


def test_dispose_engine_helpers_exist():
    assert callable(dispose_engine)
    assert callable(dispose_engine_sync)
