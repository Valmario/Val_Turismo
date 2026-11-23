from datetime import date, timedelta

from .conftest import primeira_saida


def reservar(c, **extra):
    s = primeira_saida(c)
    corpo = {'pessoas': 2, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}], **extra}
    return c.post('/api/reservas', json=corpo), s


def test_reserva_simples_calcula_total_e_baixa_vagas(como):
    c = como('davi')
    r, s = reservar(c)
    assert r.status_code == 201 and r.json['valor_total_centavos'] == 4580 * 100 and r.json['status'] == 'pendente'  # 2 pessoas pagam o valor para casal
    assert primeira_saida(c)['vagas_disponiveis'] == s['vagas_disponiveis'] - 2


def test_combo_aplica_10_e_20_por_cento(como):
    c = como('davi')
    dois = c.post('/api/reservas', json={'pessoas': 1, 'plano': 'Xodó', 'itens': [{'pacote': 'guaramiranga'}, {'pacote': 'salvador'}]}).json
    assert dois['desconto_percentual'] == 10 and dois['valor_total_centavos'] == (1190 + 2790) * 90
    tres = c.post('/api/reservas', json={'pessoas': 2, 'plano': 'Xodó', 'itens': [{'pacote': 'jericoacoara'}, {'pacote': 'canoa-quebrada'}, {'pacote': 'fortaleza'}]}).json
    assert tres['desconto_percentual'] == 20 and tres['valor_total_centavos'] == (2490 + 1690 + 1890) * 80 * 2


def test_regras_do_combo(como):
    c = como('davi')
    um = {'pessoas': 1, 'plano': 'Xodó', 'itens': [{'pacote': 'salvador'}]}
    assert c.post('/api/reservas', json=um).status_code == 422
    repetido = {'pessoas': 1, 'plano': 'Xodó', 'itens': [{'pacote': 'salvador'}, {'pacote': 'salvador'}]}
    assert c.post('/api/reservas', json=repetido).status_code == 422
    assert c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'salvador'}, {'pacote': 'gramado'}]}).status_code == 422
    assert c.post('/api/reservas', json={'pessoas': 1, 'plano': 'Inexistente', 'itens': [{'pacote': 'salvador'}, {'pacote': 'gramado'}]}).status_code == 422


def test_validacoes_de_reserva(como):
    c = como('davi')
    s = primeira_saida(c)
    item = {'pacote': 'jericoacoara', 'saida_id': s['id']}
    amanha = (date.today() + timedelta(days=1)).isoformat()
    longe = (date.today() + timedelta(days=400)).isoformat()
    ok = (date.today() + timedelta(days=30)).isoformat()
    for corpo in ({'pessoas': 0, 'itens': [item]}, {'pessoas': 11, 'itens': [item]}, {'pessoas': '2', 'itens': [item]},
                  {'pessoas': 1, 'itens': []}, {'pessoas': 1, 'itens': ['x']},
                  {'pessoas': 1, 'itens': [{'pacote': 'jericoacoara'}]},
                  {'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'data_desejada': amanha}]},
                  {'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'data_desejada': longe}]},
                  {'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'data_desejada': '31/12/2026'}]},
                  {'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id'], 'data_desejada': ok}]},
                  {'pessoas': 1, 'itens': [{'pacote': 'fortaleza', 'saida_id': s['id']}]},  # saída de outro pacote
                  {'pessoas': 1, 'itens': [{'pacote': 'nao-existe', 'data_desejada': ok}]}):
        assert c.post('/api/reservas', json=corpo).status_code == 422, corpo
    assert c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'data_desejada': ok}]}).status_code == 201


def test_vagas_esgotadas_e_cancelamento_devolve(como):
    c = como('davi')
    s = primeira_saida(c)
    for _ in range(s['vagas_disponiveis'] // 5):
        assert c.post('/api/reservas', json={'pessoas': 5, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]}).status_code == 201
    sobra = primeira_saida(c)
    assert c.post('/api/reservas', json={'pessoas': 5, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]}).status_code in (201, 409)
    r = c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]})
    if r.status_code == 201:
        antes = [x for x in c.get('/api/pacotes/jericoacoara/saidas').json if x['id'] == s['id']]
        assert c.post(f"/api/reservas/{r.json['id']}/cancelar", json={}).json['status'] == 'cancelada'
        depois = [x for x in c.get('/api/pacotes/jericoacoara/saidas').json if x['id'] == s['id']]
        assert depois and depois[0]['vagas_disponiveis'] == (antes[0]['vagas_disponiveis'] if antes else 0) + 1


def test_vagas_nunca_ficam_negativas(como, app):
    c = como('davi')
    s = primeira_saida(c)
    restantes = s['vagas_disponiveis']
    while restantes > 0:
        n = min(restantes, 10)
        assert c.post('/api/reservas', json={'pessoas': n, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]}).status_code == 201
        restantes -= n
    r = c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]})
    assert r.status_code == 409 and r.json['erro']['codigo'] == 'conflito'


