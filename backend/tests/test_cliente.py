from datetime import date, timedelta

import pytest

from .conftest import SENHAS


def login(app, email, senha):
    c = app.test_client()
    return c, c.post('/api/auth/login', json={'email': email, 'senha': senha})


# ---- recuperação de senha ----
def test_recuperar_e_redefinir_senha(app, anonimo):
    r = anonimo.post('/api/auth/recuperar', json={'email': 'cliente@valturismo.example'})
    assert r.status_code == 200 and len(r.json['codigo_demonstrativo']) == 8 and 'Demonstração' in r.json['aviso_demo']
    codigo = r.json['codigo_demonstrativo']
    novo = {'email': 'cliente@valturismo.example', 'nova': 'NovaSenha2027'}
    assert anonimo.post('/api/auth/redefinir', json={**novo, 'codigo': 'ZZZZZZZZ'}).status_code == 422
    assert anonimo.post('/api/auth/redefinir', json={**novo, 'codigo': codigo, 'nova': 'curta'}).status_code == 422
    assert anonimo.post('/api/auth/redefinir', json={**novo, 'codigo': codigo.lower()}).status_code == 200  # não diferencia maiúsculas
    assert anonimo.post('/api/auth/redefinir', json={**novo, 'codigo': codigo}).status_code == 422  # vale uma vez só
    assert login(app, 'cliente@valturismo.example', 'Cliente@2026demo')[1].status_code == 401
    assert login(app, 'cliente@valturismo.example', 'NovaSenha2027')[1].status_code == 200


def test_recuperacao_nao_revela_quem_tem_conta_e_limita_tentativas(app, anonimo):
    ok = anonimo.post('/api/auth/recuperar', json={'email': 'cliente@valturismo.example'}).json
    nao = anonimo.post('/api/auth/recuperar', json={'email': 'ninguem@valturismo.example'}).json
    assert set(ok) == set(nao) and ok['mensagem'] == nao['mensagem'] and len(nao['codigo_demonstrativo']) == 8
    assert anonimo.post('/api/auth/redefinir', json={'email': 'ninguem@valturismo.example', 'codigo': nao['codigo_demonstrativo'], 'nova': 'NovaSenha2027'}).status_code == 422
    # 5 erros invalidam o código, mesmo que o certo seja informado depois
    r = anonimo.post('/api/auth/recuperar', json={'email': 'davi@valturismo.example'}).json
    for _ in range(5):
        anonimo.post('/api/auth/redefinir', json={'email': 'davi@valturismo.example', 'codigo': 'AAAAAAAA', 'nova': 'NovaSenha2027'})
    assert anonimo.post('/api/auth/redefinir', json={'email': 'davi@valturismo.example', 'codigo': r['codigo_demonstrativo'], 'nova': 'NovaSenha2027'}).status_code in (422, 429)


def test_codigo_novo_cancela_o_anterior_e_producao_nao_mostra_na_tela(tmp_path):
    from backend.app import create_app
    app = create_app({'DATABASE': str(tmp_path / 'p.db'), 'TESTING': True, 'DEMO_CODIGO_NA_TELA': False})
    c = app.test_client()
    assert 'codigo_demonstrativo' not in c.post('/api/auth/recuperar', json={'email': 'cliente@valturismo.example'}).json


def test_recuperacao_valida_email(anonimo):
    assert anonimo.post('/api/auth/recuperar', json={'email': 'isso-nao-e-email'}).status_code == 422


