"""Read signatures with poppler's pdfsig, and compare a signed PDF with its original."""
import os
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass

from .errors import AssinarError

TIMESTAMP_OID = b"060b2a864886f70d010910020e"  # id-aa-timeStampToken, hex as it appears in /Contents
EXTRA_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"


@dataclass
class Signature:
    signer: str
    time: str
    valid: bool
    whole_document: bool
    timestamped: bool

    as_dict = asdict


def pdfsig_path():
    return shutil.which("pdfsig", path=f"{os.environ.get('PATH', '')}:{EXTRA_PATH}")


def _field(block, name):
    found = re.search(rf"^\s*- {name}: (.*)$", block, re.M)
    return found[1].strip() if found else ""


def parse(report, data):
    """Turn pdfsig's report into signatures. `data` is the PDF, needed to look for timestamps."""
    result = []
    for block in re.split(r"^Signature #\d+:\s*$", report, flags=re.M)[1:]:
        ranges = [int(n) for n in re.findall(r"\d+", _field(block, "Signed Ranges"))]
        contents = data[ranges[1]:ranges[2]].lower() if len(ranges) == 4 else b""
        result.append(Signature(
            signer=_field(block, "Signer Certificate Common Name"),
            time=_field(block, "Signing Time"),
            valid=_field(block, "Signature Validation") == "Signature is Valid.",
            whole_document="Total document signed" in block,
            timestamped=TIMESTAMP_OID in contents or "ETSI.RFC3161" in _field(block, "Signature Type"),
        ))
    return result


def signatures(pdf):
    """Signatures in `pdf`. `valid` covers integrity, not the certificate's chain of trust."""
    tool = pdfsig_path()
    if not tool:
        raise AssinarError("no_pdfsig")
    r = subprocess.run([tool, "-nocert", str(pdf)], capture_output=True, text=True, errors="replace",
                       env={**os.environ, "LC_ALL": "C"})
    return parse(r.stdout, pdf.read_bytes())


def defect(original, signed, timestamp=False):
    """None when `signed` is `original` plus new valid signatures, else the message key of the reason."""
    if not signed.exists():
        return "not_signed"
    if not signed.read_bytes().startswith(original.read_bytes()):
        return "not_original"
    found, old = signatures(signed), len(signatures(original))
    if len(found) <= old:
        return "no_new_signature"
    if not all(s.valid for s in found):
        return "invalid"
    if timestamp and not any(s.timestamped for s in found[old:]):
        return "no_timestamp"
    return None
