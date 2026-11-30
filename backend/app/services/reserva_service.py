"""Regras de reserva: preço, desconto de combo, vagas e ciclo de vida do status."""
from datetime import timedelta

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado, SemPermissao
from ..security import e_equipe
from ..validators import Validador, data_iso, hoje
from . import crm_service, financeiro_service

DESCONTO_COMBO = {2: 10, 3: 20}  # 2 destinos = 10%, 3 destinos = 20% (igual ao front-end)
MAX_PESSOAS = 10
ANTECEDENCIA_DIAS = 7
TRANSICOES = {'pendente': {'confirmada', 'cancelada'}, 'confirmada': {'concluida', 'cancelada'}}


def _cliente_id(con, usuario):
    linha = con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (usuario['id'],)).fetchone()
    if not linha:
        raise SemPermissao('Apenas clientes podem criar reservas.')
    return linha['id']


def _validar_item(con, item, indice, pessoas, combo, perfil_plano):
    campo = f'itens[{indice}]'
    v = Validador(item if isinstance(item, dict) else {})
    slug = v.texto('pacote', 2, 80)
    if not isinstance(item, dict):
        raise ErroValidacao('Item inválido.', {campo: 'Envie um objeto com "pacote".'})
    v.concluir()
    pacote = con.execute('SELECT id, preco_centavos, preco_casal_centavos, perfil FROM pacotes WHERE slug = ? AND ativo = 1', (slug,)).fetchone()
    if not pacote:
        raise ErroValidacao('Pacote inexistente.', {campo: f'Pacote "{slug}" não encontrado.'})
    if perfil_plano and pacote['perfil'] != perfil_plano:  # Pé na Areia só praias, Pé na Estrada só serra e natureza
        raise ErroValidacao('Este destino não faz parte deste plano.', {campo: f'O plano aceita só pacotes do perfil "{perfil_plano}".'})
    saida_id, data_desejada = item.get('saida_id'), item.get('data_desejada')
    minimo, maximo = hoje() + timedelta(days=ANTECEDENCIA_DIAS), hoje() + timedelta(days=365)
    if saida_id is not None and data_desejada is not None:
        raise ErroValidacao('Escolha uma saída da agência ou uma data, não as duas.', {campo: 'Informe saida_id ou data_desejada.'})
    if saida_id is not None:
        saida = con.execute('SELECT id, data, vagas_disponiveis FROM saidas WHERE id = ? AND pacote_id = ?', (saida_id, pacote['id'])).fetchone()
        if not saida or saida['data'] < minimo.isoformat():
            raise ErroValidacao('Saída indisponível.', {campo: 'Saída inexistente, de outro pacote ou muito próxima.'})
    elif data_desejada is not None:
        d = data_iso(data_desejada)
        if d is None or not minimo <= d <= maximo:
            raise ErroValidacao('Data inválida.', {campo: f'Use AAAA-MM-DD entre {minimo} e {maximo}.'})
    elif not combo:
        raise ErroValidacao('Informe a data.', {campo: 'Informe saida_id ou data_desejada.'})  # combos têm datas a combinar
    preco = pacote['preco_centavos']
    if pessoas == 2 and not combo and pacote['preco_casal_centavos']:
        preco = pacote['preco_casal_centavos'] // 2  # casal: o valor para casal vale como dois preços iguais (centavos sempre pares)
    return {'pacote_id': pacote['id'], 'preco': preco, 'saida_id': saida_id, 'data_desejada': data_desejada}


def criar(usuario, dados):
    v = Validador(dados)
    pessoas = v.inteiro('pessoas', 1, MAX_PESSOAS)
    itens = dados.get('itens')
    if not isinstance(itens, list) or not 1 <= len(itens) <= 3:
        v.erro('itens', 'Envie de 1 a 3 itens.')
    plano_nome = v.texto('plano', 2, 40, obrigatorio=False)
    v.concluir()
    combo = plano_nome is not None
    if combo and len(itens) not in DESCONTO_COMBO:
        raise ErroValidacao('O combo de um plano precisa de 2 ou 3 destinos.', {'itens': 'Escolha 2 ou 3 destinos.'})
    if not combo and len(itens) != 1:
        raise ErroValidacao('Sem plano, a reserva tem um único pacote.', {'itens': 'Envie 1 item ou informe o plano.'})

    with transacao() as con:
        cliente = _cliente_id(con, usuario)
        plano_id, perfil_plano = None, None
        if combo:
            plano = con.execute('SELECT id, perfil FROM planos WHERE nome = ?', (plano_nome,)).fetchone()
            if not plano:
                raise ErroValidacao('Plano inexistente.', {'plano': 'Plano não encontrado.'})
            plano_id, perfil_plano = plano['id'], plano['perfil']
        validados = [_validar_item(con, it, i, pessoas, combo, perfil_plano) for i, it in enumerate(itens)]
        if len({x['pacote_id'] for x in validados}) != len(validados):
            raise ErroValidacao('Pacotes repetidos.', {'itens': 'Cada destino só pode aparecer uma vez.'})
        desconto = DESCONTO_COMBO.get(len(validados), 0) if combo else 0
        total = sum(x['preco'] for x in validados) * (100 - desconto) // 100 * pessoas

        rid = con.execute('INSERT INTO reservas (cliente_id, plano_id, pessoas, desconto_percentual, valor_total_centavos) VALUES (?,?,?,?,?)',
                          (cliente, plano_id, pessoas, desconto, total)).lastrowid
        for x in validados:
            if x['saida_id'] is not None:  # baixa de vagas atômica: só atualiza se ainda houver lugar
                if con.execute('UPDATE saidas SET vagas_disponiveis = vagas_disponiveis - ? WHERE id = ? AND vagas_disponiveis >= ?',
                               (pessoas, x['saida_id'], pessoas)).rowcount == 0:
                    raise Conflito('Não há vagas suficientes nesta saída.', {'itens': 'Vagas esgotadas.'})
            con.execute('INSERT INTO reserva_itens (reserva_id, pacote_id, saida_id, data_desejada, preco_unitario_centavos) VALUES (?,?,?,?,?)',
                        (rid, x['pacote_id'], x['saida_id'], x['data_desejada'], x['preco']))
        crm_service.registrar_reserva(con, rid)
        financeiro_service.sincronizar_reserva(con, rid)
    return obter(usuario, rid)


