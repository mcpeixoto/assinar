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

In the window that opened:
  1. check the PDFs and where the seal goes;
  2. choose «Assinar com Chave Móvel Digital», then enter your number and PIN;
  3. approve in the Autenticação.gov app on your phone, or ask for an SMS and type the code.
ok  /Users/ana/bid/signed/Form.pdf
ok  /Users/ana/bid/signed/Price proposal.pdf
```

`assinar` (Portuguese for *to sign*) opens the official Autenticação.gov desktop app with your files loaded, waits while
you sign, checks every signature, and saves the results under their original names.

## Install

You need macOS, the [Autenticação.gov app](https://www.autenticacao.gov.pt/cc-aplicacao), and a Chave Móvel Digital with
[signing turned on](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
assinar doctor
```

Linux should work when `eidguiV2` is on your `PATH`, but nobody has tested it yet. Windows is not supported.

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
| `-n`, `--dry-run` | `--ver` | Show what would be signed and stop |
| `-r`, `--recursive` | `--subpastas` | Include subfolders and keep their structure |
| `-o`, `--output DIR` | `--destino` | Output folder. The default is `signed` next to the PDFs |
| `-t`, `--timestamp` | `--selo` | Add a timestamp and check that it is in the file |
| `-m`, `--reason TEXT` | `--motivo` | Reason recorded in the signature |
| `-l`, `--location TEXT` | `--local` | Location recorded in the signature |
| `--json` | | Print the result as JSON |

**Language.** Messages follow your system: Portuguese if it is in Portuguese, English otherwise. Use `--lang en|pt` for one
run, or `assinar config --set-lang pt` to keep it. Both sets of names always work.

**Phone number.** The app forgets your number when it closes. `assinar config --set-phone` saves it, and from then on it
is on the clipboard when the window opens.

**Exit codes.** `0` everything is signed or valid, `1` something is not, `2` it could not run, `130` cancelled.

## Security

- `assinar` never asks for, reads or stores your PIN or confirmation code. You type the PIN in the official window.
- Approval cannot be automated, and pull requests that add it will be declined. A qualified signature is worth the same
  as a handwritten one and must stay under the signer's sole control
  ([eIDAS, article 26](https://eur-lex.europa.eu/eli/reg/2014/910/oj)).
- A file is saved only if it is your original, byte for byte, followed by a new valid signature. Existing files are never
  overwritten.
- `verify` checks that the document is intact. It does not check who issued the certificate. For that, use the
  [official validator](https://validador.autenticacao.gov.pt/validation).
- `assinar` itself sends nothing over the network. The official app talks to the government's service.

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## Limits

- 100 PDFs per batch, which is the app's own limit. Encrypted PDFs are not accepted.
- The visible seal goes in the same place on every PDF in a batch.
- Autenticação.gov must be closed before you start.

## Scripts and AI agents

`--dry-run --json` lists what would be signed, and `verify --json` gives a report to check. An agent can prepare the files
and run `assinar`; the person signing reviews them, enters the PIN and approves.

## How it works

Signing with Chave Móvel Digital from your own program requires an agreement and certification from the Portuguese state.
The official app already has both, and it accepts files on its command line. `assinar` builds on that, so there is no
unofficial access to the service and nothing to register for.

## Contributing

Bug reports and pull requests are welcome in English or Portuguese. See [CONTRIBUTING.md](CONTRIBUTING.md).

This is an independent project, not affiliated with AMA, ARTE or the Portuguese state. [MIT licence](LICENSE).
