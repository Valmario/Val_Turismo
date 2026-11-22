import sqlite3
import time

from flask import current_app, session
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import transacao
from ..errors import Conflito, ErroValidacao, MuitasTentativas, NaoAutenticado, NaoEncontrado, SemPermissao
from ..validators import Validador

# shortcut: contador de falhas em memória (zera ao reiniciar e não é compartilhado entre processos); em produção use Redis ou o banco.
_falhas = {}
_HASH_FALSO = generate_password_hash('senha-falsa-para-igualar-o-tempo')


def cadastrar(dados, papel='cliente'):
    v = Validador(dados)
    nome, email, senha, telefone = v.texto('nome', 2, 100), v.email(), v.senha(), v.telefone()
    cidade = v.texto('cidade', 2, 80, obrigatorio=False)
    v.concluir()
    try:
        with transacao() as con:
            uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?, ?, ?, ?)',
                              (nome, email, generate_password_hash(senha), papel)).lastrowid
            con.execute('INSERT INTO clientes (usuario_id, telefone, cidade) VALUES (?, ?, ?)', (uid, telefone, cidade))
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
