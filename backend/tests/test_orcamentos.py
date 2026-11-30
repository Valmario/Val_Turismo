from datetime import date, timedelta

PEDIDO = {'servico': 'hospedagem', 'destino': 'maragogi', 'pessoas': 2, 'nome': 'Ana Visitante', 'telefone': '(85) 91234-5678'}
LONGE = (date.today() + timedelta(days=60)).isoformat()


def _sem_pedidos_de_demo(app):
    """O seed já traz um pedido da cliente de demonstração; estes testes contam só os que eles mesmos criam."""
    with app.app_context():
        from backend.app.db import conexao
        conexao().execute('DELETE FROM orcamentos')
        conexao().commit()


def test_qualquer_pessoa_pede_orcamento(anonimo, como, app):
    _sem_pedidos_de_demo(app)
    r = anonimo.post('/api/orcamentos', json={**PEDIDO, 'noites': 4, 'quarto': 'familia'})
    assert r.status_code == 201 and r.json['status'] == 'novo'
    ro = anonimo.post('/api/orcamentos', json={**PEDIDO, 'destino': '', 'servico': 'roteiro', 'mensagem': 'Lua de mel',
                                               'viajantes': 'casal', 'ritmo': 'tranquilo', 'noites': 9})
    assert ro.status_code == 201
    lista = como('atendente').get('/api/orcamentos').json
    assert len(lista) == 2 and lista[1]['destino'] == 'Maragogi' and lista[0]['destino'] is None
    assert (lista[1]['noites'], lista[1]['quarto']) == (4, 'familia')
    assert (lista[0]['viajantes'], lista[0]['ritmo'], lista[0]['noites']) == ('casal', 'tranquilo', None)  # campo do outro serviço é ignorado


def test_validacao_do_pedido(anonimo):
    ruim = {'servico': 'voo', 'pessoas': 0, 'nome': 'x', 'telefone': '1', 'destino': 'nao-existe', 'data_desejada': '2020-01-01'}
    r = anonimo.post('/api/orcamentos', json=ruim)
    assert r.status_code == 422 and {'servico', 'pessoas', 'nome', 'telefone', 'data_desejada'} <= set(r.json['erro']['campos'])
    assert anonimo.post('/api/orcamentos', json={**PEDIDO, 'destino': 'nao-existe'}).status_code == 422
    r = anonimo.post('/api/orcamentos', json={**PEDIDO, 'noites': 99, 'quarto': 'cobertura'})
    assert r.status_code == 422 and {'noites', 'quarto'} <= set(r.json['erro']['campos'])
    assert anonimo.post('/api/orcamentos', json={**PEDIDO, 'data_desejada': LONGE}).status_code == 201


def test_limite_de_pedidos_por_ip_fica_no_banco(anonimo, app):
    codigos = [anonimo.post('/api/orcamentos', json=PEDIDO).status_code for _ in range(7)]
    assert codigos == [201] * 5 + [429] * 2
    novo_app = __import__('backend.app', fromlist=['create_app']).create_app({'DATABASE': app.config['DATABASE'], 'TESTING': True})
    assert novo_app.test_client().post('/api/orcamentos', json=PEDIDO).status_code == 429  # sobrevive a "reinício"


def test_so_a_equipe_ve_e_atualiza(anonimo, como):
    oid = anonimo.post('/api/orcamentos', json=PEDIDO).json['id']
    for rota in ('/api/orcamentos', '/api/orcamentos/resumo'):
        assert anonimo.get(rota).status_code == 401 and como('cliente').get(rota).status_code == 403
    assert como('cliente').patch(f'/api/orcamentos/{oid}', json={'status': 'orcado'}).status_code == 403
    eq = como('atendente')
    r = eq.patch(f'/api/orcamentos/{oid}', json={'status': 'orcado', 'resposta': 'Pousada com café, 4 noites.', 'valor_estimado': 1890.5})
    assert r.status_code == 200 and r.json['status'] == 'orcado' and r.json['valor_estimado'] == 1890.5
    assert eq.patch(f'/api/orcamentos/{oid}', json={'status': 'voou'}).status_code == 422
    assert eq.patch(f'/api/orcamentos/{oid}', json={'valor_estimado': -5}).status_code == 422
    assert eq.patch(f'/api/orcamentos/{oid}', json={}).status_code == 422
    assert eq.patch('/api/orcamentos/999', json={'status': 'perdido'}).status_code == 404


