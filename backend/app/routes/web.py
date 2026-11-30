"""Serve o front-end estático (index.html, style.css, script.js, páginas de conta e imagens).

Só arquivos de uma lista permitida saem daqui: a raiz do projeto também tem o backend, o banco e o .git.
"""
import posixpath

from flask import Blueprint, abort, send_from_directory

from ..config import RAIZ

bp = Blueprint('web', __name__)
ARQUIVOS = {'index.html', 'style.css', 'script.js', 'conta.html', 'conta.js', 'destinos.html', 'destino.html', 'destinos.js', 'destinos-dados.js', 'pacotes-dados.js', 'simulador.html', 'simulador.js', 'servicos.html', 'servicos.js', 'promocoes.html', 'promocoes.js', 'planejador.html', 'planejador.js', 'mapa.html', 'mapa.js', 'mapa-pagina.js', 'cliente.html', 'cliente.js', 'admin.html', 'admin.js'}
PASTAS = {'images', 'vendor'}


@bp.get('/')
def inicio():
    return send_from_directory(RAIZ, 'index.html')


@bp.get('/<path:caminho>')
def estatico(caminho):
    # "images/../backend/x.py" começa por uma pasta permitida mas sai dela: só passa o caminho que já é o normalizado.
    if posixpath.normpath(caminho) != caminho or '..' in caminho.split('/'):
        abort(404)
    if caminho in ARQUIVOS or caminho.split('/')[0] in PASTAS:
        return send_from_directory(RAIZ, caminho)
    abort(404)
