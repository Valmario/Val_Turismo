from datetime import date, timedelta

from backend.app.services import orcamento_service

PEDIDO = {'servico': 'hospedagem', 'destino': 'maragogi', 'pessoas': 2, 'nome': 'Ana Visitante', 'telefone': '(85) 91234-5678'}


def test_qualquer_pessoa_pede_orcamento(anonimo, como):
    orcamento_service._envios.clear()
    r = anonimo.post('/api/orcamentos', json=PEDIDO)
    assert r.status_code == 201 and r.json['status'] == 'novo'
    assert anonimo.post('/api/orcamentos', json={**PEDIDO, 'destino': '', 'servico': 'roteiro', 'mensagem': 'Lua de mel'}).status_code == 201
    lista = como('atendente').get('/api/orcamentos').json
    assert len(lista) == 2 and lista[1]['destino'] == 'Maragogi' and lista[0]['destino'] is None


def test_validacao_do_pedido(anonimo):
    orcamento_service._envios.clear()
    ruim = {'servico': 'voo', 'pessoas': 0, 'nome': 'x', 'telefone': '1', 'destino': 'nao-existe', 'data_desejada': '2020-01-01'}
    r = anonimo.post('/api/orcamentos', json=ruim)
    assert r.status_code == 422 and {'servico', 'pessoas', 'nome', 'telefone', 'data_desejada'} <= set(r.json['erro']['campos'])
    assert anonimo.post('/api/orcamentos', json={**PEDIDO, 'destino': 'nao-existe'}).status_code == 422
    longe = (date.today() + timedelta(days=60)).isoformat()
    assert anonimo.post('/api/orcamentos', json={**PEDIDO, 'data_desejada': longe}).status_code == 201


def test_limite_de_pedidos_por_ip(anonimo):
    orcamento_service._envios.clear()
    codigos = [anonimo.post('/api/orcamentos', json=PEDIDO).status_code for _ in range(7)]
    assert codigos == [201] * 5 + [429] * 2


def test_so_a_equipe_ve_e_atende(anonimo, como):
    orcamento_service._envios.clear()
    oid = anonimo.post('/api/orcamentos', json=PEDIDO).json['id']
    assert anonimo.get('/api/orcamentos').status_code == 401
    assert como('cliente').get('/api/orcamentos').status_code == 403
    assert como('cliente').patch(f'/api/orcamentos/{oid}/atendido', json={}).status_code == 403
    eq = como('atendente')
    assert eq.patch(f'/api/orcamentos/{oid}/atendido', json={}).json['status'] == 'atendido'
    assert eq.patch(f'/api/orcamentos/{oid}/atendido', json={}).status_code == 409
    assert eq.patch('/api/orcamentos/999/atendido', json={}).status_code == 404
    assert eq.get('/api/orcamentos?status=novo').json == [] and eq.get('/api/orcamentos?status=x').status_code == 422
