from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class FFmpegNotFoundError(RuntimeError):
    pass


@dataclass(frozen=True)
class FFmpegResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


def find_ffmpeg(explicit_path: str | Path | None = None) -> str:
    if explicit_path is not None:
        p = Path(explicit_path)
        if p.exists():
            return str(p)
        raise FFmpegNotFoundError(f"ffmpeg not found at: {p}")

    found = shutil.which("ffmpeg")
    if not found:
        raise FFmpegNotFoundError(
            "ffmpeg not found on PATH. Install ffmpeg and ensure `ffmpeg -version` works."
        )
    return found


def run_ffmpeg(
    args: Iterable[str],
    *,
    check: bool = True,
    capture_output: bool = True,
) -> FFmpegResult:
    cmd = list(args)
    proc = subprocess.run(
        cmd,
        text=True,
        capture_output=capture_output,
    )
    result = FFmpegResult(
        args=cmd,
        returncode=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
    )
    if check and result.returncode != 0:
        msg = result.stderr.strip() or f"ffmpeg failed with code {result.returncode}"
        raise RuntimeError(msg)
    return result
