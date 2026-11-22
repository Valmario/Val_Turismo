"""Erros de negócio e o formato único de resposta de erro da API."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

log = logging.getLogger(__name__)


class AppError(Exception):
    status = 400
    codigo = 'erro'

    def __init__(self, mensagem, campos=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.campos = campos or {}


class ErroValidacao(AppError):
    status, codigo = 422, 'validacao'


class NaoAutenticado(AppError):
    status, codigo = 401, 'nao_autenticado'


class SemPermissao(AppError):
    status, codigo = 403, 'sem_permissao'


class NaoEncontrado(AppError):
    status, codigo = 404, 'nao_encontrado'


class Conflito(AppError):
    status, codigo = 409, 'conflito'


class MuitasTentativas(AppError):
    status, codigo = 429, 'muitas_tentativas'


def resposta_erro(status, codigo, mensagem, campos=None):
    return jsonify({'erro': {'codigo': codigo, 'mensagem': mensagem, 'campos': campos or {}}}), status


def registrar(app):
    @app.errorhandler(AppError)
    def _app_error(e):
        return resposta_erro(e.status, e.codigo, e.mensagem, e.campos)

    @app.errorhandler(HTTPException)
    def _http(e):
        return resposta_erro(e.code, e.name.lower().replace(' ', '_'), e.description)

    @app.errorhandler(Exception)
    def _inesperado(e):
        log.exception('erro inesperado')  # o detalhe vai para o log, nunca para o cliente
        return resposta_erro(500, 'erro_interno', 'Algo deu errado. Tente novamente em instantes.')
