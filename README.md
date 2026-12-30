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

Signature PIN (entering it signs the PDFs above):
Opening Autenticação.gov. Leave the keyboard alone until the next line…
Approve on your phone. Or type the 6-digit code here; `s` sends it by SMS.
Waiting for the signed files…
ok  /Users/ana/bid/signed/Form.pdf
ok  /Users/ana/bid/signed/Price proposal.pdf
```

Everything happens in the terminal. The official Autenticação.gov desktop app does the signing, hidden. `assinar`
(Portuguese for *to sign*) then checks every signature and saves the results under their original names.

## Install

You need macOS, the [Autenticação.gov app](https://www.autenticacao.gov.pt/cc-aplicacao), and a Chave Móvel Digital with
[signing turned on](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
assinar doctor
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

**Phone number.** You are asked for it each time unless you save it with `assinar config --set-phone`. The terminal mode only
takes Portuguese numbers; for others, use `--window`.

**Exit codes.** `0` everything is signed or valid, `1` something is not, `2` it could not run, `130` cancelled.

## Security

- In the terminal mode you type the PIN into `assinar`, which puts it once into the official app's own field. It is not
  shown, stored or logged, and cannot be passed as an argument. With `--window`, `assinar` never sees the PIN.
- A wrong PIN is never retried automatically, because repeated failures lock the key.
- The approval is always yours, on the phone or with the SMS code. Pull requests that store the PIN or automate the approval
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
- The visible seal goes in the same place on every PDF in a batch. The terminal mode uses the position the app proposes.
- The app comes to the front for a few seconds as it opens. If you type then, `assinar` may stop without signing.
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
