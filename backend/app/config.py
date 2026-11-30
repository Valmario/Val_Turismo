import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # raiz do projeto (onde fica o index.html)


class Config:
    DATABASE = os.environ.get('VAL_DATABASE', str(RAIZ / 'backend' / 'data' / 'valturismo.db'))
    # shortcut: chave de desenvolvimento embutida; em produção defina VAL_SECRET_KEY (e use HTTPS).
    SECRET_KEY = os.environ.get('VAL_SECRET_KEY', 'chave-apenas-para-estudo-troque-em-producao')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('VAL_COOKIE_SECURE') == '1'
    MAX_CONTENT_LENGTH = 64 * 1024  # corpo da requisição de no máximo 64 KB
    SEED_DEMO = True
    LOGIN_MAX_FALHAS = 5
    LOGIN_JANELA_SEGUNDOS = 600
