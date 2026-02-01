from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal, Mapping

from ._ffmpeg import find_ffmpeg, run_ffmpeg
from .presets import preset_overrides


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _atempo_chain(tempo: float) -> str:
    # atempo supports 0.5..2.0, but chaining is allowed (e.g. atempo=0.8,atempo=0.8).
    if tempo <= 0:
        raise ValueError("tempo must be > 0")

    if 0.5 <= tempo <= 2.0:
        return f"atempo={tempo:.6f}"

    # Keep chaining until within supported range.
    parts: list[float] = []
    remaining = tempo
    while remaining < 0.5:
        parts.append(0.5)
        remaining /= 0.5
    while remaining > 2.0:
        parts.append(2.0)
        remaining /= 2.0
    parts.append(remaining)
    return ",".join(f"atempo={p:.6f}" for p in parts)


@dataclass(frozen=True)
class ASMRifyConfig:
    # 1.0 = unchanged. < 1.0 slower, > 1.0 faster.
    tempo: float = 1.0

    # 0..1. Noise reduction strength (higher can introduce artifacts).
    denoise: float = 0.35

    # 0..1. Stereo width + gentle movement.
    binaural: float = 0.55

    # 0..1. "Whisper-like" coloration (spectral tilt + de-essing).
    whisper: float = 0.20

    # 0..1. Add a subtle synthetic trigger layer (velvet-noise taps).
    triggers: float = 0.0

    # Loudness targets.
    target_lufs: float = -24.0
    lra: float = 7.0
    true_peak: float = -2.0

    sample_rate: int = 48_000

    # Encoder quality defaults (can be overridden via `preset_overrides` / `--config`).
    mp3_q: int = 2
    aac_bitrate: str = "192k"

    def normalized(self) -> "ASMRifyConfig":
        cfg = replace(
            self,
            tempo=float(self.tempo),
            denoise=_clamp01(self.denoise),
            binaural=_clamp01(self.binaural),
            whisper=_clamp01(self.whisper),
            triggers=_clamp01(self.triggers),
            target_lufs=float(self.target_lufs),
            lra=float(self.lra),
            true_peak=float(self.true_peak),
            sample_rate=int(self.sample_rate),
            mp3_q=int(self.mp3_q),
            aac_bitrate=str(self.aac_bitrate),
        )
        if cfg.tempo <= 0:
            raise ValueError("tempo must be > 0")
        if cfg.sample_rate <= 0:
            raise ValueError("sample_rate must be > 0")
        if not (0 <= cfg.mp3_q <= 9):
            raise ValueError("mp3_q must be in [0, 9]")
        if not cfg.aac_bitrate:
            raise ValueError("aac_bitrate must be a non-empty string (e.g. '192k')")
        return cfg

    @classmethod
    def from_preset(cls, preset: str) -> "ASMRifyConfig":
        overrides = preset_overrides(preset)
        return cls(
            **{k: v for k, v in overrides.items() if hasattr(cls, k)}
        ).normalized()


