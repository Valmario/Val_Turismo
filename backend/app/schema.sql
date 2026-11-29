-- Esquema do banco de demonstração (SQLite). Valores em centavos (inteiros) para evitar erro de arredondamento.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    senha_hash  TEXT    NOT NULL,
    papel       TEXT    NOT NULL DEFAULT 'cliente' CHECK (papel IN ('cliente', 'atendente', 'admin')),
    ativo       INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Um cliente é um usuário com papel "cliente" e dados de contato.
CREATE TABLE IF NOT EXISTS clientes (
    id          INTEGER PRIMARY KEY,
    usuario_id  INTEGER NOT NULL UNIQUE REFERENCES usuarios(id) ON DELETE CASCADE,
    telefone    TEXT    NOT NULL,
    cidade      TEXT,
    data_nascimento     TEXT,
    endereco            TEXT,
    emergencia_nome     TEXT,
    emergencia_telefone TEXT,
    cpf                 TEXT,   -- CRM: CPF fictício ou identificador demonstrativo (não é validado como CPF real)
    whatsapp            TEXT,
    estado              TEXT CHECK (estado IS NULL OR length(estado) = 2),
    preferencias        TEXT,   -- texto livre: praia, serra, família, baixa temporada...
    observacoes         TEXT,   -- anotações internas da equipe; o cliente nunca as vê
    codigo_indicacao    TEXT    -- código individual do programa de indicação, criado na primeira vez que o cliente o abre (índice único em db.py)
);

CREATE TABLE IF NOT EXISTS destinos (
    id            INTEGER PRIMARY KEY,
    slug          TEXT NOT NULL UNIQUE,
    nome          TEXT NOT NULL,
    pais          TEXT NOT NULL DEFAULT 'Brasil',
    uf            TEXT CHECK (uf IS NULL OR length(uf) = 2),   -- só para destinos no Brasil
    estado        TEXT NOT NULL DEFAULT '',                    -- nome do estado ou província
    cidade        TEXT NOT NULL DEFAULT '',
    regiao        TEXT NOT NULL CHECK (regiao IN ('ceara', 'nordeste', 'brasil', 'exterior')),  -- agrupamento dos pacotes
    descricao     TEXT NOT NULL DEFAULT '',
    categorias    TEXT NOT NULL DEFAULT '[]',   -- listas guardadas como JSON
    pontos        TEXT NOT NULL DEFAULT '[]',
    atracoes      TEXT NOT NULL DEFAULT '[]',
    melhor_epoca  TEXT NOT NULL DEFAULT '',
    passeios      TEXT NOT NULL DEFAULT '[]',
    latitude      REAL CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    longitude     REAL CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
    fotos         INTEGER NOT NULL DEFAULT 0 CHECK (fotos BETWEEN 0 AND 12),  -- imagens numeradas em images/destinos/<slug>/
    publicado     INTEGER NOT NULL DEFAULT 1 CHECK (publicado IN (0, 1)),
    continente    TEXT NOT NULL DEFAULT '',   -- agrupa os destinos internacionais; no Brasil é 'América do Sul'
    duracao       TEXT NOT NULL DEFAULT '',   -- duração recomendada, texto livre
    experiencia   TEXT NOT NULL DEFAULT '',   -- tipo de experiência, texto livre
    destaque      INTEGER NOT NULL DEFAULT 0 CHECK (destaque IN (0, 1)),
    legendas      TEXT    NOT NULL DEFAULT '[]'  -- textos alternativos das fotos: capa primeiro, depois a galeria
);

