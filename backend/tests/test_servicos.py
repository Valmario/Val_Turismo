from datetime import date, timedelta

FUT = lambda n: (date.today() + timedelta(days=n)).isoformat()
ADM = '/api/admin/servicos/'


def test_voos_ida_e_volta_com_total_por_passageiros(anonimo):
    r = anonimo.post('/api/servicos/voos/busca', json={'origem': 'fortaleza', 'destino': 'Salvador', 'ida': FUT(20), 'volta': FUT(25), 'passageiros': 3}).json
    assert len(r['ida']) == 3 and len(r['volta']) == 3 and 'Não são ofertas' in r['aviso']
    x = r['ida'][0]
    assert x['origem'] == 'Fortaleza' and x['total'] == x['preco'] * 3 and x['escalas'] == 0 and x['duracao_min'] == 120 and 'Demo' in x['companhia']
    assert all(a['preco'] <= b['preco'] for a, b in zip(r['ida'], r['ida'][1:]))
    foz = anonimo.post('/api/servicos/voos/busca', json={'origem': 'Fortaleza', 'destino': 'Foz do Iguaçu', 'ida': FUT(20), 'passageiros': 1}).json
    assert foz['volta'] is None and foz['ida'][0]['escalas'] == 1 and 'escala' in foz['ida'][0]['escalas_info']


def test_busca_de_voos_valida(anonimo):
    r = anonimo.post('/api/servicos/voos/busca', json={'origem': 'Fortaleza', 'destino': 'fortaleza', 'ida': FUT(-2), 'volta': FUT(-5), 'passageiros': 0})
    assert r.status_code == 422 and {'destino', 'ida', 'passageiros'} <= set(r.json['erro']['campos'])
    assert anonimo.post('/api/servicos/voos/busca', json={'origem': 'Fortaleza', 'destino': 'Lua', 'ida': FUT(5), 'passageiros': 1}).json['ida'] == []


def test_hoteis_calculam_noites_e_quartos_necessarios(anonimo):
    r = anonimo.post('/api/servicos/hoteis/busca', json={'destino': 'jericoacoara', 'entrada': FUT(30), 'saida': FUT(33), 'hospedes': 3}).json
    assert r['noites'] == 3 and len(r['hoteis']) == 2
    h = r['hoteis'][0]
    q = next(q for q in h['quartos'] if q['capacidade'] == 2)
    assert q['quartos_necessarios'] == 2 and q['total'] == q['diaria'] * 3 * 2
    assert h['capa'] and h['galeria'] and h['nota'] and all('demonstração' in a['autor'] for a in h['avaliacoes'])
    assert r['hoteis'][0]['a_partir_de'] <= r['hoteis'][1]['a_partir_de']
    cinco = anonimo.post('/api/servicos/hoteis/busca', json={'entrada': FUT(30), 'saida': FUT(31), 'hospedes': 2, 'categoria_min': 5}).json['hoteis']
    assert [h['nome'] for h in cinco] == ['Resort Galés Verde']
    assert anonimo.post('/api/servicos/hoteis/busca', json={'entrada': FUT(30), 'saida': FUT(90), 'hospedes': 2}).status_code == 422
    assert anonimo.post('/api/servicos/hoteis/busca', json={'destino': 'xx', 'entrada': FUT(30), 'saida': FUT(31), 'hospedes': 2}).status_code == 404


def test_veiculos_taxa_de_devolucao_em_local_diferente(anonimo):
    base = {'cidade': 'Fortaleza', 'retirada_local': 'Aeroporto de Fortaleza', 'devolucao_local': 'Aeroporto de Fortaleza', 'retirada': FUT(10), 'devolucao': FUT(14)}
    igual = anonimo.post('/api/servicos/veiculos/busca', json=base).json
    assert igual['dias'] == 4 and len(igual['veiculos']) == 4 and igual['taxa_devolucao'] == 0
    v = igual['veiculos'][0]
    assert v['total'] == v['diaria'] * 4 and 'Condições demonstrativas' in v['condicoes']
    outro = anonimo.post('/api/servicos/veiculos/busca', json={**base, 'devolucao_local': 'Rodoviária', 'passageiros': 6}).json
    assert [x['categoria'] for x in outro['veiculos']] == ['minivan'] and outro['veiculos'][0]['total'] == outro['veiculos'][0]['diaria'] * 4 + 80
    assert anonimo.post('/api/servicos/veiculos/busca', json={**base, 'retirada_local': 'Praça Fantasma'}).json['veiculos'] == []


