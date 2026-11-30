"""Mapa interativo (DEMONSTRATIVO): junta destinos, hotéis cadastrados e os pontos de `pontos_mapa` numa lista única de lugares.
Só lê o banco local; o mapa em si (OpenStreetMap + Leaflet) é desenhado pelo navegador."""
import json

from .. import mapa_data as md
from ..db import conexao
from ..errors import NaoEncontrado

AVISO = ('Pontos demonstrativos: posições aproximadas, restaurantes e hospedagens fictícios. '
         'Não use para navegar nem para planejar uma viagem real.')


def _foto(slug, fotos, n):
    return f'images/destinos/{slug}/{1 + n % fotos}.jpg' if fotos else None


def _todos(destino=None):
    """Todos os lugares publicados, já com o suficiente para o painel de detalhe (menos os pacotes)."""
    con, out = conexao(), []
    destinos = {r['id']: dict(r) for r in con.execute('SELECT * FROM destinos WHERE publicado = 1 AND latitude IS NOT NULL')}
    for d in destinos.values():
        eps = ', '.join(json.loads(d['atracoes'])[:4])
        out.append({'slug': f"destino-{d['slug']}", 'categoria': 'destino', 'nome': d['nome'], 'destino': d, 'regiao': d['regiao'], 'lat': d['latitude'], 'lon': d['longitude'],
                    'descricao': d['descricao'], 'endereco': f"{d['cidade']}-{d['uf']}" if d['uf'] else d['cidade'], 'info': f"Melhor época: {d['melhor_epoca']} Atrações: {eps}.", 'n': 0})
    for h in con.execute('SELECT * FROM hoteis WHERE ativo = 1 ORDER BY id'):
        d = destinos.get(h['destino_id'])
        if not d:
            continue
        n = sum(1 for o in out if o['categoria'] == 'hotel' and o['destino']['id'] == d['id'])
        com = ', '.join(json.loads(h['comodidades'])[:4])
        out.append({'slug': f"hotel-{h['slug']}", 'categoria': 'hotel', 'nome': h['nome'], 'destino': d, 'regiao': d['regiao'], 'lat': round(d['latitude'] + .004 * (n + 1), 5), 'lon': round(d['longitude'] - .003 * (n + 1), 5),
                    'descricao': f"Hospedagem {'★' * h['categoria']} cadastrada no site (fictícia).", 'endereco': f"{h['localizacao']}, {d['cidade']} (endereço demonstrativo)", 'info': f'Comodidades: {com}.' if com else md.CATEGORIAS['hotel'][4], 'n': n})
    for p in con.execute('SELECT * FROM pontos_mapa WHERE publicado = 1 ORDER BY id'):
        d = destinos.get(p['destino_id'])
        out.append({'slug': p['slug'], 'categoria': p['categoria'], 'nome': p['nome'], 'destino': d, 'regiao': p['regiao'], 'lat': p['latitude'], 'lon': p['longitude'],
                    'descricao': p['descricao'], 'endereco': p['endereco'], 'info': p['info'] or md.CATEGORIAS[p['categoria']][4], 'n': p['id']})
    if destino:
        out = [o for o in out if o['destino'] and o['destino']['slug'] == destino]
    return out


def _leve(o):
    d = o['destino']
    return {'slug': o['slug'], 'categoria': o['categoria'], 'nome': o['nome'], 'lat': o['lat'], 'lon': o['lon'], 'regiao': o['regiao'],
            'destino_slug': d['slug'] if d else None, 'destino': d['nome'] if d else None}


def listar(destino=None):
    pontos = _todos(destino)
    cats = [{'id': k, 'nome': v[1], 'rotulo': v[0], 'icone': v[2], 'cor': v[3], 'total': sum(1 for p in pontos if p['categoria'] == k)} for k, v in md.CATEGORIAS.items()]
    regs = [{'id': k, 'nome': v, 'total': sum(1 for p in pontos if p['regiao'] == k)} for k, v in md.REGIOES.items()]
    return {'aviso': AVISO, 'categorias': cats, 'regioes': regs, 'pontos': [_leve(p) for p in pontos]}


def obter(slug):
    o = next((p for p in _todos() if p['slug'] == slug), None)
    if not o:
        raise NaoEncontrado('Ponto não encontrado.')
    d, r = o['destino'], _leve(o)
    cat = md.CATEGORIAS[o['categoria']]
    r |= {'categoria_nome': cat[0], 'icone': cat[2], 'cor': cat[3], 'descricao': o['descricao'], 'endereco': o['endereco'], 'info': o['info'], 'aviso': AVISO,
          'foto': _foto(d['slug'], d['fotos'], o['n']) if d else None, 'foto_legenda': f"Foto ilustrativa de {d['nome']}, não do local exato." if d and d['fotos'] else None, 'pacotes': []}
    if d:
        r['pacotes'] = [{'slug': p['slug'], 'nome': p['nome'], 'dias': p['dias'], 'noites': p['noites'], 'preco': p['preco_centavos'] // 100}
                        for p in conexao().execute('SELECT slug, nome, dias, noites, preco_centavos FROM pacotes WHERE destino_id = ? AND ativo = 1 ORDER BY preco_centavos LIMIT 4', (d['id'],))]
    return r
