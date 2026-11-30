"""Área do cliente: perfil, painel (viagens, vouchers, comprovantes, documentos), Meu roteiro, orçamentos e solicitações de atendimento.
Toda consulta parte do `usuario['id']` da sessão: o cliente nunca informa de quem são os registros que quer ver."""
import json
import re
import sqlite3
from datetime import timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoAutenticado, NaoEncontrado
from ..validators import Validador, data_iso, hoje
from . import crm_service, orcamento_service, reserva_service

ASSUNTOS = ('duvida', 'alteracao', 'cancelamento', 'pagamento', 'outro')
AVISO_DEMO = 'Documento demonstrativo, sem valor fiscal ou comercial.'


def _cliente(con, usuario):
    c = con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (usuario['id'],)).fetchone()
    if not c:
        raise NaoEncontrado('Cadastro de cliente não encontrado.')
    return c['id']


# ---- perfil ----
def perfil(usuario):
    r = conexao().execute('''SELECT u.nome, u.email, u.criado_em, c.telefone, c.cidade, c.data_nascimento, c.endereco, c.emergencia_nome, c.emergencia_telefone
                             FROM usuarios u JOIN clientes c ON c.usuario_id = u.id WHERE u.id = ?''', (usuario['id'],)).fetchone()
    if not r:
        raise NaoEncontrado('Cadastro de cliente não encontrado.')
    return dict(r)


def atualizar_perfil(usuario, dados, exigir_senha=True):
    """Edição parcial: o que não é enviado continua como está. Trocar o e-mail exige a senha atual."""
    atual = perfil(usuario)
    campos = ('nome', 'email', 'telefone', 'cidade', 'data_nascimento', 'endereco', 'emergencia_nome', 'emergencia_telefone')
    enviado = {k: v for k, v in (dados if isinstance(dados, dict) else {}).items() if k in campos}
    if not enviado:
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie algum campo do perfil.'})
    v = Validador({**atual, **enviado})
    novo = {'nome': v.texto('nome', 2, 100), 'email': v.email(), 'telefone': v.telefone(), 'cidade': v.texto('cidade', 2, 80, obrigatorio=False),
            'endereco': v.texto('endereco', 5, 160, obrigatorio=False), 'emergencia_nome': v.texto('emergencia_nome', 2, 100, obrigatorio=False)}
    nasc = v.dados.get('data_nascimento')
    if nasc not in (None, ''):
        d = data_iso(nasc)
        if not d or not hoje().replace(year=hoje().year - 120) < d < hoje():
            v.erro('data_nascimento', 'Use uma data de nascimento válida (AAAA-MM-DD).')
    novo['data_nascimento'] = nasc or None
    novo['emergencia_telefone'] = v.telefone('emergencia_telefone') if v.dados.get('emergencia_telefone') not in (None, '') else None
    v.concluir()
    trocou_email = novo['email'] != atual['email']
    if trocou_email and exigir_senha:  # o admin edita o cadastro sem a senha do cliente
        senha = (dados or {}).get('senha_atual')
        linha = conexao().execute('SELECT senha_hash FROM usuarios WHERE id = ?', (usuario['id'],)).fetchone()
        if not isinstance(senha, str) or not check_password_hash(linha['senha_hash'], senha):
            raise ErroValidacao('Confirme a senha atual.', {'senha_atual': 'Para trocar o e-mail, informe a sua senha atual.'})
    with transacao() as con:
        try:
            con.execute('UPDATE usuarios SET nome = ?, email = ? WHERE id = ?', (novo['nome'], novo['email'], usuario['id']))
        except sqlite3.IntegrityError:
            raise Conflito('Já existe uma conta com este e-mail.', {'email': 'E-mail já cadastrado.'})
        con.execute('''UPDATE clientes SET telefone = ?, cidade = ?, data_nascimento = ?, endereco = ?, emergencia_nome = ?, emergencia_telefone = ?
                       WHERE usuario_id = ?''', (novo['telefone'], novo['cidade'], novo['data_nascimento'], novo['endereco'], novo['emergencia_nome'], novo['emergencia_telefone'], usuario['id']))
    return perfil(usuario)


