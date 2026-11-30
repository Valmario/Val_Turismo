"""API do painel administrativo (/api/painel). Cada rota confere a permissão da seção pelo perfil de quem chama."""
from functools import wraps

from flask import Blueprint, Response, jsonify, request

from ..errors import ErroValidacao, SemPermissao
from ..security import corpo_json, exigir_usuario
from ..services import avaliacao_service as av, indicacao_service as ind, crm_service as crm, orcamento_service, painel_service as ps, proposta_service as propostas, proposta_pdf, financeiro_service as fin, financeiro_export, marketing_service as mkt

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


# ---- CRM ----
@bp.get('/crm/resumo')
@secao('crm')
def crm_resumo(u):
    return jsonify(crm.resumo())


@bp.get('/crm/responsaveis')
@secao('crm')
def crm_responsaveis(u):
    return jsonify(crm.responsaveis())


@bp.get('/crm/funil')
@secao('crm')
def crm_funil(u):
    a = request.args
    return jsonify(crm.funil(a.get('origem'), a.get('responsavel'), a.get('q')))


@bp.post('/crm/oportunidades')
@secao('crm', 'editar')
def crm_criar_oportunidade(u):
    return jsonify(crm.criar_oportunidade(u, corpo_json())), 201


@bp.patch('/crm/oportunidades/<int:oid>')
@secao('crm', 'editar')
def crm_atualizar_oportunidade(u, oid):
    return jsonify(crm.atualizar_oportunidade(u, oid, corpo_json()))


@bp.delete('/crm/oportunidades/<int:oid>')
@secao('crm', 'editar', so_admin=True)
def crm_excluir_oportunidade(u, oid):
    crm.excluir_oportunidade(oid)
    return jsonify({'mensagem': 'Oportunidade excluída.'})


@bp.get('/crm/clientes')
@secao('crm')
def crm_clientes(u):
    a = request.args
    return jsonify(crm.listar_clientes(a.get('classe'), a.get('cidade'), a.get('estado'), a.get('q'), a.get('preferencia')))


@bp.post('/crm/clientes')
@secao('crm', 'editar')
def crm_criar_cliente(u):
    return jsonify(crm.criar_cliente(corpo_json())), 201


@bp.get('/crm/clientes/<int:cid>')
@secao('crm')
def crm_ficha(u, cid):
    return jsonify(crm.ficha(cid))


@bp.patch('/crm/clientes/<int:cid>')
@secao('crm', 'editar')
def crm_atualizar_cliente(u, cid):
    return jsonify(crm.atualizar_cliente(cid, corpo_json(), u['papel'] == 'admin'))


@bp.post('/crm/clientes/<int:cid>/contatos')
@secao('crm', 'editar')
def crm_registrar_contato(u, cid):
    return jsonify(crm.registrar_contato(u, cid, corpo_json())), 201


@bp.delete('/crm/contatos/<int:tid>')
@secao('crm', 'editar', so_admin=True)
def crm_excluir_contato(u, tid):
    crm.excluir_contato(tid)
    return jsonify({'mensagem': 'Contato excluído.'})


@bp.get('/crm/lembretes')
@secao('crm')
def crm_lembretes(u):
    return jsonify(crm.listar_lembretes(request.args.get('estado', 'pendentes')))


@bp.post('/crm/lembretes')
@secao('crm', 'editar')
def crm_criar_lembrete(u):
    return jsonify(crm.criar_lembrete(u, corpo_json())), 201


@bp.patch('/crm/lembretes/<int:lid>')
@secao('crm', 'editar')
def crm_atualizar_lembrete(u, lid):
    return jsonify(crm.atualizar_lembrete(lid, corpo_json()))


@bp.delete('/crm/lembretes/<int:lid>')
@secao('crm', 'editar')
def crm_excluir_lembrete(u, lid):
    crm.excluir_lembrete(lid)
    return jsonify({'mensagem': 'Lembrete excluído.'})


