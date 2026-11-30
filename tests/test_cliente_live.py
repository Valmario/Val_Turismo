"""Área do cliente com o servidor de verdade: cadastro, recuperação de senha, painel, roteiro, isolamento e integração com a equipe.
Rode da raiz do projeto: python3 -I tests/test_cliente_live.py"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5063, 'http://127.0.0.1:5063'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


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
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))

        # 1) cadastro de uma conta nova: entra direto e vê o painel vazio
        pg.goto(B + '/cliente.html'); pg.wait_for_selector('#form-entrar:visible')
        pg.click('[data-aba=criar]')
        pg.fill('#form-criar [name=nome]', 'Bia Nova'); pg.fill('#form-criar [name=email]', 'bia@valturismo.example')
        pg.fill('#form-criar [name=telefone]', '85988880000'); pg.fill('#form-criar [name=senha]', 'curta')
        pg.click('#form-criar button[type=submit]'); pg.wait_for_function("document.querySelector('#form-criar .reserva-resumo').textContent.length > 0")
        pg.fill('#form-criar [name=senha]', 'BiaSenha2027'); pg.click('#form-criar button[type=submit]')
        pg.wait_for_selector('#cli-area:visible')
        assert 'Bia Nova' in pg.inner_text('#cli-nome') and 'Nenhuma viagem' in pg.inner_text('#cli-painel') or 'ainda não tem viagens' in pg.inner_text('#cli-painel')
        pg.click('#cli-abas >> text=Meu roteiro'); pg.wait_for_function("document.querySelector('#cli-painel').textContent.includes('Quando você tiver uma reserva')")
        pg.click('#cli-abas >> text=Meus dados'); pg.fill('#cli-painel form >> nth=0 >> [name=cidade]', 'Eusébio')
        pg.fill('#cli-painel form >> nth=0 >> [name=telefone]', '85977776666'); pg.click('#cli-painel form >> nth=0 >> button[type=submit]')
        pg.wait_for_function("document.querySelector('#cli-aviso').textContent.includes('atualizados')")
        pg.reload(); pg.wait_for_selector('#cli-area:visible'); pg.click('#cli-abas >> text=Meus dados')
        assert pg.input_value('#cli-painel [name=cidade]') == 'Eusébio' and pg.input_value('#cli-painel [name=telefone]') == '85977776666'
        pg.click('#cli-abas >> text=Atendimento'); pg.fill('#cli-painel [name=mensagem]', 'Quero um roteiro para Gramado em julho.')
        pg.select_option('#cli-painel [name=assunto]', 'duvida'); pg.click('#cli-painel form >> button[type=submit]')
        pg.wait_for_function("document.querySelector('#cli-painel').textContent.includes('Quero um roteiro para Gramado')")
        pg.click('#sair'); pg.wait_for_selector('#form-entrar:visible')

        # 2) recuperação de senha com o código mostrado na tela (modo demonstração)
        pg.click('[data-aba=recuperar]'); pg.fill('#form-recuperar [name=email]', 'bia@valturismo.example'); pg.click('#form-recuperar button[type=submit]')
        pg.wait_for_selector('#form-redefinir:visible')
        codigo = pg.inner_text('#msg-codigo').split('Código: ')[1].strip(); assert len(codigo) == 8
        pg.fill('#form-redefinir [name=codigo]', 'ZZZZZZZZ'); pg.fill('#form-redefinir [name=nova]', 'BiaNova2027'); pg.click('#form-redefinir button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-redefinir .reserva-resumo').textContent.length > 0")
        pg.fill('#form-redefinir [name=codigo]', codigo); pg.click('#form-redefinir button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-entrar .reserva-resumo').textContent.includes('Senha redefinida')")
        pg.fill('#form-entrar [name=email]', 'bia@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'BiaSenha2027'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-entrar .reserva-resumo').textContent.length > 20")  # senha antiga recusada
        pg.fill('#form-entrar [name=senha]', 'BiaNova2027'); pg.click('#form-entrar button[type=submit]'); pg.wait_for_selector('#cli-area:visible')

        # 3) cliente de demonstração: todas as seções do painel
        c = b.new_page(viewport={'width': 1100, 'height': 900}); c.on('pageerror', lambda e: erros.append(str(e)))
        entrar(c, '/cliente.html', 'cliente@valturismo.example', 'Cliente@2026demo', '#cli-area:visible')
        c.wait_for_selector('#cli-painel .conta-reserva')
        esperado = {'Próximas viagens': 'Bora pra Jeri', 'Minhas reservas': 'Reserva #1', 'Meus orçamentos': 'Pedido #1', 'Pagamentos': 'Pix', 'Comprovantes': 'CP-00001',
                    'Vouchers': 'VT00001-001', 'Documentos': 'Orientações de embarque', 'Atendimento': 'extra pequena'}
        for aba, txt in esperado.items():
            c.click(f'#cli-abas >> text={aba}'); c.wait_for_function(f"document.querySelector('#cli-painel').textContent.includes({txt!r})")
        c.click('#cli-abas >> text=Histórico'); c.wait_for_function("document.querySelector('#cli-painel').textContent.includes('concluídas aparecem aqui')")
        c.click('#cli-abas >> text=Comprovantes'); c.click('#cli-painel >> text=Ver comprovante'); c.wait_for_selector('#dlg-texto[open]')
        assert 'sem valor fiscal' in c.inner_text('#dlg-corpo'); c.click('#dlg-fechar')
        c.click('#cli-abas >> text=Meu roteiro'); c.wait_for_selector('#cli-painel .rot-item')
        t = c.inner_text('#cli-painel')
        for parte in ('Jericoacoara', 'Programação diária', 'Dia 1', '06:00', 'Pontos turísticos e endereços', 'Passeios', 'Informações importantes', 'Ponto de encontro'): assert parte in t, parte
        if SHOTS: c.screenshot(path=f'{SHOTS}/cliente-roteiro.png', full_page=True)
        c.click('#cli-abas >> text=Visão geral')
        if SHOTS: c.screenshot(path=f'{SHOTS}/cliente-painel.png', full_page=True)

        # 4) isolamento: a Bia não enxerga nada da Carla; a solicitação da Bia não aparece para a Carla
        pg.reload(); pg.wait_for_selector('#cli-area:visible')
        for aba in ('Minhas reservas', 'Pagamentos', 'Documentos', 'Comprovantes'):
            pg.click(f'#cli-abas >> text={aba}'); pg.wait_for_timeout(300); assert 'Reserva #' not in pg.inner_text('#cli-painel') and 'CP-' not in pg.inner_text('#cli-painel'), aba
        assert pg.evaluate("fetch('/api/cliente/roteiro/1/jericoacoara').then(r => r.status)") == 404
        c.click('#cli-abas >> text=Atendimento'); c.wait_for_timeout(300); assert 'Gramado em julho' not in c.inner_text('#cli-painel')

        # 5) equipe: responde a solicitação da Bia
        e = b.new_page(viewport={'width': 1100, 'height': 900}); e.on('pageerror', lambda x: erros.append(str(x)))
        entrar(e, '/conta.html', 'atendente@valturismo.example', 'Atende@2026demo', '#lista-sol .conta-reserva')
        e.select_option('#filtro-sol [name=status]', 'aberta'); e.wait_for_function("document.querySelector('#lista-sol').textContent.includes('Bia Nova')")
        f = e.locator('#lista-sol .conta-reserva', has_text='Bia Nova').locator('form')
        f.locator('[name=status]').select_option('resolvida'); f.locator('[name=resposta]').fill('Montamos o roteiro e enviamos por aqui.'); f.locator('[type=submit]').click()
        e.wait_for_function("!document.querySelector('#lista-sol').textContent.includes('Bia Nova')")
        pg.click('#cli-abas >> text=Atendimento'); pg.reload(); pg.wait_for_selector('#cli-area:visible'); pg.click('#cli-abas >> text=Atendimento')
        assert 'Montamos o roteiro' in pg.inner_text('#cli-painel') and 'Resolvida' in pg.inner_text('#cli-painel')
        assert 'Abrir minha área' not in e.inner_text('#conta-area')
        # equipe não entra na área do cliente
        e.goto(B + '/cliente.html'); e.wait_for_url('**/conta.html')

        # 6) admin: item do roteiro, documento e desativar cliente
        a = b.new_page(viewport={'width': 1100, 'height': 900}); a.on('pageerror', lambda x: erros.append(str(x)))
        entrar(a, '/conta.html', 'admin@valturismo.example', 'Admin@2026demo', '#lista-pacotes-adm .conta-reserva')
        card = a.locator('#adm-jericoacoara'); card.locator('summary', has_text='Roteiro').click()
        card.get_by_role('button', name='Novo item').click(); a.wait_for_selector('#dlg-serv[open]')
        a.fill('#form-serv [name=dia]', '2'); a.fill('#form-serv [name=horario]', '18:15'); a.select_option('#form-serv [name=tipo]', 'passeio')
        a.fill('#form-serv [name=titulo]', 'Pôr do sol extra (teste)'); a.click('#form-serv button[type=submit]')
        a.wait_for_function("document.querySelector('#adm-jericoacoara').textContent.includes('Pôr do sol extra')")
        a.locator('#adm-serv-documentos summary').click(); a.locator('#adm-serv-documentos').get_by_role('button', name='Novo documento').click(); a.wait_for_selector('#dlg-serv[open]')
        a.fill('#form-serv [name=reserva]', '1'); a.fill('#form-serv [name=titulo]', 'Seguro viagem (demo)'); a.fill('#form-serv [name=conteudo]', 'Apólice fictícia 123.'); a.click('#form-serv button[type=submit]')
        a.wait_for_function("document.querySelector('#lista-servicos-adm').textContent.includes('Seguro viagem (demo)')")
        a.locator('#lista-clientes .conta-reserva', has_text='Davi').get_by_role('button', name='Desativar conta').click()
        a.wait_for_function("document.querySelector('#lista-clientes').textContent.includes('Reativar conta')")
        c.reload(); c.wait_for_selector('#cli-area:visible'); c.click('#cli-abas >> text=Documentos'); c.wait_for_function("document.querySelector('#cli-painel').textContent.includes('Seguro viagem (demo)')")  # espera a aba trocar
        c.click('#cli-abas >> text=Meu roteiro'); c.wait_for_function("document.querySelector('#cli-painel').textContent.includes('Pôr do sol extra')")
        d = b.new_page(); d.goto(B + '/cliente.html'); d.wait_for_selector('#form-entrar:visible')
        d.fill('#form-entrar [name=email]', 'davi@valturismo.example'); d.fill('#form-entrar [name=senha]', 'Cliente@2026demo'); d.click('#form-entrar button[type=submit]')
        d.wait_for_function("document.querySelector('#form-entrar .reserva-resumo').textContent.length > 10")  # conta desativada

        # 7) celular: sem rolagem horizontal, tema escuro
        m = b.new_page(viewport={'width': 375, 'height': 800}); m.on('pageerror', lambda x: erros.append(str(x)))
        entrar(m, '/cliente.html', 'cliente@valturismo.example', 'Cliente@2026demo', '#cli-area:visible')
        m.evaluate("document.documentElement.dataset.tema='escuro'")
        for aba in ('Visão geral', 'Próximas viagens', 'Meu roteiro', 'Atendimento', 'Meus dados', 'Documentos'):
            m.click(f'#cli-abas >> text={aba}'); m.wait_for_timeout(400)
            assert m.evaluate('document.documentElement.scrollWidth') <= 376, (aba, m.evaluate('document.documentElement.scrollWidth'))
        if SHOTS: m.click('#cli-abas >> text=Meu roteiro'); m.wait_for_timeout(500); m.screenshot(path=f'{SHOTS}/cliente-mobile.png', full_page=True)
        assert not erros, erros
        b.close()
    print('OK: área do cliente')
finally:
    srv.terminate()
