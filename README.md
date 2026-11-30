# Val_Turismo

Este é um projeto criado para demonstrar a aplicação de conceitos e aplicações da propriedade flexbox na criação de layouts responsivos. O layout de uma agência fictícia de turismo foi desenvolvido seguindo as orientações da aula "Posicionando elementos com Flexbox em CSS", ministrada por Karen Santos na plataforma Digital Innovation One Inc.

## Tecnologias Utilizadas
- HTML5
- CSS3 (flexbox, grid e variáveis CSS)
- JavaScript puro, sem dependências

## Funcionalidades
- **Layout responsivo** com flexbox, funcionando de 320px até telas grandes, com estrutura semântica (`nav`, `main`, `section`).
- **Tema claro e escuro:** o botão no cabeçalho alterna o tema. O site começa no tema do sistema e lembra a escolha da pessoa.
- **Planos:** três planos com nomes regionais (Pé na Areia, Pé na Estrada e Xodó), cada um com foto de um destino.
- **Nomes regionais:** cada pacote tem um nome de sabor nordestino (o `<h3>`) e o destino logo abaixo (`.pacote-local` e `data-destino`), por exemplo "Bora pra Jeri" para Jericoacoara.
- **Pacotes por região:** 12 destinos no Ceará, no Nordeste e no Brasil, com saídas de Fortaleza e filtro por região.
- **Início:** logo da marca (em `images/logo/`, com versões horizontal, vertical, fundo escuro, ícone e monocromática), foto de destaque que troca sozinha, seção Quem Somos e "Destinos em Destaque", que mostra até 4 pacotes que já têm foto de capa.
- **Guia da cidade:** a janela de cada pacote traz um guia com sobre o destino, cultura, o que fazer e quando ir. O texto fica no `index.html`, dentro de `<div class="guia">` em cada `<article>`.
- **Acessibilidade:** foco visível no teclado, filtros e botão de tema com `aria-pressed`, contraste revisado nos dois temas e respeito a `prefers-reduced-motion`.

- **Fotos dos destinos:** cada card mostra uma foto de capa e, ao clicar no card (ou em "Ver fotos"), abre uma janela com galeria de até 5 fotos, com setas que dão a volta (da última foto para a primeira), ESC e clique fora para fechar.

Os preços dos pacotes são ilustrativos, por pessoa em quarto duplo, apenas para demonstração.

## Fotos dos destinos
O repositório traz fotos dos 12 destinos. Para trocar ou acrescentar, coloque as suas em `images/destinos/<pasta>/`, sempre em `.jpg`:

- `capa.jpg`: foto do card (sugestão: 1200 × 750 px, ideal abaixo de 200 KB).
- `1.jpg` a `5.jpg`: fotos da galeria. Pode usar de 1 a 5; as que não existirem são ignoradas.

Enquanto não houver `capa.jpg`, o card mostra o degradê com a sigla do estado, e a janela abre só com as informações do pacote.

| Destino | Pasta |
|---|---|
| Jericoacoara | `jericoacoara` |
| Fortaleza | `fortaleza` |
| Canoa Quebrada | `canoa-quebrada` |
| Guaramiranga | `guaramiranga` |
| Porto de Galinhas | `porto-de-galinhas` |
| Lençóis Maranhenses | `lencois-maranhenses` |
| Salvador | `salvador` |
| Maragogi | `maragogi` |
| Rio de Janeiro | `rio-de-janeiro` |
| Foz do Iguaçu | `foz-do-iguacu` |
| Gramado | `gramado` |
| Bonito | `bonito` |

Use fotos suas ou de bancos com licença livre (Unsplash, Pexels, Wikimedia Commons), respeitando os créditos quando a licença pedir. Para um destino novo, copie um `<article class="pacote">` e use o nome da pasta em `data-slug`.

## Estrutura
- `index.html`: conteúdo da página.
- `style.css`: estilos e cores dos dois temas (variáveis no topo do arquivo).
- `script.js`: tema, filtro, fotos, galeria, guia da cidade e destaques do início.
- `images/logo/`: arquivos da logo (`logo-fundo-escuro.png` no cabeçalho, `favicon.png` e `apple-touch-icon.png`).
- A foto do topo usa `images/destinos/jericoacoara/1.jpg`, `canoa-quebrada/capa.jpg` e `fortaleza/capa.jpg`; troque os caminhos no `<div class="hero-slides">` para usar outras.

Para ver o site, abra o `index.html` no navegador.

## Prévia
![Demonstração: tema, filtros e janela de detalhes](./val-turismo.gif)

![Página completa no tema claro](./val-turismo.png)

![Pacotes no tema escuro](./val-turismo-escuro.png)

Painel administrativo, CRM e propostas comerciais:

![Dashboard do painel administrativo](./val-turismo-painel.png)

