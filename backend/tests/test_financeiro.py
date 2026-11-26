"""Financeiro demonstrativo: indicadores, filtros, baixa, parcelamento, integração com reservas, fluxo de caixa, exportação e permissões."""
from datetime import timedelta

from backend.app.db import conexao
from backend.app.validators import hoje

from .conftest import primeira_saida

HOJE = hoje().isoformat()


def lanc(**extra):
    return {'tipo': 'pagar', 'categoria': 'operacional', 'descricao': 'Conta de teste', 'valor': 1000, 'competencia': HOJE, 'vencimento': HOJE} | extra


def ind(c, qs=''):
    return c.get('/api/painel/financeiro/indicadores' + qs).json['indicadores']


def test_demonstracao_diferencia_faturamento_recebimento_e_lucro(app, como):
    i = ind(como('admin'))
    assert i['faturamento_bruto'] > 0 and i['vencido'] > 0 and i['pendente'] > 0 and i['a_pagar_vencido'] > 0
    assert round(i['receita_liquida'], 2) == round(i['faturamento_bruto'] + i['receitas_extras'] - i['descontos'] - i['reembolsos'], 2)
    assert round(i['lucro_estimado'], 2) == round(i['receita_liquida'] - i['despesas'], 2)
    assert i['recebido'] != i['faturamento_bruto'] and i['lucro_estimado'] != i['recebido']  # três números diferentes


def test_lancamentos_de_todos_os_tipos_existem(app, como):
    cats = {l['categoria'] for l in como('admin').get('/api/painel/financeiro/lancamentos').json}
    assert {'venda', 'receita_extra', 'desconto', 'comissao', 'reembolso', 'fornecedor', 'operacional', 'marketing', 'imposto', 'salario'} <= cats
    assert como('admin').get('/api/painel/financeiro/parcelamentos').json


def test_filtros_por_periodo_cliente_pacote_e_responsavel(app, como):
    c = como('admin')
    tudo = ind(c)['faturamento_bruto']
    assert ind(c, '?de=2099-01-01')['faturamento_bruto'] == 0
    jan = ind(c, '?de=2026-01-01&ate=2026-01-31')['faturamento_bruto']
    assert 0 < jan < tudo
    com = c.get('/api/painel/financeiro/lancamentos?categorias=comissao').json
    resp = com[0]['responsavel_id']
    so = c.get(f'/api/painel/financeiro/lancamentos?responsavel_id={resp}').json
    assert so and all(l['responsavel_id'] == resp for l in so)
    venda = next(l for l in c.get('/api/painel/financeiro/lancamentos?categorias=venda').json if l['cliente_id'] and l['pacote_id'])
    achou = c.get(f"/api/painel/financeiro/lancamentos?cliente_id={venda['cliente_id']}&pacote_id={venda['pacote_id']}").json
    assert achou and all(l['cliente_id'] == venda['cliente_id'] and l['pacote_id'] == venda['pacote_id'] for l in achou)
    assert c.get('/api/painel/financeiro/lancamentos?de=ontem').status_code == 422
    assert c.get('/api/painel/financeiro/lancamentos?cliente_id=abc').status_code == 422


def test_criar_baixar_estornar_cancelar(app, como):
    c = como('admin')
    antes = ind(c)
    r = c.post('/api/painel/financeiro/lancamentos', json=lanc(valor=250.5))
    assert r.status_code == 201 and r.json['situacao'] == 'pendente' and r.json['valor'] == 250.5
    lid = r.json['id']
    assert ind(c)['despesas'] == round(antes['despesas'] + 250.5, 2) and ind(c)['pago'] == antes['pago']
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/baixar', json={'forma': 'bitcoin'}).status_code == 422
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/baixar', json={'forma': 'pix', 'pago_em': '2099-01-01'}).status_code == 422
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/baixar', json={'forma': 'pix'}).json['situacao'] == 'pago'
    assert ind(c)['pago'] == round(antes['pago'] + 250.5, 2)
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/baixar', json={'forma': 'pix'}).status_code == 409
    assert c.patch(f'/api/painel/financeiro/lancamentos/{lid}', json={'valor': 1}).status_code == 409  # pago não edita
    assert c.delete(f'/api/painel/financeiro/lancamentos/{lid}', json={}).status_code == 409
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/estornar', json={}).json['situacao'] == 'pendente'
    assert c.patch(f'/api/painel/financeiro/lancamentos/{lid}', json={'valor': 100}).json['valor'] == 100
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/cancelar', json={}).json['situacao'] == 'cancelado'
    assert ind(c)['despesas'] == antes['despesas']  # cancelado não entra na conta
    assert c.delete(f'/api/painel/financeiro/lancamentos/{lid}', json={}).status_code == 200


