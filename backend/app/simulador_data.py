"""Parâmetros DEMONSTRATIVOS do simulador de custos. Não são cotações de companhias aéreas, hotéis ou ônibus:
são valores médios inventados para o projeto de estudo, em reais, por pessoa."""
FATOR_REGIAO = {'ceara': 1.0, 'nordeste': 1.1, 'brasil': 1.25, 'exterior': 2.2}
# transporte ida e volta saindo de Fortaleza, por regiao do destino (ausente = não existe esse tipo para a região)
TRANSPORTE = {'aviao': {'ceara': 450, 'nordeste': 900, 'brasil': 1500, 'exterior': 4500},
              'onibus': {'ceara': 120, 'nordeste': 380, 'brasil': 720},
              'translado': {'ceara': 150}}
DIARIA = {'economica': 90, 'pousada': 140, 'hotel': 220, 'resort': 420}   # por pessoa, por noite, quarto duplo
ALIMENTACAO_DIA = 90                                                      # refeições principais, por pessoa, por dia
PASSEIO = 120                                                             # um passeio a cada 2 dias, por pessoa
OUTROS = 0.10                                                             # taxas, lembranças, seguro e imprevistos
# parte do valor do pacote que corresponde a cada item (distribuição ilustrativa, só para o detalhamento)
PESO_PACOTE = {'aviao': (.45, .40, .15), 'onibus': (.30, .55, .15), 'translado': (.20, .62, .18)}
TIPOS_HOSPEDAGEM = ('indiferente', 'economica', 'pousada', 'hotel', 'resort')
PREFERENCIAS_TRANSPORTE = ('indiferente', 'aviao', 'onibus', 'translado')


def fator_crianca(idade, item):
    """Menores de 6 anos não pagam hospedagem, passeios nem transporte terrestre (pagam metade da alimentação); de 6 a 11 pagam 70%."""
    if idade <= 5:
        return 0.5 if item == 'alimentacao' else 0.0
    return 0.7 if idade <= 11 else 1.0
