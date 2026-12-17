"""word_times.py: every word of a voice recording with its start time, on your own computer.

    python word_times.py your-voice.wav              -> writes your-voice.words.json
    python word_times.py your-voice.mp3 -o words.json

The speech model is SenseVoice (int8, run by sherpa-onnx). It downloads once, on the first run,
into a cache folder (see --model-dir). After that nothing leaves your computer.

Output: [{"word": "Stop", "start": 0.0, "end": 0.42}, ...] with times in seconds from the start of the file.
Words come out lowercase without punctuation (fix spellings in the JSON if you like).
SenseVoice gives a start time per word. "end" is the next word's start, cut short when there is a pause
(see end_times below), so captions do not stay lit through silence.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

import numpy as np

MODEL_NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
MODEL_URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{MODEL_NAME}.tar.bz2"
MODEL_FILES = ("model.int8.onnx", "tokens.txt")
SR = 16000
CHUNK_MAX = 28.0          # SenseVoice is happiest with short clips: longer files are cut at the quietest point
CHUNK_MIN = 18.0


def default_cache() -> pathlib.Path:
    env = os.environ.get("CAPTIONS_KIT_CACHE")
    if env:
        return pathlib.Path(env)
    return pathlib.Path.home() / ".cache" / "captions-kit"


# ------------------------------------------------------------------ model download (first run only)
def ensure_model(cache: pathlib.Path) -> pathlib.Path:
    folder = cache / MODEL_NAME
    if all((folder / f).is_file() for f in MODEL_FILES):
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    print(f"First run: downloading the SenseVoice model (about 163 MB) into {folder}", file=sys.stderr)
    print(f"from {MODEL_URL}", file=sys.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        archive = pathlib.Path(tmp) / "model.tar.bz2"
        with urllib.request.urlopen(MODEL_URL) as r, open(archive, "wb") as out:
            total = int(r.headers.get("Content-Length") or 0)
            done, last = 0, -1
            while True:
                block = r.read(1 << 20)
                if not block:
                    break
                out.write(block)
                done += len(block)
                if total:
                    pct = done * 100 // total
                    if pct != last:
                        print(f"\r  {done / 1e6:6.1f} / {total / 1e6:.1f} MB  {pct:3d}%", end="", file=sys.stderr)
                        last = pct
        print("\n  unpacking...", file=sys.stderr)
        wanted = {f"{MODEL_NAME}/{f}": f for f in MODEL_FILES}
        with tarfile.open(archive, "r:bz2") as tar:
            for member in tar:
                if member.name in wanted and member.isfile():
                    src = tar.extractfile(member)
                    with open(folder / wanted[member.name], "wb") as out:
                        shutil.copyfileobj(src, out)
    missing = [f for f in MODEL_FILES if not (folder / f).is_file()]
    if missing:
        sys.exit(f"The model download did not contain {missing}. Delete {folder} and try again.")
    print("  model ready.", file=sys.stderr)
    return folder


# ------------------------------------------------------------------ audio
def load_audio(path: str) -> np.ndarray:
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg was not found. Install it and make sure `ffmpeg -version` works in this terminal.")
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        sys.exit(f"ffmpeg could not read {path}:\n{res.stderr.decode(errors='replace')}")
    return np.frombuffer(res.stdout, np.float32).copy()


def chunks(x: np.ndarray) -> list[tuple[int, int]]:
    """Cut long audio into pieces of at most CHUNK_MAX seconds, each cut at the quietest 30 ms in its window."""
    n, hop = len(x), int(0.03 * SR)
    out, a = [], 0
    while n - a > CHUNK_MAX * SR:
        lo, hi = a + int(CHUNK_MIN * SR), a + int(CHUNK_MAX * SR)
        frames = x[lo:hi][: (hi - lo) // hop * hop].reshape(-1, hop)
        quiet = int(np.argmin((frames ** 2).mean(axis=1)))
        cut = lo + quiet * hop + hop // 2
        out.append((a, cut))
        a = cut
    out.append((a, n))
    return out


# ------------------------------------------------------------------ recognition
def recognizer(model_dir: pathlib.Path, language: str, threads: int):
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(model_dir / "model.int8.onnx"),
        tokens=str(model_dir / "tokens.txt"),
        language=language,
        use_itn=False,         # plain words: with ITN on, SenseVoice adds punctuation but its word pieces stop lining up
        num_threads=threads,
    )


def tokens_to_words(tokens, stamps, offset: float) -> list[list]:
    """SenseVoice returns word pieces; a piece that starts with a space (or is only a space) starts a new word."""
    words: list[list] = []
    new = True
    for tk, t in zip(tokens, stamps):
        if tk.startswith("\u2581") or tk.startswith(" "):
            new = True
        tk = tk.strip("\u2581 ")
        if not tk:
            continue
        if new or not words:
            words.append([tk, round(float(t) + offset, 3)])
        else:
            words[-1][0] += tk
        new = False
    for w in words:                       # the model writes lowercase: at least make "i", "i'm", "i'll" right
        if w[0] == "i" or w[0].startswith("i'"):
            w[0] = "I" + w[0][1:]
    return words


def end_times(words: list[list], duration: float) -> list[dict]:
    """End = next word's start, but never longer than the word could take to say (pauses stay dark)."""
    out = []
    for i, (w, s) in enumerate(words):
        nxt = words[i + 1][1] if i + 1 < len(words) else duration
        longest = 0.35 + 0.09 * len(w)
        out.append({"word": w, "start": round(s, 3), "end": round(min(nxt, s + longest, duration), 3)})
    return out


