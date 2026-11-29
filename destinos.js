// Catálogo (destinos.html) e página de cada destino (destino.html?slug=...).
// Os dados vêm da API (/api/destinos). Sem o servidor, usa a cópia demonstrativa de destinos-dados.js.
const $ = s => document.querySelector(s);
const no = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const semAcento = t => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

const CATEGORIAS = { praias: 'Praias', serras: 'Serras', natureza: 'Natureza', aventura: 'Aventura', cultural: 'Turismo cultural', romantico: 'Viagens românticas', familia: 'Viagens em família', urbano: 'Cidades e capitais', ilhas: 'Ilhas' };
const REGIOES = { norte: 'Norte', nordeste: 'Nordeste', 'centro-oeste': 'Centro-Oeste', sudeste: 'Sudeste', sul: 'Sul', internacional: 'Internacional',
    'america-do-sul': 'América do Sul', europa: 'Europa', 'america-do-norte': 'América do Norte', 'america-central': 'América Central', asia: 'Ásia', africa: 'África', oceania: 'Oceania' };
const AREAS = { '': 'Todos os destinos', nacional: 'Destinos nacionais', internacional: 'Destinos internacionais' };
const POR_PAGINA = 36;
const TRANSPORTE = { aviao: 'Aéreo', translado: 'Translado', local: 'Transporte local' };
const PIN = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>';

// Tema claro/escuro (o tema inicial já foi aplicado no <head>).
const raiz = document.documentElement, botaoTema = $('.theme-toggle');
botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});

// Fotos que não carregam viram um fundo liso em vez do texto alternativo solto.
document.addEventListener('error', e => { if (e.target.tagName === 'IMG') { e.target.alt = ''; e.target.classList.add('falhou'); } }, true);

// API primeiro; se o servidor não existir (arquivo aberto direto, GitHub Pages), usa a cópia demonstrativa.
// Resposta JSON da API (inclusive 404) vale; qualquer outra coisa cai na cópia.
async function ler(caminho, reserva) {
    try {
        const r = await fetch(`/api${caminho}`);
        if ((r.headers.get('content-type') || '').includes('json')) return r.ok ? await r.json() : null;
    } catch (e) { /* sem servidor */ }
    return reserva(window.DESTINOS_DEMO || []);
}

const local = d => [d.cidade, d.estado, d.pais].filter((v, i, a) => v && a.indexOf(v) === i).join(', ');
const pLocal = d => { const p = no('p', { className: 'destino-local' }); p.innerHTML = PIN; p.append(local(d)); return p; };
const tags = d => no('p', { className: 'destino-tags' }, ...d.categorias.map(c => no('span', { textContent: CATEGORIAS[c] || c })));
const capa = (d, alt = '', lazy = true) => d.capa ? no('img', { src: `./${d.capa}`, alt, ...(lazy && { loading: 'lazy' }) }) : no('div', { className: 'destino-sem-foto', textContent: d.nome });