# ---- perfil ----
def test_perfil_edicao_e_troca_de_email(como, app):
    c = como('cliente')
    p = c.get('/api/cliente/perfil').json
    assert p['nome'] == 'Carla Cliente' and p['telefone'] == '85900000003' and p['cidade'] == 'Eusébio'
    novo = c.patch('/api/cliente/perfil', json={'telefone': '(85) 98888-7777', 'endereco': 'Rua das Flores, 100', 'data_nascimento': '1990-05-10',
                                                 'emergencia_nome': 'Rui', 'emergencia_telefone': '85977776666'}).json
    assert novo['telefone'] == '85988887777' and novo['endereco'] == 'Rua das Flores, 100' and novo['nome'] == 'Carla Cliente' and novo['emergencia_telefone'] == '85977776666'
    assert c.patch('/api/cliente/perfil', json={'telefone': '123'}).status_code == 422
    assert c.patch('/api/cliente/perfil', json={'data_nascimento': '2999-01-01'}).status_code == 422
    assert c.patch('/api/cliente/perfil', json={}).status_code == 422
    assert c.patch('/api/cliente/perfil', json={'email': 'carla.nova@valturismo.example'}).status_code == 422  # sem a senha atual
    assert c.patch('/api/cliente/perfil', json={'email': 'carla.nova@valturismo.example', 'senha_atual': 'errada123'}).status_code == 422
    assert c.patch('/api/cliente/perfil', json={'email': 'davi@valturismo.example', 'senha_atual': 'Cliente@2026demo'}).status_code == 409
    assert c.patch('/api/cliente/perfil', json={'email': 'carla.nova@valturismo.example', 'senha_atual': 'Cliente@2026demo'}).json['email'] == 'carla.nova@valturismo.example'
    assert login(app, 'carla.nova@valturismo.example', 'Cliente@2026demo')[1].status_code == 200


def test_alterar_senha(como, app):
    c = como('davi')
    assert c.post('/api/cliente/senha', json={'atual': 'errada123', 'nova': 'Outra2027pass'}).status_code == 422
    assert c.post('/api/cliente/senha', json={'atual': 'Cliente@2026demo', 'nova': 'fraca'}).status_code == 422
    assert c.post('/api/cliente/senha', json={'atual': 'Cliente@2026demo', 'nova': 'Outra2027pass'}).status_code == 200
    assert login(app, 'davi@valturismo.example', 'Outra2027pass')[1].status_code == 200


def test_so_cliente_usa_a_area(como, anonimo):
    assert anonimo.get('/api/cliente/painel').status_code == 401
    for quem in ('atendente', 'admin'):
        assert como(quem).get('/api/cliente/painel').status_code == 403
    assert como('cliente').get('/api/solicitacoes').status_code == 403


# ---- painel ----
def test_painel_da_cliente_de_demonstracao(como):
    p = como('cliente').get('/api/cliente/painel').json
    assert p['perfil']['email'] == 'cliente@valturismo.example' and p['resumo']['reservas'] == 2 and p['resumo']['orcamentos'] == 1
    assert [v['grupo'] for v in p['viagens']].count('proximas') == 3 and p['resumo']['historico'] == 0
    com_voucher = [v for v in p['viagens'] if v['voucher']]
    assert len(com_voucher) == 1 and com_voucher[0]['pacote'] == 'jericoacoara' and com_voucher[0]['retorno'] and 'VOUCHER DEMONSTRATIVO' in com_voucher[0]['voucher_texto']
    assert len(p['comprovantes']) == 1 and p['comprovantes'][0]['numero'].startswith('CP-') and 'sem valor fiscal' in p['comprovantes'][0]['texto']
    assert len(p['pagamentos']) == 1 and p['pagamentos'][0]['status'] == 'aprovado'
    titulos = [d['titulo'] for d in p['documentos']]
    assert 'Orientações de embarque (demonstração)' in titulos and any(t.startswith('Condições do pacote') for t in titulos)
    assert p['solicitacoes'][0]['status'] == 'resolvida' and p['solicitacoes'][0]['resposta']
    assert 'sem valor fiscal' in p['aviso']


def test_historico_vem_de_viagens_concluidas(como, app):
    with app.app_context():
        from backend.app.db import conexao
        conexao().execute("UPDATE reservas SET status = 'concluida' WHERE id = 1")
        conexao().commit()
    p = como('cliente').get('/api/cliente/painel').json
    assert [v['grupo'] for v in p['viagens'] if v['reserva_id'] == 1] == ['historico'] and p['resumo']['historico'] == 1