def test_pix_confirma_a_reserva(como):
    c = como('davi')
    rid = reservar(c)[0].json['id']
    p = c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'})
    assert p.status_code == 201 and p.json['status'] == 'aprovado' and p.json['codigo_transacao'].startswith('SIM-')
    assert c.get(f'/api/reservas/{rid}').json['status'] == 'confirmada'
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 409  # já confirmada


def test_cartao_valida_e_nao_guarda_dados_sensiveis(como, app):
    c = como('davi')
    rid = reservar(c)[0].json['id']
    cartao = {'numero': '4242 4242 4242 4242', 'validade': '12/40', 'cvv': '123', 'nome': 'DAVI DEMO'}
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'cartao', 'cartao': {**cartao, 'numero': '4242424242424241'}}).status_code == 422
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'cartao', 'cartao': {**cartao, 'validade': '01/20'}}).status_code == 422
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'cartao'}).status_code == 422
    p = c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'cartao', 'cartao': cartao})
    assert p.status_code == 201 and p.json['cartao_final'] == '4242'
    assert '4242424242424242' not in str(p.json) and 'cvv' not in str(p.json)
    import sqlite3
    banco = sqlite3.connect(app.config['DATABASE']).execute('SELECT * FROM pagamentos').fetchall()
    assert '4242424242424242' not in str(banco) and '123' not in [str(x) for row in banco for x in row if x == '123']


def test_cartao_final_0000_e_recusado_e_permite_nova_tentativa(como):
    c = como('davi')
    rid = reservar(c)[0].json['id']
    recusado = c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'cartao', 'cartao': {'numero': '4000000000020000', 'validade': '12/40', 'cvv': '123', 'nome': 'DAVI DEMO'}})
    # cartão de teste que passa no Luhn e termina em 0000, que a simulação recusa
    assert recusado.status_code == 201 and recusado.json['status'] == 'recusado'
    assert c.get(f'/api/reservas/{rid}').json['status'] == 'pendente'
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).json['status'] == 'aprovado'


def test_boleto_fica_pendente_ate_a_equipe_resolver(como):
    c, equipe = como('davi'), como('atendente')
    rid = reservar(c)[0].json['id']
    p = c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'boleto'}).json
    assert p['status'] == 'pendente' and c.get(f'/api/reservas/{rid}').json['status'] == 'pendente'
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 409
    assert c.patch(f"/api/pagamentos/{p['id']}", json={'status': 'aprovado'}).status_code == 403
    assert equipe.patch(f"/api/pagamentos/{p['id']}", json={'status': 'aprovado'}).json['status'] == 'aprovado'
    assert c.get(f'/api/reservas/{rid}').json['status'] == 'confirmada'


def test_cancelar_reserva_paga_estorna(como):
    c = como('davi')
    rid = reservar(c)[0].json['id']
    c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'})
    assert c.post(f'/api/reservas/{rid}/cancelar', json={}).json['status'] == 'cancelada'
    assert c.get(f'/api/reservas/{rid}/pagamentos').json[0]['status'] == 'estornado'
    assert c.post(f'/api/reservas/{rid}/cancelar', json={}).status_code == 409  # não cancela duas vezes


def test_cliente_nao_paga_reserva_de_outro(como):
    rid = reservar(como('davi'))[0].json['id']
    assert como('cliente').post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 404
    assert como('cliente').get(f'/api/reservas/{rid}/pagamentos').status_code == 404


def test_transicoes_de_status_da_equipe(como):
    c, equipe = como('davi'), como('atendente')
    rid = reservar(c)[0].json['id']
    assert equipe.patch(f'/api/reservas/{rid}/status', json={'status': 'concluida'}).status_code == 409  # pendente -> concluída não vale
    assert equipe.patch(f'/api/reservas/{rid}/status', json={'status': 'confirmada'}).json['status'] == 'confirmada'
    assert equipe.patch(f'/api/reservas/{rid}/status', json={'status': 'concluida'}).json['status'] == 'concluida'
    assert equipe.patch(f'/api/reservas/{rid}/status', json={'status': 'banana'}).status_code == 422


def test_planos_limitam_os_destinos_por_perfil(como):
    c = como('davi')
    areia = lambda *slugs: c.post('/api/reservas', json={'pessoas': 1, 'plano': 'Pé na Areia', 'itens': [{'pacote': x} for x in slugs]})
    estrada = lambda *slugs: c.post('/api/reservas', json={'pessoas': 1, 'plano': 'Pé na Estrada', 'itens': [{'pacote': x} for x in slugs]})
    assert areia('maragogi', 'salvador').status_code == 201
    r = areia('maragogi', 'gramado')
    assert r.status_code == 422 and 'itens[1]' in r.json['erro']['campos']
    assert estrada('gramado', 'bonito', 'guaramiranga').json['desconto_percentual'] == 20
    assert estrada('gramado', 'maragogi').status_code == 422
    assert c.post('/api/reservas', json={'pessoas': 1, 'plano': 'Xodó', 'itens': [{'pacote': 'maragogi'}, {'pacote': 'gramado'}]}).status_code == 201  # Xodó: todos