![Funil de vendas do CRM](./val-turismo-crm.png)

![Proposta comercial no painel](./val-turismo-propostas.png)

![Financeiro demonstrativo](./val-turismo-financeiro.png)

![Marketing: campanhas e indicadores](./val-turismo-marketing-painel.png)

[Assistir ao vídeo do projeto (1 min)](./val-turismo.mp4)

Os prints, o GIF e o vídeo são gerados do projeto como ele está: `python3 -I tools/gerar_midia.py` (precisa de Chrome, Playwright, Pillow e ffmpeg). Refaça sempre que o visual mudar.

## Deploy
https://valturismo.netlify.app

## Planos e reserva

- **Saiba Mais!** nos planos abre uma janela com foto, para quem é o plano, o que cada item inclui e os pacotes que combinam.
- Na janela do pacote há o seletor de **pessoas** (1 a 10), a **data** (saídas da agência ou outra data) e o **total** calculado.
- As saídas são ilustrativas (sextas-feiras a cada 14 dias) e o pedido vira um resumo para enviar à agência. Para enviar direto pelo WhatsApp, preencha a constante `WHATSAPP` no `script.js`.

## Busca, contato e testes

- Na lista de pacotes há **busca por destino** e **ordem por preço**.
- O formulário de reserva pede nome e WhatsApp, e o resumo do pedido leva esses dados.
- `tests/test_site.py` abre o site num navegador e confere busca, ordem, popups, total e galeria (`pip install playwright`, `playwright install chromium`, `python tests/test_site.py`).
- **Fotos:** as imagens de `images/destinos` são de uso ilustrativo neste projeto de estudo. Para publicar de verdade, troque por fotos próprias ou de bancos livres, como Unsplash ou Pexels.
- Telefone, endereço, preços e datas de saída são fictícios.

## Página inicial
Menu (Quem Somos, Serviços, Destinos, Pacotes, Planos, Contato), banner com fotos e **busca de viagens** (destino + região), destinos em destaque, **pacotes promocionais** (combos com 10% ou 20%, com os preços do catálogo), Quem Somos, Serviços, **diferenciais**, catálogo de pacotes, planos, **depoimentos de exemplo** (8 pessoas fictícias, fotos ilustrativas em `images/depoimentos/`; no celular viram um carrossel com pontos), faixa de **orçamento**, contato e rodapé institucional. Cores: azul-marinho, azul, laranja e branco; entrada suave ao rolar (desligada com "reduzir movimento").

## Pacotes: paginação e fotos
O catálogo mostra 4 pacotes por página (filtro, busca e ordem valem para todas as páginas e voltam à página 1). Capas e cards promocionais usam fotos 16:9 com `object-fit: cover`; se uma foto falhar, aparece o degradê da marca (com o nome do destino nas promoções), nunca o texto alternativo solto. `data-fotos` em cada pacote diz quantas fotos numeradas existem, para a galeria não pedir arquivos que não há. Teste: `python3 -I tests/test_imagens.py [index.html ou preview.html]`.

## Destinos
`destinos.html` é o catálogo dos **198 destinos** (os 12 iniciais + 186 da expansão: 81 do Brasil, 3 por UF, e 15 em cada um de 7 continentes), em duas áreas (nacionais e internacionais), com filtros por região ou continente, país, estado e categoria (praias, serras, natureza, aventura, turismo cultural, viagens românticas e em família), mais busca. Cada destino tem sua página (`destino.html?slug=gramado`) com descrição, galeria com ampliação, pontos turísticos, atrações, melhor época, passeios, localização (coordenadas aproximadas e link para o mapa) e pacotes relacionados, que levam ao site já filtrados. O administrador cadastra, edita, publica, despublica e exclui destinos em *Minha conta*; um destino novo nasce como rascunho. **Todo o conteúdo é demonstrativo** (textos escritos para o estudo, sem fonte oficial) e as páginas avisam isso. Sem servidor, as páginas usam a cópia `destinos-dados.js`; depois de mudar `backend/app/destinos_data.py`, rode `python -m backend.exportar_dados` (regera também `pacotes-dados.js`). Teste: `python3 -I tests/test_destinos_live.py`.


