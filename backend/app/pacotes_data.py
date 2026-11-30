"""Conteúdo DEMONSTRATIVO dos pacotes (hospedagem, alimentação, passeios, condições). Valores e regras fictícios, para estudo."""

CATEGORIAS_PACOTE = {'nacional': 'Nacional', 'internacional': 'Internacional', 'familiar': 'Familiar', 'romantico': 'Romântico',
                     'excursao': 'Excursão', 'promocional': 'Promocional'}
GRAVAVEIS = ('familiar', 'romantico', 'excursao', 'promocional')  # nacional/internacional é decidido pelo país do destino
FORMAS_PAGAMENTO = ('pix', 'cartao', 'boleto')
CONDICOES_PADRAO = ('Pix com 5% de desconto; cartão em até 6x sem juros; boleto até 7 dias antes da saída. '
                    'Cancelamento sem custo até 15 dias antes da saída. Crianças até 5 anos não pagam (sem cama extra). Valores fictícios.')
NAO_INCLUI_PADRAO = ['Passagem de ida e volta até Fortaleza', 'Bebidas e refeições não citadas', 'Gastos pessoais', 'Seguro viagem']


def casal(preco):
    """Valor para casal da demonstração: 8% abaixo de duas passagens individuais."""
    return int(round(preco * 1.84, -1))


EXTRAS = {  # slug: (categorias, hospedagem, alimentação, passeios inclusos)
    'jericoacoara': (['romantico'], 'Pousada na vila, quarto duplo com ar-condicionado', 'Café da manhã',
                     ['Buggy pelas lagoas', 'Pôr do sol na Duna', 'Pedra Furada']),
    'fortaleza': (['familiar'], 'Hotel na Beira-Mar, quarto duplo', 'Café da manhã',
                  ['City tour', 'Feirinha da Beira-Mar', 'Dia no Beach Park']),
    'canoa-quebrada': (['excursao'], 'Pousada perto da Broadway', 'Café da manhã',
                       ['Buggy até Ponta Grossa', 'Pôr do sol nas falésias']),
    'guaramiranga': (['romantico', 'promocional'], 'Pousada na serra com lareira', 'Café da manhã e jantar',
                     ['Rota dos cafés', 'Trilha leve na mata', 'Mirantes da serra']),
    'porto-de-galinhas': (['familiar', 'promocional'], 'Resort-pousada a 300 m da praia', 'Meia pensão',
                          ['Jangada nas piscinas naturais', 'Praia de Muro Alto', 'Maracaípe ao pôr do sol']),
    'lencois-maranhenses': ([], 'Pousada em Barreirinhas', 'Café da manhã',
                            ['4x4 até a Lagoa Azul', 'Barco pelo rio Preguiças', 'Pôr do sol nas dunas']),
    'salvador': (['promocional'], 'Hotel no Centro Histórico', 'Café da manhã',
                 ['Caminhada pelo Pelourinho', 'Farol da Barra', 'Passeio de barco na Baía de Todos os Santos']),
    'maragogi': (['romantico', 'familiar'], 'Pousada em frente à praia', 'Café da manhã',
                 ['Catamarã até as galés', 'Snorkel nas piscinas naturais']),
    'rio-de-janeiro': (['familiar'], 'Hotel em Copacabana', 'Café da manhã',
                       ['Cristo Redentor', 'Pão de Açúcar', 'Escadaria Selarón']),
    'foz-do-iguacu': (['familiar', 'excursao'], 'Hotel no centro de Foz', 'Café da manhã',
                      ['Cataratas do Iguaçu', 'Parque das Aves', 'Marco das Três Fronteiras']),
    'gramado': (['romantico', 'familiar'], 'Hotel no centro de Gramado', 'Café da manhã',
                ['Lago Negro', 'Rua Coberta', 'Fábricas de chocolate']),
    'bonito': (['familiar', 'excursao'], 'Pousada ecológica em Bonito', 'Café da manhã e almoço nos passeios',
               ['Flutuação no Rio Sucuri', 'Gruta do Lago Azul', 'Cachoeiras da Estância Mimosa']),
}