def test_vencido_e_validacao(app, como):
    c = como('admin')
    ontem = (hoje() - timedelta(days=3)).isoformat()
    assert c.post('/api/painel/financeiro/lancamentos', json=lanc(vencimento=ontem)).json['situacao'] == 'vencido'
    for ruim in ({'valor': 0}, {'valor': -5}, {'valor': 'x'}, {'categoria': 'venda'}, {'tipo': 'nada'}, {'vencimento': '31/12/2026'}, {'cliente_id': 999999}, {'descricao': 'a'}, {'responsavel_id': 3}):
        assert c.post('/api/painel/financeiro/lancamentos', json=lanc(**ruim)).status_code == 422, ruim


def test_desconto_abate_a_receita_sem_mexer_no_caixa(app, como):
    c = como('admin')
    antes = ind(c)
    d = c.post('/api/painel/financeiro/lancamentos', json=lanc(tipo='desconto', categoria='desconto', valor=100)).json
    assert d['situacao'] == 'pago'
    depois = ind(c)
    assert depois['descontos'] == antes['descontos'] + 100 and depois['receita_liquida'] == antes['receita_liquida'] - 100
    assert depois['recebido'] == antes['recebido'] and depois['pago'] == antes['pago']
    assert c.post(f"/api/painel/financeiro/lancamentos/{d['id']}/baixar", json={'forma': 'pix'}).status_code == 409


def test_parcelamento_divide_sem_perder_centavos(app, como):
    c = como('admin')
    lid = c.post('/api/painel/financeiro/lancamentos', json=lanc(tipo='receber', categoria='receita_extra', valor=100, vencimento=(hoje() + timedelta(days=5)).isoformat())).json['id']
    g = c.post(f'/api/painel/financeiro/lancamentos/{lid}/parcelar', json={'parcelas': 3, 'primeiro_vencimento': (hoje() + timedelta(days=5)).isoformat()})
    assert g.status_code == 201 and g.json['parcelas'] == 3 and round(g.json['total'], 2) == 100 and [p['valor'] for p in g.json['itens']] == [33.33, 33.33, 33.34]
    assert len({p['vencimento'][:7] for p in g.json['itens']}) == 3  # uma por mês
    assert c.post(f"/api/painel/financeiro/lancamentos/{g.json['itens'][0]['id']}/parcelar", json={'parcelas': 2, 'primeiro_vencimento': HOJE}).status_code == 409
    assert c.post(f'/api/painel/financeiro/lancamentos/{lid}/parcelar', json={'parcelas': 2, 'primeiro_vencimento': HOJE}).status_code == 404
    pid = g.json['itens'][0]['id']
    assert c.post(f'/api/painel/financeiro/lancamentos/{pid}/baixar', json={'forma': 'pix'}).json['situacao'] == 'pago'
    assert c.get('/api/painel/financeiro/parcelamentos').json[0]['pagas'] >= 1
    assert c.post(f'/api/painel/financeiro/lancamentos/{pid}/parcelar', json={'parcelas': 1, 'primeiro_vencimento': HOJE}).status_code == 422


