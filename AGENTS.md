# assinar

- Code, comments and commits in English. User-facing text in `i18n.py`, in English and European Portuguese. Keep `README.md`
  and `README.pt.md` in step.
- Standard library only at runtime. `pdfsig` (poppler) does the verification.
- The PIN comes from the signer's keyboard or from `vault.py` after Touch ID, the confirmation code only from the keyboard.
  They go only into the official app's fields, once. Never log, print or retry them, accept them as arguments or from the
  environment, store them anywhere else, or approve for the signer.
- An agent never types, asks for or reads the PIN or the code. The signer runs `assinar` in their own terminal.
- `terminal.py` operates the real app. Try changes on blank PDFs and cancel at the PIN window: wrong PINs lock the key.
- Verify: `uv run ruff check . && uv run pytest -q`
- Release: bump `src/assinar/__init__.py`, add to `CHANGELOG.md`, tag `vX.Y.Z`, `gh release create`.
