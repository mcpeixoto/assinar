"""The terminal mode against a fake app that shows its windows in the order the real one does."""
from types import SimpleNamespace

import pytest

from assinar import ax, cli, config, i18n, terminal, vault
from assinar.errors import AssinarError

PIN = "4321"


class El:
    def __init__(self, role=None, title=None, children=(), on_press=None, **attributes):
        self.a = {"AXRole": role, "AXTitle": title, "AXEnabled": True, **attributes}
        self.children, self.on_press = list(children), on_press

    def move(self, x, y):
        assert x < 0 and y < 0, "the app only works out of sight"

    def get(self, name):
        value = self.a.get(name)
        return value() if callable(value) else value

    def set(self, name, value):
        self.a[name] = value
        return True

    def press(self):
        self.on_press()
        return True

    def walk(self):
        for c in self.children:
            yield c
            yield from c.walk()


class World:
    """pid 1 is the app; the PIN, code and progress windows get pids of their own."""

    def __init__(self):
        self.windows, self.log, self.next = {}, [], 100
        self.last = El("AXCheckBox", "Última", AXValue=0.0, on_press=lambda: self.last.set("AXValue", 1.0))
        self.seal, self.arrows = El("AXGroup", "Arraste o selo de assinatura", AXFocused=False), []
        self.sign = El("AXButton", "Assinar com\nChave Móvel Digital", AXFocused=False)
        self.main = El(children=[El("AXStaticText", AXValue="Assinatura digital"), self.seal, self.last, self.sign])
        self.main.set("AXWindows", [self.main])
        self.stops = [self.seal, self.last, self.sign]

    def application(self, pid):
        return self.main if pid == 1 else self.windows[pid]

    def key(self, pid, code):
        assert pid == 1 and not self.main.get("AXHidden"), "a hidden window gets no keys"
        if code == ax.TAB:
            now = next((i for i, e in enumerate(self.stops) if e.get("AXFocused")), -1)
            for i, e in enumerate(self.stops):
                e.set("AXFocused", i == (now + 1) % len(self.stops))
        elif code == ax.RETURN:
            assert self.sign.get("AXFocused"), "Return only goes to the sign button"
            self.pin_window()
        else:
            assert self.seal.get("AXFocused") and self.last.get("AXValue"), "arrows only move the seal"
            self.arrows.append(code)

    def show(self, *children):
        self.next += 1
        self.windows[self.next] = El(children=children)
        return self.next

    def close(self, event):
        self.log.append(event)
        self.windows.clear()

    def pin_window(self, country="+351 - Portugal"):
        phone, pin = El("AXTextField", AXValue=""), El("AXTextField", AXValue="")
        ready = lambda: bool(phone.get("AXValue") and pin.get("AXValue"))  # noqa: E731
        self.show(El("AXPopUpButton", country), phone, pin,
                  El("AXButton", "CANCELAR", on_press=lambda: self.close("cancelled")),
                  El("AXButton", "CONFIRMAR", AXEnabled=ready,
                     on_press=lambda: self.close(("pin", phone.get("AXValue"), pin.get("AXValue")))))

    def code_window(self):
        code = El("AXTextField", AXValue="")
        self.show(code, El("AXButton", "CANCELAR", on_press=lambda: self.close("cancelled")),
                  El("AXButton", "ENVIAR SMS", on_press=lambda: self.close("sms")),
                  El("AXButton", "CONFIRMAR", on_press=lambda: self.close(("code", code.get("AXValue")))))


