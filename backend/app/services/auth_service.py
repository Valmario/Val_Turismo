import hashlib
import hmac
import secrets
import sqlite3
import time

from flask import current_app, session
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import transacao
from ..errors import Conflito, ErroValidacao, MuitasTentativas, NaoAutenticado, NaoEncontrado, SemPermissao
from ..validators import Validador
from . import indicacao_service

# shortcut: contador de falhas em memória (zera ao reiniciar e não é compartilhado entre processos); em produção use Redis ou o banco.
_falhas = {}
_HASH_FALSO = generate_password_hash('senha-falsa-para-igualar-o-tempo')


def cadastrar(dados, papel='cliente'):
    v = Validador(dados)
    nome, email, senha, telefone = v.texto('nome', 2, 100), v.email(), v.senha(), v.telefone()
    cidade = v.texto('cidade', 2, 80, obrigatorio=False)
    codigo = v.texto('codigo_indicacao', 4, 20, obrigatorio=False) if papel == 'cliente' else None
    v.concluir()
    try:
        with transacao() as con:
            uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?, ?, ?, ?)',
                              (nome, email, generate_password_hash(senha), papel)).lastrowid
            cid = con.execute('INSERT INTO clientes (usuario_id, telefone, cidade) VALUES (?, ?, ?)', (uid, telefone, cidade)).lastrowid
            if codigo:
                indicacao_service.registrar(con, cid, codigo, telefone)
    except sqlite3.IntegrityError:
        raise Conflito('Já existe uma conta com este e-mail.', {'email': 'E-mail já cadastrado.'})
    return uid


def _checar_bloqueio(email):
    cfg = current_app.config
    agora = time.time()
    recentes = [t for t in _falhas.get(email, []) if agora - t < cfg['LOGIN_JANELA_SEGUNDOS']]
    _falhas[email] = recentes
    if len(recentes) >= cfg['LOGIN_MAX_FALHAS']:
        raise MuitasTentativas('Muitas tentativas de entrada. Aguarde alguns minutos.')


def entrar(dados, con):
    v = Validador(dados)
    email, senha = v.email(), v.dados.get('senha')
    if not isinstance(senha, str) or not senha:
        v.erro('senha', 'Campo obrigatório.')
    v.concluir()
    _checar_bloqueio(email)
    linha = con.execute('SELECT id, senha_hash, ativo FROM usuarios WHERE email = ?', (email,)).fetchone()
    ok = check_password_hash(linha['senha_hash'] if linha else _HASH_FALSO, senha)  # mesmo custo exista ou não o e-mail
    if not (linha and ok and linha['ativo']):
        _falhas.setdefault(email, []).append(time.time())
        raise NaoAutenticado('E-mail ou senha incorretos.')
    _falhas.pop(email, None)
    session.clear()  # evita fixação de sessão
    session['uid'] = linha['id']
    return linha['id']


def sair():
    session.clear()


def alterar_papel(admin, usuario_id, papel):
    if papel not in ('cliente', 'atendente', 'admin'):
        raise ErroValidacao('Papel inválido.', {'papel': 'Use cliente, atendente ou admin.'})
    if usuario_id == admin['id']:
        raise SemPermissao('Você não pode alterar o seu próprio papel.')
    with transacao() as con:
        if con.execute('UPDATE usuarios SET papel = ? WHERE id = ?', (papel, usuario_id)).rowcount == 0:
            raise NaoEncontrado('Usuário não encontrado.')


# ---- recuperação de senha ----
# Não há envio de e-mail neste projeto de estudo. O código aparece na tela quando DEMO_CODIGO_NA_TELA está ligado (o padrão), e a resposta
# tem o mesmo formato exista ou não o e-mail, para não revelar quem tem conta. Em produção: desligue a opção e envie o código por e-mail.
VALIDADE_CODIGO = 30 * 60
_ALFABETO = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def _hash(codigo):
    return hashlib.sha256(codigo.strip().upper().encode()).hexdigest()


def recuperar_senha(dados):
    from .orcamento_service import _limitar
    v = Validador(dados)
    email = v.email()
    v.concluir()
    _limitar('recuperar')
    codigo = ''.join(secrets.choice(_ALFABETO) for _ in range(8))
    with transacao() as con:
        u = con.execute('SELECT id FROM usuarios WHERE email = ? AND ativo = 1', (email,)).fetchone()
        if u:
            con.execute('UPDATE recuperacoes_senha SET usado = 1 WHERE usuario_id = ?', (u['id'],))  # só o código mais recente vale
            con.execute('INSERT INTO recuperacoes_senha (usuario_id, codigo_hash, expira_em) VALUES (?,?,?)', (u['id'], _hash(codigo), time.time() + VALIDADE_CODIGO))
    resposta = {'mensagem': 'Se o e-mail tiver conta, enviamos um código de recuperação que vale por 30 minutos.'}
    if current_app.config.get('DEMO_CODIGO_NA_TELA', True):
        resposta['codigo_demonstrativo'] = codigo
        resposta['aviso_demo'] = 'Demonstração: sem envio de e-mail, o código aparece aqui. Em produção ele chegaria por e-mail.'
    return resposta


def redefinir_senha(dados):
    from .orcamento_service import _limitar
    v = Validador(dados)
    email, nova = v.email(), v.senha('nova')
    codigo = dados.get('codigo')
    if not isinstance(codigo, str) or not codigo.strip():
        v.erro('codigo', 'Informe o código recebido.')
    v.concluir()
    _limitar('redefinir')
    invalido = ErroValidacao('Código inválido ou vencido.', {'codigo': 'Código inválido ou vencido. Peça um novo.'})
    with transacao() as con:
        t = con.execute('''SELECT r.id, r.codigo_hash, r.tentativas, r.usuario_id FROM recuperacoes_senha r JOIN usuarios u ON u.id = r.usuario_id
                           WHERE u.email = ? AND r.usado = 0 AND r.expira_em > ? ORDER BY r.id DESC LIMIT 1''', (email, time.time())).fetchone()
        if not t:
            raise invalido
        if t['tentativas'] >= 5:
            con.execute('UPDATE recuperacoes_senha SET usado = 1 WHERE id = ?', (t['id'],))
            con.commit()
            raise invalido
        if not hmac.compare_digest(t['codigo_hash'], _hash(codigo)):
            con.execute('UPDATE recuperacoes_senha SET tentativas = tentativas + 1 WHERE id = ?', (t['id'],))
            con.commit()
            raise invalido
        con.execute('UPDATE recuperacoes_senha SET usado = 1 WHERE id = ?', (t['id'],))
        con.execute('UPDATE usuarios SET senha_hash = ? WHERE id = ?', (generate_password_hash(nova), t['usuario_id']))
    _falhas.pop(email, None)
    # shortcut: sessões que já estavam abertas (cookie assinado só com o id) não são derrubadas; para isso seria preciso uma versão de sessão no usuário.
