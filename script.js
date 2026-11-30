// Tema claro/escuro. O tema inicial já foi aplicado por um script no <head>.
const raiz = document.documentElement;
const botaoTema = document.querySelector('.theme-toggle');

botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});

// Filtro por região, busca por nome e ordem por preço.
const filtros = document.querySelectorAll('.filtro');
const pacotes = [...document.querySelectorAll('.pacote')]; // lista viva: hidratar() acrescenta e tira cards conforme o banco
const busca = document.getElementById('busca');
const ordem = document.getElementById('ordem');
const lista = document.querySelector('.list-pacotes');
const semResultado = document.getElementById('sem-resultado');
const categoria = document.getElementById('categoria');
const no = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const semAcento = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const precoDe = p => Number(p.querySelector('.pacote-preco').textContent.replace(/\D/g, ''));
let regiao = 'todos';

const POR_PAGINA = 4;
let pagina = 1;

// Filtra, ordena e mostra só os pacotes da página atual. Mudar filtro, busca ou ordem volta para a página 1.
function desenhar() {
    const termo = semAcento(busca.value.trim());
    const sinal = ordem.value === 'menor' ? 1 : ordem.value === 'maior' ? -1 : 0;
    const ordenados = sinal ? [...pacotes].sort((a, b) => sinal * (precoDe(a) - precoDe(b))) : pacotes;
    const achados = ordenados.filter(p => {
        const texto = semAcento(`${p.querySelector('h3').textContent} ${p.dataset.destino} ${p.querySelector('.pacote-local').textContent}`);
        return (regiao === 'todos' || p.dataset.regiao === regiao) && (!categoria.value || (p.dataset.categorias || '').split(' ').includes(categoria.value)) && texto.includes(termo);
    });
    const total = Math.ceil(achados.length / POR_PAGINA);
    pagina = Math.min(Math.max(pagina, 1), Math.max(total, 1));
    const daPagina = achados.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA);
    pacotes.forEach(p => { p.hidden = !daPagina.includes(p); });
    lista.append(...ordenados);
    semResultado.hidden = achados.length > 0;

    const nav = document.getElementById('paginacao');
    const botao = (texto, alvo, props = {}) => Object.assign(document.createElement('button'),
        { type: 'button', textContent: texto, disabled: alvo < 1 || alvo > total, onclick: () => irPara(alvo) }, props);
    nav.hidden = total <= 1;
    nav.replaceChildren(botao('‹ Anterior', pagina - 1, { className: 'pag-seta' }),
        ...Array.from({ length: total }, (_, i) => botao(String(i + 1), i + 1, { disabled: false, ariaLabel: `Página ${i + 1}`, ariaCurrent: i + 1 === pagina ? 'page' : null })),
        botao('Próxima ›', pagina + 1, { className: 'pag-seta' }));
    document.getElementById('paginacao-info').textContent = achados.length
        ? `Mostrando ${(pagina - 1) * POR_PAGINA + 1} a ${(pagina - 1) * POR_PAGINA + daPagina.length} de ${achados.length} pacotes` : '';
}
function irPara(n) {
    pagina = n;
    desenhar();
    document.getElementById('pacotes').scrollIntoView({ behavior: 'smooth' });
    document.querySelector('#paginacao [aria-current=page]')?.focus({ preventScroll: true });
}
const aplicar = () => { pagina = 1; desenhar(); };

filtros.forEach(filtro => filtro.addEventListener('click', () => {
    filtros.forEach(outro => outro.setAttribute('aria-pressed', outro === filtro));
    regiao = filtro.dataset.regiao;
    aplicar();
}));
busca.addEventListener('input', aplicar);
ordem.addEventListener('change', aplicar);
categoria.addEventListener('change', aplicar);
desenhar();

// Fotos dos destinos: images/destinos/<slug>/capa.jpg e 1.jpg até 5.jpg.
// shortcut: só .jpg e no máximo 5 fotos; mude a extensão ou o limite aqui se precisar.
const MAX_FOTOS = 5;
const detalhe = document.getElementById('detalhe');
const galeria = detalhe.querySelector('.galeria');
const corpoDetalhe = detalhe.querySelector('.detalhe-corpo');
let ultimoPedido = 0;

const carregar = src => new Promise((ok, falha) => {
    const img = new Image();
    img.onload = () => ok(img);
    img.onerror = falha;
    img.src = src;
});
const pasta = pacote => `./images/destinos/${pacote.dataset.destinoSlug || pacote.dataset.slug}`; // a galeria do pacote é a do destino

const comCapa = [];

// Liga um card: capa, botão "Ver fotos" e clique. Pode rodar de novo no mesmo card (depois de hidratar) sem duplicar nada.
function iniciarCard(pacote) {
    if (!pacote.dataset.ligado) {
        pacote.dataset.ligado = '1';
        // Sem foto de capa, fica o degradê com a sigla do estado.
        comCapa.push(carregar(`${pasta(pacote)}/capa.jpg`).then(img => {
            img.alt = '';
            pacote.querySelector('.pacote-capa').prepend(img);
            return pacote;
        }, () => null));
        pacote.addEventListener('click', e => {
            if (e.target.closest('a')) e.preventDefault(); // "Quero este pacote" abre a janela com as opções de viagem
            abrir(pacote);
        });
    }
    if (!pacote.querySelector('.btn-sec')) {
        const ver = document.createElement('button');
        ver.type = 'button';
        ver.className = 'btn btn-sec';
        ver.textContent = 'Ver fotos';
        pacote.querySelector('a.btn').before(ver);
    }
}
pacotes.forEach(iniciarCard);

async function abrir(pacote) {
    const nome = pacote.dataset.destino; // o texto alternativo das fotos usa o lugar, não o nome do pacote
    const pedido = ++ultimoPedido;

    corpoDetalhe.replaceChildren(
        pacote.querySelector('h3').cloneNode(true),
        ...[...pacote.querySelectorAll('.pacote-corpo p')].map(p => p.cloneNode(true)),
        ...[...pacote.querySelectorAll('.guia')].map(g => g.cloneNode(true))
    );
    corpoDetalhe.querySelector('.pacote-preco').parentElement.after(montarReserva(pacote));
    galeria.replaceChildren();
    detalhe.setAttribute('aria-label', `${pacote.querySelector('h3').textContent}, ${nome}`);
    detalhe.showModal();
    detalhe.focus(); // sem isso o foco cai no ×, que ganha um anel laranja mesmo após um toque

    const resultados = await Promise.allSettled(
        Array.from({ length: Math.min(MAX_FOTOS, Number(pacote.dataset.fotos) || MAX_FOTOS) }, (_, i) => carregar(`${pasta(pacote)}/${i + 1}.jpg`))
    );
    if (pedido !== ultimoPedido) return; // abriram outro card enquanto as fotos carregavam
    const fotos = resultados.filter(r => r.status === 'fulfilled').map(r => r.value);
    fotos.forEach((img, i) => { img.alt = `${nome}, foto ${i + 1} de ${fotos.length}`; });
    galeria.replaceChildren(...fotos);
}

