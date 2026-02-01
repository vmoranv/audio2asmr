from __future__ import annotations

PRESET_OVERRIDES: dict[str, dict[str, float]] = {
    # General-purpose, subtle.
    "light": {
        "tempo": 1.0,
        "denoise": 0.35,
        "binaural": 0.55,
        "whisper": 0.20,
        "triggers": 0.0,
        "target_lufs": -24.0,
    },
    # More stereo movement / width.
    "binaural": {
        "tempo": 1.0,
        "denoise": 0.35,
        "binaural": 0.90,
        "whisper": 0.20,
        "triggers": 0.0,
        "target_lufs": -24.0,
    },
    # Quieter + slower pacing for sleep.
    "sleep": {
        "tempo": 0.92,
        "denoise": 0.55,
        "binaural": 0.65,
        "whisper": 0.10,
        "triggers": 0.0,
        "target_lufs": -26.0,
    },
    # Brighter, more "close-mic" coloration.
    "whisper": {
        "tempo": 1.0,
        "denoise": 0.40,
        "binaural": 0.50,
        "whisper": 0.75,
        "triggers": 0.0,
        "target_lufs": -24.0,
    },
    # Adds a subtle synthetic trigger layer (velvet noise taps).
    "triggers": {
        "tempo": 1.0,
        "denoise": 0.35,
        "binaural": 0.70,
        "whisper": 0.20,
        "triggers": 0.18,
        "target_lufs": -24.0,
    },
}


def known_presets() -> list[str]:
    return sorted(PRESET_OVERRIDES.keys())


def preset_overrides(name: str) -> dict[str, float]:
    try:
        return PRESET_OVERRIDES[name]
    except KeyError as e:
        raise KeyError(
            f"Unknown preset: {name}. Choose one of: {', '.join(known_presets())}"
        ) from e
