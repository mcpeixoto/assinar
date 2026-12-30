# assinar

[English](README.md) · **Português**

Assina uma pasta inteira de PDFs com a [Chave Móvel Digital](https://www.autenticacao.gov.pt/a-chave-movel-digital): pões o
PIN uma vez e aprovas uma vez.

```console
$ assinar proposta/
para assinar  Formulário.pdf
para assinar  Proposta de preço.pdf
destino       /Users/ana/proposta/signed

Na janela que abriu:
  1. confere os PDFs e a posição do selo;
  2. escolhe «Assinar com Chave Móvel Digital» e põe o número e o PIN;
  3. aprova na app Autenticação.gov do telemóvel, ou pede um SMS e escreve o código.
ok  /Users/ana/proposta/signed/Formulário.pdf
ok  /Users/ana/proposta/signed/Proposta de preço.pdf
```

O comando abre a app oficial Autenticação.gov com os ficheiros carregados, espera que assines, verifica cada assinatura e
guarda os PDFs com o nome original.

## Instalar

Precisas de macOS, da [app Autenticação.gov](https://www.autenticacao.gov.pt/cc-aplicacao) e da Chave Móvel Digital com a
[assinatura ativa](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
assinar diagnostico
```

Em Linux deve funcionar se o `eidguiV2` estiver no `PATH`, mas ainda ninguém testou. Windows não é suportado.

## Comandos

| Comando | Nome em inglês | O que faz |
|---|---|---|
| `assinar FICHEIROS` | `sign` | Assina PDFs e pastas com PDFs |
| `assinar verificar FICHEIROS` | `verify` | Diz quem assinou cada PDF, quando, e se a assinatura está intacta |
| `assinar diagnostico` | `doctor` | Confirma que está tudo instalado |
| `assinar definicoes` | `config` | Mostra ou muda o número de telemóvel e a língua guardados |

Opções para assinar:

| Opção | Nome em inglês | O que faz |
|---|---|---|
| `--ver` | `-n`, `--dry-run` | Mostra o que ia assinar e termina |
| `--subpastas` | `-r`, `--recursive` | Inclui as subpastas e mantém a estrutura |
| `--destino PASTA` | `-o`, `--output` | Pasta de destino. Por omissão, `signed` ao lado dos PDFs |
| `--selo` | `-t`, `--timestamp` | Pede selo temporal e confirma que ficou no ficheiro |
| `--motivo TEXTO` | `-m`, `--reason` | Motivo registado na assinatura |
| `--local TEXTO` | `-l`, `--location` | Local registado na assinatura |
| `--json` | | Escreve o resultado em JSON |

**Língua.** As mensagens seguem o sistema: português se estiver em português, inglês nos outros casos. Usa `--lang en|pt` para
uma só vez, ou `assinar definicoes --guardar-lingua pt` para ficar. Os nomes nas duas línguas funcionam sempre.

**Número de telemóvel.** A app esquece o número quando fecha. `assinar definicoes --guardar-numero` guarda-o e, a partir daí,
fica copiado quando a janela abre.

**Códigos de saída.** `0` está tudo assinado ou válido, `1` alguma coisa não está, `2` não foi possível correr, `130` cancelado.

## Segurança

- O comando nunca pede, lê ou guarda o PIN nem o código de confirmação. O PIN escreve-se na janela oficial.
- A aprovação não se pode automatizar, e contribuições nesse sentido serão recusadas. Uma assinatura qualificada vale como
  a manuscrita e tem de ficar sob o controlo exclusivo de quem assina
  ([eIDAS, artigo 26.º](https://eur-lex.europa.eu/eli/reg/2014/910/oj)).
- Um ficheiro só é guardado se for o original, byte por byte, seguido de uma assinatura nova e válida. Nada é escrito por
  cima de ficheiros existentes.
- `verificar` confirma que o documento está intacto. Não confirma quem emitiu o certificado. Para isso, usa o
  [validador oficial](https://validador.autenticacao.gov.pt/validation).
- O `assinar` não envia nada pela rede. Quem fala com o serviço do Estado é a app oficial.

Para comunicar uma vulnerabilidade, vê o [SECURITY.md](SECURITY.md).

## Limites

- 100 PDFs por lote, o limite da própria app. PDFs encriptados não são aceites.
- O selo visível fica no mesmo sítio em todos os PDFs do lote.
- A Autenticação.gov tem de estar fechada antes de começares.

## Scripts e agentes de IA

`--ver --json` lista o que ia ser assinado, e `verificar --json` dá um relatório para conferir. Um agente pode preparar os
ficheiros e correr o `assinar`; quem assina confere-os, põe o PIN e aprova.

## Como funciona

Para um programa próprio assinar com a Chave Móvel Digital é preciso um protocolo e uma certificação do Estado. A app oficial já
tem ambos e aceita ficheiros pela linha de comandos. O `assinar` aproveita isso, por isso não há acessos não oficiais ao
serviço nem registos a fazer.

## Contribuir

Erros e contribuições são bem-vindos, em português ou inglês. Vê o [CONTRIBUTING.md](CONTRIBUTING.md).

Projeto independente, sem ligação à AMA, à ARTE ou ao Estado Português. [Licença MIT](LICENSE).
