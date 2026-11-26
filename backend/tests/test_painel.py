from datetime import timedelta

from backend.app.validators import hoje

ADMIN_SO = [('get', '/api/painel/financeiro'), ('get', '/api/painel/relatorios/vendas'), ('get', '/api/painel/usuarios'), ('get', '/api/painel/configuracoes'),
            ('post', '/api/painel/clientes'), ('post', '/api/painel/reservas'), ('delete', '/api/painel/orcamentos/1'), ('delete', '/api/painel/solicitacoes/1'),
            ('delete', '/api/painel/clientes/1'), ('put', '/api/painel/configuracoes'), ('post', '/api/painel/usuarios'), ('get', '/api/admin/servicos/fornecedores'),
            ('get', '/api/admin/servicos/promocoes'), ('patch', '/api/painel/financeiro/1')]


def test_menu_e_permissoes_por_perfil(como, anonimo):
    assert anonimo.get('/api/painel/menu').status_code == 401 and como('cliente').get('/api/painel/menu').status_code == 403
    adm = como('admin').get('/api/painel/menu').json['secoes']
    assert [s['id'] for s in adm] == ['dashboard', 'clientes', 'destinos', 'pacotes', 'servicos', 'reservas', 'orcamentos', 'financeiro', 'promocoes', 'fornecedores',
                                      'atendimento', 'crm', 'relatorios', 'usuarios', 'configuracoes'] and all(s['editar'] or s['id'] in ('dashboard', 'relatorios') for s in adm)
    eq = como('atendente')
    sec = {s['id']: s for s in eq.get('/api/painel/menu').json['secoes']}
    assert list(sec) == ['dashboard', 'clientes', 'reservas', 'orcamentos', 'atendimento', 'crm'] and not sec['clientes']['editar'] and sec['reservas']['editar']
    assert sec['reservas']['so_admin'] == ['criar', 'excluir']
    for metodo, url in ADMIN_SO:
        assert getattr(eq, metodo)(url, json={}).status_code == 403, (metodo, url)
    assert eq.get('/api/painel/dashboard').status_code == 200 and eq.get('/api/painel/clientes').status_code == 200
    assert como('cliente').get('/api/painel/dashboard').status_code == 403


def test_dashboard_indicadores_e_graficos(como):
    d = como('admin').get('/api/painel/dashboard').json
    i = d['indicadores']
    assert i['clientes'] == len(como('admin').get('/api/painel/clientes').json) and i['pacotes'] == 12 and i['reservas'] == sum(i['reservas_por_status'].values())
    assert i['faturamento'] > 0 and i['orcamentos_pendentes'] >= 1 and 'fict' in d['aviso']
    assert len(d['meses']) == 12 and d['meses'][-1] == hoje().strftime('%Y-%m') and all(len(v) == 12 for v in d['mensal'].values())
    assert sum(d['mensal']['reservas']) == i['reservas'] and round(sum(d['mensal']['faturamento']), 2) == i['faturamento']
    assert 1 <= len(d['destinos_procurados']) <= 6 and d['pacotes_vendidos'][0]['vendas'] >= d['pacotes_vendidos'][-1]['vendas']


