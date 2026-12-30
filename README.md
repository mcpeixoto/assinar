# assinar

Assina uma pasta inteira de PDFs com a Chave Móvel Digital, com um só PIN e uma só aprovação.

*Sign a folder of PDFs with Portugal's Chave Móvel Digital, through the official desktop app. macOS only.*

```bash
assinar proposta/
```

1. Abre a app oficial Autenticação.gov com todos os PDFs carregados.
2. Escolhes **Assinar com Chave Móvel Digital** e pões o número e o PIN.
3. Aprovas no telemóvel, na app Autenticação.gov. Se preferires, carregas em enviar SMS e escreves o código.
4. O comando verifica cada assinatura, fecha a app e guarda os PDFs em `proposta/assinados/`, com o nome original.

## Instalar

Precisas de macOS, da [Autenticação.gov](https://www.autenticacao.gov.pt/cc-aplicacao) e da assinatura da Chave
Móvel Digital [ativa](https://www.gov.pt/pt/servicos/ativar-a-assinatura-digital-da-chave-movel-digital-cmd-).

```bash
brew install poppler uv
uv tool install git+https://github.com/mcpeixoto/assinar
```

## Opções

| Opção | O que faz |
|---|---|
| `--ver` | Mostra o que ia assinar e sai |
| `--selo` | Pede selo temporal e confirma que ficou no ficheiro |
| `-m`, `-l` | Motivo e local |
| `-d` | Pasta de destino |
| `--guardar-numero` | Guarda o número de telemóvel, que passa a estar copiado quando a app abre |

## Segurança

- O comando **não pede, não lê e não guarda o PIN nem o código**. O PIN escreve-se na janela oficial.
- Não há opção para automatizar a aprovação, nem vai haver. Uma assinatura qualificada vale como a manuscrita e tem de
  ficar sob controlo exclusivo de quem assina ([eIDAS, artigo 26.º](https://eur-lex.europa.eu/eli/reg/2014/910/oj)).
- Um ficheiro só é entregue se for o original, byte por byte, mais uma assinatura nova e válida.
- A validade é verificada com o `pdfsig` e cobre a integridade, não a cadeia de confiança. Para essa, usa o
  [validador oficial](https://validador.autenticacao.gov.pt/validation).
- O número fica em `~/.config/assinar/config.json`, só legível por ti.

## Limites

- Até 100 PDFs por lote, o limite da app. PDFs encriptados não são aceites.
- O selo visível fica na mesma posição em todos os PDFs do lote.
- A Autenticação.gov tem de estar fechada antes de correr o comando.

## Com agentes de IA

Um agente pode preparar os PDFs e correr `assinar pasta/`. Quem confere, põe o PIN e aprova é a pessoa que assina.

Projeto independente, sem ligação à AMA, à ARTE ou ao Estado Português. Licença MIT.
