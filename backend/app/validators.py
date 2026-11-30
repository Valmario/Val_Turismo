"""Validação de entrada. Cada campo inválido vira uma entrada em `campos`, e tudo é devolvido de uma vez."""
import re
from datetime import date, datetime

from .errors import ErroValidacao

EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


class Validador:
    def __init__(self, dados):
        if not isinstance(dados, dict):
            raise ErroValidacao('Envie um objeto JSON.')
        self.dados = dados
        self.campos = {}

    def erro(self, campo, mensagem):
        self.campos.setdefault(campo, mensagem)

    def texto(self, campo, minimo=1, maximo=120, obrigatorio=True):
        v = self.dados.get(campo)
        if v is None or v == '':
            if obrigatorio:
                self.erro(campo, 'Campo obrigatório.')
            return None
        if not isinstance(v, str) or not (minimo <= len(v.strip()) <= maximo):
            self.erro(campo, f'Use entre {minimo} e {maximo} caracteres.')
            return None
        return v.strip()

    def email(self, campo='email'):
        v = self.texto(campo, 5, 120)
        if v and not EMAIL.match(v):
            self.erro(campo, 'E-mail inválido.')
            return None
        return v.lower() if v else None

    def senha(self, campo='senha'):
        v = self.dados.get(campo)
        if not isinstance(v, str) or len(v) < 8 or len(v) > 100 or not re.search(r'[A-Za-z]', v) or not re.search(r'\d', v):
            self.erro(campo, 'A senha precisa ter 8 caracteres ou mais, com letras e números.')
            return None
        return v

    def telefone(self, campo='telefone'):
        v = self.texto(campo, 8, 20)
        digitos = re.sub(r'\D', '', v or '')
        if v and not 10 <= len(digitos) <= 11:
            self.erro(campo, 'Telefone com DDD, 10 ou 11 dígitos.')
            return None
        return digitos or None

    def inteiro(self, campo, minimo, maximo):
        v = self.dados.get(campo)
        if isinstance(v, bool) or not isinstance(v, int) or not minimo <= v <= maximo:
            self.erro(campo, f'Informe um número inteiro entre {minimo} e {maximo}.')
            return None
        return v

    def escolha(self, campo, opcoes):
        v = self.dados.get(campo)
        if v not in opcoes:
            self.erro(campo, 'Valor inválido. Opções: ' + ', '.join(opcoes) + '.')
            return None
        return v

    def concluir(self):
        if self.campos:
            raise ErroValidacao('Há campos inválidos.', self.campos)


def data_iso(valor):
    """'2026-12-04' -> date, ou None se não for uma data real."""
    try:
        return datetime.strptime(valor, '%Y-%m-%d').date() if isinstance(valor, str) else None
    except ValueError:
        return None


def luhn(numero):
    digitos = [int(c) for c in numero][::-1]
    return sum(d if i % 2 == 0 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(digitos)) % 10 == 0


def hoje():
    return date.today()
