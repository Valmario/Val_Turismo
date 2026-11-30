"""Dados e pesos DEMONSTRATIVOS do Planejador Inteligente de Viagens. Nada aqui vem de fonte oficial nem de uma IA:
são regras e textos escritos para o projeto de estudo. Os lugares para comer são TIPOS de lugar, nunca estabelecimentos reais."""

AVISO = ('Sugestões demonstrativas, geradas por regras de recomendação locais (sem inteligência artificial externa e sem consulta a preços reais). '
         'Valores, horários e lugares são ilustrativos: confirme tudo com a equipe da Val Turismos antes de planejar uma viagem de verdade.')

# cidades de origem aceitas: (latitude, longitude)
ORIGENS = {'Fortaleza': (-3.7319, -38.5267), 'Recife': (-8.0476, -34.877), 'Natal': (-5.7945, -35.211), 'Salvador': (-12.9714, -38.5014), 'São Luís': (-2.5307, -44.3068),
           'Teresina': (-5.0892, -42.8019), 'Belém': (-1.4558, -48.4902), 'Brasília': (-15.7939, -47.8828), 'Goiânia': (-16.6869, -49.2648), 'Belo Horizonte': (-19.9167, -43.9345),
           'Rio de Janeiro': (-22.9068, -43.1729), 'São Paulo': (-23.5505, -46.6333), 'Curitiba': (-25.4284, -49.2733), 'Porto Alegre': (-30.0346, -51.2177)}

# tipo de viagem -> (rótulo, categorias do destino que combinam)
TIPOS_VIAGEM = {'praia': ('Praia e descanso', {'praias'}), 'romantica': ('Romântica', {'romantico'}), 'familia': ('Em família', {'familia'}),
                'aventura': ('Aventura', {'aventura'}), 'cultural': ('Cultural e histórica', {'cultural'}), 'natureza': ('Natureza e serra', {'natureza', 'serras'})}

# preferência -> (rótulo, palavras que, no nome de uma atração ou passeio, indicam que ela combina)
PREFERENCIAS = {
    'gastronomia': ('Gastronomia', ('culinária', 'café', 'chocolate', 'mercado', 'feira', 'barraca', 'aula de')),
    'fotografia': ('Fotografia e paisagens', ('pôr do sol', 'mirante', 'duna', 'lagoa', 'falésia', 'farol', 'panorâmico', 'piscinas', 'cataratas', 'cristo', 'pão de açúcar', 'galés')),
    'aventura_ativa': ('Aventura e esporte', ('buggy', 'kite', 'windsurf', '4x4', 'trilha', 'mergulho', 'tirolesa', 'flutuação', 'bicicleta', 'cachoeira', 'rafting', 'barco', 'jangada', 'rapel')),
    'descanso': ('Descanso', ('praia', 'piscina', 'pôr do sol', 'clima', 'spa', 'passeio de barco')),
    'historia': ('História e cultura', ('histór', 'igreja', 'pelourinho', 'museu', 'teatro', 'centro', 'elevador', 'casario', 'escadaria', 'feirinha')),
    'natureza': ('Natureza e ecoturismo', ('lagoa', 'mata', 'trilha', 'rio ', 'parque', 'cachoeira', 'dunas', 'piscinas', 'gruta', 'floresta', 'cataratas', 'galés')),
    'vida_noturna': ('Vida noturna', ('broadway', 'forró', 'noite', 'música', 'festival', 'bar')),
    'economia': ('Viajar com economia', ()),
    'conforto': ('Conforto', ()),
}