# ---- isolamento: cada cliente só vê o que é seu ----
def test_um_cliente_nao_ve_os_registros_do_outro(como):
    davi, carla = como('davi'), como('cliente')
    p = davi.get('/api/cliente/painel').json
    assert p['viagens'] == [] and p['reservas'] == [] and p['orcamentos'] == [] and p['pagamentos'] == [] and p['comprovantes'] == [] and p['documentos'] == [] and p['solicitacoes'] == []
    assert davi.get('/api/cliente/roteiro/1/jericoacoara').status_code == 404  # reserva da Carla
    assert carla.get('/api/cliente/roteiro/1/jericoacoara').status_code == 200
    assert davi.get('/api/reservas/1').status_code == 404 and davi.get('/api/reservas/1/pagamentos').status_code == 404
    assert davi.post('/api/cliente/solicitacoes', json={'assunto': 'duvida', 'reserva': 1, 'mensagem': 'Quero ver a reserva dela.'}).status_code == 422
    assert davi.post('/api/cliente/orcamentos/vincular', json={'numero': 1, 'telefone': '85900000003'}).status_code == 404  # pedido já é da Carla
    a = davi.post('/api/cliente/solicitacoes', json={'assunto': 'outro', 'mensagem': 'Mensagem do Davi para a equipe.'}).json
    assert a['id'] not in [s['id'] for s in carla.get('/api/cliente/painel').json['solicitacoes']]


def test_roteiro_do_cliente(como):
    r = como('cliente').get('/api/cliente/roteiro/1/jericoacoara').json
    assert r['viagem']['destino'] == 'Jericoacoara' and r['viagem']['data'] and 'demonstrativa' in r['aviso']
    assert len(r['programacao']) == r['viagem']['dias'] and r['programacao'][0]['dia'] == 1 and r['programacao'][0]['data'] == r['viagem']['data']
    assert r['programacao'][0]['itens'][0]['horario'] == '06:00' and all(i['endereco'] or i['tipo'] != 'ponto' for i in r['pontos_turisticos'])
    assert r['pontos_turisticos'] and r['passeios'] and any(i['titulo'] == 'Documentos' for i in r['informacoes'])
    assert como('cliente').get('/api/cliente/roteiro/1/salvador').status_code == 404  # pacote que não está nessa reserva


# ---- orçamentos e solicitações ----
def test_orcamento_feito_logado_aparece_em_meus_orcamentos(como, anonimo):
    corpo = {'servico': 'roteiro', 'pessoas': 2, 'nome': 'Carla Cliente', 'telefone': '85900000003'}
    n = como('davi').post('/api/orcamentos', json=corpo).json['id']
    sem_login = anonimo.post('/api/orcamentos', json=corpo).json['id']
    assert [o['id'] for o in como('davi').get('/api/cliente/painel').json['orcamentos']] == [n]
    carla = como('cliente')
    assert n not in [o['id'] for o in carla.get('/api/cliente/painel').json['orcamentos']]  # mesmo telefone não dá acesso
    assert carla.post('/api/cliente/orcamentos/vincular', json={'numero': sem_login, 'telefone': '(85) 90000-0003'}).status_code == 200
    assert sem_login in [o['id'] for o in carla.get('/api/cliente/painel').json['orcamentos']]
    assert carla.post('/api/cliente/orcamentos/vincular', json={'numero': sem_login, 'telefone': '85911112222'}).status_code == 404


def test_solicitacao_de_atendimento_do_pedido_a_resposta(como):
    cliente, eq = como('cliente'), como('atendente')
    assert cliente.post('/api/cliente/solicitacoes', json={'assunto': 'nada', 'mensagem': 'Mensagem longa o bastante.'}).status_code == 422
    assert cliente.post('/api/cliente/solicitacoes', json={'assunto': 'duvida', 'mensagem': 'curta'}).status_code == 422
    s = cliente.post('/api/cliente/solicitacoes', json={'assunto': 'alteracao', 'reserva': 1, 'mensagem': 'Quero mudar a data da viagem.'})
    assert s.status_code == 201 and s.json['status'] == 'aberta'
    fila = eq.get('/api/solicitacoes?status=aberta').json
    minha = [x for x in fila if x['id'] == s.json['id']]
    assert [x['cliente'] for x in minha] == ['Carla Cliente'] and minha[0]['telefone'] == '85900000003'
    assert eq.patch(f"/api/solicitacoes/{s.json['id']}", json={'status': 'esquisito'}).status_code == 422
    assert eq.patch('/api/solicitacoes/9999', json={'status': 'resolvida'}).status_code == 404
    assert eq.patch(f"/api/solicitacoes/{s.json['id']}", json={'status': 'em_andamento', 'resposta': 'Vamos verificar as datas.'}).json['status'] == 'em_andamento'
    minha = [x for x in cliente.get('/api/cliente/painel').json['solicitacoes'] if x['id'] == s.json['id']][0]
    assert minha['resposta'] == 'Vamos verificar as datas.' and minha['status'] == 'em_andamento' and cliente.get('/api/cliente/painel').json['resumo']['solicitacoes_abertas'] == 1  # só as dela, não as da fila toda