def test_opcoes_das_telas(anonimo):
    o = anonimo.get('/api/servicos/opcoes').json
    assert 'Fortaleza' in o['cidades_voo'] and ['jericoacoara', 'Jericoacoara'] in o['destinos_hotel'] and 'Rodoviária' in o['locais_veiculo']['Fortaleza']


def test_admin_gerencia_os_tres_servicos(como, anonimo):
    adm, cliente = como('admin'), como('cliente')
    assert cliente.get(ADM + 'voos').status_code == 403 and anonimo.get(ADM + 'voos').status_code == 401
    assert adm.get(ADM + 'avioes').status_code == 404
    # voo
    novo = {'companhia': 'Gama Demo', 'numero': 'GD 77', 'origem': 'Fortaleza', 'destino': 'Belém', 'partida': '09:15', 'chegada': '11:00', 'escalas': 0, 'preco': 450}
    assert adm.post(ADM + 'voos', json={**novo, 'partida': '9h'}).status_code == 422
    v = adm.post(ADM + 'voos', json=novo).json
    assert v['preco'] == 450 and v['duracao_min'] == 105 and v['ativo'] is True
    busca = lambda: anonimo.post('/api/servicos/voos/busca', json={'origem': 'Fortaleza', 'destino': 'Belém', 'ida': FUT(9), 'passageiros': 1}).json['ida']
    assert len(busca()) == 1
    assert adm.patch(f"{ADM}voos/{v['id']}", json={'preco': 520, 'escalas': 1}).status_code == 422  # escala sem descrição
    assert adm.patch(f"{ADM}voos/{v['id']}", json={'preco': 520}).json['preco'] == 520 and busca()[0]['preco'] == 520
    assert adm.patch(f"{ADM}voos/{v['id']}", json={'ativo': False}).json['ativo'] is False and busca() == []
    assert adm.delete(f"{ADM}voos/{v['id']}", json={}).status_code == 200 and adm.delete(f"{ADM}voos/{v['id']}", json={}).status_code == 404
    # hotel, com os textos de linha que a tela envia
    h = adm.post(ADM + 'hoteis', json={'nome': 'Hotel Teste Demo', 'destino_slug': 'gramado', 'localizacao': 'Rua das Hortênsias, 10', 'categoria': 3, 'comodidades': 'Wi-Fi\nCafé da manhã',
                                         'quartos': 'Standard | 2 | 300\nFamília | 4 | 450', 'avaliacoes': 'Ana (demonstração) | 9 | Gostei muito do café.'})
    assert h.status_code == 201 and h.json['nota'] == 9.0 and h.json['quartos'][1]['diaria'] == 450 and h.json['slug'] == 'hotel-teste-demo'
    assert adm.post(ADM + 'hoteis', json={'nome': 'Hotel Teste Demo', 'destino_slug': 'gramado', 'localizacao': 'Rua X, 1', 'categoria': 3, 'comodidades': 'Wi-Fi', 'quartos': 'Standard | 2 | 300'}).status_code == 409
    ruim = adm.post(ADM + 'hoteis', json={'nome': 'Hotel Ruim', 'destino_slug': 'gramado', 'localizacao': 'Rua X, 1', 'categoria': 9, 'comodidades': 'Wi-Fi', 'quartos': 'Standard | dois | 300'})
    assert ruim.status_code == 422 and {'categoria', 'quartos'} <= set(ruim.json['erro']['campos'])
    assert adm.post(ADM + 'hoteis', json={**h.json, 'nome': 'Outro', 'destino_slug': 'nao-existe'}).status_code == 422
    edit = adm.patch(f"{ADM}hoteis/{h.json['id']}", json={'quartos': 'Standard | 2 | 280'}).json
    assert edit['quartos'] == [{'tipo': 'Standard', 'capacidade': 2, 'diaria': 280}] and edit['avaliacoes']  # o que não foi enviado fica
    # veículo
    c = adm.post(ADM + 'veiculos', json={'categoria': 'suv', 'modelo': 'SUV 2.0 ou similar', 'cidade': 'Belém', 'locais': ['Aeroporto de Belém'], 'passageiros': 5, 'malas': 3,
                                         'cambio': 'automatico', 'diaria': 300, 'condicoes': 'Condições demonstrativas de locação.'})
    assert c.status_code == 201 and c.json['diaria'] == 300
    assert adm.post(ADM + 'veiculos', json={**c.json, 'categoria': 'foguete'}).status_code == 422
    assert len(adm.get(ADM + 'veiculos').json) == 25 and len(adm.get(ADM + 'hoteis').json) == 18


