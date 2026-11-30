import sqlite3

from backend.app import create_app
from backend.app.db import SCHEMA

NOVO = {'nome': 'Siena', 'pais': 'Itália', 'estado': 'Toscana', 'cidade': 'Siena', 'descricao': 'Cidade renascentista com museus, praças e boa culinária. Destino demonstrativo.',
        'categorias': ['cultural', 'romantico'], 'pontos': ['Duomo', 'Piazza del Campo'], 'atracoes': ['Torre del Mangia'], 'melhor_epoca': 'De abril a junho e em setembro.',
        'passeios': ['Caminhada pelo centro histórico'], 'latitude': 43.3188, 'longitude': 11.3308}


def test_catalogo_publico_traz_os_12_destinos_com_campos_completos(anonimo):
    r = anonimo.get('/api/destinos').json
    assert len(r) == 198 and all(d['descricao'] and d['pontos'] and d['atracoes'] and d['passeios'] and d['categorias'] and d['melhor_epoca'] for d in r)
    assert all((d['estado'] or d['pais'] != 'Brasil') and d['cidade'] and d['latitude'] and len(d['galeria']) == d['fotos'] and bool(d['capa']) == bool(d['fotos']) for d in r)
    assert all(d['pais'] == 'Brasil' and d['capa'] and d['fotos'] >= 3 for d in r[:12])  # os 12 iniciais mantêm capa e galeria


def test_filtros_por_regiao_estado_pais_categoria_e_busca(anonimo):
    nomes = lambda q: {d['slug'] for d in anonimo.get('/api/destinos?' + q).json}
    assert {'foz-do-iguacu', 'gramado'} <= nomes('regiao=sul') and len(nomes('regiao=sul')) == 11
    assert {'jericoacoara', 'fortaleza', 'canoa-quebrada', 'guaramiranga'} <= nomes('estado=Ceará') and len(nomes('estado=Ceará')) == 7
    assert {'guaramiranga', 'gramado'} <= nomes('categoria=serras')
    assert nomes('pais=Itália') >= {'roma'} and len(nomes('pais=Brasil')) == 93
    assert 'rio-de-janeiro' in nomes('q=cristo') and 'lencois-maranhenses' in nomes('q=lencois')


def test_pagina_do_destino_traz_pacotes_relacionados(anonimo):
    d = anonimo.get('/api/destinos/gramado').json
    assert [p['slug'] for p in d['pacotes']] == ['gramado'] and d['pacotes'][0]['preco'] > 0
    assert anonimo.get('/api/destinos/nao-existe').status_code == 404


def test_so_admin_administra(como, anonimo):
    assert anonimo.post('/api/admin/destinos', json=NOVO).status_code == 401
    for quem in ('cliente', 'atendente'):
        assert como(quem).post('/api/admin/destinos', json=NOVO).status_code == 403
        assert como(quem).delete('/api/admin/destinos/gramado', json={}).status_code == 403


def test_admin_cadastra_publica_edita_e_exclui(como, anonimo):
    adm = como('admin')
    r = adm.post('/api/admin/destinos', json=NOVO)
    assert r.status_code == 201 and r.json['slug'] == 'siena' and r.json['publicado'] is False
    assert r.json['regiao'] == 'exterior' and r.json['regiao_geo'] == 'internacional' and r.json['uf'] is None
    assert anonimo.get('/api/destinos/siena').status_code == 404  # rascunho: invisível ao público
    assert adm.get('/api/destinos/siena').status_code == 200  # mas o admin o vê
    assert 'siena' not in {d['slug'] for d in anonimo.get('/api/destinos').json}
    assert adm.patch('/api/admin/destinos/siena', json={'publicado': True}).json['publicado'] is True
    assert 'siena' in {d['slug'] for d in anonimo.get('/api/destinos?pais=Itália').json}
    assert adm.patch('/api/admin/destinos/siena', json={'cidade': 'Sena'}).json['cidade'] == 'Sena'
    assert adm.delete('/api/admin/destinos/siena', json={}).status_code == 200
    assert adm.get('/api/destinos/siena').status_code == 404


def test_validacao_e_conflitos(como):
    adm = como('admin')
    r = adm.post('/api/admin/destinos', json={**NOVO, 'categorias': ['hotel'], 'latitude': 99, 'passeios': []})
    assert r.status_code == 422 and {'categorias', 'latitude', 'passeios'} <= set(r.json['erro']['campos'])
    assert adm.post('/api/admin/destinos', json={**NOVO, 'nome': 'Gramado', 'pais': 'Brasil', 'uf': 'RS'}).status_code == 409
    assert adm.post('/api/admin/destinos', json={**NOVO, 'pais': 'Brasil'}).json['erro']['campos']['uf']  # no Brasil a UF é obrigatória
    assert adm.patch('/api/admin/destinos/gramado', json={'uf': 'XX'}).status_code == 422
    assert como('admin').delete('/api/admin/destinos/gramado', json={}).status_code == 409  # tem pacote ligado
    assert adm.patch('/api/admin/destinos/gramado', json={'publicado': False}).status_code == 200  # despublicar é o caminho


def test_migracao_de_banco_antigo_mantem_pacotes_e_preenche_o_catalogo(tmp_path):
    caminho = tmp_path / 'antigo.db'
    con = sqlite3.connect(caminho)
    con.executescript('''CREATE TABLE destinos (id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, nome TEXT NOT NULL,
        uf TEXT NOT NULL CHECK (length(uf) = 2), regiao TEXT NOT NULL CHECK (regiao IN ('ceara', 'nordeste', 'brasil')));''')
    con.executescript(SCHEMA.read_text(encoding='utf-8'))  # o resto das tabelas já no formato atual
    con.execute("INSERT INTO destinos (slug, nome, uf, regiao) VALUES ('gramado', 'Gramado', 'RS', 'brasil')")
    con.execute("INSERT INTO pacotes (destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos) VALUES (1, 'gramado', 'Serra', 'Descrição longa o bastante', 5, 4, 'aviao', 'estrada', 419000)")
    con.commit()
    con.close()
    app = create_app({'DATABASE': str(caminho), 'TESTING': True, 'SEED_DEMO': False})
    d = app.test_client().get('/api/destinos/gramado').json
    assert d['pais'] == 'Brasil' and d['estado'] == 'Rio Grande do Sul' and d['pontos'] and [p['slug'] for p in d['pacotes']] == ['gramado']
    assert app.test_client().get('/api/pacotes/gramado').json['destino'] == 'Gramado'


def test_copia_estatica_esta_em_dia():
    from backend.app.config import RAIZ
    from backend.exportar_dados import conteudos
    for nome, texto in conteudos().items():
        assert (RAIZ / nome).read_text(encoding='utf-8') == texto, 'rode: python -m backend.exportar_dados'
