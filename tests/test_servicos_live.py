"""Fluxo completo dos Serviços com o servidor de verdade: pedido no site -> equipe responde -> cliente acompanha -> reserva.
Rode da raiz do projeto: python3 -I tests/test_servicos_live.py"""
import os, subprocess, sys, tempfile, time, urllib.request
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

PORTA, B = 5056, 'http://127.0.0.1:5056'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    import sqlite3; _c = sqlite3.connect(banco); _c.execute('DELETE FROM orcamentos'); _c.commit(); _c.close()  # sem o pedido de demonstração da cliente
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        pg.goto(B + '/'); pg.wait_for_timeout(800)

        # 1) pedido de hospedagem: campos do serviço, máscara, validação e confirmação
        pg.click('[data-servico=hospedagem]')
        assert pg.is_visible('#form-orcamento .so-hospedagem') and not pg.is_visible('#form-orcamento .so-roteiro')
        pg.click('#form-orcamento button[type=submit]')
        assert 'Preencha' in pg.inner_text('#form-orcamento .reserva-resumo') and pg.get_attribute('#form-orcamento [name=nome]', 'aria-invalid') == 'true'
        pg.fill('#form-orcamento [name=nome]', 'Ana Visitante'); pg.fill('#form-orcamento [name=telefone]', '85912345678')
        assert pg.input_value('#form-orcamento [name=telefone]') == '(85) 91234-5678'
        pg.select_option('#form-orcamento [name=destino]', 'maragogi'); pg.fill('#form-orcamento [name=noites]', '4'); pg.select_option('#form-orcamento [name=quarto]', 'familia')
        pg.click('#form-orcamento button[type=submit]')
        pg.wait_for_selector('#orcamento .orc-ok:visible')
        assert 'Pedido #1 enviado' in pg.inner_text('#orcamento .orc-ok') and not pg.is_visible('#form-orcamento')

        # 2) equipe: resumo, filtro, resposta e valor
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'atendente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Atende@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('#lista-orcamentos .conta-reserva')
        assert '4 noites' in pg.inner_text('#lista-orcamentos') and '1' in pg.inner_text('#resumo-orcamentos .kpi')
        pg.select_option('#filtros-orc [name=status]', 'fechado'); pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('Nenhum pedido')")
        pg.select_option('#filtros-orc [name=status]', ''); pg.wait_for_selector('#lista-orcamentos .conta-reserva')
        ed = pg.locator('#lista-orcamentos .conta-reserva').first.locator('.orc-edicao').first
        ed.locator('[name=status]').select_option('orcado'); ed.locator('[name=valor_estimado]').fill('1890.50')
        ed.locator('[name=resposta]').fill('Pousada com café da manhã, 4 noites.'); ed.locator('[type=submit]').click()
        pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('Orçado')")

        # 3) cliente acompanha sem login
        pg.goto(B + '/'); pg.wait_for_timeout(500)
        pg.click('[data-acompanhar]'); pg.fill('#form-acompanhar [name=numero]', '1'); pg.fill('#form-acompanhar [name=telefone]', '85999990000')
        pg.click('#form-acompanhar button[type=submit]'); pg.wait_for_function("document.querySelector('#form-acompanhar .reserva-resumo').textContent.includes('Não achamos')")
        pg.fill('#form-acompanhar [name=telefone]', '(85) 91234-5678'); pg.click('#form-acompanhar button[type=submit]')
        pg.wait_for_selector('#acompanhar .orc-ok:visible')
        txt = pg.inner_text('#acompanhar .orc-ok')
        assert 'orçamento está pronto' in txt and 'Pousada com café' in txt and '1.890,50' in txt

        # 4) equipe transforma o pedido em reserva (data futura exigida pela regra de antecedência)
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#lista-orcamentos .conta-reserva')  # a sessão da equipe continua aberta
        g = pg.locator('#lista-orcamentos .conta-reserva').first.locator('form').nth(1)
        g.locator('[name=data_desejada]').fill(''); g.locator('[name=cliente_email]').fill('cliente@valturismo.example'); g.locator('[type=submit]').click()
        pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('Informe')")  # sem data, a regra de reserva recusa
        g = pg.locator('#lista-orcamentos .conta-reserva').first.locator('form').nth(1)
        g.locator('[name=data_desejada]').fill((date.today() + timedelta(days=30)).isoformat()); g.locator('[type=submit]').click()
        pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('Virou a reserva')")
        assert 'Fechado' in pg.inner_text('#lista-orcamentos') and 'Maragogi' in pg.inner_text('#lista-reservas')
        b.close()
    assert not erros, erros
    print('ok')
finally:
    srv.terminate()
