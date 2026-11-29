"""Conexão SQLite por requisição. `with db():` abre uma transação que desfaz tudo se algo falhar."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g

SCHEMA = Path(__file__).with_name('schema.sql')


def conexao():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@contextmanager
def transacao():
    con = conexao()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise


def fechar(_erro=None):
    con = g.pop('db', None)
    if con is not None:
        con.close()


def iniciar(app):
    """Cria as tabelas (se não existirem) e, no primeiro uso, os dados fictícios."""
    caminho = Path(app.config['DATABASE'])
    if str(caminho) != ':memory:':
        caminho.parent.mkdir(parents=True, exist_ok=True)
    with app.app_context():
        con = conexao()
        # migração: a primeira versão de `orcamentos` (status novo|atendido) é copiada para a nova; 'atendido' vira 'orcado'
        antiga = [r['name'] for r in con.execute('PRAGMA table_info(orcamentos)')]
        if antiga and 'resposta' not in antiga:
            con.execute('ALTER TABLE orcamentos RENAME TO orcamentos_v1')
        # migração: `destinos` e `pacotes` ganharam campos e valores permitidos. O CHECK antigo não dá para alterar, então a tabela é refeita.
        colunas = lambda t: [r['name'] for r in con.execute(f'PRAGMA table_info({t})')]
        refazer = [t for t, nova in (('destinos', 'pais'), ('pacotes', 'hospedagem')) if colunas(t) and nova not in colunas(t)]
        if refazer:
            con.execute('PRAGMA foreign_keys = OFF')
            con.execute('PRAGMA legacy_alter_table = ON')  # o RENAME não pode reescrever as chaves estrangeiras de quem aponta para a tabela
            for t in refazer:
                con.execute(f'ALTER TABLE {t} RENAME TO {t}_v1')
        expansao_nova = 'continente' not in colunas('destinos')  # banco antigo (ou novo): o catálogo ganha os 186 destinos da expansão uma única vez
        legendas_novas = 'legendas' not in colunas('destinos')  # banco antigo (ou novo): Maceió recebe as fotos enviadas pelo cliente uma única vez
        for t, col, ddl in (('clientes', 'data_nascimento', 'TEXT'), ('clientes', 'endereco', 'TEXT'), ('clientes', 'emergencia_nome', 'TEXT'),
                            ('clientes', 'emergencia_telefone', 'TEXT'), ('orcamentos', 'cliente_id', 'INTEGER REFERENCES clientes(id)'),
                            ('clientes', 'cpf', 'TEXT'), ('clientes', 'whatsapp', 'TEXT'), ('clientes', 'estado', 'TEXT'), ('clientes', 'preferencias', 'TEXT'), ('clientes', 'observacoes', 'TEXT'), ('clientes', 'codigo_indicacao', 'TEXT'),
                            ('crm_oportunidades', 'proposta_id', 'INTEGER'), ('orcamentos', 'campanha_id', 'INTEGER'), ('orcamentos', 'cupom_codigo', 'TEXT'),
                            ('orcamentos', 'desconto_centavos', 'INTEGER'),
                            ('destinos', 'continente', "TEXT NOT NULL DEFAULT ''"), ('destinos', 'duracao', "TEXT NOT NULL DEFAULT ''"),
                            ('destinos', 'experiencia', "TEXT NOT NULL DEFAULT ''"), ('destinos', 'destaque', 'INTEGER NOT NULL DEFAULT 0'),
                            ('destinos', 'legendas', "TEXT NOT NULL DEFAULT '[]'")):
            if colunas(t) and col not in colunas(t):  # banco antigo: colunas novas da área do cliente
                con.execute(f'ALTER TABLE {t} ADD COLUMN {col} {ddl}')
        roteiro_novo = not colunas('roteiro_itens')
        painel_novo = not colunas('fornecedores')  # banco antigo: fornecedores, promoções e movimento fictício do painel
        crm_novo = not colunas('crm_oportunidades')  # banco antigo: as oportunidades nascem dos pedidos e reservas que já existem
        propostas_novo = not colunas('propostas')  # banco antigo: as propostas comerciais de demonstração
        financeiro_novo = not colunas('lancamentos')  # banco antigo: lançamentos nascem das reservas e pagamentos que já existem
        marketing_novo = not colunas('campanhas')  # banco antigo: as promoções simples viram campanhas e ganham dados demonstrativos
        promocoes_antigas = bool(colunas('promocoes'))
        social_novo = not colunas('avaliacoes')  # banco antigo: avaliações e indicações de demonstração nascem agora
        mapa_novo = not colunas('pontos_mapa')  # banco antigo: os pontos do mapa nascem agora
        servicos_novos = not colunas('voos')  # banco antigo: as tabelas de serviços nascem agora e recebem os dados demonstrativos
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        if refazer:
            if 'destinos' in refazer:
                con.execute('INSERT INTO destinos (id, slug, nome, uf, regiao) SELECT id, slug, nome, uf, regiao FROM destinos_v1')
            if 'pacotes' in refazer:
                con.execute('''INSERT INTO pacotes (id, destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos, ativo)
                               SELECT id, destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos, ativo FROM pacotes_v1''')
            for t in refazer:
                con.execute(f'DROP TABLE {t}_v1')
            con.execute('PRAGMA legacy_alter_table = OFF')
            con.execute('PRAGMA foreign_keys = ON')
            from .seed import completar_destinos, completar_pacotes
            completar_destinos(con)
            completar_pacotes(con)
            con.commit()
        if antiga and 'resposta' not in antiga:
            con.execute('''INSERT INTO orcamentos (id, servico, destino_id, pessoas, data_desejada, nome, telefone, mensagem, status, criado_em)
                           SELECT id, servico, destino_id, pessoas, data_desejada, nome, telefone, mensagem,
                                  CASE status WHEN 'atendido' THEN 'orcado' ELSE status END, criado_em FROM orcamentos_v1''')
            con.execute('DROP TABLE orcamentos_v1')
            con.commit()
        if app.config['SEED_DEMO'] and not con.execute('SELECT 1 FROM usuarios LIMIT 1').fetchone():
            from .seed import popular
            popular(con)
        elif app.config['SEED_DEMO'] and (servicos_novos or roteiro_novo or painel_novo):
            from .seed import completar_painel, completar_roteiros, completar_servicos
            completar_servicos(con)
            completar_roteiros(con)
            completar_painel(con)
            con.commit()
        if crm_novo:
            from .services import crm_service
            crm_service.sincronizar_tudo(con)
            if app.config['SEED_DEMO']:
                from .seed import completar_crm
                completar_crm(con)
            con.commit()
        if propostas_novo and app.config['SEED_DEMO'] and con.execute('SELECT 1 FROM clientes LIMIT 1').fetchone():
            from .seed import completar_propostas
            completar_propostas(con)
            con.commit()
        if financeiro_novo:
            from .services import financeiro_service
            financeiro_service.sincronizar_tudo(con)
            if app.config['SEED_DEMO'] and con.execute('SELECT 1 FROM usuarios LIMIT 1').fetchone():
                from .seed import completar_financeiro
                completar_financeiro(con)
            con.commit()
        if marketing_novo:
            from .seed import completar_marketing
            completar_marketing(con, promocoes_antigas, app.config['SEED_DEMO'] and bool(con.execute('SELECT 1 FROM usuarios LIMIT 1').fetchone()))
            con.commit()
        if mapa_novo and app.config['SEED_DEMO']:
            from .seed import completar_mapa
            completar_mapa(con)
            con.commit()
        if expansao_nova and app.config['SEED_DEMO']:
            from .seed import completar_expansao
            completar_expansao(con)
            con.commit()
        if legendas_novas and app.config['SEED_DEMO']:
            from .seed import completar_fotos_maceio
            completar_fotos_maceio(con)
            con.commit()
        if social_novo and app.config['SEED_DEMO']:
            from .seed import completar_social
            completar_social(con)
            con.commit()
        fechar()
    app.teardown_appcontext(fechar)
