# Changelog

## 0.3.0 (2026-12-30)

- Sign without leaving the terminal on macOS: `assinar` asks for the PIN, operates the hidden official app, and takes the SMS
  code if you do not approve on the phone. It needs the Accessibility permission.
- `--window` keeps the previous way, in the app's own window. It is still used on Linux, in scripts and with `--json`.
- The window instructions no longer say the window is open before it is.
- Working copies of the PDFs are removed when a run is cancelled.
- Tried on the real app (3.16.1) up to the PIN window. The approval and SMS steps follow its source code and are tested only
  against a fake, so please report problems there.

## 0.2.0 (2026-12-30)

First release.

- Sign PDFs and folders in one batch with Chave Móvel Digital, through the official app.
- Check every result against its original before saving it.
- `verify`, `doctor` and `config` commands, and JSON output.
- English and European Portuguese, for messages, commands and options.
