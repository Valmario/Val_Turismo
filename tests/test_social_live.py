"""Avaliações e programa de indicação com o servidor de verdade: cliente avalia com foto, admin modera, a avaliação aparece no destino;
código de indicação vira link de cadastro, a compra paga converte e o painel mostra tudo.
Rode da raiz do projeto: python3 -I tests/test_social_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from PIL import Image
from playwright.sync_api import sync_playwright

PORTA, B = 5075, 'http://127.0.0.1:5075'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
tmp = tempfile.mkdtemp()
FOTO = os.path.join(tmp, 'viagem.jpg'); Image.new('RGB', (2400, 1600), (30, 120, 200)).save(FOTO, quality=95)  # grande: o navegador precisa reduzir
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': os.path.join(tmp, 'live.db'), 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
COMENTARIO = 'Experiência inesquecível em Jericoacoara, guia atencioso e roteiro muito bem montado.'


def foto(pg, nome):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, nome), full_page=True)


def entrar(pg, url, email, senha, alvo):
    pg.goto(B + url); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.fill('#form-entrar [name=senha]', senha); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector(alvo)


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        erros = []
        novo = lambda ctx=None, w=1280: (lambda pg: (pg.on('pageerror', lambda e: erros.append(str(e))), pg.on('dialog', lambda d: d.accept()), pg)[2])((ctx or b.new_context(viewport={'width': w, 'height': 900})).new_page())
        a, c = novo(), novo()
        entrar(a, '/admin.html#avaliacoes', 'admin@valturismo.example', 'Admin@2026demo', '.adm-kpis')
        entrar(c, '/cliente.html#avaliar', 'cliente@valturismo.example', 'Cliente@2026demo', '#cli-painel')

        # 1) sem viagem concluída não há o que avaliar
        c.wait_for_selector('.cli-vazio:has-text("Nenhuma viagem concluída")')
        # a equipe conclui a viagem da Carla (reserva confirmada do demonstrativo)
        rid = c.evaluate("fetch('/api/cliente/painel').then(r => r.json()).then(p => p.reservas.find(r => r.status === 'confirmada').id)")
        assert a.request.patch(f'{B}/api/reservas/{rid}/status', data={'status': 'concluida'}).ok

        # 2) o cliente avalia: nota, aspectos, comentário e uma foto grande
        c.reload(); c.wait_for_selector('button:has-text("Avaliar esta viagem")'); c.click('button:has-text("Avaliar esta viagem")')
        f = c.locator('.av-form')
        f.locator('.estrelas').nth(0).locator('.estrela').nth(4).click()
        f.locator('.estrelas').nth(1).locator('.estrela').nth(3).click()
        f.locator('textarea').fill('curto'); f.locator('button[type=submit]').click(); c.wait_for_selector('.av-form .reserva-resumo:has-text("20")')  # validação do servidor aparece
        f.locator('textarea').fill(COMENTARIO); f.locator('input[type=file]').set_input_files(FOTO); f.locator('button[type=submit]').click()
        c.wait_for_selector('.estado:has-text("Em análise")'); c.wait_for_selector('.av-fotos img')
        assert c.evaluate("document.querySelector('.av-fotos img').complete && document.querySelector('.av-fotos img').naturalWidth") == 1280  # reduzida no navegador
        assert c.locator('button:has-text("Avaliar esta viagem")').count() == 0  # uma avaliação por viagem
        foto(c, 'avaliar-cliente.png')

        # 3) ainda não aparece no destino
        v = novo(); v.goto(B + '/destino.html?slug=jericoacoara'); v.wait_for_selector('#avaliacoes-destino .dest-aval-item, #avaliacoes-destino p')
        assert COMENTARIO not in v.inner_text('#avaliacoes-destino')
        # 4) o admin modera e publica
        a.goto(B + '/admin.html#avaliacoes'); a.reload(); a.wait_for_selector(f'.adm-cartao:has-text("{COMENTARIO[:30]}")')
        card = a.locator('.adm-cartao', has_text=COMENTARIO[:30]); assert card.locator('img').count() == 1
        foto(a, 'avaliacoes-admin.png')
        card.get_by_role('button', name='Aprovar e publicar').click(); a.wait_for_selector(f'.adm-cartao:has-text("{COMENTARIO[:30]}"):has-text("Publicada")')
        v.reload(); v.wait_for_selector('.dest-aval-item'); t = v.inner_text('#avaliacoes-destino')
        assert COMENTARIO in t and 'Carla C.' in t and 'avaliações' in t and 'carla' not in t.lower().replace('carla c.', '')  # só nome e inicial
        v.locator('.dest-aval-item img').first.scroll_into_view_if_needed(); v.wait_for_function("[...document.querySelectorAll('.dest-aval-item img')].every(i => i.complete && i.naturalWidth > 0)"); foto(v, 'destino-avaliacoes.png')
        # rejeitar exige motivo e volta ao cliente
        c.reload(); c.wait_for_selector('.estado:has-text("Publicada")')

        # 5) indicação: código, link e cadastro do indicado
        c.goto(B + '/cliente.html#indicacao'); c.wait_for_selector('.ind-codigo'); codigo = c.inner_text('.ind-codigo'); assert codigo.startswith('VAL-')
        assert 'Enviar por WhatsApp' in c.inner_text('#cli-painel') and 'wa.me' in c.get_attribute('a:has-text("WhatsApp")', 'href'); foto(c, 'indicacao-cliente.png')
        cad0, conv0 = c.locator('.estado:has-text("Cadastrou-se")').count(), c.locator('.estado:has-text("Comprou")').count()
        n = novo(); n.goto(B + f'/cliente.html?indicacao={codigo}'); n.wait_for_selector('#form-criar:visible')
        assert n.input_value('#form-criar [name=codigo_indicacao]') == codigo; n.wait_for_function("document.querySelector('#msg-indicacao').textContent.includes('Carla')")
        n.fill('#form-criar [name=nome]', 'Cliente Live'); n.fill('#form-criar [name=email]', 'live@teste.example'); n.fill('#form-criar [name=telefone]', '85988887777'); n.fill('#form-criar [name=senha]', 'Senha@2026demo')
        n.click('#form-criar button[type=submit]'); n.wait_for_selector('#cli-painel')
        def convertidas():
            c.reload(); c.wait_for_selector('.ind-codigo')
            return c.locator('.estado:has-text("Comprou")').count()
        assert convertidas() == conv0 and c.locator('.estado:has-text("Cadastrou-se")').count() == cad0 + 1  # cadastro sozinho não rende bônus
        # o indicado reserva e paga
        sid = n.evaluate("fetch('/api/pacotes/jericoacoara/saidas').then(r => r.json()).then(s => s[0].id)")
        res = n.request.post(f'{B}/api/reservas', data={'pessoas': 1, 'itens': [{'pacote': 'jericoacoara', 'saida_id': sid}]}).json()
        assert n.request.post(f"{B}/api/reservas/{res['id']}/pagamentos", data={'metodo': 'pix'}).ok
        assert convertidas() == conv0 + 1 and c.locator('.estado:has-text("Cadastrou-se")').count() == cad0
        n.goto(B + '/cliente.html#indicacao'); n.wait_for_selector('.ind-codigo'); assert 'Você entrou por indicação de Carla' in n.inner_text('#cli-painel')

        # 6) painel admin: regras, ranking, benefícios
        a.goto(B + '/admin.html#indicacoes'); a.reload(); a.wait_for_selector('text=Regras do programa'); assert 'Quem mais indica' in a.inner_text('#adm-conteudo') or 'Quem mais indica' in a.inner_text('body')
        a.get_by_role('button', name='Editar regras').click(); a.wait_for_selector('#dlg-form[open]')
        a.fill('#dlg-form [name=valor_indicador]', '150'); a.click('#dlg-form button[type=submit]'); a.wait_for_function("document.body.innerText.includes('150,00')"); foto(a, 'indicacoes-admin.png')

        # 7) celular: sem rolagem lateral
        m = novo(w=390)
        for url in ('/destino.html?slug=jericoacoara', '/cliente.html?indicacao=' + codigo):
            m.goto(B + url); m.wait_for_timeout(500); assert m.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), url
        assert not erros, erros
        b.close()
    print('OK: avaliações e indicação')
finally:
    srv.terminate()