@bp.get('/crm/conversao')
@secao('crm')
def crm_conversao(u):
    a = request.args
    return jsonify(crm.conversao(a.get('de'), a.get('ate'), a.get('origem'), a.get('responsavel')))


# ---- propostas comerciais (mesmas permissões da seção Orçamentos) ----
@bp.get('/propostas')
@secao('orcamentos')
def propostas_listar(u):
    return jsonify(propostas.listar(request.args.get('status'), request.args.get('q')))


@bp.get('/propostas/resumo')
@secao('orcamentos')
def propostas_resumo(u):
    return jsonify(propostas.resumo())


@bp.post('/propostas')
@secao('orcamentos', 'editar')
def propostas_criar(u):
    return jsonify(propostas.criar(u, corpo_json())), 201


@bp.get('/propostas/<int:pid>')
@secao('orcamentos')
def propostas_obter(u, pid):
    return jsonify(propostas.obter(pid))


@bp.patch('/propostas/<int:pid>')
@secao('orcamentos', 'editar')
def propostas_atualizar(u, pid):
    return jsonify(propostas.atualizar(u, pid, corpo_json()))


@bp.post('/propostas/<int:pid>/status')
@secao('orcamentos', 'editar')
def propostas_status(u, pid):
    d = corpo_json()
    return jsonify(propostas.alterar_status(u, pid, d.get('status'), d.get('motivo')))


@bp.post('/propostas/<int:pid>/converter')
@secao('orcamentos', 'editar')
def propostas_converter(u, pid):
    corpo_json()
    return jsonify(propostas.converter(u, pid))


@bp.get('/propostas/<int:pid>/pdf')
@secao('orcamentos')
def propostas_pdf(u, pid):
    p = propostas.obter(pid)
    return Response(proposta_pdf.gerar(p), mimetype='application/pdf', headers={'Content-Disposition': f"attachment; filename={p['codigo']}.pdf"})


@bp.delete('/propostas/<int:pid>')
@secao('orcamentos', 'editar', so_admin=True)
def propostas_excluir(u, pid):
    propostas.excluir(pid)
    return jsonify({'mensagem': 'Proposta excluída.'})


# ---- financeiro demonstrativo (só administrador; a seção `financeiro` de SECOES manda) ----
def _filtros():
    return {k: request.args.get(k) for k in ('de', 'ate', 'cliente_id', 'pacote_id', 'responsavel_id', 'q')}


@bp.get('/financeiro/opcoes')
@secao('financeiro')
def fin_opcoes(u):
    return jsonify(fin.opcoes())


@bp.get('/financeiro/indicadores')
@secao('financeiro')
def fin_indicadores(u):
    return jsonify({'indicadores': fin.indicadores(_filtros()), 'graficos': fin.graficos(_filtros())})


@bp.get('/financeiro/fluxo')
@secao('financeiro')
def fin_fluxo(u):
    return jsonify(fin.fluxo(_filtros()))


@bp.get('/financeiro/parcelamentos')
@secao('financeiro')
def fin_parcelamentos(u):
    return jsonify(fin.parcelamentos(_filtros()))


@bp.get('/financeiro/lancamentos')
@secao('financeiro')
def fin_listar(u):
    cats = request.args.get('categorias')
    return jsonify(fin.listar(_filtros(), request.args.get('tipo'), cats.split(',') if cats else None, request.args.get('status')))


@bp.post('/financeiro/lancamentos')
@secao('financeiro', 'editar')
def fin_criar(u):
    return jsonify(fin.criar(corpo_json())), 201


@bp.patch('/financeiro/lancamentos/<int:lid>')
@secao('financeiro', 'editar')
def fin_atualizar(u, lid):
    return jsonify(fin.atualizar(lid, corpo_json()))


@bp.post('/financeiro/lancamentos/<int:lid>/baixar')
@secao('financeiro', 'editar')
def fin_baixar(u, lid):
    return jsonify(fin.baixar(lid, corpo_json()))


@bp.post('/financeiro/lancamentos/<int:lid>/estornar')
@secao('financeiro', 'editar')
def fin_estornar(u, lid):
    corpo_json()
    return jsonify(fin.estornar(lid))