def test_clientes_crud_e_regras(como, app):
    adm = como('admin')
    novo = adm.post('/api/painel/clientes', json={'nome': 'Nina Nova', 'email': 'nina@valturismo.example', 'senha': 'Senha2027ok', 'telefone': '85911112222', 'cidade': 'Sobral'})
    assert novo.status_code == 201 and novo.json['reservas'] == 0
    cid = novo.json['id']
    assert adm.post('/api/painel/clientes', json={'nome': 'Nina', 'email': 'nina@valturismo.example', 'senha': 'Senha2027ok', 'telefone': '85911112222'}).status_code == 409
    assert adm.post('/api/painel/clientes', json={'nome': 'X'}).status_code == 422
    assert [c['id'] for c in adm.get('/api/painel/clientes?q=nina@').json] == [cid]
    up = adm.patch(f'/api/painel/clientes/{cid}', json={'email': 'nina.nova@valturismo.example', 'endereco': 'Rua Um, 10', 'emergencia_telefone': '85999990000'})
    assert up.status_code == 200 and up.json['email'] == 'nina.nova@valturismo.example' and up.json['endereco'] == 'Rua Um, 10'  # sem pedir a senha do cliente
    assert adm.patch(f'/api/painel/clientes/{cid}', json={'telefone': '1'}).status_code == 422
    assert adm.patch(f'/api/painel/clientes/{cid}', json={'ativo': False, 'nova_senha': 'OutraSenha2027'}).json['ativo'] is False
    c = app.test_client()
    assert c.post('/api/auth/login', json={'email': 'nina.nova@valturismo.example', 'senha': 'OutraSenha2027'}).status_code == 401  # conta desativada
    adm.patch(f'/api/painel/clientes/{cid}', json={'ativo': True})
    assert c.post('/api/auth/login', json={'email': 'nina.nova@valturismo.example', 'senha': 'OutraSenha2027'}).status_code == 200
    com_reserva = next(x for x in adm.get('/api/painel/clientes').json if x['reservas'])
    assert adm.delete(f"/api/painel/clientes/{com_reserva['id']}", json={}).status_code == 409
    assert adm.delete(f'/api/painel/clientes/{cid}', json={}).status_code == 200 and adm.get(f'/api/painel/clientes?q=nina').json == []
    assert adm.delete('/api/painel/clientes/99999', json={}).status_code == 404


def test_admin_cria_e_exclui_reserva(como):
    adm = como('admin')
    cid = next(c['id'] for c in adm.get('/api/painel/clientes').json if c['email'] == 'davi@valturismo.example')
    corpo = {'cliente_id': cid, 'pessoas': 2, 'itens': [{'pacote': 'jericoacoara', 'data_desejada': (hoje() + timedelta(days=30)).isoformat()}]}
    assert adm.post('/api/painel/reservas', json={**corpo, 'cliente_id': 99999}).status_code == 422
    assert adm.post('/api/painel/reservas', json={**corpo, 'pessoas': 99}).status_code == 422
    r = adm.post('/api/painel/reservas', json=corpo)
    assert r.status_code == 201 and r.json['cliente'] == 'Davi Demo' and r.json['status'] == 'pendente'
    assert como('davi').get(f"/api/reservas/{r.json['id']}").status_code == 200  # aparece para o cliente
    assert adm.delete(f"/api/painel/reservas/{r.json['id']}", json={}).status_code == 200 and como('davi').get(f"/api/reservas/{r.json['id']}").status_code == 404
    assert adm.delete('/api/painel/reservas/1', json={}).status_code == 409  # confirmada e paga: precisa cancelar antes
    assert adm.delete('/api/painel/reservas/99999', json={}).status_code == 404


def test_financeiro_filtros_boleto_e_estorno(como):
    adm, cli = como('admin'), como('cliente')
    f = adm.get('/api/painel/financeiro').json
    assert f['resumo']['aprovado']['quantidade'] >= 1 and 'simulados' in f['aviso'] and f['pagamentos'][0]['cliente']
    assert all(p['metodo'] == 'pix' for p in adm.get('/api/painel/financeiro?metodo=pix').json['pagamentos'])
    assert adm.get('/api/painel/financeiro?status=xx').status_code == 422 and adm.get('/api/painel/financeiro?de=ontem').status_code == 422
    pag = cli.post('/api/reservas/2/pagamentos', json={'metodo': 'boleto'}).json
    assert pag['status'] == 'pendente'
    assert adm.patch(f"/api/painel/financeiro/{pag['id']}", json={'status': 'estornado'}).status_code == 409  # só aprovado estorna
    assert adm.patch(f"/api/painel/financeiro/{pag['id']}", json={'status': 'aprovado'}).json['status'] == 'aprovado'
    assert adm.get('/api/reservas/2').json['status'] == 'confirmada'
    assert adm.patch(f"/api/painel/financeiro/{pag['id']}", json={'status': 'estornado'}).json['status'] == 'estornado'
    assert adm.patch(f"/api/painel/financeiro/{pag['id']}", json={'status': 'aprovado'}).status_code == 409
    assert adm.patch('/api/painel/financeiro/1', json={'status': 'xx'}).status_code == 422


