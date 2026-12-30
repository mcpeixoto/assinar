"""Choose what to sign, run the app over it, and deliver only what checks out."""
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path

from . import app
from .errors import AssinarError
from .verify import defect

WORK_DIR = Path.home() / ("Library/Caches/assinar" if Path("/Applications").exists() else ".cache/assinar")
OUTPUT_NAME = "signed"
SETTLE_S = 5


def collect(paths, recursive=False):
    """[(pdf, path relative to the folder it came from)], without repeats, hidden files or earlier output."""
    found = {}
    for path in map(Path, paths):
        if path.is_dir():
            for p in sorted(path.rglob("*") if recursive else path.iterdir()):
                rel = p.relative_to(path)
                skip = any(part.startswith(".") or part == OUTPUT_NAME for part in rel.parts)
                if p.is_file() and p.suffix.lower() == ".pdf" and not skip:
                    found.setdefault(p.resolve(), rel)
        elif path.is_file() and path.suffix.lower() == ".pdf":
            found.setdefault(path.resolve(), Path(path.name))
        else:
            raise AssinarError("not_pdf", path=path)
    return list(found.items())


def default_output(paths):
    first = Path(paths[0]).resolve()
    return (first if first.is_dir() else first.parent) / OUTPUT_NAME


def plan(pdfs, output):
    """Split into (to sign, already signed), as {pdf: target}. Refuses anything that would overwrite a file."""
    names, todo, done = set(), {}, {}
    for pdf, rel in pdfs:
        if str(rel).casefold() in names:
            raise AssinarError("same_name", name=rel)
        names.add(str(rel).casefold())
        target = output / rel
        if not target.exists():
            todo[pdf] = target
        elif target.resolve() != pdf and defect(pdf, target) is None:
            done[pdf] = target
        else:
            raise AssinarError("exists", path=target)
    return todo, done


def safe_name(name, used):
    """ASCII name for the app, which builds file:// URLs by hand and so may trip on spaces and accents."""
    base = unicodedata.normalize("NFKD", Path(name).stem).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_") or "document"
    final, n = base, 2
    while final.casefold() in used:
        final, n = f"{base}_{n}", n + 1
    used.add(final.casefold())
    return final


def wait(process, pairs, timestamp, interval=1.0, settle=SETTLE_S, step=None):
    """Until every file is signed and quiet for `settle` seconds, or until the app closes."""
    previous, since = None, time.monotonic()
    while process.poll() is None:
        snapshot = [(s.stat().st_size, s.stat().st_mtime_ns) if s.exists() else None for _, s in pairs]
        if snapshot != previous:
            previous, since = snapshot, time.monotonic()
        elif None not in snapshot and time.monotonic() - since >= settle:
            if all(defect(o, s, timestamp) is None for o, s in pairs):
                return
            since = time.monotonic()
        if step and None in snapshot:
            step()
        time.sleep(interval)


def check(todo):
    if len(todo) > app.MAX_FILES:
        raise AssinarError("too_many", limit=app.MAX_FILES, count=len(todo))
    for pdf in todo:
        if b"/Encrypt" in pdf.read_bytes():
            raise AssinarError("encrypted", name=pdf.name)


def sign(todo, program, reason="", location="", timestamp=False, launch=subprocess.Popen, *, session=None, **waiting):
    """Sign {pdf: target}. Returns ({pdf: (message key, values)} for the failures, folder with leftovers or None).

    With a `session` (see terminal.py) the app is operated from the terminal; without one, the signer uses its window.
    """
    check(todo)
    WORK_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    work = Path(tempfile.mkdtemp(dir=WORK_DIR))
    in_dir, out_dir = work / "in", work / "out"
    in_dir.mkdir()
    out_dir.mkdir()
    used, jobs = set(), []
    for pdf, target in todo.items():
        name = safe_name(pdf.name, used)
        copy = in_dir / f"{name}.pdf"
        shutil.copyfile(pdf, copy)
        jobs.append((pdf, target, copy, out_dir / f"{name}_signed.pdf"))  # the suffix is the app's
    process = stopped = None
    try:
        process = launch(app.command(program, [j[2] for j in jobs], out_dir, reason, location, timestamp),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if session:
            session.start(process)
            waiting = {"interval": 0.3, **waiting, "step": session.step}
        wait(process, [(j[2], j[3]) for j in jobs], timestamp, **waiting)
    except AssinarError as e:
        stopped = e  # whatever was signed before it is still delivered below
    except BaseException:
        if not any(out_dir.iterdir()):
            shutil.rmtree(work)
        raise
    finally:
        if session:
            session.close()
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=20)
    failures = {}
    for pdf, target, copy, signed in jobs:
        problem = defect(copy, signed, timestamp)
        if problem:
            failures[pdf] = (problem, {})
        elif target.exists():
            failures[pdf] = ("target_appeared", {"target": target, "signed": signed})
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(signed, target)
    if any(out_dir.iterdir()):
        return failures, out_dir
    shutil.rmtree(work)
    if stopped and len(failures) == len(jobs):
        raise stopped
    return failures, None