// Pessoas, data e total: monta o formulário que aparece logo após o preço.
// shortcut: sem servidor. Saídas são ilustrativas (sextas-feiras a cada 14 dias, a partir de 7 dias) e o pedido vira um resumo; ajuste WHATSAPP (ex.: '5585999999999') para enviar direto.
const WHATSAPP = '';

// Com o back-end no ar (python -m backend.run), a reserva vai para a API. Sem ele (arquivo aberto direto), tudo segue como antes.
const apiOnline = fetch('/api/saude').then(r => r.ok, () => false);

async function enviarReserva(corpo, resumo) {
    const r = await fetch('/api/reservas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
    const dados = await r.json().catch(() => ({}));
    const link = Object.assign(document.createElement('a'), { href: 'conta.html', textContent: 'Minha conta' });
    if (r.status === 401) {
        resumo.replaceChildren('Entre na sua conta para confirmar a reserva: ', Object.assign(link, { textContent: 'entrar ou criar conta' }));
    } else if (r.ok) {
        resumo.replaceChildren(`Reserva #${dados.id} criada! Falta o pagamento, que você faz em `, link, '.');
    } else {
        const e = dados.erro || {};
        resumo.textContent = Object.values(e.campos || {}).join(' ') || e.mensagem || 'Não foi possível criar a reserva.';
    }
}
const MAX_PESSOAS = 10;
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const dataBR = iso => new Date(`${iso}T12:00`).toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' });
const reais = n => n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const dataCurta = d => new Date(`${d}T12:00`).toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' });
const retornoDe = (saida, dias) => { const d = new Date(`${saida}T12:00`); d.setDate(d.getDate() + dias - 1); return iso(d); }; // retorno = saída + dias - 1

function montarReserva(pacote) {
    const preco = Number(pacote.querySelector('.pacote-preco').textContent.replace(/\D/g, ''));
    const nome = pacote.querySelector('h3').textContent;
    const casal = Number(pacote.dataset.casal) || 0, dias = Number(pacote.dataset.dias) || 0; // casal: valor total para 2 pessoas
    const hoje = new Date();
    const saidas = [];
    const d = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + 7);
    d.setDate(d.getDate() + (5 - d.getDay() + 7) % 7); // próxima sexta
    for (let i = 0; i < 6; i++, d.setDate(d.getDate() + 14)) saidas.push(iso(d));
    const limite = new Date(hoje.getFullYear() + 1, hoje.getMonth(), hoje.getDate());
    const minimo = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + 7);

    const form = document.createElement('form');
    form.className = 'reserva';
    form.innerHTML = `
        <div class="reserva-linha">
            <span id="rotulo-pessoas">Pessoas</span>
            <div class="qtd" role="group" aria-labelledby="rotulo-pessoas">
                <button type="button" class="menos" aria-label="Menos uma pessoa">&minus;</button>
                <output aria-live="polite">2</output>
                <button type="button" class="mais" aria-label="Mais uma pessoa">+</button>
            </div>
        </div>
        <label class="campo">Seu nome <input type="text" name="nome" autocomplete="name" required></label>
        <label class="campo">WhatsApp <input type="tel" name="contato" autocomplete="tel" inputmode="tel" placeholder="(85) 90000-0000" required></label>
        <fieldset>
            <legend>Quando você quer ir?</legend>
            <label><input type="radio" name="modo" value="saida" checked> Saídas da agência</label>
            <select name="saida" aria-label="Saídas da agência">${saidas.map(s => `<option value="${s}">${dataBR(s)}${dias ? ` até ${dataCurta(retornoDe(s, dias))}` : ''}</option>`).join('')}</select>
            <label><input type="radio" name="modo" value="outra"> Escolher outra data</label>
            <input type="date" name="outra" aria-label="Data desejada" min="${iso(minimo)}" max="${iso(limite)}" disabled>
            <small>Datas fora das saídas da agência ficam sujeitas a confirmação.</small>
        </fieldset>
        <p class="reserva-total">Total: <strong></strong> <small></small></p>
        <button type="submit" class="btn">Quero este pacote</button>
        <p class="reserva-resumo" role="status"></p>`;

    const saida = form.elements.saida, outra = form.elements.outra, saida_ = form.querySelector('output');
    const modo = () => form.elements.modo.value;
    const pessoas = () => Number(saida_.textContent);
    const valorTotal = () => pessoas() === 2 && casal ? casal : preco * pessoas(); // duas pessoas pagam o valor para casal, se houver
    const total = () => {
        form.querySelector('.reserva-total strong').textContent = reais(valorTotal());
        form.querySelector('.reserva-total small').textContent = `${pessoas()} ${pessoas() === 1 ? 'pessoa' : 'pessoas'}${pessoas() === 2 && casal ? ', valor para casal' : ''}`;
    };
    form.querySelector('.menos').addEventListener('click', () => { saida_.textContent = Math.max(1, pessoas() - 1); total(); });
    form.querySelector('.mais').addEventListener('click', () => { saida_.textContent = Math.min(MAX_PESSOAS, pessoas() + 1); total(); });
    form.addEventListener('change', () => { saida.disabled = modo() !== 'saida'; outra.disabled = modo() !== 'outra'; });
    form.addEventListener('submit', e => {
        e.preventDefault();
        const data = modo() === 'saida' ? saida.value : outra.value;
        const resumo = form.querySelector('.reserva-resumo');
        if (!data) { resumo.textContent = 'Escolha uma data para continuar.'; outra.focus(); return; }
        if (form.dataset.api) {
            const item = modo() === 'saida' ? { pacote: pacote.dataset.slug, saida_id: Number(data) } : { pacote: pacote.dataset.slug, data_desejada: data };
            enviarReserva({ pessoas: pessoas(), itens: [item] }, resumo);
            return;
        }
        const texto = `Olá! Sou ${form.elements.nome.value.trim()} (${form.elements.contato.value.trim()}). Quero o pacote ${nome} (${pacote.dataset.destino}) para ${pessoas()} ${pessoas() === 1 ? 'pessoa' : 'pessoas'}, ` +
            `${modo() === 'saida' ? 'saída' : 'data desejada'} ${dataBR(data)}. Total estimado: ${reais(valorTotal())}.`;
        if (WHATSAPP) { window.open(`https://wa.me/${WHATSAPP}?text=${encodeURIComponent(texto)}`, '_blank', 'noopener'); return; }
        resumo.textContent = `${texto} Envie este resumo à agência para confirmar.`;
        navigator.clipboard?.writeText(texto).catch(() => {}); // copiar é só um bônus; pode ser negado
    });
    total();
    apiOnline.then(async ok => {
        if (!ok) return;
        const r = await fetch(`/api/pacotes/${pacote.dataset.slug}/saidas`).catch(() => null);
        const lista = r && r.ok ? await r.json() : [];
        if (!lista.length) return;
        form.dataset.api = '1';
        saida.replaceChildren(...lista.map(x => new Option(`${dataBR(x.data)} até ${dataCurta(x.retorno)} (${x.vagas_disponiveis} vagas)`, x.id)));
        form.querySelectorAll('[name=nome], [name=contato]').forEach(i => { i.required = false; i.closest('label').hidden = true; }); // a conta já tem esses dados
    });
    return form;
}

