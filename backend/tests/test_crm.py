"""CRM: cadastro, classificação, funil ligado a orçamentos/reservas/pagamentos, contatos, lembretes, conversão e permissões."""
from datetime import timedelta

from backend.app.validators import hoje

from .conftest import primeira_saida

ETAPAS = ['novo_contato', 'atendimento_iniciado', 'orcamento_enviado', 'negociacao', 'aguardando_pagamento', 'venda_confirmada', 'oportunidade_perdida']


def _op(c, titulo):
    ops = [o for e in c.get('/api/painel/crm/funil').json['etapas'] for o in e['itens']]
    return next(o for o in ops if titulo in o['titulo'])


def test_permissoes_do_crm(como, anonimo):
    assert anonimo.get('/api/painel/crm/funil').status_code == 401 and como('cliente').get('/api/painel/crm/funil').status_code == 403
    eq = como('atendente')
    assert eq.get('/api/painel/crm/funil').status_code == 200
    assert eq.delete('/api/painel/crm/oportunidades/1', json={}).status_code == 403 and eq.delete('/api/painel/crm/contatos/1', json={}).status_code == 403
    assert [e['id'] for e in como('admin').get('/api/painel/crm/funil').json['etapas']] == ETAPAS


def test_cadastro_e_classificacao(como):
    adm = como('admin')
    novo = adm.post('/api/painel/crm/clientes', json={'nome': 'Teste CRM', 'email': 'teste.crm@demo.valturismo.example', 'telefone': '85999990000', 'cidade': 'Fortaleza', 'estado': 'ce',
                                                      'cpf': 'DEMO-9999', 'whatsapp': '(85) 99999-0000', 'preferencias': 'praia, família', 'observacoes': 'Anotação interna'})
    assert novo.status_code == 201 and novo.json['classe'] == 'potencial' and novo.json['senha_gerada'] and novo.json['estado'] == 'CE' and novo.json['whatsapp'] == '85999990000'
    cid = novo.json['id']
    assert adm.post('/api/painel/crm/clientes', json={'nome': 'X', 'email': 'a@b.c', 'telefone': '1', 'estado': 'XX', 'cpf': '<b>'}).json['erro']['campos'].keys() >= {'estado', 'cpf'}
    assert adm.post('/api/painel/crm/clientes', json={'nome': 'Outro', 'email': 'teste.crm@demo.valturismo.example', 'telefone': '85999990001'}).status_code == 409
    assert adm.patch(f'/api/painel/crm/clientes/{cid}', json={'preferencias': 'serra', 'cidade': 'Sobral'}).json['preferencias'] == 'serra'
    lista = adm.get('/api/painel/crm/clientes?classe=potencial&estado=CE&q=teste.crm').json
    assert [c['id'] for c in lista['clientes']] == [cid] and set(lista['contagem']) == {'potencial', 'ativo', 'recorrente', 'inativo'}
    assert adm.get('/api/painel/crm/clientes?classe=vip').status_code == 422
    # o atendente edita contato e CRM, mas não o nome
    eq = como('atendente')
    assert eq.patch(f'/api/painel/crm/clientes/{cid}', json={'nome': 'Trocado', 'observacoes': 'nova nota'}).json['nome'] == 'Teste CRM'
    cats = {c['classe'] for c in adm.get('/api/painel/crm/clientes').json['clientes']}
    assert cats == {'potencial', 'ativo', 'recorrente', 'inativo'}  # os dados de demonstração cobrem as quatro classes
    # cliente com histórico no CRM não é excluído; um recém-criado sem nada, sim
    adm.post(f'/api/painel/crm/clientes/{cid}/contatos', json={'tipo': 'contato', 'canal': 'telefone', 'resumo': 'Primeiro contato'})
    assert adm.delete(f'/api/painel/clientes/{cid}', json={}).status_code == 409