// ---------- catálogo ----------
async function catalogo() {
    const dados = await ler('/destinos', todos => todos) || [];
    const form = $('#filtros-destinos'), chips = $('#categorias');
    const url = new URLSearchParams(location.search);
    let categoria = CATEGORIAS[url.get('categoria')] ? url.get('categoria') : '', area = AREAS[url.get('area')] ? url.get('area') : '', limite = POR_PAGINA;
    const daArea = d => !area || (area === 'nacional') === (d.pais === 'Brasil');

    const unicos = (lista, f) => [...new Set(lista.map(f).filter(Boolean))];
    const opcoes = (select, valores, todos, rotulo = v => v) => {
        const atual = select.value;
        select.replaceChildren(new Option(todos, ''), ...valores.map(v => new Option(rotulo(v), v)));
        select.value = valores.includes(atual) ? atual : '';
    };
    const noFiltro = (d, f) => (!f.regiao || d.regiao_geo === f.regiao) && (!f.pais || d.pais === f.pais) && (!f.estado || d.estado === f.estado);

    const areas = $('#areas');
    areas.append(...Object.entries(AREAS).map(([v, t]) => no('button', { type: 'button', className: 'filtro', textContent: t, onclick: () => { area = v; limite = POR_PAGINA; desenhar(); } })));
    chips.append(...[['', 'Todas'], ...Object.entries(CATEGORIAS)].map(([v, t]) =>
        no('button', { type: 'button', className: 'filtro', textContent: t, onclick: () => { categoria = v; limite = POR_PAGINA; desenhar(); } })));

    function desenhar() {
        // região e país reduzem as opções de estado; cada lista só mostra o que existe no catálogo
        const base = dados.filter(daArea);
        opcoes(form.regiao, Object.keys(REGIOES).filter(r => base.some(d => d.regiao_geo === r)), 'Todas as regiões', r => REGIOES[r]);
        opcoes(form.pais, unicos(base.filter(d => !form.regiao.value || d.regiao_geo === form.regiao.value), d => d.pais).sort((a, b) => a.localeCompare(b, 'pt-BR')), 'Todos os países');
        opcoes(form.estado, unicos(base.filter(d => noFiltro(d, { regiao: form.regiao.value, pais: form.pais.value })), d => d.estado).sort((a, b) => a.localeCompare(b, 'pt-BR')), form.pais.value && form.pais.value !== 'Brasil' ? 'Todas as províncias e estados' : 'Todos os estados');
        const f = { regiao: form.regiao.value, pais: form.pais.value, estado: form.estado.value };
        const termo = semAcento(form.q.value.trim());
        const lista = base.filter(d => noFiltro(d, f) && (!categoria || d.categorias.includes(categoria)) &&
            (!termo || semAcento([d.nome, d.cidade, d.estado, d.pais, d.continente, ...d.pontos, ...d.atracoes].join(' ')).includes(termo)));
        areas.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(Object.keys(AREAS)[i] === area)));
        chips.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String((i ? Object.keys(CATEGORIAS)[i - 1] : '') === categoria)));
        $('#destinos-total').textContent = `${lista.length} ${lista.length === 1 ? 'destino' : 'destinos'}`;
        $('#destinos-vazio').hidden = lista.length > 0;
        $('#lista-destinos').replaceChildren(...lista.slice(0, limite).map(cartao));
        const mais = $('#destinos-mais');
        mais.hidden = lista.length <= limite;
        mais.textContent = `Mostrar mais destinos (${Math.min(POR_PAGINA, lista.length - limite)} de ${lista.length - limite} restantes)`;
        mais.onclick = () => { limite += POR_PAGINA; desenhar(); };
        const p = new URLSearchParams(Object.entries({ q: form.q.value.trim(), ...f, categoria, area }).filter(([, v]) => v));
        history.replaceState(null, '', p.size ? `?${p}` : location.pathname);
    }

    const cartao = d => no('article', { className: 'destino-card' },
        no('div', { className: 'destino-foto' }, capa(d), ...(d.destaque ? [no('span', { className: 'destino-destaque', textContent: 'Destaque' })] : [])),
        no('div', { className: 'destino-info' },
            no('h3', {}, no('a', { href: `./destino.html?slug=${d.slug}`, textContent: d.nome })),
            pLocal(d), tags(d),
            ...(d.duracao ? [no('p', { className: 'destino-duracao', textContent: `Duração sugerida: ${d.duracao}` })] : []),
            no('p', { className: 'destino-preco', textContent: d.n_pacotes ? `A partir de ${brl(d.preco_a_partir)} · ${d.n_pacotes} ${d.n_pacotes === 1 ? 'pacote' : 'pacotes'}` : 'Pacotes em breve' }),
            no('a', { className: 'destino-mapa-link', href: `./mapa.html?destino=${d.slug}`, textContent: 'Ver no mapa' })));

    form.addEventListener('input', () => { limite = POR_PAGINA; desenhar(); });
    form.addEventListener('reset', () => { categoria = ''; area = ''; limite = POR_PAGINA; setTimeout(desenhar); });
    form.addEventListener('submit', e => e.preventDefault());
    form.q.value = url.get('q') || '';
    ['regiao', 'pais', 'estado'].forEach(k => { form[k].append(new Option('', url.get(k) || '')); form[k].value = url.get(k) || ''; });
    desenhar();
}

