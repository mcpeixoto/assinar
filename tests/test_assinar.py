import pytest

import assinar as a

SIG = b"\nASSINATURA"


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    """Fake pdfsig: each marker counts as one signature, and MA makes it invalid."""
    monkeypatch.setattr(a, "WORK_DIR", tmp_path / "trabalho")
    monkeypatch.setattr(a, "signatures", lambda p: (p.read_bytes().count(SIG), b"MA" not in p.read_bytes()))


def pdf(work, name, dados=b"%PDF-1.7 x"):
    work.mkdir(exist_ok=True)
    (work / name).write_bytes(dados)
    return (work / name).resolve()


class App:
    """Stands in for the official app: signs its inputs the way the real one names them."""

    def __init__(self, extra=SIG, so=None):
        self.extra, self.so, self.fechada, self.cmd = extra, so, None, None

    def __call__(self, cmd, **_):
        self.cmd = cmd
        out_dir = a.Path(cmd[cmd.index("-d") + 1])
        for e in [a.Path(c) for c in cmd if c.endswith(".pdf")][: self.so]:
            (out_dir / f"{e.stem}_signed.pdf").write_bytes(e.read_bytes() + self.extra)
        if self.extra != SIG or self.so is not None:
            self.fechada = 0  # the user gives up and closes the window
        return self

    def poll(self):
        return self.fechada

    def terminate(self):
        self.fechada = 0

    def wait(self, timeout=None):
        return 0


def corre(pdfs, dest, app, **k):
    return a.sign(pdfs, dest, launch=app, interval=0, settle=0, **k)


def test_assina_lote_e_mantem_os_nomes_originais(tmp_path):
    ps = [pdf(tmp_path / "in", "Proposta de Preço.pdf"), pdf(tmp_path / "in", "Proposta de Preco.pdf")]
    app = App()
    assert corre(ps, tmp_path / "out", app, reason="Proposta") == {}
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == sorted(p.name for p in ps)
    assert all(c.isascii() and " " not in c for c in app.cmd if c.endswith("in.pdf") or "entrada" in c)
    assert app.cmd[app.cmd.index("-m") + 1] == "Proposta" and "--tsa" not in app.cmd
    assert app.fechada == 0 and not list(a.WORK_DIR.iterdir())


def test_fechar_a_app_a_meio_entrega_so_os_assinados(tmp_path):
    ps = [pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "in", "b.pdf")]
    assert corre(ps, tmp_path / "out", App(so=1)) == {ps[1]: "não foi assinado"}
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["a.pdf"]


@pytest.mark.parametrize("extra,razao", [(b"", "nova"), (SIG + b"MA", "válida")])
def test_ficheiro_sem_assinatura_boa_nao_e_entregue(tmp_path, extra, razao):
    p = pdf(tmp_path / "in", "a.pdf")
    assert razao in corre([p], tmp_path / "out", App(extra))[p]
    assert not (tmp_path / "out").exists()


def test_selo_pedido_tem_de_existir(tmp_path):
    p, s = pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "s", "a.pdf", b"%PDF-1.7 x" + SIG)
    assert a.defect(p, s) is None and "selo" in a.defect(p, s, timestamp=True)
    s.write_bytes(s.read_bytes() + a.TIMESTAMP_OID.upper())
    assert a.defect(p, s, timestamp=True) is None


def test_documento_trocado_e_apanhado(tmp_path):
    p, s = pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "s", "a.pdf", b"%PDF-1.7 outro" + SIG)
    assert "original" in a.defect(p, s)


def test_repetir_salta_os_feitos_e_nunca_escreve_por_cima(tmp_path):
    p, q = pdf(tmp_path / "in", "a.pdf"), pdf(tmp_path / "in", "b.pdf")
    out = tmp_path / "out"
    pdf(out, "a.pdf", p.read_bytes() + SIG)
    assert a.pending([p, q], out) == ([q], [p])
    pdf(out, "b.pdf", b"outra coisa")
    with pytest.raises(a.SignError):
        a.pending([p, q], out)
    with pytest.raises(a.SignError):
        a.pending([p], p.parent)


def test_nomes_repetidos_e_encriptados_sao_recusados(tmp_path):
    with pytest.raises(a.SignError):
        a.pending([pdf(tmp_path / "x", "a.pdf"), pdf(tmp_path / "y", "a.pdf")], tmp_path / "out")
    with pytest.raises(a.SignError):
        corre([pdf(tmp_path / "x", "c.pdf", b"%PDF /Encrypt")], tmp_path / "out", App())


def test_recolher_pasta_ignora_subpastas_e_outros(tmp_path):
    p = pdf(tmp_path / "in", "a.PDF")
    pdf(tmp_path / "in", "n.txt")
    pdf(tmp_path / "in" / "assinados", "a.pdf")
    assert a.collect([tmp_path / "in", p]) == [p]
    with pytest.raises(a.SignError):
        a.collect([tmp_path / "in" / "n.txt"])


def test_saves_only_the_phone_number_privately(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "CONFIG", tmp_path / "c" / "config.json")
    assert a.saved_phone() is None
    a.save_phone("+351 912 345-678")
    assert a.saved_phone() == "912345678"
    assert a.CONFIG.stat().st_mode & 0o777 == 0o600
    for bad in ("1234", "12345678"):
        with pytest.raises(a.SignError):
            a.save_phone(bad)