@pytest.fixture
def world(monkeypatch, tmp_path):
    w, clock = World(), SimpleNamespace(now=0.0)
    w.clock, w.typed, w.said = clock, [], []
    monkeypatch.setattr(ax.Element, "application", w.application)
    monkeypatch.setattr(ax, "type_key", w.key)
    monkeypatch.setattr(ax, "focus_behind", lambda pid, window: None)
    monkeypatch.setattr(terminal, "KeepFront", lambda: SimpleNamespace(
        start=lambda: None, done=SimpleNamespace(set=lambda: None)))
    monkeypatch.setattr(terminal, "dialogs", lambda: list(w.windows))
    monkeypatch.setattr(terminal, "typed_line", lambda: w.typed.pop(0) if w.typed else None)
    monkeypatch.setattr(terminal.time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(terminal.time, "sleep", lambda s: setattr(clock, "now", clock.now + s))
    monkeypatch.setattr(config, "PATH", tmp_path / "config.json")
    monkeypatch.setenv("ASSINAR_LANG", "en")
    i18n.use("en")
    w.session = terminal.Session("912345678", PIN, w.said.append)
    w.process = SimpleNamespace(pid=1, poll=lambda: None)
    return w


def test_pin_goes_into_the_app_once_and_is_forgotten(world):
    world.session.start(world.process)
    assert world.main.get("AXHidden") is True
    world.session.step()
    assert world.log == [("pin", "912345678", PIN)] and world.session.pin is None
    assert PIN not in " ".join(world.said)
    world.pin_window()
    with pytest.raises(AssinarError, match="app_changed"):
        world.session.step()
    assert len(world.log) == 1


def test_approval_on_the_phone_needs_no_typing(world):
    world.session.start(world.process)
    world.session.step()
    world.code_window()
    world.session.step()
    world.session.step()
    assert world.said[-1] == i18n.t("t_approve")
    world.windows.clear()
    world.session.step()
    assert world.said[-1] == i18n.t("t_finishing")


def test_sms_then_code(world):
    world.session.start(world.process)
    world.session.step()
    world.code_window()
    world.typed = ["12", "s"]
    for _ in range(3):
        world.session.step()
    assert i18n.t("t_code_help") in world.said and world.log[-1] == "sms"
    world.code_window()
    world.typed = ["123456"]
    world.session.step()
    world.session.step()
    assert i18n.t("t_code_sms") in world.said and world.log[-1] == ("code", "123456")


def test_the_apps_own_error_is_shown(world):
    world.session.start(world.process)
    world.session.step()
    world.main.children.append(El("AXLink", "PIN incorreto.<br>Contacte o suporte"))
    world.clock.now += 5
    with pytest.raises(AssinarError) as e:
        world.session.step()
    assert e.value.key == "app_says" and "PIN incorreto." in e.value.values["message"]


def test_silence_ends_with_an_error(world):
    world.session.start(world.process)
    world.session.step()
    world.clock.now += terminal.QUIET_S + 1
    with pytest.raises(AssinarError, match="app_silent"):
        world.session.step()


def test_the_seal_goes_to_the_bottom_of_the_last_page(world):
    world.session.start(world.process)
    assert world.last.get("AXValue") == 1.0
    assert world.arrows.count(ax.DOWN) == terminal.TO_THE_EDGE and world.arrows[-1] == ax.RIGHT


def test_the_keyboard_goes_back_to_whoever_had_it(monkeypatch):
    front, given = iter([7, 7, 50, 7, 8, 51]), []
    paths = {50: "/x/eidguiV2", 51: "/x/pteiddialogsQTsrv"}
    keep = terminal.KeepFront()
    monkeypatch.setattr(terminal, "_path", lambda pid: paths.get(pid, "/x/Editor"))
    monkeypatch.setattr(ax, "set_front", given.append)

    def front_pid():
        try:
            return next(front)
        except StopIteration:
            keep.done.set()
            return 8
    monkeypatch.setattr(ax, "front_pid", front_pid)
    keep.run()
    assert given == [7, 8]


def test_closing_cancels_a_pending_request(world):
    world.session.start(world.process)
    world.session.step()
    world.code_window()
    world.session.close()
    assert world.log[-1] == "cancelled" and world.session.pin is None


@pytest.mark.parametrize("pin", ["", "123", "123456789", "12a4"])
def test_a_malformed_pin_is_refused(world, monkeypatch, pin):
    config.update(phone="912345678")
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: pin)
    with pytest.raises(AssinarError, match="bad_pin"):
        terminal.credentials(1, world.said.append)


class FakeEnclave:
    allowed = True

    def new_key(self):
        return "key", b"handle"

    def encrypt(self, key, raw):
        return raw[::-1]

    def decrypt(self, handle, sealed, prompt):
        assert handle == b"handle"
        return sealed[::-1] if self.allowed else None


@pytest.fixture
def enclave(monkeypatch):
    monkeypatch.setattr(vault, "_Security", FakeEnclave)
    monkeypatch.setattr(vault, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(FakeEnclave, "allowed", True)


def test_setup_once_then_only_touch_id(world, enclave, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "912 345 678")
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: PIN)
    assert cli.main(["config", "--setup"]) == 0
    assert PIN not in capsys.readouterr().out and PIN not in vault.path().read_text()
    assert vault.path().stat().st_mode & 0o777 == 0o600
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: pytest.fail("asked for the PIN"))
    assert terminal.credentials(2, world.said.append) == ("912345678", PIN)
    assert cli.main(["config", "--forget-pin"]) == 0 and not vault.saved()


def test_setup_refuses_two_different_pins(world, enclave, monkeypatch):
    answers = iter(["1111", "2222"])
    monkeypatch.setattr("builtins.input", lambda _: "912345678")
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: next(answers))
    assert cli.main(["config", "--setup"]) == 2 and not vault.saved()


def test_without_the_fingerprint_the_pin_is_typed(world, enclave, monkeypatch):
    vault.save(PIN)
    config.update(phone="912345678")
    monkeypatch.setattr(FakeEnclave, "allowed", False)
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: "9999")
    assert terminal.credentials(1, world.said.append) == ("912345678", "9999")


def test_a_rejected_pin_is_forgotten(world, enclave):
    vault.save(PIN)
    world.session.start(world.process)
    world.session.step()
    world.main.children.append(El("AXLink", "O PIN está incorreto."))
    world.clock.now += 5
    with pytest.raises(AssinarError, match="app_says"):
        world.session.step()
    assert not vault.saved()