// ---------- página do destino ----------
async function pagina() {
    const slug = new URLSearchParams(location.search).get('slug') || '';
    const d = await ler(`/destinos/${encodeURIComponent(slug)}`, todos => {
        const x = todos.find(o => o.slug === slug);
        if (x) x.relacionados = todos.filter(o => o.slug !== slug).map(o => [3 * (!!x.uf && o.uf === x.uf) + 2 * (o.pais === x.pais) + (o.continente === x.continente) + 2 * o.categorias.filter(c => x.categorias.includes(c)).length, o])
            .filter(([p]) => p > 0).sort((a, b) => b[0] - a[0] || a[1].nome.localeCompare(b[1].nome, 'pt-BR')).slice(0, 4).map(([, o]) => o);
        return x || null;
    });
    const aviso = $('#destino-aviso');
    if (!d) {
        document.title = 'Destino não encontrado | Val Turismos';
        aviso.replaceChildren('Não encontramos este destino. ', no('a', { href: './destinos.html', textContent: 'Ver todos os destinos' }));
        return;
    }
    document.title = `${d.nome} | Val Turismos`;
    const secao = (titulo, ...conteudo) => no('section', { className: 'destino-secao' }, no('h2', { textContent: titulo }), ...conteudo);
    const lista = (itens, classe) => no('ul', { className: `destino-lista ${classe}` }, ...itens.map(i => no('li', { textContent: i })));
    const lat = d.latitude, lon = d.longitude;

    const legenda = n => (d.legendas || [])[n] || (n ? `${d.nome}, foto ${n}` : `Foto de ${d.nome}`);  // texto alternativo descritivo quando o destino tem legendas
    const galeria = no('div', { className: 'destino-galeria' }, ...d.galeria.map((src, i) => no('button', { type: 'button', ariaLabel: `Ampliar foto ${i + 1} de ${d.galeria.length}`,
        onclick: () => { const lb = $('#lightbox'); lb.querySelector('img').src = `./${src}`; lb.querySelector('img').alt = legenda(i + 1); lb.showModal(); } },
        no('img', { src: `./${src}`, alt: legenda(i + 1), loading: 'lazy' }))));

    const pacotes = d.pacotes.length ? no('div', { className: 'destino-pacotes' }, ...d.pacotes.map(p =>
        no('a', { className: 'destino-pacote', href: `./index.html?q=${encodeURIComponent(d.nome)}#pacotes` },
            no('strong', { textContent: p.nome }),
            no('span', { textContent: `${p.dias} dias / ${p.noites} noites · ${TRANSPORTE[p.transporte] || p.transporte}` }),
            no('span', { className: 'destino-pacote-preco', textContent: `${brl(p.preco)} por pessoa` }),
            no('span', { className: 'destino-pacote-ver', textContent: 'Ver pacote ›' }))))
        : no('p', { textContent: 'Ainda não há pacotes publicados para este destino. Peça um orçamento na página inicial.' });

    const hero = no('header', { className: 'destino-hero' }, capa(d, legenda(0), false),
        no('div', { className: 'flex-container destino-hero-texto' },
            no('a', { href: './destinos.html', textContent: '‹ Todos os destinos' }),
            no('h1', { textContent: d.nome }),
            pLocal(d), tags(d),
            no('p', { className: 'destino-acoes' }, no('a', { className: 'btn', href: `./index.html?orcar=${encodeURIComponent(d.slug)}&nome=${encodeURIComponent(d.nome)}`, textContent: 'Solicitar informações ou orçamento' }))));

    const corpo = no('div', { className: 'flex-container destino-corpo' },
        ...(d.publicado ? [] : [no('p', { className: 'aviso-demo', role: 'status', textContent: 'Rascunho: só o administrador vê esta página até ela ser publicada.' })]),
        no('p', { className: 'aviso-demo', textContent: 'Informações demonstrativas, escritas para o projeto de estudo. Não vêm de fonte oficial.' }),
        secao('Sobre o destino', no('p', { textContent: d.descricao })),
        secao('Fotografias', d.galeria.length ? galeria : no('p', { className: 'destino-sem-galeria', textContent: 'As fotografias deste destino ainda serão incluídas.' })),
        no('div', { className: 'destino-duas' }, secao('Pontos turísticos', lista(d.pontos, 'pino')), secao('Principais atrações', lista(d.atracoes, 'ok'))),
        secao('Melhor época para visitar', no('p', { className: 'destino-epoca', textContent: d.melhor_epoca })),
        ...(d.duracao || d.experiencia ? [secao('Para planejar', no('dl', { className: 'destino-local-dl' }, ...[['Duração recomendada', d.duracao], ['Tipo de experiência', d.experiencia]].filter(([, v]) => v).flatMap(([k, v]) => [no('dt', { textContent: k }), no('dd', { textContent: v })]))) ] : []),
        secao('Sugestões de passeios', lista(d.passeios, 'passeios')),
        secao('Localização',
            no('dl', { className: 'destino-local-dl' }, ...[['Cidade', d.cidade], ['Estado ou província', d.estado], ['País', d.pais], ['Continente', d.pais === 'Brasil' ? '' : d.continente],
                ['Coordenadas', `${lat.toFixed(4)}, ${lon.toFixed(4)} (aproximadas)`]].filter(([, v]) => v).flatMap(([k, v]) => [no('dt', { textContent: k }), no('dd', { textContent: v })])),
            no('a', { className: 'btn-borda', target: '_blank', rel: 'noopener', textContent: 'Ver no mapa (abre o OpenStreetMap)',
                href: `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=11/${lat}/${lon}` })),
        secao('Mapa do destino', no('div', { id: 'mapa-destino' })),
        secao('Avaliações de clientes', no('div', { id: 'avaliacoes-destino' }, no('p', { textContent: 'Carregando avaliações...' }))),
        ...(d.relacionados?.length ? [secao('Destinos relacionados', no('div', { className: 'destino-relacionados' }, ...d.relacionados.map(r => no('a', { className: 'destino-rel', href: `./destino.html?slug=${r.slug}` },
            no('strong', { textContent: r.nome }), no('span', { textContent: local(r) }), no('span', { className: 'destino-rel-cats', textContent: r.categorias.map(c => CATEGORIAS[c] || c).join(' · ') })))))] : []),
        secao('Pacotes relacionados', pacotes));
    $('#destino').replaceChildren(hero, corpo);
    aviso.hidden = true;
    $('#destino').hidden = false;
    if (window.ValMapa) ValMapa.montar($('#mapa-destino'), { destino: d.slug, regiao: false, altura: 420 });
    avaliacoes(d);

    const lb = $('#lightbox');
    $('#fechar-foto').addEventListener('click', () => lb.close());
    lb.addEventListener('click', e => { if (e.target === lb) lb.close(); });
}