@dataclass(frozen=True)
class ASMRifyTuning:
    # NOTE: ffmpeg's `loudnorm` filter effectively outputs 48000 Hz (even if the
    # stream is resampled before it). To make `sample_rate` reliable as an
    # *output* setting, we keep processing at `work_sr` and resample after
    # loudness normalization.
    work_sr: int = 48_000

    # afftdn mapping
    denoise_nr_min: float = 6.0
    denoise_nr_max: float = 18.0
    denoise_nf: float = -55.0
    denoise_tn: int = 1
    denoise_tr: int = 1

    # Optional extra denoise stage (helps reduce steady background noise).
    denoise_use_anlmdn: bool = False
    anlmdn_strength_min: float = 0.0001
    anlmdn_strength_max: float = 2.0
    anlmdn_patch: float = 0.002
    anlmdn_research: float = 0.006
    anlmdn_smooth: float = 11.0

    # Intimacy EQ
    highpass_base_hz: float = 60.0
    highpass_whisper_scale_hz: float = 80.0
    lowpass_hz: float = 14_000.0

    # atilt mapping
    tilt_freq: float = 8000.0
    tilt_width: float = 2000.0
    tilt_order: int = 5
    tilt_level: float = 1.0
    tilt_slope_max: float = 0.55

    # deesser mapping
    deess_intensity_max: float = 0.35
    deess_max: float = 0.5
    deess_freq: float = 0.5

    # dynaudnorm (gentle dynamics smoothing)
    dynaudnorm_frame_ms: int = 500
    dynaudnorm_gauss_size: int = 31
    dynaudnorm_peak: float = 0.95
    dynaudnorm_maxgain: float = 8.0
    dynaudnorm_compress: float = 7.0
    dynaudnorm_threshold: float = 0.5

    # Stereo / "binaural-ish" mapping
    binaural_haas_side_base: float = 1.0
    binaural_haas_side_scale: float = 0.25
    binaural_haas_left_delay_base_ms: float = 0.8
    binaural_haas_left_delay_scale_ms: float = 2.4
    binaural_haas_right_delay_offset_ms: float = 0.25
    binaural_pan_hz_base: float = 0.025
    binaural_pan_hz_scale: float = 0.045
    binaural_pan_amount_scale: float = 0.28
    binaural_pan_width: float = 1.0
    binaural_pan_offset_l: float = 0.0
    binaural_pan_offset_r: float = 0.5

    # Output safety
    limiter_limit: float = 0.97

    # Synthetic trigger layer
    trigger_noise_color: str = "velvet"
    trigger_amp_scale: float = 0.03
    trigger_density_base: float = 0.015
    trigger_density_scale: float = 0.03
    trigger_gain_db_base: float = -30.0
    trigger_gain_db_scale: float = 6.0
    trigger_highpass_hz: float = 450.0
    trigger_lowpass_hz: float = 6500.0
    trigger_pulsator_amount: float = 1.0
    trigger_pulsator_hz: float = 1.6
    trigger_pulsator_width: float = 0.25
    trigger_pulsator_offset_l: float = 0.0
    trigger_pulsator_offset_r: float = 0.5
    trigger_haas_side_base: float = 1.0
    trigger_haas_side_scale: float = 0.35
    trigger_haas_left_delay_ms: float = 1.2
    trigger_haas_right_delay_ms: float = 1.35

    def normalized(self) -> "ASMRifyTuning":
        t = replace(
            self,
            work_sr=int(self.work_sr),
            denoise_nr_min=float(self.denoise_nr_min),
            denoise_nr_max=float(self.denoise_nr_max),
            denoise_nf=float(self.denoise_nf),
            denoise_tn=int(self.denoise_tn),
            denoise_tr=int(self.denoise_tr),
            denoise_use_anlmdn=bool(self.denoise_use_anlmdn),
            anlmdn_strength_min=float(self.anlmdn_strength_min),
            anlmdn_strength_max=float(self.anlmdn_strength_max),
            anlmdn_patch=float(self.anlmdn_patch),
            anlmdn_research=float(self.anlmdn_research),
            anlmdn_smooth=float(self.anlmdn_smooth),
            highpass_base_hz=float(self.highpass_base_hz),
            highpass_whisper_scale_hz=float(self.highpass_whisper_scale_hz),
            lowpass_hz=float(self.lowpass_hz),
            tilt_freq=float(self.tilt_freq),
            tilt_width=float(self.tilt_width),
            tilt_order=int(self.tilt_order),
            tilt_level=float(self.tilt_level),
            tilt_slope_max=float(self.tilt_slope_max),
            deess_intensity_max=float(self.deess_intensity_max),
            deess_max=float(self.deess_max),
            deess_freq=float(self.deess_freq),
            dynaudnorm_frame_ms=int(self.dynaudnorm_frame_ms),
            dynaudnorm_gauss_size=int(self.dynaudnorm_gauss_size),
            dynaudnorm_peak=float(self.dynaudnorm_peak),
            dynaudnorm_maxgain=float(self.dynaudnorm_maxgain),
            dynaudnorm_compress=float(self.dynaudnorm_compress),
            dynaudnorm_threshold=float(self.dynaudnorm_threshold),
            binaural_haas_side_base=float(self.binaural_haas_side_base),
            binaural_haas_side_scale=float(self.binaural_haas_side_scale),
            binaural_haas_left_delay_base_ms=float(self.binaural_haas_left_delay_base_ms),
            binaural_haas_left_delay_scale_ms=float(self.binaural_haas_left_delay_scale_ms),
            binaural_haas_right_delay_offset_ms=float(self.binaural_haas_right_delay_offset_ms),
            binaural_pan_hz_base=float(self.binaural_pan_hz_base),
            binaural_pan_hz_scale=float(self.binaural_pan_hz_scale),
            binaural_pan_amount_scale=float(self.binaural_pan_amount_scale),
            binaural_pan_width=float(self.binaural_pan_width),
            binaural_pan_offset_l=float(self.binaural_pan_offset_l),
            binaural_pan_offset_r=float(self.binaural_pan_offset_r),
            limiter_limit=float(self.limiter_limit),
            trigger_amp_scale=float(self.trigger_amp_scale),
            trigger_density_base=float(self.trigger_density_base),
            trigger_density_scale=float(self.trigger_density_scale),
            trigger_gain_db_base=float(self.trigger_gain_db_base),
            trigger_gain_db_scale=float(self.trigger_gain_db_scale),
            trigger_highpass_hz=float(self.trigger_highpass_hz),
            trigger_lowpass_hz=float(self.trigger_lowpass_hz),
            trigger_pulsator_amount=float(self.trigger_pulsator_amount),
            trigger_pulsator_hz=float(self.trigger_pulsator_hz),
            trigger_pulsator_width=float(self.trigger_pulsator_width),
            trigger_pulsator_offset_l=float(self.trigger_pulsator_offset_l),
            trigger_pulsator_offset_r=float(self.trigger_pulsator_offset_r),
            trigger_haas_side_base=float(self.trigger_haas_side_base),
            trigger_haas_side_scale=float(self.trigger_haas_side_scale),
            trigger_haas_left_delay_ms=float(self.trigger_haas_left_delay_ms),
            trigger_haas_right_delay_ms=float(self.trigger_haas_right_delay_ms),
        )
        if t.work_sr <= 0:
            raise ValueError("tuning.work_sr must be > 0")
        if t.denoise_nr_max < t.denoise_nr_min:
            raise ValueError("tuning.denoise_nr_max must be >= tuning.denoise_nr_min")
        if t.anlmdn_strength_max < t.anlmdn_strength_min:
            raise ValueError("tuning.anlmdn_strength_max must be >= tuning.anlmdn_strength_min")
        if t.anlmdn_patch <= 0:
            raise ValueError("tuning.anlmdn_patch must be > 0")
        if t.anlmdn_research <= 0:
            raise ValueError("tuning.anlmdn_research must be > 0")
        if t.anlmdn_smooth <= 0:
            raise ValueError("tuning.anlmdn_smooth must be > 0")
        if not (0.0 < t.limiter_limit <= 1.0):
            raise ValueError("tuning.limiter_limit must be in (0, 1]")
        return t


