<p align="center"><img src="docs/images/banner.svg" alt="meta-ads-mcp" width="100%"></p>

<p align="center">
  <a href="https://github.com/RicardovSantos/meta-ads-mcp/actions/workflows/ci.yml"><img src="https://github.com/RicardovSantos/meta-ads-mcp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776ab" alt="Python 3.12">
  <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-green" alt="MIT">
</p>

Servidor [MCP](https://modelcontextprotocol.io) que dá ao Claude (ou a qualquer cliente MCP) leitura e escrita nos anúncios do **Meta (Facebook e Instagram)**: analisar desempenho, pesquisar públicos e criar ou ajustar campanhas. **Toda mudança passa por prévia + código + confirmação, e tudo que é criado nasce pausado.**

<p align="center"><img src="docs/images/fluxo-confirmacao.svg" alt="Prévia, código e confirmação; tudo nasce pausado" width="90%"></p>

> **Atenção:** anúncios gastam dinheiro. Leia o [SECURITY.md](SECURITY.md) antes de usar com contas reais.

## Por que eu fiz este MCP

| Problema | Solução |
|---|---|
| Analisar campanhas no Gerenciador de Anúncios é lento, e um clique errado liga um gasto. | Leitura e ranking dos anúncios pela conversa. Tudo que é criado nasce pausado; ligar ou mudar orçamento passa por prévia, com teto diário. |

## O que faz (27 ferramentas)

- **Lê:** contas, campanhas, conjuntos, anúncios, detalhe e motivos de reprovação, desempenho (gasto, alcance, cliques, CTR, CPC, CPM, leads, conversas de WhatsApp, compras e custo de cada), por dia, por idade/sexo/plataforma/posicionamento/região, ranking de anúncios e a pontuação de qualidade, engajamento e conversão da Meta.
- **Pesquisa:** interesses de segmentação com tamanho do público, sugestões parecidas, cidades e bairros, estimativa de público, públicos salvos, pixels e páginas.
- **Escreve** (sempre em duas etapas): ligar/pausar/arquivar (`preparar_status`), mudar orçamento (`preparar_orcamento`), renomear, criar campanha, conjunto e anúncio, duplicar. Fila: `confirmar_acao`, `cancelar_acao`, `acoes_pendentes`; trilha em `historico_acoes`.

**O que não faz:** palavra-chave (o Meta segmenta por interesses, comportamentos, idade e local; use `pesquisar_interesses`) e a Biblioteca de Anúncios de concorrentes.

## Proteções embutidas

- Tudo que é criado nasce **pausado**. Ligar (`ACTIVE`) é ação à parte e avisa que passa a gastar.
- Orçamento diário acima de `LIMITE_ORCAMENTO_DIARIO_REAIS` (padrão R$ 200) é recusado.
- Prévia com código `EP-XXXXX` (uso único, 15 min); só `confirmar_acao` executa. Arquivar exige `confirmo_irreversivel=true`.
- `appsecret_proof` em toda chamada à Meta; tokens mascarados em saída, log e auditoria.
- Anúncios só aceitam link e imagem em `https`; conjunto exige segmentação por local.

## Configuração na Meta (uma vez)

1. Crie um app em [developers.facebook.com](https://developers.facebook.com) (tipo Empresa, produto API de Marketing), ligado ao seu portfólio empresarial.
2. Em [business.facebook.com/settings](https://business.facebook.com/settings), crie um **usuário do sistema** (Administrador).
3. Atribua a ele as contas de anúncios (controle total), as páginas e o app.
4. Gere o token com as permissões `ads_management`, `ads_read`, `business_management`, `pages_show_list`, `pages_read_engagement`. Ele vai em `META_ACCESS_TOKEN`; a chave secreta do app (*Configurações do app → Básico*) vai em `META_APP_SECRET`. Guarde os dois no painel de segredos do host, **nunca** no repositório.

> Para um uso só de análise, gere o token **sem** `ads_management`: o servidor continua lendo, e a Meta deve recusar qualquer escrita (confira com uma ação de teste). É a defesa mais forte, porque não depende de confirmação.

## Começando

```bash
git clone https://github.com/RicardovSantos/meta-ads-mcp
cd meta-ads-mcp
cp .env.example .env        # preencha (tabela abaixo)
docker compose up --build   # ou: pip install -r requirements.txt && python -m app.server
```

Endpoint: `http://127.0.0.1:8000/<MCP_SECRET>/mcp`. Para expor na internet, coloque um proxy reverso com HTTPS. No Claude: *Configurações → Conectores → Adicionar conector personalizado*. Também aceita `Authorization: Bearer <MCP_SECRET>`. **A URL com o segredo é a senha do MCP**: se vazar, troque `MCP_SECRET` e reinicie.

### Variáveis de ambiente

| Variável | Obrigatória | Onde obter / para quê |
|---|---|---|
| `MCP_SECRET` | **sim** | Mínimo 24 caracteres: `python -c "import secrets;print(secrets.token_urlsafe(32))"`. Sem ele o servidor não sobe |
| `META_ACCESS_TOKEN` | **sim** | Token do usuário do sistema (passo 4 acima). Sem ele o servidor não sobe |
| `META_APP_SECRET` | recomendada | Chave secreta do app; ativa o `appsecret_proof` em toda chamada |
| `META_API_VERSION` | não | Padrão `v26.0` |
| `LIMITE_ORCAMENTO_DIARIO_REAIS` | não | Teto de orçamento diário em R$ (padrão 200) |
| `AUDITORIA_ARQUIVO` | não | Padrão `/data/auditoria.jsonl` (monte `/data` como volume) |
| `PORT` | não | Padrão `8000` |

## Testes

```bash
pip install -r requirements.txt pytest
python -m pytest -q          # ou: python -m unittest discover -s tests
```

Os 22 testes rodam sem rede nem credencial (cliente da Meta simulado). Cobrem prévia sem escrita, código de uso único e expiração, teto de orçamento, criação pausada, trava de arquivamento, mascaramento e autenticação por caminho. O CI roda testes e varredura de segredos (gitleaks).

## Segurança e limitações

Veja [SECURITY.md](SECURITY.md).

## Licença

[MIT](LICENSE) · Ricardo Santos
