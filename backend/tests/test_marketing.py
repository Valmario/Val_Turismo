from datetime import date, timedelta

from .conftest import primeira_saida

dia = lambda n: (date.today() + timedelta(days=n)).isoformat()
NOVA = {'tipo': 'cupom', 'titulo': 'Teste de cupom', 'codigo': 'TESTE10', 'desconto_tipo': 'percentual', 'desconto': 10, 'inicio': dia(-1), 'fim': dia(10)}


def busca(c, **mudar):
    s = primeira_saida(c)
    d = {'origem': 'Fortaleza', 'destino': 'jericoacoara', 'ida': s['data'], 'volta': (date.fromisoformat(s['data']) + timedelta(days=4)).isoformat(),
         'adultos': 2, 'criancas': 0, 'idades': [], 'hospedagem': 'indiferente', 'transporte': 'indiferente'}
    d.update(mudar)
    return d


def publicada(adm, **mudar):
    c = adm.post('/api/painel/marketing/campanhas', json={**NOVA, **mudar})
    assert c.status_code == 201, c.json
    assert adm.post(f"/api/painel/marketing/campanhas/{c.json['id']}/publicar", json={}).status_code == 200
    return c.json['id']


def test_so_o_administrador_gerencia_campanhas(como, anonimo):
    assert anonimo.get('/api/painel/marketing/campanhas').status_code == 401
    ate = como('atendente')
    assert ate.get('/api/painel/marketing/campanhas').status_code == 403
    assert ate.post('/api/painel/marketing/campanhas', json=NOVA).status_code == 403
    assert 'promocoes' not in [s['id'] for s in ate.get('/api/painel/menu').json['secoes']]
    assert como('cliente').get('/api/painel/marketing/indicadores').status_code == 403


def test_ciclo_rascunho_publicada_encerrada(como, anonimo):
    adm = como('admin')
    c = adm.post('/api/painel/marketing/campanhas', json=NOVA).json
    assert c['status'] == 'rascunho' and c['situacao'] == 'rascunho' and c['codigo'] == 'TESTE10'
    assert 'Teste de cupom' not in [x['titulo'] for x in anonimo.get('/api/promocoes').json]  # rascunho não aparece no site
    assert adm.patch(f"/api/painel/marketing/campanhas/{c['id']}", json={'desconto': 15}).json['desconto'] == 15
    assert adm.post(f"/api/painel/marketing/campanhas/{c['id']}/publicar", json={}).json['situacao'] == 'ativa'
    assert adm.post(f"/api/painel/marketing/campanhas/{c['id']}/publicar", json={}).status_code == 409
    publico = [x for x in anonimo.get('/api/promocoes').json if x['titulo'] == 'Teste de cupom'][0]
    assert publico['rotulo_desconto'] == '15% de desconto' and 'usos' not in publico and 'status' not in publico
    assert adm.post(f"/api/painel/marketing/campanhas/{c['id']}/encerrar", json={}).json['situacao'] == 'encerrada'
    assert 'Teste de cupom' not in [x['titulo'] for x in anonimo.get('/api/promocoes').json]
    assert adm.patch(f"/api/painel/marketing/campanhas/{c['id']}", json={'desconto': 20}).status_code == 409
    assert adm.delete(f"/api/painel/marketing/campanhas/{c['id']}", json={}).status_code == 200


def test_regras_de_validacao(como):
    adm = como('admin')
    post = lambda **m: adm.post('/api/painel/marketing/campanhas', json={**NOVA, **m})
    assert post(codigo=None).status_code == 422  # cupom sem código
    assert post(desconto=71).status_code == 422 and post(desconto=0).status_code == 422
    assert post(desconto_tipo='fixo', desconto=2).status_code == 422
    assert post(desconto_tipo='nenhum').status_code == 422  # cupom precisa de desconto
    assert post(codigo='com espaço').status_code == 422
    assert post(fim=dia(-5)).status_code == 422
    assert post(tipo='relampago', fim=dia(20)).status_code == 422
    assert post(tipo='relampago', fim=dia(3)).status_code == 201
    assert post(tipo='destaque', desconto_tipo='nenhum', codigo=None).status_code == 422  # destaque pede pacote
    assert post(pacote_slug='gramado', destino_slug='gramado', titulo='Outro', codigo='OUTRO1').status_code == 422
    assert post(pacote_slug='nao-existe', titulo='Outro2', codigo='OUTRO2').status_code == 422
    assert post(titulo='Outro3').status_code == 409  # o código TESTE10 já é do relâmpago criado acima
    assert post(titulo='Novo', codigo='NOVO10').status_code == 201
    assert post(titulo='Novo', codigo='NOVO11').status_code == 409  # mesmo título


