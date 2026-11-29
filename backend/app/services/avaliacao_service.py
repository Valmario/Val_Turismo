"""Avaliações de viagem (DEMONSTRATIVO). Só quem tem uma viagem CONCLUÍDA, do próprio cadastro, avalia; uma avaliação por viagem.
Nada aparece no site antes da moderação. Toda consulta parte do usuário da sessão."""
import re
from datetime import datetime

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado, SemPermissao
from ..validators import Validador

MAX_FOTOS, MAX_BYTES = 3, 700 * 1024
ASPECTOS = ('hospedagem', 'atendimento', 'passeios')
LINK = re.compile(r'https?://|www\.|\.com\b|@\w', re.I)
ASSINATURAS = {b'\xff\xd8\xff': 'image/jpeg', b'\x89PNG\r\n\x1a\n': 'image/png'}


def _agora():
    return datetime.now().isoformat(timespec='seconds')


def _cliente(con, usuario):
    c = con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (usuario['id'],)).fetchone()
    if not c:
        raise NaoEncontrado('Cadastro de cliente não encontrado.')
    return c['id']


def _tipo_imagem(b):
    for ass, tipo in ASSINATURAS.items():
        if b.startswith(ass):
            return tipo
    return 'image/webp' if b[:4] == b'RIFF' and b[8:12] == b'WEBP' else None


def _fotos(con, ids):
    out = {}
    for r in con.execute(f'SELECT id, avaliacao_id FROM avaliacao_fotos WHERE avaliacao_id IN ({",".join("?" * len(ids))}) ORDER BY id', ids) if ids else []:
        out.setdefault(r['avaliacao_id'], []).append(f"/api/avaliacoes/fotos/{r['id']}")
    return out


def _linha(r, fotos, completo=False):
    d = {'id': r['id'], 'nota': r['nota'], 'hospedagem': r['nota_hospedagem'], 'atendimento': r['nota_atendimento'], 'passeios': r['nota_passeios'],
         'comentario': r['comentario'], 'fotos': fotos.get(r['id'], []), 'data': r['criado_em'][:10], 'destino': r['destino'], 'destino_slug': r['destino_slug'], 'pacote': r['pacote']}
    if completo:
        d |= {'status': r['status'], 'motivo': r['motivo'], 'autor': r['autor']}
    else:
        d['autor'] = r['autor']
    return d


_SEL = '''SELECT a.*, d.nome AS destino, d.slug AS destino_slug, p.nome AS pacote, u.nome AS autor, u.email AS email
          FROM avaliacoes a JOIN destinos d ON d.id = a.destino_id JOIN pacotes p ON p.id = a.pacote_id
          JOIN clientes c ON c.id = a.cliente_id JOIN usuarios u ON u.id = c.usuario_id'''


def _primeiro_nome(nome):
    partes = nome.split()
    return partes[0] + (f' {partes[-1][0]}.' if len(partes) > 1 else '')


# ---- cliente ----
def do_cliente(usuario):
    con = conexao()
    cid = _cliente(con, usuario)
    elegiveis = [dict(r) for r in con.execute(
        '''SELECT i.id AS item_id, p.nome AS pacote, d.nome AS destino, d.slug AS destino_slug, r.id AS reserva_id, i.data_desejada AS data
           FROM reserva_itens i JOIN reservas r ON r.id = i.reserva_id JOIN pacotes p ON p.id = i.pacote_id JOIN destinos d ON d.id = p.destino_id
           WHERE r.cliente_id = ? AND r.status = 'concluida' AND NOT EXISTS (SELECT 1 FROM avaliacoes a WHERE a.item_id = i.id) ORDER BY r.id DESC''', (cid,))]
    rs = con.execute(_SEL + ' WHERE a.cliente_id = ? ORDER BY a.id DESC', (cid,)).fetchall()
    fotos = _fotos(con, [r['id'] for r in rs])
    return {'elegiveis': elegiveis, 'avaliacoes': [_linha(r, fotos, True) | {'autor': _primeiro_nome(r['autor'])} for r in rs], 'max_fotos': MAX_FOTOS}


