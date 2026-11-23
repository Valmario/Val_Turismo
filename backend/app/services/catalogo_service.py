import json
import re
import unicodedata
from datetime import date, timedelta

from ..db import conexao
from ..errors import NaoEncontrado
from ..validators import hoje

LISTAS = ('categorias', 'passeios', 'nao_inclui', 'formas_pagamento')
SELECT_PACOTE = '''SELECT p.id, p.slug, p.nome, p.descricao, p.dias, p.noites, p.transporte, p.perfil, p.preco_centavos, p.preco_casal_centavos,
                          p.hospedagem, p.alimentacao, p.categorias, p.passeios, p.nao_inclui, p.formas_pagamento, p.condicoes, p.ativo,
                          d.slug AS destino_slug, d.nome AS destino, d.uf, d.regiao, d.pais, d.fotos
                   FROM pacotes p JOIN destinos d ON d.id = p.destino_id'''


def _sem_acento(t):
    return unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode().lower()


def _saidas(pacote_id, dias, desde):
    """Saídas a partir de `desde`, com a data de retorno (saída + dias - 1)."""
    return [dict(r) | {'retorno': (date.fromisoformat(r['data']) + timedelta(days=dias - 1)).isoformat()} for r in conexao().execute(
        'SELECT id, data, vagas_total, vagas_disponiveis FROM saidas WHERE pacote_id = ? AND data >= ? ORDER BY data', (pacote_id, desde.isoformat()))]


def _pacote(linha, admin=False):
    d = dict(linha)
    pid = d.pop('id')
    for k in LISTAS:
        d[k] = json.loads(d[k])
    d['categorias'] = ['nacional' if d['pais'] == 'Brasil' else 'internacional'] + d['categorias']  # o escopo vem do país do destino
    d['preco'] = d['preco_centavos'] // 100
    d['preco_casal'] = d['preco_casal_centavos'] // 100 if d['preco_casal_centavos'] else None
    d['ativo'] = bool(d['ativo'])
    d['capa'] = f"images/destinos/{d['destino_slug']}/capa.jpg" if d['fotos'] else None  # a galeria é a do destino
    d['galeria'] = [f"images/destinos/{d['destino_slug']}/{n}.jpg" for n in range(1, d['fotos'] + 1)]
    futuras = _saidas(pid, d['dias'], hoje() + timedelta(days=7))  # a reserva exige 7 dias de antecedência
    d['saidas'] = [x for x in futuras if x['vagas_disponiveis'] > 0]
    d['proxima_saida'] = d['saidas'][0] if d['saidas'] else None
    d['vagas'] = sum(x['vagas_disponiveis'] for x in d['saidas'])
    d['esgotado'] = bool(futuras) and not d['saidas']
    if admin:
        d['saidas_admin'] = _saidas(pid, d['dias'], hoje())
    return d


def listar_pacotes(regiao=None, busca=None, ordem=None, categoria=None, com_inativos=False):
    linhas = conexao().execute(SELECT_PACOTE + ('' if com_inativos else ' WHERE p.ativo = 1') + ' ORDER BY p.id').fetchall()
    pacotes = [_pacote(r, admin=com_inativos) for r in linhas if not regiao or r['regiao'] == regiao]
    if categoria:
        pacotes = [p for p in pacotes if categoria in p['categorias']]
    if busca:
        termo = _sem_acento(busca)
        pacotes = [p for p in pacotes if termo in _sem_acento(f"{p['nome']} {p['destino']} {p['uf'] or p['pais']}")]
    if ordem in ('menor', 'maior'):
        pacotes.sort(key=lambda p: p['preco_centavos'], reverse=ordem == 'maior')
    return pacotes


def obter_pacote(slug, so_ativos=True, admin=False):
    linha = conexao().execute(SELECT_PACOTE + ' WHERE p.slug = ?' + (' AND p.ativo = 1' if so_ativos else ''), (slug,)).fetchone()
    if not linha:
        raise NaoEncontrado('Pacote não encontrado.')
    return _pacote(linha, admin)


def saidas_disponiveis(slug):
    return obter_pacote(slug)['saidas']


def listar_planos():
    return [dict(r) for r in conexao().execute('SELECT nome, lema, perfil FROM planos ORDER BY id')]


def _slug(texto):
    return re.sub(r'[^a-z0-9]+', '-', _sem_acento(texto)).strip('-')