def test_publicar_exige_periodo_valido_e_limite_nao_cai_abaixo_do_uso(como, anonimo):
    adm = como('admin')
    c = adm.post('/api/painel/marketing/campanhas', json=NOVA).json
    adm.patch(f"/api/painel/marketing/campanhas/{c['id']}", json={'inicio': dia(-5), 'fim': dia(-2)})
    assert adm.post(f"/api/painel/marketing/campanhas/{c['id']}/publicar", json={}).status_code == 422
    adm.patch(f"/api/painel/marketing/campanhas/{c['id']}", json={'fim': dia(5), 'limite_uso': 5})
    adm.post(f"/api/painel/marketing/campanhas/{c['id']}/publicar", json={})
    r = anonimo.post('/api/simulacao/orcamento', json={**busca(anonimo), 'pacote': 'jericoacoara', 'cupom': 'teste10', 'nome': 'Maria Teste', 'telefone': '85999991234'})
    assert r.status_code == 201 and r.json['cupom']['aplicavel']
    assert adm.patch(f"/api/painel/marketing/campanhas/{c['id']}", json={'limite_uso': 5}).status_code == 200
    assert adm.delete(f"/api/painel/marketing/campanhas/{c['id']}", json={}).status_code == 409  # já foi usada: só encerra


def test_cupom_no_simulador_calcula_no_servidor(como, anonimo):
    adm = como('admin')
    publicada(adm, teto=100, minimo=1000)
    base = anonimo.post('/api/simulacao', json=busca(anonimo)).json
    r = anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'teste10'}).json
    assert r['cupom']['codigo'] == 'TESTE10' and r['cupom']['rotulo'] == '10% de desconto'
    pac = r['resultados'][0]
    total = base['resultados'][0]['estimativa']['total']
    assert pac['estimativa']['total'] == total  # o total sem cupom não muda
    assert pac['cupom'] == {'aplicavel': True, 'desconto': 100, 'total_final': total - 100, 'motivo': None}  # 10% passaria de R$ 100: vale o teto
    assert r['livre']['cupom']['aplicavel']
    assert anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'naoexiste'}).json['erro']['campos']['cupom']
    # fixo, sem teto, e pedido mínimo acima do total
    publicada(adm, titulo='Fixo 50', codigo='FIXO50', desconto_tipo='fixo', desconto=50)
    assert anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'fixo50'}).json['resultados'][0]['cupom']['desconto'] == 50
    publicada(adm, titulo='Mínimo alto', codigo='MINIMO9', minimo=99999)
    ruim = anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'minimo9'}).json['resultados'][0]['cupom']
    assert not ruim['aplicavel'] and 'a partir de' in ruim['motivo'] and ruim['total_final'] == total


def test_cupom_de_outro_escopo_nao_vale_e_vencido_ou_esgotado_da_erro(como, anonimo):
    adm = como('admin')
    publicada(adm, titulo='Só Gramado', codigo='SOGRAMADO', destino_slug='gramado')
    r = anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'sogramado'}).json
    assert not r['resultados'][0]['cupom']['aplicavel'] and 'Gramado' in r['resultados'][0]['cupom']['motivo']
    assert anonimo.post('/api/simulacao/orcamento', json={**busca(anonimo), 'pacote': 'jericoacoara', 'cupom': 'sogramado', 'nome': 'Maria Teste', 'telefone': '85999991234'}).status_code == 422
    assert 'encerrada' in anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'BLACKVAL'}).json['erro']['campos']['cupom']
    assert 'a partir de' in anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'GRAMADO20'}).json['erro']['campos']['cupom']  # agendada
    assert anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'SALVADOR12'}).status_code == 422  # rascunho age como inexistente


