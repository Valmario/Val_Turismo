"""Busca pública de passagens, hospedagens e veículos (dados locais e fictícios) e pedido de cotação. Nada aqui vem de companhia, hotel ou locadora reais."""
import math

from ..errors import ErroValidacao
from ..servicos_data import TAXA_DEVOLUCAO
from ..validators import Validador, data_iso, hoje
from . import destino_service, orcamento_service, servico_service as svc
from .catalogo_service import _sem_acento

AVISO = 'Dados demonstrativos, criados para o projeto de estudo. Não são ofertas nem cotações de companhias aéreas, hotéis ou locadoras.'
_igual = lambda a, b: _sem_acento(a or '') == _sem_acento(b or '')


def _data(v, dados, campo, minima, msg):
    d = data_iso(dados.get(campo))
    if not d or d < minima:
        v.erro(campo, msg)
    return d


def opcoes():
    """Valores para os campos de escolha das telas."""
    voos = svc.listar('voos', so_ativos=True)
    hoteis = svc.listar('hoteis', so_ativos=True)
    veic = {}
    for x in svc.listar('veiculos', so_ativos=True):
        veic.setdefault(x['cidade'], [])
        veic[x['cidade']] += [l for l in x['locais'] if l not in veic[x['cidade']]]
    return {'cidades_voo': sorted({c for x in voos for c in (x['origem'], x['destino'])}),
            'destinos_hotel': sorted({(h['destino_slug'], h['destino']) for h in hoteis}, key=lambda t: t[1]), 'locais_veiculo': veic, 'aviso': AVISO}


# ---- passagens ----
def _voos(dados):
    v = Validador(dados)
    p = {'origem': v.texto('origem', 2, 40), 'destino': v.texto('destino', 2, 40), 'passageiros': v.inteiro('passageiros', 1, 9)}
    p['ida'] = _data(v, dados, 'ida', hoje(), 'Informe a data de ida (AAAA-MM-DD).')
    p['volta'] = None
    if dados.get('volta') not in (None, ''):
        p['volta'] = _data(v, dados, 'volta', p['ida'] or hoje(), 'A volta precisa ser no dia da ida ou depois.')
    if p['origem'] and p['destino'] and _igual(p['origem'], p['destino']):
        v.erro('destino', 'Origem e destino precisam ser diferentes.')
    v.concluir()
    return p


def _opcao_voo(x, pax):
    return {**x, 'total': x['preco'] * pax}


def buscar_voos(dados):
    p = _voos(dados)
    todos = svc.listar('voos', so_ativos=True)
    trecho = lambda o, d: sorted((_opcao_voo(x, p['passageiros']) for x in todos if _igual(x['origem'], o) and _igual(x['destino'], d)), key=lambda x: (x['preco'], x['partida']))
    return {'passageiros': p['passageiros'], 'ida': trecho(p['origem'], p['destino']), 'volta': trecho(p['destino'], p['origem']) if p['volta'] else None, 'aviso': AVISO}


# ---- hospedagens ----
def _hoteis(dados):
    v = Validador(dados)
    p = {'destino': v.texto('destino', 2, 60, obrigatorio=False), 'hospedes': v.inteiro('hospedes', 1, 10),
         'categoria_min': v.inteiro('categoria_min', 0, 5) if dados.get('categoria_min') not in (None, '') else 0}
    p['entrada'] = _data(v, dados, 'entrada', hoje(), 'Informe a data de entrada (AAAA-MM-DD).')
    p['saida'] = _data(v, dados, 'saida', hoje(), 'Informe a data de saída (AAAA-MM-DD).')
    if p['entrada'] and p['saida'] and not 1 <= (p['saida'] - p['entrada']).days <= 30:
        v.erro('saida', 'A estadia vai de 1 a 30 noites.')
    v.concluir()
    p['noites'] = (p['saida'] - p['entrada']).days
    return p


def buscar_hoteis(dados):
    p = _hoteis(dados)
    if p['destino']:
        destino_service.obter(p['destino'].lower())  # 404 se o destino não existe
    achados = []
    for h in svc.listar('hoteis', so_ativos=True):
        if p['destino'] and h['destino_slug'] != p['destino'].lower() or h['categoria'] < p['categoria_min']:
            continue
        quartos = []
        for q in h['quartos']:
            n = math.ceil(p['hospedes'] / q['capacidade'])
            quartos.append({**q, 'quartos_necessarios': n, 'total': q['diaria'] * p['noites'] * n})
        achados.append({**{k: h[k] for k in ('id', 'slug', 'nome', 'destino', 'destino_slug', 'localizacao', 'categoria', 'comodidades', 'avaliacoes', 'nota', 'capa', 'galeria')},
                        'quartos': quartos, 'a_partir_de': min(q['total'] for q in quartos)})
    achados.sort(key=lambda h: h['a_partir_de'])
    return {'noites': p['noites'], 'hospedes': p['hospedes'], 'hoteis': achados, 'aviso': AVISO}


