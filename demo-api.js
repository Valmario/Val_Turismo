// Painel sem servidor (GitHub Pages ou arquivo aberto direto): responde às chamadas /api/ do admin.js com dados fictícios gravados em
// admin-demo-dados.js (tools/gravar_demo.py). O login aceita só as contas de demonstração e nada é gravado: escritas são recusadas com aviso.
// Com o servidor no ar (/api/saude responde), este arquivo não faz nada.
(() => {
    const real = window.fetch.bind(window);
    const CONTAS = { 'admin@valturismo.example': ['Admin@2026demo', 'admin'], 'atendente@valturismo.example': ['Atende@2026demo', 'atendente'] };
    let modo = null, dados = null;
    const emDemo = () => modo ??= real('/api/saude').then(r => r.ok, () => false).then(async ok => {
        if (ok) return false;
        await new Promise(fim => document.head.append(Object.assign(document.createElement('script'), { src: './admin-demo-dados.js', onload: fim, onerror: fim })));
        dados = window.ADMIN_DEMO;
        const aviso = document.createElement('p');
        aviso.className = 'adm-demo-aviso'; aviso.setAttribute('role', 'note');
        aviso.innerHTML = '<strong>Modo demonstração.</strong> Dados fictícios, só para navegar: nada é salvo. Contas: <code>admin@valturismo.example</code> / <code>Admin@2026demo</code> (administrador) ou <code>atendente@valturismo.example</code> / <code>Atende@2026demo</code> (equipe).';
        document.body.prepend(aviso);
        return !!dados;
    });
    const resposta = (corpo, status = 200) => new Response(JSON.stringify(corpo), { status, headers: { 'Content-Type': 'application/json' } });
    const erro = (status, codigo, mensagem) => resposta({ erro: { codigo, mensagem } }, status);
    const papel = () => { try { return sessionStorage.getItem('demoPapel'); } catch (e) { return null; } };

    window.fetch = async (url, opcoes = {}) => {
        if (typeof url !== 'string' || !url.startsWith('/api/') || !(await emDemo())) return real(url, opcoes);
        const caminho = url.slice(4), metodo = (opcoes.method || 'GET').toUpperCase();
        if (caminho === '/auth/login' && metodo === 'POST') {
            const { email, senha } = JSON.parse(opcoes.body || '{}'), conta = CONTAS[(email || '').trim().toLowerCase()];
            if (!conta || conta[0] !== senha) return erro(401, 'credenciais_invalidas', 'E-mail ou senha incorretos. Use uma das contas de demonstração mostradas no topo da página.');
            try { sessionStorage.setItem('demoPapel', conta[1]); } catch (e) { /* sem armazenamento: o login não persiste */ }
            return resposta({ ok: true });
        }
        if (caminho === '/auth/logout') { try { sessionStorage.removeItem('demoPapel'); } catch (e) { /* nada a limpar */ } return resposta({ ok: true }); }
        if (!papel()) return erro(401, 'nao_autenticado', 'Entre com uma conta da equipe.');
        if (caminho === '/painel/menu') return resposta(dados.menus[papel()]);
        if (metodo !== 'GET') return erro(403, 'demonstracao', 'Na demonstração online as alterações não são salvas. Para testar o cadastro de verdade, rode o servidor local (python -m backend.run).');
        const achado = dados.get[caminho] ?? dados.get[caminho.split('?')[0]];
        return achado !== undefined ? resposta(achado) : erro(404, 'indisponivel', 'Esta tela não está disponível na demonstração online.');
    };
})();
