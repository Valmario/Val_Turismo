"""Pesquisa de pacotes compatíveis e simulação demonstrativa de custos. Nada aqui é cotação real de companhia aérea ou hotel."""
import math
from datetime import timedelta

from ..errors import ErroValidacao
from ..simulador_data import (ALIMENTACAO_DIA, DIARIA, FATOR_REGIAO, OUTROS, PASSEIO, PESO_PACOTE, PREFERENCIAS_TRANSPORTE, TIPOS_HOSPEDAGEM,
                              TRANSPORTE, fator_crianca)
from ..validators import Validador, data_iso, hoje
from . import destino_service, marketing_service, orcamento_service
from .catalogo_service import _sem_acento, listar_pacotes

JANELA_DIAS = 10  # uma saída até 10 dias da data de ida pedida conta como "na sua data"
_TIPO_DE_TEXTO = (('resort', 'resort'), ('hotel', 'hotel'), ('pousada', 'pousada'), ('hostel', 'economica'), ('albergue', 'economica'), ('economic', 'economica'))


def _validar(dados):
    v = Validador(dados)
    p = {'origem': v.texto('origem', 2, 60), 'destino': v.texto('destino', 2, 80, obrigatorio=False),
         'adultos': v.inteiro('adultos', 1, 10), 'criancas': v.inteiro('criancas', 0, 9),
         'hospedagem': v.escolha('hospedagem', TIPOS_HOSPEDAGEM), 'transporte': v.escolha('transporte', PREFERENCIAS_TRANSPORTE)}
    ida, volta = data_iso(dados.get('ida')), data_iso(dados.get('volta'))
    if not ida or ida <= hoje():
        v.erro('ida', 'Informe uma data de ida futura (AAAA-MM-DD).')
    if not volta or ida and volta < ida:
        v.erro('volta', 'A volta precisa ser no mesmo dia da ida ou depois.')
    elif ida and (volta - ida).days > 29:
        v.erro('volta', 'A viagem pode ter no máximo 30 dias.')
    p['ida'], p['volta'] = ida, volta
    orc = dados.get('orcamento')
    p['orcamento'] = None
    if orc not in (None, ''):
        p['orcamento'] = v.inteiro('orcamento', 100, 1000000)
    idades = dados.get('idades', [])
    if not isinstance(idades, list) or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i <= 17 for i in idades):
        v.erro('idades', 'Informe a idade de cada criança (0 a 17 anos).')
    elif p['criancas'] is not None and len(idades) != p['criancas']:
        v.erro('idades', 'Informe a idade de cada criança.')
    p['idades'] = idades
    p['cupom'] = None
    if dados.get('cupom') not in (None, ''):
        p['cupom'] = v.texto('cupom', 3, 20)
    if p['adultos'] and p['criancas'] is not None and p['adultos'] + p['criancas'] > 10:
        v.erro('criancas', 'O simulador atende grupos de até 10 pessoas. Para mais, peça um orçamento de grupo.')
    v.concluir()
    p['dias'] = (volta - ida).days + 1
    p['pessoas'] = p['adultos'] + p['criancas']
    return p


def _pagantes(p, item):
    return p['adultos'] + sum(fator_crianca(i, item) for i in p['idades'])


def _tipo_hospedagem(texto):
    t = _sem_acento(texto)
    return next((tipo for chave, tipo in _TIPO_DE_TEXTO if chave in t), None)


def _linhas_livre(p, regiao):
    """Montado por conta própria: todos os cinco itens saem das tabelas demonstrativas."""
    f, dias, noites = FATOR_REGIAO[regiao], p['dias'], p['dias'] - 1
    tr = p['transporte'] if p['transporte'] != 'indiferente' else ('translado' if regiao == 'ceara' else 'aviao')
    if regiao not in TRANSPORTE[tr]:
        return None
    # transporte terrestre: criança pequena não paga; avião: paga como as demais (taxa de embarque)
    pg_tr = _pagantes(p, 'hospedagem') if tr != 'aviao' else p['adultos'] + sum(1.0 if i > 1 else 0.1 for i in p['idades'])
    tipo = p['hospedagem'] if p['hospedagem'] != 'indiferente' else 'pousada'
    base = [('Transporte', TRANSPORTE[tr][regiao] * pg_tr), ('Hospedagem', DIARIA[tipo] * f * noites * _pagantes(p, 'hospedagem')),
            ('Alimentação', ALIMENTACAO_DIA * f * dias * _pagantes(p, 'alimentacao')),
            ('Passeios', PASSEIO * f * math.ceil(dias / 2) * _pagantes(p, 'hospedagem'))]
    linhas = [{'item': i, 'valor': round(v), 'origem': 'estimado'} for i, v in base]
    return linhas, {'transporte': tr, 'hospedagem': tipo}


