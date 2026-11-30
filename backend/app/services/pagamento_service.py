"""Pagamento SIMULADO. Não existe gateway: as regras abaixo só imitam o comportamento para estudo.

- pix: aprovado na hora.
- cartao: valida número (Luhn), validade e CVV; termina em 0000 = recusado (regra de demonstração).
  O número completo e o CVV nunca são gravados, só os 4 últimos dígitos.
- boleto: fica pendente até a equipe marcar como compensado.
"""
import json
import re
import secrets
from datetime import date

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..security import e_equipe
from ..validators import Validador, hoje, luhn
from . import crm_service, financeiro_service, reserva_service


def _cartao(dados):
    v = Validador(dados if isinstance(dados, dict) else {})
    numero = re.sub(r'\s', '', str(v.dados.get('numero', '')))
    if not numero.isdigit() or not 13 <= len(numero) <= 19 or not luhn(numero):
        v.erro('numero', 'Número de cartão inválido.')
    m = re.fullmatch(r'(\d{2})/(\d{2})', str(v.dados.get('validade', '')))
    if not m or not 1 <= int(m.group(1)) <= 12 or (2000 + int(m.group(2)), int(m.group(1))) < (hoje().year, hoje().month):
        v.erro('validade', 'Validade inválida ou vencida (MM/AA).')
    if not re.fullmatch(r'\d{3,4}', str(v.dados.get('cvv', ''))):
        v.erro('cvv', 'CVV inválido.')
    v.texto('nome', 3, 60)
    v.concluir()
    return numero[-4:]


def pagar(usuario, reserva_id, dados):
    v = Validador(dados)
    metodo = v.escolha('metodo', ('pix', 'cartao', 'boleto'))
    v.concluir()
    reserva = reserva_service.obter(usuario, reserva_id)
    if reserva['status'] != 'pendente':
        raise Conflito(f"Esta reserva está {reserva['status']} e não aceita pagamento.")
    for i in reserva['itens']:  # cada pacote define as formas de pagamento que aceita
        formas = json.loads(conexao().execute('SELECT formas_pagamento FROM pacotes WHERE slug = ?', (i['pacote'],)).fetchone()['formas_pagamento'])
        if metodo not in formas:
            raise ErroValidacao('Forma de pagamento indisponível.', {'metodo': f"O pacote {i['nome']} não aceita {metodo}. Aceita: {', '.join(formas)}."})
    final, status = None, 'aprovado'
    if metodo == 'cartao':
        final = _cartao(dados.get('cartao'))
        if final == '0000':
            status = 'recusado'
    elif metodo == 'boleto':
        status = 'pendente'
    with transacao() as con:
        if con.execute("SELECT 1 FROM pagamentos WHERE reserva_id = ? AND status IN ('aprovado', 'pendente')", (reserva_id,)).fetchone():
            raise Conflito('Esta reserva já tem um pagamento em andamento ou aprovado.')
        pid = con.execute('INSERT INTO pagamentos (reserva_id, metodo, valor_centavos, status, codigo_transacao, cartao_final) VALUES (?,?,?,?,?,?)',
                          (reserva_id, metodo, reserva['valor_total_centavos'], status, 'SIM-' + secrets.token_hex(6).upper(), final)).lastrowid
        if status == 'aprovado':
            con.execute("UPDATE reservas SET status = 'confirmada' WHERE id = ?", (reserva_id,))
            crm_service.sincronizar_reserva(con, reserva_id)
            financeiro_service.sincronizar_reserva(con, reserva_id)
    return obter(usuario, pid)


def obter(usuario, pagamento_id):
    linha = conexao().execute('SELECT * FROM pagamentos WHERE id = ?', (pagamento_id,)).fetchone()
    if not linha:
        raise NaoEncontrado('Pagamento não encontrado.')
    reserva_service.obter(usuario, linha['reserva_id'])  # herda a permissão da reserva
    return _publico(linha)


def listar_da_reserva(usuario, reserva_id):
    reserva_service.obter(usuario, reserva_id)
    return [_publico(r) for r in conexao().execute('SELECT * FROM pagamentos WHERE reserva_id = ? ORDER BY id', (reserva_id,))]


def _publico(linha):
    d = dict(linha)
    d['valor'] = d['valor_centavos'] / 100
    return d


def resolver_boleto(usuario, pagamento_id, status):
    """Somente a equipe: marca um boleto pendente como compensado (aprovado) ou recusado."""
    if status not in ('aprovado', 'recusado'):
        raise ErroValidacao('Status inválido.', {'status': 'Use aprovado ou recusado.'})
    pag = obter(usuario, pagamento_id)
    if pag['status'] != 'pendente':
        raise Conflito('Só pagamentos pendentes podem ser resolvidos.')
    with transacao() as con:
        con.execute('UPDATE pagamentos SET status = ? WHERE id = ?', (status, pagamento_id))
        if status == 'aprovado':
            con.execute("UPDATE reservas SET status = 'confirmada' WHERE id = ? AND status = 'pendente'", (pag['reserva_id'],))
            crm_service.sincronizar_reserva(con, pag['reserva_id'])
            financeiro_service.sincronizar_reserva(con, pag['reserva_id'])
    return obter(usuario, pagamento_id)
