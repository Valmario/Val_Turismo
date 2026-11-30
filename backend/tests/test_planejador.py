"""Planejador inteligente de viagens (demonstrativo): validação, motor de regras, roteiros salvos e isolamento entre clientes."""
import pytest

ENTRADA = {'origem': 'Fortaleza', 'destino': '', 'orcamento': 6000, 'viajantes': 2, 'criancas': 0, 'dias': 5, 'periodo': '2027-01', 'tipo_viagem': 'praia', 'preferencias': ['gastronomia']}


def gerar(c, **mudancas):
    return c.post('/api/planejador/gerar', json=ENTRADA | mudancas)


def test_plano_completo_e_demonstrativo(anonimo):
    r = gerar(anonimo); assert r.status_code == 200
    j = r.get_json(); d = j['destino']
    assert j['demonstrativo'] is True and 'demonstrativas' in j['aviso'].lower() or 'demonstrativ' in j['aviso'].lower()
    assert len(d['roteiro']) == 5 and [x['dia'] for x in d['roteiro']] == [1, 2, 3, 4, 5]
    assert d['fotos'] and d['atracoes'] and d['passeios'] and d['alimentacao']['pratos'] and len(j['sugestoes']) == 4
    c = d['custos']; assert c['total'] == sum(l['valor'] for l in c['linhas']) and c['situacao'] in ('cabe', 'apertado', 'acima')
    assert sum(d['pontuacao'][k] for k in ('tipo', 'preferencias', 'orcamento', 'epoca')) == d['pontuacao']['total'] <= 100


def test_deterministico(anonimo):
    assert gerar(anonimo).get_json() == gerar(anonimo).get_json()


def test_destino_escolhido_vem_primeiro_e_na_mesma_cidade_nao_ha_transporte(anonimo):
    j = gerar(anonimo, destino='jericoacoara').get_json()
    assert j['destino']['slug'] == 'jericoacoara' and j['escolhido_pelo_usuario'] and all(s['slug'] != 'jericoacoara' for s in j['sugestoes'])
    local = gerar(anonimo, destino='fortaleza').get_json()['destino']['custos']
    assert local['transporte']['ida_volta'] == 0 and local['hospedagem']['total'] == 0


def test_orcamento_baixo_fica_acima_e_alta_temporada_custa_mais(anonimo):
    assert gerar(anonimo, destino='gramado', orcamento=300).get_json()['destino']['custos']['situacao'] == 'acima'
    alta = gerar(anonimo, destino='jericoacoara', periodo='2027-01').get_json()['destino']['custos']['hospedagem']['total']
    baixa = gerar(anonimo, destino='jericoacoara', periodo='2027-04').get_json()['destino']['custos']['hospedagem']['total']
    assert alta > baixa


def test_preferencias_mudam_o_roteiro(anonimo):
    a = gerar(anonimo, destino='jericoacoara', preferencias=[], tipo_viagem='praia').get_json()['destino']['roteiro']
    b = gerar(anonimo, destino='jericoacoara', preferencias=['aventura_ativa'], tipo_viagem='aventura').get_json()['destino']['roteiro']
    assert a != b


@pytest.mark.parametrize('mudanca', [{'origem': 'Paris'}, {'destino': 'marte'}, {'orcamento': 10}, {'viajantes': 0}, {'dias': 1}, {'dias': 16}, {'periodo': '2027-13'}, {'tipo_viagem': 'x'},
                                     {'preferencias': ['x']}, {'criancas': 2}, {'dias': True}, {'viajantes': '2'}])
def test_validacao(anonimo, mudanca):
    assert gerar(anonimo, **mudanca).status_code == 422


def test_salvar_exige_login_de_cliente(anonimo, como):
    assert anonimo.post('/api/planejador/roteiros', json={'entrada': ENTRADA}).status_code == 401
    assert anonimo.get('/api/planejador/roteiros').status_code == 401
    assert como('admin').post('/api/planejador/roteiros', json={'entrada': ENTRADA}).status_code == 403


def test_salvar_listar_abrir_renomear_excluir_e_isolamento(como):
    c, outro = como('cliente'), como('davi')
    r = c.post('/api/planejador/roteiros', json={'entrada': ENTRADA, 'plano': {'destino': {'nome': 'FALSO'}}, 'titulo': 'Minha viagem'}); assert r.status_code == 201
    rid = r.get_json()['id']; assert r.get_json()['titulo'] == 'Minha viagem' and r.get_json()['destino'] != 'FALSO'  # o plano do navegador é ignorado
    assert [x['id'] for x in c.get('/api/planejador/roteiros').get_json()] == [rid]
    assert c.get(f'/api/planejador/roteiros/{rid}').get_json()['plano']['destino']['roteiro']
    assert any(x['id'] == rid for x in c.get('/api/cliente/painel').get_json()['roteiros'])
    assert outro.get('/api/planejador/roteiros').get_json() == []
    for metodo, corpo in ((outro.get, None), (outro.patch, {'titulo': 'Roubado'}), (outro.delete, {})):
        assert (metodo(f'/api/planejador/roteiros/{rid}', json=corpo) if corpo is not None else metodo(f'/api/planejador/roteiros/{rid}')).status_code == 404
    assert c.patch(f'/api/planejador/roteiros/{rid}', json={'titulo': 'Outro nome'}).get_json()['titulo'] == 'Outro nome'
    assert c.delete(f'/api/planejador/roteiros/{rid}', json={}).status_code == 200 and c.get('/api/planejador/roteiros').get_json() == []


def test_limite_de_20_roteiros(como):
    c = como('cliente')
    for _ in range(20):
        assert c.post('/api/planejador/roteiros', json={'entrada': ENTRADA}).status_code == 201
    assert c.post('/api/planejador/roteiros', json={'entrada': ENTRADA}).status_code == 409


def test_salvar_com_entrada_invalida(como):
    assert como('cliente').post('/api/planejador/roteiros', json={'entrada': {**ENTRADA, 'dias': 0}}).status_code == 422
    assert como('cliente').post('/api/planejador/roteiros', json={}).status_code == 422
