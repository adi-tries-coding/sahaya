"""Download local neural TTS voices. Chat runtime never calls this."""

from __future__ import annotations

import zipfile
from pathlib import Path
from urllib.request import urlopen

from huggingface_hub import hf_hub_download, snapshot_download

ROOT = Path(__file__).resolve().parents[1]
TTS = ROOT / "backend" / "data" / "tts"
PIPER_ZIP = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip"

PIPER_FILES = [
    (
        "rhasspy/piper-voices",
        "en/en_US/lessac/medium/en_US-lessac-medium.onnx",
        "en_US-lessac-medium",
    ),
    (
        "rhasspy/piper-voices",
        "hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium.onnx",
        "hi_IN-priyamvada-medium",
    ),
    (
        "rhasspy/piper-voices",
        "ml/ml_IN/meera/medium/ml_IN-meera-medium.onnx",
        "ml_IN-meera-medium",
    ),
    (
        "rhasspy/piper-voices",
        "te/te_IN/padmavathi/medium/te_IN-padmavathi-medium.onnx",
        "te_IN-padmavathi-medium",
    ),
    (
        "Jeyaram-K/piper-tamil-voices",
        "ta_IN-ValluvarNeural-medium/ta_IN-ValluvarNeural-medium.onnx",
        "ta_IN-ValluvarNeural-medium",
    ),
]


def _copy_voice(repo: str, remote: str, stem: str) -> None:
    TTS.mkdir(parents=True, exist_ok=True)
    for name in (remote, remote + ".json"):
        print("download", repo, name, flush=True)
        src = hf_hub_download(repo_id=repo, filename=name, local_dir=str(TTS / "_hf"))
        dest = TTS / Path(stem + (".onnx.json" if name.endswith(".json") else ".onnx"))
        dest.write_bytes(Path(src).read_bytes())
        print("ok", dest.name, dest.stat().st_size, flush=True)


def _piper_engine() -> None:
    dest = TTS / "piper"
    exe = dest / "piper.exe"
    if exe.exists():
        print("piper.exe already present", flush=True)
        return
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = TTS / "piper_windows_amd64.zip"
    print("download piper windows binary", flush=True)
    with urlopen(PIPER_ZIP, timeout=120) as response, zip_path.open("wb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(dest)
    zip_path.unlink(missing_ok=True)
    nested = dest / "piper" / "piper.exe"
    if not exe.exists() and nested.exists():
        for item in (dest / "piper").iterdir():
            target = dest / item.name
            if not target.exists():
                item.replace(target)
    if not exe.exists():
        raise SystemExit("piper.exe missing after unzip")
    print("ok piper.exe", flush=True)


def _kannada() -> None:
    folder = TTS / "mms" / "kan"
    if (folder / "config.json").exists():
        print("kannada MMS already present", flush=True)
        return
    print("download facebook/mms-tts-kan", flush=True)
    snapshot_download(
        repo_id="facebook/mms-tts-kan",
        local_dir=str(folder),
        ignore_patterns=["*.onnx", "*openvino*", "*onnx*"],
    )
    if not (folder / "config.json").exists():
        raise SystemExit("Kannada MMS config.json missing")
    print("ok mms-tts-kan", flush=True)


def main() -> None:
    TTS.mkdir(parents=True, exist_ok=True)
    for repo, remote, stem in PIPER_FILES:
        _copy_voice(repo, remote, stem)
    _piper_engine()
    _kannada()
    print("Neural TTS files are on disk. Runtime still uses local_files_only=True.", flush=True)


if __name__ == "__main__":
    main()
