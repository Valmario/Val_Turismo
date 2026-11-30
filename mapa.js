// Mapa interativo (DEMONSTRATIVO) com Leaflet (vendor/leaflet, código aberto) e blocos do OpenStreetMap.
// ValMapa.montar(elemento, { destino, regiao, altura }) é usado por mapa.html, destino.html e "Meu roteiro". Sem internet o mapa-base não carrega:
// aí aparece um contorno esquemático do Brasil e os pontos continuam clicáveis.
(function () {
    const no = (tag, props = {}, ...filhos) => { const { dataset, ...resto } = props; const e = Object.assign(document.createElement(tag), resto); Object.assign(e.dataset, dataset); e.append(...filhos); return e; };
    const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
    const BRASIL = [[-51.6, 4.3], [-50, 1.8], [-50.2, -.2], [-48.5, -.7], [-46, -1], [-44.5, -2.4], [-42, -2.8], [-40, -2.9], [-38.5, -3.7], [-37.2, -4.5], [-35.2, -5.3], [-34.8, -7], [-34.9, -8.2], [-35.5, -9.2],
        [-36.5, -10.5], [-37.2, -11.5], [-38.5, -13], [-39, -15], [-39.2, -17.5], [-40, -19.8], [-40.9, -21.8], [-41.8, -22.8], [-43.2, -23], [-45, -23.6], [-46.8, -24.5], [-48.5, -26], [-48.6, -28], [-50, -30],
        [-51.5, -32], [-53.4, -33.7], [-53.5, -32.5], [-55.5, -30.5], [-57.6, -30.2], [-56, -28.2], [-54.5, -27], [-53.7, -25.7], [-54.6, -24], [-55.4, -23], [-57.6, -22.2], [-58.2, -20.2], [-57.9, -17.5],
        [-58.5, -16.3], [-60.2, -15], [-60.2, -13.5], [-62, -12], [-65.4, -10.4], [-68, -11], [-70.6, -11], [-72.8, -9.5], [-73.8, -7.3], [-72, -5], [-70, -4.2], [-69.5, -1.5], [-69.9, 1], [-67, 1.8],
        [-65, 1.2], [-64, 2.5], [-60.5, 5.2], [-59.8, 2.7], [-58, 1.5], [-56, 2], [-54, 2.2], [-52.5, 2.5]].map(([lo, la]) => [la, lo]);

    async function ler(caminho) {
        let r;
        try { r = await fetch(`/api${caminho}`); } catch (e) { throw new Error('Não consegui falar com o servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.'); }
        if (!(r.headers.get('content-type') || '').includes('json')) throw new Error('O mapa precisa do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.');
        const d = await r.json();
        if (!r.ok) throw new Error(d.erro?.mensagem || 'Erro inesperado.');
        return d;
    }

    async function montar(alvo, { destino = null, regiao = true, altura = 460 } = {}) {
        if (!window.L) { alvo.replaceChildren(no('p', { className: 'mapa-erro', textContent: 'A biblioteca do mapa (Leaflet) não carregou.' })); return; }
        let dados;
        try { dados = await ler(`/mapa${destino ? `?destino=${encodeURIComponent(destino)}` : ''}`); }
        catch (e) { alvo.replaceChildren(no('p', { className: 'mapa-erro', role: 'alert', textContent: e.message })); return; }
        const cat = Object.fromEntries(dados.categorias.map(c => [c.id, c]));
        const marcadores = new Map(), botoes = new Map();
        let selecionado = null, reqDetalhe = 0;

        // ---- filtros ----
        const chips = dados.categorias.filter(c => c.total).map(c => no('label', { className: 'mapa-chip' }, no('input', { type: 'checkbox', name: 'cat', value: c.id, defaultChecked: true }),
            no('span', { textContent: `${c.icone} ${c.nome} (${c.total})` })));
        const selRegiao = no('select', { name: 'regiao' }, new Option('Todas as regiões', ''), ...dados.regioes.filter(r => r.total).map(r => new Option(`${r.nome} (${r.total})`, r.id)));
        const busca = no('input', { type: 'search', name: 'q', placeholder: 'Nome do lugar', maxLength: 60, autocomplete: 'off' });
        const form = no('form', { className: 'mapa-filtros destinos-filtros', ariaLabel: 'Filtros do mapa' },
            no('fieldset', { className: 'mapa-cats' }, no('legend', { textContent: 'Categorias' }), ...chips),
            ...(regiao ? [no('label', {}, 'Região ', selRegiao)] : []), no('label', {}, 'Buscar ', busca), no('button', { type: 'reset', className: 'btn-borda', textContent: 'Limpar filtros' }));
        const total = no('p', { className: 'mapa-total', role: 'status' });
        const detalhe = no('aside', { className: 'mapa-detalhe', ariaLive: 'polite', ariaLabel: 'Detalhes do ponto' }, no('p', { className: 'mapa-dica', textContent: 'Escolha um ponto no mapa ou na lista para ver foto, endereço, informações e pacotes relacionados.' }));
        const area = no('div', { className: 'mapa-area', style: `height:${altura}px` });
        const nota = no('p', { className: 'mapa-offline', hidden: true, role: 'status', textContent: 'Mapa-base do OpenStreetMap indisponível (sem internet?). Mostrando só o contorno esquemático do Brasil e os pontos.' });
        const lista = no('ul', { className: 'mapa-lista' });
        alvo.replaceChildren(no('div', { className: 'mapa-mod' }, no('p', { className: 'aviso-demo', textContent: dados.aviso }), form, total,
            no('div', { className: 'mapa-grade' }, no('div', { className: 'mapa-col' }, area, nota), detalhe),
            no('details', { className: 'mapa-lista-box', open: true }, no('summary', { textContent: 'Lista de pontos (alternativa ao mapa)' }), lista)));

        // ---- mapa ----
        const mapa = L.map(area, { scrollWheelZoom: false, worldCopyJump: false }).setView([-12, -45], 4);
        const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' }).addTo(mapa);
        const contorno = L.polygon(BRASIL, { className: 'mapa-contorno', interactive: false, weight: 1.5 });
        let carregou = false, offline = false;
        tiles.on('tileload', () => { carregou = true; });
        tiles.on('tileerror', () => { if (!carregou && !offline) { offline = true; contorno.addTo(mapa); nota.hidden = false; area.classList.add('sem-base'); } });
        mapa.on('focus', () => mapa.scrollWheelZoom.enable()); mapa.on('blur', () => mapa.scrollWheelZoom.disable());

        const icone = (c, sel) => L.divIcon({ className: 'mapa-pin-box', html: `<span class="mapa-pin${sel ? ' sel' : ''}" style="--c:${cat[c].cor}">${cat[c].icone}</span>`, iconSize: [32, 32], iconAnchor: [16, 16] });
        for (const p of dados.pontos) {
            const m = L.marker([p.lat, p.lon], { icon: icone(p.categoria), title: p.nome, alt: `${cat[p.categoria].rotulo}: ${p.nome}`, keyboard: true });
            m.bindTooltip(p.nome, { direction: 'top', offset: [0, -14] });
            m.on('click', () => abrir(p.slug));
            marcadores.set(p.slug, m);
            const b = no('button', { type: 'button', className: 'mapa-item', onclick: () => abrir(p.slug) }, no('span', { textContent: cat[p.categoria].icone, ariaHidden: 'true' }), ` ${p.nome}`, ...(p.destino && !destino ? [no('small', { textContent: ` · ${p.destino}` })] : []));
            botoes.set(p.slug, no('li', {}, b));
        }

        function visiveis() {
            const cs = new Set([...form.querySelectorAll('[name=cat]:checked')].map(c => c.value)), r = regiao ? selRegiao.value : '', q = busca.value.trim().toLowerCase();
            return dados.pontos.filter(p => cs.has(p.categoria) && (!r || p.regiao === r) && (!q || p.nome.toLowerCase().includes(q)));
        }
        function filtrar(ajustar = true) {
            const v = visiveis(), ids = new Set(v.map(p => p.slug));
            for (const [s, m] of marcadores) { const quer = ids.has(s); if (quer && !mapa.hasLayer(m)) m.addTo(mapa); if (!quer && mapa.hasLayer(m)) mapa.removeLayer(m); }
            lista.replaceChildren(...v.map(p => botoes.get(p.slug)));
            total.textContent = v.length ? `${v.length} ${v.length === 1 ? 'ponto' : 'pontos'} no mapa.` : 'Nenhum ponto com esses filtros.';
            if (ajustar && v.length) mapa.fitBounds(L.latLngBounds(v.map(p => [p.lat, p.lon])).pad(.2), { maxZoom: v.length === 1 ? 13 : 12, animate: false });
        }
        form.addEventListener('change', e => { if (e.target !== busca) filtrar(); });  // a busca filtra no 'input'; o 'change' dela (ao sair do campo) refaria a lista e perderia o clique
        form.addEventListener('input', e => { if (e.target === busca) filtrar(); });
        form.addEventListener('reset', () => setTimeout(() => filtrar()));
        form.addEventListener('submit', e => e.preventDefault());

        // ---- detalhe de um ponto ----
        async function abrir(slug) {
            const eu = ++reqDetalhe;
            if (selecionado) marcadores.get(selecionado)?.setIcon(icone(dados.pontos.find(p => p.slug === selecionado).categoria));
            selecionado = slug;
            const m = marcadores.get(slug), p = dados.pontos.find(x => x.slug === slug);
            m.setIcon(icone(p.categoria, true));
            botoes.forEach((li, s) => li.firstChild.setAttribute('aria-current', String(s === slug)));
            mapa.setView([p.lat, p.lon], Math.max(mapa.getZoom(), 11), { animate: false });
            detalhe.replaceChildren(no('p', { className: 'mapa-dica', textContent: 'Carregando…' }));
            let d;
            try { d = await ler(`/mapa/${encodeURIComponent(slug)}`); } catch (e) { if (eu === reqDetalhe) detalhe.replaceChildren(no('p', { className: 'mapa-erro', role: 'alert', textContent: e.message })); return; }
            if (eu !== reqDetalhe) return;
            const linha = (k, v) => v ? [no('dt', { textContent: k }), no('dd', { textContent: v })] : [];
            detalhe.replaceChildren(
                ...(d.foto ? [no('figure', { className: 'mapa-foto' }, no('img', { src: `./${d.foto}`, alt: `Foto ilustrativa de ${d.destino}`, loading: 'lazy' }), no('figcaption', { textContent: d.foto_legenda }))] : []),
                no('h3', { id: 'mapa-nome', tabIndex: -1, textContent: d.nome }), no('span', { className: 'mapa-selo', style: `--c:${d.cor}`, textContent: `${d.icone} ${d.categoria_nome}` }),
                no('p', { textContent: d.descricao }),
                no('dl', { className: 'mapa-dl' }, ...linha('Endereço', d.endereco), ...linha('Informações turísticas', d.info), ...linha('Destino', d.destino),
                    ...linha('Região', dados.regioes.find(r => r.id === d.regiao)?.nome), ...linha('Posição', `${d.lat.toFixed(4)}, ${d.lon.toFixed(4)} (aproximada)`)),
                no('h4', { textContent: 'Pacotes relacionados' }),
                d.pacotes.length ? no('ul', { className: 'mapa-pacotes' }, ...d.pacotes.map(k => no('li', {}, no('a', { href: `./index.html?q=${encodeURIComponent(d.destino)}#pacotes`, textContent: k.nome }),
                    ` · ${k.dias} dias / ${k.noites} noites · ${brl(k.preco)} por pessoa`))) : no('p', { className: 'mapa-dica', textContent: 'Nenhum pacote relacionado a este ponto.' }),
                no('p', { className: 'mapa-links' }, ...(d.destino_slug ? [no('a', { href: `./destino.html?slug=${d.destino_slug}`, textContent: `Ver página de ${d.destino}` }), ' · '] : []),
                    no('a', { href: `https://www.openstreetmap.org/?mlat=${d.lat}&mlon=${d.lon}#map=15/${d.lat}/${d.lon}`, target: '_blank', rel: 'noopener noreferrer', textContent: 'Abrir no OpenStreetMap' })));
        }

        filtrar();
        setTimeout(() => mapa.invalidateSize(), 0);
        return { mapa, abrir };
    }
    window.ValMapa = { montar };
})();
