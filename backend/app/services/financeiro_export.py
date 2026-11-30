"""Exporta um relatório financeiro (o dict de `financeiro_service.relatorio`) para Excel (.xlsx) ou PDF com a identidade da ValTurismos."""
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle

from .financeiro_service import reais
from .proposta_pdf import LINHA, NAVY, _base, _h, _pagina, _peq

NOMES_FILTRO = {'de': 'De', 'ate': 'Até', 'cliente_id': 'Cliente (nº)', 'pacote_id': 'Pacote (nº)', 'responsavel_id': 'Responsável (nº)', 'q': 'Busca'}
AVISO = 'Dados fictícios de demonstração. Nenhum gateway de pagamento real é usado.'


def _filtros(r):
    return ' · '.join(f'{NOMES_FILTRO.get(k, k)}: {v}' for k, v in r['filtros'].items()) or 'Sem filtros'


def _celula(r, i, v):
    return reais(round(v * 100)) if i in r['moeda'] and isinstance(v, (int, float)) else ('' if v is None else v)


def xlsx(r):
    wb = Workbook(); ws = wb.active; ws.title = r['titulo'][:31]
    ws.append([f"ValTurismos · {r['titulo']}"]); ws['A1'].font = Font(bold=True, size=14, color='122A57')
    ws.append([_filtros(r)]); ws.append([f"Gerado em {datetime.now():%d/%m/%Y %H:%M} · {AVISO}"]); ws.append([])
    ws.append(r['colunas'])
    for c in ws[5]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='122A57'); c.alignment = Alignment(vertical='center', wrap_text=True)
    for linha in r['linhas']:
        ws.append(linha)
    if r.get('total') is not None:
        ws.append([''] * (len(r['colunas']) - 2) + ['Total', r['total']]); ws[ws.max_row][-1].font = ws[ws.max_row][-2].font = Font(bold=True)
    for i in r['moeda']:  # valores ficam numéricos (dá para somar no Excel); só a máscara é de moeda
        for c in ws[get_column_letter(i + 1)][5:]:
            c.number_format = '"R$" #,##0.00'
    for i, col in enumerate(r['colunas'], 1):
        ws.column_dimensions[get_column_letter(i)].width = min(48, max(len(str(col)), *(len(str(l[i - 1])) for l in r['linhas'])) + 2) if r['linhas'] else len(col) + 2
    ws.freeze_panes = 'A6'
    buf = BytesIO(); wb.save(buf)
    return buf.getvalue()


def pdf(r):
    buf = BytesIO()
    doc = BaseDocTemplate(buf, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm, topMargin=36 * mm, bottomMargin=22 * mm, title=f"{r['titulo']} - ValTurismos", author='ValTurismos')
    doc.titulo_topo, doc.titulo_direita = 'RELATÓRIO FINANCEIRO', datetime.now().strftime('%d/%m/%Y %H:%M')
    doc.addPageTemplates([PageTemplate(id='p', frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='f', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=_pagina)])
    pequeno = _peq.clone('cel', fontSize=7.5, leading=9.5, textColor=colors.HexColor('#1a1a1a'))
    cab = _peq.clone('cab', fontSize=7.5, leading=9.5, fontName='Helvetica-Bold', textColor=colors.white)
    dados = [[Paragraph(escape(c), cab) for c in r['colunas']]] + [[Paragraph(escape(str(_celula(r, i, v))), pequeno) for i, v in enumerate(l)] for l in r['linhas']]
    if r.get('total') is not None:
        dados.append([''] * (len(r['colunas']) - 2) + [Paragraph('<b>Total</b>', pequeno), Paragraph(f"<b>{reais(round(r['total'] * 100))}</b>", pequeno)])
    larg = doc.width
    largos = {'Descrição': 2.2, 'Cliente': 1.5, 'Pacote': 1.5, 'Responsável': 1.3, 'Competência': 1.2, 'Vencimento': 1.2, 'Pago em': 1.1, 'Nº': .5}
    pesos = [largos.get(c, 1.3 if 'R$' in c else 1) if len(r['colunas']) > 4 else 1 for c in r['colunas']]
    t = Table(dados, colWidths=[larg * p / sum(pesos) for p in pesos], repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f3f6fc')]),
                           ('LINEBELOW', (0, 0), (-1, -1), .3, LINHA), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    doc.build([Paragraph(escape(r['titulo']), _h), Paragraph(escape(_filtros(r)) + f' · {len(r["linhas"])} linha(s)', _peq), Spacer(1, 6), t, Spacer(1, 8), Paragraph(AVISO, _peq)])
    return buf.getvalue()
