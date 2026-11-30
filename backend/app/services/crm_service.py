"""CRM: ficha do cliente, contatos, lembretes, funil de vendas e relatórios de conversão.

O funil conversa com os outros módulos: orçamentos e reservas criam e movem oportunidades sozinhos (`sincronizar`),
e a equipe move as etapas à mão. A classificação do cliente é calculada na hora, nunca guardada.
"""
import re
import secrets
from datetime import datetime, timedelta

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador, data_iso, hoje

ETAPAS = [('novo_contato', 'Novo contato'), ('atendimento_iniciado', 'Atendimento iniciado'), ('orcamento_enviado', 'Orçamento enviado'),
          ('negociacao', 'Negociação'), ('aguardando_pagamento', 'Aguardando pagamento'), ('venda_confirmada', 'Venda confirmada'),
          ('oportunidade_perdida', 'Oportunidade perdida')]
ORDEM = {e: i for i, (e, _) in enumerate(ETAPAS)}
FINAIS = ('venda_confirmada', 'oportunidade_perdida')
ORIGENS = ('site', 'whatsapp', 'telefone', 'indicacao', 'redes_sociais', 'outro')
CANAIS = ('telefone', 'whatsapp', 'email', 'presencial', 'site', 'outro')
UFS = ('AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO')
CLASSES = ('potencial', 'ativo', 'recorrente', 'inativo')
INATIVO_DIAS = 180   # sem compra, pedido nem contato há tanto tempo = inativo
PARADA_DIAS = 7      # oportunidade aberta sem movimento há tanto tempo = parada
DE_RESERVA = {'pendente': 'aguardando_pagamento', 'confirmada': 'venda_confirmada', 'concluida': 'venda_confirmada', 'cancelada': 'oportunidade_perdida'}
DE_PROPOSTA = {'em_elaboracao': 'atendimento_iniciado', 'enviado': 'orcamento_enviado', 'em_negociacao': 'negociacao', 'aprovado': 'aguardando_pagamento',
               'recusado': 'oportunidade_perdida', 'expirado': 'oportunidade_perdida'}
DE_ORCAMENTO = {'novo': 'novo_contato', 'em_contato': 'atendimento_iniciado', 'orcado': 'orcamento_enviado', 'fechado': 'aguardando_pagamento', 'perdido': 'oportunidade_perdida'}


# ---------------------------------------------------------------- integração (chamada por orçamentos, reservas e pagamentos)
def _mover(con, op_id, para, autor=None, motivo=None):
    op = con.execute('SELECT etapa FROM crm_oportunidades WHERE id = ?', (op_id,)).fetchone()
    final = para in FINAIS
    con.execute('''UPDATE crm_oportunidades SET etapa = ?, atualizado_em = datetime('now'), fechado_em = CASE WHEN ? THEN datetime('now') END,
                   motivo_perda = CASE WHEN ? = 'oportunidade_perdida' THEN COALESCE(?, motivo_perda) END WHERE id = ?''', (para, final, para, motivo, op_id))
    con.execute('INSERT INTO crm_historico (oportunidade_id, de_etapa, para_etapa, autor_id) VALUES (?,?,?,?)', (op_id, op['etapa'], para, autor))


