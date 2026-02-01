from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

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
        )
        if cfg.tempo <= 0:
            raise ValueError("tempo must be > 0")
        if cfg.sample_rate <= 0:
            raise ValueError("sample_rate must be > 0")
        return cfg

    @classmethod
    def from_preset(cls, preset: str) -> "ASMRifyConfig":
        overrides = preset_overrides(preset)
        return cls(
            **{k: v for k, v in overrides.items() if hasattr(cls, k)}
        ).normalized()


def _build_filtergraph(cfg: ASMRifyConfig) -> str:
    cfg = cfg.normalized()

    # Denoise mapping (afftdn nr default=12; too high can sound "watery").
    # Keep in a conservative band.
    denoise_nr = 6.0 + (cfg.denoise * 12.0)  # 6..18

    # Whisper mapping (spectral tilt + de-essing).
    tilt_slope = 0.55 * cfg.whisper  # 0..~0.55
    deess_i = 0.35 * cfg.whisper  # 0..~0.35

    # Intimacy EQ: reduce lows a bit more when whisper is high.
    highpass_hz = 60.0 + (80.0 * cfg.whisper)  # 60..140
    lowpass_hz = 14_000.0

    # Binaural mapping.
    haas_side = 1.0 + (0.25 * cfg.binaural)  # 1.0..1.25
    haas_ld = 0.8 + (2.4 * cfg.binaural)  # 0.8..3.2 ms
    haas_rd = haas_ld + 0.25  # slight asymmetry
    pan_hz = 0.025 + (0.045 * cfg.binaural)  # 0.025..0.07 Hz (slow)
    pan_amount = 0.28 * cfg.binaural  # 0..0.28

    # Trigger layer mapping.
    trig_mix = cfg.triggers  # used as amix weight
    trig_amp = 0.03 * cfg.triggers  # 0..0.03
    trig_density = 0.015 + (0.03 * cfg.triggers)  # 0.015..0.045
    trig_gain_db = -30.0 + (6.0 * cfg.triggers)  # -30..-24 dB

    # Main chain.
    main_filters: list[str] = [
        "aformat=channel_layouts=stereo",
        f"aresample={cfg.sample_rate}",
    ]

    if cfg.tempo != 1.0:
        main_filters.append(_atempo_chain(cfg.tempo))

    if cfg.denoise > 0:
        main_filters.append(f"afftdn=nr={denoise_nr:.2f}:nf=-55:tn=1:tr=1")

    main_filters.extend(
        [
            f"highpass=f={highpass_hz:.1f}",
            f"lowpass=f={lowpass_hz:.1f}",
        ]
    )

    if cfg.whisper > 0:
        main_filters.append(
            f"atilt=freq=8000:slope={tilt_slope:.4f}:width=2000:order=5:level=1"
        )
        main_filters.append(f"deesser=i={deess_i:.4f}:m=0.5:f=0.5")

    # Gentle dynamics smoothing (helps "minimalism" by flattening peaks a bit).
    main_filters.append("dynaudnorm=f=500:g=31:p=0.95:m=8:s=7:t=0.5")

    if cfg.binaural > 0:
        main_filters.append(
            f"haas=side_gain={haas_side:.4f}:left_delay={haas_ld:.3f}:right_delay={haas_rd:.3f}"
        )
        if pan_amount > 0:
            main_filters.append(
                f"apulsator=mode=sine:amount={pan_amount:.4f}:hz={pan_hz:.4f}:offset_l=0:offset_r=0.5:width=1"
            )

    # Build filter_complex.
    if cfg.triggers <= 0:
        chain = ",".join(main_filters)
        return (
            f"[0:a]{chain},"
            f"loudnorm=I={cfg.target_lufs:.2f}:LRA={cfg.lra:.2f}:TP={cfg.true_peak:.2f},"
            "alimiter=limit=0.97[out]"
        )

    main_chain = ",".join(main_filters)

    trig_chain_parts: list[str] = [
        f"anoisesrc=color=velvet:amplitude={trig_amp:.6f}:density={trig_density:.6f}",
        f"aresample={cfg.sample_rate}",
        "pan=stereo|c0=c0|c1=c0",
        "highpass=f=450",
        "lowpass=f=6500",
        "apulsator=mode=triangle:amount=1:hz=1.6:width=0.25:offset_l=0:offset_r=0.5",
        f"volume={trig_gain_db:.2f}dB",
    ]
    if cfg.binaural > 0:
        trig_chain_parts.append(
            f"haas=side_gain={1.0 + 0.35 * cfg.binaural:.4f}:left_delay=1.2:right_delay=1.35"
        )
    trig_chain = ",".join(trig_chain_parts)

    return (
        f"[0:a]{main_chain}[main];"
        f"{trig_chain}[trig];"
        f"[main][trig]amix=inputs=2:weights=1 {trig_mix:.4f}:normalize=0:duration=shortest[mix];"
        f"[mix]"
        f"loudnorm=I={cfg.target_lufs:.2f}:LRA={cfg.lra:.2f}:TP={cfg.true_peak:.2f},"
        "alimiter=limit=0.97[out]"
    )


def asmrify(
    input_path: str | Path,
    output_path: str | Path,
    preset: Literal["light", "binaural", "sleep", "whisper", "triggers"]
    | str = "light",
    *,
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

    ffmpeg_bin = find_ffmpeg(ffmpeg)
    filtergraph = _build_filtergraph(cfg)

    # Codec selection (light-touch; ffmpeg will infer container from extension).
    audio_codec_args: list[str] = []
    ext = out_path.suffix.lower()
    if ext == ".mp3":
        audio_codec_args = ["-c:a", "libmp3lame", "-q:a", "2"]
    elif ext == ".wav":
        audio_codec_args = ["-c:a", "pcm_s16le"]
    elif ext == ".flac":
        audio_codec_args = ["-c:a", "flac"]
    elif ext in {".m4a", ".aac"}:
        audio_codec_args = ["-c:a", "aac", "-b:a", "192k"]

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