def test_funil_acompanha_orcamento_reserva_e_pagamento(como):
    adm, cli = como('admin'), como('cliente')
    pedido = cli.post('/api/orcamentos', json={'servico': 'roteiro', 'nome': 'Carla', 'telefone': '85900000003', 'pessoas': 2, 'destino': 'gramado', 'mensagem': 'x'}).json['id']
    op = _op(adm, f'pedido #{pedido}')
    assert op['etapa'] == 'novo_contato' and op['cliente'] == 'Carla Cliente' and op['destino'] == 'Gramado'
    adm.patch(f'/api/orcamentos/{pedido}', json={'status': 'em_contato'})
    assert _op(adm, f'pedido #{pedido}')['etapa'] == 'atendimento_iniciado'
    adm.patch(f'/api/orcamentos/{pedido}', json={'status': 'orcado', 'valor_estimado': 5400})
    op = _op(adm, f'pedido #{pedido}')
    assert op['etapa'] == 'orcamento_enviado' and op['valor'] == 5400
    # a equipe leva a oportunidade para negociação; um status anterior do pedido não a faz recuar
    assert adm.patch(f"/api/painel/crm/oportunidades/{op['id']}", json={'etapa': 'negociacao'}).json['etapa'] == 'negociacao'
    adm.patch(f'/api/orcamentos/{pedido}', json={'resposta': 'segue a proposta'})
    assert _op(adm, f'pedido #{pedido}')['etapa'] == 'negociacao'
    # gerar a reserva: uma única oportunidade, aguardando pagamento; pagar confirma a venda
    r = adm.post(f'/api/orcamentos/{pedido}/reserva', json={'cliente_email': 'cliente@valturismo.example', 'data_desejada': (hoje() + timedelta(days=40)).isoformat()})
    assert r.status_code == 201, r.json
    rid = r.json['reserva']['id']
    ops = [o for e in adm.get('/api/painel/crm/funil').json['etapas'] for o in e['itens'] if o['reserva_id'] == rid]
    assert len(ops) == 1 and ops[0]['etapa'] == 'aguardando_pagamento' and ops[0]['orcamento_id'] == pedido
    assert cli.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 201
    op = _op(adm, f'pedido #{pedido}')
    assert op['etapa'] == 'venda_confirmada' and op['fechado_em']
    # cancelar a reserva paga vira oportunidade perdida, com motivo
    assert adm.patch(f'/api/reservas/{rid}/status', json={'status': 'cancelada'}).status_code == 200
    op = _op(adm, f'pedido #{pedido}')
    assert op['etapa'] == 'oportunidade_perdida' and op['motivo_perda'] == 'Reserva cancelada'


def test_reserva_direta_do_cliente_vira_oportunidade(como):
    adm, cli = como('admin'), como('davi')
    saida = primeira_saida(cli)
    rid = cli.post('/api/reservas', json={'pessoas': 2, 'itens': [{'pacote': 'jericoacoara', 'saida_id': saida['id']}]}).json['id']
    op = next(o for e in adm.get('/api/painel/crm/funil').json['etapas'] for o in e['itens'] if o['reserva_id'] == rid)
    assert op['etapa'] == 'aguardando_pagamento' and op['valor'] > 0
    # excluir a reserva pendente fecha a oportunidade como perdida
    assert adm.delete(f'/api/painel/reservas/{rid}', json={}).status_code == 200
    op = _op(adm, f'Reserva #{rid}')
    assert op['etapa'] == 'oportunidade_perdida' and op['motivo_perda'] == 'Reserva excluída'


def test_oportunidade_manual_perda_exige_motivo_e_historico(como):
    adm = como('admin')
    cid = adm.get('/api/painel/crm/clientes?classe=potencial').json['clientes'][0]['id']
    r = adm.post('/api/painel/crm/oportunidades', json={'cliente_id': cid, 'titulo': 'Lua de mel em Gramado', 'valor': 8000, 'origem': 'indicacao', 'destino': 'gramado'})
    assert r.status_code == 201 and r.json['etapa'] == 'novo_contato'
    oid = r.json['id']
    assert adm.patch(f'/api/painel/crm/oportunidades/{oid}', json={'etapa': 'oportunidade_perdida'}).status_code == 422
    assert adm.patch(f'/api/painel/crm/oportunidades/{oid}', json={'etapa': 'inexistente'}).status_code == 422
    assert adm.post('/api/painel/crm/oportunidades', json={'cliente_id': cid, 'titulo': 'ab', 'valor': -1, 'origem': 'x'}).status_code == 422
    # um contato registrado inicia o atendimento
    assert adm.post(f'/api/painel/crm/clientes/{cid}/contatos', json={'tipo': 'contato', 'canal': 'whatsapp', 'resumo': 'Pediu valores', 'oportunidade_id': oid}).status_code == 201
    assert _op(adm, 'Lua de mel')['etapa'] == 'atendimento_iniciado'
    perdida = adm.patch(f'/api/painel/crm/oportunidades/{oid}', json={'etapa': 'oportunidade_perdida', 'motivo_perda': 'Adiou a viagem'}).json
    assert perdida['etapa'] == 'oportunidade_perdida' and perdida['fechado_em']
    ficha = adm.get(f'/api/painel/crm/clientes/{cid}').json
    assert any(o['id'] == oid for o in ficha['oportunidades']) and ficha['contatos'][0]['resumo'] == 'Pediu valores'
    assert adm.delete(f'/api/painel/crm/oportunidades/{oid}', json={}).status_code == 200


