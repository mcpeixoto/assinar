# assinar

[![CI](https://github.com/mcpeixoto/assinar/actions/workflows/ci.yml/badge.svg)](https://github.com/mcpeixoto/assinar/actions/workflows/ci.yml)

**English** · [Português](README.pt.md)

Sign a whole folder of PDFs with Portugal's [Chave Móvel Digital](https://www.autenticacao.gov.pt/a-chave-movel-digital),
entering your PIN once and approving once.

```console
$ assinar bid/
to sign         Form.pdf
to sign         Price proposal.pdf
output          /Users/ana/bid/signed

Preparing the signature in the background…
Approve on your phone. Or type the 6-digit code here; `s` sends it by SMS.
Waiting for the signed files…
ok  /Users/ana/bid/signed/Form.pdf
ok  /Users/ana/bid/signed/Price proposal.pdf
```

Touch ID, then approve on your phone. The official Autenticação.gov desktop app does the signing in the background, without
interrupting you. `assinar`
(Portuguese for *to sign*) then checks every signature and saves the results under their original names.

## Install

You need macOS, the [Autenticação.gov app](https://www.autenticacao.gov.pt/cc-aplicacao), and a Chave Móvel Digital with
[signing turned on](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
assinar doctor
assinar config --setup   # phone number and PIN, once
```

The first time, allow your terminal under **System Settings › Privacy & Security › Accessibility**. That is what lets it
operate the app. Without it, use `--window` and sign in the app's own window.

Linux only has the window mode, which should work when `eidguiV2` is on your `PATH`, but nobody has tested
it yet. Windows is not supported.

## Commands

| Command | Portuguese name | What it does |
|---|---|---|
| `assinar FILES` or `assinar sign FILES` | `assinar assinar` | Sign PDFs and folders of PDFs |
| `assinar verify FILES` | `verificar` | List who signed each PDF, when, and whether the signature is intact |
| `assinar doctor` | `diagnostico` | Check that everything needed is installed |
| `assinar config` | `definicoes` | Show or change the saved phone number and language |

Options for signing:

| Option | Portuguese name | What it does |
|---|---|---|
| `-w`, `--window` | `--janela` | Sign in the app's window, where you can look at the PDFs and move the seal |
| `-n`, `--dry-run` | `--ver` | Show what would be signed and stop |
| `-r`, `--recursive` | `--subpastas` | Include subfolders and keep their structure |
| `-o`, `--output DIR` | `--destino` | Output folder. The default is `signed` next to the PDFs |
| `-t`, `--timestamp` | `--selo` | Add a timestamp and check that it is in the file |
| `-m`, `--reason TEXT` | `--motivo` | Reason recorded in the signature |
| `-l`, `--location TEXT` | `--local` | Location recorded in the signature |
| `--json` | | Print the result as JSON |

**Language.** Messages follow your system: Portuguese if it is in Portuguese, English otherwise. Use `--lang en|pt` for one
run, or `assinar config --set-lang pt` to keep it. Both sets of names always work.

**Phone number and PIN.** `assinar config --setup` saves both, and from then on Touch ID is enough. `--forget-pin` and
`--forget-phone` undo it. Without it, `assinar` asks each time. The terminal mode only takes Portuguese numbers; for others,
use `--window`.

**Seal.** It goes at the bottom of the last page. To put it somewhere else, use `--window`.

**Exit codes.** `0` everything is signed or valid, `1` something is not, `2` it could not run, `130` cancelled.

## Security

- The PIN goes once into the official app's own field. It is never shown or logged, and cannot be passed as an argument.
  With `--window`, `assinar` never sees it.
- Saving the PIN is optional. It is encrypted with a key in this Mac's Secure Enclave that only Touch ID unlocks, and that
  stops working if the enrolled fingerprints change. Check that the terms of your Chave Móvel Digital let you save it.
- A wrong PIN is never retried, because repeated failures lock the key. If it was a saved one, it is deleted.
- The approval is always yours, on the phone or with the SMS code. Pull requests that skip Touch ID or automate the approval
  will be declined: a qualified signature is worth the same as a handwritten one and must stay under the signer's sole
  control ([eIDAS, article 26](https://eur-lex.europa.eu/eli/reg/2014/910/oj)).
- The Accessibility permission lets your terminal, and everything you run in it, operate other apps. If you would rather not
  grant it, use `--window`.
- A file is saved only if it is your original, byte for byte, followed by a new valid signature. Existing files are never
  overwritten.
- `verify` checks that the document is intact. It does not check who issued the certificate. For that, use the
  [official validator](https://validador.autenticacao.gov.pt/validation).
- `assinar` itself sends nothing over the network. The official app talks to the government's service.

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## Limits

- 100 PDFs per batch, which is the app's own limit. Encrypted PDFs are not accepted.
- The visible seal goes in the same place on every PDF in a batch.
- The terminal mode depends on the layout of app 3.16.1 and on private macOS functions. If an update breaks it, use
  `--window`.
- Autenticação.gov must be closed before you start.

## Scripts and AI agents

`--dry-run --json` lists what would be signed, and `verify --json` gives a report to check. An agent can prepare the files
and the person signing reviews them, enters the PIN and approves. Without an interactive terminal, or with `--json`, the
app's window opens instead.

## How it works

Signing with Chave Móvel Digital from your own program requires an agreement and certification from the Portuguese state.
The official app already has both, and it accepts files on its command line. `assinar` builds on that, so there is no
unofficial access to the service and nothing to register for.

## Contributing

Bug reports and pull requests are welcome in English or Portuguese. See [CONTRIBUTING.md](CONTRIBUTING.md).

This is an independent project, not affiliated with AMA, ARTE or the Portuguese state. [MIT licence](LICENSE).