def alterar_senha(usuario, dados):
    v = Validador(dados)
    atual, nova = dados.get('atual'), v.senha('nova')
    v.concluir()
    linha = conexao().execute('SELECT senha_hash FROM usuarios WHERE id = ?', (usuario['id'],)).fetchone()
    if not isinstance(atual, str) or not check_password_hash(linha['senha_hash'], atual):
        raise ErroValidacao('Senha atual incorreta.', {'atual': 'Senha atual incorreta.'})
    with transacao() as con:
        con.execute('UPDATE usuarios SET senha_hash = ? WHERE id = ?', (generate_password_hash(nova), usuario['id']))


# ---- viagens, vouchers, comprovantes, documentos ----
def _viagens(con, usuario):
    linhas = con.execute('''SELECT r.id AS reserva_id, r.status, r.pessoas, i.id AS item_id, p.slug AS pacote, p.nome, p.dias, p.noites, p.transporte, p.hospedagem, p.condicoes, p.nao_inclui,
                                   d.slug AS destino_slug, d.nome AS destino, d.fotos, COALESCE(s.data, i.data_desejada) AS data
                            FROM reservas r JOIN clientes c ON c.id = r.cliente_id JOIN reserva_itens i ON i.reserva_id = r.id
                            JOIN pacotes p ON p.id = i.pacote_id JOIN destinos d ON d.id = p.destino_id LEFT JOIN saidas s ON s.id = i.saida_id
                            WHERE c.usuario_id = ? ORDER BY COALESCE(s.data, i.data_desejada, '9999') , r.id''', (usuario['id'],)).fetchall()
    viagens = []
    for l in linhas:
        v = dict(l)
        v['nao_inclui'] = json.loads(v['nao_inclui'])
        v['capa'] = f"images/destinos/{v['destino_slug']}/capa.jpg" if v.pop('fotos') else None
        v['retorno'] = (data_iso(v['data']) + timedelta(days=v['dias'] - 1)).isoformat() if v['data'] else None
        v['voucher'] = f"VT{v['reserva_id']:05d}-{v['item_id']:03d}" if v['status'] in ('confirmada', 'concluida') else None
        passada = bool(v['data']) and v['data'] < hoje().isoformat()
        v['grupo'] = 'historico' if v['status'] == 'concluida' or v['status'] == 'confirmada' and passada else 'proximas' if v['status'] in ('pendente', 'confirmada') else None
        viagens.append(v)
    return viagens


def _texto_voucher(v, titular):
    return '\n'.join([f"VOUCHER DEMONSTRATIVO {v['voucher']}", AVISO_DEMO, '', f'Titular: {titular}', f"Pacote: {v['nome']} ({v['destino']})",
                      f"Saída: {v['data'] or 'a combinar'}" + (f" · Retorno: {v['retorno']}" if v['retorno'] else ''), f"Passageiros: {v['pessoas']}",
                      f"Hospedagem: {v['hospedagem'] or 'conforme o pacote'}", f"Reserva nº {v['reserva_id']}"])


def _comprovantes(con, usuario):
    linhas = con.execute('''SELECT g.id, g.reserva_id, g.metodo, g.valor_centavos, g.codigo_transacao, g.cartao_final, g.criado_em, u.nome AS titular
                            FROM pagamentos g JOIN reservas r ON r.id = g.reserva_id JOIN clientes c ON c.id = r.cliente_id JOIN usuarios u ON u.id = c.usuario_id
                            WHERE c.usuario_id = ? AND g.status IN ('aprovado', 'estornado') ORDER BY g.id DESC''', (usuario['id'],)).fetchall()
    saida = []
    for g in linhas:
        c = dict(g)
        c['numero'] = f"CP-{c['id']:05d}"
        c['valor'] = c.pop('valor_centavos') / 100
        c['texto'] = '\n'.join([f"COMPROVANTE DEMONSTRATIVO {c['numero']}", AVISO_DEMO, '', f"Pagador: {c['titular']}", f"Reserva nº {c['reserva_id']}",
                                f"Forma de pagamento: {c['metodo']}" + (f" (cartão final {c['cartao_final']})" if c['cartao_final'] else ''),
                                f"Valor: R$ {c['valor']:.2f}".replace('.', ','), f"Código da transação: {c['codigo_transacao']}", f"Data: {c['criado_em']}"])
        saida.append(c)
    return saida


