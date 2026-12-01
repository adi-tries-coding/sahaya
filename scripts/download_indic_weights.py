"""Download IndicTrans2 distilled 200M checkpoints into backend/data/mt/.

Official AI4Bharat Hugging Face ids are MIT-licensed but gated. This script
uses ungated MIT mirrors and stores them under the canonical folder names.
Chat runtime never calls this; it loads with local_files_only=True.
"""

from __future__ import annotations

from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "backend" / "data" / "mt"
MODELS = (
    {
        "repo": "naklitechie/indictrans2-en-indic-dist-200M",
        "slug": "indictrans2-en-indic-dist-200M",
        "ignore": ["pytorch_model.bin"],
        "upstream": "ai4bharat/indictrans2-en-indic-dist-200M",
    },
    {
        "repo": "benfranklinms/indictrans2-indic-en-dist-200M",
        "slug": "indictrans2-indic-en-dist-200M",
        "ignore": None,
        "upstream": "ai4bharat/indictrans2-indic-en-dist-200M",
    },
)


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for item in MODELS:
        local_dir = DEST / item["slug"]
        print(f"Downloading {item['repo']} (MIT mirror of {item['upstream']}) -> {local_dir}", flush=True)
        kwargs = {
            "repo_id": item["repo"],
            "local_dir": str(local_dir),
        }
        if item["ignore"]:
            kwargs["ignore_patterns"] = item["ignore"]
        snapshot_download(**kwargs)
        config = local_dir / "config.json"
        if not config.exists():
            raise SystemExit(f"missing {config}")
        print(f"ok {item['slug']}", flush=True)
    print("IndicTrans2 distilled 200M is local.", flush=True)


if __name__ == "__main__":
    main()
