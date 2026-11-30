"""Propostas comerciais: validação, total, status, histórico, expiração, conversão em reserva, PDF e permissões."""
from datetime import timedelta

from backend.app.db import conexao
from backend.app.validators import hoje

IDA = (hoje() + timedelta(days=60)).isoformat()
VOLTA = (hoje() + timedelta(days=65)).isoformat()
VALIDADE = (hoje() + timedelta(days=10)).isoformat()


def corpo(app, **extra):
    with app.app_context():
        con = conexao()
        cliente = con.execute("SELECT c.id FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.email = 'cliente@valturismo.example'").fetchone()[0]
        pk = con.execute('SELECT p.slug, d.slug AS d FROM pacotes p JOIN destinos d ON d.id = p.destino_id WHERE p.ativo = 1 ORDER BY p.id LIMIT 1').fetchone()
    base = {'cliente_id': cliente, 'destino': pk['d'], 'pacote': pk['slug'], 'adultos': 2, 'criancas': 1, 'data_ida': IDA, 'data_volta': VOLTA, 'transporte': 'Aéreo',
            'hospedagem': 'Pousada', 'passeios': ['Buggy'], 'desconto_percentual': 10, 'formas_pagamento': ['pix', 'cartao'], 'validade': VALIDADE, 'condicoes': 'Entrada de 30%.',
            'itens': [{'categoria': 'pacote', 'descricao': 'Pacote', 'quantidade': 3, 'valor_unitario': 1000}, {'categoria': 'passeio', 'descricao': 'Buggy', 'quantidade': 3, 'valor_unitario': 100.5}]}
    return base | extra


def test_total_e_campos_da_proposta(app, como):
    r = como('atendente').post('/api/painel/propostas', json=corpo(app))
    assert r.status_code == 201
    p = r.json
    assert p['subtotal'] == 3301.5 and p['total'] == 2971.35 and p['desconto'] == 330.15  # (3×1000 + 3×100,50) − 10%
    assert p['status'] == 'em_elaboracao' and p['passageiros'] == 3 and p['codigo'].startswith('PRO-')
    assert p['historico'][0]['acao'] == 'criada' and [f['feito'] for f in p['fases']] == [False, True, False, False]


def test_validacao(app, como):
    c = como('atendente')
    for ruim in ({'adultos': 0}, {'adultos': 9, 'criancas': 3}, {'data_volta': (hoje() + timedelta(days=1)).isoformat()}, {'data_ida': '2020-01-01'},
                 {'validade': (hoje() - timedelta(days=1)).isoformat()}, {'validade': (hoje() + timedelta(days=90)).isoformat()}, {'desconto_percentual': 80},
                 {'formas_pagamento': ['bitcoin']}, {'formas_pagamento': []}, {'itens': []}, {'itens': [{'categoria': 'x', 'descricao': 'a', 'quantidade': 1, 'valor_unitario': 1}]},
                 {'itens': [{'categoria': 'outro', 'descricao': 'Item', 'quantidade': 1, 'valor_unitario': -5}]}, {'cliente_id': 999999}, {'destino': 'nao-existe'}, {'pacote': 'nao-existe'}):
        assert c.post('/api/painel/propostas', json=corpo(app, **ruim)).status_code == 422, ruim


def test_status_historico_e_edicao(app, como):
    c = como('atendente')
    pid = c.post('/api/painel/propostas', json=corpo(app)).json['id']
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'aprovado'}).status_code == 409  # precisa passar por enviado
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'expirado'}).status_code == 422  # expirado é automático
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'enviado'}).status_code == 200
    r = c.patch(f'/api/painel/propostas/{pid}', json=corpo(app, desconto_percentual=20, transporte='Ônibus')).json
    assert r['total'] == 2641.2
    editada = [h for h in r['historico'] if h['acao'] == 'editada'][0]['detalhe']
    assert 'Desconto: 10% → 20%' in editada and 'Transporte: Aéreo → Ônibus' in editada and 'Total:' in editada
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'em_negociacao'}).status_code == 200
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'recusado', 'motivo': 'Caro'}).json['status'] == 'recusado'
    assert c.patch(f'/api/painel/propostas/{pid}', json=corpo(app)).status_code == 409  # recusada é final
    assert [h['acao'] for h in c.get(f'/api/painel/propostas/{pid}').json['historico']][::-1][:3] == ['criada', 'status', 'editada']