// Hidratação: a página nasce com os 12 cards em HTML. Aqui eles são completados com os dados do banco (preço, valor para casal, categorias,
// próxima saída e vagas, o que está incluso, condições). Cards novos criados pelo admin entram, pacotes desativados ou excluídos saem.
// Sem servidor, usa a cópia pacotes-dados.js (sem datas e vagas, que só a API conhece).
const TRANSPORTE = { aviao: 'avião', onibus: 'ônibus', translado: 'translado' };
const ROTULO_CATEGORIA = { nacional: 'Nacional', internacional: 'Internacional', familiar: 'Familiar', romantico: 'Romântico', excursao: 'Excursão', promocional: 'Promocional' };
const ROTULO_FORMA = { pix: 'Pix', cartao: 'Cartão', boleto: 'Boleto' };

function corpoPacote(p) {
    const info = (texto, classe = '') => no('p', { className: `pacote-info ${classe}`.trim(), textContent: texto });
    const s = p.proxima_saida;
    return [
        no('p', { className: 'pacote-selos' }, ...p.categorias.map(c => no('span', { className: `selo-${c}`, textContent: ROTULO_CATEGORIA[c] || c }))),
        no('h3', { textContent: p.nome }),
        no('p', { className: 'pacote-local', textContent: `${p.destino} · ${p.uf || p.pais}` }),
        no('p', { textContent: p.descricao }),
        info(`${p.dias} dias · ${p.noites} noites`),
        ...(p.transporte !== 'local' ? [info(`Saída de Fortaleza · ${TRANSPORTE[p.transporte]}`)] : []),
        ...(s ? [info(`Próxima saída: ${dataCurta(s.data)} a ${dataCurta(s.retorno)} · ${s.vagas_disponiveis} ${s.vagas_disponiveis === 1 ? 'vaga' : 'vagas'}`, 'pacote-saida')]
            : p.esgotado ? [info('Esgotado nas próximas saídas', 'pacote-esgotado')] : []),
        no('p', {}, 'a partir de ', no('strong', { className: 'pacote-preco', textContent: reais(p.preco) }), ' por pessoa',
            ...(p.preco_casal ? [no('br'), no('small', { className: 'pacote-casal', textContent: `Casal: ${reais(p.preco_casal)}` })] : [])),
        no('button', { type: 'button', className: 'btn btn-sec', textContent: 'Ver fotos' }),
        no('a', { href: '#planos', className: 'btn', textContent: 'Quero este pacote' })
    ];
}

// O que está incluso, o que não está, formas de pagamento e condições: aparece só na janela de detalhes (mesmo estilo do guia da cidade).
function detalhesPacote(p) {
    const lista = itens => no('ul', {}, ...itens.map(i => no('li', { textContent: i })));
    const incluso = [`Transporte: ${{ aviao: 'avião', onibus: 'ônibus', translado: 'translado', local: 'transporte local' }[p.transporte]}`,
        ...(p.hospedagem ? [`Hospedagem: ${p.hospedagem}`] : []), ...(p.alimentacao ? [`Alimentação: ${p.alimentacao}`] : []), ...p.passeios.map(x => `Passeio: ${x}`)];
    return no('div', { className: 'guia guia-pacote' }, no('h4', { textContent: 'O que está incluso' }), lista(incluso),
        ...(p.nao_inclui.length ? [no('h4', { textContent: 'Não incluso' }), lista(p.nao_inclui)] : []),
        no('h4', { textContent: 'Formas de pagamento' }), no('p', { textContent: p.formas_pagamento.map(f => ROTULO_FORMA[f] || f).join(', ') }),
        ...(p.condicoes ? [no('h4', { textContent: 'Condições comerciais' }), no('p', { textContent: p.condicoes })] : []));
}

function hidratar(dados) {
    const slugs = new Set(dados.map(p => p.slug));
    pacotes.filter(c => !slugs.has(c.dataset.slug)).forEach(c => { pacotes.splice(pacotes.indexOf(c), 1); c.remove(); });
    for (const p of dados) {
        let card = pacotes.find(c => c.dataset.slug === p.slug);
        if (!card) {
            card = no('article', { className: 'pacote' }, no('div', { className: 'pacote-capa', textContent: p.uf || 'INT' }), no('div', { className: 'pacote-corpo' }));
            card.querySelector('.pacote-capa').setAttribute('aria-hidden', 'true');
            pacotes.push(card);
        }
        Object.assign(card.dataset, { regiao: p.regiao, slug: p.slug, perfil: p.perfil, destino: p.destino, destinoSlug: p.destino_slug, fotos: p.fotos,
            dias: p.dias, categorias: p.categorias.join(' '), casal: p.preco_casal || '' });
        const corpo = card.querySelector('.pacote-corpo');
        corpo.replaceChildren(...corpoPacote(p));
        card.querySelector('.guia-pacote')?.remove();
        const guia = card.querySelector('.guia'); // o guia da cidade; o bloco do pacote vem antes dele
        if (guia) guia.before(detalhesPacote(p)); else corpo.after(detalhesPacote(p));
        iniciarCard(card);
    }
}

