"""The terminal mode against a fake app that shows its windows in the order the real one does."""
from types import SimpleNamespace

import pytest

from assinar import ax, config, i18n, terminal
from assinar.errors import AssinarError

PIN = "4321"


class El:
    def __init__(self, role=None, title=None, children=(), on_press=None, **attributes):
        self.a = {"AXRole": role, "AXTitle": title, "AXEnabled": True, **attributes}
        self.children, self.on_press = list(children), on_press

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
        self.reason = El("AXTextField", "Motivo?", AXValue="")
        self.sign = El("AXButton", "Assinar com\nChave Móvel Digital", AXFocused=False)
        self.main = El(children=[El("AXStaticText", AXValue="Assinatura digital"), self.reason, self.sign])
        self.tabs = 0

    def application(self, pid):
        return self.main if pid == 1 else self.windows[pid]

    def key(self, pid, code):
        assert pid == 1 and self.main.get("AXFrontmost")
        if code == ax.TAB:
            self.tabs += 1
            self.sign.set("AXFocused", self.tabs == 3)
        else:
            assert self.sign.get("AXFocused"), "Return only goes to the sign button"
            self.pin_window()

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
    monkeypatch.setattr(terminal, "dialogs", lambda: list(w.windows))
    monkeypatch.setattr(terminal, "typed_line", lambda: w.typed.pop(0) if w.typed else None)
    monkeypatch.setattr(terminal.time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(terminal.time, "sleep", lambda s: setattr(clock, "now", clock.now + s))
    monkeypatch.setattr(config, "PATH", tmp_path / "config.json")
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


def test_stray_typing_in_the_app_stops_before_signing(world):
    original = world.key

    def noisy(pid, code):
        world.reason.set("AXValue", "x")
        original(pid, code)
    ax.type_key = noisy
    with pytest.raises(AssinarError, match="keys_mixed"):
        world.session.start(world.process)
    assert not world.windows and world.main.get("AXHidden") is True


def test_closing_cancels_a_pending_request(world):
    world.session.start(world.process)
    world.session.step()
    world.code_window()
    world.session.close()
    assert world.log[-1] == "cancelled" and world.session.pin is None


@pytest.mark.parametrize("pin", ["", "123", "123456789", "12a4"])
def test_a_malformed_pin_is_refused_before_the_app_opens(world, monkeypatch, pin):
    config.update(phone="912345678")
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _: pin)
    with pytest.raises(AssinarError, match="bad_pin"):
        terminal.ask()
