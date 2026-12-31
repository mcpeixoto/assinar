"""Operate the hidden official app, so that signing happens in the terminal.

The PIN comes from the signer's keyboard, or from vault.py after Touch ID, and goes into the app's own field once. The
approval stays with the signer: on the phone, or by typing the SMS code.
"""
import ctypes
import getpass
import os
import re
import select
import subprocess
import sys
import threading
import time

from . import ax, config, vault
from .errors import AssinarError
from .i18n import t

SIGN_BUTTON = re.compile("Chave Móvel|Mobile Key", re.I)
LAST_PAGE = re.compile("Última|Last", re.I)
SEAL = re.compile("selo|seal", re.I)
TO_THE_EDGE = 12  # each arrow key moves the seal a tenth of the page, and the app stops it at the edge
OURS = ("/eidguiV2", "/pteiddialogsQTsrv")
OFFSCREEN = -20000
START_S = 300  # a busy Mac can take minutes to open it
QUIET_S = 25  # with no dialog, no message and no signed file for this long, the app has given up


def available():
    return sys.platform == "darwin" and sys.stdin.isatty() and sys.stdout.isatty()


def dialogs():
    """Process ids of the app's PIN, code and progress windows, which run outside the app."""
    r = subprocess.run(["pgrep", "-x", "pteiddialogsQTsrv"], capture_output=True, text=True)
    return [int(p) for p in r.stdout.split()]


def ask_pin(question):
    pin = getpass.getpass(question)
    if not re.fullmatch(r"[0-9]{4,8}", pin):
        raise AssinarError("bad_pin")
    return pin


def credentials(count, say):
    """(phone, PIN) for signing `count` files: the saved ones after Touch ID, or typed."""
    phone = config.load().get("phone")
    if vault.saved():
        pin = vault.unlock(t("touch_id", count=count))
        if pin and phone:
            return phone, pin
        say(t("no_touch_id"))
    phone = phone or config.normalise_phone(input(t("ask_phone")))
    pin = ask_pin(t("ask_pin"))
    if not vault.saved():
        say(t("setup_hint"))
    return phone, pin


def typed_line():
    """A line the user has finished typing, or None. Never waits."""
    if not select.select([sys.stdin], [], [], 0)[0]:
        return None
    line = os.read(sys.stdin.fileno(), 1024)
    if not line:
        raise EOFError
    return line.decode(errors="replace").strip()


def _path(pid):
    buffer = ctypes.create_string_buffer(4096)
    ctypes.CDLL(None).proc_pidpath(pid, buffer, len(buffer))
    return buffer.value.decode(errors="replace")


class KeepFront(threading.Thread):
    """Give the screen and keyboard straight back whenever the app or one of its windows takes them."""

    def __init__(self):
        super().__init__(daemon=True)
        self.user, self.done = None, threading.Event()

    def run(self):
        while not self.done.wait(0.01):
            pid = ax.front_pid()
            if pid == self.user:
                continue
            if not _path(pid).endswith(OURS):
                self.user = pid
            elif self.user:
                ax.set_front(self.user)


def hide(app):
    if app.get("AXHidden") is False:
        app.set("AXHidden", True)


def _title(element):
    return element.get("AXTitle") or ""


class Dialog:
    def __init__(self, pid):
        self.app = ax.Element.application(pid)
        hide(self.app)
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
        self.front = KeepFront()

    def start(self, process):
        self.older = set(dialogs())
        self.pid, self.app = process.pid, ax.Element.application(process.pid)
        self.front.start()
        self.say(t("t_opening"))
        button = self._button(process)
        self.before = self._texts()
        window = (self.app.get("AXWindows") or [None])[0]
        if window is None:
            raise AssinarError("app_changed")
        window.move(OFFSCREEN, OFFSCREEN)  # keys do not reach a hidden window, so it works out of sight instead
        self.app.set("AXHidden", False)
        try:
            self._place_seal(window)
            self._reach(window, button)
            ax.type_key(self.pid, ax.RETURN)
            time.sleep(0.3)
        finally:
            self.app.set("AXHidden", True)
        self.quiet_since = time.monotonic()

    def _button(self, process):
        deadline = time.monotonic() + START_S
        while process.poll() is None and time.monotonic() < deadline:
            hide(self.app)
            found = self._find("AXButton", SIGN_BUTTON)
            if found and found.get("AXEnabled"):
                return found
            time.sleep(0.3)
        raise AssinarError("app_closed" if process.poll() is not None else "app_changed")

    def _find(self, role, title):
        return next((e for e in self.app.walk() if e.get("AXRole") == role and title.search(_title(e))), None)

    def _reach(self, window, element):
        """Move the app's own focus with Tab: it ignores accessibility clicks on buttons."""
        for attempt in range(80):
            if element.get("AXFocused"):
                return
            if attempt % 10 == 0:
                ax.focus_behind(self.pid, window)
                time.sleep(0.2)
            ax.type_key(self.pid, ax.TAB)
            time.sleep(0.06)
        raise AssinarError("app_changed")

    def _place_seal(self, window):
        """Last page, at the bottom, one step in from the left."""
        last, seal = self._find("AXCheckBox", LAST_PAGE), self._find("AXGroup", SEAL)
        if not last or not seal:
            raise AssinarError("app_changed")
        if not last.get("AXValue"):
            last.press()
            time.sleep(1)
            if not last.get("AXValue"):
                raise AssinarError("app_changed")
        self._reach(window, seal)
        for key in [ax.DOWN] * TO_THE_EDGE + [ax.LEFT] * TO_THE_EDGE + [ax.RIGHT]:
            self._reach(window, seal)
            ax.type_key(self.pid, key)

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
                if "PIN" in message:
                    vault.forget()  # a wrong saved PIN must not be sent again: repeated failures lock the key
                raise AssinarError("app_says", message=message)
        if quiet > QUIET_S:
            raise AssinarError("app_silent")

    def close(self):
        """Cancel whatever is still open, so that no request is left waiting for approval."""
        self.pin = None
        self.front.done.set()
        for pid in dialogs():
            if pid not in self.older:
                dialog = Dialog(pid)
                if dialog.cancel:
                    dialog.cancel.press()
