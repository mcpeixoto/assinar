# assinar

- Code, comments and commits in English. Text shown to the user and the README in European Portuguese.
- Standard library only at runtime. `pdfsig` (poppler) does the verification.
- Never add code that stores, reads, types or relays the signature PIN or the confirmation code.
- Verify: `uv run pytest -q`
