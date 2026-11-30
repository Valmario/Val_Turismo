"""Programa de indicação: código único, cadastro com código, bônus só depois de venda paga, regras do administrador, antifraude."""
from backend.app.db import conexao

SENHA = 'Senha@2026demo'
_n = [0]


def _cadastrar(c, codigo=None, telefone=None):
    _n[0] += 1
    dados = {'nome': f'Cliente Novo {_n[0]}', 'email': f'novo{_n[0]}@teste.example', 'senha': SENHA, 'telefone': telefone or f'8598000{_n[0]:04d}'}
    if codigo:
        dados['codigo_indicacao'] = codigo
    r = c.post('/api/auth/cadastro', json=dados)
    return r, dados


def _logar(app, email):
    c = app.test_client()
    assert c.post('/api/auth/login', json={'email': email, 'senha': SENHA}).status_code == 200
    return c


def _comprar(c, pagar=True):
    saida = c.get('/api/pacotes/jericoacoara/saidas').json[0]
    r = c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': saida['id']}]}).json
    if pagar:
        assert c.post(f"/api/reservas/{r['id']}/pagamentos", json={'metodo': 'pix'}).status_code == 201
    return r['id']


def test_codigo_individual_estavel_e_validacao_publica(como, anonimo):
    a, b = como('cliente'), como('davi')
    ca, cb = a.get('/api/cliente/indicacao').json['codigo'], b.get('/api/cliente/indicacao').json['codigo']
    assert ca.startswith('VAL-') and ca != cb and a.get('/api/cliente/indicacao').json['codigo'] == ca
    v = anonimo.get(f'/api/indicacao/{ca.lower()}').json
    assert v['valido'] and v['indicador'] == 'Carla' and 'email' not in str(v) and anonimo.get('/api/indicacao/VAL-ZZZZZZ').json == {'valido': False}
    assert anonimo.get('/api/cliente/indicacao').status_code == 401 and como('admin').get('/api/cliente/indicacao').status_code == 403


def test_cadastro_com_codigo_invalido_nao_cria_conta(app, anonimo):
    r, dados = _cadastrar(anonimo, 'VAL-NAOEXISTE')
    assert r.status_code == 422 and 'codigo_indicacao' in r.json['erro']['campos']
    assert anonimo.post('/api/auth/login', json={'email': dados['email'], 'senha': SENHA}).status_code == 401  # a transação desfez a conta


def test_cadastro_so_nao_gera_bonus_e_venda_paga_gera(app, como):
    a = como('cliente')
    cod = a.get('/api/cliente/indicacao').json['codigo']
    r, dados = _cadastrar(app.test_client(), cod)
    assert r.status_code == 201
    j = a.get('/api/cliente/indicacao').json
    assert j['indicados'][0]['status'] == 'cadastrada' and j['indicados'][0]['nome'] == 'Cliente' and 'email' not in str(j['indicados'])
    antes = j['resumo']['disponivel']
    novo = _logar(app, dados['email'])
    assert novo.get('/api/cliente/indicacao').json['indicado_por'] == 'Carla'
    rid = _comprar(novo, pagar=False)  # reserva sem pagamento: nada de bônus
    assert a.get('/api/cliente/indicacao').json['resumo']['disponivel'] == antes
    assert novo.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code == 201
    j = a.get('/api/cliente/indicacao').json
    assert j['resumo']['disponivel'] == antes + 100 and j['indicados'][0]['status'] == 'convertida'
    assert novo.get('/api/cliente/indicacao').json['resumo']['disponivel'] == 50  # bônus do indicado
    assert a.get('/api/cliente/indicacao').json['resumo']['disponivel'] == antes + 100  # sincronizar é idempotente: não paga duas vezes
    # venda desfeita: benefício cancelado
    assert novo.post(f'/api/reservas/{rid}/cancelar', json={}).status_code == 200
    j = a.get('/api/cliente/indicacao').json
    assert j['resumo']['disponivel'] == antes and j['indicados'][0]['status'] == 'cancelada'


