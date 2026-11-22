from flask import Blueprint, jsonify, request

from ..services import catalogo_service as cat

bp = Blueprint('catalogo', __name__, url_prefix='/api')


@bp.get('/saude')
def saude():
    return jsonify({'status': 'ok'})


@bp.get('/destinos')
def destinos():
    return jsonify(cat.listar_destinos())


@bp.get('/pacotes')
def pacotes():
    return jsonify(cat.listar_pacotes(request.args.get('regiao'), request.args.get('q'), request.args.get('ordem')))


@bp.get('/pacotes/<slug>')
def pacote(slug):
    return jsonify(cat.obter_pacote(slug))


@bp.get('/pacotes/<slug>/saidas')
def saidas(slug):
    return jsonify(cat.saidas_disponiveis(slug))


@bp.get('/planos')
def planos():
    return jsonify(cat.listar_planos())