def test_relatorios(como):
    adm = como('admin')
    for tipo in ('vendas', 'financeiro', 'clientes', 'orcamentos', 'pacotes'):
        r = adm.get(f'/api/painel/relatorios/{tipo}').json
        assert r['linhas'] and all(len(l) == len(r['colunas']) for l in r['linhas']), tipo
    todas = adm.get('/api/painel/relatorios/vendas').json
    recorte = adm.get(f'/api/painel/relatorios/vendas?de={hoje().isoformat()}').json
    assert len(recorte['linhas']) < len(todas['linhas']) and todas['total'] > 0
    assert adm.get('/api/painel/relatorios/inexistente').status_code == 404 and adm.get('/api/painel/relatorios/vendas?de=x').status_code == 422


def test_usuarios_da_equipe(como, app):
    adm = como('admin')
    eu = adm.get('/api/auth/eu').json['id']
    assert all(u['papel'] != 'cliente' for u in adm.get('/api/painel/usuarios').json)
    novo = adm.post('/api/painel/usuarios', json={'nome': 'Nando Novo', 'email': 'nando@valturismo.example', 'senha': 'Equipe2027ok', 'papel': 'atendente'})
    assert novo.status_code == 201 and novo.json['papel'] == 'atendente'
    assert adm.post('/api/painel/usuarios', json={'nome': 'Nando', 'email': 'nando@valturismo.example', 'senha': 'Equipe2027ok', 'papel': 'atendente'}).status_code == 409
    assert adm.post('/api/painel/usuarios', json={'nome': 'Nando', 'email': 'x@valturismo.example', 'senha': 'Equipe2027ok', 'papel': 'cliente'}).status_code == 422
    uid = novo.json['id']
    assert adm.patch(f'/api/painel/usuarios/{uid}', json={'papel': 'admin'}).json['papel'] == 'admin'
    assert adm.patch(f'/api/painel/usuarios/{eu}', json={'papel': 'atendente'}).status_code == 403 and adm.patch(f'/api/painel/usuarios/{eu}', json={'ativo': False}).status_code == 403
    assert adm.patch(f'/api/painel/usuarios/{eu}', json={'nome': 'Ana Admin Chefe'}).json['nome'] == 'Ana Admin Chefe'
    assert adm.patch(f'/api/painel/usuarios/{uid}', json={'ativo': False}).json['ativo'] is False
    assert app.test_client().post('/api/auth/login', json={'email': 'nando@valturismo.example', 'senha': 'Equipe2027ok'}).status_code == 401
    assert adm.delete(f'/api/painel/usuarios/{eu}', json={}).status_code == 403
    cliente_uid = next(c['usuario_id'] for c in adm.get('/api/clientes').json)
    assert adm.patch(f'/api/painel/usuarios/{cliente_uid}', json={'nome': 'Fulano'}).status_code == 404  # clientes têm a própria seção
    assert adm.delete(f'/api/painel/usuarios/{uid}', json={}).status_code == 200 and adm.delete(f'/api/painel/usuarios/{uid}', json={}).status_code == 404


def test_configuracoes(como):
    adm = como('admin')
    assert adm.get('/api/painel/configuracoes').json['agencia_nome'] == 'Val Turismos'
    assert adm.put('/api/painel/configuracoes', json={'telefone': '(85) 3000-1234', 'horario': 'Seg a sab, 9h às 17h'}).json['telefone'] == '(85) 3000-1234'
    assert adm.get('/api/painel/configuracoes').json['horario'] == 'Seg a sab, 9h às 17h'
    assert adm.put('/api/painel/configuracoes', json={'chave_estranha': 'x'}).status_code == 422 and adm.put('/api/painel/configuracoes', json={}).status_code == 422
    assert adm.put('/api/painel/configuracoes', json={'telefone': ''}).status_code == 422


