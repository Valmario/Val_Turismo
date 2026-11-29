# Val Turismos: arquitetura técnica

Projeto **exclusivamente de estudo**. Todos os dados (clientes, preços, datas, telefone, endereço) são fictícios e o pagamento é **simulado**. Não há serviço externo, API paga ou gateway de pagamento.

## Visão geral

```
val_turismo/
├── index.html, style.css, script.js     Front-end do site (HTML/CSS/JS puro; funciona sozinho, sem servidor)
├── conta.html, conta.js                 Página "Minha conta": entrar, reservas, pagamento simulado, painel da equipe
├── images/                              Logo e fotos dos destinos
├── tests/test_site.py                   Teste de navegador do front-end (Playwright)
├── backend/
│   ├── run.py                           Ponto de entrada: python -m backend.run
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py                  Fábrica create_app(): junta tudo
│   │   ├── config.py                    Configuração (variáveis de ambiente VAL_*)
│   │   ├── db.py + schema.sql           Conexão SQLite, transações e o esquema
│   │   ├── errors.py                    Erros de negócio e formato único de erro
│   │   ├── validators.py                Validação de entrada
│   │   ├── security.py                  Sessão, usuário atual, papéis e proteção CSRF
│   │   ├── seed.py + seed_data.py       Dados fictícios de demonstração
│   │   ├── routes/                      Camada HTTP (blueprints): só lê o pedido e devolve JSON
│   │   └── services/                    Regras de negócio e SQL (uma por assunto)
│   └── tests/                           Testes do back-end (pytest)
└── docs/ARQUITETURA.md                  Este documento
```

Camadas: **rota** (HTTP) → **serviço** (regras e SQL) → **banco**. A rota não tem regra de negócio; o serviço não conhece HTTP além do usuário recebido.

O site original continua funcionando **sem o back-end**: aberto direto no navegador, a reserva gera o resumo na tela como antes. Com o servidor no ar (`/api/saude` responde), o mesmo formulário passa a enviar a reserva para a API e usa as saídas reais do banco.

## Como rodar

```bash
pip install -r backend/requirements.txt
python -m backend.run          # http://127.0.0.1:5000  (site e API juntos)
python -m pytest backend/tests # testes do back-end
python tests/test_site.py      # teste de navegador (precisa de: pip install playwright && playwright install chromium)
```

O banco `backend/data/valturismo.db` é criado e populado na primeira execução. Para recriar do zero (por exemplo, depois de mudar o esquema), apague o arquivo. Variáveis: `VAL_DATABASE` (caminho do banco), `VAL_SECRET_KEY` (chave da sessão), `VAL_COOKIE_SECURE=1` (cookie só por HTTPS).

Usuários de demonstração (senhas públicas de propósito):

| Papel | E-mail | Senha |
|---|---|---|
| admin | admin@valturismo.example | Admin@2026demo |
| atendente | atendente@valturismo.example | Atende@2026demo |
| cliente | cliente@valturismo.example | Cliente@2026demo |
| cliente | davi@valturismo.example | Cliente@2026demo |

## Modelo de dados

```mermaid
erDiagram
    usuarios ||--o| clientes : "é"
    clientes ||--o{ reservas : faz
    planos ||--o{ reservas : "combo de"
    reservas ||--|{ reserva_itens : contém
    pacotes ||--o{ reserva_itens : "vendido em"
    saidas ||--o{ reserva_itens : "escolhida em"
    destinos ||--o{ pacotes : tem
    pacotes ||--o{ saidas : oferece
    reservas ||--o{ pagamentos : recebe
```