@bp.post('/financeiro/lancamentos/<int:lid>/cancelar')
@secao('financeiro', 'editar')
def fin_cancelar(u, lid):
    corpo_json()
    return jsonify(fin.cancelar(lid))


@bp.post('/financeiro/lancamentos/<int:lid>/parcelar')
@secao('financeiro', 'editar')
def fin_parcelar(u, lid):
    return jsonify(fin.parcelar(lid, corpo_json())), 201


@bp.delete('/financeiro/lancamentos/<int:lid>')
@secao('financeiro', 'editar')
def fin_excluir(u, lid):
    fin.excluir(lid)
    return jsonify({'mensagem': 'Lançamento excluído.'})


@bp.get('/financeiro/relatorio/<nome>')
@secao('financeiro')
def fin_relatorio(u, nome):
    return jsonify(fin.relatorio(nome, _filtros()))


@bp.get('/financeiro/exportar/<nome>.<formato>')
@secao('financeiro')
def fin_exportar(u, nome, formato):
    if formato not in ('xlsx', 'pdf'):
        raise ErroValidacao('Formato inválido.', {'formato': 'Use xlsx ou pdf.'})
    r = fin.relatorio(nome, _filtros())
    tipo = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if formato == 'xlsx' else 'application/pdf'
    dados = financeiro_export.xlsx(r) if formato == 'xlsx' else financeiro_export.pdf(r)
    return Response(dados, mimetype=tipo, headers={'Content-Disposition': f'attachment; filename=financeiro-{nome}.{formato}'})


# ---- marketing e promoções (só administrador; a seção `promocoes` de SECOES manda) ----
@bp.get('/marketing/campanhas')
@secao('promocoes')
def mkt_listar(u):
    a = request.args
    return jsonify(mkt.listar(a.get('status'), a.get('tipo'), a.get('q')))


@bp.get('/marketing/indicadores')
@secao('promocoes')
def mkt_indicadores(u):
    return jsonify(mkt.indicadores(request.args.get('de'), request.args.get('ate')))


@bp.post('/marketing/campanhas')
@secao('promocoes', 'editar')
def mkt_criar(u):
    return jsonify(mkt.criar(corpo_json())), 201


@bp.patch('/marketing/campanhas/<int:cid>')
@secao('promocoes', 'editar')
def mkt_atualizar(u, cid):
    return jsonify(mkt.atualizar(cid, corpo_json()))


@bp.post('/marketing/campanhas/<int:cid>/publicar')
@secao('promocoes', 'editar')
def mkt_publicar(u, cid):
    return jsonify(mkt.publicar(cid))


@bp.post('/marketing/campanhas/<int:cid>/encerrar')
@secao('promocoes', 'editar')
def mkt_encerrar(u, cid):
    return jsonify(mkt.encerrar(cid))


@bp.delete('/marketing/campanhas/<int:cid>')
@secao('promocoes', 'editar')
def mkt_excluir(u, cid):
    mkt.excluir(cid)
    return jsonify({'mensagem': 'Campanha excluída.'})


# ---- avaliações e indicações ----
@bp.get('/avaliacoes')
@secao('avaliacoes')
def avaliacoes(u):
    return jsonify(av.painel(request.args.get('status')))


@bp.post('/avaliacoes/<int:aid>/moderar')
@secao('avaliacoes', 'editar')
def moderar(u, aid):
    return jsonify(av.moderar(u, aid, corpo_json()))


@bp.get('/indicacoes')
@secao('indicacoes')
def indicacoes(u):
    return jsonify(ind.painel(request.args.get('status')))


@bp.put('/indicacoes/regras')
@secao('indicacoes', 'editar')
def regras(u):
    return jsonify(ind.atualizar_regras(corpo_json()))


@bp.post('/indicacoes/beneficios/<int:bid>')
@secao('indicacoes', 'editar')
def beneficio(u, bid):
    return jsonify(ind.alterar_beneficio(bid, corpo_json()))
