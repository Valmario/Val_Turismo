from flask import Blueprint, jsonify

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import cliente_service as cs

bp = Blueprint('cliente', __name__, url_prefix='/api/cliente')


@bp.get('/painel')
@papel_requerido('cliente')
def painel():
    return jsonify(cs.painel(exigir_usuario()))


@bp.get('/perfil')
@papel_requerido('cliente')
def perfil():
    return jsonify(cs.perfil(exigir_usuario()))


@bp.patch('/perfil')
@papel_requerido('cliente')
def atualizar_perfil():
    return jsonify(cs.atualizar_perfil(exigir_usuario(), corpo_json()))


@bp.post('/senha')
@papel_requerido('cliente')
def senha():
    cs.alterar_senha(exigir_usuario(), corpo_json())
    return jsonify({'mensagem': 'Senha alterada.'})


@bp.get('/roteiro/<int:rid>/<pacote>')
@papel_requerido('cliente')
def roteiro(rid, pacote):
    return jsonify(cs.roteiro(exigir_usuario(), rid, pacote))


@bp.post('/orcamentos/vincular')
@papel_requerido('cliente')
def vincular():
    return jsonify(cs.vincular_orcamento(exigir_usuario(), corpo_json()))


@bp.post('/solicitacoes')
@papel_requerido('cliente')
def solicitar():
    return jsonify(cs.criar_solicitacao(exigir_usuario(), corpo_json())), 201

