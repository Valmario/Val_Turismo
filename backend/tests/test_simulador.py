from datetime import date, timedelta

from .conftest import primeira_saida

FUTURO = lambda n: (date.today() + timedelta(days=n)).isoformat()


def busca(c, **mudar):
    s = primeira_saida(c)
    d = {'origem': 'Fortaleza', 'destino': 'jericoacoara', 'ida': s['data'], 'volta': (date.fromisoformat(s['data']) + timedelta(days=4)).isoformat(),
         'adultos': 2, 'criancas': 0, 'idades': [], 'hospedagem': 'indiferente', 'transporte': 'indiferente', 'orcamento': 6000}
    d.update(mudar)
    return c.post('/api/simulacao', json=d)


def test_acha_pacote_do_banco_na_data_e_soma_o_estimado(anonimo):
    r = busca(anonimo).json
    p = r['resultados'][0]
    assert p['slug'] == 'jericoacoara' and p['confere']['data'] and p['saida']['data'] == primeira_saida(anonimo)['data']
    assert p['total_pacote'] == 4580  # casal: 2 adultos, preço do catálogo
    assert [l['item'] for l in p['estimativa']['linhas']] == ['Transporte', 'Hospedagem', 'Alimentação', 'Passeios', 'Outros gastos']
    assert sum(l['valor'] for l in p['estimativa']['linhas']) == p['estimativa']['total']
    assert sum(l['valor'] for l in p['estimativa']['linhas'] if l['origem'] == 'pacote') == 4580  # a divisão não inventa nem perde valor
    assert 'Não são cotações' in r['aviso'] and r['livre']['total'] > 0


def test_criancas_menores_de_6_nao_pagam_e_idade_conta(anonimo):
    base = busca(anonimo, adultos=2).json['resultados'][0]['total_pacote']
    com_bebe = busca(anonimo, criancas=1, idades=[3]).json['resultados'][0]['total_pacote']
    com_crianca = busca(anonimo, criancas=1, idades=[8]).json['resultados'][0]['total_pacote']
    assert com_bebe == base == 4580 and com_crianca == round(2490 * 2.7)


def test_orcamento_e_hospedagem_viram_sinais_nao_exclusoes(anonimo):
    r = busca(anonimo, orcamento=500, hospedagem='resort').json['resultados'][0]
    assert r['confere']['orcamento'] is False and r['confere']['hospedagem'] is False


def test_preferencia_de_transporte_exclui(anonimo):
    assert busca(anonimo, transporte='aviao').json['resultados'] == []
    assert len(busca(anonimo, transporte='translado').json['resultados']) == 1  # Jericoacoara é translado


def test_outra_data_vem_marcada_e_vagas_insuficientes_excluem(anonimo):
    longe = busca(anonimo, ida=FUTURO(400), volta=FUTURO(404)).json['resultados']
    assert longe and not any(x['confere']['data'] for x in longe)  # existe saída, mas fora da janela de 10 dias
    assert all(x['saida']['vagas_disponiveis'] >= 10 for x in busca(anonimo, adultos=10).json['resultados'])


def test_origem_fora_de_fortaleza_avisa(anonimo):
    assert busca(anonimo, origem='Recife').json['nota_origem'] and busca(anonimo).json['nota_origem'] is None


def test_sem_destino_pesquisa_todos(anonimo):
    r = anonimo.post('/api/simulacao', json={**_corpo(anonimo), 'destino': ''}).json
    assert len(r['resultados']) > 1 and r['livre'] is None


def test_validacao_por_campo(anonimo):
    r = anonimo.post('/api/simulacao', json={'origem': 'F', 'ida': '2020-01-01', 'volta': '2019-01-01', 'adultos': 0, 'criancas': 2, 'idades': [4],
                                              'hospedagem': 'x', 'transporte': 'y', 'orcamento': 5})
    assert r.status_code == 422
    assert {'origem', 'ida', 'adultos', 'idades', 'hospedagem', 'transporte', 'orcamento'} <= set(r.json['erro']['campos'])
    assert busca(anonimo, destino='nao-existe').status_code == 404
    assert busca(anonimo, adultos=8, criancas=3, idades=[1, 2, 3]).status_code == 422


def test_gera_orcamento_com_resumo_recalculado_no_servidor(como, anonimo):
    r = anonimo.post('/api/simulacao/orcamento', json={**_corpo(anonimo), 'pacote': 'jericoacoara', 'nome': 'Maria Teste', 'telefone': '(85) 99999-1234'})
    assert r.status_code == 201
    o = como('atendente').get('/api/orcamentos').json
    m = next(x for x in o if x['id'] == r.json['id'])
    assert m['servico'] == 'roteiro' and m['pessoas'] == 2 and m['viajantes'] == 'casal' and m['destino'] == 'Jericoacoara'
    assert '[Simulador]' in m['mensagem'] and 'Bora pra Jeri' in m['mensagem'] and 'estimativa demonstrativa' in m['mensagem'] and len(m['mensagem']) <= 500
    assert anonimo.post('/api/simulacao/orcamento', json={**_corpo(anonimo), 'pacote': 'salvador', 'nome': 'Maria Teste', 'telefone': '85999991234'}).status_code == 422
    sem_pacote = anonimo.post('/api/simulacao/orcamento', json={**_corpo(anonimo), 'nome': 'Maria Teste', 'telefone': '85999991234'})
    assert sem_pacote.status_code == 201


def _corpo(c):
    s = primeira_saida(c)
    return {'origem': 'Fortaleza', 'destino': 'jericoacoara', 'ida': s['data'], 'volta': (date.fromisoformat(s['data']) + timedelta(days=4)).isoformat(),
            'adultos': 2, 'criancas': 0, 'idades': [], 'hospedagem': 'indiferente', 'transporte': 'indiferente'}
