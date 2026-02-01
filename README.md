# audio2asmr

English | [中文](README.zh-CN.md)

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

## CLI quickstart

```bash
audio2asmr input.mp3 -o output.mp3 --preset light
audio2asmr input.wav -o output.wav --preset sleep --tempo 0.92 --binaural 0.8
audio2asmr input.mp3 -o output.mp3 --triggers 0.15
```

Tip: run `audio2asmr` (no args) or `audio2asmr -h/--help` to print the help text.

## CLI help output (`audio2asmr -h`)

```text
usage: audio2asmr [-h] -o OUTPUT
                  [--preset {binaural,light,sleep,triggers,whisper}]
                  [--config CONFIG] [--tuning TUNING] [--tempo TEMPO]
                  [--denoise DENOISE] [--binaural BINAURAL]
                  [--whisper WHISPER] [--triggers TRIGGERS]
                  [--target-lufs TARGET_LUFS] [--lra LRA]
                  [--true-peak TRUE_PEAK] [--sample-rate SAMPLE_RATE]
                  [--ffmpeg FFMPEG] [--no-overwrite] [-v]
                  input

Convert audio into a more ASMR-like output (FFmpeg-backed).

positional arguments:
  input                 Input audio file path (mp3/wav/flac/m4a/...)

options:
  -h, --help            show this help message and exit
  -o, --output OUTPUT   Output audio file path
  --preset {binaural,light,sleep,triggers,whisper}
                        Tuning preset
  --config CONFIG       JSON object (inline, @file, or file path) to override
                        preset values, e.g. '{"denoise":0.6}'
  --tuning TUNING       JSON object (inline, @file, or file path) to override
                        advanced tuning constants, e.g.
                        '{"limiter_limit":0.95}'
  --tempo TEMPO         Tempo multiplier (<1 slower, >1 faster)
  --denoise DENOISE     0..1 noise reduction strength (higher can introduce
                        artifacts)
  --binaural BINAURAL   0..1 stereo width + gentle movement strength
  --whisper WHISPER     0..1 whisper-like coloration strength
  --triggers TRIGGERS   0..1 subtle synthetic trigger layer strength (very
                        subtle by design)
  --target-lufs TARGET_LUFS
                        Target integrated loudness (LUFS), e.g. -24
  --lra LRA             Target loudness range (LRA), e.g. 7
  --true-peak TRUE_PEAK
                        Target true peak (dBTP), e.g. -2
  --sample-rate SAMPLE_RATE
                        Output sample rate, e.g. 48000
  --ffmpeg FFMPEG       Path to ffmpeg binary (optional if on PATH)
  --no-overwrite        Do not overwrite output file
  -v, --verbose         Print ffmpeg command and logs
```

## CLI options (ordered, with examples)

- `input`: input audio file path.
  ```bash
  audio2asmr input.mp3 -o output.mp3
  ```
- `-o, --output`: output audio file path (required).
  ```bash
  audio2asmr input.mp3 -o out/asmr.mp3
  ```