### Expansão do catálogo
- Os 186 destinos novos moram em `backend/app/destinos_expansao.json` e entram no banco uma única vez (`seed.completar_expansao`, idempotente: não repete slug nem nome+país, não altera os 12 iniciais). Colunas novas em `destinos`: `continente`, `duracao`, `experiencia`, `destaque`, `legendas`.
- Filtros e páginas leem do banco (ou da cópia `destinos-dados.js` sem servidor). A lista tem 36 cards por vez ("Mostrar mais"), busca por nome, cidade, país, atração e ponto turístico, e a página do destino traz duração, tipo de experiência, destinos relacionados e botão de orçamento (reaproveita o formulário do site, `index.html?orcar=<slug>`).
- **Sem preços, pacotes, avaliações ou parcerias inventados**: os novos destinos não têm pacote nem hotel; por isso o Planejador continua só com os destinos que têm hotéis, e o mapa mostra os 198 como pontos.
- Interpretações: Pará #3 = Alter do Chão; Roraima #2 = Monte Roraima (trilha pelo lado venezuelano, dito na descrição); América do Sul #12 = Bogotá. Singapura não tem estado.
- **Fotos**: o ambiente de desenvolvimento não alcança Unsplash, Pexels, Pixabay nem Wikimedia, e não foram usadas imagens geradas. Os 186 novos ficam sem foto (a página mostra um cartão com o nome e o aviso "As fotografias deste destino ainda serão incluídas."). Exceção: **Maceió** (capa + 5) e **São Miguel dos Milagres** (capa + 5) têm fotos enviadas pelo cliente em `images/destinos/<slug>/` (autoria e licença **a confirmar**, ver o `CREDITOS.md` de cada pasta; em Maceió não havia foto identificável de Jatiúca, Pontal da Barra/Lagoa Mundaú nem Jaraguá, e em São Miguel dos Milagres de Toque, Porto da Rua nem pôr do sol). Textos alternativos descritivos ficam em `destinos.legendas`.
- Textos e coordenadas foram escritos para o estudo e precisam de conferência humana antes de uso real. Testes: `backend/tests/test_expansao.py` e `tests/test_destinos_live.py`.

**Pacotes de viagens.** Cada pacote guarda nome, destino, descrição, galeria (as fotos do destino), dias e noites, transporte (avião, ônibus, translado ou local), hospedagem, alimentação, passeios inclusos, serviços não inclusos, valor por pessoa, valor para casal, formas de pagamento (Pix, cartão, boleto) e condições comerciais, tudo no banco. Cada **saída** tem data de saída e vagas; a data de retorno é calculada (saída + dias − 1). Categorias: nacionais e internacionais (vêm do destino), familiares, românticos, excursões e promocionais. No site, o filtro de categoria fica ao lado da busca e cada card mostra selos, próxima saída, vagas e preço (por pessoa e casal). O valor de casal vale só para 2 pessoas sem combo, e o pagamento só aceita as formas que o pacote permite. O administrador, em *Minha conta*, cadastra, edita preços, condições e disponibilidade, ativa/desativa, exclui (se não há reservas) e gerencia as saídas (datas e vagas; as vagas não podem ficar abaixo do já reservado). Teste no navegador: `python3 -I tests/test_pacotes_live.py`. Hospedagem, alimentação e passeios dos pacotes são texto demonstrativo.

**Simulador de viagens** (`simulador.html`). O visitante informa cidade de origem, destino, datas de ida e retorno, adultos, crianças (com a idade de cada uma), tipo de hospedagem, preferência de transporte e orçamento. O back-end (`POST /api/simulacao`) pesquisa os pacotes cadastrados no banco: precisam ter saída com vagas para todos, até 10 dias da data de ida, e o transporte pedido. Orçamento, duração e tipo de hospedagem não excluem, viram sinais no card (dentro ou acima do orçamento, duração parecida...). Pacotes de outras datas aparecem separados. Filtros na tela: preço, duração, destino e categoria. A simulação mostra transporte, hospedagem, alimentação, passeios e outros gastos (10%); nos pacotes, os três primeiros são o preço do catálogo dividido de forma ilustrativa. Menores de 6 anos não pagam hospedagem e passeios, de 6 a 11 pagam 70%. O botão "Solicitar orçamento" (`POST /api/simulacao/orcamento`) cria um pedido do serviço "roteiro" na fila da equipe, com o resumo e o valor recalculado no servidor. **Todos os valores vêm de tabelas demonstrativas em `backend/app/simulador_data.py`, não são cotações de companhias aéreas, hotéis ou ônibus**, e a página avisa isso. Precisa do servidor (sem ele, mostra um aviso). Testes: `backend/tests/test_simulador.py` e `python3 -I tests/test_simulador_live.py`.

**Serviços avulsos** (`servicos.html`, três abas). *Passagens aéreas*: origem, destino, ida e volta, passageiros; cada voo tem companhia fictícia ("... Demo"), número, horários, duração, escalas (com a descrição), bagagem e valor por passageiro por trecho. *Hospedagens*: hotéis com localização, fotos (as do destino), categoria em estrelas, comodidades, tipos de quarto com diárias e avaliações fictícias identificadas como demonstração; o total considera as noites e quantos quartos o grupo precisa. *Aluguel de veículos*: categoria, modelo, locais de retirada e devolução (taxa de R$ 80 se forem diferentes), período, valor e condições de locação. Tudo vem das tabelas `voos`, `hoteis` e `veiculos` (dados de `backend/app/servicos_data.py`), sem nenhuma integração externa, e as telas avisam que não são ofertas nem cotações reais. O botão de cotação cria um pedido na fila da equipe (hospedagem como "hospedagem", o resto como "roteiro"), com o resumo e o total recalculados no servidor. O administrador cadastra, edita, ativa/desativa e exclui voos, hotéis e veículos em *Minha conta, Serviços (administração)*. Testes: `backend/tests/test_servicos.py` e `python3 -I tests/test_servicos_modulo_live.py`.

