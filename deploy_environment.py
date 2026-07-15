from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PYTHON = APP_DIR / ".venv" / "Scripts" / "python.exe"
LOG_PATH = APP_DIR / "deploy_environment.log"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(f"[{stamp}] {message}\n")


def run_step(command: list[str], env: dict[str, str]) -> int:
    log("RUN " + " ".join(command))
    proc = subprocess.run(
        command,
        cwd=str(APP_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
        check=False,
    )
    log(proc.stdout.strip() or "(no output)")
    log(f"EXIT {proc.returncode}")
    return proc.returncode


def main() -> int:
    env = os.environ.copy()
    license_key = profile_manager.load_license_key(APP_DIR)
    if license_key:
        env["CLOAKBROWSER_LICENSE_KEY"] = license_key
        log("Edition detected: Pro license key saved.")
    else:
        log("Edition detected: free mode.")

    commands = [
        [str(PYTHON), "-m", "pip", "install", "--upgrade", "cloakbrowser[geoip,serve]"],
        [str(PYTHON), "-m", "cloakbrowser", "install"],
    ]
    for command in commands:
        code = run_step(command, env)
        if code != 0:
            return code
    log("Deployment finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