def _apply_overrides(
    obj: Any,
    overrides: Mapping[str, Any] | None,
    *,
    name: str,
) -> Any:
    if overrides is None:
        return obj
    if not isinstance(overrides, Mapping):
        raise TypeError(f"{name} must be a mapping (dict-like), got: {type(overrides).__name__}")

    fields = getattr(obj, "__dataclass_fields__", None)
    if not fields:
        raise TypeError(f"internal error: {name} target is not a dataclass instance")

    unknown = [k for k in overrides.keys() if k not in fields]
    if unknown:
        unknown_str = ", ".join(sorted(unknown))
        raise ValueError(f"Unknown {name} keys: {unknown_str}")

    return replace(obj, **dict(overrides))


def _build_filtergraph(cfg: ASMRifyConfig, tuning: ASMRifyTuning) -> str:
    cfg = cfg.normalized()
    tuning = tuning.normalized()

    # Denoise mapping (afftdn nr default=12; too high can sound "watery").
    # Keep in a conservative band.
    denoise_nr = tuning.denoise_nr_min + (
        cfg.denoise * (tuning.denoise_nr_max - tuning.denoise_nr_min)
    )

    # Whisper mapping (spectral tilt + de-essing).
    tilt_slope = tuning.tilt_slope_max * cfg.whisper
    deess_i = tuning.deess_intensity_max * cfg.whisper

    # Intimacy EQ: reduce lows a bit more when whisper is high.
    highpass_hz = tuning.highpass_base_hz + (tuning.highpass_whisper_scale_hz * cfg.whisper)
    lowpass_hz = tuning.lowpass_hz

    # Binaural mapping.
    haas_side = tuning.binaural_haas_side_base + (tuning.binaural_haas_side_scale * cfg.binaural)
    haas_ld = tuning.binaural_haas_left_delay_base_ms + (
        tuning.binaural_haas_left_delay_scale_ms * cfg.binaural
    )
    haas_rd = haas_ld + tuning.binaural_haas_right_delay_offset_ms
    pan_hz = tuning.binaural_pan_hz_base + (tuning.binaural_pan_hz_scale * cfg.binaural)
    pan_amount = tuning.binaural_pan_amount_scale * cfg.binaural

    # Trigger layer mapping.
    trig_mix = cfg.triggers  # used as amix weight
    trig_amp = tuning.trigger_amp_scale * cfg.triggers
    trig_density = tuning.trigger_density_base + (tuning.trigger_density_scale * cfg.triggers)
    trig_gain_db = tuning.trigger_gain_db_base + (tuning.trigger_gain_db_scale * cfg.triggers)

    # Main chain.
    main_filters: list[str] = [
        "aformat=channel_layouts=stereo",
        f"aresample={tuning.work_sr}",
    ]

    if cfg.tempo != 1.0:
        main_filters.append(_atempo_chain(cfg.tempo))

    if cfg.denoise > 0:
        main_filters.append(
            f"afftdn=nr={denoise_nr:.2f}:nf={tuning.denoise_nf:.2f}:tn={tuning.denoise_tn}:tr={tuning.denoise_tr}"
        )
        if tuning.denoise_use_anlmdn:
            anlmdn_strength = tuning.anlmdn_strength_min + (
                cfg.denoise * (tuning.anlmdn_strength_max - tuning.anlmdn_strength_min)
            )
            main_filters.append(
                "anlmdn="
                f"s={anlmdn_strength:.6f}:"
                f"p={tuning.anlmdn_patch:.6f}:"
                f"r={tuning.anlmdn_research:.6f}:"
                f"m={tuning.anlmdn_smooth:.4f}"
            )

    main_filters.extend(
        [
            f"highpass=f={highpass_hz:.1f}",
            f"lowpass=f={lowpass_hz:.1f}",
        ]
    )

    if cfg.whisper > 0:
        main_filters.append(
            f"atilt=freq={tuning.tilt_freq:.4f}:slope={tilt_slope:.4f}:width={tuning.tilt_width:.4f}:"
            f"order={tuning.tilt_order}:level={tuning.tilt_level:.4f}"
        )
        main_filters.append(
            f"deesser=i={deess_i:.4f}:m={tuning.deess_max:.4f}:f={tuning.deess_freq:.4f}"
        )

    # Gentle dynamics smoothing (helps "minimalism" by flattening peaks a bit).
    main_filters.append(
        "dynaudnorm="
        f"f={tuning.dynaudnorm_frame_ms}:"
        f"g={tuning.dynaudnorm_gauss_size}:"
        f"p={tuning.dynaudnorm_peak:.4f}:"
        f"m={tuning.dynaudnorm_maxgain:.4f}:"
        f"s={tuning.dynaudnorm_compress:.4f}:"
        f"t={tuning.dynaudnorm_threshold:.4f}"
    )

    if cfg.binaural > 0:
        main_filters.append(
            f"haas=side_gain={haas_side:.4f}:left_delay={haas_ld:.3f}:right_delay={haas_rd:.3f}"
        )
        if pan_amount > 0:
            main_filters.append(
                "apulsator=mode=sine:"
                f"amount={pan_amount:.4f}:"
                f"hz={pan_hz:.4f}:"
                f"offset_l={tuning.binaural_pan_offset_l:.4f}:"
                f"offset_r={tuning.binaural_pan_offset_r:.4f}:"
                f"width={tuning.binaural_pan_width:.4f}"
            )

    # Build filter_complex.
    if cfg.triggers <= 0:
        chain = ",".join(main_filters)
        return (
            f"[0:a]{chain},"
            f"loudnorm=I={cfg.target_lufs:.2f}:LRA={cfg.lra:.2f}:TP={cfg.true_peak:.2f},"
            f"aresample={cfg.sample_rate},"
            f"alimiter=limit={tuning.limiter_limit:.4f}[out]"
        )

    main_chain = ",".join(main_filters)

    trig_chain_parts: list[str] = [
        f"anoisesrc=color={tuning.trigger_noise_color}:amplitude={trig_amp:.6f}:density={trig_density:.6f}",
        f"aresample={tuning.work_sr}",
        "pan=stereo|c0=c0|c1=c0",
        f"highpass=f={tuning.trigger_highpass_hz:.4f}",
        f"lowpass=f={tuning.trigger_lowpass_hz:.4f}",
        "apulsator=mode=triangle:"
        f"amount={tuning.trigger_pulsator_amount:.4f}:"
        f"hz={tuning.trigger_pulsator_hz:.4f}:"
        f"width={tuning.trigger_pulsator_width:.4f}:"
        f"offset_l={tuning.trigger_pulsator_offset_l:.4f}:"
        f"offset_r={tuning.trigger_pulsator_offset_r:.4f}",
        f"volume={trig_gain_db:.2f}dB",
    ]
    if cfg.binaural > 0:
        trig_chain_parts.append(
            "haas="
            f"side_gain={tuning.trigger_haas_side_base + tuning.trigger_haas_side_scale * cfg.binaural:.4f}:"
            f"left_delay={tuning.trigger_haas_left_delay_ms:.3f}:"
            f"right_delay={tuning.trigger_haas_right_delay_ms:.3f}"
        )
    trig_chain = ",".join(trig_chain_parts)

    return (
        f"[0:a]{main_chain}[main];"
        f"{trig_chain}[trig];"
        f"[main][trig]amix=inputs=2:weights=1 {trig_mix:.4f}:normalize=0:duration=shortest[mix];"
        f"[mix]"
        f"loudnorm=I={cfg.target_lufs:.2f}:LRA={cfg.lra:.2f}:TP={cfg.true_peak:.2f},"
        f"aresample={cfg.sample_rate},"
        f"alimiter=limit={tuning.limiter_limit:.4f}[out]"
    )


