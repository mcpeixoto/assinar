"""Operate the hidden official app, so that signing happens in the terminal.

The signer types the PIN here and it goes straight into the app's own field, once. It is never stored, logged or sent
anywhere else. The approval stays with the signer: on the phone, or by typing the SMS code.
"""
import getpass
import os
import re
import select
import subprocess
import sys
import time

from . import ax, config
from .errors import AssinarError
from .i18n import t

SIGN_BUTTON = re.compile("Chave Móvel|Mobile Key", re.I)
START_S = 120
QUIET_S = 25  # with no dialog, no message and no signed file for this long, the app has given up
FIELDS = ("AXTextField", "AXCheckBox", "AXRadioButton")


def available():
    return sys.platform == "darwin" and sys.stdin.isatty() and sys.stdout.isatty()


def dialogs():
    """Process ids of the app's PIN, code and progress windows, which run outside the app."""
    r = subprocess.run(["pgrep", "-x", "pteiddialogsQTsrv"], capture_output=True, text=True)
    return [int(p) for p in r.stdout.split()]


def ask():
    """(phone, PIN), asked before the app opens, because it takes the keyboard for a moment."""
    phone = config.load().get("phone") or config.normalise_phone(input(t("ask_phone")))
    pin = getpass.getpass(t("ask_pin"))
    if not re.fullmatch(r"[0-9]{4,8}", pin):
        raise AssinarError("bad_pin")
    return phone, pin


def typed_line():
    """A line the user has finished typing, or None. Never waits."""
    if not select.select([sys.stdin], [], [], 0)[0]:
        return None
    line = os.read(sys.stdin.fileno(), 1024)
    if not line:
        raise EOFError
    return line.decode(errors="replace").strip()


def _title(element):
    return element.get("AXTitle") or ""


class Dialog:
    def __init__(self, pid):
        self.app = ax.Element.application(pid)
        self.app.set("AXHidden", True)
        elements = list(self.app.walk())
        self.fields = [e for e in elements if e.get("AXRole") == "AXTextField"]
        self.country = next((_title(e) for e in elements if e.get("AXRole") == "AXPopUpButton"), None)
        self.confirm = self.cancel = self.sms = None
        for e in elements:
            if e.get("AXRole") == "AXButton":
                name = _title(e).casefold()
                kind = "confirm" if name.startswith("confirm") else "cancel" if name.startswith("cancel") else "sms"
                setattr(self, kind, e)

    @property
    def kind(self):
        if self.cancel is None:
            return "loading"
        return {0: "progress", 1: "code"}.get(len(self.fields), "pin")

    def submit(self, *values):
        """Fill the fields and confirm, but only if the app really took every value."""
        for field, value in zip(self.fields, values, strict=True):
            field.set("AXValue", value)
        deadline = time.monotonic() + 5
        while not self.confirm.get("AXEnabled"):
            if time.monotonic() > deadline:
                raise AssinarError("app_changed")
            time.sleep(0.1)
        shown = self.fields[0].get("AXValue") or ""
        if len(self.fields) == 2 and shown != values[0] or not self.confirm.press():
            raise AssinarError("app_changed")


