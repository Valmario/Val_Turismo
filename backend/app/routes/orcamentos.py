from flask import Blueprint, jsonify, request

from ..security import corpo_json, papel_requerido
from ..services import orcamento_service as svc

bp = Blueprint('orcamentos', __name__, url_prefix='/api')


@bp.post('/orcamentos')  # público: quem ainda não tem conta também pode pedir
def criar():
    return jsonify(svc.criar(corpo_json())), 201


@bp.get('/orcamentos/consulta')  # público, mas exige número + telefone do próprio pedido
def consulta():
    return jsonify(svc.consultar(request.args.get('numero', ''), request.args.get('telefone', '')))


@bp.get('/orcamentos')
@papel_requerido('atendente', 'admin')
def listar():
    a = request.args
    return jsonify(svc.listar(a.get('status'), a.get('servico'), a.get('q'), a.get('de'), a.get('ate')))


@bp.get('/orcamentos/resumo')
@papel_requerido('atendente', 'admin')
def resumo():
    return jsonify(svc.resumo())


@bp.patch('/orcamentos/<int:oid>')
@papel_requerido('atendente', 'admin')
def atualizar(oid):
    return jsonify(svc.atualizar(oid, corpo_json()))


@bp.post('/orcamentos/<int:oid>/reserva')
@papel_requerido('atendente', 'admin')
def gerar_reserva(oid):
    return jsonify(svc.gerar_reserva(oid, corpo_json())), 201
