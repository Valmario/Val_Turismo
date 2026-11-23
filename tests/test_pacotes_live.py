"""Módulo de pacotes no navegador, com o servidor de verdade: cards vindos do banco, filtro por categoria e painel do admin
(cadastrar, mudar preço, disponibilidade, saídas e ativar/desativar). Rode da raiz: python3 -I tests/test_pacotes_live.py"""
import json, os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5058, 'http://127.0.0.1:5058'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
api = lambda c: json.load(urllib.request.urlopen(B + c))
NOME = 'Gramado Teste Família'


def entrar_admin(pg):
    pg.goto(B + '/conta.html')
    if not pg.locator('#lista-pacotes-adm').count() or pg.is_visible('#form-entrar'):
        pg.wait_for_selector('#form-entrar:visible')
    else:
        pg.wait_for_selector('#lista-pacotes-adm .conta-reserva'); return
    pg.fill('#form-entrar [name=email]', 'admin@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Admin@2026demo'); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector('#lista-pacotes-adm .conta-reserva')


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))

        # site público: cards do banco e filtro por categoria
        pg.goto(B + '/index.html'); pg.wait_for_function("document.querySelector('.pacote .pacote-selos')")
        total = len(api('/api/pacotes')); assert pg.locator('.pacote').count() == total
        pg.select_option('#categoria', 'promocional'); pg.wait_for_timeout(300)
        visiveis = pg.evaluate("[...document.querySelectorAll('.pacote')].filter(p => p.offsetParent).map(p => p.dataset.categorias)")
        assert visiveis and all('promocional' in c for c in visiveis), visiveis
        assert pg.locator('.pacote:visible .pacote-casal').count() >= 1  # preço para casal aparece
        print('público ok')

        # administrador: cria pelo painel
        entrar_admin(pg)
        pg.click('#novo-pacote'); f = '#form-pacote '
        pg.click(f + 'button[type=submit]'); pg.wait_for_function("document.querySelector('#form-pacote .reserva-resumo').textContent.includes('nome:')")
        pg.fill(f + '[name=nome]', NOME); pg.select_option(f + '[name=destino_slug]', 'gramado')
        pg.fill(f + '[name=descricao]', 'Pacote de teste para a família, com chocolate quente.'); pg.fill(f + '[name=dias]', '4'); pg.fill(f + '[name=noites]', '3')
        pg.select_option(f + '[name=transporte]', 'onibus'); pg.fill(f + '[name=preco]', '1500'); pg.fill(f + '[name=preco_casal]', '3500')
        pg.click(f + 'button[type=submit]'); pg.wait_for_function("document.querySelector('#form-pacote .reserva-resumo').textContent.includes('preco_casal')")  # casal > 2x pessoa
        pg.fill(f + '[name=preco_casal]', '2800'); pg.check(f + '[value=familiar]'); pg.check(f + '[value=excursao]')
        pg.fill(f + '[name=passeios]', 'Lago Negro\nMini Mundo'); pg.fill(f + '[name=nao_inclui]', 'Bebidas')
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#dlg-pacote', state='hidden')
        card = pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME); assert 'Ativo' in card.inner_text() and 'casal' in card.inner_text()
        slug = 'gramado-teste-familia'; assert api('/api/pacotes/' + slug)['preco'] == 1500

        # saídas: data passada é recusada; futura entra; vagas editáveis
        card.locator('input[aria-label="Nova data de saída"]').fill('2020-01-01'); card.get_by_role('button', name='Adicionar saída').click()
        pg.wait_for_function("document.querySelector('#pacotes-aviso').textContent.includes('futura')")
        card = pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME); card.locator('input[aria-label="Nova data de saída"]').fill('2027-06-10')
        card.locator('input[aria-label="Vagas da nova saída"]').fill('12'); card.get_by_role('button', name='Adicionar saída').click()
        pg.wait_for_function("document.querySelector('#lista-pacotes-adm').textContent.includes('Saídas (1)')")
        s = api('/api/pacotes/' + slug)['saidas']; assert [(x['data'], x['vagas_disponiveis'], x['retorno']) for x in s] == [('2027-06-10', 12, '2027-06-13')], s
        card = pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME); card.locator('input[aria-label="Total de vagas"]').fill('5'); card.get_by_role('button', name='Salvar').click()
        pg.wait_for_function("document.querySelector('#lista-pacotes-adm').textContent.includes('0 reservada')")
        assert api('/api/pacotes/' + slug)['vagas'] == 5

        # preço e disponibilidade aparecem no site
        pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME).get_by_role('button', name='Editar').click()
        pg.fill(f + '[name=preco]', '1450'); pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#dlg-pacote', state='hidden')
        assert api('/api/pacotes/' + slug)['preco'] == 1450
        pg.goto(B + '/index.html?q=Gramado+Teste'); pg.wait_for_function("document.querySelectorAll('.pacote').length > 12")
        assert '1.450' in pg.inner_text(f'.pacote[data-slug="{slug}"]') or '1.450' in pg.inner_text('.pacote:visible')

        # desativa: some do público; reativa; exclui
        entrar_admin(pg)
        pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME).get_by_role('button', name='Desativar').click()
        pg.wait_for_function("document.querySelector('#lista-pacotes-adm').textContent.includes('Inativo')")
        assert slug not in [x['slug'] for x in api('/api/pacotes')]
        pg.once('dialog', lambda d: d.accept())
        pg.locator('#lista-pacotes-adm .conta-reserva', has_text=NOME).get_by_role('button', name='Excluir').first.click()
        pg.wait_for_function(f"!document.querySelector('#lista-pacotes-adm').textContent.includes('{NOME}')")
        print('administrador ok')
        assert not erros, erros
        b.close()
finally:
    srv.terminate()
print('ok')