def test_filtros_e_resumo(anonimo, como, app):
    _sem_pedidos_de_demo(app)
    a = anonimo.post('/api/orcamentos', json=PEDIDO).json['id']
    anonimo.post('/api/orcamentos', json={**PEDIDO, 'servico': 'roteiro', 'nome': 'Bruno Souza', 'destino': 'gramado'})
    eq = como('admin')
    eq.patch(f'/api/orcamentos/{a}', json={'status': 'fechado'})
    assert [o['nome'] for o in eq.get('/api/orcamentos?servico=roteiro').json] == ['Bruno Souza']
    assert len(eq.get('/api/orcamentos?status=fechado').json) == 1 and len(eq.get('/api/orcamentos?q=gramado').json) == 1
    assert len(eq.get('/api/orcamentos?q=bruno').json) == 1 and any(o['id'] == a for o in eq.get(f'/api/orcamentos?q={a}').json)
    assert eq.get('/api/orcamentos?status=x').status_code == 422 and eq.get('/api/orcamentos?de=ontem').status_code == 422
    assert len(eq.get(f'/api/orcamentos?de={LONGE}').json) == 0
    r = eq.get('/api/orcamentos/resumo').json
    assert r['total'] == 2 and r['por_status']['fechado'] == 1 and r['por_status']['novo'] == 1
    assert r['por_servico'] == {'hospedagem': 1, 'roteiro': 1} and r['taxa_fechamento'] == 50.0 and r['por_dia'][-1]['n'] == 2


def test_cliente_acompanha_pelo_numero_e_telefone(anonimo, como):
    oid = anonimo.post('/api/orcamentos', json=PEDIDO).json['id']
    como('atendente').patch(f'/api/orcamentos/{oid}', json={'status': 'orcado', 'resposta': 'Temos pousada.', 'valor_estimado': 2000})
    r = anonimo.get(f'/api/orcamentos/consulta?numero={oid}&telefone=(85)%2091234-5678')
    assert r.status_code == 200 and r.json['status'] == 'orcado' and r.json['valor_estimado'] == 2000
    assert 'nome' not in r.json and 'telefone' not in r.json
    assert anonimo.get(f'/api/orcamentos/consulta?numero={oid}&telefone=85999990000').status_code == 404  # telefone errado
    assert anonimo.get('/api/orcamentos/consulta?numero=abc&telefone=85912345678').status_code == 404


def test_consulta_tem_limite(anonimo):
    codigos = [anonimo.get('/api/orcamentos/consulta?numero=1&telefone=85999990000').status_code for _ in range(22)]
    assert codigos[:20] == [404] * 20 and codigos[20:] == [429] * 2


def test_orcamento_vira_reserva(anonimo, como):
    eq = como('atendente')
    oid = anonimo.post('/api/orcamentos', json={**PEDIDO, 'data_desejada': LONGE}).json['id']
    assert como('cliente').post(f'/api/orcamentos/{oid}/reserva', json={'cliente_email': 'cliente@valturismo.example'}).status_code == 403
    assert eq.post(f'/api/orcamentos/{oid}/reserva', json={'cliente_email': 'ninguem@x.com'}).status_code == 422
    r = eq.post(f'/api/orcamentos/{oid}/reserva', json={'cliente_email': 'cliente@valturismo.example'})
    assert r.status_code == 201 and r.json['orcamento']['status'] == 'fechado' and r.json['orcamento']['reserva_id'] == r.json['reserva']['id']
    assert r.json['reserva']['pessoas'] == 2 and r.json['reserva']['itens'][0]['destino'] == 'Maragogi'
    assert any(x['id'] == r.json['reserva']['id'] for x in como('cliente').get('/api/reservas').json)
    assert eq.post(f'/api/orcamentos/{oid}/reserva', json={'cliente_email': 'cliente@valturismo.example'}).status_code == 409
    sem_destino = anonimo.post('/api/orcamentos', json={**PEDIDO, 'destino': ''}).json['id']
    assert eq.post(f'/api/orcamentos/{sem_destino}/reserva', json={'cliente_email': 'cliente@valturismo.example'}).status_code == 422


def test_migra_banco_da_primeira_versao(tmp_path):
    import sqlite3
    from backend.app import create_app
    caminho = str(tmp_path / 'velho.db')
    con = sqlite3.connect(caminho)
    con.executescript("""CREATE TABLE orcamentos (id INTEGER PRIMARY KEY, servico TEXT, destino_id INTEGER, pessoas INTEGER, data_desejada TEXT,
        nome TEXT, telefone TEXT, mensagem TEXT, status TEXT, criado_em TEXT);
        INSERT INTO orcamentos VALUES (1,'roteiro',NULL,2,NULL,'Ana','85912345678',NULL,'atendido','2026-01-01 10:00:00');
        INSERT INTO orcamentos VALUES (2,'hospedagem',NULL,1,NULL,'Bia','85912345679',NULL,'novo','2026-01-02 10:00:00');""")
    con.commit(); con.close()
    app = create_app({'DATABASE': caminho, 'TESTING': True})
    with app.app_context():
        from backend.app.db import conexao
        assert [(r['id'], r['status']) for r in conexao().execute('SELECT id, status FROM orcamentos WHERE id <= 2 ORDER BY id')]  # o 3 é o pedido de demonstração do seed == [(1, 'orcado'), (2, 'novo')]
