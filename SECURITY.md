# Segurança

## Modelo de ameaça (resumo)

Este servidor acessa contas de anúncios do Meta e pode **gastar dinheiro** (ligar campanhas, subir orçamento). Leitura é livre; **toda mudança passa por prévia, código e confirmação**, e tudo que é criado nasce pausado.

| Risco | Defesa |
|---|---|
| Acesso sem credencial | `MCP_SECRET` com no mínimo 24 caracteres e `META_ACCESS_TOKEN` obrigatório: sem eles o servidor **recusa subir**. Comparação em tempo constante (`hmac.compare_digest`). Qualquer caminho sem o segredo responde 404; `/health` devolve só status |
| Mudança executada sem querer | `preparar_*` nunca escreve; só `confirmar_acao` executa. Código de **uso único**, expira em 15 min, cancelável. Coberto por testes |
| Gasto inesperado | Campanha, conjunto e anúncio nascem pausados; ligar é ação separada com aviso. Orçamento diário acima de `LIMITE_ORCAMENTO_DIARIO_REAIS` é recusado |
| Arquivamento irreversível | Exige `confirmo_irreversivel=true` além do código |
| Token roubado em trânsito | `appsecret_proof` (HMAC do token com a chave do app) em toda chamada, quando `META_APP_SECRET` está definido |
| Vazamento de credenciais | Só em variável de ambiente, fora da URL; mascaradas em saídas, erros, logs e auditoria |
| Texto de terceiros virar instrução | Nomes de campanha, textos de anúncio e respostas da Meta são tratados como dados |
| Container com privilégio demais | Roda como usuário sem privilégios (uid 10001) |

## O que **não** está coberto

- **A confirmação é uma convenção, não uma barreira técnica.** O servidor não sabe se uma pessoa aprovou a prévia: quem chama `confirmar_acao` com o código correto executa. A proteção depende de o cliente (o Claude) só confirmar após o OK explícito do usuário e de o `MCP_SECRET` estar protegido. Um agente induzido por texto malicioso poderia tentar confirmar sozinho. O teto de orçamento e o início pausado limitam o estrago, mas não o eliminam. A defesa mais forte é gerar o token **sem** `ads_management` quando só análise basta.
- O teto vale por orçamento diário informado ao servidor; ele não limita o gasto total de uma conta nem soma vários conjuntos.
- O token do usuário do sistema não expira. Quem o tem acessa tudo que foi atribuído ao usuário: dê só as contas necessárias e revogue em *Usuários do sistema → Revogar tokens* se houver suspeita.
- Conforme o padrão da Graph API, o token segue como parâmetro de consulta (`access_token`) nas chamadas HTTPS à Meta; o servidor não o registra em log, mas qualquer proxy de saída que registre URLs o veria.
- O segredo vai na URL (`/<MCP_SECRET>/mcp`) por compatibilidade com clientes que não enviam cabeçalho. Logs de proxy podem registrar a URL: trate-a como senha. O cabeçalho `Authorization: Bearer` também é aceito.
- A proteção contra DNS rebinding do SDK está desligada (atrás de proxy com domínio próprio); o segredo é a defesa.
- Não há TLS embutido nem limite de requisições de entrada: use proxy reverso. O segredo é único, sem rotação automática (troque `MCP_SECRET` e reinicie).

## Desligar em emergência

Pare o serviço e revogue o token (*Usuários do sistema → Revogar tokens*).

## Reportar uma vulnerabilidade

Abra uma *security advisory* privada em **Security → Report a vulnerability** neste repositório. Não abra issue pública com detalhes de exploração.