# o que combina com cada tipo de viagem ao escolher atrações e horários
PALAVRAS_TIPO = {'romantica': ('pôr do sol', 'jantar', 'mirante', 'farol', 'café', 'chocolate', 'barco'), 'familia': ('parque', 'beach', 'barco', 'jangada', 'piscinas', 'aquário', 'cataratas', 'passeio'),
                 'aventura': ('buggy', 'kite', 'trilha', '4x4', 'mergulho', 'flutuação', 'cachoeira', 'rapel'), 'cultural': ('histór', 'igreja', 'museu', 'centro', 'pelourinho', 'teatro'),
                 'praia': ('praia', 'jangada', 'piscinas', 'pôr do sol', 'barco'), 'natureza': ('trilha', 'mata', 'lagoa', 'parque', 'cachoeira', 'mirante', 'dunas')}

MESES = ('janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro')
ALTA, BAIXA = {12, 1, 7}, {3, 4, 5, 9, 10}      # meses de alta e baixa temporada (ilustrativo)
FATOR_ALTA, FATOR_BAIXA = 1.2, 0.9              # efeito na hospedagem
ATRACAO = 25                                    # ingresso/taxa médios de uma atração paga, por pessoa
FATOR_CRIANCA = 0.7                             # criança paga 70% de transporte, alimentação e passeios; o quarto não muda
PARTE_HOSPEDAGEM = 0.38                         # regra: até 38% do orçamento vai para a hospedagem
KM_LOCAL, KM_TERRESTRE_MAX = 30, 1800           # abaixo de 30 km a pessoa já está na cidade; acima de 1.800 km só de avião

