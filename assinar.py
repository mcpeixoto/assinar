#!/usr/bin/env python3
"""Sign PDFs in batch with Chave Móvel Digital through the official Autenticação.gov app.

Collects the PDFs, opens the app with everything preloaded, waits, verifies and files the results.
It never asks for, reads or stores the signature PIN or the confirmation code: the signer types the
PIN in the official window and approves on their own phone.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

APP = Path("/Applications/Autenticação.gov.app/Contents/MacOS/eidguiV2")
WORK_DIR = Path.home() / "Library/Caches/assinar"
MAX_FILES = 100  # MAX_CMD_DOCS in the official app
TIMESTAMP_OID = b"060b2a864886f70d010910020e"  # id-aa-timeStampToken, hex as it appears in /Contents
SETTLE_S = 5
CONFIG = Path.home() / ".config/assinar/config.json"


class SignError(Exception):
    pass


def collect(paths):
    """PDFs given directly, plus the PDFs at the top level of each folder."""
    found = []
    for c in map(Path, paths):
        if c.is_dir():
            batch = sorted(p for p in c.iterdir() if p.suffix.lower() == ".pdf" and not p.name.startswith("."))
        elif c.is_file() and c.suffix.lower() == ".pdf":
            batch = [c]
        else:
            raise SignError(f"Não é um PDF nem uma pasta: {c}")
        found += [p.resolve() for p in batch if p.resolve() not in found]
    return found


def pending(pdfs, dest):
    """Drop what is already signed in `dest`; refuse anything that would overwrite another file."""
    names, todo, done = set(), [], []
    for p in pdfs:
        if p.name.casefold() in names:
            raise SignError(f"Há dois ficheiros com o nome {p.name}. Assina-os em separado.")
        names.add(p.name.casefold())
        target = dest / p.name
        if not target.exists():
            todo.append(p)
        elif target.resolve() != p and defect(p, target) is None:
            done.append(p)
        else:
            raise SignError(f"{target} já existe e não é este documento assinado. Muda-o de sítio ou usa outro --destino.")
    return todo, done


def safe_name(name, used):
    """ASCII name for the app, which builds file:// URLs by hand and so may trip on spaces and accents."""
    base = unicodedata.normalize("NFKD", Path(name).stem).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_") or "documento"
    final, n = base, 2
    while final.casefold() in used:
        final, n = f"{base}_{n}", n + 1
    used.add(final.casefold())
    return final


def signatures(pdf):
    """(number of signatures, all valid) according to pdfsig. Checks integrity, not the trust chain."""
    r = subprocess.run(["pdfsig", "-nocert", str(pdf)], capture_output=True, text=True, errors="replace",
                       env={"LC_ALL": "C", "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"})
    states = re.findall(r"Signature Validation: (.+)", r.stdout)
    return len(states), all(e.startswith("Signature is Valid") for e in states)


def defect(original, signed, timestamp=False):
    """None when `signed` is `original` plus one or more valid signatures, else the reason."""
    if not signed.exists():
        return "não foi assinado"
    before, after = original.read_bytes(), signed.read_bytes()
    if not after.startswith(before):
        return "o conteúdo não corresponde ao original"
    n, valid = signatures(signed)
    if n <= signatures(original)[0]:
        return "não tem assinatura nova"
    if not valid:
        return "a assinatura não é válida"
    if timestamp and TIMESTAMP_OID not in after[len(before):].lower():
        return "assinado, mas sem selo temporal"
    return None


def command(inputs, out_dir, reason="", location="", timestamp=False):
    c = [str(APP), "sign", "-d", str(out_dir)]
    if timestamp:
        c.append("--tsa")
    if reason:
        c += ["-m", reason]
    if location:
        c += ["-l", location]
    return c + [str(e) for e in inputs]


def wait_for_app(app, pairs, timestamp, interval=1.0, settle=SETTLE_S):
    """Wait until every file is signed and quiet for `settle` seconds, or until the app closes."""
    previous, since = None, time.monotonic()
    while app.poll() is None:
        snapshot = [(s.stat().st_size, s.stat().st_mtime_ns) if s.exists() else None for _, s in pairs]
        if snapshot != previous:
            previous, since = snapshot, time.monotonic()
        elif None not in snapshot and time.monotonic() - since >= settle:
            if all(defect(o, s, timestamp) is None for o, s in pairs):
                app.terminate()
                app.wait(timeout=20)
                return
            since = time.monotonic()
        time.sleep(interval)


def save_phone(number):
    """Remember the phone number, which the app only keeps until it closes. Never the PIN."""
    digits = re.sub(r"[\s-]", "", number)
    digits = re.sub(r"^(\+|00)351", "", digits)
    if not re.fullmatch(r"9\d{8}", digits):
        raise SignError("Número inválido: escreve um telemóvel português de 9 dígitos.")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"phone": digits}, f)


