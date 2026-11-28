from flask import Blueprint, jsonify, request

from ..services import mapa_service as ms

bp = Blueprint('mapa', __name__, url_prefix='/api/mapa')


@bp.get('')
def listar():
    return jsonify(ms.listar(request.args.get('destino')))


@bp.get('/<slug>')
def obter(slug):
    return jsonify(ms.obter(slug))