def criar(usuario, dados):
    v = Validador(dados)
    item = v.inteiro('item_id', 1, 10**9)
    nota = v.inteiro('nota', 1, 5)
    comentario = v.texto('comentario', 20, 1000)
    extras = {}
    for a in ASPECTOS:
        if dados.get(a) not in (None, ''):
            extras[a] = v.inteiro(a, 1, 5)
    if comentario and LINK.search(comentario):
        v.erro('comentario', 'Não inclua links, e-mails ou @ no comentário.')
    v.concluir()
    with transacao() as con:
        cid = _cliente(con, usuario)
        it = con.execute('''SELECT i.id, i.pacote_id, p.destino_id, r.cliente_id, r.status FROM reserva_itens i
                            JOIN reservas r ON r.id = i.reserva_id JOIN pacotes p ON p.id = i.pacote_id WHERE i.id = ?''', (item,)).fetchone()
        if not it or it['cliente_id'] != cid:
            raise NaoEncontrado('Viagem não encontrada.')  # mesma resposta para a de outro cliente: não revela que existe
        if it['status'] != 'concluida':
            raise SemPermissao('Só é possível avaliar viagens concluídas.')
        if con.execute('SELECT 1 FROM avaliacoes WHERE item_id = ?', (item,)).fetchone():
            raise Conflito('Esta viagem já foi avaliada.')
        agora = _agora()
        aid = con.execute('''INSERT INTO avaliacoes (item_id, cliente_id, destino_id, pacote_id, nota, nota_hospedagem, nota_atendimento, nota_passeios, comentario, criado_em, atualizado_em)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?)''', (item, cid, it['destino_id'], it['pacote_id'], nota, extras.get('hospedagem'), extras.get('atendimento'), extras.get('passeios'), comentario, agora, agora)).lastrowid
    return {'id': aid, 'status': 'pendente'}


def _propria(con, usuario, aid):
    a = con.execute('SELECT id, status FROM avaliacoes WHERE id = ? AND cliente_id = ?', (aid, _cliente(con, usuario))).fetchone()
    if not a:
        raise NaoEncontrado('Avaliação não encontrada.')
    return a


def adicionar_foto(usuario, aid, corpo):
    if not corpo or len(corpo) > MAX_BYTES:
        raise ErroValidacao(f'Foto vazia ou maior que {MAX_BYTES // 1024} KB.')
    tipo = _tipo_imagem(corpo)
    if not tipo:
        raise ErroValidacao('Envie uma imagem JPEG, PNG ou WebP.')
    with transacao() as con:
        a = _propria(con, usuario, aid)
        if a['status'] == 'aprovada':
            raise Conflito('Avaliação já publicada: não aceita novas fotos.')
        if con.execute('SELECT COUNT(*) FROM avaliacao_fotos WHERE avaliacao_id = ?', (aid,)).fetchone()[0] >= MAX_FOTOS:
            raise Conflito(f'No máximo {MAX_FOTOS} fotos por avaliação.')
        fid = con.execute('INSERT INTO avaliacao_fotos (avaliacao_id, tipo, dados) VALUES (?,?,?)', (aid, tipo, corpo)).lastrowid
    return {'id': fid}


def excluir(usuario, aid):
    with transacao() as con:
        _propria(con, usuario, aid)
        con.execute('DELETE FROM avaliacoes WHERE id = ?', (aid,))


def foto(usuario, fid):
    """Foto só sai se a avaliação foi aprovada; antes disso, só o dono ou a equipe a veem."""
    con = conexao()
    f = con.execute('SELECT f.tipo, f.dados, a.status, a.cliente_id FROM avaliacao_fotos f JOIN avaliacoes a ON a.id = f.avaliacao_id WHERE f.id = ?', (fid,)).fetchone()
    if not f:
        raise NaoEncontrado('Foto não encontrada.')
    if f['status'] != 'aprovada':
        dono = usuario and usuario['papel'] == 'cliente' and _cliente(con, usuario) == f['cliente_id']
        if not (dono or (usuario and usuario['papel'] in ('atendente', 'admin'))):
            raise NaoEncontrado('Foto não encontrada.')
    return f['tipo'], bytes(f['dados'])


