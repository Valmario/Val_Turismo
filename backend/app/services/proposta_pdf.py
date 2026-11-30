"""PDF da proposta comercial com a identidade da ValTurismos (azul-marinho #122A57, laranja #f97316 e o logo oficial)."""
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

from .proposta_service import FASE_ROTULO, reais

NAVY, LARANJA, CINZA, LINHA = colors.HexColor('#122A57'), colors.HexColor('#f97316'), colors.HexColor('#5b6578'), colors.HexColor('#d9deea')
LOGO = Path(__file__).resolve().parents[3] / 'images' / 'logo' / 'logo-fundo-escuro.png'
CATEGORIAS = {'pacote': 'Pacote', 'transporte': 'Transporte', 'hospedagem': 'Hospedagem', 'passeio': 'Passeio', 'outro': 'Outro'}
PAGAMENTOS = {'pix': 'PIX', 'cartao': 'Cartão de crédito', 'boleto': 'Boleto'}
LARGURA = A4[0] - 36 * mm

_base = ParagraphStyle('base', fontName='Helvetica', fontSize=9.5, leading=13, textColor=colors.HexColor('#1a1a1a'))
_h = ParagraphStyle('h', parent=_base, fontName='Helvetica-Bold', fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=4)
_peq = ParagraphStyle('peq', parent=_base, fontSize=8.5, leading=11, textColor=CINZA)
_dir = ParagraphStyle('dir', parent=_base, alignment=TA_RIGHT)


def _data(iso):
    return date.fromisoformat(iso).strftime('%d/%m/%Y')


def _p(texto, estilo=_base):
    return Paragraph(escape(str(texto)).replace('\n', '<br/>'), estilo)


def _m(markup, estilo=_base):  # o chamador já escapou o texto variável
    return Paragraph(markup, estilo)


def _pagina(canvas, doc):
    canvas.saveState()
    w, h = doc.pagesize
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 28 * mm, w, 28 * mm, stroke=0, fill=1)
    canvas.setFillColor(LARANJA)
    canvas.rect(0, h - 29.5 * mm, w, 1.5 * mm, stroke=0, fill=1)
    if LOGO.exists():
        canvas.drawImage(str(LOGO), 18 * mm, h - 23 * mm, width=18 * mm * 591 / 153 * 0.9, height=18 * mm * 0.9, mask='auto', preserveAspectRatio=True)
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 13)
    canvas.drawRightString(w - 18 * mm, h - 14 * mm, doc.titulo_topo)
    canvas.setFont('Helvetica', 9)
    canvas.drawRightString(w - 18 * mm, h - 20 * mm, doc.titulo_direita)
    canvas.setStrokeColor(LINHA)
    canvas.line(18 * mm, 16 * mm, w - 18 * mm, 16 * mm)
    canvas.setFillColor(CINZA)
    canvas.setFont('Helvetica', 7.5)
    canvas.drawString(18 * mm, 11.5 * mm, 'ValTurismos · agência fictícia de demonstração · valores e dados ilustrativos, sem validade comercial real.')
    canvas.drawRightString(w - 18 * mm, 11.5 * mm, f'Página {doc.page}')
    canvas.restoreState()


def _tabela(linhas, larguras, extra=()):
    t = Table(linhas, colWidths=larguras)
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LINEBELOW', (0, 0), (-1, -1), .4, LINHA), *extra]))
    return t