def test_antifraude_mesmo_telefone_e_limite(app, como, anonimo):
    a = como('cliente')
    j0 = a.get('/api/cliente/indicacao').json
    cod, antes_conv = j0['codigo'], j0['resumo']['convertidas']
    r, d = _cadastrar(anonimo, cod, telefone='85900000003')  # telefone de quem indica (Carla)
    assert r.status_code == 201
    novo = _logar(app, d['email'])
    _comprar(novo)
    j = a.get('/api/cliente/indicacao').json
    assert j['indicados'][0]['status'] == 'recusada' and j['resumo']['convertidas'] == antes_conv and novo.get('/api/cliente/indicacao').json['resumo']['disponivel'] == 0
    adm = como('admin')
    regras = adm.get('/api/painel/indicacoes').json['regras']
    adm.put('/api/painel/indicacoes/regras', json={**regras, 'limite_por_indicador': 1, 'valor_indicado': 50, 'minimo': 0, 'teto': None})
    d2 = como('davi')
    cod2 = d2.get('/api/cliente/indicacao').json['codigo']
    antes = len(d2.get('/api/cliente/indicacao').json['indicados'])
    for _ in range(3):
        assert _cadastrar(app.test_client(), cod2)[0].status_code == 201
    novos = [i['status'] for i in d2.get('/api/cliente/indicacao').json['indicados']][:3]
    assert novos.count('recusada') >= 2 and antes >= 0  # limite de 1 já estourado pelos indicados anteriores do Davi ou pelo primeiro: o excedente é recusado


def test_regras_so_o_admin_e_validadas(como, anonimo):
    adm = como('admin')
    regras = adm.get('/api/painel/indicacoes').json['regras']
    assert como('atendente').get('/api/painel/indicacoes').status_code == 403 and como('cliente').put('/api/painel/indicacoes/regras', json=regras).status_code == 403
    assert anonimo.put('/api/painel/indicacoes/regras', json=regras).status_code == 401
    for mud in ({'tipo': 'x'}, {'valor_indicador': -1}, {'limite_por_indicador': 0}, {'validade_dias': 'a'}, {'ativo': 'sim'}, {'valor_indicado': True}):
        assert adm.put('/api/painel/indicacoes/regras', json={**regras, **mud}).status_code == 422, mud
    novo = adm.put('/api/painel/indicacoes/regras', json={**regras, 'tipo': 'percentual', 'valor_indicador': 5, 'teto': 30, 'aprovacao_manual': True}).json
    assert novo['tipo'] == 'percentual' and novo['valor_indicador'] == 5 and novo['teto'] == 30 and novo['aprovacao_manual'] is True


def test_bonus_percentual_com_teto_aprovacao_manual_e_programa_desativado(app, como):
    adm, a = como('admin'), como('cliente')
    regras = adm.get('/api/painel/indicacoes').json['regras']
    adm.put('/api/painel/indicacoes/regras', json={**regras, 'tipo': 'percentual', 'valor_indicador': 50, 'teto': 30, 'aprovacao_manual': True, 'minimo': 0})
    j0 = a.get('/api/cliente/indicacao').json
    cod = j0['codigo']
    r, d = _cadastrar(app.test_client(), cod)
    novo = _logar(app, d['email'])
    _comprar(novo)
    j = a.get('/api/cliente/indicacao').json
    assert j['resumo']['pendente'] == j0['resumo']['pendente'] + 30 and j['resumo']['disponivel'] == j0['resumo']['disponivel']  # 50% da venda estourou o teto de R$ 30; aguarda aprovação
    bid = next(b['id'] for b in a.get('/api/cliente/indicacao').json['beneficios'] if b['status'] == 'pendente' and b['valor'] == 30)
    assert como('atendente').post(f'/api/painel/indicacoes/beneficios/{bid}', json={'status': 'liberado'}).status_code == 403
    assert adm.post(f'/api/painel/indicacoes/beneficios/{bid}', json={'status': 'utilizado'}).status_code == 422  # pendente não pula para utilizado
    assert adm.post(f'/api/painel/indicacoes/beneficios/{bid}', json={'status': 'liberado'}).status_code == 200
    assert a.get('/api/cliente/indicacao').json['resumo']['disponivel'] == j0['resumo']['disponivel'] + 30
    assert adm.post(f'/api/painel/indicacoes/beneficios/{bid}', json={'status': 'utilizado'}).status_code == 200
    assert adm.post(f'/api/painel/indicacoes/beneficios/{bid}', json={'status': 'cancelado'}).status_code == 422  # usado não volta
    adm.put('/api/painel/indicacoes/regras', json={**regras, 'ativo': False})
    assert _cadastrar(app.test_client(), cod)[0].status_code == 422 and a.get(f'/api/indicacao/{cod}').json == {'valido': False}


def test_painel_admin_kpis_e_ranking(como):
    j = como('admin').get('/api/painel/indicacoes').json
    assert j['kpis']['convertidas'] >= 1 and j['ranking'] and j['indicacoes'] and j['beneficios'] and 'indicador' in j['indicacoes'][0]
    assert como('admin').get('/api/painel/indicacoes?status=recusada').json['indicacoes'][0]['status'] == 'recusada'