const estrelas = n => '★'.repeat(Math.round(n)) + '☆'.repeat(5 - Math.round(n));
// Avaliações aprovadas pela equipe; o servidor só entrega as publicadas, com nome e inicial do autor.
async function avaliacoes(d) {
    const alvo = $('#avaliacoes-destino');
    let j;
    try { j = await (await fetch(`/api/destinos/${encodeURIComponent(d.slug)}/avaliacoes`)).json(); } catch (e) { j = null; }
    if (!j || j.total === undefined) { alvo.replaceChildren(no('p', { textContent: 'Não foi possível carregar as avaliações agora.' })); return; }
    if (!j.total) { alvo.replaceChildren(no('p', { textContent: 'Este destino ainda não tem avaliações. Quem viajar e concluir a viagem poderá avaliar na área do cliente.' })); return; }
    const asp = [['hospedagem', 'Hospedagem'], ['atendimento', 'Atendimento'], ['passeios', 'Passeios']].filter(([k]) => j.aspectos[k] !== null);
    const topo = no('div', { className: 'dest-aval-topo' },
        no('div', {}, no('div', { className: 'dest-aval-nota', textContent: j.media.toFixed(1).replace('.', ',') }), no('div', { className: 'estrelas-txt', ariaLabel: `Nota média ${j.media} de 5`, textContent: estrelas(j.media) }), no('small', { textContent: `${j.total} ${j.total > 1 ? 'avaliações' : 'avaliação'}` })),
        no('div', { className: 'dest-aval-barras' }, ...Object.entries(j.distribuicao).map(([n, q]) => no('div', {}, no('span', { textContent: `${n} ★` }), no('i', {}, Object.assign(no('b'), { style: `width:${100 * q / j.total}%` })), no('span', { textContent: q })))),
        asp.length ? no('ul', { className: 'destino-lista ok' }, ...asp.map(([k, r]) => no('li', { textContent: `${r}: ${String(j.aspectos[k]).replace('.', ',')} de 5` }))) : '');
    const itens = j.avaliacoes.map(a => no('article', { className: 'dest-aval-item' },
        no('p', {}, no('strong', { textContent: `${a.autor} ` }), no('span', { className: 'estrelas-txt', ariaLabel: `${a.nota} de 5`, textContent: estrelas(a.nota) }), no('small', { textContent: `  ${a.pacote} · ${new Date(a.data + 'T12:00').toLocaleDateString('pt-BR')}` })),
        no('p', { textContent: a.comentario }),
        a.fotos.length ? no('div', { className: 'av-fotos' }, ...a.fotos.map(u => no('img', { src: u, alt: `Foto enviada por ${a.autor} após a viagem`, loading: 'lazy' }))) : ''));
    alvo.replaceChildren(topo, ...itens, no('small', { textContent: 'Avaliações de clientes com viagem concluída, revisadas pela equipe antes de aparecerem aqui (dados demonstrativos).' }));
}

(async () => { try { await ($('#catalogo') ? catalogo() : pagina()); } catch (e) { const a = $('#destino-aviso'); if (a) a.textContent = 'Não foi possível carregar o destino.'; console.error(e); } })();

document.querySelectorAll('a[data-ficticio]').forEach(a => a.addEventListener('click', e => e.preventDefault()));