def test_limite_de_uso_e_devolucao_quando_o_pedido_falha(como, anonimo):
    adm = como('admin')
    publicada(adm, titulo='Só um', codigo='SOUM', limite_uso=1)
    pedido = {**busca(anonimo), 'pacote': 'jericoacoara', 'cupom': 'SOUM', 'nome': 'Maria Teste'}
    assert anonimo.post('/api/simulacao/orcamento', json={**pedido, 'telefone': '123'}).status_code == 422  # telefone inválido: o uso volta
    assert adm.get('/api/painel/marketing/campanhas?q=SOUM').json[0]['usos'] == 0
    ok = anonimo.post('/api/simulacao/orcamento', json={**pedido, 'telefone': '85999991234'})
    assert ok.status_code == 201 and ok.json['cupom']['desconto'] > 0
    c = adm.get('/api/painel/marketing/campanhas?q=SOUM').json[0]
    assert c['usos'] == 1 and c['situacao'] == 'esgotada' and c['solicitacoes'] == 1
    assert 'cupom SOUM: desconto R$' in adm.get('/api/orcamentos').json[0]['mensagem']
    assert anonimo.post('/api/simulacao/orcamento', json={**pedido, 'telefone': '85999991235'}).status_code == 422  # esgotado: erro no campo cupom
    assert 'esgotou' in anonimo.post('/api/simulacao', json={**busca(anonimo), 'cupom': 'SOUM'}).json['erro']['campos']['cupom']


def test_conversao_conta_uma_vez_quando_o_pedido_fecha(como, anonimo):
    adm = como('admin')
    publicada(adm, titulo='Conv', codigo='CONV10')
    oid = anonimo.post('/api/simulacao/orcamento', json={**busca(anonimo), 'pacote': 'jericoacoara', 'cupom': 'CONV10', 'nome': 'Maria Teste', 'telefone': '85999991234'}).json['id']
    linha = lambda: adm.get('/api/painel/marketing/campanhas?q=CONV10').json[0]
    assert linha()['conversoes'] == 0
    adm.patch(f'/api/orcamentos/{oid}', json={'status': 'em_contato'})
    assert linha()['conversoes'] == 0
    adm.patch(f'/api/orcamentos/{oid}', json={'status': 'fechado'})
    adm.patch(f'/api/orcamentos/{oid}', json={'status': 'fechado', 'resposta': 'ok'})
    assert linha()['conversoes'] == 1 and linha()['solicitacoes'] == 1


def test_visualizacoes_so_de_campanha_publicada_e_listada(como, anonimo):
    adm = como('admin')
    pub = publicada(adm, titulo='Pública', codigo='PUB10')
    priv = publicada(adm, titulo='Privada', codigo='PRIV10', publica=False)
    rasc = adm.post('/api/painel/marketing/campanhas', json={**NOVA, 'titulo': 'Rasc', 'codigo': 'RASC10'}).json['id']
    assert anonimo.post('/api/promocoes/visualizacoes', json={'ids': [pub, pub, priv, rasc]}).status_code == 200
    por = {c['id']: c for c in adm.get('/api/painel/marketing/campanhas').json}
    assert por[pub]['visualizacoes'] == 1 and por[priv]['visualizacoes'] == 0 and por[rasc]['visualizacoes'] == 0
    assert 'Privada' not in [x['titulo'] for x in anonimo.get('/api/promocoes').json]
    for ruim in ({'ids': []}, {'ids': 'x'}, {'ids': [True]}, {}):
        assert anonimo.post('/api/promocoes/visualizacoes', json=ruim).status_code == 422


def test_filtros_publicos_e_indicadores(como, anonimo):
    tipos = {x['tipo'] for x in anonimo.get('/api/promocoes').json}
    assert {'relampago', 'sazonal', 'destaque', 'cupom', 'promocao'} <= tipos
    assert {x['tipo'] for x in anonimo.get('/api/promocoes?tipo=relampago').json} == {'relampago'}
    assert all(x['destino']['slug'] == 'jericoacoara' or x['pacote'] and x['pacote']['destino_slug'] == 'jericoacoara' for x in anonimo.get('/api/promocoes?destino=jericoacoara').json)
    destaque = [x for x in anonimo.get('/api/promocoes?tipo=destaque').json][0]
    assert destaque['pacote']['slug'] and destaque['pacote']['capa']
    i = como('admin').get('/api/painel/marketing/indicadores').json
    r = i['resumo']
    assert r['visualizacoes'] == sum(c['visualizacoes'] for c in i['por_campanha']) == sum(t['visualizacoes'] for t in i['por_tipo'])
    assert r['solicitacoes'] >= r['conversoes'] > 0 and 0 < r['taxa_solicitacao'] < 100 and 'demonstrativos' in i['aviso']
    assert len(i['meses']) == 6 and all(len(v) == 6 for v in i['serie'].values())
    assert como('admin').get('/api/painel/marketing/indicadores?de=ontem').status_code == 422