hidratar(window.PACOTES_DEMO || []);
desenhar();
apiOnline.then(async ok => {
    const r = ok ? await fetch('/api/pacotes').catch(() => null) : null;
    if (!r || !r.ok) return;
    hidratar(await r.json());
    desenhar();
    preencherDestinos(); preencherSugestoes();
});

// Fecha ao clicar no fundo ou no ×. ESC já é nativo.
detalhe.addEventListener('click', e => {
    if (e.target === detalhe || e.target.closest('.fechar, a')) detalhe.close();
});

// As setas dão a volta: na última foto, "próxima" vai para a primeira, e vice-versa.
detalhe.querySelectorAll('.seta').forEach(seta => seta.addEventListener('click', () => {
    const largura = galeria.clientWidth;
    const fim = galeria.scrollWidth - largura;
    const avancar = seta.classList.contains('prox');
    if (avancar && galeria.scrollLeft >= fim - 2) galeria.scrollTo({ left: 0 });
    else if (!avancar && galeria.scrollLeft <= 2) galeria.scrollTo({ left: fim });
    else galeria.scrollBy({ left: (avancar ? 1 : -1) * largura });
}));

// Combo do plano: 2 destinos = 10% de desconto, 3 destinos = 20%.
const DESCONTO = { 2: 0.1, 3: 0.2 };

function montarCombo(plano, perfil) {
    const elegiveis = [...pacotes].filter(p => !perfil || p.dataset.perfil === perfil); // Pé na Areia só praias, Pé na Estrada só os demais, Xodó todos
    const form = document.createElement('form');
    form.className = 'reserva combo';
    form.innerHTML = `
        <fieldset>
            <legend>Monte seu combo${perfil === 'praia' ? ' de praias' : perfil === 'estrada' ? ' de serra e natureza' : ''}: 2 destinos têm 10% de desconto, 3 destinos têm 20%</legend>
            ${elegiveis.map(p => `<label><input type="checkbox" name="destino" value="${p.dataset.slug}">
                ${p.querySelector('h3').textContent} (${p.dataset.destino}) <small>${p.querySelector('.pacote-preco').textContent}</small></label>`).join('')}
        </fieldset>
        <div class="reserva-linha">
            <span id="rotulo-pessoas-combo">Pessoas</span>
            <div class="qtd" role="group" aria-labelledby="rotulo-pessoas-combo">
                <button type="button" class="menos" aria-label="Menos uma pessoa">&minus;</button>
                <output aria-live="polite">2</output>
                <button type="button" class="mais" aria-label="Mais uma pessoa">+</button>
            </div>
        </div>
        <label class="campo">Seu nome <input type="text" name="nome" autocomplete="name" required></label>
        <label class="campo">WhatsApp <input type="tel" name="contato" autocomplete="tel" inputmode="tel" placeholder="(85) 90000-0000" required></label>
        <p class="reserva-total" aria-live="polite"></p>
        <button type="submit" class="btn">Quero este combo</button>
        <p class="reserva-resumo" role="status"></p>`;

    const caixas = [...form.querySelectorAll('[name=destino]')];
    const qtd = form.querySelector('output');
    const escolhidos = () => caixas.filter(c => c.checked);
    const subtotal = () => escolhidos().reduce((t, c) => t + precoDe(document.querySelector(`.pacote[data-slug=${c.value}]`)), 0);
    const calcular = () => {
        const n = escolhidos().length, desc = DESCONTO[n] || 0, pessoas = Number(qtd.textContent);
        caixas.forEach(c => { c.disabled = !c.checked && n >= 3; }); // no máximo 3 destinos
        const total = Math.round(subtotal() * (1 - desc)) * pessoas;
        form.querySelector('.reserva-total').innerHTML = n < 2
            ? 'Escolha 2 ou 3 destinos para ganhar desconto.'
            : `${n} destinos, ${desc * 100}% de desconto. Total: <strong>${reais(total)}</strong> <small>${pessoas} ${pessoas === 1 ? 'pessoa' : 'pessoas'}, sem o desconto ${reais(subtotal() * pessoas)}</small>`;
        return { n, desc, pessoas, total };
    };
    form.querySelector('.menos').addEventListener('click', () => { qtd.textContent = Math.max(1, qtd.textContent - 1); calcular(); });
    form.querySelector('.mais').addEventListener('click', () => { qtd.textContent = Math.min(MAX_PESSOAS, Number(qtd.textContent) + 1); calcular(); });
    form.addEventListener('change', calcular);
    form.addEventListener('submit', e => {
        e.preventDefault();
        const { n, desc, pessoas, total } = calcular();
        const resumo = form.querySelector('.reserva-resumo');
        if (n < 2) { resumo.textContent = 'Escolha pelo menos 2 destinos para montar o combo.'; return; }
        if (form.dataset.api) {
            enviarReserva({ pessoas, plano, itens: escolhidos().map(c => ({ pacote: c.value })) }, resumo);
            return;
        }
        const nomes = escolhidos().map(c => document.querySelector(`.pacote[data-slug=${c.value}]`).dataset.destino).join(', ');
        const texto = `Olá! Sou ${form.elements.nome.value.trim()} (${form.elements.contato.value.trim()}). Quero o plano ${plano} com ${n} destinos (${nomes}) para ` +
            `${pessoas} ${pessoas === 1 ? 'pessoa' : 'pessoas'}, com ${desc * 100}% de desconto. Total estimado: ${reais(total)}. Datas a combinar.`;
        if (WHATSAPP) { window.open(`https://wa.me/${WHATSAPP}?text=${encodeURIComponent(texto)}`, '_blank', 'noopener'); return; }
        resumo.textContent = `${texto} Envie este resumo à agência para confirmar.`;
        navigator.clipboard?.writeText(texto).catch(() => {});
    });
    calcular();
    apiOnline.then(ok => {
        if (!ok) return;
        form.dataset.api = '1';
        form.querySelectorAll('[name=nome], [name=contato]').forEach(i => { i.required = false; i.closest('label').hidden = true; });
    });
    return form;
}

