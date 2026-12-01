from pathlib import Path

import yaml

from backend.core.config import get_settings


def load_yaml(path: str | Path) -> dict:
    with Path(path).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_crisis_resources() -> dict:
    return load_yaml(get_settings().crisis_resources_path)


def load_sources() -> dict:
    return load_yaml(get_settings().sources_path)


def load_safety_lexicon() -> dict:
    return load_yaml(get_settings().safety_lexicon_path)


def load_languages() -> dict:
    return load_yaml(get_settings().languages_path)
