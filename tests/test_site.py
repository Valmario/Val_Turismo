"""Teste de navegador do site. Uso: pip install playwright && playwright install chromium && python tests/test_site.py"""
import pathlib
from playwright.sync_api import sync_playwright

URL = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()

with sync_playwright() as p:
    pg = p.chromium.launch().new_page(viewport={'width': 1000, 'height': 900})
    erros = []
    pg.on('pageerror', lambda e: erros.append(str(e)))
    pg.goto(URL)
    pg.wait_for_timeout(800)

    # busca e ordem
    pg.fill('#busca', 'jericoacoara')
    assert pg.locator('.pacote:not([hidden])').count() == 1
    pg.fill('#busca', 'xyz')
    assert not pg.locator('#sem-resultado').is_hidden()
    pg.fill('#busca', '')
    pg.select_option('#ordem', 'menor')
    precos = [int(t.replace('R$', '').replace('.', '')) for t in pg.locator('.pacote-preco').all_inner_texts()]
    assert precos == sorted(precos), precos
    pg.select_option('#ordem', 'padrao')

    # popup do plano
    pg.click('.item-plano:nth-child(3) .btn')
    assert pg.evaluate("document.getElementById('plano').open")
    pg.keyboard.press('Escape')

    # popup do pacote: pessoas, data, contato e total
    pg.click('.pacote[data-slug=jericoacoara] a.btn')
    d = '#detalhe '
    assert pg.inner_text(d + 'output') == '2'
    pg.click(d + '.mais')
    assert '7.470' in pg.inner_text(d + '.reserva-total')
    pg.fill(d + '[name=nome]', 'Maria')
    pg.fill(d + '[name=contato]', '(85) 91234-5678')
    pg.click(d + 'button[type=submit]')
    resumo = pg.inner_text(d + '.reserva-resumo')
    assert 'Maria' in resumo and '3 pessoas' in resumo, resumo
    assert pg.locator(d + '.galeria img').count() >= 1

    assert not erros, erros
    print('ok')