def _estimativa(linhas, extra):
    sub = sum(l['valor'] for l in linhas)
    linhas = linhas + [{'item': 'Outros gastos', 'valor': round(sub * OUTROS), 'origem': 'estimado'}]
    return {'linhas': linhas, 'total': sub + linhas[-1]['valor'], **extra}


def _linhas_pacote(p, pac, saida):
    preco, casal = pac['preco'], pac['preco_casal']
    pg = _pagantes(p, 'hospedagem')
    total = casal if casal and p['adultos'] == 2 and pg == 2 else round(preco * pg)
    tr = 'aviao' if pac['transporte'] == 'aviao' else 'onibus' if pac['transporte'] == 'onibus' else 'translado'
    a, b, c = PESO_PACOTE[tr]
    linhas = [{'item': 'Transporte', 'valor': round(total * a), 'origem': 'pacote'}, {'item': 'Hospedagem', 'valor': round(total * b), 'origem': 'pacote'},
              {'item': 'Passeios', 'valor': total - round(total * a) - round(total * b), 'origem': 'pacote'}]
    texto = _sem_acento(pac['alimentacao'])
    cobertura = 1.0 if 'all inclusive' in texto or 'pensao completa' in texto else .4 if 'meia pensao' in texto else .65 if 'cafe' in texto else 0.0
    f = FATOR_REGIAO.get(pac['regiao'], 1.25)
    alim = round(ALIMENTACAO_DIA * f * pac['dias'] * _pagantes(p, 'alimentacao') * (1 - cobertura))
    linhas.insert(2, {'item': 'Alimentação', 'valor': alim, 'origem': 'estimado'})
    return linhas, total


def _resultado(p, pac, pessoas_min):
    vagas = [s for s in pac['saidas'] if s['vagas_disponiveis'] >= pessoas_min]
    if not vagas:
        return None
    alvo = p['ida']
    saida = min(vagas, key=lambda s: abs((data_iso(s['data']) - alvo).days))
    na_data = abs((data_iso(saida['data']) - alvo).days) <= JANELA_DIAS
    linhas, total_pacote = _linhas_pacote(p, pac, saida)
    est = _estimativa(linhas, {'transporte': pac['transporte']})
    tipo = _tipo_hospedagem(pac['hospedagem'])
    volta_pacote = data_iso(saida['retorno'])
    return {'slug': pac['slug'], 'nome': pac['nome'], 'destino': pac['destino'], 'destino_slug': pac['destino_slug'], 'capa': pac['capa'],
            'regiao': pac['regiao'], 'categorias': pac['categorias'], 'dias': pac['dias'], 'noites': pac['noites'], 'transporte': pac['transporte'],
            'hospedagem': pac['hospedagem'], 'alimentacao': pac['alimentacao'], 'hospedagem_tipo': tipo, 'preco': pac['preco'],
            'saida': {k: saida[k] for k in ('id', 'data', 'retorno', 'vagas_disponiveis')}, 'total_pacote': total_pacote, 'estimativa': est,
            'confere': {'data': na_data, 'duracao': abs((volta_pacote - p['volta']).days) <= 2,
                        'hospedagem': p['hospedagem'] == 'indiferente' or tipo == p['hospedagem'],
                        'orcamento': p['orcamento'] is None or est['total'] <= p['orcamento']}}


def _mesmo_transporte(pref, transporte):
    return pref == 'indiferente' or pref == ('translado' if transporte == 'local' else transporte)


