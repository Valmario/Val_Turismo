from flask import Blueprint, jsonify, request

from ..security import corpo_json, papel_requerido
from ..services import orcamento_service as svc

bp = Blueprint('orcamentos', __name__, url_prefix='/api')


@bp.post('/orcamentos')  # público: quem ainda não tem conta também pode pedir
def criar():
    return jsonify(svc.criar(corpo_json())), 201


@bp.get('/orcamentos')
@papel_requerido('atendente', 'admin')
def listar():
    return jsonify(svc.listar(request.args.get('status')))


@bp.patch('/orcamentos/<int:oid>/atendido')
@papel_requerido('atendente', 'admin')
def atendido(oid):
    return jsonify(svc.marcar_atendido(oid))