# ---- veículos ----
def _veiculos(dados):
    v = Validador(dados)
    p = {'cidade': v.texto('cidade', 2, 40), 'retirada_local': v.texto('retirada_local', 2, 80), 'devolucao_local': v.texto('devolucao_local', 2, 80),
         'categoria': v.escolha('categoria', ('',) + svc.CATEGORIAS_VEICULO) if dados.get('categoria') not in (None, '') else '',
         'passageiros': v.inteiro('passageiros', 1, 9) if dados.get('passageiros') not in (None, '') else 1}
    p['retirada'] = _data(v, dados, 'retirada', hoje(), 'Informe a data de retirada (AAAA-MM-DD).')
    p['devolucao'] = _data(v, dados, 'devolucao', p['retirada'] or hoje(), 'A devolução precisa ser depois da retirada.')
    if p['retirada'] and p['devolucao'] and not 1 <= (p['devolucao'] - p['retirada']).days <= 30:
        v.erro('devolucao', 'A locação vai de 1 a 30 diárias.')
    v.concluir()
    p['dias'] = (p['devolucao'] - p['retirada']).days
    return p


def buscar_veiculos(dados):
    p = _veiculos(dados)
    taxa = 0 if _igual(p['retirada_local'], p['devolucao_local']) else TAXA_DEVOLUCAO
    achados = []
    for x in svc.listar('veiculos', so_ativos=True):
        if not _igual(x['cidade'], p['cidade']) or p['categoria'] and x['categoria'] != p['categoria'] or x['passageiros'] < p['passageiros']:
            continue
        if not any(_igual(l, p['retirada_local']) for l in x['locais']) or not any(_igual(l, p['devolucao_local']) for l in x['locais']):
            continue
        achados.append({**x, 'dias': p['dias'], 'taxa_devolucao': taxa, 'total': x['diaria'] * p['dias'] + taxa})
    achados.sort(key=lambda x: x['total'])
    return {'dias': p['dias'], 'taxa_devolucao': taxa, 'veiculos': achados, 'aviso': AVISO}


# ---- cotação ----
def solicitar(dados):
    """Cria o pedido de orçamento. O que foi escolhido é buscado de novo no banco; os valores do resumo nunca vêm do navegador."""
    v = Validador(dados)
    tipo = v.escolha('tipo', ('voo', 'hotel', 'veiculo'))
    v.concluir()
    pedido = {'nome': dados.get('nome'), 'telefone': dados.get('telefone')}
    if tipo == 'voo':
        r = buscar_voos(dados)
        ida = next((x for x in r['ida'] if x['id'] == dados.get('voo_ida')), None)
        volta = next((x for x in r['volta'] or [] if x['id'] == dados.get('voo_volta')), None)
        if not ida or r['volta'] is not None and not volta:
            raise ErroValidacao('Voo indisponível.', {'voo_ida': 'Escolha os voos da lista.'})
        p = _voos(dados)
        total = ida['total'] + (volta['total'] if volta else 0)
        msg = (f"[Passagem] {ida['origem']} para {ida['destino']}, {p['ida']:%d/%m/%Y}, voo {ida['numero']} ({ida['companhia']}) {ida['partida']}-{ida['chegada']}"
               + (f", volta {p['volta']:%d/%m/%Y} voo {volta['numero']} {volta['partida']}-{volta['chegada']}" if volta else '') + f". {p['passageiros']} passageiro(s). Total demonstrativo R$ {total}.")
        pedido |= {'servico': 'roteiro', 'pessoas': p['passageiros'], 'data_desejada': p['ida'].isoformat(), 'viajantes': 'grupo' if p['passageiros'] > 2 else 'casal' if p['passageiros'] == 2 else 'sozinho'}
    elif tipo == 'hotel':
        r = buscar_hoteis(dados)
        h = next((x for x in r['hoteis'] if x['id'] == dados.get('hotel')), None)
        q = h and next((x for x in h['quartos'] if x['tipo'] == dados.get('quarto')), None)
        if not q:
            raise ErroValidacao('Hotel ou quarto indisponível.', {'hotel': 'Escolha um hotel e um quarto da lista.'})
        p = _hoteis(dados)
        msg = (f"[Hospedagem] {h['nome']} ({h['destino']}), quarto {q['tipo']} x{q['quartos_necessarios']}, {p['entrada']:%d/%m/%Y} a {p['saida']:%d/%m/%Y} ({r['noites']} noites), "
               f"{p['hospedes']} hóspede(s). Total demonstrativo R$ {q['total']}.")
        pedido |= {'servico': 'hospedagem', 'pessoas': p['hospedes'], 'noites': r['noites'], 'data_desejada': p['entrada'].isoformat(), 'destino': h['destino_slug']}
    else:
        r = buscar_veiculos(dados)
        x = next((y for y in r['veiculos'] if y['id'] == dados.get('veiculo')), None)
        if not x:
            raise ErroValidacao('Veículo indisponível.', {'veiculo': 'Escolha um veículo da lista.'})
        p = _veiculos(dados)
        msg = (f"[Veículo] {x['modelo']} ({x['categoria']}) em {x['cidade']}, retirada {p['retirada_local']} em {p['retirada']:%d/%m/%Y}, devolução {p['devolucao_local']} em "
               f"{p['devolucao']:%d/%m/%Y} ({x['dias']} diárias). Total demonstrativo R$ {x['total']}.")
        pedido |= {'servico': 'roteiro', 'pessoas': p['passageiros'], 'data_desejada': p['retirada'].isoformat(), 'viajantes': 'grupo' if p['passageiros'] > 2 else 'casal' if p['passageiros'] == 2 else 'sozinho'}
    return orcamento_service.criar({**pedido, 'mensagem': msg[:500]})