def test_nao_envia_proposta_sem_valor(app, como):
    c = como('atendente')
    pid = c.post('/api/painel/propostas', json=corpo(app, itens=[{'categoria': 'outro', 'descricao': 'Cortesia', 'quantidade': 1, 'valor_unitario': 0}])).json['id']
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'enviado'}).status_code == 422


def test_expira_sozinha_e_reabre_com_nova_validade(app, como):
    c = como('atendente')
    pid = c.post('/api/painel/propostas', json=corpo(app)).json['id']
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'enviado'})
    with app.app_context():
        conexao().execute('UPDATE propostas SET validade = ? WHERE id = ?', ((hoje() - timedelta(days=1)).isoformat(), pid)); conexao().commit()
    p = c.get(f'/api/painel/propostas/{pid}').json
    assert p['status'] == 'expirado' and p['historico'][0]['autor'] == 'Sistema'
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'em_elaboracao'}).status_code == 422  # validade ainda vencida
    assert c.patch(f'/api/painel/propostas/{pid}', json=corpo(app, validade=(hoje() + timedelta(days=5)).isoformat())).status_code == 200
    assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'em_elaboracao'}).json['status'] == 'em_elaboracao'


def _aprovada(c, app, **extra):
    pid = c.post('/api/painel/propostas', json=corpo(app, **extra)).json['id']
    for s in ('enviado', 'aprovado'):
        assert c.post(f'/api/painel/propostas/{pid}/status', json={'status': s}).status_code == 200
    return pid


def test_converter_so_aprovada_e_uma_vez(app, como):
    c = como('atendente')
    pid = c.post('/api/painel/propostas', json=corpo(app)).json['id']
    assert c.post(f'/api/painel/propostas/{pid}/converter', json={}).status_code == 409  # ainda não aprovada
    pid = _aprovada(c, app)
    r = c.post(f'/api/painel/propostas/{pid}/converter', json={})
    assert r.status_code == 200 and r.json['fase'] == 'reserva' and r.json['historico'][0]['acao'] == 'convertida'
    reserva = como('admin').get('/api/reservas').json
    nova = [x for x in reserva if x['id'] == r.json['reserva_id']][0]
    assert nova['status'] == 'pendente' and nova['valor_total'] == 2971.35 and nova['pessoas'] == 3 and nova['proposta_id'] == pid
    assert c.post(f'/api/painel/propostas/{pid}/converter', json={}).status_code == 409
    assert c.patch(f'/api/painel/propostas/{pid}', json=corpo(app)).status_code == 409
    assert como('admin').delete(f'/api/painel/propostas/{pid}', json={}).status_code == 409


def test_converter_exige_pacote(app, como):
    c = como('atendente')
    pid = _aprovada(c, app, pacote=None)
    assert c.post(f'/api/painel/propostas/{pid}/converter', json={}).status_code == 422


