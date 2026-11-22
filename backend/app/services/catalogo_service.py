import re
import sqlite3
import unicodedata
from datetime import timedelta

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador, data_iso, hoje

SELECT_PACOTE = '''SELECT p.slug, p.nome, p.descricao, p.dias, p.noites, p.transporte, p.perfil, p.preco_centavos, p.ativo,
                          d.slug AS destino_slug, d.nome AS destino, d.uf, d.regiao
                   FROM pacotes p JOIN destinos d ON d.id = p.destino_id'''


def _sem_acento(t):
    return unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode().lower()


def _pacote(linha):
    d = dict(linha)
    d['preco'] = d['preco_centavos'] // 100
    return d


def listar_destinos():
    return [dict(r) for r in conexao().execute('SELECT slug, nome, uf, regiao FROM destinos ORDER BY id')]


def listar_pacotes(regiao=None, busca=None, ordem=None):
    linhas = conexao().execute(SELECT_PACOTE + ' WHERE p.ativo = 1 ORDER BY p.id').fetchall()
    pacotes = [_pacote(r) for r in linhas if not regiao or r['regiao'] == regiao]
    if busca:
        termo = _sem_acento(busca)
        pacotes = [p for p in pacotes if termo in _sem_acento(f"{p['nome']} {p['destino']} {p['uf']}")]
    if ordem in ('menor', 'maior'):
        pacotes.sort(key=lambda p: p['preco_centavos'], reverse=ordem == 'maior')
    return pacotes


def obter_pacote(slug, so_ativos=True):
    linha = conexao().execute(SELECT_PACOTE + ' WHERE p.slug = ?' + (' AND p.ativo = 1' if so_ativos else ''), (slug,)).fetchone()
    if not linha:
        raise NaoEncontrado('Pacote não encontrado.')
    return _pacote(linha)


def saidas_disponiveis(slug):
    obter_pacote(slug)
    linhas = conexao().execute(
        '''SELECT s.id, s.data, s.vagas_disponiveis FROM saidas s JOIN pacotes p ON p.id = s.pacote_id
           WHERE p.slug = ? AND s.data >= ? AND s.vagas_disponiveis > 0 ORDER BY s.data''',
        (slug, (hoje() + timedelta(days=7)).isoformat())).fetchall()
    return [dict(r) for r in linhas]


def listar_planos():
    return [dict(r) for r in conexao().execute('SELECT nome, lema, perfil FROM planos ORDER BY id')]


# ---- administração (somente admin) ----
def _slug(texto):
    return re.sub(r'[^a-z0-9]+', '-', _sem_acento(texto)).strip('-')


def criar_pacote(dados):
    v = Validador(dados)
    destino = v.texto('destino_slug', 2, 60)
    nome, descricao = v.texto('nome', 3, 80), v.texto('descricao', 10, 400)
    dias, noites = v.inteiro('dias', 1, 30), v.inteiro('noites', 0, 29)
    transporte = v.escolha('transporte', ('aviao', 'translado', 'local'))
    perfil = v.escolha('perfil', ('praia', 'estrada'))
    preco = v.inteiro('preco', 100, 100000)
    v.concluir()
    with transacao() as con:
        d = con.execute('SELECT id FROM destinos WHERE slug = ?', (destino,)).fetchone()
        if not d:
            raise ErroValidacao('Destino inexistente.', {'destino_slug': 'Destino não encontrado.'})
        slug = _slug(nome)
        if con.execute('SELECT 1 FROM pacotes WHERE slug = ?', (slug,)).fetchone():
            raise Conflito('Já existe um pacote com este nome.', {'nome': 'Nome já usado.'})
        con.execute('INSERT INTO pacotes (destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos) VALUES (?,?,?,?,?,?,?,?,?)',
                    (d['id'], slug, nome, descricao, dias, noites, transporte, perfil, preco * 100))
    return obter_pacote(slug)


def atualizar_pacote(slug, dados):
    obter_pacote(slug, so_ativos=False)
    v = Validador(dados)
    campos = {}
    if 'preco' in dados:
        campos['preco_centavos'] = (v.inteiro('preco', 100, 100000) or 0) * 100
    if 'ativo' in dados:
        campos['ativo'] = 1 if v.escolha('ativo', (True, False)) else 0
    if 'descricao' in dados:
        campos['descricao'] = v.texto('descricao', 10, 400)
    v.concluir()
    if not campos:
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie preco, ativo ou descricao.'})
    with transacao() as con:  # os nomes das colunas vêm só do código acima, nunca do cliente
        con.execute(f"UPDATE pacotes SET {', '.join(k + ' = ?' for k in campos)} WHERE slug = ?", (*campos.values(), slug))
    return obter_pacote(slug, so_ativos=False)


def criar_saida(dados):
    v = Validador(dados)
    slug = v.texto('pacote', 2, 80)
    vagas = v.inteiro('vagas', 1, 200)
    d = data_iso(dados.get('data'))
    if d is None:
        v.erro('data', 'Use o formato AAAA-MM-DD.')
    elif d <= hoje():
        v.erro('data', 'A data precisa ser futura.')
    v.concluir()
    pacote = obter_pacote(slug, so_ativos=False)
    with transacao() as con:
        try:
            pid = con.execute('SELECT id FROM pacotes WHERE slug = ?', (slug,)).fetchone()['id']
            sid = con.execute('INSERT INTO saidas (pacote_id, data, vagas_total, vagas_disponiveis) VALUES (?,?,?,?)',
                              (pid, d.isoformat(), vagas, vagas)).lastrowid
        except sqlite3.IntegrityError:
            raise Conflito('Já existe uma saída nesta data.', {'data': 'Data já cadastrada.'})
    return {'id': sid, 'pacote': pacote['slug'], 'data': d.isoformat(), 'vagas_disponiveis': vagas}
