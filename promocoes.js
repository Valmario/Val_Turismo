// Área pública de promoções (promocoes.html). Lê /api/promocoes (só campanhas publicadas, listadas e dentro do período); precisa do servidor.
const $ = s => document.querySelector(s);
const no = (tag, props = {}, ...filhos) => { const { dataset, ...resto } = props; const e = Object.assign(document.createElement(tag), resto); Object.assign(e.dataset, dataset); e.append(...filhos); return e; };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const dataBR = iso => new Date(`${iso}T12:00`).toLocaleDateString('pt-BR');
const GRUPOS = [['relampago', 'Ofertas relâmpago'], ['destaque', 'Pacotes em destaque'], ['sazonal', 'Campanhas sazonais'], ['promocao', 'Promoções'], ['cupom', 'Cupons de desconto']];

const raiz = document.documentElement, botaoTema = $('.theme-toggle');
botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});
document.addEventListener('error', e => { if (e.target.tagName === 'IMG') { e.target.alt = ''; e.target.classList.add('falhou'); } }, true);
document.querySelectorAll('a[data-ficticio]').forEach(a => a.addEventListener('click', e => e.preventDefault()));

// Cada campanha conta uma visualização por visita (sessão do navegador); falhar aqui nunca atrapalha a página.
function registrarVistas(ids) {
    let vistas = [];
    try { vistas = JSON.parse(sessionStorage.getItem('camp-vistas') || '[]'); } catch (e) {}
    const novas = ids.filter(i => !vistas.includes(i));
    if (!novas.length) return;
    try { sessionStorage.setItem('camp-vistas', JSON.stringify([...vistas, ...novas])); } catch (e) {}
    fetch('/api/promocoes/visualizacoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids: novas.slice(0, 20) }) }).catch(() => {});
}

function restante(fim) {
    const ms = new Date(`${fim}T23:59:59`) - Date.now();
    if (ms <= 0) return 'Encerrada';
    const d = Math.floor(ms / 864e5), h = Math.floor(ms % 864e5 / 36e5), m = Math.floor(ms % 36e5 / 6e4);
    return `Termina em ${d ? `${d}d ` : ''}${h}h ${String(m).padStart(2, '0')}min`;
}

async function copiar(codigo, botao) {
    try { await navigator.clipboard.writeText(codigo); botao.textContent = 'Copiado!'; }
    catch (e) { botao.textContent = codigo; }  // sem permissão de área de transferência: mostra o código para copiar à mão
    setTimeout(() => { botao.textContent = 'Copiar código'; }, 2000);
}

function cartao(c) {
    const info = [];
    if (c.destino) info.push(`Destino: ${c.destino.nome}`);
    if (c.minimo) info.push(`Para viagens a partir de ${brl(c.minimo)}`);
    if (c.teto) info.push(`Desconto de até ${brl(c.teto)}`);
    if (c.restantes !== null) info.push(c.restantes > 0 ? `Restam ${c.restantes} ${c.restantes === 1 ? 'uso' : 'usos'}` : 'Esgotada');
    const validade = c.tipo === 'relampago' ? no('p', { className: 'camp-fim', textContent: restante(c.fim) }) : no('p', { className: 'camp-fim', textContent: `Válida até ${dataBR(c.fim)}` });
    if (c.tipo === 'relampago') validade.dataset.fim = c.fim;
    const codigo = c.codigo && c.rotulo_desconto && no('div', { className: 'camp-codigo' }, no('code', { textContent: c.codigo }),
        no('button', { type: 'button', className: 'btn-borda', textContent: 'Copiar código', onclick: e => copiar(c.codigo, e.currentTarget) }),
        no('a', { href: `./simulador.html?cupom=${encodeURIComponent(c.codigo)}`, textContent: 'Usar no simulador' }));
    return no('article', { className: 'destino-card camp-card', id: `c-${c.id}` },
        no('div', { className: 'camp-topo', dataset: { cor: c.banner_cor } }, no('span', { className: 'camp-selo', textContent: c.tipo_rotulo }), no('strong', { textContent: c.rotulo_desconto || 'Em destaque' })),
        c.pacote ? no('div', { className: 'destino-foto' }, c.pacote.capa ? no('img', { src: `./${c.pacote.capa}`, alt: '', loading: 'lazy' }) : no('div', { className: 'destino-sem-foto', textContent: c.pacote.destino })) : '',
        no('div', { className: 'destino-info' },
            no('h3', {}, c.pacote ? no('a', { href: `./index.html?q=${encodeURIComponent(c.pacote.destino)}#pacotes`, textContent: c.titulo }) : c.titulo),
            no('p', { textContent: c.descricao }),
            ...(c.pacote ? [no('p', { className: 'destino-local', textContent: `${c.pacote.nome} · ${c.pacote.destino} · ${c.pacote.dias} dias / ${c.pacote.noites} noites · a partir de ${brl(c.pacote.preco)}` })] : []),
            ...info.map(t => no('p', { className: 'camp-info', textContent: t })), validade, ...(codigo ? [codigo] : [])));
}

let todas = [];
const filtros = $('#camp-filtros');
const destinoDe = c => c.destino || (c.pacote && { slug: c.pacote.destino_slug, nome: c.pacote.destino });

function desenhar() {
    const tipo = filtros.tipo.value, destino = filtros.destino.value;
    const lista = todas.filter(c => (!tipo || c.tipo === tipo) && (!destino || destinoDe(c)?.slug === destino));
    $('#camp-total').textContent = lista.length ? `${lista.length} ${lista.length === 1 ? 'campanha ativa' : 'campanhas ativas'}.` : todas.length ? 'Nenhuma campanha com esses filtros.' : 'Nenhuma promoção ativa neste momento. Volte em breve!';
    $('#camp-grupos').replaceChildren(...GRUPOS.map(([t, nome]) => [nome, lista.filter(c => c.tipo === t)]).filter(([, l]) => l.length)
        .map(([nome, l]) => no('section', { className: 'camp-grupo' }, no('h2', { textContent: nome }), no('div', { className: 'list-destinos' }, ...l.map(cartao)))));
    registrarVistas(lista.map(c => c.id));
    const alvo = location.hash && document.querySelector(location.hash.replace(/[^#\w-]/g, ''));
    if (alvo) { alvo.classList.add('camp-alvo'); alvo.scrollIntoView({ block: 'center' }); }
}
filtros.addEventListener('change', desenhar);
filtros.addEventListener('reset', () => setTimeout(desenhar));
setInterval(() => document.querySelectorAll('[data-fim]').forEach(p => { p.textContent = restante(p.dataset.fim); }), 30000);

(async () => {
    try {
        const r = await fetch('/api/promocoes');
        if (!(r.headers.get('content-type') || '').includes('json')) throw new Error();
        todas = await r.json();
    } catch (e) { $('#camp-erro').textContent = 'As promoções precisam do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.'; return; }
    const tipos = new Map(todas.map(c => [c.tipo, c.tipo_rotulo])), destinos = new Map(todas.map(destinoDe).filter(Boolean).map(d => [d.slug, d.nome]));
    filtros.tipo.append(...GRUPOS.filter(([t]) => tipos.has(t)).map(([t]) => new Option(tipos.get(t), t)));
    filtros.destino.append(...[...destinos].sort((a, b) => a[1].localeCompare(b[1])).map(([slug, nome]) => new Option(nome, slug)));
    desenhar();
})();