## Painel administrativo

Página `admin.html` (login só para a equipe; também há link em "Minha conta"). Menu lateral com 15 seções (as 14 pedidas mais o **CRM**): **Dashboard** (clientes, reservas, orçamentos pendentes, pacotes, faturamento simulado, destinos mais procurados, pacotes mais vendidos e gráficos mensais em SVG), **Clientes**, **Destinos**, **Pacotes** (com saídas e roteiro), **Serviços** (voos, hotéis, veículos e documentos), **Reservas**, **Orçamentos**, **Financeiro** (compensar boleto, recusar, estornar), **Marketing** (campanhas e cupons), **Fornecedores**, **Atendimento**, **Relatórios** (vendas, financeiro, clientes, orçamentos e pacotes; CSV e impressão), **Usuários** (equipe) e **Configurações**. Cada seção consulta, cadastra, edita e exclui de verdade no banco SQLite.

**Permissões por perfil** (definidas em `painel_service.SECOES` e aplicadas na API, não só no menu): o *atendente* vê Dashboard, Clientes (consulta), Reservas (muda status), Orçamentos (responde e cadastra) e Atendimento (responde); só o *administrador* cadastra/exclui clientes, cria/exclui reservas, exclui pedidos e solicitações e acessa Destinos, Pacotes, Serviços, Financeiro, Marketing, Fornecedores, Relatórios, Usuários e Configurações. Regras de segurança: ninguém altera o próprio perfil nem exclui a própria conta; cliente com histórico só pode ser desativado; reserva paga precisa ser cancelada (estorna) antes de excluir.

Os gráficos usam dados fictícios gerados na primeira execução (8 clientes, 44 reservas ao longo de 12 meses, pagamentos, pedidos e atendimentos). Testes: `backend/tests/test_painel.py` e `python3 -I tests/test_admin_live.py`.

## Reservas e orçamentos (propostas comerciais)

Na seção **Orçamentos** do painel (`admin.html#orcamentos`) há duas abas: **Propostas** (orçamento personalizado) e **Solicitações** (os pedidos que os clientes fazem pelo site). A venda passa por quatro fases, e cada tela mostra em qual está:

| Fase | O que é | Onde vive |
|---|---|---|
| Solicitação | pedido do cliente (hospedagem ou roteiro) | tabela `orcamentos` |
| Orçamento | proposta comercial elaborada pela equipe | tabela `propostas` |
| Reserva | proposta aprovada e convertida, aguardando pagamento | `reservas` pendente |
| Contratação confirmada | pagamento aprovado | `reservas` confirmada ou concluída |

**Proposta:** cliente, destino, pacote (opcional), passageiros (adultos e crianças, até 10), período, transporte, hospedagem, passeios, linhas de valores individuais (tipo, descrição, quantidade, valor unitário), desconto em %, formas de pagamento (PIX, cartão, boleto), validade e condições comerciais. O total é sempre calculado no servidor (itens × quantidade − desconto) e a tela mostra a conta ao vivo ao editar. A validade não pode passar da data de ida.

**Status:** Em elaboração → Enviado ⇄ Em negociação → Aprovado ou Recusado. **Expirado** é automático: quando a validade vence, a proposta aberta passa a Expirado na próxima consulta (registrada no histórico como "Sistema"); para reabrir, edite com uma nova validade e use **Reabrir**. Aprovado e recusado são finais e não editam. Enviar exige itens e total maior que zero.

**Converter em reserva:** só proposta aprovada com pacote. Cria uma reserva pendente do cliente com o **valor total negociado** (incluindo o desconto da proposta), fecha o pedido de origem e deixa a reserva pronta para o pagamento normal.

**Histórico:** toda criação, edição (com "campo: antes → depois"), mudança de status e conversão guarda autor, data e detalhe.

**PDF:** botão **Baixar PDF** (`GET /api/painel/propostas/<id>/pdf`, gerado com ReportLab) com cabeçalho nas cores e com o logo da ValTurismos, dados da viagem, tabela de valores, total, formas de pagamento, validade, condições e a fase em que a venda está.

**Integração:** a proposta assume a oportunidade do CRM (elaboração = atendimento iniciado, enviada = orçamento enviado, negociação, aprovada = aguardando pagamento, recusada ou expirada = perdida) e, ao virar reserva, a reserva manda. O pedido de origem vai para "Em contato" ao elaborar, "Orçado" ao enviar, "Fechado" ao converter e "Perdido" ao recusar. Em **Reservas** há a coluna **Fase** e o atalho para a proposta de origem.