- **usuarios**: login, `senha_hash`, `papel` (cliente, atendente, admin), `ativo`.
- **clientes**: dados de contato de um usuário cliente (telefone, cidade).
- **destinos**: catálogo completo (país, UF/estado, cidade, descrição, categorias, pontos turísticos, atrações, passeios, melhor época, latitude/longitude, quantidade de fotos, `publicado`, `continente`, `duracao`, `experiencia`, `destaque` e `legendas`, os textos alternativos das fotos). As listas ficam em colunas JSON. A tabela foi refeita para aceitar destinos fora do Brasil (`regiao = 'exterior'`); `db.py` migra bancos antigos e preenche o catálogo dos 12 destinos de demonstração e, uma vez, os 186 da expansão (`destinos_expansao.json`, total de 198).
- **pacotes**: ligados a um destino; duração, transporte (avião, ônibus, translado, local), `perfil` (praia ou estrada), preço por pessoa e para casal (`preco_casal_centavos`), hospedagem, alimentação, listas em JSON (`categorias`, `passeios`, `nao_inclui`, `formas_pagamento`) e `condicoes`. Nacional/internacional é derivado do destino; o retorno da saída é saída + dias − 1.
- **saidas**: datas oferecidas pela agência, com `vagas_total` e `vagas_disponiveis`.
- **planos**: Pé na Areia (só praias), Pé na Estrada (só serra e natureza) e Xodó (todos). `perfil` NULL significa "todos".
- **reservas / reserva_itens**: reserva com pessoas, desconto e total; cada item guarda o **preço do momento** (mudar o preço depois não altera reservas antigas). Um pacote avulso tem 1 item; um combo de plano tem 2 ou 3.
- **orcamentos**: pedidos de hospedagem/roteiro da seção Serviços (sem conta). Campos por serviço (`noites`, `quarto` / `viajantes`, `ritmo`), `status` (`novo → em_contato → orcado → fechado | perdido`), `resposta`, `valor_estimado_centavos` e `reserva_id` quando vira reserva.
- **limites_envio**: limite por IP guardado no banco (criar pedido: 5 por 10 min; consultar: 20 por 10 min), sobrevive a reinícios.
- **pagamentos**: simulados; só os 4 últimos dígitos do cartão são guardados.

Valores em **centavos inteiros**. Integridade garantida no banco: chaves estrangeiras ligadas, `CHECK` nos domínios (papel, status, pessoas de 1 a 10, vagas nunca negativas), `UNIQUE` em e-mail, slug e (pacote, data).

## Regras de negócio

- **Reserva avulsa**: 1 pacote, 1 a 10 pessoas, uma saída da agência (`saida_id`) **ou** uma data desejada (de 7 dias a 1 ano à frente), nunca as duas.
- **Combo de plano**: 2 destinos têm 10% de desconto e 3 destinos, 20% (`DESCONTO_COMBO`). Cada plano só aceita os destinos do seu perfil, sem repetir destino; datas a combinar.
- **Vagas**: a baixa é atômica (`UPDATE ... WHERE vagas_disponiveis >= pessoas`), então duas reservas simultâneas não passam do limite. Cancelar devolve as vagas.
- **Status da reserva**: `pendente → confirmada | cancelada`, `confirmada → concluida | cancelada`. Cancelar estorna pagamentos aprovados.
- **Pagamento (simulado)**: Pix aprova na hora; cartão valida número (Luhn), validade e CVV, e um cartão terminado em `0000` é recusado (cartão de teste: `4000 0000 0002 0000`); boleto fica pendente até a equipe marcar como compensado. Pagamento aprovado confirma a reserva.

## Autenticação e permissões

- Sessão por **cookie assinado** (Flask), `HttpOnly`, `SameSite=Lax`. Senhas com hash (scrypt, via Werkzeug). Login limpa a sessão anterior (evita fixação de sessão).
- Mensagem única "e-mail ou senha incorretos" e mesmo custo de hash exista ou não o e-mail (não revela quais e-mails existem). Bloqueio de 10 minutos após 5 falhas.
- O cadastro público **só cria clientes**; promover alguém é ação do admin.
- **CSRF**: toda escrita em `/api` exige `Content-Type: application/json`, o que um formulário de outro site não consegue enviar, somado a `SameSite=Lax`.

| Ação | Anônimo | Cliente | Atendente | Admin |
|---|---|---|---|---|
| Ver pacotes, destinos, saídas, planos | sim | sim | sim | sim |
| Criar conta, entrar | sim | sim | sim | sim |
| Criar reserva, pagar, cancelar | não | só as suas | não cria; vê e cancela todas | idem atendente |
| Ver reservas | não | só as suas | todas | todas |
| Mudar status, resolver boleto, listar clientes | não | não | sim | sim |
| Criar/editar/excluir pacotes e saídas, mudar papéis | não | não | não | sim |

Reserva ou pagamento de outro cliente responde **404** (e não 403), para não revelar que existe.

## API

Todas as respostas são JSON. Erros seguem sempre `{"erro": {"codigo", "mensagem", "campos"}}`, com `campos` indicando cada campo inválido.

