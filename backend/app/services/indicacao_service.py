"""Programa de indicação (DEMONSTRATIVO). Cada cliente tem um código; quem se cadastra com ele vira 'indicado'.
A bonificação só nasce quando o indicado paga uma reserva própria, feita DEPOIS da indicação (ver `sincronizar`): cadastro sozinho não rende nada.
Regras editáveis pelo administrador. Benefícios são só registrados: este demonstrativo não os desconta em compras."""
import secrets
from datetime import timedelta
from datetime import datetime

from ..db import conexao, transacao
from ..errors import ErroValidacao, NaoEncontrado
from ..validators import Validador, hoje

ALFABETO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'  # sem 0/O/1/I/L, que se confundem
STATUS_BENEFICIO = ('pendente', 'liberado', 'utilizado', 'cancelado', 'expirado')


def _agora():
    return datetime.now().isoformat(timespec='seconds')


def _cliente(con, usuario):
    c = con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (usuario['id'],)).fetchone()
    if not c:
        raise NaoEncontrado('Cadastro de cliente não encontrado.')
    return c['id']


def regras(con=None):
    r = dict((con or conexao()).execute('SELECT * FROM indicacao_regras WHERE id = 1').fetchone())
    return {'ativo': bool(r['ativo']), 'tipo': r['tipo'], 'aprovacao_manual': bool(r['aprovacao_manual']), 'limite_por_indicador': r['limite_por_indicador'], 'validade_dias': r['validade_dias'],
            'valor_indicador': r['valor_indicador'] if r['tipo'] == 'percentual' else r['valor_indicador'] / 100,
            'teto': r['teto_centavos'] / 100 if r['teto_centavos'] else None, 'valor_indicado': r['valor_indicado_centavos'] / 100, 'minimo': r['minimo_centavos'] / 100}


def atualizar_regras(dados):
    v = Validador(dados)
    tipo = v.escolha('tipo', ('fixo', 'percentual'))
    num = lambda c, mx: (v.dados.get(c) if isinstance(v.dados.get(c), (int, float)) and not isinstance(v.dados.get(c), bool) and 0 <= v.dados.get(c) <= mx else v.erro(c, f'Informe um número entre 0 e {mx}.'))  # noqa: E731
    ind = num('valor_indicador', 100 if tipo == 'percentual' else 5000)
    indicado, minimo, teto = num('valor_indicado', 5000), num('minimo', 100000), num('teto', 5000) if dados.get('teto') not in (None, '') else None
    limite, dias = v.inteiro('limite_por_indicador', 1, 100), v.inteiro('validade_dias', 1, 730)
    ativo, manual = dados.get('ativo'), dados.get('aprovacao_manual')
    for c, x in (('ativo', ativo), ('aprovacao_manual', manual)):
        if not isinstance(x, bool):
            v.erro(c, 'Informe verdadeiro ou falso.')
    if tipo == 'fixo' and ind is not None and ind <= 0 and indicado == 0:
        v.erro('valor_indicador', 'Defina algum valor de bônus.')
    v.concluir()
    with transacao() as con:
        con.execute('''UPDATE indicacao_regras SET ativo=?, tipo=?, valor_indicador=?, teto_centavos=?, valor_indicado_centavos=?, minimo_centavos=?, limite_por_indicador=?,
                       validade_dias=?, aprovacao_manual=?, atualizado_em=? WHERE id = 1''',
                    (int(ativo), tipo, round(ind) if tipo == 'percentual' else round(ind * 100), round(teto * 100) if teto else None, round(indicado * 100), round(minimo * 100), limite, dias, int(manual), _agora()))
    return regras()


# ---- código ----
def codigo_do(con, cid):
    atual = con.execute('SELECT codigo_indicacao FROM clientes WHERE id = ?', (cid,)).fetchone()[0]
    while not atual:
        novo = 'VAL-' + ''.join(secrets.choice(ALFABETO) for _ in range(6))
        if not con.execute('SELECT 1 FROM clientes WHERE codigo_indicacao = ?', (novo,)).fetchone():
            con.execute('UPDATE clientes SET codigo_indicacao = ? WHERE id = ?', (novo, cid))
            atual = novo
    return atual


def validar_codigo(codigo):
    """Público: diz se o código existe sem revelar nada além do primeiro nome de quem indica."""
    con, r = conexao(), regras()
    c = con.execute('SELECT u.nome FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE c.codigo_indicacao = ?', ((codigo or '').strip().upper(),)).fetchone()
    if not (c and r['ativo']):
        return {'valido': False}
    return {'valido': True, 'indicador': c['nome'].split()[0], 'beneficio': r['valor_indicado']}