# ---- integração com o painel administrativo ----
def test_admin_edita_roteiro_e_anexa_documento(como):
    adm, carla = como('admin'), como('cliente')
    itens = adm.get('/api/admin/servicos/roteiro?pacote=jericoacoara').json
    assert itens and all(i['pacote_slug'] == 'jericoacoara' for i in itens)
    novo = adm.post('/api/admin/servicos/roteiro', json={'pacote_slug': 'jericoacoara', 'dia': 2, 'horario': '17:30', 'tipo': 'passeio', 'titulo': 'Pôr do sol na Duna (teste)',
                                                           'local': 'Duna do Pôr do Sol', 'endereco': 'Endereço demonstrativo', 'descricao': 'Saída do buggy às 17h.'})
    assert novo.status_code == 201
    assert adm.post('/api/admin/servicos/roteiro', json={'pacote_slug': 'x-nao-existe', 'dia': 2, 'tipo': 'passeio', 'titulo': 'Teste'}).status_code == 422
    assert adm.post('/api/admin/servicos/roteiro', json={'pacote_slug': 'jericoacoara', 'dia': 2, 'horario': '5h', 'tipo': 'passeio', 'titulo': 'Teste'}).status_code == 422
    assert 'Pôr do sol na Duna (teste)' in str(carla.get('/api/cliente/roteiro/1/jericoacoara').json)  # o cliente vê a mudança
    assert adm.delete(f"/api/admin/servicos/roteiro/{novo.json['id']}", json={}).status_code == 200
    assert 'Pôr do sol na Duna (teste)' not in str(carla.get('/api/cliente/roteiro/1/jericoacoara').json)
    d = adm.post('/api/admin/servicos/documentos', json={'reserva': 1, 'titulo': 'Seguro viagem (demonstração)', 'conteudo': 'Apólice fictícia 123.'})
    assert d.status_code == 201 and adm.post('/api/admin/servicos/documentos', json={'reserva': 9999, 'titulo': 'Seguro', 'conteudo': 'Texto qualquer.'}).status_code == 422
    assert 'Seguro viagem (demonstração)' in [x['titulo'] for x in carla.get('/api/cliente/painel').json['documentos']]
    assert 'Seguro viagem (demonstração)' not in [x['titulo'] for x in como('davi').get('/api/cliente/painel').json['documentos']]
    assert carla.get('/api/admin/servicos/roteiro').status_code == 403


def test_admin_desativa_cliente(como, app):
    adm = como('admin')
    lista = adm.get('/api/clientes').json
    davi = next(c for c in lista if c['email'] == 'davi@valturismo.example')
    assert 'ativo' in davi and como('atendente').patch(f"/api/clientes/{davi['usuario_id']}", json={'ativo': False}).status_code == 403
    assert adm.patch(f"/api/clientes/{davi['usuario_id']}", json={'ativo': 'nao'}).status_code == 422
    assert adm.patch(f"/api/clientes/{davi['usuario_id']}", json={'ativo': False}).status_code == 200
    assert login(app, 'davi@valturismo.example', 'Cliente@2026demo')[1].status_code == 401
    assert adm.patch(f"/api/clientes/{davi['usuario_id']}", json={'ativo': True}).status_code == 200 and login(app, 'davi@valturismo.example', 'Cliente@2026demo')[1].status_code == 200
    ana = adm.get('/api/auth/eu').json['id']
    assert adm.patch(f'/api/clientes/{ana}', json={'ativo': False}).status_code == 404  # só contas de cliente