| Método e rota | Papel | O que faz |
|---|---|---|
| GET `/api/saude` | público | Verifica se o servidor está no ar |
| POST `/api/auth/cadastro` | público | Cria conta de cliente |
| POST `/api/auth/login`, `/logout` · GET `/api/auth/eu` | público / logado | Sessão |
| GET `/api/destinos?q=&regiao=&pais=&estado=&categoria=` | público | Destinos publicados, com filtros (`regiao`: norte, nordeste, centro-oeste, sudeste, sul, internacional) |
| GET `/api/destinos/<slug>` | público (admin vê rascunhos) | Destino completo, galeria e pacotes relacionados |
| GET · POST `/api/admin/destinos` · PATCH · DELETE `/api/admin/destinos/<slug>` | admin | Listar (com rascunhos), cadastrar (nasce como rascunho), editar, publicar (`publicado`) e excluir (bloqueado se houver pacotes ou pedidos ligados) |
| GET `/api/planos` | público | Lista |
| GET `/api/pacotes?regiao=&q=&ordem=&categoria=` | público | Lista com filtro, busca, categoria e ordem (`menor`, `maior`) |
| GET `/api/servicos/opcoes` | público | Cidades de voo, destinos com hotel e locais de retirada de veículos |
| POST `/api/servicos/voos/busca` · `/hoteis/busca` · `/veiculos/busca` | público | Buscas nos dados demonstrativos; os totais são calculados no servidor |
| POST `/api/servicos/orcamento` | público (limite por IP) | Cotação de um voo, quarto ou veículo escolhido, vira pedido de orçamento |
| GET · POST `/api/admin/servicos/<tipo>` · PATCH · DELETE `/<id>` | admin | Gerencia `voos`, `hoteis` e `veiculos` |
| POST `/api/simulacao` | público | Pesquisa pacotes compatíveis com a viagem e devolve a estimativa demonstrativa por item (não grava nada) |
| POST `/api/simulacao/orcamento` | público (limite por IP) | Cria o pedido de orçamento (serviço `roteiro`) com o resumo da simulação, recalculada no servidor |
| GET `/api/pacotes/<slug>` · `/saidas` | público | Detalhe e saídas com vagas |
| POST `/api/reservas` | cliente | Cria reserva (`pessoas`, `itens`, `plano` opcional) |
| GET `/api/reservas?status=` · `/<id>` | logado | Lista e detalhe (cliente: só as suas) |
| POST `/api/reservas/<id>/cancelar` | dono ou equipe | Cancela |
| PATCH `/api/reservas/<id>/status` | equipe | Confirma ou conclui |
| POST `/api/reservas/<id>/pagamentos` · GET | dono ou equipe | Paga (`metodo`: pix, cartao, boleto) e lista |
| PATCH `/api/pagamentos/<id>` | equipe | Aprova ou recusa boleto |
| POST `/api/orcamentos` | público | Pede orçamento de hospedagem ou roteiro |
| GET `/api/orcamentos/consulta?numero=&telefone=` | público | Cliente acompanha o próprio pedido (exige número **e** telefone; devolve só status, resposta e valor) |
| GET `/api/orcamentos?status=&servico=&q=&de=&ate=` | equipe | Lista com filtros e busca |
| GET `/api/orcamentos/resumo` | equipe | Totais, por status/serviço, últimos 14 dias e % fechados |
| PATCH `/api/orcamentos/<id>` | equipe | Muda status, resposta e valor estimado |
| POST `/api/orcamentos/<id>/reserva` | equipe | Gera a reserva do pacote do destino para um cliente (`cliente_email`) e fecha o pedido |
| GET `/api/clientes` | equipe | Lista de clientes |
| GET `/api/painel/menu` | equipe | Seções e nível de acesso do perfil de quem chama |
| GET `/api/painel/dashboard` · `/financeiro` · `/relatorios/<tipo>` | equipe / admin | Indicadores, pagamentos e relatórios (JSON; a tela gera o CSV) |
| GET · POST · PATCH · DELETE `/api/painel/clientes` · `/usuarios` | equipe / admin | Cadastro de clientes e da equipe |
| POST · DELETE `/api/painel/reservas` · `/orcamentos` · `/solicitacoes` | equipe / admin | Cadastro e exclusão feitos pelo painel |
| PATCH `/api/painel/financeiro/<id>` · GET · PUT `/api/painel/configuracoes` | admin | Compensar, recusar ou estornar pagamento; dados da agência |
| `/api/admin/servicos/fornecedores` | admin | CRUD genérico (mesmo motor dos serviços) |
| POST `/api/auth/recuperar` · `/api/auth/redefinir` | público | Código de recuperação (hash, 30 min, uso único, 5 tentativas) e nova senha |
| GET `/api/cliente/painel` · GET/PATCH `/api/cliente/perfil` · POST `/api/cliente/senha` | cliente | Painel e dados do próprio cliente |
| GET `/api/cliente/roteiro/<reserva>/<pacote>` | cliente | Roteiro da viagem (404 se a reserva não é dele) |
| POST `/api/cliente/orcamentos/vincular` · `/api/cliente/solicitacoes` | cliente | Vincula pedido (nº + telefone); abre solicitação |
| GET `/api/solicitacoes` · PATCH `/<id>` | equipe | Fila de atendimento: status e resposta |
| PATCH `/api/clientes/<usuario_id>` | admin | Ativa/desativa conta de cliente |
| GET · POST · PATCH · DELETE `/api/admin/servicos/roteiro` (`?pacote=slug`) e `/documentos` | admin | Roteiro dos pacotes e documentos das reservas |
| GET · POST `/api/admin/pacotes` · PATCH · DELETE `/<slug>` | admin | Lista (com inativos), cria, edita e exclui pacotes (409 se há reservas) |
| POST `/api/admin/saidas` · PATCH · DELETE `/<id>` | admin | Gerencia datas e vagas das saídas |
| PATCH `/api/admin/usuarios/<id>/papel` | admin | Muda o papel (nunca o próprio) |