def registrar(con, indicado_id, codigo, telefone):
    """Chamado dentro da transação do cadastro. Código inexistente barra o cadastro; suspeita de fraude registra a indicação como 'recusada' (sem benefício)."""
    codigo = codigo.strip().upper()
    ind = con.execute('SELECT id, telefone FROM clientes WHERE codigo_indicacao = ?', (codigo,)).fetchone()
    if not ind or not con.execute('SELECT ativo FROM indicacao_regras WHERE id = 1').fetchone()[0]:
        raise ErroValidacao('Código de indicação inválido.', {'codigo_indicacao': 'Código inválido ou programa desativado.'})
    motivo = None
    if ind['telefone'] and ind['telefone'] == telefone:
        motivo = 'Mesmo telefone de quem indicou.'
    elif con.execute("SELECT COUNT(*) FROM indicacoes WHERE indicador_id = ? AND status <> 'recusada'", (ind['id'],)).fetchone()[0] >= regras(con)['limite_por_indicador']:
        motivo = 'Limite de indicações do indicador atingido.'
    con.execute('INSERT INTO indicacoes (indicador_id, indicado_id, codigo, status, motivo, criado_em) VALUES (?,?,?,?,?,?)',
                (ind['id'], indicado_id, codigo, 'recusada' if motivo else 'cadastrada', motivo, _agora()))


# ---- conversão ----
def sincronizar(con):
    """Confere as indicações com as reservas reais: converte, cancela benefício de venda desfeita e expira o vencido. Idempotente; roda ao abrir as telas."""
    r = con.execute('SELECT * FROM indicacao_regras WHERE id = 1').fetchone()
    for i in con.execute("SELECT * FROM indicacoes WHERE status = 'cadastrada'").fetchall():
        v = con.execute('''SELECT r.id, r.valor_total_centavos FROM reservas r WHERE r.cliente_id = ? AND r.status IN ('confirmada', 'concluida') AND r.criado_em >= ?
                           AND EXISTS (SELECT 1 FROM pagamentos p WHERE p.reserva_id = r.id AND p.status = 'aprovado') AND r.valor_total_centavos >= ?
                           ORDER BY r.id LIMIT 1''', (i['indicado_id'], i['criado_em'].replace('T', ' '), r['minimo_centavos'])).fetchone()
        if not (v and r['ativo']):
            continue
        agora = _agora()
        con.execute("UPDATE indicacoes SET status='convertida', reserva_id=?, venda_centavos=?, convertida_em=? WHERE id=?", (v['id'], v['valor_total_centavos'], agora, i['id']))
        bonus = v['valor_total_centavos'] * r['valor_indicador'] // 100 if r['tipo'] == 'percentual' else r['valor_indicador']
        if r['teto_centavos']:
            bonus = min(bonus, r['teto_centavos'])
        st, lib = ('pendente', None) if r['aprovacao_manual'] else ('liberado', agora)
        validade = (hoje() + timedelta(days=r['validade_dias'])).isoformat()
        for papel, cid, valor in (('indicador', i['indicador_id'], bonus), ('indicado', i['indicado_id'], r['valor_indicado_centavos'])):
            if valor > 0:
                con.execute('INSERT OR IGNORE INTO beneficios (indicacao_id, cliente_id, papel, valor_centavos, status, criado_em, liberado_em, validade) VALUES (?,?,?,?,?,?,?,?)',
                            (i['id'], cid, papel, valor, st, agora, lib, validade))
    # venda desfeita (reserva cancelada ou pagamento estornado): benefício ainda não usado é cancelado
    for i in con.execute("SELECT i.id FROM indicacoes i JOIN reservas rs ON rs.id = i.reserva_id WHERE i.status = 'convertida' AND (rs.status = 'cancelada' OR NOT EXISTS (SELECT 1 FROM pagamentos p WHERE p.reserva_id = rs.id AND p.status = 'aprovado'))").fetchall():
        con.execute("UPDATE indicacoes SET status='cancelada', motivo='Venda cancelada ou estornada.' WHERE id = ?", (i['id'],))
        con.execute("UPDATE beneficios SET status='cancelado', observacao='Venda cancelada ou estornada.' WHERE indicacao_id = ? AND status IN ('pendente','liberado')", (i['id'],))
    con.execute("UPDATE beneficios SET status='expirado' WHERE status = 'liberado' AND validade < ?", (hoje().isoformat(),))
    con.commit()


def _benef(b):
    return {'id': b['id'], 'papel': b['papel'], 'valor': b['valor_centavos'] / 100, 'status': b['status'], 'validade': b['validade'], 'criado_em': b['criado_em'][:10], 'observacao': b['observacao']}


