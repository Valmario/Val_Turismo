import sqlite3
from datetime import date, timedelta

from backend.app import create_app
from backend.app.db import SCHEMA

NOVO = {'destino_slug': 'salvador', 'nome': 'Pelô à Noite', 'descricao': 'Roteiro noturno pelo Pelourinho, com música e culinária.', 'dias': 3, 'noites': 2,
        'transporte': 'onibus', 'perfil': 'praia', 'preco': 2100, 'preco_casal': 3800, 'hospedagem': 'Pousada no Pelourinho', 'alimentacao': 'Café da manhã',
        'categorias': ['romantico', 'promocional'], 'passeios': ['Pelourinho à noite'], 'nao_inclui': ['Bebidas'], 'formas_pagamento': ['pix', 'cartao'],
        'condicoes': 'Cancelamento grátis até 10 dias antes. Valores fictícios.'}
FUTURO = lambda n: (date.today() + timedelta(days=n)).isoformat()


def test_pacote_publico_traz_todos_os_campos_do_modulo(anonimo):
    p = anonimo.get('/api/pacotes/jericoacoara').json
    assert p['categorias'] == ['nacional', 'romantico'] and p['preco'] == 2490 and p['preco_casal'] == 4580
    assert p['hospedagem'] and p['alimentacao'] and p['passeios'] and p['nao_inclui'] and p['condicoes'] and p['formas_pagamento'] == ['pix', 'cartao', 'boleto']
    assert len(p['galeria']) == 5 and p['capa']
    s = p['proxima_saida']  # saída, retorno (saída + dias - 1) e vagas
    assert s['retorno'] == (date.fromisoformat(s['data']) + timedelta(days=p['dias'] - 1)).isoformat() and s['vagas_disponiveis'] > 0
    assert p['vagas'] == sum(x['vagas_disponiveis'] for x in p['saidas']) and p['esgotado'] is False


def test_filtro_por_categoria(anonimo):
    slugs = lambda c: {p['slug'] for p in anonimo.get('/api/pacotes?categoria=' + c).json}
    assert slugs('promocional') == {'guaramiranga', 'porto-de-galinhas', 'salvador'}
    assert len(slugs('nacional')) == 12 and slugs('internacional') == set() and 'foz-do-iguacu' in slugs('excursao')


def test_admin_cadastra_pacote_completo_e_controla_condicoes(como, anonimo):
    adm = como('admin')
    r = adm.post('/api/admin/pacotes', json=NOVO)
    assert r.status_code == 201 and r.json['slug'] == 'pelo-a-noite' and r.json['transporte'] == 'onibus' and r.json['preco_casal'] == 3800
    assert anonimo.get('/api/pacotes/pelo-a-noite').json['categorias'] == ['nacional', 'romantico', 'promocional']
    novo = adm.patch('/api/admin/pacotes/pelo-a-noite', json={'preco': 1900, 'preco_casal': None, 'condicoes': 'Nova regra comercial de teste.', 'formas_pagamento': ['pix']}).json
    assert novo['preco'] == 1900 and novo['preco_casal'] is None and novo['formas_pagamento'] == ['pix'] and novo['hospedagem'] == 'Pousada no Pelourinho'
    assert adm.patch('/api/admin/pacotes/pelo-a-noite', json={'ativo': False}).json['ativo'] is False  # disponibilidade
    assert anonimo.get('/api/pacotes/pelo-a-noite').status_code == 404
    assert 'pelo-a-noite' in {p['slug'] for p in adm.get('/api/admin/pacotes').json}  # o admin continua vendo
    assert adm.delete('/api/admin/pacotes/pelo-a-noite', json={}).status_code == 200


def test_validacao_do_pacote(como):
    adm = como('admin')
    r = adm.post('/api/admin/pacotes', json={**NOVO, 'noites': 5, 'preco_casal': 9000, 'categorias': ['nacional'], 'formas_pagamento': ['cheque'], 'transporte': 'barco'})
    assert r.status_code == 422 and {'noites', 'preco_casal', 'categorias', 'formas_pagamento', 'transporte'} <= set(r.json['erro']['campos'])
    assert adm.patch('/api/admin/pacotes/jericoacoara', json={}).status_code == 422
    assert adm.post('/api/admin/pacotes', json={**NOVO, 'nome': 'Jericoacoara'}).status_code == 409  # o endereço do pacote nasce do nome
    assert adm.post('/api/admin/pacotes', json={**NOVO, 'destino_slug': 'nao-existe'}).status_code == 422


def test_so_admin_mexe_em_pacotes_e_saidas(como, anonimo):
    assert anonimo.get('/api/admin/pacotes').status_code == 401
    for quem in ('cliente', 'atendente'):
        c = como(quem)
        assert c.get('/api/admin/pacotes').status_code == 403
        assert c.delete('/api/admin/pacotes/jericoacoara', json={}).status_code == 403
        assert c.patch('/api/admin/saidas/1', json={'vagas': 5}).status_code == 403


