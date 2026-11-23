from flask import Blueprint, jsonify, request

from ..security import usuario_atual
from ..services import catalogo_service as cat, destino_service as dest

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