def _montar(con, linha):
    r = dict(linha)
    r['valor_total'] = r['valor_total_centavos'] / 100
    r['itens'] = [dict(i) for i in con.execute(
        '''SELECT p.slug AS pacote, p.nome, d.nome AS destino, i.preco_unitario_centavos, i.data_desejada, s.id AS saida_id, s.data AS saida_data
           FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id JOIN destinos d ON d.id = p.destino_id
           LEFT JOIN saidas s ON s.id = i.saida_id WHERE i.reserva_id = ? ORDER BY i.id''', (r['id'],))]
    return r


_BASE = '''SELECT r.id, r.status, r.pessoas, r.desconto_percentual, r.valor_total_centavos, r.criado_em, r.cliente_id,
                  u.nome AS cliente, pl.nome AS plano, (SELECT id FROM propostas WHERE reserva_id = r.id) AS proposta_id
           FROM reservas r JOIN clientes c ON c.id = r.cliente_id JOIN usuarios u ON u.id = c.usuario_id
           LEFT JOIN planos pl ON pl.id = r.plano_id'''


def obter(usuario, reserva_id):
    con = conexao()
    linha = con.execute(_BASE + ' WHERE r.id = ?', (reserva_id,)).fetchone()
    dono = con.execute('SELECT usuario_id FROM clientes WHERE id = ?', (linha['cliente_id'],)).fetchone() if linha else None
    if not linha or not (e_equipe(usuario) or dono['usuario_id'] == usuario['id']):
        raise NaoEncontrado('Reserva não encontrada.')  # 404 também para reserva de outro cliente, para não revelar que existe
    return _montar(con, linha)


def listar(usuario, status=None):
    con = conexao()
    sql, args = _BASE, []
    filtros = []
    if not e_equipe(usuario):
        filtros.append('c.usuario_id = ?'); args.append(usuario['id'])
    if status:
        if status not in ('pendente', 'confirmada', 'cancelada', 'concluida'):
            raise ErroValidacao('Status inválido.', {'status': 'Use pendente, confirmada, cancelada ou concluida.'})
        filtros.append('r.status = ?'); args.append(status)
    if filtros:
        sql += ' WHERE ' + ' AND '.join(filtros)
    return [_montar(con, r) for r in con.execute(sql + ' ORDER BY r.id DESC', args)]


def alterar_status(usuario, reserva_id, novo):
    atual = obter(usuario, reserva_id)  # também valida a permissão de ver
    if novo not in ('confirmada', 'cancelada', 'concluida'):
        raise ErroValidacao('Status inválido.', {'status': 'Use confirmada, cancelada ou concluida.'})
    if not e_equipe(usuario) and novo != 'cancelada':
        raise SemPermissao('Clientes só podem cancelar a própria reserva.')
    if novo not in TRANSICOES.get(atual['status'], set()):
        raise Conflito(f"Não é possível ir de {atual['status']} para {novo}.")
    with transacao() as con:
        con.execute('UPDATE reservas SET status = ? WHERE id = ?', (novo, reserva_id))
        if novo == 'cancelada':
            for i in atual['itens']:  # devolve as vagas
                if i['saida_id'] is not None:
                    con.execute('UPDATE saidas SET vagas_disponiveis = vagas_disponiveis + ? WHERE id = ?', (atual['pessoas'], i['saida_id']))
            con.execute("UPDATE pagamentos SET status = 'estornado' WHERE reserva_id = ? AND status = 'aprovado'", (reserva_id,))
            con.execute("UPDATE pagamentos SET status = 'recusado' WHERE reserva_id = ? AND status = 'pendente'", (reserva_id,))
        crm_service.sincronizar_reserva(con, reserva_id)
        financeiro_service.sincronizar_reserva(con, reserva_id)
    return obter(usuario, reserva_id)