# ---- cliente ----
def minha(usuario):
    with transacao() as con:
        cid = _cliente(con, usuario)
        codigo = codigo_do(con, cid)
    con = conexao()
    sincronizar(con)
    ins = con.execute('''SELECT i.*, u.nome FROM indicacoes i JOIN clientes c ON c.id = i.indicado_id JOIN usuarios u ON u.id = c.usuario_id WHERE i.indicador_id = ? ORDER BY i.id DESC''', (cid,)).fetchall()
    bs = con.execute('''SELECT b.*, i.status AS ind_status FROM beneficios b JOIN indicacoes i ON i.id = b.indicacao_id WHERE b.cliente_id = ? ORDER BY b.id DESC''', (cid,)).fetchall()
    soma = lambda st: sum(b['valor_centavos'] for b in bs if b['status'] in st) / 100  # noqa: E731
    origem = con.execute('SELECT u.nome FROM indicacoes i JOIN clientes c ON c.id = i.indicador_id JOIN usuarios u ON u.id = c.usuario_id WHERE i.indicado_id = ?', (cid,)).fetchone()
    return {'codigo': codigo, 'regras': regras(con), 'indicado_por': origem['nome'].split()[0] if origem else None,
            'resumo': {'indicados': len(ins), 'convertidas': sum(1 for i in ins if i['status'] == 'convertida'), 'disponivel': soma(('liberado',)), 'pendente': soma(('pendente',)), 'utilizado': soma(('utilizado',))},
            'indicados': [{'nome': i['nome'].split()[0], 'status': i['status'], 'data': i['criado_em'][:10]} for i in ins],  # só o primeiro nome do indicado
            'beneficios': [_benef(b) for b in bs]}


# ---- administração ----
def painel(status=None):
    con = conexao()
    sincronizar(con)
    sql = '''SELECT i.*, ui.nome AS indicador, ud.nome AS indicado, ud.email AS indicado_email FROM indicacoes i
             JOIN clientes ci ON ci.id = i.indicador_id JOIN usuarios ui ON ui.id = ci.usuario_id
             JOIN clientes cd ON cd.id = i.indicado_id JOIN usuarios ud ON ud.id = cd.usuario_id'''
    args = [status] if status in ('cadastrada', 'convertida', 'cancelada', 'recusada') else []
    itens = con.execute(sql + (' WHERE i.status = ?' if args else '') + ' ORDER BY i.id DESC LIMIT 300', args).fetchall()
    bens = con.execute('''SELECT b.*, u.nome AS cliente FROM beneficios b JOIN clientes c ON c.id = b.cliente_id JOIN usuarios u ON u.id = c.usuario_id ORDER BY b.id DESC LIMIT 300''').fetchall()
    tot = con.execute("SELECT COUNT(*) n, SUM(status='convertida') c, SUM(CASE WHEN status='convertida' THEN venda_centavos END) v FROM indicacoes").fetchone()
    soma = lambda st: (con.execute(f"SELECT COALESCE(SUM(valor_centavos),0) FROM beneficios WHERE status IN ({','.join('?' * len(st))})", st).fetchone()[0]) / 100  # noqa: E731
    rank = con.execute('''SELECT u.nome, COUNT(*) AS indicados, SUM(i.status = 'convertida') AS convertidas FROM indicacoes i JOIN clientes c ON c.id = i.indicador_id JOIN usuarios u ON u.id = c.usuario_id
                          WHERE i.status <> 'recusada' GROUP BY c.id ORDER BY convertidas DESC, indicados DESC LIMIT 5''').fetchall()
    n = tot['n'] or 0
    return {'regras': regras(con),
            'kpis': {'indicacoes': n, 'convertidas': tot['c'] or 0, 'taxa': round(100 * (tot['c'] or 0) / n, 1) if n else 0, 'vendas': (tot['v'] or 0) / 100,
                     'a_aprovar': soma(('pendente',)), 'liberado': soma(('liberado',)), 'utilizado': soma(('utilizado',))},
            'ranking': [dict(r) | {'convertidas': r['convertidas'] or 0} for r in rank],
            'indicacoes': [{'id': i['id'], 'indicador': i['indicador'], 'indicado': i['indicado'], 'email': i['indicado_email'], 'codigo': i['codigo'], 'status': i['status'], 'motivo': i['motivo'],
                            'venda': i['venda_centavos'] / 100 if i['venda_centavos'] else None, 'data': i['criado_em'][:10]} for i in itens],
            'beneficios': [_benef(b) | {'cliente': b['cliente']} for b in bens]}


def alterar_beneficio(bid, dados):
    v = Validador(dados)
    novo = v.escolha('status', ('liberado', 'utilizado', 'cancelado'))
    v.concluir()
    permitido = {'liberado': ('pendente',), 'utilizado': ('liberado',), 'cancelado': ('pendente', 'liberado')}[novo]
    with transacao() as con:
        b = con.execute('SELECT status FROM beneficios WHERE id = ?', (bid,)).fetchone()
        if not b:
            raise NaoEncontrado('Benefício não encontrado.')
        if b['status'] not in permitido:
            raise ErroValidacao(f"Um benefício '{b['status']}' não pode virar '{novo}'.")
        agora = _agora()
        con.execute('UPDATE beneficios SET status = ?, liberado_em = COALESCE(liberado_em, CASE WHEN ? = \'liberado\' THEN ? END), utilizado_em = CASE WHEN ? = \'utilizado\' THEN ? END WHERE id = ?',
                    (novo, novo, agora, novo, agora, bid))
    return {'id': bid, 'status': novo}
