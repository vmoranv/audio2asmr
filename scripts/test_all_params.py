from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Case:
    name: str
    cmd: list[str]
    expect_code: int = 0
    output: Path | None = None


def _project_root() -> Path:
    # scripts/test_all_params.py -> project root
    return Path(__file__).resolve().parents[1]


def _subprocess_env(root: Path) -> dict[str, str]:
    # Allow `python -m audio2asmr` to work without requiring `pip install -e .`.
    env = dict(os.environ)
    src = str(root / "src")
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _run_case(case: Case, *, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(case.cmd, text=True, capture_output=True, env=env)
    ok = proc.returncode == case.expect_code
    status = "OK" if ok else "FAIL"
    print(f"[{status}] {case.name} (exit={proc.returncode}, expected={case.expect_code})")
    if not ok:
        if proc.stdout.strip():
            print(proc.stdout)
        if proc.stderr.strip():
            print(proc.stderr, file=sys.stderr)
        raise SystemExit(1)
    return proc


def _assert_output_file(path: Path, *, min_bytes: int = 100_000) -> None:
    if not path.exists():
        raise SystemExit(f"Missing output file: {path}")
    size = path.stat().st_size
    if size < min_bytes:
        raise SystemExit(f"Output file too small: {path} ({size} bytes)")


def _ffprobe_info(path: Path) -> dict[str, object]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=sample_rate,channels:format=duration",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "ffprobe failed")

    data = json.loads(proc.stdout)
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    return {
        "sample_rate": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "duration": float(fmt.get("duration") or 0.0),
    }


def main() -> int:
    root = _project_root()
    env = _subprocess_env(root)

    input_path = root / "raw_audio" / "All of Me - John Legend.mp3"
    if not input_path.exists():
        raise SystemExit(f"Input file not found: {input_path}")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg not found on PATH (expected `ffmpeg -version` to work)")

    out_dir = root / "out" / "param_tests"
    out_dir.mkdir(parents=True, exist_ok=True)

    python = sys.executable

    # Measure input duration once (used by tempo assertions).
    input_info = _ffprobe_info(input_path)

    cases: list[Case] = [
        Case(
            name="help_no_args",
            cmd=[python, "-m", "audio2asmr"],
            expect_code=0,
        ),
        Case(
            name="help_flag",
            cmd=[python, "-m", "audio2asmr", "-h"],
            expect_code=0,
        ),
    ]

    for preset in ["light", "binaural", "sleep", "whisper", "triggers"]:
        out_file = out_dir / f"preset_{preset}.mp3"
        cases.append(
            Case(
                name=f"preset_{preset}",
                cmd=[
                    python,
                    "-m",
                    "audio2asmr",
                    str(input_path),
                    "-o",
                    str(out_file),
                    "--preset",
                    preset,
                ],
                expect_code=0,
                output=out_file,
            )
        )

    config_only_out = out_dir / "config_only.mp3"
    cases.append(
        Case(
            name="config_only_overrides",
            cmd=[
                python,
                "-m",
                "audio2asmr",
                str(input_path),
                "-o",
                str(config_only_out),
                "--preset",
                "light",
                "--config",
                json.dumps(
                    {
                        "sample_rate": 44100,
                        "target_lufs": -26,
                    }
                ),
            ],
            expect_code=0,
            output=config_only_out,
        )
    )

    full_out = out_dir / "full_options.mp3"
    cases.append(
        Case(
            name="full_options_all_flags",
            cmd=[
                python,
                "-m",
                "audio2asmr",
                str(input_path),
                "-o",
                str(full_out),
                "--preset",
                "sleep",
                "--config",
                json.dumps(
                    {
                        # Ensure flags override config.
                        "sample_rate": 48000,
                    }
                ),
                "--tuning",
                json.dumps(
                    {
                        "limiter_limit": 0.96,
                    }
                ),
                "--tempo",
                "0.92",
                "--denoise",
                "0.6",
                "--binaural",
                "0.8",
                "--whisper",
                "0.4",
                "--triggers",
                "0.1",
                "--target-lufs",
                "-26",
                "--lra",
                "6",
                "--true-peak",
                "-2",
                "--sample-rate",
                "44100",
                "--ffmpeg",
                ffmpeg,
                "-v",
            ],
            expect_code=0,
            output=full_out,
        )
    )

    invalid_json_out = out_dir / "invalid_tuning_key.mp3"
    cases.append(
        Case(
            name="invalid_tuning_key_should_fail",
            cmd=[
                python,
                "-m",
                "audio2asmr",
                str(input_path),
                "-o",
                str(invalid_json_out),
                "--preset",
                "light",
                "--tuning",
                "{\"no_such_key\": 1}",
            ],
            expect_code=1,
            output=None,
        )
    )

    no_overwrite_out = out_dir / "no_overwrite.mp3"
    cases.append(
        Case(
            name="create_for_no_overwrite",
            cmd=[
                python,
                "-m",
                "audio2asmr",
                str(input_path),
                "-o",
                str(no_overwrite_out),
                "--preset",
                "light",
            ],
            expect_code=0,
            output=no_overwrite_out,
        )
    )
    cases.append(
        Case(
            name="no_overwrite_should_not_modify",
            cmd=[
                python,
                "-m",
                "audio2asmr",
                str(input_path),
                "-o",
                str(no_overwrite_out),
                "--preset",
                "light",
                "--no-overwrite",
            ],
            expect_code=0,
            output=no_overwrite_out,
        )
    )

    report: dict[str, object] = {
        "input": str(input_path),
        "ffmpeg": ffmpeg,
        "input_info": input_info,
        "cases": [],
    }

    no_overwrite_before: tuple[int, int] | None = None

    for case in cases:
        if case.name == "no_overwrite_should_not_modify" and case.output is not None:
            st = case.output.stat()
            no_overwrite_before = (st.st_mtime_ns, st.st_size)

        proc = _run_case(case, env=env)
        case_report: dict[str, object] = {
            "name": case.name,
            "returncode": proc.returncode,
            "expected": case.expect_code,
        }
        if proc.stdout.strip():
            case_report["stdout_head"] = proc.stdout.splitlines()[:8]
        if proc.stderr.strip():
            case_report["stderr_head"] = proc.stderr.splitlines()[:12]

        if case.output is not None:
            _assert_output_file(case.output)
            out_info = _ffprobe_info(case.output)
            case_report["output"] = str(case.output)
            case_report["output_info"] = out_info

            # Basic sanity checks: stereo output, sample rate honored.
            if out_info["channels"] != 2:
                raise SystemExit(f"{case.name}: expected stereo output, got channels={out_info['channels']}")

            if case.name == "full_options_all_flags":
                if out_info["sample_rate"] != 44100:
                    raise SystemExit(
                        f"{case.name}: expected sample_rate=44100, got sample_rate={out_info['sample_rate']}"
                    )
                if out_info["duration"] <= float(input_info["duration"]) * 1.05:
                    raise SystemExit(
                        f"{case.name}: expected duration to increase with tempo=0.92 "
                        f"(in={input_info['duration']}, out={out_info['duration']})"
                    )
            if case.name == "config_only_overrides":
                if out_info["sample_rate"] != 44100:
                    raise SystemExit(
                        f"{case.name}: expected sample_rate=44100, got sample_rate={out_info['sample_rate']}"
                    )
            if case.name == "no_overwrite_should_not_modify":
                if no_overwrite_before is None:
                    raise SystemExit(f"{case.name}: internal error: missing baseline stat")
                before_mtime_ns, before_size = no_overwrite_before
                st_after = case.output.stat()
                if st_after.st_mtime_ns != before_mtime_ns or st_after.st_size != before_size:
                    raise SystemExit(
                        f"{case.name}: expected output file to not change, but it was modified: {case.output}"
                    )
                no_overwrite_before = None

        report["cases"].append(case_report)

    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote report: {report_path}")
    print("All parameter tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
