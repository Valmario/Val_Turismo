"""Mapa interativo (demonstrativo): lista pública, detalhe com pacotes, filtros por destino, rascunho e administração dos pontos."""
CATEGORIAS = {'destino', 'praia', 'hotel', 'restaurante', 'parque', 'ponto_turistico', 'aeroporto', 'rodoviaria'}
PONTO = {'nome': 'Praia de Teste', 'categoria': 'praia', 'destino_slug': 'fortaleza', 'regiao': 'ceara', 'latitude': -3.75, 'longitude': -38.5, 'descricao': 'Praia criada no teste.'}


def test_lista_publica_cobre_as_oito_categorias_e_regioes(anonimo):
    j = anonimo.get('/api/mapa').json
    assert {c['id'] for c in j['categorias'] if c['total']} == CATEGORIAS and len(j['pontos']) >= 100 and 'demonstrativ' in j['aviso'].lower()
    assert {r['id'] for r in j['regioes'] if r['total']} == {'ceara', 'nordeste', 'brasil', 'exterior'}
    assert all(-90 < p['lat'] < 90 and -180 < p['lon'] < 180 for p in j['pontos']) and len({p['slug'] for p in j['pontos']}) == len(j['pontos'])


def test_filtro_por_destino(anonimo):
    j = anonimo.get('/api/mapa?destino=fortaleza').json
    assert j['pontos'] and all(p['destino_slug'] == 'fortaleza' for p in j['pontos']) and {p['categoria'] for p in j['pontos']} >= {'destino', 'praia', 'aeroporto', 'rodoviaria', 'hotel'}
    assert anonimo.get('/api/mapa?destino=nao-existe').json['pontos'] == []


def test_detalhe_traz_foto_endereco_info_e_pacotes(anonimo):
    d = anonimo.get('/api/mapa/pedra-furada').json
    assert d['nome'] == 'Pedra Furada' and d['categoria_nome'] == 'Ponto turístico' and d['endereco'] and d['info'] and d['descricao']
    assert d['foto'].startswith('images/destinos/jericoacoara/') and 'ilustrativa' in d['foto_legenda'] and d['pacotes'] and d['pacotes'][0]['preco'] > 0
    assert anonimo.get('/api/mapa/destino-gramado').json['categoria'] == 'destino' and anonimo.get('/api/mapa/zzz').status_code == 404
    hotel = next(p for p in anonimo.get('/api/mapa').json['pontos'] if p['categoria'] == 'hotel')
    assert anonimo.get(f"/api/mapa/{hotel['slug']}").json['pacotes'] is not None


def test_so_o_admin_gerencia_pontos(como, anonimo):
    assert anonimo.post('/api/admin/servicos/pontos', json=PONTO).status_code == 401
    assert como('cliente').post('/api/admin/servicos/pontos', json=PONTO).status_code == 403
    assert como('atendente').post('/api/admin/servicos/pontos', json=PONTO).status_code == 403


def test_admin_cria_publica_edita_e_exclui(como, anonimo):
    adm = como('admin')
    r = adm.post('/api/admin/servicos/pontos', json={**PONTO, 'publicado': False}); assert r.status_code == 201
    pid, slug = r.json['id'], r.json['slug']
    assert slug not in {p['slug'] for p in anonimo.get('/api/mapa').json['pontos']} and anonimo.get(f'/api/mapa/{slug}').status_code == 404  # rascunho não aparece
    assert adm.patch(f'/api/admin/servicos/pontos/{pid}', json={'publicado': True}).json['publicado'] is True
    assert anonimo.get(f'/api/mapa/{slug}').json['nome'] == 'Praia de Teste'
    assert adm.patch(f'/api/admin/servicos/pontos/{pid}', json={'latitude': -3.8}).json['latitude'] == -3.8
    assert adm.post('/api/admin/servicos/pontos', json=PONTO).status_code == 409  # mesmo nome
    assert adm.delete(f'/api/admin/servicos/pontos/{pid}', json={}).status_code == 200 and anonimo.get(f'/api/mapa/{slug}').status_code == 404


def test_validacao_dos_pontos(como):
    adm = como('admin')
    for mudanca in ({'categoria': 'hotel'}, {'categoria': 'destino'}, {'latitude': 95}, {'longitude': '1'}, {'latitude': True}, {'regiao': 'marte'}, {'nome': 'ab'}, {'destino_slug': 'nao-existe'}, {'publicado': 'sim'}):
        assert adm.post('/api/admin/servicos/pontos', json={**PONTO, **mudanca}).status_code == 422, mudanca
    sem_destino = adm.post('/api/admin/servicos/pontos', json={**PONTO, 'nome': 'Terminal avulso', 'categoria': 'rodoviaria', 'destino_slug': ''})
    assert sem_destino.status_code == 201 and sem_destino.json['destino_slug'] is None
