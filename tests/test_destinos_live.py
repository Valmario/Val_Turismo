"""Módulo de destinos no navegador, com o servidor de verdade (catálogo, filtros, página do destino e painel do admin)
e também a cópia estática (arquivo aberto direto). Rode da raiz: python3 -I tests/test_destinos_live.py"""
import os, pathlib, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5057, 'http://127.0.0.1:5057'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
TITULOS = ['Sobre o destino', 'Fotografias', 'Pontos turísticos', 'Principais atrações', 'Melhor época para visitar', 'Sugestões de passeios', 'Localização', 'Mapa do destino', 'Avaliações de clientes', 'Destinos relacionados', 'Pacotes relacionados']


def cards(pg):
    for _ in range(8):  # a lista é paginada: abre tudo antes de contar
        if not pg.is_visible('#destinos-mais'): break
        pg.click('#destinos-mais')
    return pg.locator('.destino-card').count()


def catalogo(pg, base):
    pg.goto(base + 'destinos.html'); pg.wait_for_selector('.destino-card')
    assert '198 destinos' in pg.inner_text('#destinos-total') and pg.locator('.destino-card').count() == 36  # paginado de 36 em 36
    assert cards(pg) == 198
    pg.click('#areas >> text=Destinos nacionais'); assert cards(pg) == 93
    pg.select_option('[name=regiao]', 'sul'); assert pg.locator('.destino-card').count() == 11
    pg.select_option('[name=estado]', 'Rio Grande do Sul'); assert 'Gramado' in pg.locator('.destino-card h3').all_inner_texts() and pg.locator('.destino-card').count() == 4
    pg.click('[type=reset]'); pg.wait_for_function("document.querySelectorAll('.destino-card').length == 36")  # o 'Limpar' redesenha no próximo ciclo
    pg.click('#areas >> text=Destinos internacionais'); pg.select_option('[name=regiao]', 'europa'); assert pg.locator('.destino-card').count() == 15
    pg.select_option('[name=pais]', 'Portugal'); assert sorted(pg.locator('.destino-card h3').all_inner_texts()) == ['Lisboa', 'Porto']
    pg.click('[type=reset]'); pg.wait_for_function("document.querySelectorAll('.destino-card').length == 36")
    pg.click('#categorias >> text=Serras'); assert pg.get_attribute('#categorias >> text=Serras', 'aria-pressed') == 'true'
    assert {'Gramado', 'Guaramiranga'} <= set(pg.locator('.destino-card h3').all_inner_texts())
    pg.click('#categorias >> text=Todas'); pg.fill('[name=q]', 'cristo'); assert 'Rio de Janeiro' in pg.locator('.destino-card h3').all_inner_texts()
    pg.fill('[name=q]', 'zzz'); assert pg.is_visible('#destinos-vazio') and pg.locator('.destino-card').count() == 0
    pg.fill('[name=q]', 'torre eiffel'); assert pg.locator('.destino-card h3').all_inner_texts() == ['Paris']  # busca por atração
    pg.fill('[name=q]', 'peru'); assert 'Cusco' in pg.locator('.destino-card h3').all_inner_texts()  # busca por país
    pg.fill('[name=q]', 'maceió'); pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(600)
    assert pg.locator('.destino-card h3').all_inner_texts().count('Maceió') == 1 and pg.evaluate("[...document.querySelectorAll('.destino-foto img')].filter(i=>!i.naturalWidth).length") == 0
    pg.fill('[name=q]', 'paris'); assert pg.locator('.destino-sem-foto').count() >= 1  # destinos novos ainda sem foto mostram o nome, sem imagem quebrada


def expansao(pg, base):
    pg.goto(base + 'destino.html?slug=paris'); pg.wait_for_selector('#destino:visible')
    assert pg.inner_text('h1') == 'Paris' and pg.is_visible('.destino-sem-galeria') and pg.locator('.destino-relacionados a').count() >= 1
    pg.goto(base + 'destino.html?slug=maceio'); pg.wait_for_selector('#destino:visible')
    pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(600)
    assert pg.locator('.destino-galeria img').count() == 5 and 'Pajuçara' in pg.get_attribute('.destino-hero > img', 'alt')
    assert all(len(a) > 40 for a in pg.locator('.destino-galeria img').evaluate_all('l => l.map(i => i.alt)'))
    assert pg.evaluate("[...document.querySelectorAll('#destino img:not(.leaflet-container img)')].filter(i=>!i.naturalWidth).length") == 0
    pg.goto(base + 'index.html'); pg.wait_for_selector('#mais-destinos:visible')  # a página inicial também mostra destinos do catálogo novo
    assert 'Paris' in pg.locator('.mais-destino strong').all_inner_texts()
    pg.click('.mais-destino >> text=Paris'); pg.wait_for_selector('#destino:visible'); assert pg.inner_text('h1') == 'Paris'
    pg.set_viewport_size({'width': 390, 'height': 800}); pg.goto(base + 'destinos.html'); pg.wait_for_selector('.destino-card')
    assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'); pg.set_viewport_size({'width': 1100, 'height': 900})