// "Saiba Mais!" dos planos: foto, para quem é, o que cada item inclui e o combo com desconto.
const planoDialog = document.getElementById('plano');
const planoTopo = planoDialog.querySelector('.plano-topo');
const planoCorpo = planoDialog.querySelector('.detalhe-corpo');

document.querySelectorAll('.item-plano').forEach(item => item.querySelector('.btn').addEventListener('click', e => {
    e.preventDefault();
    const foto = item.querySelector('.plano-foto img');
    planoTopo.replaceChildren(...(foto && !foto.hidden ? [Object.assign(foto.cloneNode(), { loading: 'eager' })] : []));
    planoCorpo.replaceChildren(
        item.querySelector('h3').cloneNode(true),
        item.querySelector('.plano-lema').cloneNode(true),
        ...[...item.querySelector('.plano-detalhe').children].map(c => c.cloneNode(true)),
        montarCombo(item.querySelector('h3').textContent, item.dataset.perfil)
    );
    planoDialog.setAttribute('aria-label', `Plano ${item.querySelector('h3').textContent}`);
    planoDialog.showModal();
    planoDialog.focus();
}));
planoDialog.addEventListener('click', e => {
    if (e.target === planoDialog || e.target.closest('.fechar')) planoDialog.close();
});

// Serviços: "Pedir orçamento" de hospedagem ou roteiro. Com a API vai para o banco; sem ela vira um resumo para enviar.
const orcamento = document.getElementById('orcamento');
const formOrc = document.getElementById('form-orcamento');
const okOrc = orcamento.querySelector('.orc-ok');
const qtdOrc = formOrc.querySelector('output');
const NOMES_SERVICO = { hospedagem: 'Hospedagem', roteiro: 'Roteiro personalizado' };
const CAMPO_DA_API = { data_desejada: 'data' };  // nome do campo no back-end -> nome no formulário
let servicoOrc = 'hospedagem';
function preencherDestinos() { // roda de novo depois que a API traz pacotes novos
    const tem = new Set([...formOrc.destino.options].map(o => o.value));
    formOrc.destino.append(...pacotes.filter(p => !tem.has(p.dataset.slug)).map(p => new Option(`${p.dataset.destino} (${p.querySelector('.pacote-local').textContent.split(' · ')[1]})`, p.dataset.slug)));
}
preencherDestinos();
formOrc.querySelector('.menos').addEventListener('click', () => { qtdOrc.textContent = Math.max(1, qtdOrc.textContent - 1); });
formOrc.querySelector('.mais').addEventListener('click', () => { qtdOrc.textContent = Math.min(MAX_PESSOAS, Number(qtdOrc.textContent) + 1); });
formOrc.data.min = iso(new Date());

// (85) 91234-5678: formata enquanto digita; o back-end recebe só os dígitos
const mascaraTelefone = campo => campo.addEventListener('input', () => {
    const d = campo.value.replace(/\D/g, '').slice(0, 11);
    campo.value = d.length > 7 ? `(${d.slice(0, 2)}) ${d.slice(2, d.length - 4)}-${d.slice(-4)}` : d.length > 2 ? `(${d.slice(0, 2)}) ${d.slice(2)}` : d;
});
const telefoneValido = v => [10, 11].includes(v.replace(/\D/g, '').length);

function marcarErros(form, campos) {  // aria-invalid + foco no primeiro campo com problema
    form.querySelectorAll('[aria-invalid]').forEach(c => c.removeAttribute('aria-invalid'));
    const inv = Object.keys(campos).map(n => form.elements[CAMPO_DA_API[n] || n]).filter(Boolean);
    inv.forEach(c => c.setAttribute('aria-invalid', 'true'));
    inv[0]?.focus();
}
function abrirDialogo(d, form) {
    form.hidden = false;
    d.querySelector('.orc-ok').hidden = true;
    form.querySelector('.reserva-resumo').textContent = '';
    form.querySelectorAll('[aria-invalid]').forEach(c => c.removeAttribute('aria-invalid'));
    d.showModal();
    d.focus();
}
function fecharAoClicar(d) { d.addEventListener('click', e => { if (e.target === d || e.target.closest('.fechar')) d.close(); }); }

mascaraTelefone(formOrc.telefone);
document.querySelectorAll('[data-servico]').forEach(b => b.addEventListener('click', () => {
    servicoOrc = b.dataset.servico;
    document.getElementById('orcamento-titulo').textContent = `Orçamento de ${NOMES_SERVICO[servicoOrc].toLowerCase()}`;
    formOrc.querySelector('.so-hospedagem').hidden = servicoOrc !== 'hospedagem';
    formOrc.querySelector('.so-roteiro').hidden = servicoOrc !== 'roteiro';
    abrirDialogo(orcamento, formOrc);
}));
fecharAoClicar(orcamento);

// Vindo da página de um destino (index.html?orcar=slug&nome=Nome): abre o pedido de roteiro já com o destino escolhido, mesmo que ele ainda não tenha pacote.
{
    const p = new URLSearchParams(location.search), slug = p.get('orcar');
    if (slug) {
        if (![...formOrc.destino.options].some(o => o.value === slug)) formOrc.destino.append(new Option((p.get('nome') || slug).slice(0, 60), slug));
        formOrc.destino.value = slug;
        document.querySelector('[data-servico=roteiro]')?.click();
    }
}

function sucessoOrcamento(id, telefone) {
    formOrc.hidden = true;
    okOrc.replaceChildren(
        no('h4', { textContent: `Pedido #${id} enviado!` }),
        no('p', { textContent: 'A agência responde pelo seu WhatsApp em até 1 dia útil. Guarde o número do pedido para acompanhar o andamento.' }),
        no('button', { type: 'button', className: 'btn', textContent: 'Acompanhar este pedido', onclick: () => { orcamento.close(); abrirAcompanhar(id, telefone); } }),
        no('button', { type: 'button', className: 'btn-sec', textContent: 'Fechar', onclick: () => orcamento.close() }));
    okOrc.hidden = false;
    okOrc.focus();
}

