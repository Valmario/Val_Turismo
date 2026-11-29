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

    # topo, Quem Somos e destaques
    assert pg.locator('.hero-slides img').count() == 3
    assert pg.locator('.mosaico img').count() == 3
    assert pg.locator('.destaque').count() == 4
    pg.click('.destaque >> nth=1 >> text=Conhecer pacote')
    assert pg.evaluate("document.getElementById('detalhe').open")
    pg.keyboard.press('Escape')

    # busca e ordem
    pg.fill('#busca', 'jericoacoara')
    assert pg.locator('.pacote:not([hidden])').count() == 1 and pg.locator('#paginacao').is_hidden()
    pg.fill('#busca', 'xyz')
    assert not pg.locator('#sem-resultado').is_hidden()
    pg.fill('#busca', '')
    pg.select_option('#ordem', 'menor')
    # paginação: 12 pacotes, 4 por página; a ordem vale para todas as páginas
    precos = []
    for pagina in (1, 2, 3):
        if pagina > 1: pg.click(f'#paginacao button[aria-label="Página {pagina}"]')
        assert pg.locator('.pacote:not([hidden])').count() == 4 and pg.get_attribute('#paginacao [aria-current=page]', 'aria-label') == f'Página {pagina}'
        precos += [int(t.replace('R$', '').replace('.', '')) for t in pg.locator('.pacote:not([hidden]) .pacote-preco').all_inner_texts()]
    assert precos == sorted(precos), precos
    assert 'Mostrando 9 a 12 de 12' in pg.inner_text('#paginacao-info') and pg.locator('#paginacao .pag-seta >> nth=1').is_disabled()
    pg.select_option('#ordem', 'padrao')

    # serviços: pedido de orçamento (sem o servidor no ar, vira um resumo)
    assert pg.locator('.item-servicos li').count() == 9
    pg.click('[data-servico=roteiro]')
    pg.fill('#form-orcamento [name=nome]', 'Maria')
    pg.fill('#form-orcamento [name=telefone]', '(85) 91234-5678')
    pg.select_option('#form-orcamento [name=destino]', 'maragogi')
    pg.click('#form-orcamento button[type=submit]')
    resumo = pg.inner_text('#form-orcamento .reserva-resumo')
    assert 'roteiro personalizado' in resumo and 'Maragogi' in resumo and 'Maria' in resumo, resumo
    pg.keyboard.press('Escape')

    # cada plano mostra só os seus destinos
    for n, esperado in ((1, 7), (2, 5), (3, 12)):
        pg.click(f'.item-plano:nth-child({n}) .btn')
        assert pg.locator('#plano [name=destino]').count() == esperado, (n, esperado)
        pg.keyboard.press('Escape')

    # popup do plano
    pg.click('.item-plano:nth-child(3) .btn')
    assert pg.evaluate("document.getElementById('plano').open")
    c = '#plano '
    pg.check(c + '[value=jericoacoara]')
    pg.check(c + '[value=canoa-quebrada]')
    assert '10%' in pg.inner_text(c + '.reserva-total')
    pg.check(c + '[value=fortaleza]')
    assert '20%' in pg.inner_text(c + '.reserva-total')
    assert pg.locator(c + '[name=destino]:not(:checked)').first.is_disabled()  # no máximo 3
    pg.fill(c + '[name=nome]', 'Maria')
    pg.fill(c + '[name=contato]', '(85) 91234-5678')
    pg.click(c + 'button[type=submit]')
    # 2.490 + 1.690 + 1.890 = 6.070; 20% off = 4.856; x 2 pessoas = 9.712
    assert '9.712' in pg.inner_text(c + '.reserva-resumo'), pg.inner_text(c + '.reserva-resumo')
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

    pg.keyboard.press('Escape')

    # menu, busca do banner, promoções, diferenciais, depoimentos, orçamento e contato
    assert [a.inner_text() for a in pg.locator('.list-items a').all()] == ['Quem Somos', 'Serviços', 'Destinos', 'Pacotes', 'Simulador', 'Promoções', 'Planejador', 'Mapa', 'Planos', 'Contato']
    for alvo in ('destaques', 'pacotes', 'contato', 'depoimentos', 'diferenciais', 'promocoes'):
        assert pg.locator('#' + alvo).count() == 1, alvo
    assert pg.locator('.diferencial').count() == 8 and pg.locator('#depoimentos .depoimento').count() == 8
    pg.fill('#busca-hero [name=destino]', 'gramado'); pg.select_option('#busca-hero [name=regiao]', 'brasil'); pg.click('#busca-hero button')
    pg.wait_for_timeout(300)
    assert pg.locator('.pacote:visible').count() == 1 and pg.input_value('#busca') == 'gramado'
    pg.fill('#busca', ''); pg.click('.filtro[data-regiao=todos]')
    assert pg.locator('.promo').count() == 3 and all('R$' in s for s in pg.locator('.promo-preco strong').all_inner_texts())
    pg.click('.promo >> nth=0 >> text=Quero esta promoção'); pg.wait_for_timeout(200)
    assert pg.locator('#plano .combo [name=destino]:checked').count() == 2 and '10% de desconto' in pg.inner_text('#plano .reserva-total')
    pg.keyboard.press('Escape')
    pg.click('.cta [data-servico=roteiro]'); assert pg.is_visible('#form-orcamento'); pg.keyboard.press('Escape')

    assert not erros, erros
    print('ok')
