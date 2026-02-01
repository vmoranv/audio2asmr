# audio2asmr

[English](README.md) | 中文

`audio2asmr` 是一个 Python 库 + CLI，用于把输入音频处理成更偏 ASMR 氛围的输出，主要通过：

- 音量软化 + 温和动态控制
- 降噪（可选）
- 轻微 EQ，让声音更“贴耳/亲密”
- 立体声加宽 + 缓慢左右移动（可选）
- 可选的合成“触发音”层（非常轻微）

底层调用 `ffmpeg`。

## 安装（开发态）

```bash
python -m pip install -e .
```

## 依赖

- `ffmpeg` 在 `PATH` 中可用（`ffmpeg -version`）。

## CLI 快速开始

```bash
audio2asmr input.mp3 -o output.mp3 --preset light
audio2asmr input.wav -o output.wav --preset sleep --tempo 0.92 --binaural 0.8
audio2asmr input.mp3 -o output.mp3 --triggers 0.15
```

提示：直接运行 `audio2asmr`（不带参数）或 `audio2asmr -h/--help` 都会打印帮助信息。

## CLI 帮助输出（`audio2asmr -h`）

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

## 参数说明（按 `-h` 顺序，并给出示例）

- `input`：输入音频文件路径。
  ```bash
  audio2asmr input.mp3 -o output.mp3
  ```
- `-o, --output`：输出音频文件路径（必填）。
  ```bash
  audio2asmr input.mp3 -o out/asmr.mp3
  ```
- `--preset`：预设（`light`/`binaural`/`sleep`/`whisper`/`triggers`）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --preset sleep
  ```
- `--config`：JSON 对象（内联、`@file`、或文件路径），用于覆盖 preset 默认值。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --config "{\"denoise\": 0.6, \"binaural\": 0.8}"
  ```
- `--tuning`：JSON 对象（内联、`@file`、或文件路径），用于覆盖高级调参（也就是代码里的“魔法数字”）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tuning "{\"limiter_limit\": 0.96}"
  ```
  更强的背景噪声抑制（更慢）：
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tuning "{\"denoise_use_anlmdn\": true, \"anlmdn_strength_max\": 2.0}"
  ```
- `--tempo`：速度倍率（`<1` 更慢，`>1` 更快）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --tempo 0.92
  ```
- `--denoise`：降噪强度（`0..1`；越高越可能出现处理痕迹）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --denoise 0.6
  ```
- `--binaural`：空间/立体声强度（`0..1`；加宽 + 缓慢左右移动）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --binaural 0.8
  ```
- `--whisper`：更“气声/贴耳”的音色处理强度（`0..1`）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --whisper 0.7
  ```
- `--triggers`：合成“触发音”叠加强度（`0..1`；默认非常轻微）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --triggers 0.15
  ```
- `--target-lufs`：目标综合响度（LUFS）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --target-lufs -26
  ```
- `--lra`：目标响度范围（LRA）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --lra 6
  ```
- `--true-peak`：目标真峰值（dBTP）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --true-peak -2
  ```
- `--sample-rate`：输出采样率（Hz）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --sample-rate 48000
  ```
- `--ffmpeg`：指定 `ffmpeg` 可执行文件路径（若已在 `PATH` 中可省略）。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --ffmpeg "C:\\ffmpeg\\bin\\ffmpeg.exe"
  ```
- `--no-overwrite`：输出文件存在时不覆盖。
  ```bash
  audio2asmr input.mp3 -o output.mp3 --no-overwrite
  ```
- `-v, --verbose`：打印生成的 ffmpeg 命令与日志。
  ```bash
  audio2asmr input.mp3 -o output.mp3 -v
  ```

## JSON 覆盖格式

`--config` 和 `--tuning` 都支持下面三种写法：

- 内联 JSON 对象：`--config '{"denoise":0.6}'`
- JSON 文件路径：`--config config.json`
- JSON 文件路径（带 `@` 前缀）：`--config @config.json`

### `--config` / `preset_overrides` 可用键

键名对应 `ASMRifyConfig` 字段：

`tempo`, `denoise`, `binaural`, `whisper`, `triggers`, `target_lufs`, `lra`, `true_peak`, `sample_rate`, `mp3_q`, `aac_bitrate`

### `--tuning` / `tuning` 可用键

键名对应 `ASMRifyTuning` 字段：

`work_sr`, `denoise_nr_min`, `denoise_nr_max`, `denoise_nf`, `denoise_tn`, `denoise_tr`, `denoise_use_anlmdn`, `anlmdn_strength_min`, `anlmdn_strength_max`, `anlmdn_patch`, `anlmdn_research`, `anlmdn_smooth`, `highpass_base_hz`, `highpass_whisper_scale_hz`, `lowpass_hz`, `tilt_freq`, `tilt_width`, `tilt_order`, `tilt_level`, `tilt_slope_max`, `deess_intensity_max`, `deess_max`, `deess_freq`, `dynaudnorm_frame_ms`, `dynaudnorm_gauss_size`, `dynaudnorm_peak`, `dynaudnorm_maxgain`, `dynaudnorm_compress`, `dynaudnorm_threshold`, `binaural_haas_side_base`, `binaural_haas_side_scale`, `binaural_haas_left_delay_base_ms`, `binaural_haas_left_delay_scale_ms`, `binaural_haas_right_delay_offset_ms`, `binaural_pan_hz_base`, `binaural_pan_hz_scale`, `binaural_pan_amount_scale`, `binaural_pan_width`, `binaural_pan_offset_l`, `binaural_pan_offset_r`, `limiter_limit`, `trigger_noise_color`, `trigger_amp_scale`, `trigger_density_base`, `trigger_density_scale`, `trigger_gain_db_base`, `trigger_gain_db_scale`, `trigger_highpass_hz`, `trigger_lowpass_hz`, `trigger_pulsator_amount`, `trigger_pulsator_hz`, `trigger_pulsator_width`, `trigger_pulsator_offset_l`, `trigger_pulsator_offset_r`, `trigger_haas_side_base`, `trigger_haas_side_scale`, `trigger_haas_left_delay_ms`, `trigger_haas_right_delay_ms`

## Python API

```python
from audio2asmr import ASMRifyTuning, asmrify

asmrify("input.mp3", "output.mp3", preset="light")
asmrify("input.mp3", "output.mp3", preset="light", preset_overrides={"denoise": 0.6})
asmrify("input.mp3", "output.mp3", tuning={"limiter_limit": 0.96})
asmrify("input.mp3", "output.mp3", tuning=ASMRifyTuning(limiter_limit=0.96))
```

## 说明

- ASMR 触发（“酥麻感/tingles”）高度主观；本工具只尽量做出“更偏 ASMR 氛围”的音频观感（更轻、更贴耳、更空间化），不保证一定触发。
- 请只处理你有权处理/传播的音频内容。
