"""Build script for packaging OpenClipboard into a standalone Windows executable via PyInstaller."""

from pathlib import Path
import subprocess
import sys


def build() -> int:
    project_root = Path(__file__).resolve().parent.parent
    entry_script = project_root / "run.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name",
        "OpenClipboard",
        "--paths",
        str(project_root / "src"),
        "--hidden-import",
        "cryptography.hazmat.primitives.kdf.argon2",
        str(entry_script),
    ]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(project_root))


if __name__ == "__main__":
    sys.exit(build())