# alimentação: (café da manhã típico, [(prato, tipo de lugar, faixa por pessoa)], dica)
GASTRONOMIA = {
    'jericoacoara': ('Tapioca com queijo coalho e café', [('Peixe do dia grelhado', 'Restaurante da vila', 'R$ 60 a 110'), ('Lagosta ou camarão grelhado', 'Restaurante à beira-mar', 'R$ 90 a 180'), ('Tapioca recheada', 'Barraca na praia', 'R$ 15 a 30'), ('Caipirinha de frutas tropicais', 'Bar do pôr do sol', 'R$ 20 a 35')], 'Na vila quase tudo é a pé: o jantar costuma ser cedo na alta temporada, vale reservar.'),
    'fortaleza': ('Cuscuz, ovos e tapioca', [('Baião de dois com carne de sol', 'Restaurante regional', 'R$ 45 a 80'), ('Caranguejo', 'Barraca da Praia do Futuro', 'R$ 60 a 120'), ('Peixada cearense', 'Restaurante de frutos do mar', 'R$ 70 a 130'), ('Sorvete de tapioca', 'Sorveteria da orla', 'R$ 12 a 25')], 'A Praia do Futuro rende melhores almoços; a Beira-Mar é mais turística.'),
    'canoa-quebrada': ('Tapioca e cuscuz com café', [('Camarão ao alho e óleo', 'Restaurante da Broadway', 'R$ 65 a 120'), ('Peixe frito com pirão', 'Barraca de praia', 'R$ 50 a 90'), ('Caranguejo', 'Barraca de praia', 'R$ 55 a 100'), ('Drinks e petiscos', 'Bar na rua principal', 'R$ 30 a 60')], 'A noite na Broadway é animada: combine o jantar antes do passeio de buggy.'),
    'guaramiranga': ('Café da serra com pão e queijo', [('Café colonial', 'Café na serra', 'R$ 50 a 90'), ('Galinha caipira com pirão', 'Restaurante rústico', 'R$ 55 a 95'), ('Chocolate artesanal quente', 'Loja de chocolates', 'R$ 18 a 35'), ('Queijo coalho grelhado', 'Pousada ou café', 'R$ 20 a 40')], 'À noite esfria: o clima combina com pratos quentes e cafés.'),
    'porto-de-galinhas': ('Tapioca e frutas tropicais', [('Peixe na telha', 'Restaurante da orla', 'R$ 70 a 130'), ('Camarão na moranga', 'Restaurante de frutos do mar', 'R$ 85 a 150'), ('Caldinho de feijão', 'Barraca de praia', 'R$ 15 a 30'), ('Bolo de rolo', 'Padaria ou doceria', 'R$ 10 a 25')], 'Almoce nas barracas perto das piscinas naturais depois do passeio de jangada.'),
    'lencois-maranhenses': ('Cuscuz com ovos e suco regional', [('Arroz de cuxá', 'Restaurante em Barreirinhas', 'R$ 45 a 85'), ('Torta de camarão', 'Restaurante da cidade', 'R$ 40 a 80'), ('Peixe com molho de coco', 'Restaurante à beira do rio', 'R$ 55 a 100'), ('Doces regionais', 'Padaria local', 'R$ 8 a 20')], 'Passeios de dia inteiro costumam incluir almoço simples: confirme antes de sair.'),
    'salvador': ('Tapioca, cuscuz e frutas', [('Acarajé', 'Baiana de acarajé no Centro Histórico', 'R$ 12 a 25'), ('Moqueca baiana', 'Restaurante tradicional', 'R$ 80 a 150'), ('Bobó de camarão', 'Restaurante de comida baiana', 'R$ 70 a 130'), ('Cocada', 'Doceria de rua', 'R$ 5 a 15')], 'Prove o acarajé no fim da tarde, quando as baianas voltam ao Pelourinho.'),
    'maragogi': ('Tapioca com coco e frutas', [('Peixe com pirão', 'Restaurante da orla', 'R$ 60 a 110'), ('Lagosta ou camarão', 'Restaurante de frutos do mar', 'R$ 90 a 170'), ('Sururu', 'Barraca de praia', 'R$ 40 a 80'), ('Bolo de goma', 'Padaria local', 'R$ 8 a 18')], 'Depois dos passeios nas galés, o almoço de frutos do mar é a pedida.'),
    'rio-de-janeiro': ('Pão na chapa, café e suco', [('Feijoada', 'Restaurante tradicional', 'R$ 60 a 110'), ('Bolinho de bacalhau', 'Botequim', 'R$ 15 a 35'), ('Açaí com banana', 'Lanchonete da praia', 'R$ 15 a 30'), ('Mate gelado com biscoito de polvilho', 'Quiosque da orla', 'R$ 8 a 20')], 'Reserve a feijoada para o sábado e evite restaurantes colados nos pontos mais turísticos.'),
    'foz-do-iguacu': ('Café colonial com pães e queijos', [('Peixe do rio na brasa', 'Restaurante regional', 'R$ 60 a 110'), ('Churrasco', 'Churrascaria', 'R$ 70 a 130'), ('Chipa', 'Padaria de fronteira', 'R$ 8 a 20'), ('Cuca', 'Padaria colonial', 'R$ 8 a 20')], 'O parque das Cataratas tem filas ao meio-dia: almoce cedo ou tarde.'),
    'gramado': ('Café colonial', [('Fondue de queijo', 'Restaurante de fondue', 'R$ 90 a 170'), ('Café colonial', 'Casa de café colonial', 'R$ 70 a 120'), ('Galeto com polenta', 'Restaurante típico', 'R$ 60 a 100'), ('Chocolate quente', 'Loja de chocolates', 'R$ 15 a 30')], 'No inverno o fondue costuma lotar: reserve o jantar com antecedência.'),
    'bonito': ('Pão caseiro, frutas e café', [('Pacu assado', 'Restaurante regional', 'R$ 60 a 110'), ('Pintado na brasa', 'Restaurante à beira de rio', 'R$ 65 a 120'), ('Arroz carreteiro', 'Restaurante rústico', 'R$ 45 a 80'), ('Sopa paraguaia', 'Restaurante tradicional', 'R$ 25 a 50')], 'Muitos passeios incluem almoço no local: confirme para não pagar duas vezes.'),
}
GASTRONOMIA_PADRAO = ('Café da manhã da hospedagem', [('Prato típico da região', 'Restaurante local', 'R$ 50 a 100'), ('Lanche ou petisco local', 'Quiosque ou padaria', 'R$ 15 a 40')], 'Pergunte na hospedagem onde os moradores comem.')
