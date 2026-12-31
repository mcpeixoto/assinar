# assinar

[English](README.md) · **Português**

Assina uma pasta inteira de PDFs com a [Chave Móvel Digital](https://www.autenticacao.gov.pt/a-chave-movel-digital): pões o
PIN uma vez e aprovas uma vez.

```console
$ assinar proposta/
para assinar  Formulário.pdf
para assinar  Proposta de preço.pdf
destino       /Users/ana/proposta/signed

A preparar a assinatura em segundo plano…
Aprova no telemóvel. Ou escreve aqui o código de 6 dígitos; `s` envia-o por SMS.
À espera dos ficheiros assinados…
ok  /Users/ana/proposta/signed/Formulário.pdf
ok  /Users/ana/proposta/signed/Proposta de preço.pdf
```

Pões o dedo no Touch ID e aprovas no telemóvel. A app oficial Autenticação.gov faz a assinatura em segundo plano, sem te
interromper. No fim, o `assinar` verifica cada
assinatura e guarda os PDFs com o nome original.

## Instalar

Precisas de macOS, da [app Autenticação.gov](https://www.autenticacao.gov.pt/cc-aplicacao) e da Chave Móvel Digital com a
[assinatura ativa](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
assinar diagnostico
assinar definicoes --configurar   # telemóvel e PIN, uma só vez
```

Na primeira vez, autoriza o teu terminal em **Definições do Sistema › Privacidade e Segurança › Acessibilidade**. É o que lhe
permite comandar a app. Sem essa autorização, usa `--janela` e assina na janela da própria app.

Em Linux só há o modo com janela, que deve funcionar se o `eidguiV2` estiver no `PATH`, mas ainda ninguém testou. Windows não é suportado.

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
| `--janela` | `-w`, `--window` | Assina na janela da app, onde podes ver os PDFs e mover o selo |
| `--ver` | `-n`, `--dry-run` | Mostra o que ia assinar e termina |
| `--subpastas` | `-r`, `--recursive` | Inclui as subpastas e mantém a estrutura |
| `--destino PASTA` | `-o`, `--output` | Pasta de destino. Por omissão, `signed` ao lado dos PDFs |
| `--selo` | `-t`, `--timestamp` | Pede selo temporal e confirma que ficou no ficheiro |
| `--motivo TEXTO` | `-m`, `--reason` | Motivo registado na assinatura |
| `--local TEXTO` | `-l`, `--location` | Local registado na assinatura |
| `--json` | | Escreve o resultado em JSON |

**Língua.** As mensagens seguem o sistema: português se estiver em português, inglês nos outros casos. Usa `--lang en|pt` para
uma só vez, ou `assinar definicoes --guardar-lingua pt` para ficar. Os nomes nas duas línguas funcionam sempre.

**Telemóvel e PIN.** `assinar definicoes --configurar` guarda os dois, e a partir daí basta o Touch ID. `--apagar-pin` e
`--apagar-numero` desfazem-no. Sem isso, o `assinar` pede-os de cada vez. O modo terminal só aceita números portugueses;
com outros, usa `--janela`.

**Selo.** Fica no fundo da última página. Para o pôr noutro sítio, usa `--janela`.

**Códigos de saída.** `0` está tudo assinado ou válido, `1` alguma coisa não está, `2` não foi possível correr, `130` cancelado.

## Segurança

- O PIN vai uma única vez para o campo da app oficial. Não aparece no ecrã nem em registos, e não se pode passar como
  argumento. Com `--janela`, o `assinar` nunca vê o PIN.
- Guardar o PIN é opcional. Fica cifrado com uma chave do Secure Enclave deste Mac, que só abre com o Touch ID e deixa de
  servir se mudares as impressões digitais. Vê se as condições da tua Chave Móvel Digital te permitem guardá-lo.
- Um PIN errado nunca é repetido, porque várias tentativas falhadas bloqueiam a chave. Se estava guardado, é apagado.
- A aprovação é sempre tua, no telemóvel ou com o código do SMS. Contribuições que dispensem o Touch ID ou automatizem a
  aprovação serão recusadas: uma assinatura qualificada vale como a manuscrita e tem de ficar sob o controlo exclusivo de quem assina
  ([eIDAS, artigo 26.º](https://eur-lex.europa.eu/eli/reg/2014/910/oj)).
- A permissão de Acessibilidade deixa o terminal, e tudo o que nele corre, comandar outras apps. Se não a quiseres dar, usa
  `--janela`.
- Um ficheiro só é guardado se for o original, byte por byte, seguido de uma assinatura nova e válida. Nada é escrito por
  cima de ficheiros existentes.
- `verificar` confirma que o documento está intacto. Não confirma quem emitiu o certificado. Para isso, usa o
  [validador oficial](https://validador.autenticacao.gov.pt/validation).
- O `assinar` não envia nada pela rede. Quem fala com o serviço do Estado é a app oficial.

Para comunicar uma vulnerabilidade, vê o [SECURITY.md](SECURITY.md).

## Limites

- 100 PDFs por lote, o limite da própria app. PDFs encriptados não são aceites.
- O selo visível fica no mesmo sítio em todos os PDFs do lote.
- O modo terminal depende do ecrã da app 3.16.1 e de funções privadas do macOS. Se uma atualização o partir, usa `--janela`.
- A Autenticação.gov tem de estar fechada antes de começares.

## Scripts e agentes de IA

`--ver --json` lista o que ia ser assinado, e `verificar --json` dá um relatório para conferir. Um agente pode preparar os
ficheiros; quem assina confere-os, põe o PIN e aprova. Sem terminal interativo, ou com `--json`, abre-se a janela da app.

## Como funciona

Para um programa próprio assinar com a Chave Móvel Digital é preciso um protocolo e uma certificação do Estado. A app oficial já
tem ambos e aceita ficheiros pela linha de comandos. O `assinar` aproveita isso, por isso não há acessos não oficiais ao
serviço nem registos a fazer.

## Contribuir

Erros e contribuições são bem-vindos, em português ou inglês. Vê o [CONTRIBUTING.md](CONTRIBUTING.md).

Projeto independente, sem ligação à AMA, à ARTE ou ao Estado Português. [Licença MIT](LICENSE).