def test_fases_e_crm_acompanham_a_proposta(app, como):
    c = como('atendente')
    with app.app_context():
        pedido = conexao().execute('SELECT o.id, o.cliente_id FROM orcamentos o WHERE o.cliente_id IS NOT NULL AND o.reserva_id IS NULL ORDER BY o.id DESC LIMIT 1').fetchone()
    pid = c.post('/api/painel/propostas', json=corpo(app, cliente_id=pedido['cliente_id'], orcamento_id=pedido['id'])).json['id']
    status_pedido = lambda: [o for o in c.get('/api/orcamentos').json if o['id'] == pedido['id']][0]['status']
    assert status_pedido() == 'em_contato'
    funil = lambda: next(e['id'] for e in c.get('/api/painel/crm/funil').json['etapas'] for o in e['itens'] if o['id'] == op)
    with app.app_context():
        op = conexao().execute('SELECT id FROM crm_oportunidades WHERE proposta_id = ?', (pid,)).fetchone()['id']
    assert funil() == 'atendimento_iniciado'
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'enviado'}); assert funil() == 'orcamento_enviado' and status_pedido() == 'orcado'
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'em_negociacao'}); assert funil() == 'negociacao'
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'aprovado'}); assert funil() == 'aguardando_pagamento'
    r = c.post(f'/api/painel/propostas/{pid}/converter', json={}).json
    assert [f['feito'] for f in r['fases']] == [True, True, True, False] and funil() == 'aguardando_pagamento'
    assert [o for o in c.get('/api/orcamentos').json if o['id'] == pedido['id']][0]['status'] == 'fechado'
    como('admin').patch(f"/api/reservas/{r['reserva_id']}/status", json={'status': 'confirmada'})
    assert funil() == 'venda_confirmada' and c.get(f'/api/painel/propostas/{pid}').json['fase'] == 'contratacao'


def test_recusar_perde_o_pedido_e_a_oportunidade(app, como):
    c = como('atendente')
    with app.app_context():
        pedido = conexao().execute('SELECT o.id, o.cliente_id FROM orcamentos o WHERE o.cliente_id IS NOT NULL AND o.reserva_id IS NULL ORDER BY o.id DESC LIMIT 1').fetchone()
    pid = c.post('/api/painel/propostas', json=corpo(app, cliente_id=pedido['cliente_id'], orcamento_id=pedido['id'])).json['id']
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'enviado'})
    c.post(f'/api/painel/propostas/{pid}/status', json={'status': 'recusado', 'motivo': 'Fechou com outra agência'})
    assert [o for o in c.get('/api/orcamentos').json if o['id'] == pedido['id']][0]['status'] == 'perdido'
    with app.app_context():
        assert conexao().execute('SELECT etapa FROM crm_oportunidades WHERE proposta_id = ?', (pid,)).fetchone()['etapa'] == 'oportunidade_perdida'


def test_pdf(app, como):
    r = como('atendente').get('/api/painel/propostas/1/pdf')
    assert r.status_code == 200 and r.mimetype == 'application/pdf' and r.data.startswith(b'%PDF') and 'PRO-' in r.headers['Content-Disposition']


def test_permissoes_e_excluir(app, como, anonimo):
    assert anonimo.get('/api/painel/propostas').status_code == 401
    assert como('cliente').get('/api/painel/propostas').status_code == 403
    assert como('cliente').get('/api/painel/propostas/1/pdf').status_code == 403
    assert como('cliente').post('/api/painel/propostas', json=corpo(app)).status_code == 403
    at = como('atendente')
    pid = at.post('/api/painel/propostas', json=corpo(app)).json['id']
    assert at.delete(f'/api/painel/propostas/{pid}', json={}).status_code == 403  # excluir é só do administrador
    assert como('admin').delete(f'/api/painel/propostas/{pid}', json={}).status_code == 200
    assert at.get(f'/api/painel/propostas/{pid}').status_code == 404


def test_demonstracao_cobre_os_seis_status(app, como):
    lista = como('admin').get('/api/painel/propostas').json
    assert {p['status'] for p in lista} == {'em_elaboracao', 'enviado', 'em_negociacao', 'aprovado', 'recusado', 'expirado'}
    assert {p['fase'] for p in lista} == {'orcamento', 'reserva', 'contratacao'}
    assert como('admin').get('/api/painel/propostas/resumo').json['total'] == len(lista)
