"""User settings. The signature PIN is not one of them: see vault.py."""
import json
import os
import re
from pathlib import Path

from .errors import AssinarError

PATH = Path.home() / ".config/assinar/config.json"
KEYS = ("phone", "lang")


def load():
    try:
        data = json.loads(PATH.read_text())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k in KEYS} if isinstance(data, dict) else {}


def update(**changes):
    """Set the given keys; a value of None removes the key."""
    data = {k: v for k, v in {**load(), **changes}.items() if v is not None}
    PATH.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(data, f)


def normalise_phone(number):
    digits = re.sub(r"^(\+|00)351", "", re.sub(r"[\s-]", "", number))
    if not re.fullmatch(r"9\d{8}", digits):
        raise AssinarError("bad_phone")
    return digits