Códigos: 400 corpo inválido, 401 sem login, 403 sem permissão, 404, 409 conflito (vagas, status, pagamento duplicado), 422 validação, 429 muitas tentativas, 500 erro interno (sem detalhes técnicos na resposta).

## Validação e erros

`validators.Validador` junta **todos** os erros de uma vez (ex.: nome, e-mail e senha inválidos voltam juntos). Os serviços revalidam regras que dependem do banco (pacote existe, saída é do pacote, vagas). Erros inesperados vão para o log e o cliente recebe só uma mensagem genérica. O servidor serve arquivos do front-end por **lista permitida** (`routes/web.py`), para não expor `backend/`, o banco ou o `.git`, e normaliza o caminho para bloquear `../`.

## Área do cliente: tabelas e regras

`clientes` ganhou data de nascimento, endereço e contato de emergência; `orcamentos.cliente_id` liga pedidos feitos logado; novas tabelas `recuperacoes_senha`, `solicitacoes`, `roteiro_itens` (dia 0 = informações) e `documentos`. Bancos antigos recebem as colunas por `ALTER TABLE` e o roteiro de demonstração é semeado na migração. Atalho documentado: sessões abertas não são encerradas após redefinir a senha.

## Painel administrativo: tabelas e regras

Novas tabelas `fornecedores`, `promocoes` (cupom, % de desconto 1 a 50, período, pacote opcional) e `configuracoes` (chave/valor com padrões no código). `painel_service.SECOES` é a única fonte das permissões: `/api/painel/menu` entrega ao front só o que o perfil vê e a rota confere de novo. O front usa um motor único de cadastro (`crud` em `admin.js`). Atalhos documentados: promoções e configurações são registros de consulta (o preço da reserva não aplica o cupom e o site público não lê as configurações); relatórios mostram até 200 linhas na tela (o CSV leva todas).

## CRM: tabelas e regras

`clientes` ganhou `cpf` (identificador demonstrativo, sem validação de CPF real), `whatsapp`, `estado`, `preferencias` e `observacoes` (internas, o cliente nunca as vê). Novas tabelas: `crm_oportunidades` (etapa, valor, origem, destino, responsável, `orcamento_id` e `reserva_id` de origem, motivo da perda), `crm_historico` (cada mudança de etapa; base dos relatórios de conversão) , `crm_contatos` (tipo contato ou atendimento, canal, resumo) e `crm_lembretes`. A classificação do cliente não é guardada: `crm_service.classe` calcula na hora.