def test_fornecedores_e_promocoes(como):
    adm = como('admin')
    forn = {'nome': 'Rede Teste Hotéis (fictícia)', 'categoria': 'hospedagem', 'contato': 'Zé', 'telefone': '(85) 93000-9999', 'email': 'rede@teste.example', 'cidade': 'Fortaleza'}
    f = adm.post('/api/admin/servicos/fornecedores', json=forn)
    assert f.status_code == 201 and f.json['telefone'] == '85930009999' and f.json['ativo'] is True
    assert adm.post('/api/admin/servicos/fornecedores', json=forn).status_code == 409
    assert adm.post('/api/admin/servicos/fornecedores', json={**forn, 'nome': 'Outra', 'categoria': 'xx'}).status_code == 422
    assert adm.patch(f"/api/admin/servicos/fornecedores/{f.json['id']}", json={'ativo': False}).json['ativo'] is False
    assert adm.delete(f"/api/admin/servicos/fornecedores/{f.json['id']}", json={}).status_code == 200
    ini, fim = hoje().isoformat(), (hoje() + timedelta(days=10)).isoformat()
    promo = {'titulo': 'Teste de verão', 'codigo': 'teste25', 'desconto': 25, 'inicio': ini, 'fim': fim, 'pacote_slug': 'jericoacoara'}
    p = adm.post('/api/admin/servicos/promocoes', json=promo)
    assert p.status_code == 201 and p.json['codigo'] == 'TESTE25' and p.json['vigente'] is True and p.json['pacote_slug'] == 'jericoacoara'
    assert adm.post('/api/admin/servicos/promocoes', json=promo).status_code == 409
    assert adm.post('/api/admin/servicos/promocoes', json={**promo, 'codigo': 'OUTRO1', 'desconto': 80}).status_code == 422
    assert adm.post('/api/admin/servicos/promocoes', json={**promo, 'codigo': 'OUTRO2', 'fim': '2020-01-01'}).status_code == 422
    assert adm.post('/api/admin/servicos/promocoes', json={**promo, 'codigo': 'OUTRO3', 'pacote_slug': 'nao-existe'}).status_code == 422
    todos = adm.patch(f"/api/admin/servicos/promocoes/{p.json['id']}", json={'pacote_slug': None, 'desconto': 30}).json
    assert todos['pacote_slug'] is None and todos['desconto'] == 30
    assert adm.delete(f"/api/admin/servicos/promocoes/{p.json['id']}", json={}).status_code == 200


def test_excluir_pedido_e_solicitacao_e_cadastro_pela_equipe(como):
    adm, eq = como('admin'), como('atendente')
    o = eq.post('/api/painel/orcamentos', json={'servico': 'roteiro', 'pessoas': 2, 'nome': 'Pedido Balcão', 'telefone': '85911110000'})
    assert o.status_code == 201  # a equipe cadastra pedidos feitos por telefone, sem o limite por IP
    for _ in range(6):
        assert eq.post('/api/painel/orcamentos', json={'servico': 'roteiro', 'pessoas': 1, 'nome': 'Balcão', 'telefone': '85911110000'}).status_code == 201
    assert eq.delete(f"/api/painel/orcamentos/{o.json['id']}", json={}).status_code == 403
    assert adm.delete(f"/api/painel/orcamentos/{o.json['id']}", json={}).status_code == 200 and adm.delete(f"/api/painel/orcamentos/{o.json['id']}", json={}).status_code == 404
    sid = adm.get('/api/solicitacoes').json[0]['id']
    assert adm.delete(f'/api/painel/solicitacoes/{sid}', json={}).status_code == 200 and adm.delete(f'/api/painel/solicitacoes/{sid}', json={}).status_code == 404
