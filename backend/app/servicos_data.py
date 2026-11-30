"""Dados DEMONSTRATIVOS dos serviços avulsos: companhias, hotéis, avaliações e locadoras são inventados para o projeto de estudo."""
import json

COMPANHIAS = (('Alfa Demo Aéreas', 'AD'), ('Beta Demo Linhas', 'BD'), ('Ventos Demo', 'VD'))
# destino, preço-base por trecho (R$), minutos de voo, escalas, descrição da escala
ROTAS = (('Salvador', 390, 120, 0, ''), ('Recife', 280, 80, 0, ''), ('Natal', 240, 70, 0, ''), ('São Luís', 330, 85, 0, ''),
         ('Maceió', 360, 100, 0, ''), ('Rio de Janeiro', 620, 195, 0, ''), ('São Paulo', 580, 210, 0, ''),
         ('Foz do Iguaçu', 790, 330, 1, 'Uma escala em São Paulo, com conexão de cerca de 1h30'))
SAIDAS = (('06:40', 1.00), ('14:20', .92), ('20:30', .85))  # horário de partida e fator do preço


def _hora(h, minutos):
    t = (int(h[:2]) * 60 + int(h[3:]) + minutos) % 1440
    return f'{t // 60:02d}:{t % 60:02d}'


def voos():
    linhas, n = [], 0
    for cidade, preco, dur, esc, info in ROTAS:
        for ida in (True, False):
            for i, (hora, fator) in enumerate(SAIDAS[:2 if esc else 3]):
                comp, sigla = COMPANHIAS[(n + i) % 3]
                n += 1
                origem, destino = ('Fortaleza', cidade) if ida else (cidade, 'Fortaleza')
                linhas.append((comp, f'{sigla} {1000 + n}', origem, destino, hora, _hora(hora, dur), esc, info,
                               'Bagagem de mão de 10 kg. Despachada de 23 kg opcional (valor demonstrativo).' if i else 'Bagagem de mão de 10 kg inclusa.',
                               round(preco * fator * (1 if ida else 1.03)) * 100))
    return linhas


COMOD_PRAIA = ['Café da manhã', 'Wi-Fi', 'Piscina', 'Ar-condicionado', 'Recepção 24 horas']
# destino, nome, localização, estrelas, comodidades, quartos (tipo, pessoas, diária R$)
HOTEIS = (
    ('jericoacoara', 'Pousada Maré Mansa', 'Rua Principal, vila de Jericoacoara, a 4 minutos da duna', 3, COMOD_PRAIA, (('Standard casal', 2, 340), ('Superior com varanda', 3, 460))),
    ('jericoacoara', 'Hotel Duna Dourada', 'Beira da lagoa, 800 m da vila', 4, COMOD_PRAIA + ['Spa', 'Restaurante'], (('Standard', 2, 520), ('Suíte vista lagoa', 3, 740), ('Família', 4, 880))),
    ('fortaleza', 'Hotel Sol Poente', 'Av. Beira Mar, Meireles, de frente para o mar', 4, COMOD_PRAIA + ['Academia', 'Estacionamento'], (('Standard', 2, 290), ('Superior vista mar', 3, 410), ('Família', 4, 520))),
    ('fortaleza', 'Pousada Alísio', 'Rua Silva Jatahy, Meireles', 2, ['Café da manhã', 'Wi-Fi', 'Ar-condicionado'], (('Econômico', 2, 160), ('Standard', 3, 210))),
    ('canoa-quebrada', 'Pousada Falésia Rosa', 'Rua Dragão do Mar, Broadway, Canoa Quebrada', 3, COMOD_PRAIA, (('Standard', 2, 260), ('Superior', 3, 340))),
    ('guaramiranga', 'Chalé da Neblina', 'Estrada da Serra, Guaramiranga', 3, ['Café da manhã', 'Wi-Fi', 'Lareira', 'Estacionamento'], (('Chalé casal', 2, 380), ('Chalé família', 4, 560))),
    ('porto-de-galinhas', 'Hotel Piscinas Naturais', 'Av. Beira Mar, Porto de Galinhas, a pé da praia', 4, COMOD_PRAIA + ['Spa', 'Restaurante'], (('Standard', 2, 420), ('Superior', 3, 560), ('Família', 4, 690))),
    ('lencois-maranhenses', 'Pousada Lagoa Azul', 'Centro de Barreirinhas, a 300 m do cais', 3, ['Café da manhã', 'Wi-Fi', 'Piscina', 'Ar-condicionado'], (('Standard', 2, 270), ('Família', 4, 410))),
    ('salvador', 'Hotel Pelô Demo Palace', 'Largo do Pelourinho, Centro Histórico', 4, COMOD_PRAIA + ['Restaurante'], (('Standard', 2, 310), ('Superior', 3, 430))),
    ('salvador', 'Pousada Barra do Farol', 'Rua Marquês de Leão, Barra', 3, COMOD_PRAIA, (('Standard', 2, 240), ('Família', 4, 360))),
    ('maragogi', 'Resort Galés Verde', 'Praia de Maragogi, a 200 m dos corais', 5, COMOD_PRAIA + ['Spa', 'Academia', 'Restaurante', 'Kids club'], (('Standard', 2, 780), ('Suíte', 3, 990), ('Família', 4, 1190))),
    ('rio-de-janeiro', 'Hotel Carioca Mirante', 'Rua Francisco Otaviano, Ipanema, a 150 m da praia', 4, COMOD_PRAIA + ['Academia'], (('Standard', 2, 450), ('Superior', 3, 610))),
    ('rio-de-janeiro', 'Hostel Pão Doce', 'Rua Joaquim Silva, Lapa', 1, ['Café da manhã', 'Wi-Fi', 'Cozinha compartilhada'], (('Quarto coletivo', 1, 90), ('Privativo', 2, 210))),
    ('foz-do-iguacu', 'Hotel Três Fronteiras', 'Av. das Cataratas, a 10 min do Parque', 4, COMOD_PRAIA + ['Restaurante', 'Estacionamento'], (('Standard', 2, 330), ('Família', 4, 470))),
    ('gramado', 'Pousada Lareira Azul', 'Rua Garibaldi, centro de Gramado', 4, ['Café da manhã', 'Wi-Fi', 'Lareira', 'Aquecimento', 'Spa'], (('Standard', 2, 480), ('Superior', 3, 640))),
    ('bonito', 'Pousada Rio Cristal', 'Rua Pilad Rebuá, centro de Bonito', 3, ['Café da manhã', 'Wi-Fi', 'Piscina', 'Ar-condicionado'], (('Standard', 2, 310), ('Família', 4, 450))),
    ('maragogi', 'Pousada Peixe-Boi', 'Rua das Palmeiras, Maragogi', 2, ['Café da manhã', 'Wi-Fi', 'Ar-condicionado'], (('Econômico', 2, 190), ('Standard', 3, 250))),
)
AUTORES = ('Ana (demonstração)', 'Bruno (demonstração)', 'Carla (demonstração)', 'Diego (demonstração)', 'Elisa (demonstração)')
COMENTARIOS = ('Café da manhã caprichado e quarto limpo.', 'Localização ótima, deu para fazer tudo a pé.', 'Atendimento atencioso na recepção.',
               'Bom custo-benefício para o que oferece.', 'Quarto confortável, só o Wi-Fi oscilou um pouco.', 'Voltaria com a família sem pensar.')