def _documentos(con, usuario, viagens):
    docs = [{'id': f"cond-{v['reserva_id']}-{v['item_id']}", 'reserva_id': v['reserva_id'], 'titulo': f"Condições do pacote {v['nome']}", 'tipo': 'condicoes',
             'conteudo': '\n'.join([f"CONDIÇÕES DO PACOTE: {v['nome']}", AVISO_DEMO, '', v['condicoes'] or 'Conforme o pacote.', '', 'Não incluso: ' + (', '.join(v['nao_inclui']) or 'consulte a equipe.')])}
            for v in viagens if v['grupo']]
    docs += [dict(d) | {'tipo': 'equipe'} for d in con.execute(
        '''SELECT o.id, o.reserva_id, o.titulo, o.conteudo, o.criado_em FROM documentos o JOIN reservas r ON r.id = o.reserva_id JOIN clientes c ON c.id = r.cliente_id
           WHERE c.usuario_id = ? ORDER BY o.id DESC''', (usuario['id'],))]
    return docs


def _orcamentos(con, usuario):
    cid = _cliente(con, usuario)
    return [orcamento_service._saida(r) for r in con.execute(
        f'SELECT {orcamento_service._CAMPOS} FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id WHERE o.cliente_id = ? ORDER BY o.id DESC', (cid,))]


def solicitacoes(usuario):
    return [dict(r) for r in conexao().execute(
        '''SELECT s.id, s.reserva_id, s.assunto, s.mensagem, s.status, s.resposta, s.criado_em, s.atualizado_em FROM solicitacoes s
           JOIN clientes c ON c.id = s.cliente_id WHERE c.usuario_id = ? ORDER BY s.id DESC''', (usuario['id'],))]


def painel(usuario):
    con = conexao()
    p = perfil(usuario)
    viagens = _viagens(con, usuario)
    for v in viagens:
        if v['voucher']:
            v['voucher_texto'] = _texto_voucher(v, p['nome'])
    reservas = reserva_service.listar(usuario)
    pagamentos = []
    for r in reservas:
        for g in con.execute('SELECT * FROM pagamentos WHERE reserva_id = ? ORDER BY id', (r['id'],)):
            pagamentos.append(dict(g) | {'valor': g['valor_centavos'] / 100})
    orc = _orcamentos(con, usuario)
    sol = solicitacoes(usuario)
    from . import planejador_service  # import tardio: o planejador também usa este módulo
    return {'roteiros': planejador_service.listar(usuario), 'perfil': p, 'viagens': viagens, 'reservas': reservas, 'orcamentos': orc, 'pagamentos': pagamentos, 'comprovantes': _comprovantes(con, usuario),
            'documentos': _documentos(con, usuario, viagens), 'solicitacoes': sol, 'aviso': AVISO_DEMO,
            'resumo': {'proximas': sum(v['grupo'] == 'proximas' for v in viagens), 'historico': sum(v['grupo'] == 'historico' for v in viagens),
                       'reservas': len(reservas), 'orcamentos': len(orc), 'solicitacoes_abertas': sum(s['status'] != 'resolvida' for s in sol)}}


# ---- Meu roteiro ----
def roteiro(usuario, reserva_id, pacote):
    viagem = next((v for v in _viagens(conexao(), usuario) if v['reserva_id'] == reserva_id and v['pacote'] == pacote), None)
    if not viagem:
        raise NaoEncontrado('Viagem não encontrada.')  # também quando a reserva é de outro cliente
    itens = [dict(i) for i in conexao().execute(
        '''SELECT i.id, i.dia, i.horario, i.tipo, i.titulo, i.local, i.endereco, i.descricao FROM roteiro_itens i JOIN pacotes p ON p.id = i.pacote_id
           WHERE p.slug = ? ORDER BY i.dia, i.horario, i.id''', (pacote,))]
    inicio = data_iso(viagem['data']) if viagem['data'] else None
    dias = {}
    for i in itens:
        if i['dia']:
            dias.setdefault(i['dia'], {'dia': i['dia'], 'data': (inicio + timedelta(days=i['dia'] - 1)).isoformat() if inicio else None, 'itens': []})['itens'].append(i)
    return {'viagem': {k: viagem[k] for k in ('reserva_id', 'pacote', 'nome', 'destino', 'destino_slug', 'capa', 'data', 'retorno', 'dias', 'noites', 'pessoas', 'status', 'transporte', 'hospedagem')},
            'programacao': list(dias.values()), 'informacoes': [i for i in itens if i['dia'] == 0],
            'pontos_turisticos': [i for i in itens if i['tipo'] == 'ponto'], 'passeios': [i for i in itens if i['tipo'] == 'passeio'], 'aviso': 'Programação demonstrativa; horários e endereços são fictícios.'}