# ---- público ----
def publicas(slug, limite=20):
    con = conexao()
    d = con.execute('SELECT id FROM destinos WHERE slug = ? AND publicado = 1', (slug,)).fetchone()
    if not d:
        raise NaoEncontrado('Destino não encontrado.')
    res = con.execute('''SELECT COUNT(*) n, AVG(nota) m, AVG(nota_hospedagem) h, AVG(nota_atendimento) a, AVG(nota_passeios) p
                         FROM avaliacoes WHERE destino_id = ? AND status = 'aprovada' ''', (d['id'],)).fetchone()
    dist = {r['nota']: r['n'] for r in con.execute("SELECT nota, COUNT(*) n FROM avaliacoes WHERE destino_id = ? AND status = 'aprovada' GROUP BY nota", (d['id'],))}
    rs = con.execute(_SEL + " WHERE a.destino_id = ? AND a.status = 'aprovada' ORDER BY a.moderado_em DESC, a.id DESC LIMIT ?", (d['id'], limite)).fetchall()
    fotos = _fotos(con, [r['id'] for r in rs])
    arred = lambda x: round(x, 1) if x is not None else None  # noqa: E731
    return {'total': res['n'], 'media': arred(res['m']), 'aspectos': {'hospedagem': arred(res['h']), 'atendimento': arred(res['a']), 'passeios': arred(res['p'])},
            'distribuicao': {str(n): dist.get(n, 0) for n in range(5, 0, -1)},
            'avaliacoes': [_linha(r, fotos) | {'autor': _primeiro_nome(r['autor'])} for r in rs]}


# ---- moderação ----
def painel(status=None):
    con = conexao()
    sql, args = _SEL, []
    if status in ('pendente', 'aprovada', 'rejeitada'):
        sql, args = sql + ' WHERE a.status = ?', [status]
    rs = con.execute(sql + " ORDER BY CASE a.status WHEN 'pendente' THEN 0 ELSE 1 END, a.id DESC LIMIT 300", args).fetchall()
    fotos = _fotos(con, [r['id'] for r in rs])
    cont = {r['status']: r['n'] for r in con.execute('SELECT status, COUNT(*) n FROM avaliacoes GROUP BY status')}
    media = con.execute("SELECT AVG(nota) FROM avaliacoes WHERE status = 'aprovada'").fetchone()[0]
    return {'kpis': {'pendentes': cont.get('pendente', 0), 'aprovadas': cont.get('aprovada', 0), 'rejeitadas': cont.get('rejeitada', 0), 'media': round(media, 2) if media else None},
            'itens': [_linha(r, fotos, True) | {'autor': r['autor'], 'email': r['email'], 'criado_em': r['criado_em'], 'motivo': r['motivo']} for r in rs]}


def moderar(usuario, aid, dados):
    v = Validador(dados)
    acao = v.escolha('acao', ('aprovar', 'rejeitar'))
    motivo = v.texto('motivo', 3, 300, obrigatorio=dados.get('acao') == 'rejeitar')
    v.concluir()
    with transacao() as con:
        if not con.execute('SELECT 1 FROM avaliacoes WHERE id = ?', (aid,)).fetchone():
            raise NaoEncontrado('Avaliação não encontrada.')
        con.execute('UPDATE avaliacoes SET status = ?, motivo = ?, moderado_por = ?, moderado_em = ?, atualizado_em = ? WHERE id = ?',
                    ('aprovada' if acao == 'aprovar' else 'rejeitada', motivo if acao == 'rejeitar' else None, usuario['id'], _agora(), _agora(), aid))
    return {'id': aid}