def pagina(pg, base):
    pg.goto(base + 'destino.html?slug=gramado'); pg.wait_for_selector('#destino:visible')
    assert pg.inner_text('h1') == 'Gramado' and not pg.is_visible('#destino-aviso')
    assert [h.strip() for h in pg.locator('.destino-secao h2').all_inner_texts()] == TITULOS
    assert 'demonstrativas' in pg.inner_text('.aviso-demo')
    pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(600)
    assert pg.locator('.destino-galeria img').count() == 5 and pg.evaluate("[...document.querySelectorAll('#destino img:not(.leaflet-container img)')].filter(i=>!i.naturalWidth).length") == 0
    assert pg.evaluate("document.querySelector('.destino-hero > img').getBoundingClientRect().width") >= pg.viewport_size['width'] - 1  # foto do topo ocupa a largura
    pg.click('.destino-galeria button >> nth=1'); assert pg.is_visible('#lightbox'); pg.click('#fechar-foto'); assert not pg.is_visible('#lightbox')
    assert 'openstreetmap.org/?mlat=-29.3788' in pg.get_attribute('.destino-corpo a.btn-borda', 'href')
    pg.click('.destino-pacote'); pg.wait_for_function("[...document.querySelectorAll('.pacote')].filter(p => p.offsetParent).length == 1")  # vai para o site, já filtrado
    assert pg.locator('.pacote:visible').count() == 1 and 'gramado' in pg.inner_text('.pacote:visible').lower()
    pg.goto(base + 'destino.html?slug=nao-existe'); pg.wait_for_selector('#destino-aviso:visible'); assert 'Não encontramos' in pg.inner_text('#destino-aviso')


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); pg.set_default_timeout(8000); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        catalogo(pg, B + '/'); pagina(pg, B + '/'); expansao(pg, B + '/'); print('com servidor ok')
        catalogo(pg, pathlib.Path(RAIZ).as_uri() + '/'); pagina(pg, pathlib.Path(RAIZ).as_uri() + '/'); expansao(pg, pathlib.Path(RAIZ).as_uri() + '/'); print('cópia estática (sem servidor) ok')

        # celular: sem rolagem lateral
        m = b.new_page(viewport={'width': 390, 'height': 800})
        for url in ('destinos.html', 'destino.html?slug=lencois-maranhenses'):
            m.goto(B + '/' + url); m.wait_for_timeout(1200)
            assert not m.evaluate('document.documentElement.scrollWidth > innerWidth'), url
        print('celular ok')

        # administrador: cadastrar, publicar, editar e excluir pela tela
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'cliente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Cliente@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('#conta-area:visible'); assert not pg.is_visible('#destinos-area')  # cliente não vê a administração
        pg.click('#sair'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'admin@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Admin@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('#lista-destinos-adm .conta-reserva'); assert pg.locator('#lista-destinos-adm .conta-reserva').count() == 198
        pg.click('#novo-destino'); f = '#form-destino '
        pg.click(f + 'button[type=submit]'); pg.wait_for_function("document.querySelector('#form-destino .reserva-resumo').textContent.includes('nome:')")  # erro por campo
        pg.fill(f + '[name=nome]', 'Siena'); pg.fill(f + '[name=pais]', 'Itália'); assert pg.is_visible(f + '[name=estado]') and not pg.is_visible(f + '[name=uf]')
        pg.fill(f + '[name=estado]', 'Toscana'); pg.fill(f + '[name=cidade]', 'Siena')
        pg.fill(f + '[name=descricao]', 'Cidade renascentista com museus e praças. Destino demonstrativo.')
        pg.check(f + '[value=cultural]'); pg.fill(f + '[name=pontos]', 'Duomo\nPiazza del Campo'); pg.fill(f + '[name=atracoes]', 'Torre del Mangia'); pg.fill(f + '[name=passeios]', 'Caminhada pelo centro')
        pg.fill(f + '[name=melhor_epoca]', 'De abril a junho.'); pg.fill(f + '[name=latitude]', '43.3188'); pg.fill(f + '[name=longitude]', '11.3308')
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#dlg-destino', state='hidden')
        card = pg.locator('#lista-destinos-adm .conta-reserva', has_text='Siena'); assert 'Rascunho' in card.inner_text()
        assert 'siena' not in {d['slug'] for d in __import__('json').load(urllib.request.urlopen(B + '/api/destinos'))}  # rascunho não aparece para o público
        card.get_by_role('button', name='Publicar').click(); pg.wait_for_function("document.querySelector('#lista-destinos-adm').textContent.includes('Despublicar')")
        pg.goto(B + '/destinos.html?pais=It%C3%A1lia'); pg.wait_for_selector('.destino-card'); assert 'Siena' in pg.locator('.destino-card h3').all_inner_texts()
        pg.goto(B + '/destino.html?slug=siena'); pg.wait_for_selector('#destino:visible'); assert 'Pacotes' in pg.inner_text('#destino') and not pg.locator('.destino-galeria').count()
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#lista-destinos-adm .conta-reserva')
        card = pg.locator('#lista-destinos-adm .conta-reserva', has_text='Siena'); card.get_by_role('button', name='Editar').click()
        pg.fill(f + '[name=cidade]', 'Sena'); pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#dlg-destino', state='hidden')
        pg.wait_for_function("document.querySelector('#lista-destinos-adm').textContent.includes('Sena')")
        pg.once('dialog', lambda d: d.accept())
        pg.locator('#lista-destinos-adm .conta-reserva', has_text='Siena').get_by_role('button', name='Excluir').click()
        pg.wait_for_function("!document.querySelector('#lista-destinos-adm').textContent.includes('Sena')")
        pg.once('dialog', lambda d: d.accept())  # destino com pacote não pode ser excluído: mostra o motivo
        pg.locator('#lista-destinos-adm .conta-reserva', has_text='Gramado').get_by_role('button', name='Excluir').click()
        pg.wait_for_function("document.querySelector('#destinos-aviso').textContent.includes('Despublique')")
        print('administrador ok')
        assert not erros, erros
        b.close()
finally:
    srv.terminate()
print('ok')