formOrc.addEventListener('submit', async e => {
    e.preventDefault();
    const resumo = formOrc.querySelector('.reserva-resumo');
    const botao = formOrc.querySelector('[type=submit]');
    const f = formOrc.elements;
    const faltando = {};
    if (!f.nome.value.trim()) faltando.nome = 1;
    if (!telefoneValido(f.telefone.value)) faltando.telefone = 1;
    if (Object.keys(faltando).length) { resumo.textContent = 'Preencha seu nome e um WhatsApp com DDD para a agência responder.'; marcarErros(formOrc, faltando); return; }
    const extras = servicoOrc === 'hospedagem'
        ? { noites: f.noites.value ? Number(f.noites.value) : null, quarto: f.quarto.value || null }
        : { viajantes: f.viajantes.value || null, ritmo: f.ritmo.value || null };
    const destino = f.destino.selectedOptions[0].textContent;
    const detalhes = Object.values(extras).filter(Boolean).join(', ');
    const texto = `Olá! Sou ${f.nome.value.trim()} (${f.telefone.value.trim()}). Quero um orçamento de ${NOMES_SERVICO[servicoOrc].toLowerCase()} ` +
        `para ${qtdOrc.textContent} pessoa(s), destino: ${f.destino.value ? destino : 'ainda não sei'}${f.data.value ? `, por volta de ${dataBR(f.data.value)}` : ''}.` +
        (detalhes ? ` Preferências: ${detalhes}.` : '') + (f.mensagem.value.trim() ? ` Detalhes: ${f.mensagem.value.trim()}` : '');
    if (await apiOnline) {
        botao.disabled = true; botao.textContent = 'Enviando…'; resumo.textContent = '';
        try {
            const r = await fetch('/api/orcamentos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
                servico: servicoOrc, destino: f.destino.value, pessoas: Number(qtdOrc.textContent), data_desejada: f.data.value || null,
                nome: f.nome.value, telefone: f.telefone.value, mensagem: f.mensagem.value, ...extras }) });
            const dados = await r.json().catch(() => ({}));
            const erro = dados.erro || {};
            if (r.ok) { const tel = f.telefone.value; formOrc.reset(); qtdOrc.textContent = '2'; sucessoOrcamento(dados.id, tel); return; }
            resumo.textContent = Object.values(erro.campos || {}).join(' ') || erro.mensagem || 'Não foi possível enviar.';
            marcarErros(formOrc, erro.campos || {});
        } catch { resumo.textContent = 'Sem conexão com o servidor. Tente de novo em instantes.'; }
        finally { botao.disabled = false; botao.textContent = 'Enviar pedido'; }
        return;
    }
    if (WHATSAPP) { window.open(`https://wa.me/${WHATSAPP}?text=${encodeURIComponent(texto)}`, '_blank', 'noopener'); return; }
    resumo.textContent = `${texto} Envie este resumo à agência.`;
    navigator.clipboard?.writeText(texto).catch(() => {});
});

// Acompanhar pedido: número + telefone, sem login. Só funciona com o servidor rodando.
const acompanhar = document.getElementById('acompanhar');
const formAcomp = document.getElementById('form-acompanhar');
const okAcomp = acompanhar.querySelector('.orc-ok');
const TEXTO_STATUS = { novo: 'Recebemos seu pedido', em_contato: 'A agência está entrando em contato', orcado: 'Seu orçamento está pronto', fechado: 'Pedido fechado e virou reserva', perdido: 'Pedido encerrado' };
mascaraTelefone(formAcomp.telefone);
function abrirAcompanhar(numero = '', telefone = '') {
    abrirDialogo(acompanhar, formAcomp);
    formAcomp.numero.value = numero; formAcomp.telefone.value = telefone;
    (numero ? formAcomp.querySelector('[type=submit]') : formAcomp.numero).focus();
}
document.querySelectorAll('[data-acompanhar]').forEach(b => b.addEventListener('click', () => abrirAcompanhar()));
fecharAoClicar(acompanhar);
formAcomp.addEventListener('submit', async e => {
    e.preventDefault();
    const resumo = formAcomp.querySelector('.reserva-resumo');
    const botao = formAcomp.querySelector('[type=submit]');
    const f = formAcomp.elements;
    okAcomp.hidden = true;
    if (!f.numero.value || !telefoneValido(f.telefone.value)) { resumo.textContent = 'Informe o número do pedido e o WhatsApp com DDD.'; marcarErros(formAcomp, { ...(f.numero.value ? {} : { numero: 1 }), ...(telefoneValido(f.telefone.value) ? {} : { telefone: 1 }) }); return; }
    if (!(await apiOnline)) { resumo.textContent = 'O acompanhamento funciona com o servidor da agência no ar. Fale com a agência pelo WhatsApp.'; return; }
    botao.disabled = true; botao.textContent = 'Consultando…'; resumo.textContent = '';
    try {
        const r = await fetch(`/api/orcamentos/consulta?${new URLSearchParams({ numero: f.numero.value, telefone: f.telefone.value })}`);
        const o = await r.json().catch(() => ({}));
        if (!r.ok) { resumo.textContent = o.erro?.mensagem || 'Não foi possível consultar.'; return; }
        okAcomp.replaceChildren(
            no('h4', { textContent: `Pedido #${o.id}: ${NOMES_SERVICO[o.servico]}${o.destino ? ` em ${o.destino}` : ''}` }),
            no('p', {}, no('span', { className: `estado ${o.status === 'novo' ? 'pendente' : ''}`, textContent: TEXTO_STATUS[o.status] })),
            ...(o.resposta ? [no('p', { textContent: `Resposta da agência: ${o.resposta}` })] : []),
            ...(o.valor_estimado ? [no('p', {}, 'Valor estimado: ', no('strong', { textContent: o.valor_estimado.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) }))] : []),
            no('p', { className: 'orc-data', textContent: `Atualizado em ${new Date(o.atualizado_em.replace(' ', 'T') + 'Z').toLocaleString('pt-BR')}` }));
        okAcomp.hidden = false;
        okAcomp.focus();
    } catch { resumo.textContent = 'Sem conexão com o servidor. Tente de novo em instantes.'; }
    finally { botao.disabled = false; botao.textContent = 'Consultar'; }
});

