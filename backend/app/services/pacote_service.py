"""Administração dos pacotes (somente admin): cadastrar, editar preços, condições e disponibilidade, excluir, e gerir as saídas (datas e vagas)."""
import json
import sqlite3

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..pacotes_data import FORMAS_PAGAMENTO, GRAVAVEIS
from ..validators import Validador, data_iso, hoje
from .catalogo_service import _slug, listar_pacotes, obter_pacote
from .destino_service import _lista

TRANSPORTES = ('aviao', 'onibus', 'translado', 'local')
LISTAS = ('categorias', 'passeios', 'nao_inclui', 'formas_pagamento')
# campos que o cliente pode enviar (o endereço, `slug`, nasce do nome e não muda)
CAMPOS = ('destino_slug', 'nome', 'descricao', 'dias', 'noites', 'transporte', 'perfil', 'preco', 'preco_casal', 'hospedagem', 'alimentacao',
          'categorias', 'passeios', 'nao_inclui', 'formas_pagamento', 'condicoes', 'ativo')


def _validar(dados):
    v = Validador(dados)
    c = {'destino_slug': v.texto('destino_slug', 2, 60), 'nome': v.texto('nome', 3, 80), 'descricao': v.texto('descricao', 10, 400),
         'dias': v.inteiro('dias', 1, 30), 'noites': v.inteiro('noites', 0, 29), 'transporte': v.escolha('transporte', TRANSPORTES),
         'perfil': v.escolha('perfil', ('praia', 'estrada')), 'preco': v.inteiro('preco', 100, 100000),
         'hospedagem': v.texto('hospedagem', 3, 200, obrigatorio=False) or '', 'alimentacao': v.texto('alimentacao', 3, 200, obrigatorio=False) or '',
         'condicoes': v.texto('condicoes', 10, 500, obrigatorio=False) or '', 'ativo': 1 if v.escolha('ativo', (True, False)) else 0}
    if c['dias'] and c['noites'] is not None and c['noites'] > c['dias']:
        v.erro('noites', 'As noites não podem passar dos dias.')
    casal = dados.get('preco_casal')
    c['preco_casal'] = None
    if casal not in (None, ''):
        c['preco_casal'] = v.inteiro('preco_casal', 100, 200000)
        if c['preco_casal'] and c['preco'] and c['preco_casal'] > 2 * c['preco']:
            v.erro('preco_casal', 'O valor para casal não pode passar de duas vezes o valor por pessoa.')
    c['categorias'] = _lista(v, 'categorias', 4, GRAVAVEIS, minimo=0)
    c['passeios'] = _lista(v, 'passeios', 10, minimo=0)
    c['nao_inclui'] = _lista(v, 'nao_inclui', 10, minimo=0)
    c['formas_pagamento'] = _lista(v, 'formas_pagamento', 3, FORMAS_PAGAMENTO)
    v.concluir()
    return c


def _valores(c, destino_id):
    return [destino_id, c['nome'], c['descricao'], c['dias'], c['noites'], c['transporte'], c['perfil'], c['preco'] * 100,
            c['preco_casal'] * 100 if c['preco_casal'] else None, c['hospedagem'], c['alimentacao'], c['condicoes'], c['ativo'],
            *(json.dumps(c[k], ensure_ascii=False) for k in LISTAS)]


COLUNAS = ('destino_id', 'nome', 'descricao', 'dias', 'noites', 'transporte', 'perfil', 'preco_centavos', 'preco_casal_centavos', 'hospedagem',
           'alimentacao', 'condicoes', 'ativo', *LISTAS)


def _destino_id(con, slug):
    d = con.execute('SELECT id FROM destinos WHERE slug = ?', (slug,)).fetchone()
    if not d:
        raise ErroValidacao('Destino inexistente.', {'destino_slug': 'Destino não encontrado.'})
    return d['id']


def listar():
    return listar_pacotes(com_inativos=True)


def criar(dados):
    padrao = {'ativo': True, 'categorias': [], 'passeios': [], 'nao_inclui': [], 'formas_pagamento': list(FORMAS_PAGAMENTO)}  # só o essencial é obrigatório
    c = _validar({**padrao, **(dados if isinstance(dados, dict) else {})})
    slug = _slug(c['nome'])
    if not slug:
        raise ErroValidacao('Há campos inválidos.', {'nome': 'Use letras no nome.'})
    with transacao() as con:
        destino = _destino_id(con, c['destino_slug'])
        if con.execute('SELECT 1 FROM pacotes WHERE slug = ?', (slug,)).fetchone():
            raise Conflito('Já existe um pacote com este nome.', {'nome': 'Nome já usado.'})
        con.execute(f"INSERT INTO pacotes (slug, {', '.join(COLUNAS)}) VALUES (?, {', '.join('?' * len(COLUNAS))})", (slug, *_valores(c, destino)))
    return obter_pacote(slug, so_ativos=False, admin=True)


