from flask import Blueprint, jsonify, request

from ..security import usuario_atual
from ..security import corpo_json
from ..services import catalogo_service as cat, destino_service as dest, simulador_service as sim, servico_busca_service as sb, marketing_service as mkt

bp = Blueprint('catalogo', __name__, url_prefix='/api')


@bp.get('/saude')
def saude():
    return jsonify({'status': 'ok'})


@bp.get('/destinos')
def destinos():
    a = request.args
    return jsonify(dest.listar(a.get('q'), a.get('regiao'), a.get('pais'), a.get('estado'), a.get('categoria')))


@bp.get('/destinos/<slug>')
def destino(slug):
    u = usuario_atual()  # o admin consegue ver um rascunho antes de publicar
    return jsonify(dest.obter(slug, com_rascunhos=bool(u and u['papel'] == 'admin')))


@bp.get('/pacotes')
def pacotes():
    a = request.args
    return jsonify(cat.listar_pacotes(a.get('regiao'), a.get('q'), a.get('ordem'), a.get('categoria')))


@bp.get('/pacotes/<slug>')
def pacote(slug):
    return jsonify(cat.obter_pacote(slug))


@bp.get('/pacotes/<slug>/saidas')
def saidas(slug):
    return jsonify(cat.saidas_disponiveis(slug))


@bp.get('/planos')
def planos():
    return jsonify(cat.listar_planos())


@bp.post('/simulacao')  # público: pesquisa e simulação não gravam nada
def simulacao():
    return jsonify(sim.buscar(corpo_json()))


@bp.post('/simulacao/orcamento')  # público, com o mesmo limite por IP dos demais pedidos de orçamento
def simulacao_orcamento():
    return jsonify(sim.solicitar(corpo_json())), 201


@bp.get('/promocoes')  # público: só campanhas publicadas, listadas e dentro do período
def promocoes():
    return jsonify(mkt.publicas(request.args.get('destino'), request.args.get('tipo')))


@bp.post('/promocoes/visualizacoes')  # público: o site avisa quais campanhas o visitante viu
def promocoes_vistas():
    return jsonify(mkt.registrar_visualizacoes(corpo_json().get('ids')))


@bp.get('/servicos/opcoes')
def servicos_opcoes():
    return jsonify(sb.opcoes())


@bp.post('/servicos/voos/busca')
def buscar_voos():
    return jsonify(sb.buscar_voos(corpo_json()))


@bp.post('/servicos/hoteis/busca')
def buscar_hoteis():
    return jsonify(sb.buscar_hoteis(corpo_json()))


@bp.post('/servicos/veiculos/busca')
def buscar_veiculos():
    return jsonify(sb.buscar_veiculos(corpo_json()))


@bp.post('/servicos/orcamento')  # público, com o limite por IP dos pedidos de orçamento
def servicos_orcamento():
    return jsonify(sb.solicitar(corpo_json())), 201