// "Destinos em Destaque": cartões com foto, nome e botão que abre a janela do pacote.
const DESTAQUES = ['jericoacoara', 'lencois-maranhenses', 'rio-de-janeiro', 'maragogi'];
Promise.all(comCapa).then(lista => {
    const destaques = DESTAQUES.map(slug => lista.find(p => p && p.dataset.slug === slug)).filter(Boolean);
    if (!destaques.length) return;
    const area = document.querySelector('#destaques');
    area.querySelector('.list-destaques').replaceChildren(...destaques.map(pacote => {
        const nome = pacote.querySelector('h3').textContent;
        const card = document.createElement('article');
        card.className = 'destaque';
        const rotulo = document.createElement('span');
        rotulo.className = 'destaque-rotulo';
        const texto = document.createElement('span');
        texto.append(
            Object.assign(document.createElement('strong'), { textContent: nome }),
            Object.assign(document.createElement('small'), { textContent: pacote.querySelector('.pacote-local').textContent.replace(' · ', ' (') + ')' })
        );
        rotulo.append(texto);
        const botao = Object.assign(document.createElement('button'), { type: 'button', className: 'btn', textContent: 'Conhecer pacote' });
        botao.setAttribute('aria-label', `Conhecer o pacote ${nome}`);
        card.append(Object.assign(new Image(), { src: pacote.querySelector('.pacote-capa img').src, alt: '' }), rotulo, botao);
        card.addEventListener('click', () => abrir(pacote));
        return card;
    }));
    area.hidden = false;
});

// "Mais destinos para descobrir": destinos em destaque do catálogo que ainda não têm pacote (API; sem servidor, usa destinos-dados.js).
(async () => {
    let todos = null;
    try { const r = await fetch('/api/destinos'); if (r.ok) todos = await r.json(); } catch { /* sem servidor */ }
    if (!todos) {
        await new Promise(ok => document.head.append(Object.assign(document.createElement('script'), { src: './destinos-dados.js', onload: ok, onerror: ok })));
        todos = window.DESTINOS_DEMO;
    }
    const mais = (todos || []).filter(d => d.destaque && !d.n_pacotes && !(d.pacotes || []).length);
    if (!mais.length) return;
    const area = document.querySelector('#mais-destinos');
    area.querySelector('#mais-total').textContent = todos.length;
    area.querySelector('.mais-destinos-lista').replaceChildren(...mais.map(d => Object.assign(document.createElement('a'), {
        className: 'mais-destino', href: `./destino.html?slug=${d.slug}`, innerHTML: '<strong></strong><small></small>' })).map((a, i) => {
        a.querySelector('strong').textContent = mais[i].nome;
        a.querySelector('small').textContent = mais[i].pais === 'Brasil' ? `${mais[i].cidade} (${mais[i].uf})` : `${mais[i].cidade}, ${mais[i].pais}`;
        return a;
    }));
    area.hidden = false;
})();

// Fotos do topo: trocam sozinhas a cada 6 s (menos para quem pede menos movimento); os pontos escolhem a foto.
const fotosTopo = document.querySelectorAll('.hero-slides img');
const pontos = document.querySelectorAll('.hero-pontos button');
let fotoAtual = 0;
let giro;

function mostrarTopo(i) {
    fotoAtual = i;
    fotosTopo.forEach((img, n) => img.classList.toggle('ativa', n === i));
    pontos.forEach((b, n) => { b.classList.toggle('ativa', n === i); b.setAttribute('aria-pressed', n === i); });
}

if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    giro = setInterval(() => mostrarTopo((fotoAtual + 1) % fotosTopo.length), 6000);
}
pontos.forEach((b, i) => b.addEventListener('click', () => { clearInterval(giro); mostrarTopo(i); }));


// Vindo da página de um destino (index.html?q=Gramado#pacotes): já mostra só os pacotes dele.
{
    const q = new URLSearchParams(location.search).get('q');
    if (q) { busca.value = q; aplicar(); document.getElementById('pacotes').scrollIntoView(); }
}

// Busca no banner: preenche a busca e o filtro de região dos pacotes e leva até a lista.
const formBuscaHero = document.getElementById('busca-hero');
const listaDestinos = document.getElementById('lista-destinos');
function preencherSugestoes() {
    const tem = new Set([...listaDestinos.options].map(o => o.value));
    listaDestinos.append(...[...new Set(pacotes.map(p => p.dataset.destino))].filter(d => !tem.has(d)).map(d => new Option(d)));
}
preencherSugestoes();
formBuscaHero.addEventListener('submit', e => {
    e.preventDefault();
    busca.value = formBuscaHero.destino.value;
    document.querySelector(`.filtro[data-regiao="${formBuscaHero.regiao.value}"]`).click(); // o clique já chama aplicar()
    document.getElementById('pacotes').scrollIntoView({ behavior: 'smooth' });
});

// Pacotes promocionais: combos de verdade (mesma regra de desconto dos planos), com os preços do catálogo.
const PROMOS = [
    { nome: 'Dupla das Praias', plano: 'Pé na Areia', slugs: ['jericoacoara', 'canoa-quebrada'] },
    { nome: 'Trio Nordeste', plano: 'Pé na Areia', slugs: ['porto-de-galinhas', 'maragogi', 'salvador'] },
    { nome: 'Serra e Natureza', plano: 'Pé na Estrada', slugs: ['guaramiranga', 'gramado'] }
];
const porSlug = slug => document.querySelector(`.pacote[data-slug=${slug}]`);
function abrirPromo(promo) {
    document.querySelectorAll('.item-plano').forEach(i => { if (i.querySelector('h3').textContent === promo.plano) i.querySelector('.btn').click(); });
    const combo = planoCorpo.querySelector('.combo');
    promo.slugs.forEach(s => { combo.querySelector(`[value=${s}]`).checked = true; });
    combo.dispatchEvent(new Event('change', { bubbles: true }));
}
// Uma foto do destino: carrega pelo mesmo caminho das capas (carregar) e, se falhar, fica o degradê com o nome, nunca o texto alternativo solto.
function fotoDoDestino(pacote) {
    const quadro = no('div', { className: 'promo-foto' }, no('span', { className: 'promo-foto-nome', textContent: pacote.dataset.destino }));
    carregar(`${pasta(pacote)}/capa.jpg`).then(img => { img.alt = ''; quadro.prepend(img); }, () => quadro.classList.add('sem-foto'));
    return quadro;
}
{
    const cartoes = PROMOS.filter(p => p.slugs.every(porSlug)).map(promo => {
        const lista = promo.slugs.map(porSlug), desc = DESCONTO[lista.length];
        const cheio = lista.reduce((t, p) => t + precoDe(p), 0), promocional = Math.round(cheio * (1 - desc));
        return no('article', { className: 'promo' },
            no('div', { className: 'promo-fotos', style: `--n:${lista.length}` }, no('span', { className: 'promo-selo', textContent: `${desc * 100}% off` }), ...lista.map(fotoDoDestino)),
            no('div', { className: 'promo-corpo' },
                no('h3', { textContent: promo.nome }),
                no('ul', { className: 'promo-destinos', ariaLabel: 'Destinos incluídos' }, ...lista.map(p => no('li', { textContent: p.dataset.destino }))),
                no('p', { className: 'promo-preco' },
                    no('span', {}, 'De ', no('s', { textContent: reais(cheio) })),
                    no('strong', { textContent: reais(promocional) }),
                    no('small', { textContent: `por pessoa. Você economiza ${reais(cheio - promocional)}.` })),
                no('ul', { className: 'promo-condicoes' },
                    no('li', { textContent: `Combo do plano ${promo.plano}: ${lista.length} destinos` }),
                    no('li', { textContent: 'Preço por pessoa, em quarto duplo' }),
                    no('li', { textContent: 'Datas a combinar, sujeito a vagas' })),
                no('button', { type: 'button', className: 'btn btn-laranja', textContent: 'Quero esta promoção', onclick: () => abrirPromo(promo) })));
    });
    if (cartoes.length) {
        document.querySelector('.list-promocoes').replaceChildren(...cartoes);
        document.getElementById('promocoes').hidden = false;
    }
}