def buscar(dados):
    p = _validar(dados)
    alvo = p['destino'] and p['destino'].strip().lower()
    if alvo:  # o destino precisa existir (e estar publicado)
        regiao = destino_service.obter(alvo)['regiao']
    cup = marketing_service.cupom(p['cupom']) if p['cupom'] else None  # cupom inválido, vencido ou esgotado vira erro no campo "cupom"
    achados = []
    for pac in listar_pacotes():
        if alvo and pac['destino_slug'] != alvo or not _mesmo_transporte(p['transporte'], pac['transporte']):
            continue
        r = _resultado(p, pac, p['pessoas'])
        if r:
            achados.append(r)
    # na sua data primeiro; depois quem confere mais critérios; depois o mais barato
    achados.sort(key=lambda r: (not r['confere']['data'], -sum(r['confere'].values()), r['estimativa']['total']))
    livre = None
    if alvo:
        montado = _linhas_livre(p, regiao)
        if montado:
            livre = _estimativa(montado[0], montado[1])
    if cup:  # o desconto é calculado aqui, nunca vem do navegador
        for r in achados:
            r['cupom'] = marketing_service.avaliar(cup, r['estimativa']['total'], r['slug'], r['destino_slug'])
        if livre:
            livre['cupom'] = marketing_service.avaliar(cup, livre['total'], None, alvo)
    nota = None if 'fortaleza' in _sem_acento(p['origem']) else 'Nossas saídas são de Fortaleza. O deslocamento da sua cidade até lá não está incluído nem estimado.'
    return {'dias': p['dias'], 'noites': p['dias'] - 1, 'pessoas': p['pessoas'], 'orcamento': p['orcamento'], 'nota_origem': nota,
            'aviso': 'Valores demonstrativos, criados para o projeto de estudo. Não são cotações de companhias aéreas, hotéis ou ônibus.',
            'cupom': {'codigo': cup['codigo'], 'titulo': cup['titulo'], 'rotulo': cup['rotulo_desconto']} if cup else None, 'resultados': achados, 'livre': livre}


def solicitar(dados):
    """Gera o pedido de orçamento já com o resumo da simulação. O valor é recalculado aqui, nunca vem do navegador."""
    r = buscar(dados)
    p = _validar(dados)
    slug = dados.get('pacote')
    escolhido = next((x for x in r['resultados'] if x['slug'] == slug), None) if slug else None
    if slug and not escolhido:
        raise ErroValidacao('Pacote indisponível para esta busca.', {'pacote': 'Esse pacote não está mais disponível para esses dados.'})
    est = escolhido['estimativa'] if escolhido else r['livre']
    if not est:
        raise ErroValidacao('Não há estimativa para esses dados.', {'destino': 'Escolha um destino para gerar a estimativa.'})
    cup, aplicado = None, None
    if p['cupom']:
        aplicado = (escolhido or r['livre'])['cupom']
        if not aplicado['aplicavel']:
            raise ErroValidacao('Cupom não se aplica.', {'cupom': aplicado['motivo']})
        cup = marketing_service.cupom(p['cupom'])
    idades = ', '.join(f'{i} anos' for i in p['idades'])
    partes = [f"[Simulador] De {p['origem']}, {p['ida']:%d/%m/%Y} a {p['volta']:%d/%m/%Y}, {p['adultos']} adulto(s)" + (f", {p['criancas']} criança(s) ({idades})" if p['criancas'] else ''),
              f"hospedagem {p['hospedagem']}, transporte {p['transporte']}" + (f", orçamento R$ {p['orcamento']}" if p['orcamento'] else ''),
              (f"pacote {escolhido['nome']} (saída {escolhido['saida']['data']})" if escolhido else 'sem pacote, roteiro montado sob medida'),
              *([f"cupom {cup['codigo']}: desconto R$ {aplicado['desconto']}, total com cupom R$ {aplicado['total_final']}"] if cup else []),
              f"estimativa demonstrativa R$ {est['total']}: " + ', '.join(f"{l['item']} {l['valor']}" for l in est['linhas'])]
    viajantes = 'familia' if p['criancas'] else 'sozinho' if p['adultos'] == 1 else 'casal' if p['adultos'] == 2 else 'grupo'
    pedido = {'servico': 'roteiro', 'nome': dados.get('nome'), 'telefone': dados.get('telefone'), 'pessoas': p['pessoas'], 'viajantes': viajantes,
              'data_desejada': p['ida'].isoformat(), 'mensagem': '. '.join(partes)[:500]}
    destino = escolhido['destino_slug'] if escolhido else p['destino']
    if destino:
        pedido['destino'] = destino
    if not cup:
        return orcamento_service.criar(pedido)
    marketing_service.reservar_uso(cup['id'])  # atômico: respeita o limite de usos mesmo com pedidos simultâneos
    try:
        criado = orcamento_service.criar(pedido)
    except Exception:
        marketing_service.devolver_uso(cup['id'])
        raise
    marketing_service.registrar_solicitacao(criado['id'], cup, aplicado['desconto'])
    return {**criado, 'cupom': {'codigo': cup['codigo'], **aplicado}}
