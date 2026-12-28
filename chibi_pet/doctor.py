"""Environment readiness checker for runtime and Gemini Forge CLI."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from typing import List, Tuple


def _check_mod(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError):
        return False


def run_doctor() -> int:
    rows: List[Tuple[str, bool, str]] = []
    rows.append(("Python >= 3.10", sys.version_info >= (3, 10), f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"))
    rows.append(("PyQt5 (runtime)", _check_mod("PyQt5"), "pip install -r requirements.txt"))
    rows.append(("google-genai (forge)", _check_mod("google.genai"), "pip install -r requirements-forge.txt"))
    rows.append(("Pillow (forge)", _check_mod("PIL"), "pip install -r requirements-forge.txt"))
    rows.append(("numpy + scipy (forge)", _check_mod("numpy") and _check_mod("scipy"), "pip install -r requirements-forge.txt"))
    rows.append(("GEMINI_API_KEY env", bool(os.environ.get("GEMINI_API_KEY")), "set before running `forge`"))

    if sys.platform == "darwin":
        rows.append(("macOS screencapture", shutil.which("screencapture") is not None, "built-in /usr/sbin/screencapture"))
    elif sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        gi_ok = _check_mod("gi")
        gst_ok = shutil.which("gst-launch-1.0") is not None
        rows.append(("Linux Wayland PipeWire (gi/gst)", gi_ok and gst_ok, "install python3-gi gstreamer1.0-pipewire"))
    else:
        rows.append(("Screen capture backend", True, "Qt QScreen.grabWindow(0)"))

    print("ChibiPet Forge — Environment Doctor")
    print("-" * 52)
    for label, ok, hint in rows:
        badge = "[OK]  " if ok else "[MISS]"
        suffix = "" if ok else f"  -> {hint}"
        print(f"{badge} {label:<32}{suffix}")
    return 0