// Rede de segurança para qualquer <img> do site: se uma foto falhar, some o texto alternativo solto e aparece o degradê da marca.
const falhou = img => { img.alt = ''; img.classList.add('falhou'); };
document.addEventListener('error', e => { if (e.target.tagName === 'IMG') falhou(e.target); }, true);
document.querySelectorAll('img').forEach(i => { if (i.complete && i.currentSrc && !i.naturalWidth) falhou(i); });

// Entrada suave: os blocos aparecem ao rolar. Só roda com JS e se a pessoa não pediu menos movimento.
if (!matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
    const observador = new IntersectionObserver(entradas => entradas.forEach(en => {
        if (!en.isIntersecting) return;
        en.target.classList.add('visivel');
        observador.unobserve(en.target);
        setTimeout(() => en.target.classList.remove('revela', 'visivel'), 800); // devolve o elemento às regras normais (hover etc.)
    }), { threshold: .12 });
    const alvos = () => document.querySelectorAll('main > section:not(.hero) h2, .promo, .item-servicos, .como-funciona li, .diferencial, #depoimentos figure, .contato-card, .cta-conteudo');
    // pequena espera para os destaques (criados depois que as fotos carregam) entrarem na lista
    setTimeout(() => alvos().forEach(el => { el.classList.add('revela'); observador.observe(el); }), 400);
}

// Depoimentos no celular: pontos que acompanham o deslize e levam ao card escolhido.
{
    const lista = document.querySelector('.depoimentos-lista'), cards = [...lista.children], pontos = document.getElementById('dep-pontos');
    pontos.replaceChildren(...cards.map((c, i) => no('button', { type: 'button', ariaLabel: `Depoimento ${i + 1} de ${cards.length}`,
        onclick: () => lista.scrollTo({ left: c.offsetLeft - (lista.clientWidth - c.offsetWidth) / 2, behavior: 'smooth' }) })));
    const marcar = () => {
        const centro = lista.scrollLeft + lista.clientWidth / 2;
        const distancia = c => Math.abs(c.offsetLeft + c.offsetWidth / 2 - centro);
        const atual = cards.reduce((m, c, i) => distancia(c) < distancia(cards[m]) ? i : m, 0);
        [...pontos.children].forEach((p, i) => p.setAttribute('aria-current', String(i === atual)));
    };
    lista.addEventListener('scroll', marcar, { passive: true });
    marcar();
}

// Redes sociais fictícias: o link não leva a lugar nenhum.
document.querySelectorAll('a[data-ficticio]').forEach(a => a.addEventListener('click', e => e.preventDefault()));


// Banner de promoções: campanhas publicadas com "aparece no banner". Sem servidor ou sem campanhas, o banner fica escondido.
(async () => {
    const caixa = document.getElementById('camp-banner');
    let lista;
    try {
        const r = await fetch('/api/promocoes');
        if (!(r.headers.get('content-type') || '').includes('json')) return;
        lista = (await r.json()).filter(c => c.banner);
    } catch (e) { return; }
    if (!lista.length) return;
    const el = (tag, props = {}, ...filhos) => { const { dataset, ...resto } = props; const e = Object.assign(document.createElement(tag), resto); Object.assign(e.dataset, dataset); e.append(...filhos); return e; };
    const slides = lista.map(c => el('div', { className: 'camp-slide', dataset: { cor: c.banner_cor }, hidden: true },
        el('div', { className: 'flex-container camp-slide-in' },
            el('div', {}, el('span', { className: 'camp-selo', textContent: c.tipo_rotulo }), el('strong', { textContent: c.titulo }), el('p', { textContent: [c.rotulo_desconto, c.descricao].filter(Boolean).join(' · ') })),
            el('a', { className: 'camp-cta', href: `./promocoes.html#c-${c.id}`, textContent: 'Ver promoção' }))));
    const pontos = lista.map((c, i) => el('button', { type: 'button', ariaLabel: `Promoção ${i + 1} de ${lista.length}: ${c.titulo}`, onclick: () => mostrar(i, true) }));
    let atual = 0, tempo;
    function mostrar(i, manual) {
        atual = i;
        slides.forEach((s, k) => { s.hidden = k !== i; });
        pontos.forEach((p, k) => p.setAttribute('aria-current', k === i ? 'true' : 'false'));
        clearInterval(tempo);
        if (!manual && lista.length > 1 && !matchMedia('(prefers-reduced-motion: reduce)').matches) tempo = setInterval(() => mostrar((atual + 1) % lista.length), 6000);
        else if (manual) tempo = null;
    }
    caixa.replaceChildren(...slides, ...(lista.length > 1 ? [el('div', { className: 'camp-pontos' }, ...pontos)] : []));
    caixa.hidden = false;
    mostrar(0);
    try {
        const vistas = JSON.parse(sessionStorage.getItem('camp-vistas') || '[]'), novas = lista.map(c => c.id).filter(i => !vistas.includes(i));
        if (novas.length) {
            sessionStorage.setItem('camp-vistas', JSON.stringify([...vistas, ...novas]));
            fetch('/api/promocoes/visualizacoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids: novas.slice(0, 20) }) }).catch(() => {});
        }
    } catch (e) {}
})();
