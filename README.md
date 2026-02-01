# audio2asmr

`audio2asmr` is a small Python library + CLI that transforms an input audio file into a more ASMR-like output by applying:

- Loudness softening + gentle dynamics control
- Noise reduction (optional)
- Subtle EQ for "close/intimate" sound
- Stereo widening + gentle left/right movement (optional)
- Optional synthetic "trigger" layer (very subtle)

It uses the `ffmpeg` binary under the hood.

## Install (dev)

```bash
python -m pip install -e .
```

## Requirements

- `ffmpeg` available on `PATH` (`ffmpeg -version`).

## CLI

```bash
audio2asmr input.mp3 -o output.mp3 --preset light
audio2asmr input.wav -o output.wav --preset sleep --tempo 0.92 --binaural 0.8
audio2asmr input.mp3 -o output.mp3 --triggers 0.15
```

Run `audio2asmr -h` for all options.

## Python API

```python
from audio2asmr import asmrify

asmrify("input.mp3", "output.mp3", preset="light")
```

## Notes

- "ASMR" is subjective; this tool aims for an ASMR-like aesthetic (soft, intimate, spatial), not guaranteed "tingles".
- Only process audio you have the rights to transform and share.