def _criar(con, cliente_id, titulo, etapa, valor, origem, criado_em, destino_id=None, orcamento_id=None, reserva_id=None, responsavel=None, motivo=None):
    fechado = criado_em if etapa in FINAIS else None
    op = con.execute('''INSERT INTO crm_oportunidades (cliente_id, titulo, etapa, valor_centavos, origem, destino_id, orcamento_id, reserva_id, responsavel_id, motivo_perda,
                        criado_em, atualizado_em, fechado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                     (cliente_id, titulo, etapa, valor, origem, destino_id, orcamento_id, reserva_id, responsavel, motivo, criado_em, criado_em, fechado)).lastrowid
    con.execute('INSERT INTO crm_historico (oportunidade_id, de_etapa, para_etapa, criado_em) VALUES (?,?,?,?)', (op, None, etapa, criado_em))
    return op


def sincronizar(con, op_id):
    """Alinha a oportunidade com a reserva (que manda) ou, sem reserva, com o orçamento. Só avança; vendas e perdas valem sempre."""
    op = con.execute('SELECT * FROM crm_oportunidades WHERE id = ?', (op_id,)).fetchone()
    if op['reserva_id']:
        r = con.execute('SELECT status, valor_total_centavos FROM reservas WHERE id = ?', (op['reserva_id'],)).fetchone()
        alvo, valor, motivo = DE_RESERVA[r['status']], r['valor_total_centavos'], 'Reserva cancelada'
    elif op['proposta_id']:
        pr = con.execute('SELECT status, total_centavos FROM propostas WHERE id = ?', (op['proposta_id'],)).fetchone()
        alvo, valor, motivo = DE_PROPOSTA[pr['status']], pr['total_centavos'], 'Proposta ' + ('expirada' if pr['status'] == 'expirado' else 'recusada')
    elif op['orcamento_id']:
        o = con.execute('SELECT status, valor_estimado_centavos FROM orcamentos WHERE id = ?', (op['orcamento_id'],)).fetchone()
        alvo, valor, motivo = DE_ORCAMENTO[o['status']], o['valor_estimado_centavos'], 'Pedido marcado como perdido'
    else:
        return
    if valor and valor != op['valor_centavos']:
        con.execute('UPDATE crm_oportunidades SET valor_centavos = ? WHERE id = ?', (valor, op_id))
    if alvo != op['etapa'] and (alvo in FINAIS or (op['etapa'] not in FINAIS and ORDEM[alvo] > ORDEM[op['etapa']])):
        _mover(con, op_id, alvo, motivo=motivo)


def registrar_orcamento(con, oid):
    """Pedido ligado a um cliente vira oportunidade (se ainda não for). Pedido sem conta não entra no funil."""
    o = con.execute('SELECT * FROM orcamentos WHERE id = ?', (oid,)).fetchone()
    if not o or not o['cliente_id']:
        return
    existente = con.execute('SELECT id FROM crm_oportunidades WHERE orcamento_id = ?', (oid,)).fetchone()
    if existente:
        return sincronizar(con, existente['id'])
    destino = con.execute('SELECT nome FROM destinos WHERE id = ?', (o['destino_id'],)).fetchone() if o['destino_id'] else None
    titulo = ('Hospedagem' if o['servico'] == 'hospedagem' else 'Roteiro') + (f" em {destino['nome']}" if destino else '') + f" (pedido #{oid})"
    reserva = con.execute('SELECT id FROM crm_oportunidades WHERE reserva_id = ?', (o['reserva_id'],)).fetchone() if o['reserva_id'] else None
    if reserva:  # a reserva já tinha criado uma oportunidade: o pedido passa a ser a origem dela
        con.execute('UPDATE crm_oportunidades SET orcamento_id = ?, titulo = ? WHERE id = ?', (oid, titulo, reserva['id']))
        return
    op = _criar(con, o['cliente_id'], titulo, DE_ORCAMENTO[o['status']], o['valor_estimado_centavos'] or 0, 'site', o['criado_em'], o['destino_id'], oid, o['reserva_id'])
    if o['reserva_id']:
        sincronizar(con, op)


def registrar_proposta(con, pid):
    """A proposta assume a oportunidade do pedido (ou da reserva) a que está ligada; sem nenhuma, cria uma. A reserva, quando existe, passa a mandar."""
    p = con.execute('SELECT p.*, d.nome AS destino FROM propostas p JOIN destinos d ON d.id = p.destino_id WHERE p.id = ?', (pid,)).fetchone()
    op = con.execute('SELECT id FROM crm_oportunidades WHERE proposta_id = ?', (pid,)).fetchone()
    op = op or (p['orcamento_id'] and con.execute('SELECT id FROM crm_oportunidades WHERE orcamento_id = ?', (p['orcamento_id'],)).fetchone())
    op = op or (p['reserva_id'] and con.execute('SELECT id FROM crm_oportunidades WHERE reserva_id = ?', (p['reserva_id'],)).fetchone())
    if op:
        op = op['id']
        con.execute('UPDATE crm_oportunidades SET proposta_id = ? WHERE id = ?', (pid, op))
    else:
        op = _criar(con, p['cliente_id'], f"Proposta #{pid} · {p['destino']}", DE_PROPOSTA[p['status']], p['total_centavos'], 'outro', p['criado_em'], p['destino_id'], None, None)
        con.execute('UPDATE crm_oportunidades SET proposta_id = ? WHERE id = ?', (pid, op))
    if p['reserva_id']:
        con.execute('DELETE FROM crm_oportunidades WHERE reserva_id = ? AND id != ?', (p['reserva_id'], op))
        con.execute('UPDATE crm_oportunidades SET reserva_id = ? WHERE id = ?', (p['reserva_id'], op))
    sincronizar(con, op)


def registrar_reserva(con, rid):
    """Reserva vira oportunidade, ou fecha a que já nasceu do pedido de orçamento ligado a ela."""
    if con.execute('SELECT 1 FROM crm_oportunidades WHERE reserva_id = ?', (rid,)).fetchone():
        return
    r = con.execute('SELECT * FROM reservas WHERE id = ?', (rid,)).fetchone()
    via_pedido = con.execute('''SELECT p.id FROM crm_oportunidades p JOIN orcamentos o ON o.id = p.orcamento_id
                                WHERE o.reserva_id = ? AND p.reserva_id IS NULL''', (rid,)).fetchone()
    if via_pedido:
        con.execute('UPDATE crm_oportunidades SET reserva_id = ? WHERE id = ?', (rid, via_pedido['id']))
        return sincronizar(con, via_pedido['id'])
    item = con.execute('''SELECT d.id AS destino_id, d.nome, (SELECT COUNT(*) FROM reserva_itens WHERE reserva_id = ?) AS n
                          FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id JOIN destinos d ON d.id = p.destino_id WHERE i.reserva_id = ? ORDER BY i.id LIMIT 1''', (rid, rid)).fetchone()
    titulo = f"Reserva #{rid}" + (f" · {item['nome']}" + (f" e mais {item['n'] - 1}" if item['n'] > 1 else '') if item else '')
    op = _criar(con, r['cliente_id'], titulo, DE_RESERVA[r['status']], r['valor_total_centavos'], 'site', r['criado_em'], item['destino_id'] if item else None, None, rid)
    if r['status'] == 'cancelada':
        con.execute("UPDATE crm_oportunidades SET motivo_perda = 'Reserva cancelada' WHERE id = ?", (op,))


def sincronizar_reserva(con, rid):
    for op in con.execute('SELECT id FROM crm_oportunidades WHERE reserva_id = ?', (rid,)).fetchall():
        sincronizar(con, op['id'])


def vincular_reserva(con, oid, rid):
    """O pedido gerou a reserva: as duas oportunidades (do pedido e da reserva) viram uma só."""
    do_pedido = con.execute('SELECT id FROM crm_oportunidades WHERE orcamento_id = ?', (oid,)).fetchone()
    da_reserva = con.execute('SELECT id FROM crm_oportunidades WHERE reserva_id = ?', (rid,)).fetchone()
    if do_pedido and da_reserva and do_pedido['id'] != da_reserva['id']:
        con.execute('DELETE FROM crm_oportunidades WHERE id = ?', (da_reserva['id'],))
    if do_pedido:
        con.execute('UPDATE crm_oportunidades SET reserva_id = ? WHERE id = ?', (rid, do_pedido['id']))
        sincronizar(con, do_pedido['id'])


def ao_excluir_reserva(con, rid):
    con.execute("UPDATE crm_oportunidades SET motivo_perda = 'Reserva excluída' WHERE reserva_id = ? AND etapa NOT IN ('venda_confirmada', 'oportunidade_perdida')", (rid,))
    for op in con.execute("SELECT id FROM crm_oportunidades WHERE reserva_id = ? AND etapa NOT IN ('venda_confirmada', 'oportunidade_perdida')", (rid,)).fetchall():
        _mover(con, op['id'], 'oportunidade_perdida', motivo='Reserva excluída')


def sincronizar_tudo(con):
    """Cria as oportunidades que faltam (banco anterior ao CRM): primeiro os pedidos ligados a clientes, depois as reservas."""
    for o in con.execute('SELECT id FROM orcamentos WHERE cliente_id IS NOT NULL ORDER BY id').fetchall():
        registrar_orcamento(con, o['id'])
    for r in con.execute('SELECT id FROM reservas ORDER BY id').fetchall():
        registrar_reserva(con, r['id'])


# ---------------------------------------------------------------- clientes
def classe(compras, ultima, ativo):
    """inativo: conta desativada ou sem movimento há 180 dias · recorrente: 2 compras ou mais · ativo: 1 compra · potencial: ainda não comprou."""
    parado = ultima and (hoje() - data_iso(ultima[:10])).days > INATIVO_DIAS
    return 'inativo' if not ativo or parado else 'recorrente' if compras >= 2 else 'ativo' if compras == 1 else 'potencial'


_LISTA = '''SELECT c.id, u.nome, u.email, u.ativo, u.criado_em, c.telefone, c.whatsapp, c.cidade, c.estado, c.preferencias, c.cpf, c.observacoes,
       (SELECT COUNT(*) FROM reservas r WHERE r.cliente_id = c.id AND r.status IN ('confirmada', 'concluida')) AS compras,
       (SELECT COALESCE(SUM(valor_total_centavos), 0) FROM reservas r WHERE r.cliente_id = c.id AND r.status IN ('confirmada', 'concluida')) AS gasto_centavos,
       (SELECT COUNT(*) FROM orcamentos o WHERE o.cliente_id = c.id) AS orcamentos,
       (SELECT COUNT(*) FROM crm_oportunidades p WHERE p.cliente_id = c.id AND p.etapa NOT IN ('venda_confirmada', 'oportunidade_perdida')) AS oportunidades_abertas,
       (SELECT MIN(vencimento) FROM crm_lembretes l WHERE l.cliente_id = c.id AND l.feito = 0) AS proximo_lembrete,
       MAX(u.criado_em, COALESCE((SELECT MAX(criado_em) FROM reservas r WHERE r.cliente_id = c.id), ''), COALESCE((SELECT MAX(criado_em) FROM orcamentos o WHERE o.cliente_id = c.id), ''),
           COALESCE((SELECT MAX(criado_em) FROM crm_contatos t WHERE t.cliente_id = c.id), '')) AS ultima_atividade
       FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.papel = 'cliente' '''


def _cliente(r):
    d = dict(r)
    d['ativo'] = bool(d['ativo'])
    d['classe'] = classe(d['compras'], d['ultima_atividade'], d['ativo'])
    d['gasto'] = d.pop('gasto_centavos') / 100
    return d


def listar_clientes(classe_=None, cidade=None, estado=None, q=None, preferencia=None):
    if classe_ not in (None, '') + CLASSES:
        raise ErroValidacao('Classe inválida.', {'classe': 'Use ' + ', '.join(CLASSES) + '.'})
    sql, args = _LISTA, []
    for col, valor in (('c.cidade', cidade), ('c.estado', estado)):
        if valor:
            sql += f'AND {col} = ? COLLATE NOCASE '; args.append(valor.strip())
    if preferencia:
        sql += 'AND c.preferencias LIKE ? '; args.append(f'%{preferencia.strip()[:40]}%')
    if q:
        sql += 'AND (u.nome LIKE ? OR u.email LIKE ? OR c.telefone LIKE ? OR c.whatsapp LIKE ? OR c.cpf LIKE ?) '; args += [f'%{q.strip()[:60]}%'] * 5
    linhas = [_cliente(r) for r in conexao().execute(sql + 'ORDER BY c.id DESC', args)]
    contagem = {k: 0 for k in CLASSES}
    for c in linhas:
        contagem[c['classe']] += 1
    return {'contagem': contagem, 'clientes': [c for c in linhas if not classe_ or c['classe'] == classe_]}


def _cliente_por_id(cid):
    r = conexao().execute(_LISTA + 'AND c.id = ?', (cid,)).fetchone()
    if not r:
        raise NaoEncontrado('Cliente não encontrado.')
    return _cliente(r)


def _extras(v):
    """Campos do CRM, validados juntos; o que vier vazio vira NULL."""
    cpf = v.texto('cpf', 5, 20, obrigatorio=False)
    if cpf and not re.fullmatch(r'[0-9A-Za-z.\-]+', cpf):
        v.erro('cpf', 'Use só letras, números, ponto e hífen. Informe um CPF fictício ou um código demonstrativo.')
    zap = v.telefone('whatsapp') if v.dados.get('whatsapp') not in (None, '') else None
    uf = (v.texto('estado', 2, 2, obrigatorio=False) or '').upper() or None
    if uf and uf not in UFS:
        v.erro('estado', 'Use a sigla de um estado brasileiro (CE, SP...).')
    extras = {'cpf': cpf, 'whatsapp': zap, 'estado': uf, 'preferencias': v.texto('preferencias', 1, 300, obrigatorio=False), 'observacoes': v.texto('observacoes', 1, 1000, obrigatorio=False)}
    v.concluir()
    return extras


def criar_cliente(dados):
    """Cadastro pela equipe. Sem senha, o sistema gera uma que ninguém vê: o cliente cria a dele em "Esqueci minha senha"."""
    from . import auth_service
    dados = dict(dados) if isinstance(dados, dict) else {}
    extras = _extras(Validador(dados))  # confere antes de criar a conta
    gerada = not dados.get('senha')
    if gerada:
        dados['senha'] = secrets.token_urlsafe(12) + 'a1'
    uid = auth_service.cadastrar(dados)
    cid = conexao().execute('SELECT id FROM clientes WHERE usuario_id = ?', (uid,)).fetchone()['id']
    with transacao() as con:
        con.execute('UPDATE clientes SET cpf = ?, whatsapp = ?, estado = ?, preferencias = ?, observacoes = ? WHERE id = ?', (*extras.values(), cid))
    return {**_cliente_por_id(cid), 'senha_gerada': gerada}


def atualizar_cliente(cid, dados, admin):
    """Qualquer perfil da equipe edita contato e CRM; nome e e-mail só o administrador (a conta e a senha ficam em Clientes)."""
    atual = _cliente_por_id(cid)
    dados = dados if isinstance(dados, dict) else {}
    perfil = {k: dados[k] for k in ('telefone', 'cidade') + (('nome', 'email') if admin else ()) if k in dados}
    chaves = ('cpf', 'whatsapp', 'estado', 'preferencias', 'observacoes')
    if not perfil and not any(k in dados for k in chaves):
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie algum campo do cadastro.'})
    extras = _extras(Validador({**{k: atual[k] for k in chaves}, **{k: dados[k] for k in chaves if k in dados}}))
    from . import cliente_service  # import tardio: cliente_service chega aqui por orcamento_service
    usuario = {'id': conexao().execute('SELECT usuario_id FROM clientes WHERE id = ?', (cid,)).fetchone()['usuario_id']}
    if perfil:
        cliente_service.atualizar_perfil(usuario, perfil, exigir_senha=False)
    with transacao() as con:
        con.execute('UPDATE clientes SET cpf = ?, whatsapp = ?, estado = ?, preferencias = ?, observacoes = ? WHERE id = ?', (*extras.values(), cid))
    return ficha(cid)


def ficha(cid):
    con = conexao()
    c = _cliente_por_id(cid)
    c['compras_lista'] = [{**dict(r), 'valor': r['valor_centavos'] / 100} for r in con.execute(
        '''SELECT r.id, r.criado_em, r.status, r.pessoas, r.valor_total_centavos AS valor_centavos,
                  (SELECT group_concat(p.nome, ' + ') FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id WHERE i.reserva_id = r.id) AS pacotes,
                  (SELECT g.status FROM pagamentos g WHERE g.reserva_id = r.id ORDER BY g.id DESC LIMIT 1) AS pagamento
           FROM reservas r WHERE r.cliente_id = ? ORDER BY r.id DESC''', (cid,))]
    c['orcamentos_lista'] = [{**dict(r), 'valor': r['valor_centavos'] / 100 if r['valor_centavos'] else None} for r in con.execute(
        '''SELECT o.id, o.criado_em, o.servico, o.status, o.valor_estimado_centavos AS valor_centavos, d.nome AS destino
           FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id WHERE o.cliente_id = ? ORDER BY o.id DESC''', (cid,))]
    c['contatos'] = [dict(r) for r in con.execute(
        '''SELECT t.id, t.tipo, t.canal, t.resumo, t.criado_em, t.oportunidade_id, u.nome AS autor FROM crm_contatos t LEFT JOIN usuarios u ON u.id = t.autor_id
           WHERE t.cliente_id = ? AND t.tipo = 'contato' ORDER BY t.criado_em DESC, t.id DESC''', (cid,))]
    c['atendimentos'] = sorted([{**dict(r), 'origem': 'equipe'} for r in con.execute(
        '''SELECT t.id, t.canal, t.resumo AS texto, NULL AS resposta, NULL AS status, t.criado_em, u.nome AS autor FROM crm_contatos t LEFT JOIN usuarios u ON u.id = t.autor_id
           WHERE t.cliente_id = ? AND t.tipo = 'atendimento' ''', (cid,))] + [{**dict(r), 'origem': 'cliente'} for r in con.execute(
        "SELECT id, assunto AS canal, mensagem AS texto, resposta, status, criado_em, NULL AS autor FROM solicitacoes WHERE cliente_id = ?", (cid,))],
        key=lambda x: x['criado_em'], reverse=True)
    c['oportunidades'] = [_oportunidade(r) for r in con.execute(_OPS + ' WHERE p.cliente_id = ? ORDER BY p.id DESC', (cid,))]
    c['lembretes'] = [dict(r) for r in con.execute(_LEMBRETES + ' WHERE l.cliente_id = ? ORDER BY l.feito, l.vencimento', (cid,))]
    compras = [x for x in c['compras_lista'] if x['status'] in ('confirmada', 'concluida')]
    c['resumo'] = {'compras': len(compras), 'gasto': c['gasto'], 'ticket_medio': round(c['gasto'] / len(compras), 2) if compras else 0, 'ultima_compra': compras[0]['criado_em'] if compras else None}
    return c


# ---------------------------------------------------------------- contatos
def registrar_contato(autor, cid, dados):
    _cliente_por_id(cid)
    v = Validador(dados)
    tipo, canal, resumo = v.escolha('tipo', ('contato', 'atendimento')), v.escolha('canal', CANAIS), v.texto('resumo', 3, 500)
    op = dados.get('oportunidade_id')
    if op is not None and (not isinstance(op, int) or not conexao().execute('SELECT 1 FROM crm_oportunidades WHERE id = ? AND cliente_id = ?', (op, cid)).fetchone()):
        v.erro('oportunidade_id', 'Escolha uma oportunidade deste cliente.')
    v.concluir()
    with transacao() as con:
        tid = con.execute('INSERT INTO crm_contatos (cliente_id, oportunidade_id, tipo, canal, resumo, autor_id) VALUES (?,?,?,?,?,?)', (cid, op, tipo, canal, resumo, autor['id'])).lastrowid
        if op:  # o primeiro contato sobre um novo contato inicia o atendimento
            if con.execute("SELECT etapa FROM crm_oportunidades WHERE id = ?", (op,)).fetchone()['etapa'] == 'novo_contato':
                _mover(con, op, 'atendimento_iniciado', autor['id'])
            else:
                con.execute("UPDATE crm_oportunidades SET atualizado_em = datetime('now') WHERE id = ?", (op,))
    return {'id': tid}


def excluir_contato(tid):
    with transacao() as con:
        if con.execute('DELETE FROM crm_contatos WHERE id = ?', (tid,)).rowcount == 0:
            raise NaoEncontrado('Contato não encontrado.')


# ---------------------------------------------------------------- lembretes
_LEMBRETES = '''SELECT l.id, l.cliente_id, u.nome AS cliente, l.oportunidade_id, p.titulo AS oportunidade, l.titulo, l.vencimento, l.feito, l.responsavel_id, r.nome AS responsavel
                FROM crm_lembretes l JOIN clientes c ON c.id = l.cliente_id JOIN usuarios u ON u.id = c.usuario_id
                LEFT JOIN crm_oportunidades p ON p.id = l.oportunidade_id LEFT JOIN usuarios r ON r.id = l.responsavel_id'''


def _responsavel(v, campo, padrao):
    r = v.dados.get(campo, padrao)
    if r is not None and (not isinstance(r, int) or not conexao().execute("SELECT 1 FROM usuarios WHERE id = ? AND papel != 'cliente' AND ativo = 1", (r,)).fetchone()):
        v.erro(campo, 'Escolha alguém da equipe.')
    return r


def listar_lembretes(estado='pendentes'):
    hj = hoje().isoformat()
    filtros = {'pendentes': ('l.feito = 0', []), 'atrasados': ('l.feito = 0 AND l.vencimento < ?', [hj]), 'hoje': ('l.feito = 0 AND l.vencimento = ?', [hj]),
               'feitos': ('l.feito = 1', []), 'todos': ('1 = 1', [])}
    if estado not in filtros:
        raise ErroValidacao('Filtro inválido.', {'estado': 'Use ' + ', '.join(filtros) + '.'})
    onde, args = filtros[estado]
    return [{**dict(r), 'feito': bool(r['feito']), 'atrasado': not r['feito'] and r['vencimento'] < hj}
            for r in conexao().execute(f'{_LEMBRETES} WHERE {onde} ORDER BY l.feito, l.vencimento, l.id', args)]


def _lembrete(lid):
    r = conexao().execute(_LEMBRETES + ' WHERE l.id = ?', (lid,)).fetchone()
    if not r:
        raise NaoEncontrado('Lembrete não encontrado.')
    return {**dict(r), 'feito': bool(r['feito']), 'atrasado': not r['feito'] and r['vencimento'] < hoje().isoformat()}


def criar_lembrete(autor, dados):
    v = Validador(dados)
    titulo, venc = v.texto('titulo', 3, 120), v.dados.get('vencimento')
    if data_iso(venc) is None:
        v.erro('vencimento', 'Use a data no formato AAAA-MM-DD.')
    cid = dados.get('cliente_id')
    if not isinstance(cid, int) or not conexao().execute('SELECT 1 FROM clientes WHERE id = ?', (cid,)).fetchone():
        v.erro('cliente_id', 'Escolha um cliente cadastrado.')
    op = dados.get('oportunidade_id')
    if op is not None and (not isinstance(op, int) or not conexao().execute('SELECT 1 FROM crm_oportunidades WHERE id = ? AND cliente_id = ?', (op, cid)).fetchone()):
        v.erro('oportunidade_id', 'Escolha uma oportunidade deste cliente.')
    resp = _responsavel(v, 'responsavel_id', autor['id'])
    v.concluir()
    with transacao() as con:
        lid = con.execute('INSERT INTO crm_lembretes (cliente_id, oportunidade_id, titulo, vencimento, responsavel_id) VALUES (?,?,?,?,?)', (cid, op, titulo, venc, resp)).lastrowid
    return _lembrete(lid)


def atualizar_lembrete(lid, dados):
    atual = _lembrete(lid)
    dados = dados if isinstance(dados, dict) else {}
    v = Validador({**atual, **dados})
    titulo = v.texto('titulo', 3, 120)
    if data_iso(v.dados['vencimento']) is None:
        v.erro('vencimento', 'Use a data no formato AAAA-MM-DD.')
    if not isinstance(v.dados['feito'], bool):
        v.erro('feito', 'Use true ou false.')
    resp = _responsavel(v, 'responsavel_id', None)
    v.concluir()
    with transacao() as con:
        con.execute('UPDATE crm_lembretes SET titulo = ?, vencimento = ?, feito = ?, responsavel_id = ? WHERE id = ?', (titulo, v.dados['vencimento'], int(v.dados['feito']), resp, lid))
    return _lembrete(lid)


def excluir_lembrete(lid):
    with transacao() as con:
        if con.execute('DELETE FROM crm_lembretes WHERE id = ?', (lid,)).rowcount == 0:
            raise NaoEncontrado('Lembrete não encontrado.')


# ---------------------------------------------------------------- oportunidades e funil
_OPS = '''SELECT p.id, p.cliente_id, u.nome AS cliente, p.titulo, p.etapa, p.valor_centavos, p.origem, p.destino_id, d.nome AS destino, d.slug AS destino_slug, p.orcamento_id, p.reserva_id, p.motivo_perda,
                 p.responsavel_id, r.nome AS responsavel, p.criado_em, p.atualizado_em, p.fechado_em
          FROM crm_oportunidades p JOIN clientes c ON c.id = p.cliente_id JOIN usuarios u ON u.id = c.usuario_id
          LEFT JOIN destinos d ON d.id = p.destino_id LEFT JOIN usuarios r ON r.id = p.responsavel_id'''


def _oportunidade(r):
    d = dict(r)
    d['valor'] = d.pop('valor_centavos') / 100
    d['parada_dias'] = (hoje() - data_iso(d['atualizado_em'][:10])).days if d['etapa'] not in FINAIS and (hoje() - data_iso(d['atualizado_em'][:10])).days >= PARADA_DIAS else 0
    return d


def _filtros(origem, responsavel, q):
    onde, args = '', []
    if origem:
        if origem not in ORIGENS:
            raise ErroValidacao('Origem inválida.', {'origem': 'Use ' + ', '.join(ORIGENS) + '.'})
        onde += ' AND p.origem = ?'; args.append(origem)
    if responsavel:
        onde += ' AND p.responsavel_id = ?'; args.append(int(responsavel) if str(responsavel).isdigit() else -1)
    if q:
        onde += ' AND (p.titulo LIKE ? OR u.nome LIKE ?)'; args += [f'%{q.strip()[:60]}%'] * 2
    return onde, args


def funil(origem=None, responsavel=None, q=None):
    onde, args = _filtros(origem, responsavel, q)
    ops = [_oportunidade(r) for r in conexao().execute(f'{_OPS} WHERE 1 = 1{onde} ORDER BY p.atualizado_em DESC, p.id DESC', args)]
    return {'etapas': [{'id': e, 'rotulo': t, 'quantidade': len(it := [o for o in ops if o['etapa'] == e]), 'valor': round(sum(o['valor'] for o in it), 2), 'itens': it} for e, t in ETAPAS]}


def resumo():
    con = conexao()
    hj = hoje().isoformat()
    n = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    abertas = "etapa NOT IN ('venda_confirmada', 'oportunidade_perdida')"
    return {'classes': listar_clientes()['contagem'],
            'oportunidades_abertas': n(f'SELECT COUNT(*) FROM crm_oportunidades WHERE {abertas}'),
            'valor_em_aberto': n(f'SELECT COALESCE(SUM(valor_centavos), 0) FROM crm_oportunidades WHERE {abertas}') / 100,
            'paradas': n(f"SELECT COUNT(*) FROM crm_oportunidades WHERE {abertas} AND date(atualizado_em) <= date('now', '-{PARADA_DIAS} days')"),
            'vendas_mes': n("SELECT COUNT(*) FROM crm_oportunidades WHERE etapa = 'venda_confirmada' AND strftime('%Y-%m', fechado_em) = strftime('%Y-%m', 'now')"),
            'lembretes_atrasados': n('SELECT COUNT(*) FROM crm_lembretes WHERE feito = 0 AND vencimento < ?', hj),
            'lembretes_hoje': n('SELECT COUNT(*) FROM crm_lembretes WHERE feito = 0 AND vencimento = ?', hj)}


def _campos_op(v, dados):
    titulo = v.texto('titulo', 3, 120)
    valor = dados.get('valor', 0)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not 0 <= valor <= 1_000_000:
        v.erro('valor', 'Informe um valor em reais entre 0 e 1.000.000.')
    origem = v.escolha('origem', ORIGENS)
    slug, destino = dados.get('destino'), None
    if slug:
        d = conexao().execute('SELECT id FROM destinos WHERE slug = ?', (slug,)).fetchone()
        if not d:
            v.erro('destino', 'Destino não encontrado.')
        destino = d and d['id']
    return titulo, round(valor * 100) if isinstance(valor, (int, float)) and not isinstance(valor, bool) else 0, origem, destino


def _op(oid):
    r = conexao().execute(_OPS + ' WHERE p.id = ?', (oid,)).fetchone()
    if not r:
        raise NaoEncontrado('Oportunidade não encontrada.')
    return _oportunidade(r)


def criar_oportunidade(autor, dados):
    dados = {'origem': 'outro', 'valor': 0, **(dados if isinstance(dados, dict) else {})}
    v = Validador(dados)
    cid = dados.get('cliente_id')
    if not isinstance(cid, int) or not conexao().execute('SELECT 1 FROM clientes WHERE id = ?', (cid,)).fetchone():
        v.erro('cliente_id', 'Escolha um cliente cadastrado.')
    titulo, valor, origem, destino = _campos_op(v, dados)
    etapa = dados.get('etapa', 'novo_contato')
    if etapa not in ORDEM or etapa == 'oportunidade_perdida':
        v.erro('etapa', 'Escolha uma etapa do funil.')
    resp = _responsavel(v, 'responsavel_id', autor['id'])
    v.concluir()
    with transacao() as con:
        oid = _criar(con, cid, titulo, etapa, valor, origem, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), destino, responsavel=resp)
    return _op(oid)


def atualizar_oportunidade(autor, oid, dados):
    atual = _op(oid)
    dados = dados if isinstance(dados, dict) else {}
    v = Validador({'titulo': atual['titulo'], 'valor': atual['valor'], 'origem': atual['origem'], 'destino': None, **dados})
    if 'destino' not in dados:
        v.dados['destino'] = conexao().execute('SELECT slug FROM destinos WHERE id = ?', (atual['destino_id'],)).fetchone()['slug'] if atual['destino_id'] else None
    titulo, valor, origem, destino = _campos_op(v, v.dados)
    etapa = dados.get('etapa', atual['etapa'])
    if etapa not in ORDEM:
        v.erro('etapa', 'Escolha uma etapa do funil.')
    motivo = v.texto('motivo_perda', 3, 160, obrigatorio=False) if 'motivo_perda' in dados else atual['motivo_perda']
    if etapa == 'oportunidade_perdida' and etapa != atual['etapa'] and not motivo:
        v.erro('motivo_perda', 'Informe o motivo da perda.')
    resp = _responsavel(v, 'responsavel_id', atual['responsavel_id']) if 'responsavel_id' in dados else atual['responsavel_id']
    v.concluir()
    with transacao() as con:
        con.execute("UPDATE crm_oportunidades SET titulo = ?, valor_centavos = ?, origem = ?, destino_id = ?, responsavel_id = ?, atualizado_em = datetime('now') WHERE id = ?",
                    (titulo, valor, origem, destino, resp, oid))
        if etapa != atual['etapa']:
            _mover(con, oid, etapa, autor['id'], motivo)
            _escrever_no_pedido(con, oid, etapa)
        elif etapa == 'oportunidade_perdida' and motivo != atual['motivo_perda']:
            con.execute('UPDATE crm_oportunidades SET motivo_perda = ? WHERE id = ?', (motivo, oid))
    return _op(oid)


def _escrever_no_pedido(con, oid, etapa):
    """Mover a oportunidade também atualiza o pedido de orçamento ligado a ela, sem nunca voltar um pedido já fechado."""
    o = con.execute('SELECT o.id, o.status FROM orcamentos o JOIN crm_oportunidades p ON p.orcamento_id = o.id WHERE p.id = ?', (oid,)).fetchone()
    novo = {'atendimento_iniciado': ('em_contato', ('novo',)), 'orcamento_enviado': ('orcado', ('novo', 'em_contato')), 'oportunidade_perdida': ('perdido', ('novo', 'em_contato', 'orcado'))}.get(etapa)
    if o and novo and o['status'] in novo[1]:
        con.execute("UPDATE orcamentos SET status = ?, atualizado_em = datetime('now') WHERE id = ?", (novo[0], o['id']))


def excluir_oportunidade(oid):
    with transacao() as con:
        if con.execute('DELETE FROM crm_oportunidades WHERE id = ?', (oid,)).rowcount == 0:
            raise NaoEncontrado('Oportunidade não encontrada.')


def responsaveis():
    return [dict(r) for r in conexao().execute("SELECT id, nome FROM usuarios WHERE papel != 'cliente' AND ativo = 1 ORDER BY nome")]


# ---------------------------------------------------------------- relatórios de conversão
def conversao(de=None, ate=None, origem=None, responsavel=None):
    """Conversão das oportunidades CRIADAS no período. Uma oportunidade conta em cada etapa que alcançou (e nas anteriores)."""
    for campo, valor in (('de', de), ('ate', ate)):
        if valor and data_iso(valor) is None:
            raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
    onde, args = _filtros(origem, responsavel, None)
    if de:
        onde += ' AND date(p.criado_em) >= ?'; args.append(de)
    if ate:
        onde += ' AND date(p.criado_em) <= ?'; args.append(ate)
    con = conexao()
    ops = [_oportunidade(r) for r in con.execute(f'{_OPS} WHERE 1 = 1{onde} ORDER BY p.id DESC', args)]
    maximo = {}
    ids = {o['id'] for o in ops}
    for h in con.execute('SELECT oportunidade_id, para_etapa FROM crm_historico'):
        if h['oportunidade_id'] in ids and h['para_etapa'] != 'oportunidade_perdida':
            maximo[h['oportunidade_id']] = max(maximo.get(h['oportunidade_id'], 0), ORDEM[h['para_etapa']])
    total = len(ops)
    caminho = [e for e, _ in ETAPAS if e != 'oportunidade_perdida']
    etapas, anterior = [], total
    for e in caminho:
        alcancou = sum(1 for o in ops if maximo.get(o['id'], 0) >= ORDEM[e])
        etapas.append({'id': e, 'rotulo': dict(ETAPAS)[e], 'alcancaram': alcancou, 'sobre_anterior': round(100 * alcancou / anterior, 1) if anterior else 0.0, 'sobre_total': round(100 * alcancou / total, 1) if total else 0.0})
        anterior = alcancou
    ganhas = [o for o in ops if o['etapa'] == 'venda_confirmada']
    perdidas = [o for o in ops if o['etapa'] == 'oportunidade_perdida']
    dias = [(data_iso(o['fechado_em'][:10]) - data_iso(o['criado_em'][:10])).days for o in ganhas if o['fechado_em']]

    def agrupar(chave):
        g = {}
        for o in ops:
            k = o[chave] or 'Sem informação'
            x = g.setdefault(k, {'nome': k, 'oportunidades': 0, 'vendas': 0, 'perdidas': 0, 'valor_ganho': 0.0})
            x['oportunidades'] += 1
            x['vendas'] += o['etapa'] == 'venda_confirmada'
            x['perdidas'] += o['etapa'] == 'oportunidade_perdida'
            x['valor_ganho'] += o['valor'] if o['etapa'] == 'venda_confirmada' else 0
        return sorted(({**x, 'taxa': round(100 * x['vendas'] / x['oportunidades'], 1), 'valor_ganho': round(x['valor_ganho'], 2)} for x in g.values()), key=lambda x: (-x['oportunidades'], x['nome']))
    motivos = {}
    for o in perdidas:
        motivos[o['motivo_perda'] or 'Sem motivo'] = motivos.get(o['motivo_perda'] or 'Sem motivo', 0) + 1
    meses, mensal = [], {}
    ano, mes = hoje().year, hoje().month
    for _ in range(12):
        meses.append(f'{ano:04d}-{mes:02d}')
        ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    meses.reverse()
    for o in ops:
        m = mensal.setdefault(o['criado_em'][:7], {'criadas': 0, 'vendas': 0})
        m['criadas'] += 1
        m['vendas'] += o['etapa'] == 'venda_confirmada'
    ganho = round(sum(o['valor'] for o in ganhas), 2)
    return {'aviso': 'Dados fictícios de demonstração.', 'total': total, 'vendas': len(ganhas), 'perdidas': len(perdidas), 'abertas': total - len(ganhas) - len(perdidas),
            'taxa_conversao': round(100 * len(ganhas) / total, 1) if total else 0.0, 'valor_ganho': ganho, 'ticket_medio': round(ganho / len(ganhas), 2) if ganhas else 0.0,
            'dias_ate_fechar': round(sum(dias) / len(dias), 1) if dias else None, 'etapas': etapas, 'por_origem': agrupar('origem'), 'por_responsavel': agrupar('responsavel'),
            'por_destino': agrupar('destino')[:6], 'motivos_perda': [{'nome': k, 'quantidade': v} for k, v in sorted(motivos.items(), key=lambda x: -x[1])],
            'meses': meses, 'mensal': {'criadas': [mensal.get(m, {}).get('criadas', 0) for m in meses], 'vendas': [mensal.get(m, {}).get('vendas', 0) for m in meses]},
            'linhas': [[o['id'], o['criado_em'][:10], o['cliente'], o['titulo'], dict(ETAPAS)[o['etapa']], o['origem'], o['responsavel'] or '', o['valor'], (o['fechado_em'] or '')[:10]] for o in ops]}