CREATE TABLE IF NOT EXISTS pacotes (
    id                    INTEGER PRIMARY KEY,
    destino_id            INTEGER NOT NULL REFERENCES destinos(id),
    slug                  TEXT    NOT NULL UNIQUE,
    nome                  TEXT    NOT NULL,
    descricao             TEXT    NOT NULL,
    dias                  INTEGER NOT NULL CHECK (dias > 0),
    noites                INTEGER NOT NULL CHECK (noites >= 0),
    transporte            TEXT    NOT NULL CHECK (transporte IN ('aviao', 'onibus', 'translado', 'local')),
    perfil                TEXT    NOT NULL CHECK (perfil IN ('praia', 'estrada')),
    preco_centavos        INTEGER NOT NULL CHECK (preco_centavos > 0),        -- por pessoa
    preco_casal_centavos  INTEGER CHECK (preco_casal_centavos IS NULL OR preco_casal_centavos > 0),  -- total para 2 pessoas
    hospedagem            TEXT    NOT NULL DEFAULT '',
    alimentacao           TEXT    NOT NULL DEFAULT '',
    categorias            TEXT    NOT NULL DEFAULT '[]',   -- familiar, romantico, excursao, promocional (nacional/internacional vêm do destino)
    passeios              TEXT    NOT NULL DEFAULT '[]',   -- passeios inclusos
    nao_inclui            TEXT    NOT NULL DEFAULT '[]',   -- serviços não inclusos
    formas_pagamento      TEXT    NOT NULL DEFAULT '["pix","cartao","boleto"]',
    condicoes             TEXT    NOT NULL DEFAULT '',
    ativo                 INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

-- Saídas = datas oferecidas pela agência, com controle de vagas.
CREATE TABLE IF NOT EXISTS saidas (
    id                  INTEGER PRIMARY KEY,
    pacote_id           INTEGER NOT NULL REFERENCES pacotes(id),
    data                TEXT    NOT NULL,
    vagas_total         INTEGER NOT NULL CHECK (vagas_total > 0),
    vagas_disponiveis   INTEGER NOT NULL CHECK (vagas_disponiveis >= 0 AND vagas_disponiveis <= vagas_total),
    UNIQUE (pacote_id, data)
);

CREATE TABLE IF NOT EXISTS planos (
    id     INTEGER PRIMARY KEY,
    nome   TEXT NOT NULL UNIQUE,
    lema   TEXT NOT NULL,
    perfil TEXT CHECK (perfil IN ('praia', 'estrada'))  -- NULL = o plano vale para todos os pacotes
);

CREATE TABLE IF NOT EXISTS reservas (
    id                      INTEGER PRIMARY KEY,
    cliente_id              INTEGER NOT NULL REFERENCES clientes(id),
    plano_id                INTEGER REFERENCES planos(id),
    pessoas                 INTEGER NOT NULL CHECK (pessoas BETWEEN 1 AND 10),
    desconto_percentual     INTEGER NOT NULL DEFAULT 0 CHECK (desconto_percentual IN (0, 10, 20)),
    valor_total_centavos    INTEGER NOT NULL CHECK (valor_total_centavos > 0),
    status                  TEXT    NOT NULL DEFAULT 'pendente'
                            CHECK (status IN ('pendente', 'confirmada', 'cancelada', 'concluida')),
    criado_em               TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Um pacote avulso tem 1 item; um combo de plano tem 2 ou 3. O preço do item fica congelado na reserva.
CREATE TABLE IF NOT EXISTS reserva_itens (
    id                       INTEGER PRIMARY KEY,
    reserva_id               INTEGER NOT NULL REFERENCES reservas(id) ON DELETE CASCADE,
    pacote_id                INTEGER NOT NULL REFERENCES pacotes(id),
    saida_id                 INTEGER REFERENCES saidas(id),
    data_desejada            TEXT,
    preco_unitario_centavos  INTEGER NOT NULL CHECK (preco_unitario_centavos > 0),
    UNIQUE (reserva_id, pacote_id)
);

-- Pagamento simulado: não há gateway real e nenhum dado de cartão é guardado além dos 4 últimos dígitos.
CREATE TABLE IF NOT EXISTS pagamentos (
    id                 INTEGER PRIMARY KEY,
    reserva_id         INTEGER NOT NULL REFERENCES reservas(id),
    metodo             TEXT    NOT NULL CHECK (metodo IN ('pix', 'cartao', 'boleto')),
    valor_centavos     INTEGER NOT NULL CHECK (valor_centavos > 0),
    status             TEXT    NOT NULL CHECK (status IN ('pendente', 'aprovado', 'recusado', 'estornado')),
    codigo_transacao   TEXT    NOT NULL UNIQUE,
    cartao_final       TEXT,
    criado_em          TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Marketing e promoções (demonstrativo). Uma campanha pode ter um cupom (`codigo`) usado no simulador. Escopo: todos os pacotes, um pacote ou um destino.
-- Situação mostrada ao usuário (ativa, agendada, esgotada, expirada) é calculada; `status` guarda só o ciclo do administrador.
CREATE TABLE IF NOT EXISTS campanhas (
    id              INTEGER PRIMARY KEY,
    tipo            TEXT    NOT NULL CHECK (tipo IN ('promocao', 'cupom', 'sazonal', 'relampago', 'destaque')),
    titulo          TEXT    NOT NULL UNIQUE,
    descricao       TEXT    NOT NULL DEFAULT '',
    codigo          TEXT    UNIQUE,
    desconto_tipo   TEXT    NOT NULL DEFAULT 'nenhum' CHECK (desconto_tipo IN ('nenhum', 'percentual', 'fixo')),
    desconto_valor  INTEGER NOT NULL DEFAULT 0,          -- percentual (1 a 70) ou centavos
    minimo_centavos INTEGER NOT NULL DEFAULT 0,          -- valor mínimo da viagem para o cupom valer
    teto_centavos   INTEGER,                             -- desconto máximo do percentual
    inicio          TEXT    NOT NULL,
    fim             TEXT    NOT NULL,
    limite_uso      INTEGER CHECK (limite_uso > 0),      -- NULL = sem limite
    usos            INTEGER NOT NULL DEFAULT 0,
    pacote_id       INTEGER REFERENCES pacotes(id) ON DELETE SET NULL,
    destino_id      INTEGER REFERENCES destinos(id) ON DELETE SET NULL,
    banner          INTEGER NOT NULL DEFAULT 0 CHECK (banner IN (0, 1)),   -- aparece no banner do site
    banner_cor      TEXT    NOT NULL DEFAULT 'azul' CHECK (banner_cor IN ('azul', 'laranja', 'verde', 'roxo')),
    publica         INTEGER NOT NULL DEFAULT 1 CHECK (publica IN (0, 1)),  -- 0 = cupom privado, só quem sabe o código usa
    status          TEXT    NOT NULL DEFAULT 'rascunho' CHECK (status IN ('rascunho', 'publicada', 'encerrada')),
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Visualizações, solicitações e conversões. As demonstrativas da carga inicial não têm orçamento; as reais apontam para o pedido (um por tipo).
CREATE TABLE IF NOT EXISTS campanha_eventos (
    id          INTEGER PRIMARY KEY,
    campanha_id INTEGER NOT NULL REFERENCES campanhas(id) ON DELETE CASCADE,
    tipo        TEXT    NOT NULL CHECK (tipo IN ('visualizacao', 'solicitacao', 'conversao')),
    orcamento_id INTEGER REFERENCES orcamentos(id) ON DELETE SET NULL,
    quando      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_camp_ev ON campanha_eventos(campanha_id, tipo, quando);

-- Pedidos de orçamento (serviços de hospedagem e roteiro). Podem vir de quem ainda não tem conta.
-- noites/quarto valem para hospedagem; viajantes/ritmo, para roteiro. resposta e valor são preenchidos pela equipe.
CREATE TABLE IF NOT EXISTS orcamentos (
    id                      INTEGER PRIMARY KEY,
    servico                 TEXT    NOT NULL CHECK (servico IN ('hospedagem', 'roteiro')),
    destino_id              INTEGER REFERENCES destinos(id),
    pessoas                 INTEGER NOT NULL CHECK (pessoas BETWEEN 1 AND 10),
    data_desejada           TEXT,
    noites                  INTEGER CHECK (noites BETWEEN 1 AND 30),
    quarto                  TEXT    CHECK (quarto IN ('standard', 'superior', 'familia')),
    viajantes               TEXT    CHECK (viajantes IN ('casal', 'familia', 'grupo', 'sozinho')),
    ritmo                   TEXT    CHECK (ritmo IN ('tranquilo', 'moderado', 'intenso')),
    nome                    TEXT    NOT NULL,
    telefone                TEXT    NOT NULL,
    mensagem                TEXT,
    status                  TEXT    NOT NULL DEFAULT 'novo' CHECK (status IN ('novo', 'em_contato', 'orcado', 'fechado', 'perdido')),
    resposta                TEXT,
    valor_estimado_centavos INTEGER CHECK (valor_estimado_centavos > 0),
    reserva_id              INTEGER REFERENCES reservas(id),
    cliente_id              INTEGER REFERENCES clientes(id),   -- preenchido quando o pedido é feito com o cliente logado
    campanha_id             INTEGER REFERENCES campanhas(id) ON DELETE SET NULL,   -- cupom aplicado no simulador
    cupom_codigo            TEXT,
    desconto_centavos       INTEGER,
    criado_em               TEXT    NOT NULL DEFAULT (datetime('now')),
    atualizado_em           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Limite de envios por IP, guardado no banco para sobreviver a reinícios do servidor.
CREATE TABLE IF NOT EXISTS limites_envio (
    ip      TEXT NOT NULL,
    rota    TEXT NOT NULL,
    quando  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_limites ON limites_envio(rota, ip, quando);

CREATE INDEX IF NOT EXISTS idx_reservas_cliente ON reservas(cliente_id);
CREATE INDEX IF NOT EXISTS idx_pagamentos_reserva ON pagamentos(reserva_id);
CREATE INDEX IF NOT EXISTS idx_saidas_pacote ON saidas(pacote_id, data);

-- Serviços avulsos (todos com dados locais e fictícios, sem integração comercial)
CREATE TABLE IF NOT EXISTS voos (
    id              INTEGER PRIMARY KEY,
    companhia       TEXT    NOT NULL,
    numero          TEXT    NOT NULL,
    origem          TEXT    NOT NULL,
    destino         TEXT    NOT NULL,
    partida         TEXT    NOT NULL,
    chegada         TEXT    NOT NULL,
    escalas         INTEGER NOT NULL DEFAULT 0 CHECK (escalas BETWEEN 0 AND 2),
    escalas_info    TEXT    NOT NULL DEFAULT '',
    bagagem         TEXT    NOT NULL DEFAULT '',
    preco_centavos  INTEGER NOT NULL CHECK (preco_centavos > 0),
    ativo           INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS hoteis (
    id           INTEGER PRIMARY KEY,
    destino_id   INTEGER NOT NULL REFERENCES destinos(id),
    slug         TEXT    NOT NULL UNIQUE,
    nome         TEXT    NOT NULL,
    localizacao  TEXT    NOT NULL,
    categoria    INTEGER NOT NULL CHECK (categoria BETWEEN 1 AND 5),
    comodidades  TEXT    NOT NULL DEFAULT '[]',
    quartos      TEXT    NOT NULL DEFAULT '[]',
    avaliacoes   TEXT    NOT NULL DEFAULT '[]',
    ativo        INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS veiculos (
    id              INTEGER PRIMARY KEY,
    categoria       TEXT    NOT NULL CHECK (categoria IN ('economico', 'compacto', 'sedan', 'suv', 'minivan', 'executivo')),
    modelo          TEXT    NOT NULL,
    cidade          TEXT    NOT NULL,
    locais          TEXT    NOT NULL DEFAULT '[]',
    passageiros     INTEGER NOT NULL CHECK (passageiros BETWEEN 1 AND 9),
    malas           INTEGER NOT NULL CHECK (malas BETWEEN 0 AND 8),
    cambio          TEXT    NOT NULL CHECK (cambio IN ('manual', 'automatico')),
    diaria_centavos INTEGER NOT NULL CHECK (diaria_centavos > 0),
    condicoes       TEXT    NOT NULL DEFAULT '',
    ativo           INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

-- Área do cliente
-- Recuperação de senha: só o hash do código fica guardado; vale 30 minutos, uma vez, com no máximo 5 tentativas.
CREATE TABLE IF NOT EXISTS recuperacoes_senha (
    id           INTEGER PRIMARY KEY,
    usuario_id   INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    codigo_hash  TEXT    NOT NULL,
    expira_em    REAL    NOT NULL,
    tentativas   INTEGER NOT NULL DEFAULT 0,
    usado        INTEGER NOT NULL DEFAULT 0 CHECK (usado IN (0, 1))
);

CREATE TABLE IF NOT EXISTS solicitacoes (
    id             INTEGER PRIMARY KEY,
    cliente_id     INTEGER NOT NULL REFERENCES clientes(id),
    reserva_id     INTEGER REFERENCES reservas(id),
    assunto        TEXT    NOT NULL CHECK (assunto IN ('duvida', 'alteracao', 'cancelamento', 'pagamento', 'outro')),
    mensagem       TEXT    NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'aberta' CHECK (status IN ('aberta', 'em_andamento', 'resolvida')),
    resposta       TEXT,
    criado_em      TEXT    NOT NULL DEFAULT (datetime('now')),
    atualizado_em  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Programação de cada pacote ("Meu roteiro"). dia 0 = informações importantes. Tudo demonstrativo, editável pelo admin.
CREATE TABLE IF NOT EXISTS roteiro_itens (
    id         INTEGER PRIMARY KEY,
    pacote_id  INTEGER NOT NULL REFERENCES pacotes(id) ON DELETE CASCADE,
    dia        INTEGER NOT NULL CHECK (dia BETWEEN 0 AND 30),
    horario    TEXT    NOT NULL DEFAULT '',
    tipo       TEXT    NOT NULL CHECK (tipo IN ('atividade', 'passeio', 'ponto', 'refeicao', 'traslado', 'info')),
    titulo     TEXT    NOT NULL,
    local      TEXT    NOT NULL DEFAULT '',
    endereco   TEXT    NOT NULL DEFAULT '',
    descricao  TEXT    NOT NULL DEFAULT ''
);

-- Documentos fictícios anexados pela equipe a uma reserva.
CREATE TABLE IF NOT EXISTS documentos (
    id          INTEGER PRIMARY KEY,
    reserva_id  INTEGER NOT NULL REFERENCES reservas(id) ON DELETE CASCADE,
    titulo      TEXT    NOT NULL,
    conteudo    TEXT    NOT NULL,
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Painel administrativo: fornecedores (parceiros fictícios), promoções (cupons) e configurações da agência.
CREATE TABLE IF NOT EXISTS fornecedores (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL UNIQUE,
    categoria   TEXT    NOT NULL CHECK (categoria IN ('aereo', 'hospedagem', 'veiculos', 'passeios', 'transporte', 'outro')),
    contato     TEXT    NOT NULL,
    telefone    TEXT    NOT NULL,
    email       TEXT    NOT NULL,
    cidade      TEXT    NOT NULL,
    observacoes TEXT    NOT NULL DEFAULT '',
    ativo       INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

-- CRM: oportunidades (funil de vendas), registro de contatos, lembretes e histórico de etapas (base dos relatórios de conversão).
-- Cada oportunidade pode apontar para o orçamento e/ou a reserva que a originaram; esses módulos movem a etapa sozinhos (crm_service.sincronizar).
CREATE TABLE IF NOT EXISTS crm_oportunidades (
    id              INTEGER PRIMARY KEY,
    cliente_id      INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    titulo          TEXT    NOT NULL,
    etapa           TEXT    NOT NULL DEFAULT 'novo_contato' CHECK (etapa IN
                    ('novo_contato', 'atendimento_iniciado', 'orcamento_enviado', 'negociacao', 'aguardando_pagamento', 'venda_confirmada', 'oportunidade_perdida')),
    valor_centavos  INTEGER NOT NULL DEFAULT 0 CHECK (valor_centavos >= 0),
    origem          TEXT    NOT NULL DEFAULT 'outro' CHECK (origem IN ('site', 'whatsapp', 'telefone', 'indicacao', 'redes_sociais', 'outro')),
    destino_id      INTEGER REFERENCES destinos(id) ON DELETE SET NULL,
    orcamento_id    INTEGER REFERENCES orcamentos(id) ON DELETE SET NULL,
    reserva_id      INTEGER REFERENCES reservas(id) ON DELETE SET NULL,
    proposta_id     INTEGER,   -- proposta comercial ligada (propostas está definida mais abaixo)
    motivo_perda    TEXT,
    responsavel_id  INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now')),
    atualizado_em   TEXT    NOT NULL DEFAULT (datetime('now')),
    fechado_em      TEXT
);
CREATE TABLE IF NOT EXISTS crm_historico (
    id              INTEGER PRIMARY KEY,
    oportunidade_id INTEGER NOT NULL REFERENCES crm_oportunidades(id) ON DELETE CASCADE,
    de_etapa        TEXT,
    para_etapa      TEXT    NOT NULL,
    autor_id        INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,   -- NULL = movido automaticamente por orçamento, reserva ou pagamento
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS crm_contatos (
    id              INTEGER PRIMARY KEY,
    cliente_id      INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    oportunidade_id INTEGER REFERENCES crm_oportunidades(id) ON DELETE SET NULL,
    tipo            TEXT    NOT NULL DEFAULT 'contato' CHECK (tipo IN ('contato', 'atendimento')),   -- atendimento = suporte e pós-venda
    canal           TEXT    NOT NULL CHECK (canal IN ('telefone', 'whatsapp', 'email', 'presencial', 'site', 'outro')),
    resumo          TEXT    NOT NULL,
    autor_id        INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS crm_lembretes (
    id              INTEGER PRIMARY KEY,
    cliente_id      INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    oportunidade_id INTEGER REFERENCES crm_oportunidades(id) ON DELETE SET NULL,
    titulo          TEXT    NOT NULL,
    vencimento      TEXT    NOT NULL,
    feito           INTEGER NOT NULL DEFAULT 0 CHECK (feito IN (0, 1)),
    responsavel_id  INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_crm_op_cliente ON crm_oportunidades(cliente_id);
CREATE INDEX IF NOT EXISTS idx_crm_op_etapa ON crm_oportunidades(etapa);
CREATE INDEX IF NOT EXISTS idx_crm_contatos_cliente ON crm_contatos(cliente_id, criado_em);
CREATE INDEX IF NOT EXISTS idx_crm_lembretes ON crm_lembretes(feito, vencimento);

-- Propostas comerciais (orçamento personalizado). Fases da venda: solicitação (tabela orcamentos) → orçamento (esta tabela)
-- → reserva (reservas pendente) → contratação confirmada (reserva confirmada ou concluída, com pagamento aprovado).
CREATE TABLE IF NOT EXISTS propostas (
    id                  INTEGER PRIMARY KEY,
    cliente_id          INTEGER NOT NULL REFERENCES clientes(id),
    orcamento_id        INTEGER REFERENCES orcamentos(id) ON DELETE SET NULL,   -- a solicitação que deu origem
    destino_id          INTEGER NOT NULL REFERENCES destinos(id),
    pacote_id           INTEGER REFERENCES pacotes(id),
    adultos             INTEGER NOT NULL CHECK (adultos BETWEEN 1 AND 10),
    criancas            INTEGER NOT NULL DEFAULT 0 CHECK (criancas BETWEEN 0 AND 9),
    data_ida            TEXT    NOT NULL,
    data_volta          TEXT    NOT NULL,
    transporte          TEXT    NOT NULL DEFAULT '',
    hospedagem          TEXT    NOT NULL DEFAULT '',
    passeios            TEXT    NOT NULL DEFAULT '[]',
    desconto_percentual INTEGER NOT NULL DEFAULT 0 CHECK (desconto_percentual BETWEEN 0 AND 50),
    desconto_motivo     TEXT    NOT NULL DEFAULT '',
    total_centavos      INTEGER NOT NULL DEFAULT 0 CHECK (total_centavos >= 0),   -- já com o desconto
    formas_pagamento    TEXT    NOT NULL DEFAULT '["pix"]',
    validade            TEXT    NOT NULL,
    condicoes           TEXT    NOT NULL DEFAULT '',
    status              TEXT    NOT NULL DEFAULT 'em_elaboracao'
                        CHECK (status IN ('em_elaboracao', 'enviado', 'em_negociacao', 'aprovado', 'recusado', 'expirado')),
    reserva_id          INTEGER REFERENCES reservas(id) ON DELETE SET NULL,
    criado_em           TEXT    NOT NULL DEFAULT (datetime('now')),
    atualizado_em       TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS proposta_itens (
    id                      INTEGER PRIMARY KEY,
    proposta_id             INTEGER NOT NULL REFERENCES propostas(id) ON DELETE CASCADE,
    categoria               TEXT    NOT NULL CHECK (categoria IN ('pacote', 'transporte', 'hospedagem', 'passeio', 'outro')),
    descricao               TEXT    NOT NULL,
    quantidade              INTEGER NOT NULL CHECK (quantidade BETWEEN 1 AND 100),
    valor_unitario_centavos INTEGER NOT NULL CHECK (valor_unitario_centavos >= 0)
);
CREATE TABLE IF NOT EXISTS proposta_historico (
    id          INTEGER PRIMARY KEY,
    proposta_id INTEGER NOT NULL REFERENCES propostas(id) ON DELETE CASCADE,
    autor       TEXT    NOT NULL,   -- nome de quem agiu; "Sistema" quando a proposta expira sozinha
    acao        TEXT    NOT NULL CHECK (acao IN ('criada', 'editada', 'status', 'convertida')),
    detalhe     TEXT    NOT NULL DEFAULT '',
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_propostas_status ON propostas(status, validade);
CREATE INDEX IF NOT EXISTS idx_propostas_cliente ON propostas(cliente_id);

-- Financeiro DEMONSTRATIVO (sem gateway e sem dinheiro real). Cada linha é um lançamento:
--   receber  = venda ou outra receita; pagar = despesa, comissão ou reembolso; desconto = abatimento concedido (não movimenta caixa).
-- competencia = dia do fato (base de faturamento, receita e despesa); vencimento = quando deveria entrar ou sair; pago_em = quando de fato entrou ou saiu.
CREATE TABLE IF NOT EXISTS lancamentos (
    id              INTEGER PRIMARY KEY,
    tipo            TEXT    NOT NULL CHECK (tipo IN ('receber', 'pagar', 'desconto')),
    categoria       TEXT    NOT NULL CHECK (categoria IN ('venda', 'receita_extra', 'desconto', 'fornecedor', 'comissao', 'reembolso', 'operacional', 'marketing', 'imposto', 'salario', 'outro')),
    descricao       TEXT    NOT NULL,
    valor_centavos  INTEGER NOT NULL CHECK (valor_centavos > 0),
    competencia     TEXT    NOT NULL,
    vencimento      TEXT    NOT NULL,
    pago_em         TEXT,
    status          TEXT    NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'pago', 'cancelado')),
    forma           TEXT    CHECK (forma IS NULL OR forma IN ('pix', 'cartao', 'boleto', 'dinheiro', 'transferencia')),
    cliente_id      INTEGER REFERENCES clientes(id) ON DELETE SET NULL,
    pacote_id       INTEGER REFERENCES pacotes(id) ON DELETE SET NULL,
    reserva_id      INTEGER REFERENCES reservas(id) ON DELETE SET NULL,
    responsavel_id  INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    fornecedor_id   INTEGER REFERENCES fornecedores(id) ON DELETE SET NULL,
    grupo           TEXT,   -- parcelamento: código comum a todas as parcelas
    parcela         INTEGER NOT NULL DEFAULT 1 CHECK (parcela >= 1),
    parcelas        INTEGER NOT NULL DEFAULT 1 CHECK (parcelas BETWEEN 1 AND 12),
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now')),
    CHECK ((status = 'pago') = (pago_em IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_lanc_comp ON lancamentos(competencia);
CREATE INDEX IF NOT EXISTS idx_lanc_reserva ON lancamentos(reserva_id);
CREATE INDEX IF NOT EXISTS idx_lanc_status ON lancamentos(status, vencimento);
CREATE UNIQUE INDEX IF NOT EXISTS idx_camp_ev_orc ON campanha_eventos(tipo, orcamento_id) WHERE orcamento_id IS NOT NULL;

-- Planejador de viagens (demonstrativo): roteiros que o cliente salvou no perfil. `plano` é um instantâneo gerado pelo servidor.
CREATE TABLE IF NOT EXISTS roteiros_salvos (
    id          INTEGER PRIMARY KEY,
    cliente_id  INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    titulo      TEXT    NOT NULL,
    entrada     TEXT    NOT NULL,
    plano       TEXT    NOT NULL,
    criado_em   TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_roteiros_cliente ON roteiros_salvos(cliente_id);

-- Mapa interativo (demonstrativo): pontos de interesse. Destinos e hotéis também aparecem no mapa, mas vêm das tabelas `destinos` e `hoteis`.
CREATE TABLE IF NOT EXISTS pontos_mapa (
    id          INTEGER PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,
    categoria   TEXT NOT NULL CHECK (categoria IN ('praia', 'restaurante', 'parque', 'ponto_turistico', 'aeroporto', 'rodoviaria')),
    nome        TEXT NOT NULL,
    destino_id  INTEGER REFERENCES destinos(id) ON DELETE SET NULL,
    regiao      TEXT NOT NULL CHECK (regiao IN ('ceara', 'nordeste', 'brasil', 'exterior')),
    descricao   TEXT NOT NULL DEFAULT '',
    endereco    TEXT NOT NULL DEFAULT '',
    info        TEXT NOT NULL DEFAULT '',
    latitude    REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude   REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    publicado   INTEGER NOT NULL DEFAULT 1 CHECK (publicado IN (0, 1))
);
CREATE INDEX IF NOT EXISTS idx_pontos_destino ON pontos_mapa(destino_id);

-- Avaliações (demonstrativo). `item_id` UNIQUE: uma avaliação por viagem, e só de reserva concluída do próprio cliente (conferido no serviço).
-- Nasce pendente; só a moderação publica. Fotos ficam no banco, já reduzidas pelo navegador, e só saem se a avaliação estiver aprovada.
CREATE TABLE IF NOT EXISTS avaliacoes (
    id                INTEGER PRIMARY KEY,
    item_id           INTEGER NOT NULL UNIQUE REFERENCES reserva_itens(id) ON DELETE CASCADE,
    cliente_id        INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    destino_id        INTEGER NOT NULL REFERENCES destinos(id),
    pacote_id         INTEGER NOT NULL REFERENCES pacotes(id),
    nota              INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
    nota_hospedagem   INTEGER CHECK (nota_hospedagem IS NULL OR nota_hospedagem BETWEEN 1 AND 5),
    nota_atendimento  INTEGER CHECK (nota_atendimento IS NULL OR nota_atendimento BETWEEN 1 AND 5),
    nota_passeios     INTEGER CHECK (nota_passeios IS NULL OR nota_passeios BETWEEN 1 AND 5),
    comentario        TEXT    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'aprovada', 'rejeitada')),
    motivo            TEXT,
    moderado_por      INTEGER REFERENCES usuarios(id),
    moderado_em       TEXT,
    criado_em         TEXT    NOT NULL,
    atualizado_em     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_avaliacoes_destino ON avaliacoes(destino_id, status);
CREATE TABLE IF NOT EXISTS avaliacao_fotos (
    id           INTEGER PRIMARY KEY,
    avaliacao_id INTEGER NOT NULL REFERENCES avaliacoes(id) ON DELETE CASCADE,
    tipo         TEXT    NOT NULL CHECK (tipo IN ('image/jpeg', 'image/png', 'image/webp')),
    dados        BLOB    NOT NULL
);

-- Programa de indicação (demonstrativo). Uma linha de regras (id 1) que o administrador edita. Valores em centavos; em `percentual`, `valor_indicador` é o percentual.
CREATE TABLE IF NOT EXISTS indicacao_regras (
    id                       INTEGER PRIMARY KEY CHECK (id = 1),
    ativo                    INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    tipo                     TEXT    NOT NULL DEFAULT 'fixo' CHECK (tipo IN ('fixo', 'percentual')),
    valor_indicador          INTEGER NOT NULL DEFAULT 10000,
    teto_centavos            INTEGER,
    valor_indicado_centavos  INTEGER NOT NULL DEFAULT 5000,
    minimo_centavos          INTEGER NOT NULL DEFAULT 0,
    limite_por_indicador     INTEGER NOT NULL DEFAULT 10,
    validade_dias            INTEGER NOT NULL DEFAULT 180,
    aprovacao_manual         INTEGER NOT NULL DEFAULT 0 CHECK (aprovacao_manual IN (0, 1)),
    atualizado_em            TEXT
);
INSERT OR IGNORE INTO indicacao_regras (id) VALUES (1);
-- Quem indicou quem. O indicado é uma conta nova (código só vale no cadastro): UNIQUE impede indicar a mesma pessoa duas vezes.
-- `convertida` só acontece quando uma reserva do indicado, feita depois da indicação, está paga e confirmada (ver indicacao_service.sincronizar).
CREATE TABLE IF NOT EXISTS indicacoes (
    id              INTEGER PRIMARY KEY,
    indicador_id    INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    indicado_id     INTEGER NOT NULL UNIQUE REFERENCES clientes(id) ON DELETE CASCADE,
    codigo          TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'cadastrada' CHECK (status IN ('cadastrada', 'convertida', 'cancelada', 'recusada')),
    motivo          TEXT,
    reserva_id      INTEGER REFERENCES reservas(id),
    venda_centavos  INTEGER,
    criado_em       TEXT    NOT NULL,
    convertida_em   TEXT,
    CHECK (indicador_id <> indicado_id)
);
CREATE TABLE IF NOT EXISTS beneficios (
    id              INTEGER PRIMARY KEY,
    indicacao_id    INTEGER NOT NULL REFERENCES indicacoes(id) ON DELETE CASCADE,
    cliente_id      INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    papel           TEXT    NOT NULL CHECK (papel IN ('indicador', 'indicado')),
    valor_centavos  INTEGER NOT NULL CHECK (valor_centavos > 0),
    status          TEXT    NOT NULL CHECK (status IN ('pendente', 'liberado', 'utilizado', 'cancelado', 'expirado')),
    criado_em       TEXT    NOT NULL,
    liberado_em     TEXT,
    utilizado_em    TEXT,
    validade        TEXT    NOT NULL,
    observacao      TEXT,
    UNIQUE (indicacao_id, papel)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_clientes_codigo ON clientes(codigo_indicacao);