def test_reserva_gera_venda_pagamento_quita_e_cancelamento_reembolsa(app, como):
    c, adm = como('davi'), como('admin')
    r = c.post('/api/reservas', json={'pessoas': 2, 'itens': [{'pacote': 'jericoacoara', 'saida_id': primeira_saida(c)['id']}]})
    assert r.status_code == 201, r.json
    rid, total = r.json['id'], r.json['valor_total']
    venda = lambda: [l for l in adm.get('/api/painel/financeiro/lancamentos?categorias=venda').json if l['reserva_id'] == rid][0]
    assert venda()['situacao'] == 'pendente' and venda()['valor'] == total
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 201
    adm_pag = [p for p in adm.get('/api/painel/financeiro').json['pagamentos'] if p['reserva_id'] == rid][0]
    adm.patch(f"/api/painel/financeiro/{adm_pag['id']}", json={'status': 'aprovado'}) if adm_pag['status'] == 'pendente' else None
    assert venda()['situacao'] == 'pago'
    assert c.post(f'/api/reservas/{rid}/cancelar', json={}).json['status'] == 'cancelada'
    assert venda()['situacao'] == 'pago'  # o faturamento já aconteceu...
    reemb = [l for l in adm.get('/api/painel/financeiro/lancamentos?categorias=reembolso').json if l['reserva_id'] == rid]
    assert len(reemb) == 1 and reemb[0]['valor'] == total and reemb[0]['situacao'] == 'pendente'  # ...e o reembolso abate a receita líquida


def test_reserva_cancelada_sem_pagamento_cancela_a_venda_e_excluir_limpa(app, como):
    c, adm = como('davi'), como('admin')
    rid = c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': primeira_saida(c)['id']}]}).json['id']
    c.post(f'/api/reservas/{rid}/cancelar', json={})
    vendas = [l for l in adm.get('/api/painel/financeiro/lancamentos?categorias=venda').json if l['reserva_id'] == rid]
    assert [v['situacao'] for v in vendas] == ['cancelado']
    assert adm.delete(f'/api/painel/reservas/{rid}', json={}).status_code == 200
    assert not [l for l in adm.get('/api/painel/financeiro/lancamentos').json if l['reserva_id'] == rid]


def test_fluxo_de_caixa(app, como):
    f = como('admin').get('/api/painel/financeiro/fluxo').json
    assert len(f['meses']) == 8 and sum(m['projetado'] for m in f['meses']) == 2
    atual = [m for m in f['meses'] if m['mes'] == HOJE[:7]][0]
    assert atual['entradas'] + atual['entradas_previstas'] > 0
    anterior = None
    for m in f['meses']:
        esperado = (anterior if anterior is not None else f['saldo_inicial']) + m['entradas'] - m['saidas'] + ((m['entradas_previstas'] - m['saidas_previstas']) if m['mes'] >= HOJE[:7] else 0)
        assert round(m['saldo'], 2) == round(esperado, 2)
        anterior = m['saldo']


def test_exportacao_excel_e_pdf(app, como):
    c = como('admin')
    for nome in ('resumo', 'receber', 'pagar', 'descontos_reembolsos', 'comissoes', 'parcelamentos', 'fluxo'):
        x = c.get(f'/api/painel/financeiro/exportar/{nome}.xlsx')
        assert x.status_code == 200 and x.data[:2] == b'PK' and 'spreadsheetml' in x.mimetype
        p = c.get(f'/api/painel/financeiro/exportar/{nome}.pdf?de=2026-01-01')
        assert p.status_code == 200 and p.data.startswith(b'%PDF')
    from io import BytesIO
    from openpyxl import load_workbook
    ws = load_workbook(BytesIO(c.get('/api/painel/financeiro/exportar/receber.xlsx').data)).active
    assert ws['A1'].value.startswith('ValTurismos') and ws.cell(5, 1).value == 'Nº' and isinstance(ws.cell(6, 11).value, (int, float))  # valor numérico, dá para somar
    assert c.get('/api/painel/financeiro/exportar/receber.csv').status_code == 422
    assert c.get('/api/painel/financeiro/exportar/xyz.pdf').status_code == 422


def test_permissoes(app, como, anonimo):
    assert anonimo.get('/api/painel/financeiro/indicadores').status_code == 401
    for papel in ('cliente', 'atendente'):
        c = como(papel)
        assert c.get('/api/painel/financeiro/indicadores').status_code == 403
        assert c.get('/api/painel/financeiro/exportar/resumo.pdf').status_code == 403
        assert c.post('/api/painel/financeiro/lancamentos', json=lanc()).status_code == 403
