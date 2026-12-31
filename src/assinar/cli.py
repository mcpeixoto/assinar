"""Command line. Commands and options have an English and a Portuguese name; both always work."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, app, ax, config, i18n, signing, terminal, vault, verify
from .errors import AssinarError
from .i18n import t

COMMANDS = {"sign": "assinar", "verify": "verificar", "doctor": "diagnostico", "config": "definicoes"}


def _peek_lang(argv):
    for i, arg in enumerate(argv):
        if arg.startswith("--lang="):
            return arg[7:]
        if arg == "--lang" and i + 1 < len(argv):
            return argv[i + 1]
    return None


def _parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-h", "--help", "--ajuda", action="help", help=t("h_help"))
    common.add_argument("--lang", choices=i18n.LANGS, default=argparse.SUPPRESS, help=t("h_lang"))
    p = argparse.ArgumentParser(prog="assinar", description=t("about"), epilog=t("h_default"), parents=[common],
                                add_help=False)
    p.add_argument("--version", action="version", version=f"assinar {__version__}", help=t("h_version"))
    sub = p.add_subparsers(dest="command", title=t("h_commands"), metavar="", required=True)

    def add(name):
        return sub.add_parser(name, aliases=[COMMANDS[name]], help=t(f"h_{name}"), description=t(f"h_{name}"),
                              parents=[common], add_help=False)

    s = add("sign")
    s.set_defaults(run=run_sign)
    s.add_argument("paths", nargs="+", metavar="PDF", help=t("h_paths"))
    s.add_argument("-r", "--recursive", "--subpastas", action="store_true", help=t("h_recursive"))
    s.add_argument("-o", "-d", "--output", "--destino", dest="output", metavar="DIR", type=Path, help=t("h_output"))
    s.add_argument("-m", "--reason", "--motivo", dest="reason", metavar="TEXT", default="", help=t("h_reason"))
    s.add_argument("-l", "--location", "--local", dest="location", metavar="TEXT", default="", help=t("h_location"))
    s.add_argument("-t", "--timestamp", "--selo", dest="timestamp", action="store_true", help=t("h_timestamp"))
    s.add_argument("-w", "--window", "--janela", dest="window", action="store_true", help=t("h_window"))
    s.add_argument("-n", "--dry-run", "--ver", dest="dry_run", action="store_true", help=t("h_dry"))
    s.add_argument("--json", action="store_true", help=t("h_json"))

    v = add("verify")
    v.set_defaults(run=run_verify)
    v.add_argument("paths", nargs="+", metavar="PDF", help=t("h_paths"))
    v.add_argument("-r", "--recursive", "--subpastas", action="store_true", help=t("h_recursive"))
    v.add_argument("--json", action="store_true", help=t("h_json"))

    add("doctor").set_defaults(run=run_doctor)

    c = add("config")
    c.set_defaults(run=run_config)
    c.add_argument("--setup", "--configurar", dest="setup", action="store_true", help=t("h_setup"))
    c.add_argument("--forget-pin", "--apagar-pin", dest="forget_pin", action="store_true", help=t("h_forget_pin"))
    c.add_argument("--set-phone", "--guardar-numero", dest="set_phone", action="store_true", help=t("h_set_phone"))
    c.add_argument("--forget-phone", "--apagar-numero", dest="forget_phone", action="store_true",
                   help=t("h_forget_phone"))
    c.add_argument("--set-lang", "--guardar-lingua", dest="set_lang", choices=i18n.LANGS, help=t("h_set_lang"))
    return p


def _with_default_command(argv):
    """`assinar file.pdf` means `assinar sign file.pdf`. A file named like a command needs ./ in front."""
    known = set(COMMANDS) | set(COMMANDS.values())
    top_level = {"-h", "--help", "--ajuda", "--version"}
    rest = list(argv)
    head = []
    while rest and rest[0].startswith("--lang"):
        head.append(rest.pop(0))
        if head[-1] == "--lang" and rest:
            head.append(rest.pop(0))
    if not rest:
        return head + ["--help"]
    return argv if rest[0] in known | top_level else head + ["sign"] + rest


def _clipboard(text):
    tool = shutil.which("pbcopy")
    return bool(tool) and subprocess.run([tool], input=text, text=True).returncode == 0


def run_sign(o):
    say = (lambda *_: None) if o.json else (lambda text: print(text, flush=True))
    pdfs = signing.collect(o.paths, o.recursive)
    if not pdfs:
        raise AssinarError("nothing")
    output = (o.output.expanduser().resolve() if o.output else signing.default_output(o.paths))
    todo, done = signing.plan(pdfs, output)
    width = max(len(t(k)) for k in ("already", "to_sign", "output")) + 2
    for pdf in done:
        say(f"{t('already'):<{width}}{pdf.name}")
    for pdf in todo:
        say(f"{t('to_sign'):<{width}}{pdf.name}")
    say(f"{t('output'):<{width}}{output}")

    failures, leftovers = {}, None
    if todo and not o.dry_run:
        signing.check(todo)
        program = app.executable()
        if not program:
            raise AssinarError("no_app")
        if app.running():
            raise AssinarError("app_open")
        session = None
        if terminal.available() and not o.window and not o.json:
            if not ax.trusted():
                raise AssinarError("no_access")
            say("")
            session = terminal.Session(*terminal.credentials(len(todo), say), say)
        else:
            say(t("steps"))
            phone = config.load().get("phone")
            if phone and _clipboard(phone):
                say(t("phone_copied"))
        failures, leftovers = signing.sign(todo, program, o.reason, o.location, o.timestamp, session=session)
        for pdf, target in todo.items():
            if pdf in failures:
                key, values = failures[pdf]
                say(f"{t('failed')}  {pdf.name}: {t(key, **values)}")
            else:
                say(f"{t('ok')}  {target}")
        if leftovers:
            say(t("leftovers", path=leftovers))
    if o.json:
        def status(pdf):
            if pdf in done:
                return "already_signed"
            if o.dry_run:
                return "to_sign"
            return failures[pdf][0] if pdf in failures else "signed"
        print(json.dumps([{"file": str(p), "output": str(target), "status": status(p)}
                          for p, target in {**done, **todo}.items()], ensure_ascii=False, indent=2))
    return 1 if failures else 0


def run_verify(o):
    # Explicit folders are read as they are, so `verify signed/` works; `signed` is only skipped below them.
    pdfs = [p for p, _ in signing.collect(o.paths, o.recursive)]
    if not pdfs:
        raise AssinarError("nothing")
    report = {p: verify.signatures(p) for p in pdfs}
    good = all(found and all(s.valid for s in found) for found in report.values())
    if o.json:
        print(json.dumps([{"file": str(p), "signatures": [s.as_dict() for s in found]}
                          for p, found in report.items()], ensure_ascii=False, indent=2))
        return 0 if good else 1
    for pdf, found in report.items():
        print(pdf.name if found else f"{pdf.name}: {t('v_none')}")
        for s in found:
            notes = [t("v_valid" if s.valid else "v_invalid"), s.signer, s.time]
            if s.timestamped:
                notes.append(t("v_timestamped"))
            if not s.whole_document:
                notes.append(t("v_partial"))
            print("  " + " · ".join(n for n in notes if n))
    print(f"\n{t('v_note')}")
    return 0 if good else 1


def run_doctor(_):
    program, tool = app.executable(), verify.pdfsig_path()
    closed = not app.running()
    detail = f"{program} ({app.version()})" if program and sys.platform == "darwin" else program
    rows = [(bool(program), "d_app", detail or t("missing")), (bool(tool), "d_pdfsig", tool or t("missing")),
            (closed, "d_closed", t("yes" if closed else "no"))]
    for good, key, text in rows:
        print(f"{'✓' if good else '✗'} {t(key)}: {text}")
    if sys.platform == "darwin":
        print(f"{'✓' if ax.trusted() else '-'} {t('d_access')}: {t('yes' if ax.trusted() else 'no')}")
    print(f"- {t('d_phone')}: {t('yes' if config.load().get('phone') else 'no')}")
    return 0 if all(r[0] for r in rows) else 1


def run_config(o):
    if o.setup or o.set_phone:
        # Asked for, not taken as an argument, so it stays out of the shell history.
        config.update(phone=config.normalise_phone(input(t("ask_phone"))))
    if o.setup:
        pin = terminal.ask_pin(t("ask_pin_setup"))
        if pin != terminal.ask_pin(t("ask_pin_again")):
            raise AssinarError("pins_differ")
        if not vault.save(pin):
            raise AssinarError("no_enclave")
        print(t("pin_saved"))
    if o.forget_pin:
        vault.forget()
    if o.forget_phone:
        config.update(phone=None)
    if o.set_lang:
        config.update(lang=o.set_lang)
        i18n.use(o.set_lang)
    if o.setup or o.set_phone or o.forget_phone or o.set_lang:
        print(t("saved", path=config.PATH))
    saved = config.load()
    phone = saved.get("phone")
    print(f"{t('c_phone')}: {'•••••• ' + phone[-3:] if phone else t('no')}")
    print(f"PIN: {t('c_pin') if vault.saved() else t('no')}")
    print(f"{t('c_lang')}: {saved.get('lang') or t('c_auto')}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    i18n.use(i18n.detect(_peek_lang(argv)))
    o = _parser().parse_args(_with_default_command(argv))
    try:
        return o.run(o)
    except AssinarError as e:
        print(f"{t('error')}: {t(e.key, **e.values)}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print(f"\n{t('cancelled')}", file=sys.stderr)
        return 130