**Permissões:** atendente e administrador criam, editam e movem propostas; só o administrador exclui (e nunca uma já convertida). Cliente não acessa. Dados fictícios na primeira execução: 14 propostas nos seis status, 3 convertidas em reserva (2 já com pagamento aprovado). Testes: `backend/tests/test_propostas.py` e `python3 -I tests/test_propostas_live.py`.

## Financeiro (demonstrativo)

Seção **Financeiro** do painel (só administrador), para estudo: nenhum gateway real, nenhum dinheiro real. Tudo é registro com data e forma de pagamento.

**Três números que não se misturam:** *faturamento* é o que foi vendido (pago ou não); *recebimento* é o dinheiro que de fato entrou; *lucro* é a receita líquida menos as despesas.

| Indicador | Conta |
|---|---|
| Faturamento bruto | vendas (reservas) no período |
| Receita líquida | vendas + receitas extras − descontos − reembolsos |
| Despesas | fornecedores, comissões, salários, operacional, marketing, impostos |
| Lucro estimado | receita líquida − despesas (e a margem sobre a receita líquida) |
| Valores recebidos / pendentes / vencidos | contas a receber pagas, no prazo e em atraso |
| Saldo de caixa | recebido − pago |

**Abas:** Visão geral (indicadores e gráficos: resultado mensal, receitas e despesas por categoria, comissões por responsável, faturamento por pacote), A receber, A pagar (inclui comissões), Descontos e reembolsos, Parcelamentos, Fluxo de caixa (entradas e saídas realizadas, previstas e saldo acumulado, com 2 meses de projeção), Pagamentos (os pagamentos das reservas, como antes) e Relatórios.

**Lançamentos:** cada linha tem tipo (a receber, a pagar ou desconto), categoria, competência (dia do fato), vencimento, data de pagamento, cliente, pacote, responsável e fornecedor. A situação é calculada: pago, pendente, vencido (em aberto depois do vencimento) ou cancelado. É possível criar, editar, registrar o pagamento ou recebimento, estornar, cancelar, excluir e **parcelar** em 2 a 12 vezes (a última parcela absorve os centavos).

**Integração:** cada reserva gera uma venda a receber (vence em 7 dias); o pagamento aprovado quita a venda; estornar o pagamento reabre; cancelar a reserva cancela a venda em aberto e, se já estava paga, gera o **reembolso** correspondente; excluir a reserva remove os lançamentos dela.

**Filtros:** período (pela competência), cliente, pacote e responsável valem para indicadores, gráficos, listas, parcelamentos, relatórios e exportações. O fluxo de caixa ignora o período e usa sempre uma janela de 6 meses para trás e 2 para a frente.

**Exportação:** cada aba e a aba Relatórios exportam **Excel (.xlsx, valores numéricos)** e **PDF** com a identidade da agência (`GET /api/painel/financeiro/exportar/<relatório>.<xlsx|pdf>`), além de CSV na tela. Relatórios: resumo (DRE simplificada), a receber, a pagar, descontos e reembolsos, comissões, parcelamentos e fluxo de caixa.

**Dados fictícios:** ~170 lançamentos: vendas das reservas, 4 parcelamentos (um com parcela vencida), comissões de 5% em rodízio, descontos, reembolsos, onze meses de despesas e receitas extras, e atrasos de demonstração. Testes: `backend/tests/test_financeiro.py` e `python3 -I tests/test_financeiro_live.py`.

## Marketing e promoções (demonstrativo)

Seção **Marketing** do painel (só administrador) e página pública **Promoções** (`promocoes.html`). Tudo é fictício e roda no próprio banco: nenhuma ferramenta externa de marketing, nenhum rastreador.

- **Campanhas** de cinco tipos: promoção, cupom de desconto, campanha sazonal, oferta relâmpago (no máximo 7 dias) e pacote em destaque. Cada uma tem início, encerramento, escopo (todos os pacotes, um pacote ou um destino), cor do banner e, se quiser, um **código de cupom**.
- **Regras de desconto**: percentual (1 a 70%) com teto em reais, ou valor fixo; valor mínimo da viagem; **limite de utilização** (o último uso é consumido de forma atômica, então pedidos simultâneos não passam do limite); cupom privado (não aparece no site, só vale para quem sabe o código).
- **Ciclo**: o administrador cria como *rascunho*, edita, **publica** e **encerra**. A situação mostrada (ativa, agendada, esgotada, expirada) é calculada pelas datas e pelo limite. Campanha já usada não é excluída: encerra-se, para manter o histórico.
- **Site público**: banner rotativo na página inicial (campanhas marcadas para o banner; respeita "reduzir movimento"), página Promoções com filtros por tipo e destino, contagem regressiva nas ofertas relâmpago, botão de copiar o código e link "Usar no simulador".
- **Cupom no simulador de orçamento**: campo opcional "Cupom de desconto". O desconto é calculado no servidor para cada pacote (percentual com teto, valor fixo, mínimo, escopo) e mostrado ao lado do total; cupom inexistente, encerrado, vencido, agendado ou esgotado devolve a razão. Ao pedir o orçamento, o uso é consumido e o pedido guarda o cupom e o desconto.
- **Indicadores demonstrativos**: visualizações (o site avisa que o visitante viu a campanha, uma vez por visita), solicitações (pedidos feitos com o cupom) e conversões (pedido que fecha, contado uma única vez), com taxas, funil, gráficos por mês e desempenho por campanha. Os números da carga inicial são fictícios e se somam aos reais do uso do site.