def gerar(p):
    """Recebe a proposta já montada (`proposta_service.obter`) e devolve os bytes do PDF."""
    buf = BytesIO()
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=36 * mm, bottomMargin=22 * mm, title=f"Proposta {p['codigo']} - ValTurismos", author='ValTurismos')
    doc.titulo_topo, doc.titulo_direita = 'PROPOSTA COMERCIAL', f"{p['codigo']} · {p['status_rotulo']}"
    doc.addPageTemplates([PageTemplate(id='p', frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='f', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=_pagina)])
    r = []
    destaque = _tabela([[_m(f"<b>{escape(p['cliente'])}</b><br/>Proposta para a viagem a <b>{escape(p['destino'])}</b>"), _m(f"Emitida em {_data(p['criado_em'][:10])}<br/><b>Válida até {_data(p['validade'])}</b>", _dir)]],
                       [LARGURA * .6, LARGURA * .4], [('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f3f6fc')), ('LINEBELOW', (0, 0), (-1, -1), 1.2, LARANJA), ('LEFTPADDING', (0, 0), (-1, -1), 8), ('RIGHTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 8), ('BOTTOMPADDING', (0, 0), (-1, -1), 8)])
    r += [destaque, _p('Dados da viagem', _h)]
    dados = [('Destino', p['destino']), ('Pacote', p['pacote'] or 'Roteiro sob medida'), ('Passageiros', f"{p['adultos']} adulto(s)" + (f" e {p['criancas']} criança(s)" if p['criancas'] else '')),
             ('Período', f"{_data(p['data_ida'])} a {_data(p['data_volta'])}"), ('Transporte', p['transporte'] or 'A combinar'), ('Hospedagem', p['hospedagem'] or 'A combinar'),
             ('Passeios', ', '.join(p['passeios']) or 'Nenhum incluído')]
    r.append(_tabela([[_p(k, _peq), _p(v)] for k, v in dados], [32 * mm, LARGURA - 32 * mm]))
    r.append(_p('Valores', _h))
    cab = [_m('<b>Item</b>'), _m('<b>Tipo</b>'), _m('<b>Qtd.</b>', _dir), _m('<b>Unitário</b>', _dir), _m('<b>Subtotal</b>', _dir)]
    linhas = [cab] + [[_p(i['descricao']), _p(CATEGORIAS[i['categoria']], _peq), _p(i['quantidade'], _dir), _p(reais(i['valor_unitario_centavos']), _dir), _p(reais(i['quantidade'] * i['valor_unitario_centavos']), _dir)] for i in p['itens']]
    r.append(_tabela(linhas, [LARGURA * .38, LARGURA * .17, LARGURA * .1, LARGURA * .17, LARGURA * .18], [('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e6ecf7'))]))
    totais = [[_p('Subtotal', _dir), _p(reais(round(p['subtotal'] * 100)), _dir)]]
    if p['desconto_percentual']:
        totais.append([_m(f"Desconto de {p['desconto_percentual']}%" + (f" ({escape(p['desconto_motivo'])})" if p['desconto_motivo'] else ''), _dir), _p('- ' + reais(round(p['desconto'] * 100)), _dir)])
    totais.append([_m('<b>VALOR TOTAL</b>', ParagraphStyle('t', parent=_dir, textColor=colors.white, fontSize=11)), _m(f"<b>{reais(p['total_centavos'])}</b>", ParagraphStyle('t2', parent=_dir, textColor=colors.white, fontSize=11))])
    r.append(Spacer(1, 4))
    r.append(_tabela(totais, [LARGURA * .75, LARGURA * .25], [('BACKGROUND', (0, -1), (-1, -1), NAVY), ('LINEBELOW', (0, 0), (-1, -2), .4, LINHA)]))
    pagantes = p['passageiros']
    r.append(_p(f"Equivale a {reais(round(p['total_centavos'] / pagantes))} por passageiro.", _peq))
    r.append(KeepTogether([_p('Formas de pagamento', _h), _p(' · '.join(PAGAMENTOS[f] for f in p['formas_pagamento']))]))
    r.append(KeepTogether([_p('Condições comerciais', _h), _p(p['condicoes'] or 'Sem condições adicionais.'),
                           _p(f"Esta proposta é válida até {_data(p['validade'])}. Após essa data, valores e disponibilidade podem mudar. A reserva só é garantida com o pagamento aprovado.", _peq)]))
    r.append(KeepTogether([_p('Em que etapa estamos', _h), _p(' > '.join((f'[{f["rotulo"]}]' if f['id'] == 'orcamento' else f['rotulo']) for f in p['fases']), _peq),
                           _p(f"{FASE_ROTULO['orcamento']}: esta proposta ainda não é uma reserva. Ela só vira reserva depois da sua aprovação e vira contratação confirmada com o pagamento.", _peq)]))
    doc.build(r)
    return buf.getvalue()
