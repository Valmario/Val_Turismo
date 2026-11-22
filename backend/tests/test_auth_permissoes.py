from backend.app.services import auth_service

from .conftest import primeira_saida

NOVA = {'nome': 'Maria Teste', 'email': 'maria@exemplo.com', 'senha': 'Senha123', 'telefone': '(85) 91234-5678'}


def test_cadastro_login_e_eu(anonimo):
    assert anonimo.post('/api/auth/cadastro', json=NOVA).status_code == 201
    assert anonimo.post('/api/auth/login', json={'email': NOVA['email'], 'senha': NOVA['senha']}).status_code == 200
    eu = anonimo.get('/api/auth/eu').json
    assert eu['email'] == NOVA['email'] and eu['papel'] == 'cliente' and 'senha_hash' not in eu
    anonimo.post('/api/auth/logout', json={})
    assert anonimo.get('/api/auth/eu').status_code == 401


def test_cadastro_valida_campos_e_email_duplicado(anonimo):
    r = anonimo.post('/api/auth/cadastro', json={'nome': 'x', 'email': 'ruim', 'senha': '123', 'telefone': '1'})
    assert r.status_code == 422 and set(r.json['erro']['campos']) == {'nome', 'email', 'senha', 'telefone'}
    anonimo.post('/api/auth/cadastro', json=NOVA)
    assert anonimo.post('/api/auth/cadastro', json=NOVA).status_code == 409


def test_cadastro_nunca_cria_admin(anonimo):
    anonimo.post('/api/auth/cadastro', json={**NOVA, 'papel': 'admin'})
    anonimo.post('/api/auth/login', json={'email': NOVA['email'], 'senha': NOVA['senha']})
    assert anonimo.get('/api/auth/eu').json['papel'] == 'cliente'


def test_login_errado_e_bloqueio_apos_falhas(anonimo):
    for _ in range(5):
        assert anonimo.post('/api/auth/login', json={'email': 'cliente@valturismo.example', 'senha': 'errada123'}).status_code == 401
    r = anonimo.post('/api/auth/login', json={'email': 'cliente@valturismo.example', 'senha': 'Cliente@2026demo'})
    assert r.status_code == 429


def test_corpo_precisa_ser_json(anonimo):
    r = anonimo.post('/api/auth/login', data={'email': 'a@b.co', 'senha': 'x'})
    assert r.status_code == 400


def test_sem_login_nao_acessa_reservas(anonimo):
    assert anonimo.get('/api/reservas').status_code == 401
    assert anonimo.post('/api/reservas', json={}).status_code == 401


def test_cliente_nao_acessa_area_da_equipe(como):
    c = como('cliente')
    assert c.get('/api/clientes').status_code == 403
    assert c.post('/api/admin/pacotes', json={}).status_code == 403
    assert c.patch('/api/reservas/1/status', json={'status': 'concluida'}).status_code == 403


def test_atendente_ve_tudo_mas_nao_administra(como):
    c = como('atendente')
    assert len(c.get('/api/reservas').json) == 2 and c.get('/api/clientes').status_code == 200
    assert c.post('/api/admin/saidas', json={}).status_code == 403
    assert c.patch('/api/admin/usuarios/4/papel', json={'papel': 'admin'}).status_code == 403


def test_cliente_nao_ve_reserva_de_outro_cliente(como):
    assert como('davi').get('/api/reservas').json == []
    assert como('davi').get('/api/reservas/1').status_code == 404  # 404, e não 403, para não revelar que existe
    assert como('davi').post('/api/reservas/1/cancelar', json={}).status_code == 404


def test_admin_altera_papel_mas_nao_o_proprio(como):
    c = como('admin')
    assert c.patch('/api/admin/usuarios/4/papel', json={'papel': 'atendente'}).status_code == 200
    assert c.patch('/api/admin/usuarios/1/papel', json={'papel': 'cliente'}).status_code == 403
    assert c.patch('/api/admin/usuarios/4/papel', json={'papel': 'root'}).status_code == 422


def test_admin_cria_pacote_e_saida(como, anonimo):
    c = como('admin')
    corpo = {'destino_slug': 'salvador', 'nome': 'Pelô à Noite', 'descricao': 'Roteiro noturno pelo Pelourinho.',
             'dias': 3, 'noites': 2, 'transporte': 'aviao', 'perfil': 'praia', 'preco': 2100}
    assert c.post('/api/admin/pacotes', json=corpo).status_code == 201
    assert c.post('/api/admin/pacotes', json=corpo).status_code == 409
    assert anonimo.get('/api/pacotes/pelo-a-noite').json['preco'] == 2100
    assert c.patch('/api/admin/pacotes/pelo-a-noite', json={'ativo': False}).status_code == 200
    assert anonimo.get('/api/pacotes/pelo-a-noite').status_code == 404
    assert c.post('/api/admin/saidas', json={'pacote': 'salvador', 'data': '2020-01-01', 'vagas': 5}).status_code == 422


def test_erro_interno_nao_vaza_detalhes(app, anonimo):
    @app.get('/api/boom')
    def boom():
        raise RuntimeError('segredo interno')
    app.config['TESTING'] = False
    app.config['PROPAGATE_EXCEPTIONS'] = False
    r = anonimo.get('/api/boom')
    assert r.status_code == 500 and 'segredo' not in r.get_data(as_text=True)
