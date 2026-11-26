"""Propostas comerciais com o servidor de verdade: lista, nova proposta, status, PDF, conversão em reserva, fases e celular.
Rode da raiz do projeto: python3 -I tests/test_propostas_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5069, 'http://127.0.0.1:5069'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def entrar(pg, email, senha, hash_='orcamentos'):
    pg.goto(f'{B}/admin.html#{hash_}'); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.fill('#form-entrar [name=senha]', senha); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector('.adm-tabela')


def linhas(pg):
    return pg.locator('.adm-secao tbody tr').count()


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}, accept_downloads=True); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e))); pg.on('dialog', lambda d: d.accept('Preço acima do orçado'))
        entrar(pg, 'atendente@valturismo.example', 'Atende@2026demo')

        # 1) lista com indicadores dos seis status e as quatro fases explicadas
        topo = pg.inner_text('.adm-secao')
        for parte in ('Em elaboração', 'Enviado', 'Em negociação', 'Aprovado', 'Recusado', 'Expirado', 'Taxa de aprovação', 'Solicitação (pedido do cliente)', 'Contratação confirmada'): assert parte in topo, parte
        n0 = linhas(pg); assert n0 == 14
        pg.select_option('.adm-barra-ferramentas select', 'expirado'); pg.wait_for_timeout(500); assert linhas(pg) == 2
        pg.select_option('.adm-barra-ferramentas select', ''); pg.wait_for_timeout(500)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/propostas-lista.png', full_page=True)

        # 2) nova proposta: o total muda ao vivo e o desconto entra na conta
        pg.click('text=Nova proposta'); pg.wait_for_selector('#dlg-proposta[open]')
        pg.select_option('#dlg-proposta [name=destino]', index=1)
        pg.wait_for_function("document.querySelector('#dlg-proposta [name=pacote]').options.length > 1"); pg.select_option('#dlg-proposta [name=pacote]', index=1)
        pg.wait_for_selector('#dlg-proposta .adm-item-linha')  # o pacote escolhido vira a primeira linha de valores
        pg.fill('#dlg-proposta [name=adultos]', '2'); pg.fill('#dlg-proposta .adm-item-linha [name=quantidade]', '2'); pg.fill('#dlg-proposta .adm-item-linha [name=valor_unitario]', '1000')
        pg.click('text=Adicionar item'); l2 = pg.locator('#dlg-proposta .adm-item-linha').nth(1)
        l2.locator('[name=descricao]').fill('Passeio de buggy'); l2.locator('[name=valor_unitario]').fill('100'); l2.locator('[name=categoria]').select_option('passeio')
        pg.fill('#dlg-proposta [name=desconto_percentual]', '10'); pg.fill('#dlg-proposta [name=passeios]', 'Buggy\nPôr do sol')
        assert 'total R$ 1.890,00' in pg.inner_text('.adm-total-ao-vivo').replace('\xa0', ' '), pg.inner_text('.adm-total-ao-vivo')
        pg.fill('#dlg-proposta [name=validade]', '2020-01-01'); pg.click('#dlg-proposta button[type=submit]')
        pg.wait_for_function("document.querySelector('#dlg-proposta .reserva-resumo').textContent.includes('validade')")  # erros aparecem sem fechar a janela
        validade = pg.evaluate("new Date(Date.now() + 10 * 864e5).toISOString().slice(0, 10)"); pg.fill('#dlg-proposta [name=validade]', validade)
        pg.click('#dlg-proposta button[type=submit]'); pg.wait_for_selector('.adm-fases'); assert 'PRO-' in pg.inner_text('.adm-secao h3') and 'Em elaboração' in pg.inner_text('.adm-secao h3')
        assert pg.locator('.adm-fases li.feito').count() == 1 and 'R$ 1.890,00' in pg.inner_text('.adm-total').replace('\xa0', ' ')
        assert 'Criada' in pg.inner_text('.adm-historico')

        # 3) status: enviar, negociar, aprovar; cada passo entra no histórico
        pg.click('button:has-text("Marcar como enviada")'); pg.wait_for_selector('h3 .adm-selo:has-text("Enviado")')
        pg.click('button:has-text("Em negociação")'); pg.wait_for_selector('h3 .adm-selo:has-text("Em negociação")')
        pg.click('button:has-text("Editar")'); pg.wait_for_selector('#dlg-proposta[open]'); pg.fill('#dlg-proposta [name=desconto_percentual]', '20'); pg.click('#dlg-proposta button[type=submit]')
        pg.wait_for_function("document.querySelector('.adm-historico').textContent.includes('Desconto: 10% → 20%')")
        assert 'R$ 1.680,00' in pg.inner_text('.adm-total').replace('\xa0', ' ')
        pg.click('button:has-text("Aprovar")'); pg.wait_for_selector('h3 .adm-selo:has-text("Aprovado")')
        assert pg.locator('button:has-text("Editar")').count() == 0 and pg.locator('button:has-text("Excluir")').count() == 0  # aprovada não edita; atendente não exclui
        if SHOTS: pg.screenshot(path=f'{SHOTS}/propostas-detalhe.png', full_page=True)

        # 4) PDF com a identidade da agência
        with pg.expect_download() as d: pg.click('button:has-text("Baixar PDF")')
        arq = d.value.path(); dados = open(arq, 'rb').read(); assert dados.startswith(b'%PDF') and d.value.suggested_filename.startswith('PRO-')

        # 5) converter em reserva: fase Reserva, botão some, a reserva nasce pendente com o total negociado
        pg.click('button:has-text("Converter em reserva")'); pg.wait_for_selector('button:has-text("Ver reserva")')
        assert pg.locator('.adm-fases li.feito').count() == 2 and pg.locator('button:has-text("Converter em reserva")').count() == 0
        pg.click('button:has-text("Ver reserva")'); pg.wait_for_selector('th:has-text("Fase")')
        assert 'Reserva' in pg.inner_text('.adm-secao tbody tr:first-child') and 'R$ 1.680,00' in pg.inner_text('.adm-secao tbody tr:first-child').replace('\xa0', ' ') and pg.locator('tbody tr:first-child button:has-text("Proposta")').count() == 1
        assert 'Contratação confirmada' in pg.inner_text('.adm-secao tbody')  # as propostas de demonstração já contratadas
        pg.click('tbody tr:first-child button:has-text("Proposta")'); pg.wait_for_selector('.adm-fases')

        # 6) solicitação → proposta: o pedido vira "Em contato" e a proposta nasce com os dados dele
        pg.click('.adm-abas button[data-k=solicitacoes]'); pg.wait_for_selector('button:has-text("Criar proposta")')
        pg.locator('button:has-text("Criar proposta")').first.click(); pg.wait_for_selector('#dlg-proposta[open]')
        assert pg.locator('#dlg-proposta [name=cliente_id]').input_value() != ''
        pg.click('#dlg-proposta button:has-text("Cancelar")')

        # 7) administrador exclui proposta que não virou reserva
        a = b.new_page(viewport={'width': 1280, 'height': 900}); a.on('pageerror', lambda e: erros.append(str(e))); a.on('dialog', lambda d: d.accept())
        entrar(a, 'admin@valturismo.example', 'Admin@2026demo'); a.click('tbody tr:nth-child(2) a'); a.wait_for_selector('.adm-fases')
        a.click('button:has-text("Excluir")'); a.wait_for_selector('.adm-barra-ferramentas'); assert linhas(a) == 14

        # 8) celular: sem rolagem horizontal na lista, no detalhe e no editor
        m = b.new_page(viewport={'width': 375, 'height': 800}); m.on('pageerror', lambda e: erros.append(str(e)))
        entrar(m, 'admin@valturismo.example', 'Admin@2026demo'); m.evaluate("document.documentElement.dataset.tema = 'escuro'")
        assert m.evaluate('document.documentElement.scrollWidth') <= 376
        m.click('tbody tr:first-child a'); m.wait_for_selector('.adm-fases'); assert m.evaluate('document.documentElement.scrollWidth') <= 376
        m.click('button:has-text("Editar")') if m.locator('button:has-text("Editar")').count() else None
        if m.locator('#dlg-proposta[open]').count(): assert m.evaluate("document.querySelector('#dlg-proposta').scrollWidth") <= 376
        assert not erros, erros
        b.close()
    print('OK: propostas')
finally:
    srv.terminate()
