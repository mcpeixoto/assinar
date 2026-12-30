"""Everything that knows about the official Autenticação.gov desktop app."""
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

MAC_APP = Path("/Applications/Autenticação.gov.app/Contents")
MAX_FILES = 100  # MAX_CMD_DOCS in the app's source


def executable():
    if sys.platform == "darwin":
        path = MAC_APP / "MacOS/eidguiV2"
        return path if path.exists() else None
    found = shutil.which("eidguiV2")
    return Path(found) if found else None


def version():
    try:
        return plistlib.loads((MAC_APP / "Info.plist").read_bytes()).get("CFBundleShortVersionString", "?")
    except (OSError, ValueError):
        return "?"


def running():
    """A second copy of the app exits and drops its files, so the first one has to be closed."""
    return subprocess.run(["pgrep", "-x", "eidguiV2"], capture_output=True).returncode == 0


def command(program, inputs, out_dir, reason="", location="", timestamp=False):
    c = [str(program), "sign", "-d", str(out_dir)]
    if timestamp:
        c.append("--tsa")
    if reason:
        c += ["-m", reason]
    if location:
        c += ["-l", location]
    return c + [str(p) for p in inputs]
