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
        con.executescript(SCHEMA.read_text(encoding='utf-8'))
        if antiga and 'resposta' not in antiga:
            con.execute('''INSERT INTO orcamentos (id, servico, destino_id, pessoas, data_desejada, nome, telefone, mensagem, status, criado_em)
                           SELECT id, servico, destino_id, pessoas, data_desejada, nome, telefone, mensagem,
                                  CASE status WHEN 'atendido' THEN 'orcado' ELSE status END, criado_em FROM orcamentos_v1''')
            con.execute('DROP TABLE orcamentos_v1')
            con.commit()
        if app.config['SEED_DEMO'] and not con.execute('SELECT 1 FROM usuarios LIMIT 1').fetchone():
            from .seed import popular
            popular(con)
        fechar()
    app.teardown_appcontext(fechar)
