"""Download optional local adapters. Chat runtime never calls this.

- IndicXlit v1.0 as CTranslate2 (official fairseq package does not install on Python 3.13)
- BGE-M3 weights for optional EMBEDDING_PROVIDER=bge (measured RAG tables stay hash)
"""

from __future__ import annotations

from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
XLIT_DEST = ROOT / "backend" / "data" / "xlit"
EMB_DEST = ROOT / "backend" / "data" / "emb" / "bge-m3"


def _xlit() -> None:
    XLIT_DEST.mkdir(parents=True, exist_ok=True)
    print("Downloading IndicXlit CTranslate2 conversion ->", XLIT_DEST, flush=True)
    snapshot_download(
        repo_id="Singla0009/all-indic-transliteration",
        local_dir=str(XLIT_DEST),
        allow_patterns=[
            "indicxlit_ct2_fp32/*",
            "indicxlit_indic_en_ct2_fp32/*",
            "README.md",
        ],
    )
    forward = XLIT_DEST / "indicxlit_ct2_fp32" / "model.bin"
    reverse = XLIT_DEST / "indicxlit_indic_en_ct2_fp32" / "model.bin"
    if not forward.exists() or not reverse.exists():
        raise SystemExit("IndicXlit CTranslate2 files missing after download")
    print("ok xlit", flush=True)


def _bge() -> None:
    EMB_DEST.mkdir(parents=True, exist_ok=True)
    print("Downloading BAAI/bge-m3 ->", EMB_DEST, flush=True)
    snapshot_download(
        repo_id="BAAI/bge-m3",
        local_dir=str(EMB_DEST),
        ignore_patterns=["*.onnx", "*openvino*", "*onnx*"],
    )
    if not (EMB_DEST / "config.json").exists():
        raise SystemExit("BGE-M3 config.json missing after download")
    print("ok bge-m3", flush=True)


def main() -> None:
    _xlit()
    _bge()
    print("Local adapters are on disk. Runtime still uses local_files_only=True.", flush=True)


if __name__ == "__main__":
    main()
