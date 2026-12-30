import json
import string
from pathlib import Path

import pytest

from assinar import app, cli, config, i18n, signing, verify
from assinar.errors import AssinarError

SIG = b"\nSIGNATURE"
PDF = b"%PDF-1.7 x"


def fake_signatures(pdf):
    """Each marker counts as one signature; BAD makes them invalid and STAMP adds a timestamp."""
    data = pdf.read_bytes()
    one = verify.Signature("Ana", "Dec 17 2026", b"BAD" not in data, True, b"STAMP" in data)
    return [one] * data.count(SIG)


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(signing, "WORK_DIR", tmp_path / "work")
    monkeypatch.setattr(config, "PATH", tmp_path / "config" / "config.json")
    monkeypatch.setattr(signing, "defect", verify.defect)
    monkeypatch.setattr(verify, "signatures", fake_signatures)
    monkeypatch.setattr(app, "running", lambda: False)
    monkeypatch.setattr(app, "executable", lambda: Path("/app"))
    monkeypatch.setattr(cli, "_clipboard", lambda text: True)
    monkeypatch.setenv("ASSINAR_LANG", "en")
    i18n.use("en")


def pdf(folder, name, data=PDF):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / name).write_bytes(data)
    return (folder / name).resolve()


class FakeApp:
    """Stands in for the official app: signs its inputs and names them the way the real one does."""

    def __init__(self, adds=SIG, only=None, closes=False):
        self.adds, self.only, self.closes, self.code, self.cmd = adds, only, closes, None, None

    def __call__(self, cmd, **_):
        self.cmd = cmd
        out = Path(cmd[cmd.index("-d") + 1])
        for p in [Path(c) for c in cmd if c.endswith(".pdf")][: self.only]:
            (out / f"{p.stem}_signed.pdf").write_bytes(p.read_bytes() + self.adds)
        if self.closes:
            self.code = 0
        return self

    def poll(self):
        return self.code

    def terminate(self):
        self.code = 0

    def wait(self, timeout=None):
        return 0


def run(pdfs, out, fake, **k):
    todo, _ = signing.plan([(p, Path(p.name)) for p in pdfs], out)
    return signing.sign(todo, "/app", launch=fake, interval=0, settle=0, **k)


# signing

def test_signs_a_batch_and_keeps_the_original_names(tmp_path):
    ps = [pdf(tmp_path / "in", "Proposta de Preço.pdf"), pdf(tmp_path / "in", "Proposta de Preco.pdf")]
    fake = FakeApp()
    assert run(ps, tmp_path / "out", fake, reason="Bid") == ({}, None)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == sorted(p.name for p in ps)
    names = [Path(c).name for c in fake.cmd if c.endswith(".pdf")]
    assert names == ["Proposta_de_Preco.pdf", "Proposta_de_Preco_2.pdf"]
    assert fake.cmd[fake.cmd.index("-m") + 1] == "Bid" and "--tsa" not in fake.cmd
    assert fake.code == 0 and not list(signing.WORK_DIR.iterdir())


def test_closing_the_app_halfway_delivers_only_what_was_signed(tmp_path):
    ps = [pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "in", "b.pdf")]
    assert run(ps, tmp_path / "out", FakeApp(only=1, closes=True))[0] == {ps[1]: ("not_signed", {})}
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["a.pdf"]


@pytest.mark.parametrize("adds,why", [(b"", "no_new_signature"), (SIG + b"BAD", "invalid")])
def test_a_bad_result_is_never_delivered(tmp_path, adds, why):
    p = pdf(tmp_path / "in", "a.pdf")
    failures, leftovers = run([p], tmp_path / "out", FakeApp(adds, closes=True))
    assert failures[p][0] == why and leftovers.is_dir()
    assert not (tmp_path / "out").exists()


def test_a_requested_timestamp_must_be_there(tmp_path):
    p = pdf(tmp_path / "in", "a.pdf")
    failures, _ = run([p], tmp_path / "out", FakeApp(closes=True), timestamp=True)
    assert failures[p][0] == "no_timestamp"
    assert run([p], tmp_path / "out", FakeApp(SIG + b"STAMP"), timestamp=True)[0] == {}


def test_a_swapped_document_is_caught(tmp_path):
    original, other = pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "s", "a.pdf", b"%PDF other" + SIG)
    assert verify.defect(original, other) == "not_original"


def test_running_again_skips_finished_files_and_never_overwrites(tmp_path):
    p, q = pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "in", "b.pdf")
    out = tmp_path / "out"
    done = pdf(out, "a.pdf", PDF + SIG)
    pairs = [(p, Path("a.pdf")), (q, Path("b.pdf"))]
    assert signing.plan(pairs, out) == ({q: out / "b.pdf"}, {p: done})
    pdf(out, "b.pdf", b"something else")
    for target in (out, p.parent):
        with pytest.raises(AssinarError) as e:
            signing.plan(pairs, target)
        assert e.value.key == "exists"


def test_refuses_name_clashes_encrypted_files_and_big_batches(tmp_path):
    with pytest.raises(AssinarError) as e:
        signing.plan([(pdf(tmp_path / d, "a.pdf"), Path("a.pdf")) for d in "xy"], tmp_path / "out")
    assert e.value.key == "same_name"
    with pytest.raises(AssinarError) as e:
        signing.check({pdf(tmp_path / "x", "c.pdf", b"%PDF /Encrypt"): None})
    assert e.value.key == "encrypted"
    with pytest.raises(AssinarError) as e:
        signing.check(dict.fromkeys(range(101)))
    assert e.value.key == "too_many"