- `--preset`: preset tuning (`light`, `binaural`, `sleep`, `whisper`, `triggers`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --preset sleep
  ```
- `--config`: JSON object (inline, `@file`, or file path) to override preset values.
  ```bash
  audio2asmr input.mp3 -o output.mp3 --config "{\"denoise\": 0.6, \"binaural\": 0.8}"
  ```
- `--tuning`: JSON object (inline, `@file`, or file path) to override advanced tuning constants (the "magic numbers").
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tuning "{\"limiter_limit\": 0.96}"
  ```
  Stronger background noise suppression (slower):
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tuning "{\"denoise_use_anlmdn\": true, \"anlmdn_strength_max\": 2.0}"
  ```
- `--tempo`: tempo multiplier (`<1` slower, `>1` faster).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tempo 0.92
  ```
- `--denoise`: noise reduction strength (`0..1`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --denoise 0.6
  ```
- `--binaural`: stereo width + gentle left/right movement strength (`0..1`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --binaural 0.8
  ```
- `--whisper`: whisper-like coloration strength (`0..1`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --whisper 0.7
  ```
- `--triggers`: subtle synthetic trigger layer strength (`0..1`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --triggers 0.15
  ```
- `--target-lufs`: target integrated loudness (LUFS).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --target-lufs -26
  ```
- `--lra`: target loudness range (LRA).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --lra 6
  ```
- `--true-peak`: target true peak (dBTP).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --true-peak -2
  ```
- `--sample-rate`: output sample rate (Hz).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --sample-rate 48000
  ```
- `--ffmpeg`: path to `ffmpeg` binary (optional if on `PATH`).
  ```bash
  audio2asmr input.mp3 -o output.mp3 --ffmpeg "C:\\ffmpeg\\bin\\ffmpeg.exe"
  ```
- `--no-overwrite`: do not overwrite existing output file.
  ```bash
  audio2asmr input.mp3 -o output.mp3 --no-overwrite
  ```
- `-v, --verbose`: print the generated ffmpeg command and logs.
  ```bash
  audio2asmr input.mp3 -o output.mp3 -v
  ```

## JSON override formats

Both `--config` and `--tuning` accept:

- Inline JSON object: `--config '{"denoise":0.6}'`
- JSON file path: `--config config.json`
- JSON file path prefixed with `@`: `--config @config.json`

### `--config` / `preset_overrides` keys

Keys map to `ASMRifyConfig` fields:

`tempo`, `denoise`, `binaural`, `whisper`, `triggers`, `target_lufs`, `lra`, `true_peak`, `sample_rate`, `mp3_q`, `aac_bitrate`

### `--tuning` / `tuning` keys

Keys map to `ASMRifyTuning` fields:

`work_sr`, `denoise_nr_min`, `denoise_nr_max`, `denoise_nf`, `denoise_tn`, `denoise_tr`, `denoise_use_anlmdn`, `anlmdn_strength_min`, `anlmdn_strength_max`, `anlmdn_patch`, `anlmdn_research`, `anlmdn_smooth`, `highpass_base_hz`, `highpass_whisper_scale_hz`, `lowpass_hz`, `tilt_freq`, `tilt_width`, `tilt_order`, `tilt_level`, `tilt_slope_max`, `deess_intensity_max`, `deess_max`, `deess_freq`, `dynaudnorm_frame_ms`, `dynaudnorm_gauss_size`, `dynaudnorm_peak`, `dynaudnorm_maxgain`, `dynaudnorm_compress`, `dynaudnorm_threshold`, `binaural_haas_side_base`, `binaural_haas_side_scale`, `binaural_haas_left_delay_base_ms`, `binaural_haas_left_delay_scale_ms`, `binaural_haas_right_delay_offset_ms`, `binaural_pan_hz_base`, `binaural_pan_hz_scale`, `binaural_pan_amount_scale`, `binaural_pan_width`, `binaural_pan_offset_l`, `binaural_pan_offset_r`, `limiter_limit`, `trigger_noise_color`, `trigger_amp_scale`, `trigger_density_base`, `trigger_density_scale`, `trigger_gain_db_base`, `trigger_gain_db_scale`, `trigger_highpass_hz`, `trigger_lowpass_hz`, `trigger_pulsator_amount`, `trigger_pulsator_hz`, `trigger_pulsator_width`, `trigger_pulsator_offset_l`, `trigger_pulsator_offset_r`, `trigger_haas_side_base`, `trigger_haas_side_scale`, `trigger_haas_left_delay_ms`, `trigger_haas_right_delay_ms`

## Python API

```python
from audio2asmr import ASMRifyTuning, asmrify

asmrify("input.mp3", "output.mp3", preset="light")
asmrify("input.mp3", "output.mp3", preset="light", preset_overrides={"denoise": 0.6})
asmrify("input.mp3", "output.mp3", tuning={"limiter_limit": 0.96})
asmrify("input.mp3", "output.mp3", tuning=ASMRifyTuning(limiter_limit=0.96))
```

## Notes

- "ASMR" is subjective; this tool aims for an ASMR-like aesthetic (soft, intimate, spatial), not guaranteed "tingles".
- Only process audio you have the rights to transform and share.