def saved_phone():
    try:
        return json.loads(CONFIG.read_text()).get("phone")
    except (OSError, ValueError):
        return None


def app_running():
    return subprocess.run(["pgrep", "-x", "eidguiV2"], capture_output=True).returncode == 0


def sign(pdfs, dest, reason="", location="", timestamp=False, launch=subprocess.Popen, **wait):
    """Sign `pdfs` into `dest`, keeping the names. Returns {original: reason} for the failures."""
    if len(pdfs) > MAX_FILES:
        raise SignError(f"A app aceita {MAX_FILES} ficheiros de cada vez; são {len(pdfs)}.")
    for p in pdfs:
        if b"/Encrypt" in p.read_bytes():
            raise SignError(f"{p.name} está protegido e a app não assina PDFs encriptados.")
    WORK_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    work = Path(tempfile.mkdtemp(dir=WORK_DIR))
    in_dir, out_dir = work / "entrada", work / "saida"
    in_dir.mkdir()
    out_dir.mkdir()
    used, jobs = set(), []
    for p in pdfs:
        name = safe_name(p.name, used)
        copy = in_dir / f"{name}.pdf"
        shutil.copyfile(p, copy)
        jobs.append((p, copy, out_dir / f"{name}_signed.pdf"))
    app = None
    try:
        app = launch(command([c for _, c, _ in jobs], out_dir, reason, location, timestamp),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_for_app(app, [(c, s) for _, c, s in jobs], timestamp, **wait)
    finally:
        if app is not None and app.poll() is None:
            app.terminate()
    failures = {}
    for original, copy, signed in jobs:
        reason_failed = defect(copy, signed, timestamp)
        if reason_failed:
            failures[original] = reason_failed
            continue
        dest.mkdir(parents=True, exist_ok=True)
        target = dest / original.name
        if target.exists():
            failures[original] = f"{target} apareceu entretanto; o assinado ficou em {signed}"
            continue
        shutil.move(signed, target)
    if any(out_dir.iterdir()):
        print(f"Ficheiros por arrumar em {out_dir}")
    else:
        shutil.rmtree(work)
    return failures


def main(argv=None):
    a = argparse.ArgumentParser(prog="assinar", description="Assina PDFs com a Chave Móvel Digital.")
    a.add_argument("paths", metavar="PDF|pasta", nargs="*", help="PDFs ou pastas com PDFs")
    a.add_argument("-d", "--destino", dest="dest", type=Path, help="por omissão, a pasta «assinados» ao lado do primeiro PDF")
    a.add_argument("-m", "--motivo", dest="reason", default="")
    a.add_argument("-l", "--local", dest="location", default="")
    a.add_argument("--selo", dest="timestamp", action="store_true", help="com selo temporal")
    a.add_argument("--ver", dest="preview", action="store_true", help="só mostra o que ia assinar")
    a.add_argument("--guardar-numero", dest="save_phone", action="store_true",
                   help="guarda o telemóvel, para o ter copiado ao assinar")
    o = a.parse_args(argv)
    try:
        if o.save_phone:
            save_phone(input("Telemóvel da Chave Móvel Digital: "))
            print(f"Guardado em {CONFIG}")
            if not o.paths:
                return 0
        pdfs = collect(o.paths)
        if not pdfs:
            raise SignError("Não há PDFs para assinar.")
        if not shutil.which("pdfsig"):
            raise SignError("Falta o pdfsig: brew install poppler")
        dest = (o.dest or pdfs[0].parent / "assinados").expanduser().resolve()
        todo, done = pending(pdfs, dest)
        for p in done:
            print(f"já assinado   {p.name}")
        for p in todo:
            print(f"para assinar  {p.name}")
        print(f"destino       {dest}")
        if o.preview or not todo:
            return 0
        if not APP.exists():
            raise SignError("Falta a app Autenticação.gov.")
        if app_running():
            raise SignError("A Autenticação.gov já está aberta. Fecha-a e repete.")
        print("\nNa janela que abriu:\n"
              "  1. confere os PDFs e a posição do selo;\n"
              "  2. Assinar com Chave Móvel Digital, número e PIN;\n"
              "  3. aprova na app Autenticação.gov do telemóvel, ou carrega em enviar SMS e escreve o código.", flush=True)
        phone = saved_phone()
        if phone:
            subprocess.run(["pbcopy"], input=phone, text=True)
            print("O número está copiado: cola-o com ⌘V.", flush=True)
        failures = sign(todo, dest, o.reason, o.location, o.timestamp)
    except SignError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nCancelado.", file=sys.stderr)
        return 130
    for p in todo:
        print(f"FALHOU  {p.name}: {failures[p]}" if p in failures else f"ok      {dest / p.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