def test_collect(tmp_path):
    root = tmp_path / "in"
    top, deep = pdf(root, "a.PDF"), pdf(root / "sub", "a.pdf")
    pdf(root / "signed", "old.pdf")
    pdf(root, "notes.txt")
    pdf(root, ".hidden.pdf")
    assert signing.collect([root, top]) == [(top, Path("a.PDF"))]
    assert signing.collect([root], recursive=True) == [(top, Path("a.PDF")), (deep, Path("sub/a.pdf"))]
    assert len(signing.collect([root / "signed"])) == 1
    with pytest.raises(AssinarError):
        signing.collect([root / "notes.txt"])


# verification

REPORT = """Digital Signature Info of: x.pdf
Signature #1:
  - Signer Certificate Common Name: ANA SILVA
  - Signing Time: Dec 17 2026 19:16:21
  - Signature Type: ETSI.CAdES.detached
  - Signed Ranges: [0 - 10], [70 - 80]
  - Signature Validation: Signature is Valid.
Signature #2:
  - Signer Certificate Common Name: RUI
  - Signed Ranges: [0 - 80], [90 - 100]
  - Total document signed
  - Signature Validation: Digest Mismatch.
"""


def test_parses_pdfsig_and_ties_the_timestamp_to_its_signature():
    data = b"." * 10 + verify.TIMESTAMP_OID.upper().ljust(60, b"0") + b"." * 30
    one, two = verify.parse(REPORT, data)
    assert one == verify.Signature("ANA SILVA", "Dec 17 2026 19:16:21", True, False, True)
    assert two == verify.Signature("RUI", "", False, True, False)
    assert verify.parse("File 'x.pdf' does not contain any signatures", b"") == []


def test_verify_exit_codes_and_json(tmp_path, capsys):
    good, bad, none = (pdf(tmp_path, n, PDF + d) for n, d in [("g.pdf", SIG), ("b.pdf", SIG + b"BAD"), ("n.pdf", b"")])
    assert cli.main(["verify", str(good)]) == 0 and "valid · Ana" in capsys.readouterr().out
    assert cli.main(["verify", str(bad)]) == 1 and "NOT VALID" in capsys.readouterr().out
    assert cli.main(["verificar", str(none), "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == [{"file": str(none), "signatures": []}]


# command line

def test_plain_files_mean_sign_in_both_languages(tmp_path, capsys):
    p = pdf(tmp_path, "a.pdf")
    assert cli.main([str(p), "--dry-run"]) == 0 and "to sign" in capsys.readouterr().out
    assert cli.main(["--lang", "pt", str(p), "--ver"]) == 0 and "para assinar" in capsys.readouterr().out
    assert cli.main(["assinar", str(p), "--ver", "--lang=pt", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["status"] == "to_sign"


def test_sign_end_to_end(tmp_path, capsys, monkeypatch):
    p = pdf(tmp_path, "a.pdf")
    monkeypatch.setattr(signing.sign, "__defaults__", ("", "", False, FakeApp(closes=True)))
    assert cli.main([str(p)]) == 0
    assert (tmp_path / "signed" / "a.pdf").read_bytes() == PDF + SIG
    assert cli.main([str(p), "--json"]) == 0
    assert json.loads(capsys.readouterr().out.split("a.pdf\n", 2)[-1])[0]["status"] == "already_signed"


def test_an_open_app_is_reported_before_anything_is_launched(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(app, "running", lambda: True)
    assert cli.main([str(pdf(tmp_path, "a.pdf")), "--lang", "pt"]) == 2
    assert "já está aberta" in capsys.readouterr().err
    assert cli.main(["doctor"]) == 1


@pytest.mark.parametrize("args", [[], ["--help"], ["--lang", "pt"], ["sign", "-h"], ["config", "--ajuda"]])
def test_help_works(args):
    with pytest.raises(SystemExit) as e:
        cli.main(args)
    assert e.value.code == 0


# settings and language

def test_saves_the_phone_number_privately_and_shows_it_masked(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "+351 912 345-678")
    assert cli.main(["config", "--set-phone", "--set-lang", "pt"]) == 0
    assert config.load() == {"phone": "912345678", "lang": "pt"}
    assert config.PATH.stat().st_mode & 0o777 == 0o600
    assert "912345678" not in capsys.readouterr().out
    assert cli.main(["config", "--forget-phone"]) == 0 and config.load() == {"lang": "pt"}
    for bad in ("1234", "12345678", "212345678"):
        with pytest.raises(AssinarError):
            config.normalise_phone(bad)


def test_language_order(monkeypatch):
    for name in ("ASSINAR_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(i18n, "_macos_language", lambda: "pt")
    monkeypatch.setenv("LANG", "C.UTF-8")
    assert i18n.detect() == "pt"
    monkeypatch.setenv("LANG", "fr_FR.UTF-8")
    assert i18n.detect() == "en"
    config.update(lang="pt")
    assert i18n.detect() == "pt"
    monkeypatch.setenv("ASSINAR_LANG", "en")
    assert i18n.detect() == "en" and i18n.detect("pt") == "pt"


@pytest.mark.parametrize("key", i18n.MESSAGES)
def test_every_message_has_both_languages_with_the_same_fields(key):
    en, pt = i18n.MESSAGES[key]
    fields = [sorted(f for _, f, _, _ in string.Formatter().parse(m) if f) for m in (en, pt)]
    assert en and pt and fields[0] == fields[1]
