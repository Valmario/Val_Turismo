"""Avaliações: só viagem concluída do próprio cliente, uma por viagem, moderação antes de aparecer, fotos validadas."""
import base64

from backend.app.db import conexao

JPEG = b'\xff\xd8\xff\xe0' + b'0' * 200
OK = {'nota': 5, 'hospedagem': 4, 'atendimento': 5, 'passeios': 3, 'comentario': 'Viagem excelente, tudo no horário e muito bem cuidado.'}


def _item(app, quem_email, status):
    """Cria uma reserva do cliente (direto no banco) com o status pedido e devolve o id do item."""
    with app.app_context():
        con = conexao()
        cid = con.execute('SELECT c.id FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.email = ?', (quem_email,)).fetchone()[0]
        pac = con.execute("SELECT id, preco_centavos FROM pacotes WHERE slug = 'jericoacoara'").fetchone()
        rid = con.execute('INSERT INTO reservas (cliente_id, pessoas, valor_total_centavos, status) VALUES (?,?,?,?)', (cid, 1, pac['preco_centavos'], status)).lastrowid
        iid = con.execute('INSERT INTO reserva_itens (reserva_id, pacote_id, preco_unitario_centavos) VALUES (?,?,?)', (rid, pac['id'], pac['preco_centavos'])).lastrowid
        con.commit()
        return iid


def test_so_viagem_concluida_do_proprio_cliente(app, como):
    c, davi = como('cliente'), como('davi')
    pendente, concluida = _item(app, 'cliente@valturismo.example', 'confirmada'), _item(app, 'cliente@valturismo.example', 'concluida')
    assert c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': pendente}).status_code == 403
    assert davi.post('/api/cliente/avaliacoes', json={**OK, 'item_id': concluida}).status_code == 404  # viagem de outro cliente
    assert any(e['item_id'] == concluida for e in c.get('/api/cliente/avaliacoes').json['elegiveis']) and all(e['item_id'] != pendente for e in c.get('/api/cliente/avaliacoes').json['elegiveis'])
    assert c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': concluida}).status_code == 201
    assert c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': concluida}).status_code == 409  # uma por viagem


def test_validacao_da_avaliacao(app, como):
    c = como('cliente')
    i = _item(app, 'cliente@valturismo.example', 'concluida')
    for mud in ({'nota': 0}, {'nota': 6}, {'nota': True}, {'nota': '5'}, {'comentario': 'curto'}, {'passeios': 9}, {'comentario': 'Veja meu site www.exemplo.com para promoções incríveis'}, {'comentario': 'Fale comigo em @golpista para descontos grandes'}):
        assert c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': i, **mud}).status_code == 422, mud
    assert c.post('/api/cliente/avaliacoes', json={'item_id': i, 'nota': 4, 'comentario': 'Gostei bastante do passeio e da equipe.'}).status_code == 201  # notas por aspecto são opcionais


def test_nada_publico_antes_da_moderacao_e_foto_validada(app, como, anonimo):
    c, adm = como('cliente'), como('admin')
    i = _item(app, 'cliente@valturismo.example', 'concluida')
    aid = c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': i, 'comentario': 'Texto único da avaliação que aguarda moderação.'}).json['id']
    antes = anonimo.get('/api/destinos/jericoacoara/avaliacoes').json
    assert 'aguarda moderação' not in str(antes)
    assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=b'', content_type='image/jpeg').status_code == 422
    assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=b'<script>alert(1)</script>', content_type='image/jpeg').status_code == 422  # não é imagem, mesmo com o tipo certo
    assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=JPEG + b'0' * 800_000, content_type='image/jpeg').status_code in (413, 422)
    fid = int(c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=JPEG, content_type='image/jpeg').json['id'])
    url = f'/api/avaliacoes/fotos/{fid}'
    assert anonimo.get(url).status_code == 404 and como('davi').get(url).status_code == 404 and c.get(url).status_code == 200  # só o dono (e a equipe) vê antes
    for _ in range(2):
        assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=JPEG, content_type='image/jpeg').status_code == 201
    assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=JPEG, content_type='image/jpeg').status_code == 409  # máximo de 3
    assert adm.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'aprovar'}).status_code == 200
    depois = anonimo.get('/api/destinos/jericoacoara/avaliacoes').json
    mia = next(a for a in depois['avaliacoes'] if a['id'] == aid)
    assert len(mia['fotos']) == 3 and mia['autor'] == 'Carla C.' and 'email' not in mia and depois['total'] == antes['total'] + 1  # só nome e inicial
    r = anonimo.get(url)
    assert r.status_code == 200 and r.mimetype == 'image/jpeg' and r.headers['X-Content-Type-Options'] == 'nosniff'
    assert c.post(f'/api/cliente/avaliacoes/{aid}/fotos', data=JPEG, content_type='image/jpeg').status_code == 409  # publicada: sem novas fotos


def test_moderacao_permissoes_e_rejeicao(app, como, anonimo):
    c = como('cliente')
    aid = c.post('/api/cliente/avaliacoes', json={**OK, 'item_id': _item(app, 'cliente@valturismo.example', 'concluida')}).json['id']
    assert c.get('/api/painel/avaliacoes').status_code == 403 and c.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'aprovar'}).status_code == 403
    assert anonimo.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'aprovar'}).status_code == 401
    at = como('atendente')
    assert at.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'rejeitar'}).status_code == 422  # rejeitar exige motivo
    assert at.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'rejeitar', 'motivo': 'Fora do tema'}).status_code == 200
    mina = next(a for a in c.get('/api/cliente/avaliacoes').json['avaliacoes'] if a['id'] == aid)
    assert mina['status'] == 'rejeitada' and mina['motivo'] == 'Fora do tema'
    assert at.post(f'/api/painel/avaliacoes/{aid}/moderar', json={'acao': 'x'}).status_code == 422 and at.post('/api/painel/avaliacoes/99999/moderar', json={'acao': 'aprovar'}).status_code == 404
    assert c.delete(f'/api/cliente/avaliacoes/{aid}', json={}).status_code == 200 and como('davi').delete(f'/api/cliente/avaliacoes/{aid}', json={}).status_code == 404


def test_resumo_publico_do_destino(anonimo):
    j = anonimo.get('/api/destinos/jericoacoara/avaliacoes').json
    assert j['total'] and 1 <= j['media'] <= 5 and sum(j['distribuicao'].values()) == j['total'] and set(j['aspectos']) == {'hospedagem', 'atendimento', 'passeios'}
    assert anonimo.get('/api/destinos/nao-existe/avaliacoes').status_code == 404
