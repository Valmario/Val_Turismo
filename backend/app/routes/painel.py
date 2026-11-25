"""API do painel administrativo (/api/painel). Cada rota confere a permissão da seção pelo perfil de quem chama."""
from functools import wraps

from flask import Blueprint, jsonify, request

from ..errors import SemPermissao
from ..security import corpo_json, exigir_usuario
from ..services import orcamento_service, painel_service as ps

bp = Blueprint('painel', __name__, url_prefix='/api/painel')


def secao(nome, nivel='ver', so_admin=None):
    """Exige que o perfil possa ver (ou alterar) a seção; `so_admin` marca a operação que o atendente nunca faz."""
    def deco(f):
        @wraps(f)
        def interno(*a, **kw):
            u = exigir_usuario()
            ps.exigir(u, nome, nivel)
            if so_admin and u['papel'] != 'admin':
                raise SemPermissao('Esta operação é só do administrador.')
            return f(u, *a, **kw)
        return interno
    return deco


@bp.get('/menu')
def menu():
    u = exigir_usuario()
    itens = ps.menu(u)
    if not itens:
        raise SemPermissao('Esta área é só da equipe.')
    return jsonify({'usuario': u, 'secoes': itens})


@bp.get('/dashboard')
@secao('dashboard')
def dashboard(u):
    return jsonify(ps.dashboard())


@bp.get('/clientes')
@secao('clientes')
def clientes(u):
    return jsonify(ps.listar_clientes(request.args.get('q')))


@bp.post('/clientes')
@secao('clientes', 'editar')
def criar_cliente(u):
    return jsonify(ps.criar_cliente(corpo_json())), 201


@bp.patch('/clientes/<int:cid>')
@secao('clientes', 'editar')
def atualizar_cliente(u, cid):
    return jsonify(ps.atualizar_cliente(cid, corpo_json()))


@bp.delete('/clientes/<int:cid>')
@secao('clientes', 'editar')
def excluir_cliente(u, cid):
    ps.excluir_cliente(cid)
    return jsonify({'mensagem': 'Cliente excluído.'})


@bp.post('/reservas')
@secao('reservas', 'editar', so_admin=True)
def criar_reserva(u):
    return jsonify(ps.criar_reserva(u, corpo_json())), 201


@bp.delete('/reservas/<int:rid>')
@secao('reservas', 'editar', so_admin=True)
def excluir_reserva(u, rid):
    ps.excluir_reserva(rid)
    return jsonify({'mensagem': 'Reserva excluída.'})


@bp.post('/orcamentos')
@secao('orcamentos', 'editar')
def criar_orcamento(u):
    return jsonify(orcamento_service.criar(corpo_json(), limitar=False)), 201


@bp.delete('/orcamentos/<int:oid>')
@secao('orcamentos', 'editar', so_admin=True)
def excluir_orcamento(u, oid):
    ps.excluir_registro('orcamentos', oid, 'Pedido')
    return jsonify({'mensagem': 'Pedido excluído.'})


@bp.delete('/solicitacoes/<int:sid>')
@secao('atendimento', 'editar', so_admin=True)
def excluir_solicitacao(u, sid):
    ps.excluir_registro('solicitacoes', sid, 'Solicitação')
    return jsonify({'mensagem': 'Solicitação excluída.'})


@bp.get('/financeiro')
@secao('financeiro')
def financeiro(u):
    a = request.args
    return jsonify(ps.financeiro(a.get('status'), a.get('metodo'), a.get('de'), a.get('ate')))


@bp.patch('/financeiro/<int:pid>')
@secao('financeiro', 'editar')
def pagamento(u, pid):
    return jsonify(ps.alterar_pagamento(u, pid, (corpo_json() or {}).get('status')))


@bp.get('/relatorios/<tipo>')
@secao('relatorios')
def relatorio(u, tipo):
    return jsonify(ps.relatorio(tipo, request.args.get('de'), request.args.get('ate')))


@bp.get('/usuarios')
@secao('usuarios')
def usuarios(u):
    return jsonify(ps.listar_equipe())


@bp.post('/usuarios')
@secao('usuarios', 'editar')
def criar_usuario(u):
    return jsonify(ps.criar_usuario(corpo_json())), 201


@bp.patch('/usuarios/<int:uid>')
@secao('usuarios', 'editar')
def atualizar_usuario(u, uid):
    return jsonify(ps.atualizar_usuario(u, uid, corpo_json()))


@bp.delete('/usuarios/<int:uid>')
@secao('usuarios', 'editar')
def excluir_usuario(u, uid):
    ps.excluir_usuario(u, uid)
    return jsonify({'mensagem': 'Usuário excluído.'})


@bp.get('/configuracoes')
@secao('configuracoes')
def configuracoes(u):
    return jsonify(ps.configuracoes())


@bp.put('/configuracoes')
@secao('configuracoes', 'editar')
def salvar_configuracoes(u):
    return jsonify(ps.salvar_configuracoes(corpo_json()))