def atualizar(slug, dados):
    """Edição parcial: mistura o enviado com o que já existe e valida tudo de novo."""
    atual = obter_pacote(slug, so_ativos=False)
    enviado = {k: v for k, v in (dados if isinstance(dados, dict) else {}).items() if k in CAMPOS}
    if not enviado:
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie algum campo do pacote (por exemplo preco, ativo ou condicoes).'})
    base = {k: atual[k] for k in CAMPOS if k in atual}
    base['categorias'] = [x for x in atual['categorias'] if x in GRAVAVEIS]  # nacional/internacional é derivado, não se grava
    c = _validar({**base, **enviado})
    with transacao() as con:  # os nomes das colunas vêm só de COLUNAS, nunca do cliente
        con.execute(f"UPDATE pacotes SET {', '.join(k + ' = ?' for k in COLUNAS)} WHERE slug = ?", (*_valores(c, _destino_id(con, c['destino_slug'])), slug))
    return obter_pacote(slug, so_ativos=False, admin=True)


def excluir(slug):
    obter_pacote(slug, so_ativos=False)
    try:
        with transacao() as con:
            pid = con.execute('SELECT id FROM pacotes WHERE slug = ?', (slug,)).fetchone()['id']
            con.execute('DELETE FROM saidas WHERE pacote_id = ?', (pid,))
            con.execute('DELETE FROM pacotes WHERE id = ?', (pid,))
    except sqlite3.IntegrityError:
        raise Conflito('Há reservas ou pedidos ligados a este pacote. Desative-o em vez de excluir.')


# ---- saídas: datas e vagas ----
def _data_futura(v, valor):
    d = data_iso(valor)
    if d is None:
        v.erro('data', 'Use o formato AAAA-MM-DD.')
    elif d <= hoje():
        v.erro('data', 'A data precisa ser futura.')
    return d


def criar_saida(dados):
    v = Validador(dados)
    slug = v.texto('pacote', 2, 80)
    vagas = v.inteiro('vagas', 1, 200)
    d = _data_futura(v, dados.get('data'))
    v.concluir()
    pacote = obter_pacote(slug, so_ativos=False)
    try:
        with transacao() as con:
            pid = con.execute('SELECT id FROM pacotes WHERE slug = ?', (slug,)).fetchone()['id']
            sid = con.execute('INSERT INTO saidas (pacote_id, data, vagas_total, vagas_disponiveis) VALUES (?,?,?,?)', (pid, d.isoformat(), vagas, vagas)).lastrowid
    except sqlite3.IntegrityError:
        raise Conflito('Já existe uma saída nesta data.', {'data': 'Data já cadastrada.'})
    return {'id': sid, 'pacote': pacote['slug'], 'data': d.isoformat(), 'vagas_disponiveis': vagas}


def _saida(con, sid):
    s = con.execute('SELECT id, data, vagas_total, vagas_disponiveis FROM saidas WHERE id = ?', (sid,)).fetchone()
    if not s:
        raise NaoEncontrado('Saída não encontrada.')
    return s


def atualizar_saida(sid, dados):
    """Muda a data e/ou o total de vagas. O total não pode ficar abaixo do que já foi reservado, e a data não muda se há reservas."""
    v = Validador(dados)
    novo = {}
    if 'vagas' in dados:
        novo['vagas'] = v.inteiro('vagas', 1, 200)
    if 'data' in dados:
        d = _data_futura(v, dados['data'])
        novo['data'] = d.isoformat() if d else None
    if not dados:
        v.erro('corpo', 'Envie data e/ou vagas.')
    v.concluir()
    with transacao() as con:
        s = _saida(con, sid)
        vendidas = s['vagas_total'] - s['vagas_disponiveis']
        if 'vagas' in novo and novo['vagas'] < vendidas:
            raise Conflito(f'Já há {vendidas} vagas reservadas nesta saída.', {'vagas': f'O mínimo é {vendidas}.'})
        if 'data' in novo and novo['data'] != s['data'] and vendidas:
            raise Conflito('Há reservas nesta saída; a data não pode mudar.', {'data': 'Cancele as reservas antes de mudar a data.'})
        total = novo.get('vagas', s['vagas_total'])
        try:
            con.execute('UPDATE saidas SET data = ?, vagas_total = ?, vagas_disponiveis = ? WHERE id = ?', (novo.get('data', s['data']), total, total - vendidas, sid))
        except sqlite3.IntegrityError:
            raise Conflito('Já existe uma saída nesta data.', {'data': 'Data já cadastrada.'})
        return dict(_saida(con, sid))


def excluir_saida(sid):
    try:
        with transacao() as con:
            _saida(con, sid)
            con.execute('DELETE FROM saidas WHERE id = ?', (sid,))
    except sqlite3.IntegrityError:
        raise Conflito('Há reservas nesta saída. Cancele-as antes de excluir.')