def test_pedido_perdido_pela_oportunidade_atualiza_o_orcamento(como):
    adm, cli = como('admin'), como('cliente')
    pedido = cli.post('/api/orcamentos', json={'servico': 'hospedagem', 'nome': 'Carla', 'telefone': '85900000003', 'pessoas': 2, 'noites': 3}).json['id']
    op = _op(adm, f'pedido #{pedido}')
    adm.patch(f"/api/painel/crm/oportunidades/{op['id']}", json={'etapa': 'oportunidade_perdida', 'motivo_perda': 'Escolheu outra agência'})
    assert next(o for o in adm.get('/api/orcamentos').json if o['id'] == pedido)['status'] == 'perdido'


def test_lembretes(como):
    adm = como('admin')
    cid = adm.get('/api/painel/crm/clientes').json['clientes'][0]['id']
    ontem, amanha = (hoje() - timedelta(days=1)).isoformat(), (hoje() + timedelta(days=1)).isoformat()
    a = adm.post('/api/painel/crm/lembretes', json={'cliente_id': cid, 'titulo': 'Retornar ligação', 'vencimento': ontem}).json
    b = adm.post('/api/painel/crm/lembretes', json={'cliente_id': cid, 'titulo': 'Enviar proposta', 'vencimento': amanha}).json
    assert a['atrasado'] and not b['atrasado'] and not a['feito']
    assert a['id'] in [x['id'] for x in adm.get('/api/painel/crm/lembretes?estado=atrasados').json] and b['id'] not in [x['id'] for x in adm.get('/api/painel/crm/lembretes?estado=atrasados').json]
    assert adm.patch(f"/api/painel/crm/lembretes/{a['id']}", json={'feito': True}).json['feito'] is True
    assert a['id'] in [x['id'] for x in adm.get('/api/painel/crm/lembretes?estado=feitos').json]
    assert adm.post('/api/painel/crm/lembretes', json={'cliente_id': cid, 'titulo': 'x', 'vencimento': '31/12'}).status_code == 422
    assert adm.get('/api/painel/crm/lembretes?estado=nunca').status_code == 422
    assert como('atendente').delete(f"/api/painel/crm/lembretes/{b['id']}", json={}).status_code == 200


def test_relatorio_de_conversao(como):
    adm = como('admin')
    r = adm.get('/api/painel/crm/conversao').json
    assert r['total'] == r['vendas'] + r['perdidas'] + r['abertas'] and r['taxa_conversao'] == round(100 * r['vendas'] / r['total'], 1)
    quedas = [e['alcancaram'] for e in r['etapas']]
    assert quedas[0] == r['total'] and quedas == sorted(quedas, reverse=True) and quedas[-1] == r['vendas']  # funil nunca sobe
    assert len(r['meses']) == 12 and sum(r['mensal']['criadas']) <= r['total'] and r['linhas'] and r['por_origem'] and r['motivos_perda']
    assert sum(x['oportunidades'] for x in r['por_origem']) == r['total']
    futuro = adm.get(f"/api/painel/crm/conversao?de={(hoje() + timedelta(days=1)).isoformat()}").json
    assert futuro['total'] == 0 and futuro['taxa_conversao'] == 0
    uma = adm.get('/api/painel/crm/conversao?origem=whatsapp').json
    assert 0 < uma['total'] < r['total']
    assert adm.get('/api/painel/crm/conversao?de=ontem').status_code == 422 and adm.get('/api/painel/crm/conversao?origem=tv').status_code == 422
    res = adm.get('/api/painel/crm/resumo').json
    assert res['oportunidades_abertas'] == r['abertas'] and sum(res['classes'].values()) == len(adm.get('/api/painel/crm/clientes').json['clientes'])
