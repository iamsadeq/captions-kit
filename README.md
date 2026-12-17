# captions kit

Word-by-word captions for your videos, made on your own computer.

- `word_times.py` listens to a voice recording with SenseVoice (a free speech model) and writes every word with its start time as JSON. It runs locally: no upload, no account, no watermark.
- `Captions.tsx` is a Remotion component that takes that JSON and lights up each word the moment it is said.

## Requirements

- Python 3.10 or newer
- ffmpeg (check with `ffmpeg -version`)
- Node.js 20.19 or newer (needed by Remotion 4)

Install the Python part once:

```
pip install -r requirements.txt
```

## Use it

1. `python word_times.py your-voice.wav` → every word with its start time (JSON)
2. Put that JSON into `Captions.tsx` in your Remotion project → word-by-word captions

### Step 1 in detail

```
python word_times.py your-voice.wav -o words.json
```

Any format ffmpeg reads works (wav, mp3, m4a, even a video file). Without `-o` it writes `your-voice.words.json` next to the input. The file looks like this:

```json
[
  {"word": "stop", "start": 0.18, "end": 0.6},
  {"word": "paying", "start": 0.6, "end": 0.9},
  ...
]
```

Times are in seconds from the start of the file. SenseVoice gives each word's start; `end` is the next word's start, cut short at pauses. Words come out lowercase and without punctuation, so fix any spelling you want in the JSON before step 2.

Options: `--lang en` (or `zh`, `ja`, `ko`, `yue`; default `auto`), `--threads 4`, `--model-dir <folder>`.

### Step 2 in detail

Copy `Captions.tsx` and your `words.json` into your Remotion project's `src` folder, then:

```tsx
import { Captions } from "./Captions";
import words from "./words.json";

// inside your composition, on top of your video and audio:
<Captions words={words} />
```

Style props (all optional): `fontSize`, `fontFamily`, `fontWeight`, `upcomingColor`, `spokenColor`, `activeColor`, `highlightColor`, `accentWords` + `accentColor`, `maxWords` (words per phrase), `pauseGap`, `bottom`, `width`, `uppercase`, `offset` (seconds, if your voice starts later in the video). Everything is driven by `useCurrentFrame()`, so the Studio, stills and renders match.

## Try the example

```
cd example
npm install
npx remotion studio
```

It shows the captions for the sample `example/src/words.json` (made with `word_times.py`). No audio is included: put your own voice file in `example/public/` and type its name into the `audio` prop in the Studio. To caption your own file, run step 1 with `-o example/src/words.json`.

## First run: model download

The first time you run `word_times.py`, it downloads the SenseVoice model (int8, about 163 MB as a download, 240 MB unpacked) from the official sherpa-onnx release:

https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2

It is kept in `~/.cache/captions-kit` (change it with `--model-dir` or the `CAPTIONS_KIT_CACHE` environment variable). After that, nothing leaves your computer.

Speed depends on your CPU. On a laptop plugged in, a 24 second voice track takes a few seconds; on battery power it can take much longer.

## Licences

- Our code (`word_times.py`, `Captions.tsx`, the example) is MIT. See `LICENSE`.
- The SenseVoice model is not covered by our licence. It comes under its own licence, the FunASR Model Open Source License: https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE (linked from the model card at https://huggingface.co/FunAudioLLM/SenseVoiceSmall). Read it before client work. Among other things it asks you to credit the source and keep the model name.
- sherpa-onnx, which runs the model, is Apache-2.0: https://github.com/k2-fsa/sherpa-onnx
- Remotion has its own licence (free for individuals and small teams, a company licence above that): https://www.remotion.dev/license

Made by @iamsadeq with Claude Code.