def test_cotacao_vira_orcamento_com_valores_do_servidor(como, anonimo):
    voos = anonimo.post('/api/servicos/voos/busca', json={'origem': 'Fortaleza', 'destino': 'Recife', 'ida': FUT(20), 'volta': FUT(24), 'passageiros': 2}).json
    corpo = {'tipo': 'voo', 'origem': 'Fortaleza', 'destino': 'Recife', 'ida': FUT(20), 'volta': FUT(24), 'passageiros': 2, 'voo_ida': voos['ida'][0]['id'], 'voo_volta': voos['volta'][0]['id'],
             'nome': 'Maria Teste', 'telefone': '85999991234'}
    r = anonimo.post('/api/servicos/orcamento', json=corpo)
    assert r.status_code == 201
    assert anonimo.post('/api/servicos/orcamento', json={**corpo, 'voo_ida': 99999}).status_code == 422
    h = anonimo.post('/api/servicos/hoteis/busca', json={'destino': 'salvador', 'entrada': FUT(30), 'saida': FUT(33), 'hospedes': 2}).json['hoteis'][0]
    ch = anonimo.post('/api/servicos/orcamento', json={'tipo': 'hotel', 'destino': 'salvador', 'entrada': FUT(30), 'saida': FUT(33), 'hospedes': 2, 'hotel': h['id'], 'quarto': h['quartos'][0]['tipo'],
                                                       'nome': 'Maria Teste', 'telefone': '85999991234'})
    assert ch.status_code == 201
    cv = anonimo.post('/api/servicos/orcamento', json={'tipo': 'veiculo', 'cidade': 'Natal', 'retirada_local': 'Ponta Negra', 'devolucao_local': 'Ponta Negra', 'retirada': FUT(5), 'devolucao': FUT(8),
                                                       'veiculo': anonimo.post('/api/servicos/veiculos/busca', json={'cidade': 'Natal', 'retirada_local': 'Ponta Negra', 'devolucao_local': 'Ponta Negra', 'retirada': FUT(5), 'devolucao': FUT(8)}).json['veiculos'][0]['id'],
                                                       'nome': 'Maria Teste', 'telefone': '85999991234'})
    assert cv.status_code == 201
    fila = {x['id']: x for x in como('atendente').get('/api/orcamentos').json}
    assert '[Passagem]' in fila[r.json['id']]['mensagem'] and 'Total demonstrativo' in fila[r.json['id']]['mensagem'] and fila[r.json['id']]['pessoas'] == 2
    assert fila[ch.json['id']]['servico'] == 'hospedagem' and fila[ch.json['id']]['noites'] == 3 and fila[ch.json['id']]['destino'] == 'Salvador'
    assert '[Veículo]' in fila[cv.json['id']]['mensagem']
    assert anonimo.post('/api/servicos/orcamento', json={'tipo': 'navio'}).status_code == 422