`crm_service.sincronizar` é chamado por `orcamento_service`, `reserva_service` e `pagamento_service` na mesma transação: a reserva manda na etapa; sem reserva, o status do pedido manda. Só avança (as etapas finais valem sempre). `vincular_reserva` junta a oportunidade do pedido com a da reserva gerada. Banco anterior ao CRM recebe as colunas por `ALTER TABLE` e as oportunidades vêm de `sincronizar_tudo`. Conversão: uma oportunidade conta em cada etapa que alcançou, pelo maior ponto do histórico.

Rotas em `/api/painel/crm/*` (resumo, funil, oportunidades, clientes e ficha, contatos, lembretes, conversão, responsáveis); seção `crm` em `SECOES` (atendente e administrador veem e editam) e `SO_ADMIN['crm'] = ('excluir',)` para oportunidades e contatos.

## Propostas comerciais: tabelas e regras

`propostas` (cliente, `orcamento_id` da solicitação de origem, destino, pacote opcional, adultos, crianças, período, transporte, hospedagem, passeios em JSON, desconto, `total_centavos` já com desconto, formas de pagamento, validade, condições, status e `reserva_id`), `proposta_itens` (tipo, descrição, quantidade, valor unitário em centavos) e `proposta_historico` (autor, ação, detalhe). `crm_oportunidades.proposta_id` liga a oportunidade; o banco antigo recebe a coluna por `ALTER TABLE` e as propostas de demonstração entram uma vez (`completar_propostas`).

`proposta_service` concentra as regras: validação no servidor, total calculado, máquina de status (`TRANSICOES`), expiração preguiçosa (`expirar` roda ao listar ou abrir; não há agendador), histórico com diferença campo a campo e `converter`, que insere a reserva direto com o total negociado (a reserva do site continua calculando o preço pelo pacote). `proposta_pdf` desenha o PDF com ReportLab. As rotas ficam em `/api/painel/propostas/*` e usam a seção `orcamentos` de `SECOES`; excluir é `so_admin`. Atalhos: a reserva convertida usa a data de ida (sem saída e sem baixa de vagas) e o preço do item é o total dividido pelos passageiros.

## Financeiro: tabela e regras

Uma tabela, `lancamentos`: `tipo` (receber, pagar, desconto), `categoria`, `valor_centavos`, `competencia`, `vencimento`, `pago_em`, `status` (aberto, pago, cancelado; vencido e pendente são calculados), vínculos opcionais (cliente, pacote, reserva, responsável, fornecedor) e `grupo/parcela/parcelas` para parcelamentos. Um CHECK garante que pago e `pago_em` andam juntos. `financeiro_service` calcula indicadores, gráficos, fluxo e relatórios em memória a partir de `listar` (até 1000 linhas por consulta); `financeiro_export` gera Excel (openpyxl) e PDF (ReportLab, mesmo cabeçalho do PDF da proposta). `sincronizar_reserva` é chamado onde o CRM também é: criação e mudança de status da reserva, pagamento, estorno, exclusão e conversão de proposta. Atalhos: uma venda parcelada é baixada à mão, parcela por parcela; o estorno manual de um pagamento reabre a venda sem gerar reembolso; o banco antigo ganha os lançamentos a partir das reservas existentes.

## Marketing: tabelas e regras

`campanhas` (tipo, título, código opcional e único, `desconto_tipo`/`desconto_valor`, `minimo_centavos`, `teto_centavos`, período, `limite_uso`/`usos`, escopo por `pacote_id` ou `destino_id`, `banner`, `publica`, `status` rascunho/publicada/encerrada) e `campanha_eventos` (visualização, solicitação, conversão; os reais apontam para o pedido e há um índice único por tipo e pedido). `orcamentos` ganhou `campanha_id`, `cupom_codigo` e `desconto_centavos`. Valores em centavos no banco e em reais na API.

`pontos_mapa` (mapa interativo: praias, restaurantes, parques, pontos turísticos, aeroportos e terminais; destinos e hotéis entram no mapa direto das suas tabelas). Rotas públicas `GET /api/mapa` e `/api/mapa/<slug>`; cadastro pelo painel em `/api/admin/servicos/pontos`.