# ---- orçamentos e solicitações ----
def vincular_orcamento(usuario, dados):
    """Traz para a conta um pedido feito antes do login: exige o número E o telefone do pedido, como a consulta pública."""
    orcamento_service._limitar('consulta')
    numero, tel = dados.get('numero'), re.sub(r'\D', '', str(dados.get('telefone') or ''))
    with transacao() as con:
        cid = _cliente(con, usuario)
        o = con.execute('SELECT id, cliente_id FROM orcamentos WHERE id = ? AND telefone = ?', (numero if str(numero).isdigit() else -1, tel)).fetchone()
        if not o or o['cliente_id'] not in (None, cid):
            raise NaoEncontrado('Não achamos um pedido com esse número e telefone.')
        con.execute('UPDATE orcamentos SET cliente_id = ? WHERE id = ?', (cid, o['id']))
        crm_service.registrar_orcamento(con, o['id'])
    return {'id': o['id']}


def criar_solicitacao(usuario, dados):
    v = Validador(dados)
    assunto, mensagem = v.escolha('assunto', ASSUNTOS), v.texto('mensagem', 10, 500)
    v.concluir()
    orcamento_service._limitar('solicitar')
    with transacao() as con:
        cid = _cliente(con, usuario)
        rid = dados.get('reserva')
        if rid not in (None, ''):
            if not str(rid).isdigit() or not con.execute('SELECT 1 FROM reservas WHERE id = ? AND cliente_id = ?', (int(rid), cid)).fetchone():
                raise ErroValidacao('Reserva inválida.', {'reserva': 'Escolha uma das suas reservas.'})
            rid = int(rid)
        else:
            rid = None
        sid = con.execute('INSERT INTO solicitacoes (cliente_id, reserva_id, assunto, mensagem) VALUES (?,?,?,?)', (cid, rid, assunto, mensagem)).lastrowid
    return next(s for s in solicitacoes(usuario) if s['id'] == sid)


# ---- equipe ----
def listar_solicitacoes(status=None):
    if status and status not in ('aberta', 'em_andamento', 'resolvida'):
        raise ErroValidacao('Status inválido.', {'status': 'Use aberta, em_andamento ou resolvida.'})
    sql = '''SELECT s.id, s.reserva_id, s.assunto, s.mensagem, s.status, s.resposta, s.criado_em, s.atualizado_em, u.nome AS cliente, c.telefone
             FROM solicitacoes s JOIN clientes c ON c.id = s.cliente_id JOIN usuarios u ON u.id = c.usuario_id'''
    return [dict(r) for r in conexao().execute(sql + (' WHERE s.status = ?' if status else '') + ' ORDER BY s.status = \'resolvida\', s.id DESC', (status,) if status else ())]


def responder_solicitacao(sid, dados):
    v = Validador(dados)
    status = v.escolha('status', ('aberta', 'em_andamento', 'resolvida'))
    resposta = v.texto('resposta', 2, 500, obrigatorio=False)
    v.concluir()
    with transacao() as con:
        if con.execute("UPDATE solicitacoes SET status = ?, resposta = COALESCE(?, resposta), atualizado_em = datetime('now') WHERE id = ?", (status, resposta, sid)).rowcount == 0:
            raise NaoEncontrado('Solicitação não encontrada.')
    return next(s for s in listar_solicitacoes() if s['id'] == sid)
