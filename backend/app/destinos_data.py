"""Conteúdo DEMONSTRATIVO dos destinos (textos escritos para o projeto de estudo, sem fonte oficial).
Coordenadas aproximadas do centro de cada destino. `fotos` = quantas imagens numeradas existem em images/destinos/<slug>/."""

CATEGORIAS = {'praias': 'Praias', 'serras': 'Serras', 'natureza': 'Natureza', 'aventura': 'Aventura',
              'cultural': 'Turismo cultural', 'romantico': 'Viagens românticas', 'familia': 'Viagens em família',
              'urbano': 'Cidades e capitais', 'ilhas': 'Ilhas'}

DESTINOS = {
    'jericoacoara': dict(
        cidade='Jijoca de Jericoacoara', uf='CE', cats=['praias', 'aventura', 'romantico', 'natureza'], lat=-2.7975, lon=-40.5126, fotos=5,
        descricao='Vilarejo de ruas de areia cercado por dunas, lagoas e praias de vento forte. Combina dias de aventura com um pôr do sol que virou cartão-postal.',
        pontos=['Duna do Pôr do Sol', 'Pedra Furada', 'Lagoa do Paraíso', 'Rua Principal da vila'],
        atracoes=['Passeio de buggy pelas dunas', 'Kitesurf e windsurf', 'Lagoas Azul e do Paraíso', 'Pôr do sol na duna'],
        epoca='De julho a janeiro, quando chove menos e o vento é mais constante.',
        passeios=['Buggy de um dia pelas lagoas', 'Aula de kitesurf', 'Pôr do sol na duna', 'Passeio de jangada']),
    'fortaleza': dict(
        cidade='Fortaleza', uf='CE', cats=['praias', 'cultural', 'familia'], lat=-3.7319, lon=-38.5267, fotos=3,
        descricao='Capital cearense com praias urbanas, boa gastronomia e vida cultural. É o ponto de partida das saídas da agência.',
        pontos=['Praia de Iracema', 'Ponte dos Ingleses', 'Mercado Central', 'Centro Dragão do Mar'],
        atracoes=['Feirinha da Beira-Mar', 'Beach Park', 'Praia do Futuro', 'Teatro José de Alencar'],
        epoca='O ano todo. De agosto a dezembro há menos chuva.',
        passeios=['City tour histórico', 'Dia no parque aquático', 'Barracas da Praia do Futuro', 'Passeio de jangada']),
    'canoa-quebrada': dict(
        cidade='Aracati', uf='CE', cats=['praias', 'aventura', 'romantico'], lat=-4.5283, lon=-37.7167, fotos=4,
        descricao='Praia de falésias avermelhadas, ventos fortes e uma noite animada na Broadway. Destino de quem gosta de movimento.',
        pontos=['Falésias da praia', 'Broadway', 'Ponta Grossa', 'Lagoa do Cauípe'],
        atracoes=['Passeio de buggy', 'Falésias ao entardecer', 'Forró na Broadway', 'Praias vizinhas'],
        epoca='De julho a dezembro, com tempo firme e vento bom.',
        passeios=['Buggy até Ponta Grossa', 'Pôr do sol nas falésias', 'Noite na Broadway', 'Passeio de jangada']),
    'guaramiranga': dict(
        cidade='Guaramiranga', uf='CE', cats=['serras', 'natureza', 'romantico'], lat=-4.2619, lon=-39.0, fotos=5,
        descricao='Cidade de serra com clima ameno, mata atlântica, cafés e pousadas aconchegantes. Indicada para descansar a dois ou em família.',
        pontos=['Mata atlântica da serra', 'Mirantes da região', 'Igreja Matriz', 'Trilhas ecológicas'],
        atracoes=['Passeios na mata', 'Cafés e chocolates locais', 'Festivais de música', 'Clima de serra'],
        epoca='De junho a setembro, com temperaturas mais baixas; festivais costumam ocorrer no início do ano.',
        passeios=['Trilha leve na mata', 'Rota dos cafés', 'Visita aos mirantes', 'Passeio de bicicleta']),
    'porto-de-galinhas': dict(
        cidade='Ipojuca', uf='PE', cats=['praias', 'familia', 'romantico'], lat=-8.5069, lon=-35.0033, fotos=4,
        descricao='Praia de água morna e piscinas naturais formadas pelos recifes, acessadas de jangada na maré baixa.',
        pontos=['Piscinas naturais', 'Praia de Muro Alto', 'Praia de Maracaípe', 'Vila de Porto de Galinhas'],
        atracoes=['Jangada até as piscinas', 'Mergulho com peixes', 'Praias de Muro Alto e Maracaípe', 'Artesanato na vila'],
        epoca='De setembro a março, com menos chuva e mar calmo.',
        passeios=['Jangada nas piscinas naturais', 'Buggy pelas praias vizinhas', 'Pôr do sol em Maracaípe', 'Passeio de catamarã']),
    'lencois-maranhenses': dict(
        cidade='Barreirinhas', uf='MA', cats=['natureza', 'aventura'], lat=-2.5, lon=-43.1, fotos=5,
        descricao='Mar de dunas brancas que forma lagoas de água azul e verde na época das chuvas. Paisagem rara, de quem gosta de natureza.',
        pontos=['Lagoa Azul', 'Lagoa Bonita', 'Rio Preguiças', 'Atins'],
        atracoes=['Banho nas lagoas', 'Passeio de 4x4 pelas dunas', 'Voo panorâmico', 'Vilarejos do rio Preguiças'],
        epoca='De junho a setembro, quando as lagoas estão cheias e o tempo já secou.',
        passeios=['4x4 até a Lagoa Azul', 'Barco pelo rio Preguiças', 'Pôr do sol nas dunas', 'Voo panorâmico']),
    'salvador': dict(
        cidade='Salvador', uf='BA', cats=['cultural', 'praias', 'familia'], lat=-12.9714, lon=-38.5014, fotos=5,
        descricao='Primeira capital do Brasil, com casario colonial, igrejas, música e uma culinária marcada pela herança afro-brasileira.',
        pontos=['Pelourinho', 'Elevador Lacerda', 'Igreja do Bonfim', 'Farol da Barra'],
        atracoes=['Centro Histórico', 'Culinária baiana', 'Pôr do sol no Farol da Barra', 'Música e cultura popular'],
        epoca='De setembro a março, com mais sol e festas populares.',
        passeios=['Caminhada pelo Pelourinho', 'Passeio de barco na Baía de Todos os Santos', 'Aula de culinária baiana', 'Pôr do sol no Farol da Barra']),
    'maragogi': dict(
        cidade='Maragogi', uf='AL', cats=['praias', 'familia', 'romantico'], lat=-9.0122, lon=-35.2225, fotos=3,
        descricao='Conhecida como Caribe brasileiro, tem águas claras e calmas e galés, piscinas naturais a poucos metros da costa.',
        pontos=['Galés de Maragogi', 'Praia de São Bento', 'Praia de Antunes', 'Taocas'],
        atracoes=['Galés de Maragogi', 'Mergulho de snorkel', 'Praias de águas claras', 'Passeios de catamarã'],
        epoca='De setembro a fevereiro, com mar mais calmo e visibilidade.',
        passeios=['Catamarã até as galés', 'Snorkel nas piscinas naturais', 'Dia de praia em Antunes', 'Passeio de caiaque']),
    'rio-de-janeiro': dict(
        cidade='Rio de Janeiro', uf='RJ', cats=['cultural', 'praias', 'natureza'], lat=-22.9068, lon=-43.1729, fotos=3,
        descricao='Cidade que junta mar, montanha e cultura, com pontos turísticos conhecidos no mundo todo.',
        pontos=['Cristo Redentor', 'Pão de Açúcar', 'Praia de Copacabana', 'Escadaria Selarón'],
        atracoes=['Bondinho do Pão de Açúcar', 'Praias de Copacabana e Ipanema', 'Floresta da Tijuca', 'Lapa e centro histórico'],
        epoca='De abril a outubro, com tempo mais seco e temperaturas amenas.',
        passeios=['Cristo Redentor de trem', 'Pão de Açúcar ao entardecer', 'Tour pelo centro histórico', 'Trilha na Floresta da Tijuca']),
    'foz-do-iguacu': dict(
        cidade='Foz do Iguaçu', uf='PR', cats=['natureza', 'aventura', 'familia'], lat=-25.5163, lon=-54.5854, fotos=4,
        descricao='Região das Cataratas do Iguaçu, um conjunto de quedas d\'água cercado de mata, na fronteira com a Argentina e o Paraguai.',
        pontos=['Cataratas do Iguaçu', 'Parque das Aves', 'Marco das Três Fronteiras', 'Usina de Itaipu'],
        atracoes=['Passarelas das Cataratas', 'Parque das Aves', 'Barco até as quedas', 'Visita a Itaipu'],
        epoca='De março a maio e de agosto a outubro, com bom volume de água e clima agradável.',
        passeios=['Passarelas das Cataratas', 'Macuco Safari', 'Visita ao Parque das Aves', 'Tour pela Itaipu']),
    'gramado': dict(
        cidade='Gramado', uf='RS', cats=['serras', 'romantico', 'familia'], lat=-29.3788, lon=-50.8741, fotos=5,
        descricao='Cidade de serra com arquitetura de inspiração europeia, chocolates, lagos e uma programação bem decorada nos fins de ano.',
        pontos=['Lago Negro', 'Rua Coberta', 'Mini Mundo', 'Igreja Matriz São Pedro'],
        atracoes=['Chocolates e fondue', 'Natal Luz', 'Lago Negro', 'Parques temáticos'],
        epoca='De junho a agosto para o frio e de novembro a janeiro para o Natal Luz.',
        passeios=['Passeio pelo Lago Negro', 'Visita às fábricas de chocolate', 'Roteiro dos parques temáticos', 'Passeio de charrete']),
    'bonito': dict(
        cidade='Bonito', uf='MS', cats=['natureza', 'aventura', 'familia'], lat=-21.1261, lon=-56.4836, fotos=5,
        descricao='Rios de água cristalina, grutas e cachoeiras. Referência em ecoturismo, com atividades organizadas e guiadas.',
        pontos=['Gruta do Lago Azul', 'Rio Sucuri', 'Estância Mimosa', 'Praia da Figueira'],
        atracoes=['Flutuação em rios cristalinos', 'Grutas e cavernas', 'Cachoeiras', 'Rapel e trilhas'],
        epoca='De abril a outubro, com água mais clara e menos chuva.',
        passeios=['Flutuação no Rio Sucuri', 'Visita à Gruta do Lago Azul', 'Cachoeiras da Estância Mimosa', 'Trilha com rapel']),
}
