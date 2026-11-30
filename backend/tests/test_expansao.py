"""Expansão do catálogo: 186 destinos novos (81 do Brasil, 105 do exterior) somados aos 12 iniciais, sem repetição e persistidos no banco."""
import collections
import json
from pathlib import Path

INICIAIS = ('Jericoacoara', 'Fortaleza', 'Canoa Quebrada', 'Guaramiranga', 'Porto de Galinhas', 'Lençóis Maranhenses', 'Salvador', 'Maragogi',
            'Rio de Janeiro', 'Foz do Iguaçu', 'Gramado', 'Bonito')
DADOS = json.loads((Path(__file__).parents[1] / 'app' / 'destinos_expansao.json').read_text(encoding='utf-8'))
NOVOS = {d['nome'] for d in DADOS}


def _todos(anonimo):
    return anonimo.get('/api/destinos').json


def test_quantidades_exatas(anonimo):
    todos = _todos(anonimo)
    novos = [d for d in todos if d['nome'] in NOVOS]
    assert len(todos) == 198 and len(novos) == 186 and len(DADOS) == 186
    por_uf = collections.Counter(d['uf'] for d in novos if d['pais'] == 'Brasil')
    assert len(por_uf) == 27 and set(por_uf.values()) == {3}  # 26 estados + DF, 3 cada
    por_continente = collections.Counter(d['continente'] for d in novos if d['pais'] != 'Brasil')
    assert por_continente == {c: 15 for c in ('América do Sul', 'Europa', 'América do Norte', 'América Central', 'Ásia', 'África', 'Oceania')}
    assert sum(1 for d in novos if d['pais'] == 'Brasil') == 81


def test_iniciais_preservados_e_sem_repeticao(anonimo):
    todos = _todos(anonimo)
    nomes = [d['nome'] for d in todos]
    assert len(set(nomes)) == len(nomes) and len({d['slug'] for d in todos}) == len(todos)
    assert all(n in nomes for n in INICIAIS) and not NOVOS & set(INICIAIS)
    for d in todos:
        if d['nome'] in INICIAIS:
            assert d['fotos'] >= 1 and d['capa'] and d['pacotes' if 'pacotes' in d else 'n_pacotes'] != 0  # fotos e pacotes dos 12 continuam como eram


def test_cada_destino_tem_os_dados_obrigatorios(anonimo):
    for d in _todos(anonimo):
        if d['nome'] not in NOVOS:
            continue
        assert d['slug'] and d['pais'] and d['continente'] and d['cidade'] and len(d['descricao']) >= 200 and d['melhor_epoca'] and d['duracao'] and d['experiencia'], d['nome']
        assert len(d['atracoes']) >= 4 and len(d['pontos']) >= 3 and d['categorias'] and d['publicado'] is True
        assert d['latitude'] is not None and d['longitude'] is not None
        assert (d['uf'] is not None) == (d['pais'] == 'Brasil')
    assert len({d['descricao'] for d in DADOS}) == 186


def test_nao_inventa_preco_nem_pacote(anonimo):
    for d in _todos(anonimo):
        if d['nome'] in NOVOS:
            assert d['n_pacotes'] == 0 and d['preco_a_partir'] is None


def test_filtros_pagina_individual_e_relacionados(anonimo):
    r = anonimo.get('/api/destinos?q=torres').json
    assert {'Torres', 'Torres del Paine'} <= {d['nome'] for d in r}
    assert [d['nome'] for d in anonimo.get('/api/destinos?pais=Portugal').json] == ['Lisboa', 'Porto']
    assert len(anonimo.get('/api/destinos?regiao=asia').json) == 15 and len(anonimo.get('/api/destinos?regiao=norte').json) == 21
    assert anonimo.get('/api/destinos?q=machu').json == [] and any(d['nome'] == 'Cusco' for d in anonimo.get('/api/destinos?q=peru').json)
    d = anonimo.get('/api/destinos/paris').json
    assert d['nome'] == 'Paris' and d['continente'] == 'Europa' and d['relacionados'] and all(x['slug'] != 'paris' for x in d['relacionados']) and len(d['relacionados']) <= 4
    assert anonimo.get('/api/destinos/pipa').json['regiao_geo'] == 'nordeste'


def test_admin_continua_editando_destino_novo(como):
    adm = como('admin')
    assert adm.patch('/api/admin/destinos/paris', json={'duracao': '5 a 7 dias', 'destaque': False}).status_code == 200
    d = adm.get('/api/destinos/paris').json
    assert d['duracao'] == '5 a 7 dias' and d['destaque'] is False
    assert adm.patch('/api/admin/destinos/paris', json={'continente': 'Marte'}).status_code == 422


def test_planejador_e_mapa_seguem_com_os_destinos_que_tem_hotel(anonimo):
    plano = anonimo.get('/api/planejador/opcoes').json
    assert len(plano['destinos']) == 12
    mapa = anonimo.get('/api/mapa').json
    assert sum(1 for p in mapa['pontos'] if p['categoria'] == 'destino') == 198


def test_maceio_tem_capa_galeria_e_legendas_sem_duplicar_o_registro(anonimo):
    from pathlib import Path
    raiz = Path(__file__).parents[2]
    d = anonimo.get('/api/destinos/maceio').json
    assert [x['slug'] for x in anonimo.get('/api/destinos?q=maceió').json].count('maceio') == 1
    assert d['capa'] and len(d['galeria']) == 5 and len(d['legendas']) == 6 and all(len(t) > 40 for t in d['legendas'])
    assert all((raiz / f).exists() for f in [d['capa'], *d['galeria']]) and len({(raiz / f).read_bytes() for f in [d['capa'], *d['galeria']]}) == 6


def test_sao_miguel_dos_milagres_tem_capa_e_5_fotos_sem_duplicar(anonimo):
    from pathlib import Path
    raiz = Path(__file__).parents[2]
    d = anonimo.get('/api/destinos/sao-miguel-dos-milagres').json
    assert [x['slug'] for x in anonimo.get('/api/destinos?q=milagres').json].count('sao-miguel-dos-milagres') == 1
    assert len(d['galeria']) == 5 and len(d['legendas']) == 6 and all(len(t) > 40 for t in d['legendas'])
    assert len({(raiz / f).read_bytes() for f in [d['capa'], *d['galeria']]}) == 6
