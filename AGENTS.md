# assinar

- Code, comments and commits in English. User-facing text in `i18n.py`, in English and European Portuguese. Keep `README.md`
  and `README.pt.md` in step.
- Standard library only at runtime. `pdfsig` (poppler) does the verification.
- Never add code that stores, reads, types or relays the signature PIN or the confirmation code, or that approves for the
  signer.
- Verify: `uv run ruff check . && uv run pytest -q`
- Release: bump `src/assinar/__init__.py`, add to `CHANGELOG.md`, tag `vX.Y.Z`, `gh release create`.
