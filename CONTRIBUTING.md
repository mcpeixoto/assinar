# Contributing

Issues and pull requests are welcome in English or Portuguese. *Podes escrever em português.*

```bash
git clone https://github.com/mcpeixoto/assinar && cd assinar
uv run pytest -q
uv run ruff check .
uv run assinar doctor
```

The tests replace the official app and `pdfsig` with fakes, so they run anywhere and never sign anything.

- **Text for users** goes in `src/assinar/i18n.py`, in English and European Portuguese. A test fails if one is missing.
  Update both READMEs.
- **No runtime dependencies.** The standard library and poppler's `pdfsig` are enough so far.
- **Out of scope:** anything that logs the PIN or the confirmation code, stores the PIN outside `vault.py` or opens it without
  Touch ID, or approves for the signer.

The terminal mode depends on the app's layout (written against 3.16.1). `src/assinar/terminal.py` stops rather than guess
when something is not where it should be.

Reports from Linux are especially useful: the output of `assinar doctor`, and whether a batch gets signed.

Never attach a signed document to an issue. It contains your name and civil identification number.