class Session:
    """Drives one run of the app. `start` opens the PIN window; `step` is then called until the files are signed."""

    def __init__(self, phone, pin, say):
        self.phone, self.pin, self.say = phone, pin, say
        self.handled, self.older, self.before = {}, set(), set()
        self.coded = self.waiting = False
        self.pid = self.app = self.quiet_since = None

    def start(self, process):
        self.older = set(dialogs())
        self.pid, self.app = process.pid, ax.Element.application(process.pid)
        self.say(t("t_opening"))
        button = self._button(process)
        self.before = self._texts()
        self.app.set("AXHidden", False)
        try:
            self._press(button)
        finally:
            self.app.set("AXHidden", True)
        self.quiet_since = time.monotonic()

    def _button(self, process):
        deadline = time.monotonic() + START_S
        while process.poll() is None and time.monotonic() < deadline:
            self.app.set("AXHidden", True)
            for e in self.app.walk():
                if e.get("AXRole") == "AXButton" and SIGN_BUTTON.search(_title(e)) and e.get("AXEnabled"):
                    return e
            time.sleep(0.3)
        raise AssinarError("app_closed" if process.poll() is not None else "app_changed")

    def _settings(self):
        return {_title(e): e.get("AXValue") for e in self.app.walk() if e.get("AXRole") in FIELDS}

    def _press(self, button):
        """The app ignores accessibility clicks on this button, so reach it with Tab and press Return."""
        before = self._settings()
        for _ in range(80):
            if not self.app.get("AXFrontmost"):
                self.app.set("AXFrontmost", True)
                time.sleep(0.2)
            if button.get("AXFocused"):
                break
            ax.type_key(self.pid, ax.TAB)
            time.sleep(0.06)
        else:
            raise AssinarError("app_changed")
        after = self._settings()
        if any(after[k] != v for k, v in before.items() if k in after):
            raise AssinarError("keys_mixed")  # something typed meanwhile landed in the app
        ax.type_key(self.pid, ax.RETURN)

    def _texts(self):
        texts = []
        for e in self.app.walk():
            if e.get("AXRole") in ("AXStaticText", "AXLink", "AXGroup"):
                texts += [e.get(k) for k in ("AXTitle", "AXValue") if isinstance(e.get(k), str)]
        return {re.sub(r"<[^>]+>", " ", x).strip() for x in texts} - {""}

    def step(self):
        open_now = [p for p in dialogs() if p not in self.older]
        for pid in open_now:
            self._handle(pid)
        if open_now:
            self.quiet_since = time.monotonic()
        else:
            if self.waiting:
                self.waiting = False
                self.say(t("t_finishing"))
            self._look_for_errors()

    def _handle(self, pid):
        if self.handled.get(pid) == "code":
            self._read_code(pid)
            return
        if self.handled.get(pid) in ("pin", "progress"):
            return
        dialog = Dialog(pid)
        if dialog.kind == "loading":
            return
        self.handled[pid] = dialog.kind
        if dialog.kind == "pin":
            if self.pin is None:
                raise AssinarError("app_changed")  # never try a PIN twice: wrong ones lock the key
            if not (dialog.country or "").startswith("+351"):
                raise AssinarError("app_changed")
            pin, self.pin = self.pin, None
            dialog.submit(self.phone, pin)
        elif dialog.kind == "code":
            self.say(t("t_code_sms" if self.coded else "t_approve"))
            self.waiting = True

    def _read_code(self, pid):
        line = typed_line()
        if not line:
            return
        dialog = Dialog(pid)
        if dialog.kind != "code":
            return  # approved on the phone meanwhile
        if re.fullmatch(r"[0-9]{6}", line):
            self.waiting = False
            self.handled[pid] = "progress"
            dialog.submit(line)
        elif line.casefold() == "s" and dialog.sms and dialog.sms.get("AXEnabled") and dialog.sms.press():
            self.coded, self.waiting = True, False
            self.handled[pid] = "progress"
        else:
            self.say(t("t_code_help"))

    def _look_for_errors(self):
        """Once the windows are gone the app shows its verdict in the main window. Files still win over words."""
        quiet = time.monotonic() - self.quiet_since
        if self.pin is None and quiet > 4:
            message = " ".join(sorted(self._texts() - self.before, key=len))
            if message:
                raise AssinarError("app_says", message=message)
        if quiet > QUIET_S:
            raise AssinarError("app_silent")

    def close(self):
        """Cancel whatever is still open, so that no request is left waiting for approval."""
        self.pin = None
        for pid in dialogs():
            if pid not in self.older:
                dialog = Dialog(pid)
                if dialog.cancel:
                    dialog.cancel.press()