![Promoções no site](./val-turismo-marketing.png)

## Mapa interativo (demonstrativo)

Página **Mapa** (`mapa.html`) com [Leaflet](https://leafletjs.com) (código aberto, copiado em `vendor/leaflet/`, sem CDN) e blocos gratuitos do OpenStreetMap, sem chave de API nem serviço pago.

- **Pontos**: 121 lugares em 8 categorias (destinos, praias, hotéis, restaurantes, parques, pontos turísticos, aeroportos e terminais). Destinos e hotéis vêm dos cadastros que já existem; os demais ficam na tabela `pontos_mapa` (dados em `backend/app/mapa_data.py`). Posições aproximadas, restaurantes e hospedagens fictícios.
- **Ao selecionar um ponto**: nome, foto ilustrativa do destino, descrição, endereço demonstrativo, categoria, informações turísticas, pacotes relacionados e link opcional para o OpenStreetMap.
- **Filtros** por categoria, região e nome, mais uma lista de pontos como alternativa ao mapa (teclado e leitores de tela).
- **Integração**: seção "Mapa do destino" na página de cada destino, link "Ver no mapa" nos cards do catálogo e "Mapa da viagem" no Meu roteiro da área do cliente.
- **Administração**: aba "Pontos do mapa" em Serviços (só administrador): cadastrar, editar, publicar/despublicar e excluir.
- **Sem internet**: se os blocos do OpenStreetMap não carregarem, aparece um contorno esquemático do Brasil e os pontos continuam clicáveis. Com internet, o navegador busca os blocos em `tile.openstreetmap.org` (uso leve de demonstração, com a atribuição exigida).

![Mapa interativo](./val-turismo-mapa.png)

## Avaliações e programa de indicação (demonstrativo)

**Avaliações** (aba "Avaliações" da área do cliente; moderação em Painel > Avaliações; exibição em cada página de destino):

- **Quem avalia**: só o cliente com viagem **concluída** (status `concluida`, marcado pela equipe), do próprio cadastro, **uma avaliação por viagem**. Viagem de outro cliente responde "não encontrada", sem revelar que existe.
- **Conteúdo**: nota geral de 1 a 5 estrelas, notas opcionais de hospedagem, atendimento e passeios, comentário (20 a 1000 caracteres, sem links, e-mails ou `@`) e até 3 fotos. O navegador reduz cada foto para JPEG de até 1280 px, o que também descarta os metadados (GPS, câmera); o servidor ainda confere os bytes (JPEG, PNG ou WebP), limita a 700 KB e guarda a imagem no banco.
- **Moderação**: toda avaliação nasce `pendente`. Só atendente ou administrador aprova ou rejeita (rejeitar exige motivo, que o cliente vê). Antes da aprovação nem o texto nem as fotos saem do servidor, a não ser para o dono e a equipe. A página do destino mostra média, distribuição, médias por aspecto e as avaliações aprovadas, só com nome e inicial do sobrenome.
- **Limite por IP** de 20 envios a cada 10 minutos.

**Programa de indicação** (aba "Indicações" da área do cliente; painel em Painel > Indicações, só administrador):

- **Código individual** (`VAL-XXXXXX`, sem caracteres ambíguos) criado na primeira vez que o cliente abre a aba; copiar código, copiar link (`cliente.html?indicacao=CÓDIGO`, que abre o cadastro já preenchido) e enviar por WhatsApp.
- **Registro**: o código só vale **no cadastro** de uma conta nova (campo opcional "Código de indicação"). Código inexistente ou programa pausado barra o cadastro; o indicado só entra uma vez.
- **Conversão validada**: a bonificação só nasce quando o indicado tem uma reserva **própria, feita depois da indicação, confirmada, com pagamento aprovado** e acima do valor mínimo da regra. Cadastro sozinho não rende nada. Se a reserva é cancelada ou o pagamento estornado, os benefícios ainda não usados são cancelados. A conferência roda ao abrir as telas (`sincronizar`), é idempotente e não paga duas vezes.
- **Antifraude**: indicação com o mesmo telefone de quem indicou e indicações acima do limite por cliente ficam `recusada`, sem benefício.
- **Regras configuráveis pelo administrador**: programa ativo, bônus do indicador fixo (R$) ou percentual da venda com teto, bônus de boas-vindas do indicado, venda mínima, máximo de indicações por cliente, validade em dias e aprovação manual do bônus (`pendente` até o administrador liberar).
- **Histórico de benefícios** para o cliente (disponível, a aprovar, utilizado, cancelado, expirado) e painel do administrador com indicações, taxa de conversão, vendas geradas, ranking de quem mais indica e ações sobre cada benefício.
- **Limites conhecidos**: benefícios são só registrados; não há desconto automático no pagamento. O envio de fotos é validado pelo conteúdo, mas não há varredura de imagens impróprias. Dados e valores são fictícios.

![Avaliações no destino](./val-turismo-avaliacoes.png)

## Planejador inteligente de viagens (demonstrativo)

Página pública **Planejador** (`planejador.html`) que mostra como uma IA poderia ajudar a organizar uma viagem, **sem usar nenhuma IA nem API externa**: um motor de regras local (`backend/app/services/planejador_service.py`, dados em `planejador_data.py`) monta o plano a partir dos destinos, hotéis e pacotes cadastrados. Toda sugestão é marcada como demonstrativa.

- **Entrada**: cidade de origem, destino (ou "sugerir para mim"), orçamento total, viajantes (e crianças), dias, mês da viagem, tipo de viagem e preferências.
- **Saída**: nota de 0 a 100 para cada destino (tipo de viagem 35, preferências 20, orçamento 30, época 15), destino principal com fotos, mapa esquemático do Brasil, estimativa de gastos (transporte por distância, hospedagem dos hotéis cadastrados, alimentação, passeios e 10% de imprevistos; alta e baixa temporada), hospedagem, alimentação (pratos e tipos de lugar, sem estabelecimentos reais), programação dia a dia e quatro outros destinos sugeridos. O painel "Como o planejador decidiu" explica as regras. É determinístico: a mesma entrada dá o mesmo plano.
- **Salvar**: o cliente logado salva o roteiro no perfil (aba **Roteiros salvos** da área do cliente; abrir, excluir; até 20). O servidor refaz o plano a partir da entrada e nunca confia no plano enviado pelo navegador.
- **Limites conhecidos**: o mapa é esquemático (sem geografia real); os links "Ver no mapa" abrem o OpenStreetMap só quando o visitante clica; preços e lugares são inventados; a geração tem limite por IP (30 a cada 10 minutos).

![Planejador de viagens](./val-turismo-planejador.png)

## CRM

Seção **CRM** do painel (`admin.html#crm`, atendente e administrador). Quatro abas:

- **Funil de vendas**: 7 etapas (novo contato, atendimento iniciado, orçamento enviado, negociação, aguardando pagamento, venda confirmada, oportunidade perdida), com valor por etapa, filtros por origem e responsável e aviso de oportunidade parada há 7 dias ou mais. A equipe move a etapa pelo cartão (perder exige o motivo); registrar contato numa oportunidade nova inicia o atendimento.
- **Clientes**: cadastro com nome, CPF fictício ou identificador demonstrativo, telefone, WhatsApp, e-mail, cidade, estado, preferências de viagem e observações internas. A classificação é calculada na hora: *potencial* (sem compra), *ativo* (1 compra), *recorrente* (2 ou mais) e *inativo* (conta desativada ou sem compra, pedido nem contato há 180 dias). A **ficha** reúne dados, oportunidades, histórico de compras, de orçamentos, registro de contatos, histórico de atendimento (pedidos da área do cliente + registros da equipe) e lembretes. Há filtros por classificação, estado, cidade e preferência.
- **Lembretes**: tarefas comerciais com data e responsável (pendentes, atrasados, de hoje, concluídos).
- **Conversão**: das oportunidades criadas no período (filtros de data, origem e responsável): taxa de conversão, funil com quantas chegaram a cada etapa, ticket médio, tempo até fechar, conversão por origem, responsável e destino, motivos de perda, gráfico mensal e CSV.

**Integração:** pedido de orçamento de um cliente vira oportunidade e acompanha o status do pedido (novo, em contato, orçado, fechado, perdido); reserva vira oportunidade (pendente = aguardando pagamento, confirmada ou concluída = venda, cancelada ou excluída = perdida) e o pagamento aprovado confirma a venda. As automações só avançam o funil (vendas e perdas valem sempre); mover uma oportunidade para atendimento, orçamento enviado ou perdida também atualiza o pedido ligado a ela. Gerar a reserva a partir do pedido junta tudo numa oportunidade só. Clientes, Reservas e Orçamentos têm o botão **CRM**, que abre a ficha. Pedidos sem conta de cliente não entram no funil até serem vinculados a um cliente.

**Permissões:** atendente e administrador veem e editam o CRM; o atendente não exclui oportunidades nem contatos e não muda nome e e-mail do cliente (só o administrador). Cliente com histórico no CRM não pode ser excluído (desative a conta). O CPF é só um identificador de teste, nunca informe um real. Dados fictícios na primeira execução (10 clientes de exemplo nas quatro classes, cerca de 80 oportunidades, contatos e lembretes). Testes: `backend/tests/test_crm.py` e `python3 -I tests/test_crm_live.py`.

## Área do cliente

Página `cliente.html` (link no rodapé do site). **Cadastro, login e recuperação de senha** (código de 8 caracteres guardado só como hash, válido por 30 min, uso único, 5 tentativas; a resposta é a mesma exista o e-mail ou não). Como o projeto não envia e-mail, o código aparece na tela em modo demonstração (`DEMO_CODIGO_NA_TELA`, ligado por padrão; desligue fora do estudo). O painel tem: Visão geral, Próximas viagens, Histórico, Minhas reservas (pagar por Pix/boleto simulado, cancelar), Meus orçamentos (e vincular um pedido feito sem login com número + WhatsApp), Pagamentos, Comprovantes e Vouchers (textos demonstrativos, com download .txt), Documentos da viagem, Solicitações de atendimento e **Meu roteiro** (destino, datas, programação diária com horários, pontos turísticos, endereços, passeios e informações importantes, de `roteiro_itens`). O cliente edita dados pessoais, contato de emergência e senha; trocar o e-mail pede a senha atual.

**Isolamento:** toda consulta parte do cliente da sessão e registro de outro cliente responde 404. **Painel administrativo** (`conta.html`): a equipe responde e muda o status das solicitações; o admin edita o roteiro dentro de cada pacote, anexa documentos a reservas e ativa/desativa contas de clientes. Testes: `backend/tests/test_cliente.py` e `python3 -I tests/test_cliente_live.py`.

## Serviços úteis
Cada serviço tem foto, descrição, 3 vantagens e uma ação. **Hospedagens** e **Roteiros personalizados** abrem um pedido de orçamento com campos próprios (noites e tipo de quarto; ou quem viaja e ritmo). Depois de enviar, o cliente recebe o número do pedido e pode **acompanhar** (número + WhatsApp, sem login). A equipe, em *Minha conta*, vê o resumo, filtra e busca pedidos, muda o status (novo, em contato, orçado, fechado, perdido), responde com valor estimado e pode **gerar a reserva** do destino. Sem servidor, o site mostra um resumo para enviar por WhatsApp. Há também "Como funciona" e depoimentos de exemplo (fictícios).

## Combo dos planos

No "Saiba Mais!" de cada plano o cliente escolhe 2 ou 3 destinos: 2 destinos têm 10% de desconto e 3 destinos, 20%. As porcentagens ficam em `DESCONTO` no `script.js`. O desconto vale para os 3 planos e as datas ficam a combinar com a agência.

## Fotos da página inicial

- **Topo:** três fotos que se alternam (Jericoacoara, Rio de Janeiro e Lençóis Maranhenses), com a chamada "Conheça nossos pacotes".
- **Quem Somos:** mosaico com fotos de Jericoacoara, Maragogi e Bonito, no lugar da ilustração antiga.
- **Destinos em Destaque:** 4 cartões com foto, nome e o botão "Conhecer pacote", que abre a janela do pacote. Para trocar os destinos, edite `DESTAQUES` no `script.js`.

## Plataforma completa (back-end)

Além do site, há um back-end em Flask com SQLite: autenticação, papéis (cliente, atendente, admin), reservas, combos de plano, vagas e pagamento simulado, tudo com dados fictícios. O site continua funcionando sozinho; com o servidor no ar, as reservas vão para o banco.

```bash
pip install -r backend/requirements.txt
python -m backend.run        # abre em http://127.0.0.1:5000
python -m pytest backend/tests
```

**Painel sem servidor (GitHub Pages).** `admin.html` funciona também sem o back-end: `demo-api.js` responde às chamadas `/api/` com dados fictícios gravados em `admin-demo-dados.js` (gerado por `python3 -I tools/gravar_demo.py`). O login aceita só as duas contas de demonstração (admin e atendente), o menu muda por perfil e as telas são só de consulta: qualquer gravação é recusada com aviso. Com o servidor no ar, nada disso é usado.

Documentação técnica completa em [docs/ARQUITETURA.md](docs/ARQUITETURA.md). Em cada plano, o combo mostra só os destinos dele: **Pé na Areia** (praias), **Pé na Estrada** (serra e natureza) e **Xodó** (todos).