def word_times(path: str, model_dir: pathlib.Path | None = None, language: str = "auto", threads: int = 4) -> list[dict]:
    model_dir = model_dir or ensure_model(default_cache())
    x = load_audio(path)
    rec = recognizer(model_dir, language, threads)
    words: list[list] = []
    for a, b in chunks(x):
        st = rec.create_stream()
        st.accept_waveform(SR, x[a:b])
        rec.decode_stream(st)
        words += tokens_to_words(st.result.tokens, st.result.timestamps, a / SR)
    return end_times(words, len(x) / SR)


def main() -> None:
    ap = argparse.ArgumentParser(description="Every word of a voice recording with its start time (JSON), locally with SenseVoice.")
    ap.add_argument("input", help="voice recording: wav, mp3, m4a or anything ffmpeg can read")
    ap.add_argument("-o", "--output", help="JSON file to write (default: <input>.words.json next to the input)")
    ap.add_argument("--lang", default="auto", choices=["auto", "en", "zh", "ja", "ko", "yue"], help="spoken language (default: auto)")
    ap.add_argument("--threads", type=int, default=4, help="CPU threads (default: 4)")
    ap.add_argument("--model-dir", help="cache folder for the model (default: $CAPTIONS_KIT_CACHE or ~/.cache/captions-kit)")
    args = ap.parse_args()

    if not pathlib.Path(args.input).is_file():
        sys.exit(f"File not found: {args.input}")
    cache = pathlib.Path(args.model_dir) if args.model_dir else default_cache()
    model_dir = ensure_model(cache)              # the download is not counted in the time below

    t0 = time.perf_counter()
    words = word_times(args.input, model_dir, args.lang, args.threads)
    took = time.perf_counter() - t0

    out = pathlib.Path(args.output) if args.output else pathlib.Path(args.input).with_suffix(".words.json")
    lines = ",\n".join("  " + json.dumps(w, ensure_ascii=False) for w in words)
    out.write_text("[\n" + lines + "\n]\n", encoding="utf-8", newline="\n")
    print(f"{len(words)} words timed in {took:.2f} s, on this computer -> {out}")
    for w in words[:5]:
        print(f"  {w['start']:6.2f}  {w['word']}")
    if len(words) > 5:
        print(f"  ... last word at {words[-1]['start']:.2f} s")


if __name__ == "__main__":
    main()
