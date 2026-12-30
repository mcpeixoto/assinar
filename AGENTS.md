# assinar

- Code, comments and commits in English. User-facing text in `i18n.py`, in English and European Portuguese. Keep `README.md`
  and `README.pt.md` in step.
- Standard library only at runtime. `pdfsig` (poppler) does the verification.
- The PIN and the confirmation code come only from the signer's keyboard and go only into the official app's fields, once.
  Never store, log, print or retry them, accept them as arguments or from the environment, or approve for the signer.
- An agent never types, asks for or reads the PIN or the code. The signer runs `assinar` in their own terminal.
- `terminal.py` operates the real app. Try changes on blank PDFs and cancel at the PIN window: wrong PINs lock the key.
- Verify: `uv run ruff check . && uv run pytest -q`
- Release: bump `src/assinar/__init__.py`, add to `CHANGELOG.md`, tag `vX.Y.Z`, `gh release create`.