def asmrify(
    input_path: str | Path,
    output_path: str | Path,
    preset: Literal["light", "binaural", "sleep", "whisper", "triggers"]
    | str = "light",
    *,
    preset_overrides: Mapping[str, Any] | None = None,
    tuning: ASMRifyTuning | Mapping[str, Any] | None = None,
    tempo: float | None = None,
    denoise: float | None = None,
    binaural: float | None = None,
    whisper: float | None = None,
    triggers: float | None = None,
    target_lufs: float | None = None,
    lra: float | None = None,
    true_peak: float | None = None,
    sample_rate: int | None = None,
    ffmpeg: str | Path | None = None,
    overwrite: bool = True,
    verbose: bool = False,
) -> None:
    in_path = Path(input_path)
    out_path = Path(output_path)

    if not in_path.exists():
        raise FileNotFoundError(str(in_path))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cfg = ASMRifyConfig.from_preset(str(preset))
    cfg = _apply_overrides(cfg, preset_overrides, name="preset_overrides")
    if tempo is not None:
        cfg = replace(cfg, tempo=float(tempo))
    if denoise is not None:
        cfg = replace(cfg, denoise=float(denoise))
    if binaural is not None:
        cfg = replace(cfg, binaural=float(binaural))
    if whisper is not None:
        cfg = replace(cfg, whisper=float(whisper))
    if triggers is not None:
        cfg = replace(cfg, triggers=float(triggers))
    if target_lufs is not None:
        cfg = replace(cfg, target_lufs=float(target_lufs))
    if lra is not None:
        cfg = replace(cfg, lra=float(lra))
    if true_peak is not None:
        cfg = replace(cfg, true_peak=float(true_peak))
    if sample_rate is not None:
        cfg = replace(cfg, sample_rate=int(sample_rate))
    cfg = cfg.normalized()

    t = ASMRifyTuning()
    if tuning is not None:
        if isinstance(tuning, ASMRifyTuning):
            t = tuning
        else:
            t = _apply_overrides(t, tuning, name="tuning")
    t = t.normalized()

    ffmpeg_bin = find_ffmpeg(ffmpeg)
    filtergraph = _build_filtergraph(cfg, t)

    # Codec selection (light-touch; ffmpeg will infer container from extension).
    audio_codec_args: list[str] = []
    ext = out_path.suffix.lower()
    if ext == ".mp3":
        audio_codec_args = ["-c:a", "libmp3lame", "-q:a", str(cfg.mp3_q)]
    elif ext == ".wav":
        audio_codec_args = ["-c:a", "pcm_s16le"]
    elif ext == ".flac":
        audio_codec_args = ["-c:a", "flac"]
    elif ext in {".m4a", ".aac"}:
        audio_codec_args = ["-c:a", "aac", "-b:a", cfg.aac_bitrate]

    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-vn",
        "-y" if overwrite else "-n",
        "-i",
        str(in_path),
        "-filter_complex",
        filtergraph,
        "-map",
        "[out]",
        *audio_codec_args,
        str(out_path),
    ]

    if verbose:
        print(" ".join(cmd))

    run_ffmpeg(cmd, check=True, capture_output=not verbose)