def hoteis():
    for n, (dest, nome, local, estrelas, comod, quartos) in enumerate(HOTEIS):
        aval = [{'autor': AUTORES[(n + i) % 5], 'nota': 7 + (n + 3 * i) % 4, 'texto': COMENTARIOS[(n + 2 * i) % 6]} for i in range(3)]
        yield (dest, nome, local, estrelas, json.dumps(comod, ensure_ascii=False),
               json.dumps([{'tipo': t, 'capacidade': c, 'diaria': d} for t, c, d in quartos], ensure_ascii=False), json.dumps(aval, ensure_ascii=False))


LOCADORA = 'Locadora fictícia, demonstração'
CIDADES = {'Fortaleza': (1.0, ['Aeroporto de Fortaleza', 'Beira Mar (Meireles)', 'Rodoviária']), 'Salvador': (1.05, ['Aeroporto de Salvador', 'Barra', 'Pelourinho']),
           'Recife': (1.05, ['Aeroporto do Recife', 'Boa Viagem']), 'Natal': (1.0, ['Aeroporto de Natal', 'Ponta Negra']),
           'Rio de Janeiro': (1.3, ['Aeroporto do Galeão', 'Ipanema', 'Centro']), 'Gramado': (1.2, ['Centro de Gramado', 'Aeroporto de Caxias do Sul'])}
CATEGORIAS = (('economico', 'Hatch 1.0 ou similar', 4, 2, 'manual', 110), ('compacto', 'Hatch 1.6 automático ou similar', 5, 2, 'automatico', 150),
              ('suv', 'SUV 1.6 ou similar', 5, 3, 'automatico', 260), ('minivan', 'Minivan 7 lugares ou similar', 7, 4, 'automatico', 330))
CONDICOES = ('Idade mínima de 21 anos e habilitação com 2 anos ou mais. Caução no cartão de crédito de R$ 800. Quilometragem livre. '
             'Combustível: devolver com o mesmo nível. Seguro básico incluso. Taxa de R$ 80 para devolver em local diferente. Condições demonstrativas.')
TAXA_DEVOLUCAO = 80


def veiculos():
    for cidade, (fator, locais) in CIDADES.items():
        for cat, modelo, pax, malas, cambio, diaria in CATEGORIAS:
            yield (cat, modelo, cidade, json.dumps(locais, ensure_ascii=False), pax, malas, cambio, round(diaria * fator) * 100, CONDICOES)
