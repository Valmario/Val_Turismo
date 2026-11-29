"""Confere o carregamento de TODAS as fotos (cards, promoções, destaques, galerias), a proporção 16:9, o fallback e o celular.
Uso: python3 -I tests/test_imagens.py [caminho/do/index.html ou preview.html]"""
import pathlib, sys
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ALVO = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else (RAIZ / 'index.html').as_uri()
JS_CARREGOU = "i => i.complete && i.naturalWidth > 0"

def rolar(pg):
    for y in range(0, pg.evaluate('document.body.scrollHeight'), 500):
        pg.evaluate(f'scrollTo(0,{y})'); pg.wait_for_timeout(60)
    pg.wait_for_timeout(600)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for nome, largura in (('computador', 1280), ('celular', 390)):
        pg = b.new_page(viewport={'width': largura, 'height': 900}); falhas = []
        pg.on('requestfailed', lambda r: falhas.append(r.url[:90]))
        pg.on('response', lambda r: falhas.append(f'{r.status} {r.url[:90]}') if r.status >= 400 else None)
        pg.on('pageerror', lambda e: falhas.append(str(e)))
        pg.goto(ALVO); pg.wait_for_timeout(1000); rolar(pg)

        # 1) capas dos 12 pacotes (nas duas páginas), em 16:9
        vistos = 0
        for pagina in (1, 2, 3):
            if pagina > 1: pg.click(f'#paginacao button[aria-label="Página {pagina}"]'); pg.wait_for_timeout(400); rolar(pg)
            for card in pg.locator('.pacote:not([hidden])').all():
                img = card.locator('.pacote-capa img')
                assert img.count() == 1 and img.evaluate(JS_CARREGOU), card.get_attribute('data-slug')
                caixa = card.locator('.pacote-capa').bounding_box()
                assert abs(caixa['width'] / caixa['height'] - 16 / 9) < .03, (card.get_attribute('data-slug'), caixa)
                vistos += 1
        assert vistos == 12, vistos
        # 2) promoções e destaques
        promo = pg.locator('.promo-foto img'); assert promo.count() == 7 and all(promo.nth(i).evaluate(JS_CARREGOU) for i in range(7))
        assert pg.locator('.promo-fotos').first.evaluate("e => Math.abs(e.clientWidth / e.clientHeight - 16 / 9) < .03")
        dest = pg.locator('.destaque img'); assert dest.count() == 4 and all(dest.nth(i).evaluate(JS_CARREGOU) for i in range(4))
        dep = pg.locator('.depoimento-foto'); assert dep.count() == 8 and all(dep.nth(i).evaluate(JS_CARREGOU) for i in range(8))
        assert dep.first.evaluate("e => Math.abs(e.clientWidth - e.clientHeight) < 1")  # foto redonda, sem distorção
        if largura < 800:  # celular: carrossel com pontos
            lst = pg.locator('.depoimentos-lista')
            assert lst.evaluate("e => e.scrollWidth > e.clientWidth + 50") and pg.locator('#dep-pontos button').count() == 8
            pg.click('#dep-pontos button >> nth=4'); pg.wait_for_function("document.querySelector('#dep-pontos button:nth-child(5)').getAttribute('aria-current') === 'true'")
        # 3) galerias: abre cada pacote e confere que todas as fotos existentes carregaram
        for slug in pg.evaluate("[...document.querySelectorAll('.pacote')].map(p => p.dataset.slug)"):
            esperadas = int(pg.get_attribute(f'.pacote[data-slug={slug}]', 'data-fotos'))
            pg.evaluate(f"document.querySelectorAll('.pacote').forEach(p => p.hidden = p.dataset.slug !== '{slug}')")
            pg.click(f'.pacote[data-slug={slug}] a.btn'); pg.wait_for_function(f"document.querySelectorAll('#detalhe .galeria img').length === {esperadas}")
            assert pg.locator('#detalhe .galeria img').evaluate_all("l => l.every(i => i.complete && i.naturalWidth > 0)"), slug
            pg.keyboard.press('Escape')
        # 4) nenhuma imagem do documento ficou quebrada
        quebradas = pg.evaluate("[...document.images].filter(i => i.src && !i.hidden && i.complete && !i.naturalWidth).map(i => i.src.slice(0, 80))")
        assert not quebradas, quebradas
        # 5) celular: sem rolagem lateral e cards promocionais sem texto cortado
        assert pg.evaluate('document.documentElement.scrollWidth') <= largura
        pg.evaluate("document.querySelectorAll('.pacote').forEach(p => p.hidden = false)")
        cortado = pg.evaluate("[...document.querySelectorAll('.promo *, .paginacao *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow !== 'hidden' && e.tagName !== 'IMG').map(e => e.className || e.tagName)")
        assert not cortado, cortado
        larg = pg.evaluate("(() => { const c = document.querySelector('.promo .btn').getBoundingClientRect(), p = document.querySelector('.promo-corpo').getBoundingClientRect(); return [c.width, p.width]; })()")
        assert larg[0] >= larg[1] - 34, larg
        # fonte do Google (sem rede no teste) e as chamadas /api (sem servidor, o site já trata) não são imagens
        falhas = [f for f in falhas if 'fonts.googleapis' not in f and '/api/' not in f]
        assert not falhas, falhas
        print(nome, 'ok')
        pg.close()

    # 6) fallback: se uma foto falhar, nada de texto alternativo solto
    pg = b.new_page(viewport={'width': 1280, 'height': 900})
    pg.route('**/maragogi/capa.jpg', lambda r: r.abort()); pg.route('**/data:*', lambda r: r.continue_())
    pg.goto(ALVO); pg.wait_for_timeout(1000); rolar(pg)
    if not ALVO.endswith('preview.html'):  # no preview as fotos vão dentro do arquivo, não há o que bloquear
        assert pg.locator('.promo-foto.sem-foto .promo-foto-nome').count() >= 1
        assert pg.locator('#quem-somos img.falhou').count() == 1 and pg.locator('#quem-somos img.falhou').get_attribute('alt') == ''
    pg.close(); b.close()
print('imagens ok')