def test_admin_gere_datas_e_vagas_das_saidas(como, anonimo):
    adm = como('admin')
    s = adm.post('/api/admin/saidas', json={'pacote': 'maragogi', 'data': FUTURO(400), 'vagas': 10}).json
    assert adm.patch(f"/api/admin/saidas/{s['id']}", json={'vagas': 12, 'data': FUTURO(401)}).json['vagas_disponiveis'] == 12
    cliente = como('davi')
    assert cliente.post('/api/reservas', json={'pessoas': 3, 'itens': [{'pacote': 'maragogi', 'saida_id': s['id']}]}).status_code == 201
    assert adm.patch(f"/api/admin/saidas/{s['id']}", json={'vagas': 2}).status_code == 409  # já há 3 reservadas
    assert adm.patch(f"/api/admin/saidas/{s['id']}", json={'vagas': 5}).json['vagas_disponiveis'] == 2
    assert adm.patch(f"/api/admin/saidas/{s['id']}", json={'data': FUTURO(60)}).status_code == 409  # data fixa com reservas
    assert adm.delete(f"/api/admin/saidas/{s['id']}", json={}).status_code == 409
    livre = adm.post('/api/admin/saidas', json={'pacote': 'maragogi', 'data': FUTURO(90), 'vagas': 4}).json
    assert adm.delete(f"/api/admin/saidas/{livre['id']}", json={}).status_code == 200
    assert adm.patch('/api/admin/saidas/99999', json={'vagas': 3}).status_code == 404
    assert adm.patch(f"/api/admin/saidas/{s['id']}", json={'data': '2020-01-01'}).status_code == 422


def test_esgotado_quando_nao_resta_vaga(como, anonimo):
    adm = como('admin')
    adm.post('/api/admin/pacotes', json={**NOVO, 'nome': 'Última Vaga'})
    s = adm.post('/api/admin/saidas', json={'pacote': 'ultima-vaga', 'data': FUTURO(30), 'vagas': 1}).json
    assert anonimo.get('/api/pacotes/ultima-vaga').json['esgotado'] is False
    assert como('davi').post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'ultima-vaga', 'saida_id': s['id']}]}).status_code == 201
    p = anonimo.get('/api/pacotes/ultima-vaga').json
    assert p['esgotado'] is True and p['proxima_saida'] is None and p['vagas'] == 0
    assert adm.delete('/api/admin/pacotes/ultima-vaga', json={}).status_code == 409  # há reserva: só desativar


def test_valor_para_casal_vale_para_duas_pessoas(como):
    c = como('davi')
    s = c.get('/api/pacotes/jericoacoara/saidas').json[0]
    item = [{'pacote': 'jericoacoara', 'saida_id': s['id']}]
    assert c.post('/api/reservas', json={'pessoas': 2, 'itens': item}).json['valor_total_centavos'] == 458000
    assert c.post('/api/reservas', json={'pessoas': 3, 'itens': item}).json['valor_total_centavos'] == 3 * 249000  # sem casal para 3


def test_pagamento_respeita_as_formas_do_pacote(como):
    adm, c = como('admin'), como('davi')
    adm.patch('/api/admin/pacotes/jericoacoara', json={'formas_pagamento': ['pix']})
    s = c.get('/api/pacotes/jericoacoara/saidas').json[0]
    rid = c.post('/api/reservas', json={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': s['id']}]}).json['id']
    r = c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'boleto'})
    assert r.status_code == 422 and 'metodo' in r.json['erro']['campos']
    assert c.post(f'/api/reservas/{rid}/pagamentos', json={'metodo': 'pix'}).status_code in (200, 201)


def test_migracao_de_banco_antigo_de_pacotes(tmp_path):
    caminho = tmp_path / 'antigo.db'
    con = sqlite3.connect(caminho)
    con.executescript("""CREATE TABLE pacotes (id INTEGER PRIMARY KEY, destino_id INTEGER NOT NULL, slug TEXT NOT NULL UNIQUE, nome TEXT NOT NULL, descricao TEXT NOT NULL,
        dias INTEGER NOT NULL, noites INTEGER NOT NULL, transporte TEXT NOT NULL CHECK (transporte IN ('aviao', 'translado', 'local')),
        perfil TEXT NOT NULL CHECK (perfil IN ('praia', 'estrada')), preco_centavos INTEGER NOT NULL, ativo INTEGER NOT NULL DEFAULT 1);""")
    con.executescript(SCHEMA.read_text(encoding='utf-8'))
    con.execute("INSERT INTO destinos (slug, nome, uf, regiao, pais) VALUES ('gramado', 'Gramado', 'RS', 'brasil', 'Brasil')")
    con.execute("INSERT INTO pacotes (destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos) VALUES (1, 'gramado', 'Serra', 'Descrição longa o bastante', 5, 4, 'aviao', 'estrada', 419000)")
    con.execute("INSERT INTO saidas (pacote_id, data, vagas_total, vagas_disponiveis) VALUES (1, ?, 8, 8)", (FUTURO(30),))
    con.commit()
    con.close()
    app = create_app({'DATABASE': str(caminho), 'TESTING': True, 'SEED_DEMO': False})
    p = app.test_client().get('/api/pacotes/gramado').json
    assert p['preco'] == 4190 and p['hospedagem'] and p['preco_casal'] == 7710 and len(p['saidas']) == 1  # preço e saída mantidos, conteúdo preenchido
    assert app.test_client().get('/api/destinos/gramado').json['pacotes'][0]['slug'] == 'gramado'