`avaliacoes` e `avaliacao_fotos` (uma avaliação por item de reserva concluída, moderação, fotos em BLOB; rotas `/api/cliente/avaliacoes`, `/api/destinos/<slug>/avaliacoes`, `/api/avaliacoes/fotos/<id>` e `/api/painel/avaliacoes`); `indicacao_regras` (linha única editável), `indicacoes`, `beneficios` e `clientes.codigo_indicacao` (programa de indicação; rotas `/api/cliente/indicacao`, `/api/indicacao/<código>` e `/api/painel/indicacoes`). A conversão é conferida contra `reservas` e `pagamentos` em `indicacao_service.sincronizar`.

`roteiros_salvos` (planejador): `cliente_id`, `titulo`, `entrada` (JSON validado) e `plano` (instantâneo gerado pelo servidor). Rotas: `POST /api/planejador/gerar` (público, com limite por IP) e `/api/planejador/roteiros` (só cliente, sempre filtrando pela sessão).

`marketing_service` concentra tudo: `_situacao` calcula ativa/agendada/esgotada/expirada; `cupom` valida o código; `avaliar` calcula o desconto de um total para um pacote/destino; `reservar_uso` faz `UPDATE ... WHERE usos < limite_uso` (atômico) e `devolver_uso` desfaz se o pedido falhar. `simulador_service` chama `cupom` e `avaliar` e nunca confia no desconto vindo do navegador. `orcamento_service` registra a conversão quando o pedido vira `fechado` (mesmo ponto onde o CRM é sincronizado). Rotas: `/api/promocoes` e `/api/promocoes/visualizacoes` (públicas, a segunda limitada por IP) e `/api/painel/marketing/...` (seção `promocoes`, só administrador). O antigo cadastro simples de promoções (`/api/admin/servicos/promocoes`) foi substituído; as linhas existentes de bancos antigos viram campanhas do tipo cupom na migração (`seed.completar_marketing`).

## Testes

- `backend/tests` (188 testes): catálogo, destinos (filtros, rascunho x publicado, administração, migração, cópia estática em dia), consistência dos dados com o `index.html`, autenticação, bloqueio de login, permissões por papel, validações, reservas, combos, vagas, cancelamento, pagamentos, orçamentos (status, filtros, consulta, limite no banco, migração, reserva), planejador de viagens (motor de regras, validação, roteiros salvos e isolamento), mapa interativo (pontos, detalhe, rascunho e administração), avaliações (viagem concluída, moderação, fotos, isolamento) e programa de indicação (código, conversão validada, antifraude, regras) e acesso a arquivos.
- `backend/tests/test_crm.py`: cadastro e classificação, funil acompanhando pedido, reserva e pagamento, perda com motivo, lembretes, conversão e permissões. `tests/test_crm_live.py` percorre o CRM no navegador.
- `backend/tests/test_propostas.py`: total e validação, status e histórico, expiração, conversão em reserva, fases e CRM, PDF e permissões. `tests/test_propostas_live.py` percorre lista, editor, PDF e conversão no navegador.
- `backend/tests/test_financeiro.py`: indicadores, filtros, baixa/estorno, parcelamento, integração com reservas, fluxo, exportação e permissões. `tests/test_financeiro_live.py` percorre as abas, filtros, exportações e o celular.
- `backend/tests/test_marketing.py`: ciclo da campanha, validações, cupom no simulador (teto, fixo, mínimo, escopo, vencido, esgotado), limite de uso e devolução quando o pedido falha, conversão contada uma vez, visualizações só de campanha pública e permissões. `tests/test_marketing_live.py` percorre banner, página Promoções, cupom no simulador, painel (criar, publicar, encerrar), indicadores e celular.
- `tests/test_site.py`: front-end no navegador (busca, ordem, planos, combos, popups, reserva).

Testes de navegador (Playwright, da raiz do projeto): `python3 -I tests/test_site.py` (site sem servidor) e `python3 -I tests/test_servicos_live.py` (sobe o servidor e percorre pedido → resposta da equipe → acompanhamento → reserva).

## Limites conhecidos (por ser estudo)

- SQLite e servidor de desenvolvimento do Flask: para produção, trocar por PostgreSQL e Gunicorn atrás de HTTPS.
- Bloqueio de login em memória (zera ao reiniciar e não vale entre processos).
- `SECRET_KEY` padrão embutida: defina `VAL_SECRET_KEY` fora do estudo.
- Sem envio de e-mail (o código de recuperação aparece na tela em modo demonstração) e sem migrações de esquema (apague o banco para recriar).
- Pagamento simulado: não use dados reais de cartão.
