from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .core import asmrify
from .presets import known_presets


def _load_json_mapping(spec: str | None, *, name: str) -> dict[str, Any] | None:
    if spec is None:
        return None

    s = spec.strip()
    if not s:
        return None

    if s.startswith("@"):
        path = Path(s[1:])
        data = json.loads(path.read_text(encoding="utf-8"))
    elif s.startswith("{"):
        data = json.loads(s)
    else:
        path = Path(s)
        data = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError(f"{name} must be a JSON object (mapping/dict)")
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="audio2asmr",
        description="Convert audio into a more ASMR-like output (FFmpeg-backed).",
    )
    p.add_argument("input", help="Input audio file path (mp3/wav/flac/m4a/...)")
    p.add_argument("-o", "--output", required=True, help="Output audio file path")
    p.add_argument(
        "--preset",
        default="light",
        choices=known_presets(),
        help="Tuning preset",
    )
    p.add_argument(
        "--config",
        help="JSON object (inline, @file, or file path) to override preset values, e.g. '{\"denoise\":0.6}'",
    )
    p.add_argument(
        "--tuning",
        help="JSON object (inline, @file, or file path) to override advanced tuning constants, e.g. '{\"limiter_limit\":0.95}'",
    )

    p.add_argument(
        "--tempo", type=float, help="Tempo multiplier (<1 slower, >1 faster)"
    )
    p.add_argument(
        "--denoise",
        type=float,
        help="0..1 noise reduction strength (higher can introduce artifacts)",
    )
    p.add_argument(
        "--binaural",
        type=float,
        help="0..1 stereo width + gentle movement strength",
    )
    p.add_argument(
        "--whisper", type=float, help="0..1 whisper-like coloration strength"
    )
    p.add_argument(
        "--triggers",
        type=float,
        help="0..1 subtle synthetic trigger layer strength (very subtle by design)",
    )

    p.add_argument(
        "--target-lufs", type=float, help="Target integrated loudness (LUFS), e.g. -24"
    )
    p.add_argument("--lra", type=float, help="Target loudness range (LRA), e.g. 7")
    p.add_argument("--true-peak", type=float, help="Target true peak (dBTP), e.g. -2")

    p.add_argument("--sample-rate", type=int, help="Output sample rate, e.g. 48000")
    p.add_argument("--ffmpeg", help="Path to ffmpeg binary (optional if on PATH)")
    p.add_argument(
        "--no-overwrite", action="store_true", help="Do not overwrite output file"
    )
    p.add_argument(
        "-v", "--verbose", action="store_true", help="Print ffmpeg command and logs"
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) == 0:
        parser.print_help()
        return 0

    args = parser.parse_args(argv)
    try:
        config_overrides = _load_json_mapping(args.config, name="--config")
        tuning_overrides = _load_json_mapping(args.tuning, name="--tuning")
        asmrify(
            args.input,
            args.output,
            preset=args.preset,
            preset_overrides=config_overrides,
            tuning=tuning_overrides,
            tempo=args.tempo,
            denoise=args.denoise,
            binaural=args.binaural,
            whisper=args.whisper,
            triggers=args.triggers,
            target_lufs=args.target_lufs,
            lra=args.lra,
            true_peak=args.true_peak,
            sample_rate=args.sample_rate,
            ffmpeg=args.ffmpeg,
            overwrite=not args.no_overwrite,
            verbose=args.verbose,
        )
    except Exception as e:
        print(f"audio2asmr: error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
