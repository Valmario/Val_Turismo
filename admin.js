// Painel administrativo da Val Turismos. Menu e permissões vêm da API (/api/painel/menu); cada seção usa o mesmo motor de cadastro (crud).
const $ = s => document.querySelector(s);
const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const reais = v => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const dataBR = iso => iso ? new Date(`${iso.slice(0, 10)}T12:00`).toLocaleDateString('pt-BR') : '';
const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.entries(e.campos).map(([k, v]) => `${k}: ${v}`).join(' | ') : e.mensagem;
const aTexto = v => Array.isArray(v) ? v.map(i => typeof i === 'object' ? Object.values(i).join(' | ') : i).join('\n') : v ?? '';
const resumo = f => f.querySelector('.reserva-resumo');

const raiz = document.documentElement, botaoTema = $('.theme-toggle');
botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});

async function api(caminho, { metodo = 'GET', corpo } = {}) {
    let r;
    try {
        r = await fetch(`/api${caminho}`, { method: metodo, headers: { 'Content-Type': 'application/json' }, body: corpo ? JSON.stringify(corpo) : metodo !== 'GET' ? '{}' : undefined });
    } catch (e) {
        throw { mensagem: 'Não consegui falar com o servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' };
    }
    const dados = await r.json().catch(() => ({}));
    if (!r.ok) throw dados.erro || { mensagem: 'Erro inesperado.' };
    return dados;
}

// ---------- formulário em janela (usado por todas as seções) ----------
const dlg = $('#dlg-form'), fdlg = $('#form-dialogo');
let aoEnviar = null, camposAtuais = [];
$('#dlg-cancelar').addEventListener('click', () => dlg.close());

async function campoEl(c, v) {
    if (c.tipo === 'check') return el('label', { className: 'adm-check' }, el('input', { type: 'checkbox', name: c.n, checked: !!v }), ' ' + c.rotulo);
    if (c.tipo === 'multi') return el('fieldset', { className: 'campo' }, el('legend', { textContent: c.rotulo }),
        ...c.opcoes.map(([valor, nome]) => el('label', {}, el('input', { type: 'checkbox', name: c.n, value: valor, checked: (v || []).includes(valor) }), ' ' + nome + ' ')));
    let entrada;
    if (c.tipo === 'area') entrada = el('textarea', { name: c.n, rows: 3, value: aTexto(v) });
    else if (c.tipo === 'select') {
        const opcoes = typeof c.opcoes === 'function' ? await c.opcoes() : c.opcoes;
        entrada = el('select', { name: c.n }, ...opcoes.map(o => Array.isArray(o) ? new Option(o[1], o[0]) : new Option(o, o)));
        if (v !== undefined && v !== null) entrada.value = v;
    } else entrada = el('input', { type: c.tipo || 'text', name: c.n, value: v ?? '', ...(c.tipo === 'number' ? { step: c.passo || '1' } : {}), ...(c.tipo === 'password' ? { autocomplete: 'new-password' } : {}) });
    return el('label', { className: 'campo' }, c.rotulo + ' ', entrada, ...(c.ajuda ? [el('small', { textContent: c.ajuda })] : []));
}

async function abrirForm(titulo, campos, valores, enviar) {
    $('#dlg-form-titulo').textContent = titulo;
    camposAtuais = campos; aoEnviar = enviar;
    $('#dlg-campos').replaceChildren(...await Promise.all(campos.map(c => campoEl(c, valores?.[c.n] ?? c.padrao))));
    resumo(fdlg).textContent = '';
    dlg.showModal();
}
fdlg.addEventListener('submit', async e => {
    e.preventDefault();
    const corpo = {};
    for (const c of camposAtuais) {
        const campo = fdlg.querySelectorAll(`[name="${c.n}"]`);
        if (c.tipo === 'check') corpo[c.n] = campo[0].checked;
        else if (c.tipo === 'multi') corpo[c.n] = [...campo].filter(i => i.checked).map(i => i.value);
        else if (c.tipo === 'number') corpo[c.n] = campo[0].value === '' ? null : Number(campo[0].value);
        else corpo[c.n] = c.vazio_null && campo[0].value === '' ? null : campo[0].value;
    }
    try { await aoEnviar(corpo); dlg.close(); } catch (err) { resumo(fdlg).textContent = msgErro(err); }
});

// ---------- motor de cadastro: consulta, busca, cadastro, edição e exclusão ----------
function crud(alvo, cfg) {
    const aviso = el('p', { role: 'status', className: 'adm-aviso' });
    const corpoTabela = el('tbody');
    const busca = el('input', { type: 'search', placeholder: 'Buscar na lista', ariaLabel: 'Buscar na lista', className: 'adm-busca' });
    const barra = el('div', { className: 'adm-barra-ferramentas' }, busca, ...(cfg.filtros || []));
    let itens = [];
    const camposDe = x => (x ? cfg.camposEditar || cfg.campos : cfg.camposNovo || cfg.campos).filter(c => !(x ? c.so_novo : c.so_edicao));
    const tentar = async fn => { try { await fn(); await recarregar(); } catch (err) { aviso.textContent = msgErro(err); } };
    const botao = (t, fn, cls = '') => el('button', { type: 'button', className: `adm-btn ${cls}`, textContent: t, onclick: fn });
    const abrir = x => abrirForm(x ? `Editar: ${cfg.nome(x)}` : cfg.novo.rotulo, camposDe(x), x ? (cfg.ler ? cfg.ler(x) : x) : {}, async corpo => {
        corpo = { ...corpo, ...(cfg.fixos || {}) };
        if (cfg.ajustar) corpo = cfg.ajustar(corpo, x);
        await (x ? cfg.editar(x, corpo) : cfg.novo.salvar(corpo));
        await recarregar();
    });
    if (cfg.novo && cfg.podeEditar) barra.append(botao(cfg.novo.rotulo, () => abrir(null), 'pri'));
    function desenhar() {
        const q = busca.value.trim().toLowerCase();
        const linhas = itens.filter(x => !q || JSON.stringify(Object.values(x)).toLowerCase().includes(q));
        corpoTabela.replaceChildren(...(linhas.length ? linhas.map(x => {
            const acoes = el('td', { className: 'adm-acoes-linha' });
            if (cfg.podeEditar && cfg.editar) acoes.append(botao('Editar', () => abrir(x)));
            acoes.append(...(cfg.extras ? cfg.extras(x, tentar, botao) : []));
            if (cfg.podeExcluir && cfg.excluir) acoes.append(botao('Excluir', () => { if (confirm(`Excluir "${cfg.nome(x)}"? Isso não pode ser desfeito.`)) tentar(() => cfg.excluir(x)); }, 'perigo'));
            return el('tr', {}, ...cfg.colunas.map(([, f]) => el('td', {}, f(x) ?? '')), acoes);
        }) : [el('tr', {}, el('td', { colSpan: cfg.colunas.length + 1, textContent: 'Nenhum registro.' }))]));
    }
    async function recarregar() { aviso.textContent = ''; itens = await cfg.lista(); desenhar(); }
    busca.addEventListener('input', desenhar);
    const tabela = el('table', { className: 'adm-tabela' }, el('thead', {}, el('tr', {}, ...cfg.colunas.map(([r]) => el('th', { scope: 'col', textContent: r })), el('th', { scope: 'col', textContent: 'Ações' }))), corpoTabela);
    alvo.replaceChildren(...(cfg.titulo ? [el('h2', { textContent: cfg.titulo })] : []), ...(cfg.texto ? [el('p', { textContent: cfg.texto })] : []), barra, aviso, el('div', { className: 'adm-rolagem' }, tabela));
    recarregar().catch(err => { aviso.textContent = msgErro(err); });
    cfg.recarregar = recarregar;
    return cfg;
}

function baixarCsv(arquivo, colunas, linhas) {
    const linha = a => a.map(c => `"${String(c ?? '').replace(/"/g, '""')}"`).join(';');
    const url = URL.createObjectURL(new Blob(['\ufeff' + [colunas, ...linhas].map(linha).join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    const a = el('a', { href: url, download: arquivo }); document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}
const selo = (texto, tipo = '') => el('span', { className: `adm-selo ${tipo}`, textContent: texto });
const ativoSelo = (ok, sim = 'Ativo', nao = 'Inativo') => selo(ok ? sim : nao, ok ? 'ok' : 'aviso');
const lista = (v, max = 60) => { const t = Array.isArray(v) ? v.join(', ') : v || ''; return t.length > max ? t.slice(0, max) + '…' : t; };
const opcoesDestino = async () => (await api('/destinos')).map(d => [d.slug, d.nome]);
const opcoesPacote = async () => (await api('/admin/pacotes')).map(p => [p.slug, p.nome]);

// ---------- gráficos (SVG simples, herdam as cores do tema) ----------
const MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const rotuloMes = m => MES[Number(m.slice(5)) - 1];
function graficoBarras(titulo, meses, valores, fmt) {
    const ML = 76, max = Math.max(...valores, 1), l = 560, h = 190, base = 160, larg = (l - ML) / valores.length;
    const barras = valores.map((v, i) => `<rect class="adm-barra" x="${ML + i * larg + larg * .15}" y="${base - (v / max) * 130}" width="${larg * .7}" height="${(v / max) * 130}" rx="3"><title>${rotuloMes(meses[i])}/${meses[i].slice(2, 4)}: ${fmt(v)}</title></rect>
        <text class="adm-rot" x="${ML + i * larg + larg / 2}" y="${base + 16}" text-anchor="middle">${rotuloMes(meses[i])}</text>`).join('');
    return `<svg viewBox="0 0 ${l} ${h}" role="img" aria-label="${titulo}: ${meses.map((m, i) => `${rotuloMes(m)} ${fmt(valores[i])}`).join(', ')}">
        <line class="adm-eixo" x1="${ML}" y1="${base}" x2="${l}" y2="${base}"/><line class="adm-grade" x1="${ML}" y1="${base - 130}" x2="${l}" y2="${base - 130}"/>
        <text class="adm-rot" x="${ML - 6}" y="${base - 126}" text-anchor="end">${fmt(max)}</text>${barras}</svg>`;
}
function graficoLinhas(titulo, meses, series) {
    const ML = 76, max = Math.max(...series.flatMap(s => s.valores), 1), l = 560, h = 190, base = 160, passo = (l - ML - 16) / (meses.length - 1);
    const ponto = (v, i) => `${ML + i * passo},${base - (v / max) * 130}`;
    const linhas = series.map((s, k) => `<polyline class="adm-linha s${k}" points="${s.valores.map(ponto).join(' ')}"/>` +
        s.valores.map((v, i) => `<circle class="adm-ponto s${k}" cx="${ML + i * passo}" cy="${base - (v / max) * 130}" r="3.5"><title>${s.nome} em ${rotuloMes(meses[i])}: ${v}</title></circle>`).join('')).join('');
    const eixo = meses.map((m, i) => `<text class="adm-rot" x="${ML + i * passo}" y="${base + 16}" text-anchor="middle">${rotuloMes(m)}</text>`).join('');
    return `<svg viewBox="0 0 ${l} ${h}" role="img" aria-label="${titulo}: ${series.map(s => `${s.nome} ${s.valores.join(', ')}`).join('; ')}">
        <line class="adm-eixo" x1="${ML}" y1="${base}" x2="${l}" y2="${base}"/><line class="adm-grade" x1="${ML}" y1="${base - 130}" x2="${l}" y2="${base - 130}"/>
        <text class="adm-rot" x="${ML - 6}" y="${base - 126}" text-anchor="end">${max}</text>${linhas}${eixo}</svg>
        <p class="adm-legenda">${series.map((s, k) => `<span class="adm-chave s${k}"></span> ${s.nome}`).join(' &nbsp; ')}</p>`;
}
function barrasH(itens, fmt = v => v) {
    const max = Math.max(...itens.map(i => i.valor), 1);
    return el('div', { className: 'adm-hbarras' }, ...itens.map(i => el('div', { className: 'adm-hbarra' }, el('span', { textContent: i.nome }),
        el('div', { className: 'adm-trilho', role: 'presentation' }, el('i', { style: `width:${Math.max(3, 100 * i.valor / max)}%` })), el('b', { textContent: fmt(i.valor) }))));
}
const cartaoGrafico = (titulo, ...filhos) => el('section', { className: 'adm-cartao' }, el('h3', { textContent: titulo }), ...filhos);
const html = (s) => { const d = el('div', { className: 'adm-svg' }); d.innerHTML = s; return d; };

// ---------- seções ----------
async function dashboard(alvo) {
    const d = await api('/painel/dashboard'), i = d.indicadores, s = i.reservas_por_status;
    const kpi = (valor, rotulo, nota = '') => el('div', { className: 'adm-kpi' }, el('strong', { textContent: valor }), el('span', { textContent: rotulo }), ...(nota ? [el('small', { textContent: nota })] : []));
    alvo.replaceChildren(
        el('p', { className: 'adm-aviso', textContent: d.aviso }),
        el('div', { className: 'adm-kpis' }, kpi(i.clientes, 'Total de clientes', `${i.clientes_ativos} com conta ativa`), kpi(i.reservas, 'Reservas', `${s.confirmada || 0} confirmadas · ${s.pendente || 0} pendentes`),
            kpi(i.orcamentos_pendentes, 'Orçamentos pendentes', 'novos e em contato'), kpi(i.pacotes, 'Pacotes cadastrados', `${i.pacotes_ativos} ativos`),
            kpi(reais(i.faturamento), 'Faturamento simulado', `${reais(i.pagamentos_pendentes)} a compensar`), kpi(i.solicitacoes_abertas, 'Atendimentos em aberto')),
        el('div', { className: 'adm-grade-cartoes' },
            cartaoGrafico('Faturamento mensal (R$)', html(graficoBarras('Faturamento mensal', d.meses, d.mensal.faturamento, v => reais(v).replace(/,00$/, '')))),
            cartaoGrafico('Reservas e orçamentos por mês', html(graficoLinhas('Reservas e orçamentos por mês', d.meses, [{ nome: 'Reservas', valores: d.mensal.reservas }, { nome: 'Orçamentos', valores: d.mensal.orcamentos }]))),
            cartaoGrafico('Novos clientes por mês', html(graficoBarras('Novos clientes por mês', d.meses, d.mensal.clientes, v => String(v)))),
            cartaoGrafico('Reservas por status', barrasH(['pendente', 'confirmada', 'concluida', 'cancelada'].map(k => ({ nome: k[0].toUpperCase() + k.slice(1), valor: s[k] || 0 })))),
            cartaoGrafico('Destinos mais procurados', barrasH(d.destinos_procurados.map(x => ({ nome: x.nome, valor: x.reservas + x.orcamentos })), v => `${v} procuras`)),
            cartaoGrafico('Pacotes mais vendidos', barrasH(d.pacotes_vendidos.map(x => ({ nome: x.nome, valor: x.vendas })), v => `${v} vendas`))));
}

function secaoClientes(alvo, p) {
    const A = p.editar;
    crud(alvo, {
        extras: (x, t, botao) => [botao('CRM', () => { location.hash = `#crm/cliente/${x.id}`; })],
        titulo: 'Clientes', texto: A ? 'Cadastre, edite e consulte contas de clientes. Quem já tem reservas, pedidos ou atendimentos não pode ser excluído: desative a conta.' : 'Consulta do cadastro de clientes.',
        lista: () => api('/painel/clientes'), nome: x => x.nome, podeEditar: A, podeExcluir: A,
        colunas: [['Nome', x => x.nome], ['E-mail', x => x.email], ['Telefone', x => x.telefone], ['Cidade', x => x.cidade || ''], ['Reservas', x => x.reservas], ['Situação', x => ativoSelo(x.ativo, 'Ativo', 'Desativado')]],
        campos: [{ n: 'nome', rotulo: 'Nome' }, { n: 'email', rotulo: 'E-mail', tipo: 'email' }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' }, { n: 'cidade', rotulo: 'Cidade' },
            { n: 'endereco', rotulo: 'Endereço', so_edicao: true }, { n: 'data_nascimento', rotulo: 'Data de nascimento', tipo: 'date', so_edicao: true }, { n: 'emergencia_nome', rotulo: 'Contato de emergência (nome)', so_edicao: true },
            { n: 'emergencia_telefone', rotulo: 'Contato de emergência (telefone)', tipo: 'tel', so_edicao: true }, { n: 'senha', rotulo: 'Senha inicial', tipo: 'password', so_novo: true, ajuda: 'Mínimo de 8 caracteres, com letras e números.' },
            { n: 'nova_senha', rotulo: 'Nova senha (opcional)', tipo: 'password', so_edicao: true, ajuda: 'Deixe em branco para manter a atual.' }, { n: 'ativo', rotulo: 'Conta ativa', tipo: 'check', so_edicao: true }],
        novo: { rotulo: 'Novo cliente', salvar: c => api('/painel/clientes', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/painel/clientes/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/painel/clientes/${x.id}`, { metodo: 'DELETE' }) });
}

const UFS = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'];
function secaoDestinos(alvo, p) {
    crud(alvo, {
        titulo: 'Destinos', texto: 'Catálogo de destinos. Rascunhos não aparecem no site.', lista: () => api('/admin/destinos'), nome: x => x.nome, podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Destino', x => x.nome], ['Local', x => [x.cidade, x.estado, x.pais].filter(Boolean).join(', ')], ['Categorias', x => lista(x.categorias)], ['Pacotes', x => x.n_pacotes], ['Situação', x => ativoSelo(x.publicado, 'Publicado', 'Rascunho')]],
        campos: [{ n: 'nome', rotulo: 'Nome' }, { n: 'pais', rotulo: 'País', padrao: 'Brasil' }, { n: 'uf', rotulo: 'Estado (UF), se for no Brasil', tipo: 'select', opcoes: UFS }, { n: 'estado', rotulo: 'Estado ou província, se for no exterior' },
            { n: 'cidade', rotulo: 'Cidade' }, { n: 'descricao', rotulo: 'Descrição (mín. 20 caracteres)', tipo: 'area' }, { n: 'melhor_epoca', rotulo: 'Melhor época para visitar' },
            { n: 'categorias', rotulo: 'Categorias', tipo: 'multi', opcoes: [['praias', 'Praias'], ['serras', 'Serras'], ['natureza', 'Natureza'], ['aventura', 'Aventura'], ['cultural', 'Cultural'], ['romantico', 'Românticas'], ['familia', 'Em família'], ['urbano', 'Cidades e capitais'], ['ilhas', 'Ilhas']] },
            { n: 'continente', rotulo: 'Continente (destinos do exterior)', tipo: 'select', opcoes: ['América do Sul', 'Europa', 'América do Norte', 'América Central', 'Ásia', 'África', 'Oceania'].map(c => [c, c]) },
            { n: 'duracao', rotulo: 'Duração recomendada (ex.: 3 a 4 dias)' }, { n: 'experiencia', rotulo: 'Tipo de experiência' },
            { n: 'pontos', rotulo: 'Pontos turísticos (um por linha)', tipo: 'area' }, { n: 'atracoes', rotulo: 'Principais atrações (uma por linha)', tipo: 'area' }, { n: 'passeios', rotulo: 'Sugestões de passeios (um por linha)', tipo: 'area' },
            { n: 'latitude', rotulo: 'Latitude', tipo: 'number', passo: 'any' }, { n: 'longitude', rotulo: 'Longitude', tipo: 'number', passo: 'any' }, { n: 'fotos', rotulo: 'Quantidade de fotos', tipo: 'number', padrao: 0 },
            { n: 'destaque', rotulo: 'Destaque no catálogo', tipo: 'check' }, { n: 'publicado', rotulo: 'Publicado no site', tipo: 'check' }],
        ajustar: c => { if (c.pais.trim() === 'Brasil') { delete c.estado; delete c.continente; } else delete c.uf; return c; },
        novo: { rotulo: 'Novo destino', salvar: c => api('/admin/destinos', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/admin/destinos/${x.slug}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/admin/destinos/${x.slug}`, { metodo: 'DELETE' }),
        extras: (x, tentar, botao) => [el('a', { className: 'adm-btn', href: `./destino.html?slug=${x.slug}`, textContent: 'Ver página' }),
            botao(x.publicado ? 'Despublicar' : 'Publicar', () => tentar(() => api(`/admin/destinos/${x.slug}`, { metodo: 'PATCH', corpo: { publicado: !x.publicado } })))] });
}

function secaoPacotes(alvo, p, pacote = null) {
    if (pacote) return subvisao(alvo, pacote, p);
    crud(alvo, {
        titulo: 'Pacotes', texto: 'Preços, vagas, condições, saídas e roteiro de cada pacote.', lista: () => api('/admin/pacotes'), nome: x => x.nome, podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Pacote', x => x.nome], ['Destino', x => x.destino], ['Duração', x => `${x.dias}d/${x.noites}n`], ['Valor', x => reais(x.preco)], ['Vagas', x => x.vagas], ['Situação', x => ativoSelo(x.ativo)]],
        campos: [{ n: 'nome', rotulo: 'Nome' }, { n: 'destino_slug', rotulo: 'Destino', tipo: 'select', opcoes: opcoesDestino }, { n: 'descricao', rotulo: 'Descrição (mín. 10 caracteres)', tipo: 'area' },
            { n: 'dias', rotulo: 'Dias', tipo: 'number' }, { n: 'noites', rotulo: 'Noites', tipo: 'number' }, { n: 'transporte', rotulo: 'Transporte', tipo: 'select', opcoes: [['aviao', 'Aéreo'], ['onibus', 'Ônibus'], ['translado', 'Translado'], ['local', 'Transporte local']] },
            { n: 'perfil', rotulo: 'Perfil', tipo: 'select', opcoes: [['praia', 'Praia'], ['estrada', 'Estrada']] }, { n: 'preco', rotulo: 'Valor por pessoa (R$)', tipo: 'number' },
            { n: 'preco_casal', rotulo: 'Valor para casal (R$, opcional)', tipo: 'number', vazio_null: true }, { n: 'categorias', rotulo: 'Categorias (nacional ou internacional vem do destino)', tipo: 'multi', opcoes: [['familiar', 'Familiar'], ['romantico', 'Romântico'], ['excursao', 'Excursão'], ['promocional', 'Promocional']] },
            { n: 'hospedagem', rotulo: 'Hospedagem' }, { n: 'alimentacao', rotulo: 'Alimentação' }, { n: 'passeios', rotulo: 'Passeios inclusos (um por linha)', tipo: 'area' }, { n: 'nao_inclui', rotulo: 'Serviços não inclusos (um por linha)', tipo: 'area' },
            { n: 'formas_pagamento', rotulo: 'Formas de pagamento', tipo: 'multi', opcoes: [['pix', 'Pix'], ['cartao', 'Cartão'], ['boleto', 'Boleto']], padrao: ['pix', 'cartao', 'boleto'] }, { n: 'condicoes', rotulo: 'Condições comerciais', tipo: 'area' }, { n: 'ativo', rotulo: 'Ativo (visível no site)', tipo: 'check', padrao: true }],
        novo: { rotulo: 'Novo pacote', salvar: c => api('/admin/pacotes', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/admin/pacotes/${x.slug}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/admin/pacotes/${x.slug}`, { metodo: 'DELETE' }),
        extras: (x, tentar, botao) => [botao('Saídas', () => secaoPacotes(alvo, p, { ...x, aba: 'saidas' })), botao('Roteiro', () => secaoPacotes(alvo, p, { ...x, aba: 'roteiro' })),
            botao(x.ativo ? 'Desativar' : 'Ativar', () => tentar(() => api(`/admin/pacotes/${x.slug}`, { metodo: 'PATCH', corpo: { ativo: !x.ativo } })))] });
}

// Saídas (datas e vagas) e roteiro de um pacote, com o mesmo motor de cadastro.
function subvisao(alvo, pacote, p) {
    const lugar = el('div');
    const voltar = el('button', { type: 'button', className: 'adm-btn', textContent: '← Voltar aos pacotes', onclick: () => secaoPacotes(alvo, p) });
    const abas = el('div', { className: 'adm-abas' }, ...[['saidas', 'Saídas'], ['roteiro', 'Roteiro']].map(([k, t]) => el('button', { type: 'button', className: 'adm-btn' + (pacote.aba === k ? ' pri' : ''), textContent: t, onclick: () => secaoPacotes(alvo, p, { ...pacote, aba: k }) })));
    alvo.replaceChildren(el('h2', { textContent: pacote.nome }), voltar, abas, lugar);
    if (pacote.aba === 'saidas') crud(lugar, {
        texto: 'Datas de saída e vagas. A data precisa ser futura.', lista: async () => (await api('/admin/pacotes')).find(x => x.slug === pacote.slug).saidas_admin, nome: x => dataBR(x.data), podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Saída', x => dataBR(x.data)], ['Retorno', x => dataBR(x.retorno)], ['Vagas', x => `${x.vagas_disponiveis} livres de ${x.vagas_total}`]],
        campos: [{ n: 'data', rotulo: 'Data de saída', tipo: 'date' }, { n: 'vagas', rotulo: 'Total de vagas', tipo: 'number' }], ler: x => ({ data: x.data, vagas: x.vagas_total }),
        novo: { rotulo: 'Nova saída', salvar: c => api('/admin/saidas', { metodo: 'POST', corpo: { ...c, pacote: pacote.slug } }) },
        editar: (x, c) => api(`/admin/saidas/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/admin/saidas/${x.id}`, { metodo: 'DELETE' }) });
    else crud(lugar, {
        texto: 'Programação diária (dia 1, 2, 3…) e informações importantes (dia 0). O cliente vê o roteiro em "Meu roteiro".', lista: () => api(`/admin/servicos/roteiro?pacote=${pacote.slug}`), nome: x => x.titulo, podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Dia', x => x.dia === 0 ? 'Info' : x.dia], ['Horário', x => x.horario], ['Tipo', x => x.tipo], ['Título', x => x.titulo], ['Local', x => x.local]], fixos: { pacote_slug: pacote.slug },
        campos: [{ n: 'dia', rotulo: 'Dia (0 = informações importantes)', tipo: 'number', padrao: 1 }, { n: 'horario', rotulo: 'Horário (HH:MM, opcional)', tipo: 'time' },
            { n: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: ['atividade', 'passeio', 'ponto', 'refeicao', 'traslado', 'info'] }, { n: 'titulo', rotulo: 'Título' }, { n: 'local', rotulo: 'Local' },
            { n: 'endereco', rotulo: 'Endereço (fictício)' }, { n: 'descricao', rotulo: 'Descrição', tipo: 'area' }],
        novo: { rotulo: 'Novo item', salvar: c => api('/admin/servicos/roteiro', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/admin/servicos/roteiro/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/admin/servicos/roteiro/${x.id}`, { metodo: 'DELETE' }) });
}

const crudGenerico = (base, { novo, ...resto }) => ({ lista: () => api(`/admin/servicos/${base}`), novo: { rotulo: novo, salvar: c => api(`/admin/servicos/${base}`, { metodo: 'POST', corpo: c }) },
    editar: (x, c) => api(`/admin/servicos/${base}/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/admin/servicos/${base}/${x.id}`, { metodo: 'DELETE' }), ...resto });
const ATIVO = { n: 'ativo', rotulo: 'Ativo', tipo: 'check', padrao: true };
const alternar = base => (x, tentar, botao) => [botao(x.ativo ? 'Desativar' : 'Ativar', () => tentar(() => api(`/admin/servicos/${base}/${x.id}`, { metodo: 'PATCH', corpo: { ativo: !x.ativo } })))];

const CAT_MAPA = { praia: 'Praia', restaurante: 'Restaurante', parque: 'Parque e natureza', ponto_turistico: 'Ponto turístico', aeroporto: 'Aeroporto', rodoviaria: 'Terminal rodoviário' };
function secaoServicos(alvo, p) {
    const abas = { voos: 'Passagens aéreas', hoteis: 'Hospedagens', veiculos: 'Aluguel de veículos', documentos: 'Documentos dos clientes', pontos: 'Pontos do mapa' };
    const cfgs = {
        voos: crudGenerico('voos', { novo: 'Novo voo', nome: x => `${x.origem} → ${x.destino}`, extras: alternar('voos'),
            colunas: [['Rota', x => `${x.origem} → ${x.destino}`], ['Companhia', x => `${x.companhia} ${x.numero}`], ['Horário', x => `${x.partida}-${x.chegada}`], ['Escalas', x => x.escalas], ['Valor', x => reais(x.preco)], ['Situação', x => ativoSelo(x.ativo)]],
            campos: [{ n: 'companhia', rotulo: 'Companhia (fictícia)' }, { n: 'numero', rotulo: 'Número do voo' }, { n: 'origem', rotulo: 'Origem' }, { n: 'destino', rotulo: 'Destino' }, { n: 'partida', rotulo: 'Partida', tipo: 'time' }, { n: 'chegada', rotulo: 'Chegada', tipo: 'time' },
                { n: 'escalas', rotulo: 'Escalas (0 a 2)', tipo: 'number', padrao: 0 }, { n: 'escalas_info', rotulo: 'Informações sobre a escala' }, { n: 'bagagem', rotulo: 'Bagagem' }, { n: 'preco', rotulo: 'Valor por passageiro, por trecho (R$)', tipo: 'number' }, ATIVO] }),
        hoteis: crudGenerico('hoteis', { novo: 'Novo hotel', nome: x => x.nome, extras: alternar('hoteis'),
            colunas: [['Hotel', x => x.nome], ['Destino', x => x.destino], ['Estrelas', x => '★'.repeat(x.categoria)], ['Quartos', x => x.quartos.length], ['Situação', x => ativoSelo(x.ativo)]],
            campos: [{ n: 'nome', rotulo: 'Nome do hotel' }, { n: 'destino_slug', rotulo: 'Destino', tipo: 'select', opcoes: opcoesDestino }, { n: 'localizacao', rotulo: 'Localização' }, { n: 'categoria', rotulo: 'Categoria (1 a 5 estrelas)', tipo: 'number' },
                { n: 'comodidades', rotulo: 'Comodidades (uma por linha)', tipo: 'area' }, { n: 'quartos', rotulo: 'Quartos (um por linha: Tipo | pessoas | diária R$)', tipo: 'area' },
                { n: 'avaliacoes', rotulo: 'Avaliações fictícias (Autor | nota 1 a 10 | comentário)', tipo: 'area' }, ATIVO] }),
        veiculos: crudGenerico('veiculos', { novo: 'Novo veículo', nome: x => x.modelo, extras: alternar('veiculos'),
            colunas: [['Modelo', x => x.modelo], ['Categoria', x => x.categoria], ['Cidade', x => x.cidade], ['Lugares', x => x.passageiros], ['Diária', x => reais(x.diaria)], ['Situação', x => ativoSelo(x.ativo)]],
            campos: [{ n: 'categoria', rotulo: 'Categoria', tipo: 'select', opcoes: ['economico', 'compacto', 'sedan', 'suv', 'minivan', 'executivo'] }, { n: 'modelo', rotulo: 'Modelo' }, { n: 'cidade', rotulo: 'Cidade' },
                { n: 'locais', rotulo: 'Locais de retirada e devolução (um por linha)', tipo: 'area' }, { n: 'passageiros', rotulo: 'Passageiros', tipo: 'number' }, { n: 'malas', rotulo: 'Malas', tipo: 'number' },
                { n: 'cambio', rotulo: 'Câmbio', tipo: 'select', opcoes: ['manual', 'automatico'] }, { n: 'diaria', rotulo: 'Diária (R$)', tipo: 'number' }, { n: 'condicoes', rotulo: 'Condições de locação', tipo: 'area' }, ATIVO] }),
        pontos: crudGenerico('pontos', { novo: 'Novo ponto', nome: x => x.nome,
            extras: (x, tentar, botao) => [botao(x.publicado ? 'Despublicar' : 'Publicar', () => tentar(() => api(`/admin/servicos/pontos/${x.id}`, { metodo: 'PATCH', corpo: { publicado: !x.publicado } })))],
            colunas: [['Ponto', x => x.nome], ['Categoria', x => CAT_MAPA[x.categoria]], ['Destino', x => x.destino || '—'], ['Região', x => x.regiao], ['Posição', x => `${x.latitude.toFixed(3)}, ${x.longitude.toFixed(3)}`], ['Situação', x => selo(x.publicado ? 'Publicado' : 'Rascunho', x.publicado ? 'ok' : 'aviso')]],
            campos: [{ n: 'nome', rotulo: 'Nome do ponto' }, { n: 'categoria', rotulo: 'Categoria (destinos e hotéis já aparecem no mapa pelos cadastros próprios)', tipo: 'select', opcoes: Object.entries(CAT_MAPA) },
                { n: 'destino_slug', rotulo: 'Destino relacionado (para foto e pacotes)', tipo: 'select', opcoes: async () => [['', 'Nenhum'], ...await opcoesDestino()] },
                { n: 'regiao', rotulo: 'Região', tipo: 'select', opcoes: [['ceara', 'Ceará'], ['nordeste', 'Nordeste'], ['brasil', 'Brasil'], ['exterior', 'Exterior']] },
                { n: 'latitude', rotulo: 'Latitude', tipo: 'number', passo: 'any' }, { n: 'longitude', rotulo: 'Longitude', tipo: 'number', passo: 'any' }, { n: 'endereco', rotulo: 'Endereço (demonstrativo)' },
                { n: 'descricao', rotulo: 'Descrição', tipo: 'area' }, { n: 'info', rotulo: 'Informações turísticas', tipo: 'area' }, { n: 'publicado', rotulo: 'Publicado no mapa', tipo: 'check', padrao: true }] }),
        documentos: crudGenerico('documentos', { novo: 'Novo documento', nome: x => x.titulo,
            colunas: [['Reserva', x => `#${x.reserva}`], ['Título', x => x.titulo], ['Criado em', x => dataBR(x.criado_em)]],
            campos: [{ n: 'reserva', rotulo: 'Número da reserva', tipo: 'number' }, { n: 'titulo', rotulo: 'Título' }, { n: 'conteudo', rotulo: 'Conteúdo (texto)', tipo: 'area' }] }) };
    const lugar = el('div');
    const abrirAba = k => {
        barra.querySelectorAll('button').forEach(b => b.classList.toggle('pri', b.dataset.k === k));
        crud(lugar, { ...cfgs[k], podeEditar: p.editar, podeExcluir: p.editar });
    };
    const barra = el('div', { className: 'adm-abas' }, ...Object.entries(abas).map(([k, t]) => el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: () => abrirAba(k) }, )));
    [...barra.children].forEach((b, i) => { b.dataset.k = Object.keys(abas)[i]; });
    alvo.replaceChildren(el('h2', { textContent: 'Serviços' }), el('p', { textContent: 'Passagens, hospedagens e veículos demonstrativos que aparecem em Serviços no site, e documentos anexados às reservas.' }), barra, lugar);
    abrirAba('voos');
}

const ESTADOS_RES = { pendente: ['Pendente', 'aviso'], confirmada: ['Confirmada', 'ok'], concluida: ['Concluída', 'ok'], cancelada: ['Cancelada', 'perigo'] };
function secaoReservas(alvo, p) {
    const filtro = el('select', { ariaLabel: 'Filtrar por status' }, new Option('Todos os status', ''), ...Object.entries(ESTADOS_RES).map(([k, v]) => new Option(v[0], k)));
    const cfg = crud(alvo, {
        titulo: 'Reservas', texto: 'Acompanhe e altere o andamento das reservas. Cancelar devolve as vagas e estorna pagamentos aprovados. Fase: Reserva = aguardando pagamento; Contratação confirmada = pagamento aprovado.', filtros: [filtro],
        lista: () => api(`/reservas${filtro.value ? `?status=${filtro.value}` : ''}`), nome: x => `Reserva #${x.id}`, podeEditar: p.editar, podeExcluir: p.editar && !p.so_admin.includes('excluir'),
        colunas: [['Nº', x => x.id], ['Data', x => dataBR(x.criado_em)], ['Cliente', x => x.cliente], ['Pacotes', x => lista(x.itens.map(i => i.nome))], ['Pessoas', x => x.pessoas], ['Total', x => reais(x.valor_total)], ['Fase', x => selo(...FASE_RES[x.status])], ['Status', x => selo(...ESTADOS_RES[x.status])]],
        campos: [{ n: 'cliente_id', rotulo: 'Cliente', tipo: 'select', opcoes: async () => (await api('/painel/clientes')).map(c => [c.id, c.nome]) }, { n: 'pacote', rotulo: 'Pacote', tipo: 'select', opcoes: opcoesPacote },
            { n: 'pessoas', rotulo: 'Pessoas (1 a 10)', tipo: 'number', padrao: 2 }, { n: 'data_desejada', rotulo: 'Data da viagem (com 7 dias ou mais de antecedência)', tipo: 'date' }],
        novo: p.so_admin.includes('criar') ? null : { rotulo: 'Nova reserva', salvar: c => api('/painel/reservas', { metodo: 'POST', corpo: { cliente_id: Number(c.cliente_id), pessoas: c.pessoas, itens: [{ pacote: c.pacote, data_desejada: c.data_desejada }] } }) },
        excluir: x => api(`/painel/reservas/${x.id}`, { metodo: 'DELETE' }),
        extras: (x, tentar, botao) => [botao('CRM', () => { location.hash = `#crm/cliente/${x.cliente_id}`; }), ...(x.proposta_id ? [botao('Proposta', () => { location.hash = `#orcamentos/proposta/${x.proposta_id}`; })] : []), ...(x.status === 'pendente' ? [botao('Confirmar', () => tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'confirmada' } })))] : []),
            ...(x.status === 'confirmada' ? [botao('Concluir', () => tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'concluida' } })))] : []),
            ...(['pendente', 'confirmada'].includes(x.status) ? [botao('Cancelar', () => { if (confirm(`Cancelar a reserva #${x.id}?`)) tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'cancelada' } })); })] : [])] });
    filtro.addEventListener('change', () => cfg.recarregar());
}

const ESTADOS_ORC = { novo: 'Novo', em_contato: 'Em contato', orcado: 'Orçado', fechado: 'Fechado', perdido: 'Perdido' };
const ESTADOS_PRO = { em_elaboracao: ['Em elaboração', 'aviso'], enviado: ['Enviado', 'aviso'], em_negociacao: ['Em negociação', 'aviso'], aprovado: ['Aprovado', 'ok'], recusado: ['Recusado', 'perigo'], expirado: ['Expirado', 'perigo'] };
const FASE_RES = { pendente: ['Reserva', 'aviso'], confirmada: ['Contratação confirmada', 'ok'], concluida: ['Contratação confirmada', 'ok'], cancelada: ['Cancelada', 'perigo'] };
const ITEM_CAT = [['pacote', 'Pacote'], ['transporte', 'Transporte'], ['hospedagem', 'Hospedagem'], ['passeio', 'Passeio'], ['outro', 'Outro']];
const PAGAMENTOS_PRO = [['pix', 'PIX'], ['cartao', 'Cartão'], ['boleto', 'Boleto']];
const TEXTO_FASES = 'Solicitação (pedido do cliente) → Orçamento (proposta enviada) → Reserva (aprovada, aguardando pagamento) → Contratação confirmada (pagamento aprovado).';
const fasesEl = fs => el('ol', { className: 'adm-fases', ariaLabel: 'Fases da venda' }, ...fs.map(f => { const li = el('li', { className: f.feito ? 'feito' : '' }, el('strong', { textContent: f.rotulo }), el('small', { textContent: f.detalhe })); return li; }));
const dialogoProposta = (() => { const d = el('dialog', { id: 'dlg-proposta', ariaLabel: 'Proposta comercial' }); document.body.append(d); return d; })();

// editor da proposta: dados da viagem, linhas de valores com total ao vivo, pagamento, validade e condições
async function editarProposta(inicial, salvar) {
    const novo = !inicial.id;
    const [clientes, destinos, pacotes] = await Promise.all([novo ? api('/painel/clientes') : [], opcoesDestino(), api('/pacotes')]);
    const campo = (rotulo, entrada) => el('label', { className: 'campo' }, rotulo + ' ', entrada);
    const entrada = (nome, tipo, v, extra = {}) => el('input', { name: nome, type: tipo, value: v ?? '', ...extra });
    const selecao = (nome, opcoes, v) => { const s = el('select', { name: nome }, ...opcoes.map(([a, b]) => new Option(b, a))); if (v !== undefined && v !== null) s.value = v; return s; };
    const hoje = new Date(); const em = n => new Date(hoje.getTime() + n * 864e5).toISOString().slice(0, 10);
    const ida = inicial.data_ida || em(45), validadeBase = inicial.validade || (em(15) < ida ? em(15) : ida);
    const cliente = novo ? selecao('cliente_id', clientes.map(c => [c.id, c.nome]), inicial.cliente_id) : null;
    const destino = selecao('destino', destinos, inicial.destino_slug), pacote = selecao('pacote', [], inicial.pacote_slug);
    const opcoesPacotes = () => { pacote.replaceChildren(new Option('Sem pacote (roteiro sob medida)', ''), ...pacotes.filter(p => p.destino_slug === destino.value).map(p => new Option(p.nome, p.slug))); pacote.value = inicial.pacote_slug && [...pacote.options].some(o => o.value === inicial.pacote_slug) ? inicial.pacote_slug : ''; };
    const adultos = entrada('adultos', 'number', inicial.adultos ?? 2, { min: 1, max: 10 }), criancas = entrada('criancas', 'number', inicial.criancas ?? 0, { min: 0, max: 9 });
    const passeios = el('textarea', { name: 'passeios', rows: 3, value: (inicial.passeios || []).join('\n') });
    const desconto = entrada('desconto_percentual', 'number', inicial.desconto_percentual ?? 0, { min: 0, max: 50 });
    const formas = el('fieldset', { className: 'campo' }, el('legend', { textContent: 'Formas de pagamento' }), ...PAGAMENTOS_PRO.map(([v, t]) => el('label', {}, el('input', { type: 'checkbox', name: 'formas', value: v, checked: (inicial.formas_pagamento || ['pix', 'cartao']).includes(v) }), ` ${t} `)));
    const linhas = el('div', { className: 'adm-itens' }), total = el('p', { className: 'adm-total-ao-vivo', role: 'status' }), erro = el('p', { className: 'reserva-resumo', role: 'alert' });
    const somar = () => {
        const sub = [...linhas.children].reduce((s, l) => s + Number(l.querySelector('[name=quantidade]').value || 0) * Number(l.querySelector('[name=valor_unitario]').value || 0), 0), d = sub * Number(desconto.value || 0) / 100;
        total.textContent = `Subtotal ${reais(sub)} · desconto ${reais(d)} · total ${reais(sub - d)}`;
    };
    const linha = (i = {}) => {
        const l = el('div', { className: 'adm-item-linha' }, selecao('categoria', ITEM_CAT, i.categoria || 'outro'), el('input', { name: 'descricao', placeholder: 'Descrição do item', ariaLabel: 'Descrição do item', value: i.descricao || '' }),
            el('input', { name: 'quantidade', type: 'number', min: 1, max: 100, value: i.quantidade ?? 1, ariaLabel: 'Quantidade' }), el('input', { name: 'valor_unitario', type: 'number', min: 0, step: '0.01', value: i.valor_unitario ?? '', placeholder: 'R$ unitário', ariaLabel: 'Valor unitário em reais' }),
            el('button', { type: 'button', className: 'adm-btn perigo', textContent: 'Remover', onclick: () => { l.remove(); somar(); } }));
        l.addEventListener('input', somar); return l;
    };
    (inicial.itens?.length ? inicial.itens : []).forEach(i => linhas.append(linha(i)));
    destino.addEventListener('change', opcoesPacotes); desconto.addEventListener('input', somar);
    pacote.addEventListener('change', () => { const p = pacotes.find(x => x.slug === pacote.value); if (p && ![...linhas.querySelectorAll('[name=categoria]')].some(s => s.value === 'pacote')) { linhas.prepend(linha({ categoria: 'pacote', descricao: `Pacote ${p.nome}`, quantidade: Number(adultos.value) + Number(criancas.value), valor_unitario: p.preco })); somar(); } });
    opcoesPacotes(); somar();
    const form = el('form', { className: 'reserva adm-form adm-form-larga', noValidate: true }, el('h2', { textContent: novo ? 'Nova proposta comercial' : `Editar ${inicial.codigo}` }),
        el('div', { className: 'adm-campos' }, ...(novo ? [campo('Cliente', cliente)] : []), campo('Destino', destino), campo('Pacote', pacote), campo('Adultos', adultos), campo('Crianças', criancas), campo('Ida', entrada('data_ida', 'date', ida)), campo('Volta', entrada('data_volta', 'date', inicial.data_volta || em(50))),
            campo('Transporte', entrada('transporte', 'text', inicial.transporte)), campo('Hospedagem', entrada('hospedagem', 'text', inicial.hospedagem)), campo('Passeios (um por linha)', passeios)),
        el('h3', { textContent: 'Valores individuais' }), linhas, el('button', { type: 'button', className: 'adm-btn', textContent: 'Adicionar item', onclick: () => { linhas.append(linha()); } }),
        el('div', { className: 'adm-campos' }, campo('Desconto (%)', desconto), campo('Motivo do desconto', entrada('desconto_motivo', 'text', inicial.desconto_motivo)), campo('Validade da proposta', entrada('validade', 'date', validadeBase)), formas,
            campo('Condições comerciais', el('textarea', { name: 'condicoes', rows: 3, value: inicial.condicoes || '' }))), total, erro,
        el('div', { className: 'adm-acoes' }, el('button', { type: 'submit', className: 'adm-btn pri', textContent: 'Salvar proposta' }), el('button', { type: 'button', className: 'adm-btn', textContent: 'Cancelar', onclick: () => dialogoProposta.close() })));
    form.addEventListener('submit', async e => {
        e.preventDefault();
        const v = n => form.elements[n]?.value, itens = [...linhas.children].map(l => ({ categoria: l.querySelector('[name=categoria]').value, descricao: l.querySelector('[name=descricao]').value, quantidade: Number(l.querySelector('[name=quantidade]').value), valor_unitario: l.querySelector('[name=valor_unitario]').value === '' ? null : Number(l.querySelector('[name=valor_unitario]').value) }));
        const corpo = { destino: v('destino'), pacote: v('pacote') || null, adultos: Number(v('adultos')), criancas: Number(v('criancas')), data_ida: v('data_ida'), data_volta: v('data_volta'), transporte: v('transporte'), hospedagem: v('hospedagem'),
            passeios: v('passeios').split('\n').map(x => x.trim()).filter(Boolean), desconto_percentual: Number(v('desconto_percentual')), desconto_motivo: v('desconto_motivo'), validade: v('validade'), condicoes: v('condicoes'),
            formas_pagamento: [...form.querySelectorAll('[name=formas]:checked')].map(i => i.value), itens };
        if (novo) { corpo.cliente_id = Number(v('cliente_id')); if (inicial.orcamento_id) corpo.orcamento_id = inicial.orcamento_id; }
        try { const r = await salvar(corpo); dialogoProposta.close(); return r; } catch (err) { erro.textContent = msgErro(err); }
    });
    dialogoProposta.replaceChildren(form); dialogoProposta.showModal();
}

async function propostaDetalhe(alvo, ctx, pid) {
    const p = await api(`/painel/propostas/${pid}`), A = ctx.A, admin = ctx.admin, aviso = ctx.aviso;
    const botao = (t, fn, cls = '') => el('button', { type: 'button', className: `adm-btn ${cls}`, textContent: t, onclick: fn });
    const tentar = async fn => { try { await fn(); await propostaDetalhe(alvo, ctx, pid); } catch (e) { aviso.textContent = msgErro(e); } };
    const status = (s, t, cls = '', motivo = false) => botao(t, () => { const m = motivo ? prompt('Motivo da recusa (opcional):') : undefined; if (m === null) return; tentar(() => api(`/painel/propostas/${pid}/status`, { metodo: 'POST', corpo: { status: s, ...(m ? { motivo: m } : {}) } })); }, cls);
    const abertas = ['em_elaboracao', 'enviado', 'em_negociacao'].includes(p.status);
    const acoes = el('div', { className: 'adm-acoes' }, botao('Voltar', () => { location.hash = '#orcamentos'; }), botao('Baixar PDF', () => { location.href = `/api/painel/propostas/${pid}/pdf`; }),
        ...(A ? [...(p.status !== 'aprovado' && p.status !== 'recusado' && !p.reserva_id ? [botao('Editar', () => editarProposta(p, async c => { await api(`/painel/propostas/${pid}`, { metodo: 'PATCH', corpo: c }); await propostaDetalhe(alvo, ctx, pid); }))] : []),
            ...(p.status === 'em_elaboracao' ? [status('enviado', 'Marcar como enviada', 'pri')] : []), ...(p.status === 'enviado' ? [status('em_negociacao', 'Em negociação')] : []), ...(p.status === 'em_negociacao' ? [status('enviado', 'Voltar para enviada')] : []),
            ...(['enviado', 'em_negociacao'].includes(p.status) ? [status('aprovado', 'Aprovar', 'pri')] : []), ...(abertas && p.status !== 'aprovado' ? [status('recusado', 'Recusar', 'perigo', true)] : []),
            ...(p.status === 'expirado' ? [status('em_elaboracao', 'Reabrir')] : []),
            ...(p.status === 'aprovado' && !p.reserva_id ? [botao('Converter em reserva', () => { if (confirm(`Criar a reserva de ${reais(p.total)} para ${p.cliente}?`)) tentar(() => api(`/painel/propostas/${pid}/converter`, { metodo: 'POST' })); }, 'pri')] : []),
            botao('CRM', () => { location.hash = `#crm/cliente/${p.cliente_id}`; })] : []),
        ...(p.reserva_id ? [botao(`Ver reserva #${p.reserva_id}`, () => { location.hash = '#reservas'; })] : []),
        ...(admin && !p.reserva_id ? [botao('Excluir', () => { if (confirm(`Excluir a proposta ${p.codigo}?`)) api(`/painel/propostas/${pid}`, { metodo: 'DELETE' }).then(() => { location.hash = '#orcamentos'; }, e => { aviso.textContent = msgErro(e); }); }, 'perigo')] : []));
    const dados = [['Cliente', p.cliente], ['Destino', p.destino], ['Pacote', p.pacote || 'Roteiro sob medida'], ['Passageiros', `${p.adultos} adulto(s)${p.criancas ? ` e ${p.criancas} criança(s)` : ''}`], ['Período', `${dataBR(p.data_ida)} a ${dataBR(p.data_volta)}`],
        ['Transporte', p.transporte || 'A combinar'], ['Hospedagem', p.hospedagem || 'A combinar'], ['Passeios', p.passeios.join(', ') || 'Nenhum'], ['Pagamento', p.formas_pagamento.map(f => ({ pix: 'PIX', cartao: 'Cartão', boleto: 'Boleto' })[f]).join(', ')], ['Validade', dataBR(p.validade)], ['Condições', p.condicoes || '—']];
    alvo.replaceChildren(el('h3', {}, `${p.codigo} `, selo(...ESTADOS_PRO[p.status])), fasesEl(p.fases), acoes,
        el('div', { className: 'adm-grade-cartoes' },
            el('section', { className: 'adm-cartao adm-larga' }, el('h3', { textContent: 'Dados da proposta' }), el('dl', { className: 'adm-dados' }, ...dados.map(([k, v]) => el('div', {}, el('dt', { textContent: k }), el('dd', { textContent: v }))))),
            el('section', { className: 'adm-cartao adm-larga' }, el('h3', { textContent: 'Valores' }), tabelaSimples([['Item', x => x.descricao], ['Tipo', x => x.categoria], ['Qtd.', x => x.quantidade], ['Unitário', x => reais(x.valor_unitario)], ['Subtotal', x => reais(x.subtotal)]], p.itens),
                el('p', {}, `Subtotal ${reais(p.subtotal)}` + (p.desconto_percentual ? ` · desconto de ${p.desconto_percentual}% (${reais(p.desconto)})${p.desconto_motivo ? ` — ${p.desconto_motivo}` : ''}` : '')), el('p', { className: 'adm-total' }, el('strong', { textContent: `Total ${reais(p.total)}` })))),
        el('section', { className: 'adm-cartao adm-larga adm-historico' }, el('h3', { textContent: 'Histórico de alterações' }), tabelaSimples([['Quando', x => dataHoraBR(x.criado_em)], ['Quem', x => x.autor], ['O que', x => ({ criada: 'Criada', editada: 'Editada', status: 'Status', convertida: 'Convertida em reserva' })[x.acao]], ['Detalhe', x => x.detalhe]], p.historico)));
}

async function propostasLista(alvo, ctx) {
    const filtro = el('select', { ariaLabel: 'Filtrar por status' }, new Option('Todos os status', ''), ...Object.entries(ESTADOS_PRO).map(([k, v]) => new Option(v[0], k)));
    const busca = el('input', { type: 'search', placeholder: 'Buscar por cliente, destino ou nº', ariaLabel: 'Buscar proposta', className: 'adm-busca' });
    const kpis = el('div', { className: 'adm-kpis' }), tabela = el('div');
    const nova = ctx.A ? el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Nova proposta', onclick: () => editarProposta({}, async c => { const r = await api('/painel/propostas', { metodo: 'POST', corpo: c }); location.hash = `#orcamentos/proposta/${r.id}`; }) }) : '';
    async function carregar() {
        const [resumo, dados] = await Promise.all([api('/painel/propostas/resumo'), api(`/painel/propostas?status=${filtro.value}&q=${encodeURIComponent(busca.value)}`)]);
        kpis.replaceChildren(...Object.entries(ESTADOS_PRO).map(([k, [t]]) => kpiCrm(resumo.por_status[k].quantidade, t, reais(resumo.por_status[k].valor))), kpiCrm(pct(resumo.taxa_aprovacao), 'Taxa de aprovação', 'entre as decididas'));
        tabela.replaceChildren(tabelaSimples([['Código', x => el('a', { href: `#orcamentos/proposta/${x.id}`, textContent: x.codigo })], ['Cliente', x => x.cliente], ['Destino', x => x.destino], ['Período', x => `${dataBR(x.data_ida)} a ${dataBR(x.data_volta)}`], ['Total', x => reais(x.total)], ['Validade', x => dataBR(x.validade)],
            ['Status', x => selo(...ESTADOS_PRO[x.status])], ['Fase', x => selo(...({ orcamento: ['Orçamento', 'aviso'], reserva: ['Reserva', 'aviso'], contratacao: ['Contratação confirmada', 'ok'] })[x.fase])]], dados, 'Nenhuma proposta.'));
    }
    filtro.addEventListener('change', carregar); busca.addEventListener('input', carregar);
    alvo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, busca, filtro, nova), kpis, tabela);
    await carregar();
}

function solicitacoes(alvo, p, ctx) {
    const filtro = el('select', { ariaLabel: 'Filtrar por status' }, new Option('Todos os status', ''), ...Object.entries(ESTADOS_ORC).map(([k, v]) => new Option(v, k)));
    const cfg = crud(alvo, {
        titulo: '', texto: 'Pedidos de hospedagem e roteiro feitos pelos clientes. A partir de um pedido você elabora a proposta comercial; o cliente acompanha o pedido pelo site.', filtros: [filtro],
        lista: () => api(`/orcamentos${filtro.value ? `?status=${filtro.value}` : ''}`), nome: x => `Pedido #${x.id}`, podeEditar: p.editar, podeExcluir: p.editar && !p.so_admin.includes('excluir'),
        colunas: [['Nº', x => x.id], ['Data', x => dataBR(x.criado_em)], ['Nome', x => x.nome], ['Telefone', x => x.telefone], ['Serviço', x => x.servico], ['Destino', x => x.destino || ''], ['Valor', x => x.valor_estimado ? reais(x.valor_estimado) : ''],
            ['Status', x => selo(ESTADOS_ORC[x.status], x.status === 'fechado' ? 'ok' : x.status === 'perdido' ? 'perigo' : 'aviso')]],
        camposNovo: [{ n: 'servico', rotulo: 'Serviço', tipo: 'select', opcoes: [['roteiro', 'Roteiro personalizado'], ['hospedagem', 'Hospedagem']] }, { n: 'nome', rotulo: 'Nome do cliente' }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' },
            { n: 'pessoas', rotulo: 'Pessoas', tipo: 'number', padrao: 2 }, { n: 'destino', rotulo: 'Destino', tipo: 'select', opcoes: async () => [['', 'Sem destino definido'], ...await opcoesDestino()] }, { n: 'data_desejada', rotulo: 'Data desejada', tipo: 'date' }, { n: 'mensagem', rotulo: 'Mensagem', tipo: 'area' }],
        camposEditar: [{ n: 'status', rotulo: 'Status', tipo: 'select', opcoes: Object.entries(ESTADOS_ORC) }, { n: 'valor_estimado', rotulo: 'Valor estimado (R$)', tipo: 'number', passo: '0.01', vazio_null: true }, { n: 'resposta', rotulo: 'Resposta para o cliente', tipo: 'area' }],
        ajustar: (c, x) => { if (!x) { for (const k of ['destino', 'data_desejada', 'mensagem']) if (c[k] === '') delete c[k]; } return c; },
        novo: { rotulo: 'Novo pedido', salvar: c => api('/painel/orcamentos', { metodo: 'POST', corpo: c }) },
        extras: (x, t, botao) => [...(p.editar && !x.reserva_id && !['fechado', 'perdido'].includes(x.status) ? [botao('Criar proposta', async () => {
            const d = (await opcoesDestino()).find(([, n]) => n === x.destino);
            editarProposta({ orcamento_id: x.id, cliente_id: x.cliente_id || undefined, destino_slug: d?.[0], adultos: x.pessoas, data_ida: x.data_desejada || undefined, data_volta: x.data_desejada ? new Date(new Date(`${x.data_desejada}T12:00`).getTime() + 4 * 864e5).toISOString().slice(0, 10) : undefined },
                async c => { const r = await api('/painel/propostas', { metodo: 'POST', corpo: c }); location.hash = `#orcamentos/proposta/${r.id}`; });
        })] : []), ...(x.cliente_id ? [botao('CRM', () => { location.hash = `#crm/cliente/${x.cliente_id}`; })] : [])],
        editar: (x, c) => api(`/orcamentos/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/painel/orcamentos/${x.id}`, { metodo: 'DELETE' }) });
    filtro.addEventListener('change', () => cfg.recarregar());
}

async function secaoOrcamentos(alvo, p) {
    const topo = el('div'), conteudo = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    const abas = { propostas: 'Propostas', solicitacoes: 'Solicitações' };
    const barra = el('div', { className: 'adm-abas', role: 'tablist' }, ...Object.entries(abas).map(([k, t]) => { const b = el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: () => { location.hash = k === 'propostas' ? '#orcamentos' : '#orcamentos/solicitacoes'; } }); b.dataset.k = k; return b; }));
    const ctx = { A: p.editar, admin: !p.so_admin.includes('excluir'), aviso, abrir };
    async function abrir(aba) {
        barra.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', b.dataset.k === aba ? 'page' : 'false'));
        aviso.textContent = ''; conteudo.replaceChildren();
        try { await (aba === 'propostas' ? propostasLista(conteudo, ctx) : solicitacoes(conteudo, p, ctx)); } catch (e) { aviso.textContent = msgErro(e); }
    }
    alvo.replaceChildren(el('h2', { textContent: 'Orçamentos' }), el('p', { textContent: `Cada venda passa por quatro fases: ${TEXTO_FASES}` }), barra, aviso, conteudo);
    if (p.resto[0] === 'proposta' && /^\d+$/.test(p.resto[1] || '')) {
        barra.querySelector('[data-k=propostas]').setAttribute('aria-current', 'page');
        try { await propostaDetalhe(conteudo, ctx, Number(p.resto[1])); } catch (e) { aviso.textContent = msgErro(e); }
    } else await abrir(p.resto[0] === 'solicitacoes' ? 'solicitacoes' : 'propostas');
}

const ESTADOS_PAG = { aprovado: ['Aprovado', 'ok'], pendente: ['Pendente', 'aviso'], recusado: ['Recusado', 'perigo'], estornado: ['Estornado', 'perigo'] };
const ROT_SIT = { pago: ['Pago', 'ok'], pendente: ['Pendente', 'aviso'], vencido: ['Vencido', 'perigo'], cancelado: ['Cancelado', ''] };
const FORMAS_FIN = [['pix', 'PIX'], ['cartao', 'Cartão'], ['boleto', 'Boleto'], ['dinheiro', 'Dinheiro'], ['transferencia', 'Transferência']];
const ABAS_FIN = [['geral', 'Visão geral'], ['receber', 'A receber'], ['pagar', 'A pagar'], ['dr', 'Descontos e reembolsos'], ['parcelamentos', 'Parcelamentos'], ['fluxo', 'Fluxo de caixa'], ['pagamentos', 'Pagamentos'], ['relatorios', 'Relatórios']];
const hojeISO = () => new Date().toISOString().slice(0, 10);

// gráfico de linhas com eixo que aceita valores negativos (lucro de um mês pode ser prejuízo)
function graficoMensal(titulo, meses, series) {
    const l = 560, h = 210, ML = 76, topo = 20, alto = 140, tudo = series.flatMap(s => s.valores), max = Math.max(...tudo, 1), min = Math.min(...tudo, 0), faixa = max - min || 1;
    const y = v => topo + alto * (1 - (v - min) / faixa), passo = (l - ML - 16) / Math.max(meses.length - 1, 1), x = i => ML + i * passo, curto = v => Math.round(v).toLocaleString('pt-BR');
    const linhas = series.map((s, k) => `<polyline class="adm-linha s${k}" points="${s.valores.map((v, i) => `${x(i)},${y(v)}`).join(' ')}"/>` +
        s.valores.map((v, i) => `<circle class="adm-ponto s${k}" cx="${x(i)}" cy="${y(v)}" r="3.5"><title>${s.nome} em ${rotuloMes(meses[i])}: ${reais(v)}</title></circle>`).join('')).join('');
    return `<svg viewBox="0 0 ${l} ${h}" role="img" aria-label="${titulo}: ${series.map(s => `${s.nome} ${s.valores.map(reais).join(', ')}`).join('; ')}">
        <line class="adm-grade" x1="${ML}" y1="${y(max)}" x2="${l}" y2="${y(max)}"/><line class="adm-eixo" x1="${ML}" y1="${y(0)}" x2="${l}" y2="${y(0)}"/>
        <text class="adm-rot" x="${ML - 6}" y="${y(max) + 4}" text-anchor="end">${curto(max)}</text><text class="adm-rot" x="${ML - 6}" y="${y(0) + 4}" text-anchor="end">0</text>${min < 0 ? `<text class="adm-rot" x="${ML - 6}" y="${y(min) + 4}" text-anchor="end">${curto(min)}</text>` : ''}
        ${linhas}${meses.map((m, i) => `<text class="adm-rot" x="${x(i)}" y="${h - 8}" text-anchor="middle">${rotuloMes(m)}</text>`).join('')}</svg>
        <p class="adm-legenda">${series.map((s, k) => `<span class="adm-chave s${k}"></span> ${s.nome}`).join(' &nbsp; ')}</p>`;
}

async function secaoFinanceiro(alvo, p) {
    const op = await api('/painel/financeiro/opcoes');
    const sel = (nome, rotulo, lista) => el('label', {}, rotulo + ' ', el('select', { name: nome }, new Option('Todos', ''), ...lista.map(x => new Option(x.nome, x.id))));
    const f = el('form', { className: 'adm-barra-ferramentas', role: 'search', ariaLabel: 'Filtros do financeiro' },
        el('label', {}, 'De ', el('input', { type: 'date', name: 'de' })), el('label', {}, 'Até ', el('input', { type: 'date', name: 'ate' })),
        sel('cliente_id', 'Cliente', op.clientes), sel('pacote_id', 'Pacote', op.pacotes), sel('responsavel_id', 'Responsável', op.responsaveis));
    const qs = () => new URLSearchParams([...new FormData(f)].filter(([, v]) => v)).toString();
    const aviso = el('p', { role: 'status', className: 'adm-aviso' }), corpo = el('div');
    let aba = ABAS_FIN.some(a => a[0] === p.resto[0]) ? p.resto[0] : 'geral';
    const barra = el('div', { className: 'adm-abas', role: 'tablist' }, ...ABAS_FIN.map(([k, t]) => { const b = el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: () => { aba = k; mostrar(); } }); b.dataset.k = k; return b; }));
    const exportar = nome => el('span', { className: 'adm-acoes' }, el('a', { className: 'adm-btn', href: `/api/painel/financeiro/exportar/${nome}.xlsx?${qs()}`, download: '', textContent: 'Exportar Excel' }), el('a', { className: 'adm-btn', href: `/api/painel/financeiro/exportar/${nome}.pdf?${qs()}`, download: '', textContent: 'Exportar PDF' }));
    const recarregar = async () => { try { await mostrar(); } catch (e) { aviso.textContent = msgErro(e); } };
    const ids = c => { for (const k of ['cliente_id', 'pacote_id', 'responsavel_id', 'fornecedor_id']) if (k in c) c[k] = c[k] === '' || c[k] === null ? null : Number(c[k]); return c; };
    const opcao = lista => [['', '—'], ...lista.map(x => [x.id, x.nome])];

    // ---- lançamentos (a receber, a pagar, descontos e reembolsos) ----
    const camposLanc = (fixo, cats) => [...(fixo.tipo ? [] : [{ n: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: [['receber', 'A receber'], ['pagar', 'A pagar'], ['desconto', 'Desconto']], so_novo: true }]),
        ...(fixo.categoria ? [] : [{ n: 'categoria', rotulo: 'Categoria', tipo: 'select', opcoes: cats }]), { n: 'descricao', rotulo: 'Descrição' }, { n: 'valor', rotulo: 'Valor (R$)', tipo: 'number', passo: '0.01' },
        { n: 'competencia', rotulo: 'Competência (dia do fato)', tipo: 'date', padrao: hojeISO() }, { n: 'vencimento', rotulo: 'Vencimento', tipo: 'date', padrao: hojeISO() },
        { n: 'cliente_id', rotulo: 'Cliente', tipo: 'select', opcoes: opcao(op.clientes) }, { n: 'pacote_id', rotulo: 'Pacote', tipo: 'select', opcoes: opcao(op.pacotes) },
        { n: 'responsavel_id', rotulo: 'Responsável', tipo: 'select', opcoes: opcao(op.responsaveis) }, { n: 'fornecedor_id', rotulo: 'Fornecedor', tipo: 'select', opcoes: opcao(op.fornecedores) }];
    async function listaLanc(tipo, categorias, nomeRel, novos) {
        const sit = el('select', { ariaLabel: 'Filtrar por situação' }, new Option('Todas as situações', ''), ...Object.entries(ROT_SIT).map(([k, v]) => new Option(v[0], k)));
        const busca = el('input', { type: 'search', placeholder: 'Buscar descrição ou cliente', ariaLabel: 'Buscar lançamento', className: 'adm-busca' });
        const tabela = el('div'), kpis = el('div', { className: 'adm-kpis' });
        const chamar = (id, acao, corpoReq) => api(`/painel/financeiro/lancamentos/${id}/${acao}`, { metodo: 'POST', corpo: corpoReq }).then(() => carregar(), e => { aviso.textContent = msgErro(e); });
        const btn = (t, fn, cls = '') => el('button', { type: 'button', className: `adm-btn ${cls}`, textContent: t, onclick: fn });
        async function carregar() {
            aviso.textContent = '';
            const q = new URLSearchParams(qs()); q.set('categorias', categorias.join(',')); if (tipo) q.set('tipo', tipo); if (sit.value) q.set('status', sit.value); if (busca.value) q.set('q', busca.value);
            const L = await api(`/painel/financeiro/lancamentos?${q}`), vivo = L.filter(l => l.situacao !== 'cancelado'), soma = s => reais(vivo.filter(l => !s || l.situacao === s).reduce((t, l) => t + l.valor, 0));
            kpis.replaceChildren(kpiCrm(soma(), 'Total', `${vivo.length} lançamento(s)`), kpiCrm(soma('pago'), tipo === 'pagar' ? 'Pago' : 'Recebido'), kpiCrm(soma('pendente'), 'Pendente'), kpiCrm(soma('vencido'), 'Vencido'));
            tabela.replaceChildren(tabelaSimples([['Nº', x => x.id], ['Competência', x => dataBR(x.competencia)], ['Vencimento', x => dataBR(x.vencimento)], ['Pago em', x => dataBR(x.pago_em)], ['Descrição', x => x.descricao], ['Categoria', x => x.categoria_rotulo],
                ['Cliente', x => x.cliente || ''], ['Pacote', x => x.pacote || ''], ['Responsável', x => x.responsavel || ''], ['Valor', x => reais(x.valor)], ['Situação', x => selo(...ROT_SIT[x.situacao])],
                ['Ações', x => p.editar ? el('span', { className: 'adm-acoes-linha' },
                    ...(x.situacao === 'pendente' || x.situacao === 'vencido' ? [btn(tipo === 'pagar' ? 'Pagar' : 'Receber', () => abrirForm(tipo === 'pagar' ? 'Registrar pagamento' : 'Registrar recebimento', [{ n: 'forma', rotulo: 'Forma', tipo: 'select', opcoes: FORMAS_FIN }, { n: 'pago_em', rotulo: 'Data', tipo: 'date', padrao: hojeISO() }], {},
                        c => api(`/painel/financeiro/lancamentos/${x.id}/baixar`, { metodo: 'POST', corpo: c }).then(carregar)), 'pri'),
                        ...(x.parcelas === 1 ? [btn('Parcelar', () => abrirForm('Parcelar em até 12 vezes', [{ n: 'parcelas', rotulo: 'Parcelas (2 a 12)', tipo: 'number', padrao: 3 }, { n: 'primeiro_vencimento', rotulo: 'Primeiro vencimento', tipo: 'date', padrao: x.vencimento }], {},
                            c => api(`/painel/financeiro/lancamentos/${x.id}/parcelar`, { metodo: 'POST', corpo: c }).then(carregar)))] : []),
                        ...(x.parcelas === 1 ? [btn('Editar', () => abrirForm(`Editar lançamento #${x.id}`, camposLanc({ tipo: 1 }, op.categorias[x.tipo]).filter(c => c.n !== 'tipo'), x, c => api(`/painel/financeiro/lancamentos/${x.id}`, { metodo: 'PATCH', corpo: ids(c) }).then(carregar)))] : []),
                        btn('Cancelar', () => { if (confirm(`Cancelar o lançamento #${x.id}?`)) chamar(x.id, 'cancelar'); }, 'perigo')] : []),
                    ...(x.situacao === 'pago' && x.tipo !== 'desconto' ? [btn('Estornar', () => { if (confirm(`Estornar o lançamento #${x.id}? Ele volta para em aberto.`)) chamar(x.id, 'estornar'); }, 'perigo')] : []),
                    ...(x.situacao !== 'pago' || x.tipo === 'desconto' ? [btn('Excluir', () => { if (confirm(`Excluir o lançamento #${x.id}?`)) api(`/painel/financeiro/lancamentos/${x.id}`, { metodo: 'DELETE' }).then(carregar, e => { aviso.textContent = msgErro(e); }); }, 'perigo')] : [])) : '']], L, 'Nenhum lançamento.'));
        }
        sit.addEventListener('change', carregar); busca.addEventListener('input', carregar);
        const novo = p.editar ? novos.map(([rotulo, fixo]) => btn(rotulo, () => abrirForm(rotulo, camposLanc(fixo, fixo.cats || op.categorias[fixo.tipo || tipo]), {}, c => api('/painel/financeiro/lancamentos', { metodo: 'POST', corpo: ids({ ...fixo.base, ...c }) }).then(carregar)), 'pri')) : [];
        corpo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, busca, sit, ...novo, exportar(nomeRel)), kpis, tabela);
        await carregar();
    }

    async function geral() {
        const { indicadores: i, graficos: g } = await api(`/painel/financeiro/indicadores?${qs()}`), k = (v, r, n) => kpiCrm(reais(v), r, n);
        corpo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, exportar('resumo')),
            el('p', { className: 'adm-aviso', textContent: 'Faturamento é o que foi vendido; recebimento é o dinheiro que de fato entrou; lucro é a receita líquida menos as despesas. Os três números são diferentes de propósito. Filtros de período valem pela competência (dia do fato). Dados fictícios, sem gateway de pagamento.' }),
            el('h3', { textContent: 'Faturamento e lucro (competência)' }), el('div', { className: 'adm-kpis' }, k(i.faturamento_bruto, 'Faturamento bruto', 'vendas no período'), k(i.receita_liquida, 'Receita líquida', 'vendas + extras − descontos − reembolsos'), k(i.despesas, 'Despesas', `inclui ${reais(i.comissoes)} de comissões`), k(i.lucro_estimado, 'Lucro estimado', `margem de ${pct(i.margem)}`)),
            el('h3', { textContent: 'Recebimento (caixa)' }), el('div', { className: 'adm-kpis' }, k(i.recebido, 'Valores recebidos', 'dinheiro que entrou'), k(i.pendente, 'Valores pendentes', 'a receber, no prazo'), k(i.vencido, 'Valores vencidos', 'a receber, em atraso'), k(i.saldo_de_caixa, 'Saldo de caixa', 'recebido − pago')),
            el('h3', { textContent: 'Contas a pagar' }), el('div', { className: 'adm-kpis' }, k(i.pago, 'Já pago', 'dinheiro que saiu'), k(i.a_pagar_pendente, 'A pagar pendente'), k(i.a_pagar_vencido, 'A pagar vencido'), k(i.descontos + i.reembolsos, 'Descontos e reembolsos', `${reais(i.descontos)} + ${reais(i.reembolsos)}`)),
            el('div', { className: 'adm-grade-cartoes' }, cartaoGrafico('Faturamento, receita líquida, despesas e lucro por mês', html(graficoMensal('Resultado mensal', g.meses, [{ nome: 'Faturamento', valores: g.mensal.faturamento }, { nome: 'Receita líquida', valores: g.mensal.receita_liquida }, { nome: 'Despesas', valores: g.mensal.despesas }, { nome: 'Lucro', valores: g.mensal.lucro }]))),
                cartaoGrafico('Receitas por categoria', barrasH(g.receitas_por_categoria, reais)), cartaoGrafico('Despesas por categoria', barrasH(g.despesas_por_categoria, reais)),
                cartaoGrafico('Comissões por responsável', g.comissoes_por_responsavel.length ? barrasH(g.comissoes_por_responsavel, reais) : el('p', { textContent: 'Sem comissões no período.' })), cartaoGrafico('Faturamento por pacote', g.faturamento_por_pacote.length ? barrasH(g.faturamento_por_pacote, reais) : el('p', { textContent: 'Sem vendas no período.' }))));
    }

    async function parcelamentos() {
        const L = await api(`/painel/financeiro/parcelamentos?${qs()}`);
        corpo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, exportar('parcelamentos')), el('p', { className: 'adm-aviso', textContent: 'Para parcelar, use o botão Parcelar de um lançamento em aberto (a receber ou a pagar). A última parcela absorve os centavos que sobram.' }),
            ...(L.length ? L.map(g => el('section', { className: 'adm-cartao adm-larga' }, el('h3', {}, `${g.descricao} `, selo(g.tipo === 'receber' ? 'A receber' : 'A pagar', 'aviso')), el('p', { textContent: `${g.cliente || 'Sem cliente'} · ${g.pagas}/${g.parcelas} pagas${g.vencidas ? ` · ${g.vencidas} vencida(s)` : ''} · total ${reais(g.total)} · pago ${reais(g.pago)} · em aberto ${reais(g.em_aberto)}` }),
                tabelaSimples([['Parcela', x => `${x.parcela}/${x.parcelas}`], ['Vencimento', x => dataBR(x.vencimento)], ['Valor', x => reais(x.valor)], ['Pago em', x => dataBR(x.pago_em)], ['Situação', x => selo(...ROT_SIT[x.situacao])],
                    ['Ações', x => p.editar && ['pendente', 'vencido'].includes(x.situacao) ? el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Baixar', onclick: () => abrirForm('Registrar pagamento da parcela', [{ n: 'forma', rotulo: 'Forma', tipo: 'select', opcoes: FORMAS_FIN }, { n: 'pago_em', rotulo: 'Data', tipo: 'date', padrao: hojeISO() }], {},
                        c => api(`/painel/financeiro/lancamentos/${x.id}/baixar`, { metodo: 'POST', corpo: c }).then(recarregar)) }) : x.situacao === 'pago' && p.editar ? el('button', { type: 'button', className: 'adm-btn perigo', textContent: 'Estornar', onclick: () => { if (confirm('Estornar esta parcela?')) api(`/painel/financeiro/lancamentos/${x.id}/estornar`, { metodo: 'POST' }).then(recarregar, e => { aviso.textContent = msgErro(e); }); } }) : '']], g.itens))) : [el('p', { textContent: 'Nenhum parcelamento no filtro atual.' })]));
    }

    async function fluxo() {
        const d = await api(`/painel/financeiro/fluxo?${qs()}`), m = d.meses.map(x => x.mes);
        corpo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, exportar('fluxo')),
            el('p', { className: 'adm-aviso', textContent: `Entradas e saídas valem pela data do pagamento; as previstas são o que está em aberto, pelo vencimento (atrasados entram no mês atual). Saldo inicial antes da janela: ${reais(d.saldo_inicial)}. O período De/Até não se aplica aqui.` }),
            cartaoGrafico('Entradas, saídas e saldo acumulado', html(graficoMensal('Fluxo de caixa', m, [{ nome: 'Entradas', valores: d.meses.map(x => x.entradas + x.entradas_previstas) }, { nome: 'Saídas', valores: d.meses.map(x => x.saidas + x.saidas_previstas) }, { nome: 'Saldo acumulado', valores: d.meses.map(x => x.saldo) }]))),
            tabelaSimples([['Mês', x => `${rotuloMes(x.mes)}/${x.mes.slice(2, 4)}${x.projetado ? ' (projeção)' : ''}`], ['Entradas', x => reais(x.entradas)], ['Saídas', x => reais(x.saidas)], ['Entradas previstas', x => reais(x.entradas_previstas)], ['Saídas previstas', x => reais(x.saidas_previstas)], ['Saldo acumulado', x => reais(x.saldo)]], d.meses));
    }

    async function relatorios() {
        const nomes = { resumo: 'Resumo financeiro (DRE simplificada)', receber: 'Contas a receber', pagar: 'Contas a pagar', descontos_reembolsos: 'Descontos e reembolsos', comissoes: 'Comissões', parcelamentos: 'Parcelamentos', fluxo: 'Fluxo de caixa' };
        const escolha = el('select', { ariaLabel: 'Relatório' }, ...Object.entries(nomes).map(([k, t]) => new Option(t, k))), previa = el('div'), acoes = el('span');
        async function ver() {
            const r = await api(`/painel/financeiro/relatorio/${escolha.value}?${qs()}`), fmt = (i, v) => r.moeda.includes(i) && typeof v === 'number' ? reais(v) : v;
            acoes.replaceChildren(exportar(escolha.value), el('button', { type: 'button', className: 'adm-btn', textContent: 'Exportar CSV', onclick: () => baixarCsv(`financeiro-${escolha.value}.csv`, r.colunas, r.linhas.map(l => l.map((v, i) => fmt(i, v)))) }));
            previa.replaceChildren(el('h3', { textContent: r.titulo }), tabelaSimples(r.colunas.map((c, i) => [c, l => fmt(i, l[i])]), r.linhas, 'Nenhum dado no filtro atual.'), ...(r.total !== undefined ? [el('p', { className: 'adm-total' }, el('strong', { textContent: `Total ${reais(r.total)}` }))] : []));
        }
        escolha.addEventListener('change', () => ver().catch(e => { aviso.textContent = msgErro(e); }));
        corpo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, escolha, acoes), previa); await ver();
    }

    async function mostrar() {
        barra.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', b.dataset.k === aba ? 'page' : 'false'));
        aviso.textContent = '';
        const todasPagar = op.categorias.pagar.map(c => c[0]).filter(c => c !== 'reembolso');
        await ({ geral, parcelamentos, fluxo, relatorios, pagamentos: () => financeiroPagamentos(corpo, p),
            receber: () => listaLanc('receber', op.categorias.receber.map(c => c[0]), 'receber', [['Novo a receber', { tipo: 'receber', base: { tipo: 'receber' } }]]),
            pagar: () => listaLanc('pagar', todasPagar, 'pagar', [['Nova conta a pagar', { tipo: 'pagar', base: { tipo: 'pagar' }, cats: op.categorias.pagar.filter(c => c[0] !== 'reembolso') }], ['Nova comissão', { tipo: 'pagar', categoria: 'comissao', base: { tipo: 'pagar', categoria: 'comissao' } }]]),
            dr: () => listaLanc('', ['desconto', 'reembolso'], 'descontos_reembolsos', [['Novo desconto', { tipo: 'desconto', categoria: 'desconto', base: { tipo: 'desconto', categoria: 'desconto' } }], ['Novo reembolso', { tipo: 'pagar', categoria: 'reembolso', base: { tipo: 'pagar', categoria: 'reembolso' } }]]) }[aba])();
    }
    f.addEventListener('change', () => recarregar());
    alvo.replaceChildren(el('h2', { textContent: 'Financeiro' }), el('p', { textContent: 'Controle demonstrativo de receitas, despesas, comissões, descontos, reembolsos e fluxo de caixa. Tudo fictício: nenhum dinheiro real é movimentado.' }), f, barra, aviso, corpo);
    await recarregar();
}

async function financeiroPagamentos(alvo, p) {
    const f = el('form', { className: 'adm-barra-ferramentas', role: 'search' });
    f.innerHTML = `<label>Status <select name="status"><option value="">Todos</option><option value="aprovado">Aprovado</option><option value="pendente">Pendente</option><option value="recusado">Recusado</option><option value="estornado">Estornado</option></select></label>
        <label>Forma <select name="metodo"><option value="">Todas</option><option value="pix">Pix</option><option value="cartao">Cartão</option><option value="boleto">Boleto</option></select></label>
        <label>De <input type="date" name="de"></label><label>Até <input type="date" name="ate"></label>`;
    const quadro = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    alvo.replaceChildren(f, aviso, quadro);
    async function carregar() {
        const q = new URLSearchParams([...new FormData(f)].filter(([, v]) => v)).toString();
        const d = await api(`/painel/financeiro${q ? '?' + q : ''}`);
        const acao = (pg, status, rotulo, cls = '') => el('button', { type: 'button', className: `adm-btn ${cls}`, textContent: rotulo, onclick: async () => {
            if (status === 'estornado' && !confirm(`Estornar o pagamento #${pg.id}?`)) return;
            try { await api(`/painel/financeiro/${pg.id}`, { metodo: 'PATCH', corpo: { status } }); await carregar(); } catch (e) { aviso.textContent = msgErro(e); } } });
        quadro.replaceChildren(el('p', { className: 'adm-aviso', textContent: d.aviso }),
            el('div', { className: 'adm-kpis' }, ...Object.entries(d.resumo).map(([k, v]) => el('div', { className: 'adm-kpi' }, el('strong', { textContent: reais(v.valor) }), el('span', { textContent: ESTADOS_PAG[k][0] }), el('small', { textContent: `${v.quantidade} pagamento(s)` })))),
            el('div', { className: 'adm-rolagem' }, el('table', { className: 'adm-tabela' }, el('thead', {}, el('tr', {}, ...['Nº', 'Data', 'Reserva', 'Cliente', 'Forma', 'Valor', 'Status', 'Ações'].map(t => el('th', { scope: 'col', textContent: t })))),
                el('tbody', {}, ...(d.pagamentos.length ? d.pagamentos.map(pg => el('tr', {}, el('td', { textContent: pg.id }), el('td', { textContent: dataBR(pg.criado_em) }), el('td', { textContent: `#${pg.reserva_id}` }), el('td', { textContent: pg.cliente }),
                    el('td', { textContent: pg.metodo + (pg.cartao_final ? ` final ${pg.cartao_final}` : '') }), el('td', { textContent: reais(pg.valor) }), el('td', {}, selo(...ESTADOS_PAG[pg.status])),
                    el('td', { className: 'adm-acoes-linha' }, ...(p.editar ? (pg.status === 'pendente' ? [acao(pg, 'aprovado', 'Compensar', 'pri'), acao(pg, 'recusado', 'Recusar')] : pg.status === 'aprovado' ? [acao(pg, 'estornado', 'Estornar', 'perigo')] : []) : [])))) : [el('tr', {}, el('td', { colSpan: 8, textContent: 'Nenhum pagamento.' }))])))));
    }
    f.addEventListener('change', () => carregar().catch(e => { aviso.textContent = msgErro(e); }));
    await carregar();
}

const TIPOS_MKT = { promocao: 'Promoção', cupom: 'Cupom de desconto', sazonal: 'Campanha sazonal', relampago: 'Oferta relâmpago', destaque: 'Pacote em destaque' };
const SIT_MKT = { rascunho: ['Rascunho', ''], ativa: ['Ativa', 'ok'], agendada: ['Agendada', 'aviso'], esgotada: ['Esgotada', 'aviso'], expirada: ['Expirada', ''], encerrada: ['Encerrada', ''] };
const seloMkt = s => selo(...SIT_MKT[s]);

async function secaoPromocoes(alvo, p) {
    const A = p.editar, abas = [['campanhas', 'Campanhas'], ['indicadores', 'Indicadores']], corpo = el('div');
    let aba = p.resto[0] === 'indicadores' ? 'indicadores' : 'campanhas';
    const barra = el('div', { className: 'adm-abas', role: 'tablist' }, ...abas.map(([k, t]) => { const b = el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: () => { aba = k; mostrar(); } }); b.dataset.k = k; return b; }));

    function campanhas() {
        const sit = el('select', { ariaLabel: 'Filtrar por situação' }, new Option('Todas as situações', ''), ...Object.entries(SIT_MKT).map(([k, v]) => new Option(v[0], k)));
        const tipo = el('select', { ariaLabel: 'Filtrar por tipo' }, new Option('Todos os tipos', ''), ...Object.entries(TIPOS_MKT).map(([k, v]) => new Option(v, k)));
        const rota = x => `/painel/marketing/campanhas/${x.id}`;
        const cfg = crud(corpo, { titulo: 'Campanhas', filtros: [sit, tipo],
            texto: 'Crie a campanha como rascunho, confira e publique. Cupons (com código) valem no simulador; a campanha publicada aparece em Promoções e, se marcada, no banner do site. Encerrar tira do site e bloqueia novos usos.',
            lista: () => api(`/painel/marketing/campanhas?${new URLSearchParams({ status: sit.value, tipo: tipo.value })}`), nome: x => x.titulo, podeEditar: A, podeExcluir: A,
            novo: { rotulo: 'Nova campanha', salvar: c => api('/painel/marketing/campanhas', { metodo: 'POST', corpo: c }) }, editar: (x, c) => api(rota(x), { metodo: 'PATCH', corpo: c }),
            excluir: x => api(rota(x), { metodo: 'DELETE' }),
            extras: (x, tentar, botao) => !A ? [] : [x.status === 'rascunho' && botao('Publicar', () => tentar(() => api(`${rota(x)}/publicar`, { metodo: 'POST' })), 'pri'),
                x.status === 'publicada' && botao('Encerrar', () => { if (confirm(`Encerrar "${x.titulo}"? Ela sai do site e não aceita novos usos.`)) tentar(() => api(`${rota(x)}/encerrar`, { metodo: 'POST' })); })].filter(Boolean),
            colunas: [['Campanha', x => x.titulo], ['Tipo', x => x.tipo_rotulo], ['Cupom', x => x.codigo ? el('code', { textContent: x.codigo }) : '—'], ['Desconto', x => x.rotulo_desconto || '—'],
                ['Período', x => `${dataBR(x.inicio)} a ${dataBR(x.fim)}`], ['Escopo', x => x.pacote || x.destino || 'Todos os pacotes'], ['Uso', x => x.limite_uso ? `${x.usos} de ${x.limite_uso}` : x.usos],
                ['Situação', x => seloMkt(x.situacao)]],
            campos: [{ n: 'tipo', rotulo: 'Tipo de campanha', tipo: 'select', opcoes: Object.entries(TIPOS_MKT) }, { n: 'titulo', rotulo: 'Título' }, { n: 'descricao', rotulo: 'Descrição (aparece no site)', tipo: 'area' },
                { n: 'codigo', rotulo: 'Código do cupom', ajuda: 'Letras e números, sem espaço. Obrigatório para cupom; vale no simulador.', vazio_null: true },
                { n: 'desconto_tipo', rotulo: 'Regra de desconto', tipo: 'select', opcoes: [['nenhum', 'Sem desconto (só divulgação)'], ['percentual', 'Percentual (%)'], ['fixo', 'Valor fixo (R$)']] },
                { n: 'desconto', rotulo: 'Desconto', tipo: 'number', passo: '0.01', ajuda: 'Percentual inteiro de 1 a 70, ou valor em reais (a partir de 5).' },
                { n: 'minimo', rotulo: 'Valor mínimo da viagem (R$)', tipo: 'number', passo: '0.01', ajuda: 'O cupom só vale para totais iguais ou acima disso.' },
                { n: 'teto', rotulo: 'Desconto máximo (R$, só percentual)', tipo: 'number', passo: '0.01', vazio_null: true },
                { n: 'inicio', rotulo: 'Início', tipo: 'date' }, { n: 'fim', rotulo: 'Encerramento', tipo: 'date', ajuda: 'Oferta relâmpago: no máximo 7 dias.' },
                { n: 'limite_uso', rotulo: 'Limite de utilização', tipo: 'number', vazio_null: true, ajuda: 'Vazio = sem limite.' },
                { n: 'pacote_slug', rotulo: 'Vale só para o pacote', tipo: 'select', opcoes: async () => [['', 'Todos'], ...await opcoesPacote()], vazio_null: true },
                { n: 'destino_slug', rotulo: 'Ou só para o destino', tipo: 'select', opcoes: async () => [['', 'Todos'], ...await opcoesDestino()], vazio_null: true },
                { n: 'banner', rotulo: 'Mostrar no banner da página inicial', tipo: 'check' }, { n: 'banner_cor', rotulo: 'Cor do banner', tipo: 'select', opcoes: [['azul', 'Azul'], ['laranja', 'Laranja'], ['verde', 'Verde'], ['roxo', 'Roxo']] },
                { n: 'publica', rotulo: 'Aparece na área pública de promoções (desmarque para cupom privado)', tipo: 'check', padrao: true }] });
        [sit, tipo].forEach(f => f.addEventListener('change', () => cfg.recarregar()));
    }

    async function indicadores() {
        const de = el('input', { type: 'date', name: 'de' }), ate = el('input', { type: 'date', name: 'ate' });
        const f = el('form', { className: 'adm-barra-ferramentas', role: 'search', ariaLabel: 'Período dos indicadores' }, el('label', {}, 'De ', de), el('label', {}, 'Até ', ate));
        const conteudo = el('div');
        async function carregar() {
            const q = new URLSearchParams([...new FormData(f)].filter(([, v]) => v));
            const i = await api(`/painel/marketing/indicadores?${q}`), r = i.resumo;
            conteudo.replaceChildren(el('p', { className: 'adm-aviso', textContent: i.aviso }),
                el('div', { className: 'adm-kpis' }, kpiCrm(`${r.campanhas_ativas}`, 'Campanhas ativas', `de ${r.campanhas} cadastradas`), kpiCrm(r.visualizacoes.toLocaleString('pt-BR'), 'Visualizações'),
                    kpiCrm(r.solicitacoes.toLocaleString('pt-BR'), 'Solicitações', `${pct(r.taxa_solicitacao)} das visualizações`), kpiCrm(r.conversoes.toLocaleString('pt-BR'), 'Conversões', `${pct(r.taxa_conversao)} das solicitações`),
                    kpiCrm(r.cupons_usados.toLocaleString('pt-BR'), 'Cupons usados')),
                el('div', { className: 'adm-grade-cartoes' },
                    cartaoGrafico('Funil de campanhas', barrasH([{ nome: 'Visualizações', valor: r.visualizacoes }, { nome: 'Solicitações', valor: r.solicitacoes }, { nome: 'Conversões', valor: r.conversoes }], v => v.toLocaleString('pt-BR'))),
                    cartaoGrafico('Conversões por tipo de campanha', barrasH(i.por_tipo.map(t => ({ nome: t.rotulo, valor: t.conversoes })), v => `${v}`)),
                    cartaoGrafico('Visualizações por mês', html(graficoBarras('Visualizações por mês', i.meses, i.serie.visualizacao, v => String(v)))),
                    cartaoGrafico('Solicitações e conversões por mês', html(graficoLinhas('Solicitações e conversões por mês', i.meses, [{ nome: 'Solicitações', valores: i.serie.solicitacao }, { nome: 'Conversões', valores: i.serie.conversao }])))),
                el('h3', { textContent: 'Desempenho por campanha' }),
                tabelaSimples([['Campanha', x => x.titulo], ['Tipo', x => x.tipo_rotulo], ['Situação', x => seloMkt(x.situacao)], ['Visualizações', x => x.visualizacoes], ['Solicitações', x => x.solicitacoes],
                    ['Conversões', x => x.conversoes], ['Taxa de solicitação', x => pct(x.taxa_solicitacao)], ['Taxa de conversão', x => pct(x.taxa_conversao)], ['Usos', x => x.limite_uso ? `${x.usos} de ${x.limite_uso}` : x.usos]], i.por_campanha));
        }
        f.addEventListener('change', () => carregar().catch(e => { conteudo.textContent = msgErro(e); }));
        corpo.replaceChildren(f, conteudo);
        await carregar();
    }

    async function mostrar() {
        barra.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', b.dataset.k === aba ? 'page' : 'false'));
        corpo.replaceChildren();
        try { await (aba === 'campanhas' ? campanhas() : indicadores()); } catch (e) { corpo.textContent = msgErro(e); }
    }
    alvo.replaceChildren(el('h2', { textContent: 'Marketing e promoções' }), el('p', { textContent: 'Campanhas comerciais demonstrativas: promoções, cupons, campanhas sazonais, ofertas relâmpago, banners e pacotes em destaque. Sem ferramentas externas de marketing.' }), barra, corpo);
    await mostrar();
}

function secaoFornecedores(alvo, p) {
    crud(alvo, { titulo: 'Fornecedores', texto: 'Parceiros fictícios de passagens, hospedagem, veículos, passeios e transporte.',
        ...crudGenerico('fornecedores', { novo: 'Novo fornecedor', nome: x => x.nome, extras: alternar('fornecedores') }), podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Fornecedor', x => x.nome], ['Categoria', x => x.categoria], ['Contato', x => x.contato], ['Telefone', x => x.telefone], ['Cidade', x => x.cidade], ['Situação', x => ativoSelo(x.ativo)]],
        campos: [{ n: 'nome', rotulo: 'Nome' }, { n: 'categoria', rotulo: 'Categoria', tipo: 'select', opcoes: [['aereo', 'Aéreo'], ['hospedagem', 'Hospedagem'], ['veiculos', 'Veículos'], ['passeios', 'Passeios'], ['transporte', 'Transporte'], ['outro', 'Outro']] },
            { n: 'contato', rotulo: 'Pessoa de contato' }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' }, { n: 'email', rotulo: 'E-mail', tipo: 'email' }, { n: 'cidade', rotulo: 'Cidade' }, { n: 'observacoes', rotulo: 'Observações', tipo: 'area' }, ATIVO] });
}

const ESTADOS_SOL = { aberta: 'Aberta', em_andamento: 'Em andamento', resolvida: 'Resolvida' };
const ASSUNTOS = { duvida: 'Dúvida', alteracao: 'Alteração', cancelamento: 'Cancelamento', pagamento: 'Pagamento', outro: 'Outro' };
function secaoAtendimento(alvo, p) {
    const filtro = el('select', { ariaLabel: 'Filtrar por status' }, new Option('Todas', ''), ...Object.entries(ESTADOS_SOL).map(([k, v]) => new Option(v, k)));
    const cfg = crud(alvo, { titulo: 'Atendimento', texto: 'Solicitações enviadas pelos clientes na área do cliente. A resposta aparece para o cliente.', filtros: [filtro],
        lista: () => api(`/solicitacoes${filtro.value ? `?status=${filtro.value}` : ''}`), nome: x => `Solicitação #${x.id}`, podeEditar: p.editar, podeExcluir: p.editar && !p.so_admin.includes('excluir'),
        colunas: [['Nº', x => x.id], ['Data', x => dataBR(x.criado_em)], ['Cliente', x => x.cliente], ['Assunto', x => ASSUNTOS[x.assunto]], ['Mensagem', x => lista(x.mensagem, 70)], ['Status', x => selo(ESTADOS_SOL[x.status], x.status === 'resolvida' ? 'ok' : 'aviso')]],
        campos: [{ n: 'status', rotulo: 'Status', tipo: 'select', opcoes: Object.entries(ESTADOS_SOL) }, { n: 'resposta', rotulo: 'Resposta ao cliente', tipo: 'area' }],
        editar: (x, c) => api(`/solicitacoes/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/painel/solicitacoes/${x.id}`, { metodo: 'DELETE' }) });
    filtro.addEventListener('change', () => cfg.recarregar());
}

async function secaoRelatorios(alvo) {
    const f = el('form', { className: 'adm-barra-ferramentas', role: 'search' });
    f.innerHTML = `<label>Relatório <select name="tipo"><option value="vendas">Vendas (reservas)</option><option value="financeiro">Financeiro</option><option value="clientes">Clientes</option><option value="orcamentos">Orçamentos</option><option value="pacotes">Desempenho dos pacotes</option></select></label>
        <label>De <input type="date" name="de"></label><label>Até <input type="date" name="ate"></label><button type="submit" class="adm-btn pri">Gerar</button>`;
    const saida = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    alvo.replaceChildren(el('h2', { textContent: 'Relatórios' }), f, aviso, saida);
    f.addEventListener('submit', async e => {
        e.preventDefault(); aviso.textContent = '';
        const q = new URLSearchParams([...new FormData(f)].filter(([k, v]) => v && k !== 'tipo')).toString();
        try {
            const r = await api(`/painel/relatorios/${f.tipo.value}${q ? '?' + q : ''}`);
            const csv = () => baixarCsv(`relatorio-${f.tipo.value}.csv`, r.colunas, r.linhas);
            saida.replaceChildren(el('h3', { textContent: r.titulo }), el('p', { textContent: `${r.linhas.length} linha(s)${r.total !== null ? ` · total ${reais(r.total)}` : ''}. ${r.aviso}` }),
                el('p', {}, el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Baixar CSV', onclick: csv }), ' ', el('button', { type: 'button', className: 'adm-btn', textContent: 'Imprimir', onclick: () => window.print() })),
                el('div', { className: 'adm-rolagem' }, el('table', { className: 'adm-tabela' }, el('thead', {}, el('tr', {}, ...r.colunas.map(c => el('th', { scope: 'col', textContent: c })))),
                    el('tbody', {}, ...r.linhas.slice(0, 200).map(l => el('tr', {}, ...l.map(c => el('td', { textContent: typeof c === 'number' && !Number.isInteger(c) ? c.toFixed(2).replace('.', ',') : c ?? '' }))))))));
        } catch (err) { aviso.textContent = msgErro(err); }
    });
    f.requestSubmit();
}

function secaoUsuarios(alvo, p) {
    crud(alvo, { titulo: 'Usuários', texto: 'Quem entra neste painel. Atendente: dashboard, clientes (consulta), reservas, orçamentos e atendimento. Administrador: tudo. Você não altera o próprio perfil.',
        lista: () => api('/painel/usuarios'), nome: x => x.nome, podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Nome', x => x.nome], ['E-mail', x => x.email], ['Perfil', x => x.papel === 'admin' ? 'Administrador' : 'Atendente'], ['Desde', x => dataBR(x.criado_em)], ['Situação', x => ativoSelo(x.ativo, 'Ativo', 'Desativado')]],
        campos: [{ n: 'nome', rotulo: 'Nome' }, { n: 'email', rotulo: 'E-mail', tipo: 'email' }, { n: 'papel', rotulo: 'Perfil', tipo: 'select', opcoes: [['atendente', 'Atendente'], ['admin', 'Administrador']] },
            { n: 'senha', rotulo: 'Senha inicial', tipo: 'password', so_novo: true, ajuda: 'Mínimo de 8 caracteres, com letras e números.' }, { n: 'nova_senha', rotulo: 'Nova senha (opcional)', tipo: 'password', so_edicao: true },
            { n: 'ativo', rotulo: 'Conta ativa', tipo: 'check', so_edicao: true }],
        novo: { rotulo: 'Novo usuário', salvar: c => api('/painel/usuarios', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/painel/usuarios/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/painel/usuarios/${x.id}`, { metodo: 'DELETE' }) });
}

async function secaoConfiguracoes(alvo, p) {
    const c = await api('/painel/configuracoes');
    const nomes = { agencia_nome: 'Nome da agência', telefone: 'Telefone', email: 'E-mail de contato', endereco: 'Endereço', horario: 'Horário de atendimento', aviso_painel: 'Aviso exibido no painel' };
    const f = el('form', { className: 'reserva adm-form', noValidate: true });
    f.append(...Object.entries(nomes).map(([k, t]) => el('label', { className: 'campo' }, t + ' ', el('input', { name: k, value: c[k], disabled: !p.editar }))),
        ...(p.editar ? [el('button', { type: 'submit', className: 'adm-btn pri', textContent: 'Salvar configurações' })] : []), el('p', { className: 'reserva-resumo', role: 'status' }));
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api('/painel/configuracoes', { metodo: 'PUT', corpo: Object.fromEntries(new FormData(f)) }); resumo(f).textContent = 'Configurações salvas.'; } catch (err) { resumo(f).textContent = msgErro(err); }
    });
    alvo.replaceChildren(el('h2', { textContent: 'Configurações' }), el('p', { textContent: 'Dados da agência guardados no banco. O site público ainda usa os textos próprios dele; aqui ficam os dados de referência da equipe.' }), f);
}

// ---------- CRM: funil de vendas, clientes, lembretes e conversão ----------
const ETAPAS_CRM = [['novo_contato', 'Novo contato'], ['atendimento_iniciado', 'Atendimento iniciado'], ['orcamento_enviado', 'Orçamento enviado'], ['negociacao', 'Negociação'],
    ['aguardando_pagamento', 'Aguardando pagamento'], ['venda_confirmada', 'Venda confirmada'], ['oportunidade_perdida', 'Oportunidade perdida']];
const ETAPA_NOME = Object.fromEntries(ETAPAS_CRM);
const etapaSelo = e => selo(ETAPA_NOME[e], e === 'venda_confirmada' ? 'ok' : e === 'oportunidade_perdida' ? 'perigo' : 'aviso');
const CLASSES_CRM = { potencial: ['Potencial', 'aviso'], ativo: ['Ativo', 'ok'], recorrente: ['Recorrente', 'ok'], inativo: ['Inativo', 'perigo'] };
const ORIGENS_CRM = [['site', 'Site'], ['whatsapp', 'WhatsApp'], ['telefone', 'Telefone'], ['indicacao', 'Indicação'], ['redes_sociais', 'Redes sociais'], ['outro', 'Outro']];
const ORIGEM_NOME = Object.fromEntries(ORIGENS_CRM);
const CANAIS_CRM = [['whatsapp', 'WhatsApp'], ['telefone', 'Telefone'], ['email', 'E-mail'], ['presencial', 'Presencial'], ['site', 'Site'], ['outro', 'Outro']];
const CANAL_NOME = { ...Object.fromEntries(CANAIS_CRM), ...ASSUNTOS };
const com = (primeiro, lista) => [primeiro, ...lista];
const pct = v => `${String(v).replace('.', ',')}%`;
const dataHoraBR = iso => iso ? `${dataBR(iso)} ${iso.slice(11, 16)}` : '';
const numerar = c => { for (const k of ['cliente_id', 'responsavel_id', 'oportunidade_id']) if (k in c) c[k] = c[k] === '' || c[k] === null ? null : Number(c[k]); return c; };
const semVazios = (c, chaves) => { for (const k of chaves) if (c[k] === '' || c[k] === null) delete c[k]; return c; };

function tabelaSimples(colunas, linhas, vazio = 'Nenhum registro.') {
    return el('div', { className: 'adm-rolagem' }, el('table', { className: 'adm-tabela' }, el('thead', {}, el('tr', {}, ...colunas.map(([r]) => el('th', { scope: 'col', textContent: r })))),
        el('tbody', {}, ...(linhas.length ? linhas.map(x => el('tr', {}, ...colunas.map(([, f]) => el('td', {}, f(x) ?? '')))) : [el('tr', {}, el('td', { colSpan: colunas.length, textContent: vazio }))]))));
}
const kpiCrm = (valor, rotulo, nota = '') => el('div', { className: 'adm-kpi' }, el('strong', { textContent: valor }), el('span', { textContent: rotulo }), ...(nota ? [el('small', { textContent: nota })] : []));

async function secaoCRM(alvo, p) {
    const A = p.editar, admin = !p.so_admin.includes('excluir');
    const topo = el('div'), conteudo = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    const equipe = await api('/painel/crm/responsaveis');
    const opcoesEquipe = () => equipe.map(r => [r.id, r.nome]);
    const opcoesCliente = async () => (await api('/painel/crm/clientes')).clientes.map(c => [c.id, c.nome]);
    const abas = { funil: 'Funil de vendas', clientes: 'Clientes', lembretes: 'Lembretes', conversao: 'Conversão' };
    const barra = el('div', { className: 'adm-abas', role: 'tablist' }, ...Object.entries(abas).map(([k, t]) => { const b = el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: () => abrir(k) }); b.dataset.k = k; return b; }));
    const ctx = { A, admin, opcoesEquipe, opcoesCliente, equipe, kpis, abrir, aviso };

    async function kpis() {
        const r = await api('/painel/crm/resumo'), c = r.classes;
        topo.replaceChildren(el('div', { className: 'adm-kpis' }, kpiCrm(c.potencial, 'Clientes potenciais', 'ainda sem compra'), kpiCrm(c.ativo, 'Clientes ativos', 'uma compra'), kpiCrm(c.recorrente, 'Clientes recorrentes', 'duas compras ou mais'),
            kpiCrm(c.inativo, 'Clientes inativos', 'sem movimento há 180 dias'), kpiCrm(r.oportunidades_abertas, 'Oportunidades abertas', `${reais(r.valor_em_aberto)} em negociação · ${r.paradas} parada(s)`),
            kpiCrm(r.lembretes_atrasados, 'Lembretes atrasados', `${r.lembretes_hoje} para hoje`), kpiCrm(r.vendas_mes, 'Vendas no mês')));
    }
    async function abrir(aba, arg, mensagem) {
        barra.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', b.dataset.k === aba ? 'page' : 'false'));
        aviso.textContent = mensagem || '';
        conteudo.replaceChildren();
        try { await ({ funil: crmFunil, clientes: crmClientes, lembretes: crmLembretes, conversao: crmConversao })[aba](conteudo, ctx, arg); } catch (e) { aviso.textContent = msgErro(e); }
    }
    alvo.replaceChildren(el('h2', { textContent: 'CRM' }), el('p', { textContent: 'Clientes e oportunidades comerciais. Pedidos de orçamento, reservas e pagamentos movem o funil sozinhos; a equipe também move as etapas. Dados fictícios.' }), topo, barra, aviso, conteudo);
    await kpis();
    if (p.resto[0] === 'cliente' && /^\d+$/.test(p.resto[1] || '')) await crmFicha(conteudo, ctx, Number(p.resto[1])); else await abrir('funil');
}

// ----- funil -----
async function crmFunil(alvo, ctx) {
    const q = el('input', { type: 'search', placeholder: 'Buscar oportunidade ou cliente', ariaLabel: 'Buscar oportunidade ou cliente', className: 'adm-busca' });
    const origem = el('select', { ariaLabel: 'Filtrar por origem' }, new Option('Todas as origens', ''), ...ORIGENS_CRM.map(([v, t]) => new Option(t, v)));
    const resp = el('select', { ariaLabel: 'Filtrar por responsável' }, new Option('Todos os responsáveis', ''), ...ctx.opcoesEquipe().map(([v, t]) => new Option(t, v)));
    const quadro = el('div', { className: 'adm-funil' });
    const campos = [{ n: 'cliente_id', rotulo: 'Cliente', tipo: 'select', opcoes: ctx.opcoesCliente }, { n: 'titulo', rotulo: 'Título da oportunidade' }, { n: 'valor', rotulo: 'Valor estimado (R$)', tipo: 'number', passo: '0.01', padrao: 0 },
        { n: 'origem', rotulo: 'Origem', tipo: 'select', opcoes: ORIGENS_CRM }, { n: 'destino', rotulo: 'Destino', tipo: 'select', opcoes: async () => [['', 'Sem destino definido'], ...await opcoesDestino()] },
        { n: 'etapa', rotulo: 'Etapa', tipo: 'select', opcoes: ETAPAS_CRM.slice(0, 6) }, { n: 'responsavel_id', rotulo: 'Responsável', tipo: 'select', opcoes: ctx.opcoesEquipe }];
    const editar = campos.filter(c => c.n !== 'cliente_id' && c.n !== 'etapa');
    const nova = () => abrirForm('Nova oportunidade', campos, {}, async c => { await api('/painel/crm/oportunidades', { metodo: 'POST', corpo: semVazios(numerar(c), ['destino']) }); await carregar(); await ctx.kpis(); });
    const mover = async (o, etapa) => {
        const gravar = corpo => api(`/painel/crm/oportunidades/${o.id}`, { metodo: 'PATCH', corpo }).then(() => Promise.all([carregar(), ctx.kpis()]));
        if (etapa === 'oportunidade_perdida') return abrirForm('Motivo da perda', [{ n: 'motivo_perda', rotulo: 'Por que a oportunidade foi perdida?' }], {}, c => gravar({ etapa, ...c })).then(carregar);
        try { ctx.aviso.textContent = ''; await gravar({ etapa }); } catch (e) { ctx.aviso.textContent = msgErro(e); await carregar(); }
    };
    const contato = o => abrirForm(`Registrar contato: ${o.cliente}`, [{ n: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: [['contato', 'Contato comercial'], ['atendimento', 'Atendimento (suporte)']] },
        { n: 'canal', rotulo: 'Canal', tipo: 'select', opcoes: CANAIS_CRM }, { n: 'resumo', rotulo: 'O que foi conversado', tipo: 'area' }], {}, async c => { await api(`/painel/crm/clientes/${o.cliente_id}/contatos`, { metodo: 'POST', corpo: { ...c, oportunidade_id: o.id } }); await carregar(); await ctx.kpis(); });
    const cartao = o => el('article', { className: 'adm-op' },
        el('strong', { textContent: o.titulo }), el('button', { type: 'button', className: 'adm-link', textContent: o.cliente, onclick: () => crmFicha(alvo, ctx, o.cliente_id) }),
        el('span', { textContent: `${reais(o.valor)} · ${dataBR(o.atualizado_em)}` }),
        el('div', { className: 'adm-selos' }, selo(ORIGEM_NOME[o.origem]), ...(o.destino ? [selo(o.destino)] : []), ...(o.orcamento_id ? [selo(`pedido #${o.orcamento_id}`)] : []), ...(o.reserva_id ? [selo(`reserva #${o.reserva_id}`)] : []),
            ...(o.parada_dias ? [selo(`parada há ${o.parada_dias} dias`, 'aviso')] : [])),
        ...(o.responsavel ? [el('small', { textContent: `Responsável: ${o.responsavel}` })] : []), ...(o.motivo_perda ? [el('small', { textContent: `Motivo: ${o.motivo_perda}` })] : []),
        ...(ctx.A ? [el('select', { ariaLabel: `Mover ${o.titulo} para outra etapa`, onchange: e => mover(o, e.target.value) }, new Option('Mover para…', ''), ...ETAPAS_CRM.filter(([v]) => v !== o.etapa).map(([v, t]) => new Option(t, v))),
            el('div', { className: 'adm-acoes-linha' }, el('button', { type: 'button', className: 'adm-btn', textContent: 'Contato', onclick: () => contato(o) }),
                el('button', { type: 'button', className: 'adm-btn', textContent: 'Editar', onclick: () => abrirForm(`Editar: ${o.titulo}`, editar, { ...o, destino: o.destino_slug || '' }, async c => { await api(`/painel/crm/oportunidades/${o.id}`, { metodo: 'PATCH', corpo: numerar(c) }); await carregar(); }) }),
                ...(ctx.admin ? [el('button', { type: 'button', className: 'adm-btn perigo', textContent: 'Excluir', onclick: async () => { if (confirm(`Excluir a oportunidade "${o.titulo}"?`)) { try { await api(`/painel/crm/oportunidades/${o.id}`, { metodo: 'DELETE' }); await carregar(); await ctx.kpis(); } catch (e) { ctx.aviso.textContent = msgErro(e); } } } })] : []))] : []));
    async function carregar() {
        const par = new URLSearchParams([['q', q.value.trim()], ['origem', origem.value], ['responsavel', resp.value]].filter(([, v]) => v));
        const d = await api(`/painel/crm/funil${par.size ? '?' + par : ''}`);
        quadro.replaceChildren(...d.etapas.map(e => el('section', { className: `adm-coluna ${e.id}`, ariaLabel: e.rotulo }, el('div', { className: 'adm-coluna-topo' }, el('strong', { textContent: e.rotulo }), el('small', { textContent: `${e.quantidade} oportunidade(s) · ${reais(e.valor)}` })),
            ...(e.itens.length ? e.itens.map(cartao) : [el('small', { textContent: 'Nenhuma oportunidade.' })]))));
    }
    let espera; q.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(carregar, 250); });
    origem.addEventListener('change', carregar); resp.addEventListener('change', carregar);
    alvo.replaceChildren(el('div', { className: 'adm-barra-ferramentas' }, q, origem, resp, ...(ctx.A ? [el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Nova oportunidade', onclick: nova })] : [])), quadro);
    await carregar();
}

// ----- lista de clientes -----
function crmClientes(alvo, ctx) {
    const classe = el('select', { ariaLabel: 'Filtrar por classificação' }, new Option('Todas as classificações', ''), ...Object.entries(CLASSES_CRM).map(([k, v]) => new Option(v[0], k)));
    const estado = el('select', { ariaLabel: 'Filtrar por estado' }, new Option('Todos os estados', ''), ...UFS.map(u => new Option(u, u)));
    const cidade = el('input', { type: 'search', placeholder: 'Cidade', ariaLabel: 'Filtrar por cidade' }), pref = el('input', { type: 'search', placeholder: 'Preferência (praia, serra...)', ariaLabel: 'Filtrar por preferência de viagem' });
    const cadastro = [{ n: 'nome', rotulo: 'Nome completo', so_novo: true }, { n: 'email', rotulo: 'E-mail', tipo: 'email', so_novo: true }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' }, { n: 'whatsapp', rotulo: 'WhatsApp com DDD', tipo: 'tel' },
        { n: 'cidade', rotulo: 'Cidade' }, { n: 'estado', rotulo: 'Estado', tipo: 'select', opcoes: com(['', 'Não informado'], UFS.map(u => [u, u])) }, { n: 'cpf', rotulo: 'CPF fictício ou identificador demonstrativo', ajuda: 'Use um código de teste (ex.: DEMO-0001), nunca um CPF real.' },
        { n: 'preferencias', rotulo: 'Preferências de viagem', tipo: 'area' }, { n: 'observacoes', rotulo: 'Observações internas', tipo: 'area' }];
    const cfg = crud(alvo, {
        titulo: '', texto: 'Cadastro, classificação e histórico dos clientes. Potencial: ainda não comprou · Ativo: uma compra · Recorrente: duas ou mais · Inativo: sem compra, pedido nem contato há 180 dias.', filtros: [classe, estado, cidade, pref],
        lista: async () => (await api(`/painel/crm/clientes?${new URLSearchParams([['classe', classe.value], ['estado', estado.value], ['cidade', cidade.value.trim()], ['preferencia', pref.value.trim()]].filter(([, v]) => v))}`)).clientes,
        nome: x => x.nome, podeEditar: ctx.A, podeExcluir: false,
        colunas: [['Cliente', x => el('button', { type: 'button', className: 'adm-link', textContent: x.nome, onclick: () => crmFicha(alvo, ctx, x.id) })], ['Classe', x => selo(...CLASSES_CRM[x.classe])], ['Cidade', x => [x.cidade, x.estado].filter(Boolean).join(' / ')],
            ['WhatsApp', x => x.whatsapp || ''], ['Compras', x => x.compras], ['Total comprado', x => reais(x.gasto)], ['Em aberto', x => x.oportunidades_abertas], ['Última atividade', x => dataBR(x.ultima_atividade)], ['Próx. lembrete', x => dataBR(x.proximo_lembrete)]],
        campos: cadastro, camposEditar: cadastro.filter(c => !c.so_novo || ctx.admin).map(c => ({ ...c, so_novo: false })),
        novo: { rotulo: 'Novo cliente', salvar: async c => { const r = await api('/painel/crm/clientes', { metodo: 'POST', corpo: c }); await crmFicha(alvo, ctx, r.id, 'Cliente cadastrado sem senha: ele define a dele em "Esqueci minha senha", na área do cliente.'); await ctx.kpis(); } },
        editar: async (x, c) => { await api(`/painel/crm/clientes/${x.id}`, { metodo: 'PATCH', corpo: c }); await ctx.kpis(); },
        extras: (x, t, botao) => [botao('Ficha', () => crmFicha(alvo, ctx, x.id))] });
    [classe, estado].forEach(f => f.addEventListener('change', () => cfg.recarregar())); [cidade, pref].forEach(f => f.addEventListener('change', () => cfg.recarregar()));
}

// ----- ficha do cliente -----
async function crmFicha(alvo, ctx, cid, mensagem = '') {
    const f = await api(`/painel/crm/clientes/${cid}`), r = f.resumo;
    const recarregar = async (m = '') => { await Promise.all([crmFicha(alvo, ctx, cid, m), ctx.kpis()]); };
    const tentar = async fn => { try { await fn(); await recarregar(); } catch (e) { ctx.aviso.textContent = msgErro(e); } };
    const bt = (t, fn, cls = '') => el('button', { type: 'button', className: `adm-btn ${cls}`, textContent: t, onclick: fn });
    const abertas = f.oportunidades.filter(o => !['venda_confirmada', 'oportunidade_perdida'].includes(o.etapa));
    const dado = (t, v) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: v || '—' }));
    const cadastro = [{ n: 'nome', rotulo: 'Nome completo' }, { n: 'email', rotulo: 'E-mail', tipo: 'email' }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' }, { n: 'whatsapp', rotulo: 'WhatsApp com DDD', tipo: 'tel' }, { n: 'cidade', rotulo: 'Cidade' },
        { n: 'estado', rotulo: 'Estado', tipo: 'select', opcoes: com(['', 'Não informado'], UFS.map(u => [u, u])) }, { n: 'cpf', rotulo: 'CPF fictício ou identificador demonstrativo' }, { n: 'preferencias', rotulo: 'Preferências de viagem', tipo: 'area' }, { n: 'observacoes', rotulo: 'Observações internas', tipo: 'area' }]
        .filter(c => ctx.admin || !['nome', 'email'].includes(c.n));
    const secao = (titulo, ...filhos) => el('section', { className: 'adm-cartao' }, el('h3', { textContent: titulo }), ...filhos);
    ctx.aviso.textContent = mensagem;
    alvo.replaceChildren(
        el('div', { className: 'adm-ficha-topo' }, bt('← Clientes', () => ctx.abrir('clientes')), el('h3', { textContent: f.nome }), selo(...CLASSES_CRM[f.classe]), selo(f.ativo ? 'Conta ativa' : 'Conta desativada', f.ativo ? 'ok' : 'aviso'),
            ...(ctx.A ? [bt('Editar dados', () => abrirForm(`Editar: ${f.nome}`, cadastro, f, async c => { await api(`/painel/crm/clientes/${cid}`, { metodo: 'PATCH', corpo: c }); await recarregar(); }), 'pri'),
                bt('Novo contato', () => abrirForm('Registrar contato', [{ n: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: [['contato', 'Contato comercial'], ['atendimento', 'Atendimento (suporte)']] }, { n: 'canal', rotulo: 'Canal', tipo: 'select', opcoes: CANAIS_CRM },
                    { n: 'oportunidade_id', rotulo: 'Oportunidade (opcional)', tipo: 'select', opcoes: com(['', 'Nenhuma'], abertas.map(o => [o.id, o.titulo])) }, { n: 'resumo', rotulo: 'O que foi conversado', tipo: 'area' }], {},
                    async c => { await api(`/painel/crm/clientes/${cid}/contatos`, { metodo: 'POST', corpo: semVazios(numerar(c), ['oportunidade_id']) }); await recarregar(); })),
                bt('Nova oportunidade', () => abrirForm('Nova oportunidade', [{ n: 'titulo', rotulo: 'Título da oportunidade' }, { n: 'valor', rotulo: 'Valor estimado (R$)', tipo: 'number', passo: '0.01', padrao: 0 }, { n: 'origem', rotulo: 'Origem', tipo: 'select', opcoes: ORIGENS_CRM },
                    { n: 'destino', rotulo: 'Destino', tipo: 'select', opcoes: async () => [['', 'Sem destino definido'], ...await opcoesDestino()] }, { n: 'etapa', rotulo: 'Etapa', tipo: 'select', opcoes: ETAPAS_CRM.slice(0, 6) }], {},
                    async c => { await api('/painel/crm/oportunidades', { metodo: 'POST', corpo: semVazios({ ...c, cliente_id: cid }, ['destino']) }); await recarregar(); })),
                bt('Novo lembrete', () => abrirForm('Novo lembrete comercial', [{ n: 'titulo', rotulo: 'Lembrete' }, { n: 'vencimento', rotulo: 'Para quando', tipo: 'date' }, { n: 'responsavel_id', rotulo: 'Responsável', tipo: 'select', opcoes: ctx.opcoesEquipe }], {},
                    async c => { await api('/painel/crm/lembretes', { metodo: 'POST', corpo: numerar({ ...c, cliente_id: cid }) }); await recarregar(); }))] : [])),
        el('div', { className: 'adm-kpis' }, kpiCrm(r.compras, 'Compras', 'reservas confirmadas ou concluídas'), kpiCrm(reais(r.gasto), 'Total comprado'), kpiCrm(reais(r.ticket_medio), 'Ticket médio'), kpiCrm(dataBR(r.ultima_compra) || '—', 'Última compra'),
            kpiCrm(f.orcamentos_lista.length, 'Orçamentos'), kpiCrm(abertas.length, 'Oportunidades abertas')),
        el('div', { className: 'adm-pilha' },
            secao('Dados do cliente', el('dl', { className: 'adm-dados' }, dado('E-mail', f.email), dado('Telefone', f.telefone), dado('WhatsApp', f.whatsapp), dado('CPF (demonstrativo)', f.cpf), dado('Cidade / UF', [f.cidade, f.estado].filter(Boolean).join(' / ')),
                dado('Preferências de viagem', f.preferencias), dado('Observações internas', f.observacoes), dado('Cliente desde', dataBR(f.criado_em)), dado('Última atividade', dataBR(f.ultima_atividade)))),
            secao('Oportunidades', tabelaSimples([['Oportunidade', x => x.titulo], ['Etapa', x => etapaSelo(x.etapa)], ['Valor', x => reais(x.valor)], ['Origem', x => ORIGEM_NOME[x.origem]], ['Responsável', x => x.responsavel || ''], ['Atualizada', x => dataBR(x.atualizado_em)], ['Motivo da perda', x => x.motivo_perda || '']], f.oportunidades, 'Nenhuma oportunidade.')),
            secao('Histórico de compras e reservas', tabelaSimples([['Reserva', x => `#${x.id}`], ['Data', x => dataBR(x.criado_em)], ['Pacotes', x => lista(x.pacotes || '', 70)], ['Pessoas', x => x.pessoas], ['Valor', x => reais(x.valor)], ['Status', x => selo(...ESTADOS_RES[x.status])],
                ['Pagamento', x => x.pagamento ? selo(...ESTADOS_PAG[x.pagamento]) : '—']], f.compras_lista, 'Nenhuma reserva ainda.')),
            secao('Histórico de orçamentos', tabelaSimples([['Pedido', x => `#${x.id}`], ['Data', x => dataBR(x.criado_em)], ['Serviço', x => x.servico], ['Destino', x => x.destino || ''], ['Valor estimado', x => x.valor ? reais(x.valor) : ''], ['Status', x => selo(ESTADOS_ORC[x.status], x.status === 'fechado' ? 'ok' : x.status === 'perdido' ? 'perigo' : 'aviso')]], f.orcamentos_lista, 'Nenhum pedido de orçamento.')),
            secao('Registro de contatos', tabelaSimples([['Data', x => dataHoraBR(x.criado_em)], ['Canal', x => CANAL_NOME[x.canal]], ['Resumo', x => x.resumo], ['Equipe', x => x.autor || ''],
                ['', x => ctx.admin ? bt('Excluir', () => { if (confirm('Excluir este registro de contato?')) tentar(() => api(`/painel/crm/contatos/${x.id}`, { metodo: 'DELETE' })); }, 'perigo') : '']], f.contatos, 'Nenhum contato registrado.')),
            secao('Histórico de atendimento', tabelaSimples([['Data', x => dataHoraBR(x.criado_em)], ['Origem', x => x.origem === 'cliente' ? 'Pedido na área do cliente' : 'Registrado pela equipe'], ['Assunto / canal', x => CANAL_NOME[x.canal] || x.canal], ['Mensagem', x => lista(x.texto, 90)],
                ['Resposta / situação', x => x.origem === 'cliente' ? `${ESTADOS_SOL[x.status]}${x.resposta ? ': ' + lista(x.resposta, 60) : ''}` : '']], f.atendimentos, 'Nenhum atendimento.')),
            secao('Lembretes comerciais', tabelaSimples([['Para', x => dataBR(x.vencimento)], ['Lembrete', x => x.titulo], ['Situação', x => x.feito ? selo('Feito', 'ok') : new Date(x.vencimento) < new Date(new Date().toDateString()) ? selo('Atrasado', 'perigo') : selo('Pendente', 'aviso')], ['Responsável', x => x.responsavel || ''],
                ['', x => ctx.A ? bt(x.feito ? 'Reabrir' : 'Concluir', () => tentar(() => api(`/painel/crm/lembretes/${x.id}`, { metodo: 'PATCH', corpo: { feito: !x.feito } }))) : '']], f.lembretes, 'Nenhum lembrete.'))));
}

// ----- lembretes -----
function crmLembretes(alvo, ctx) {
    const filtro = el('select', { ariaLabel: 'Filtrar lembretes' }, ...[['pendentes', 'Pendentes'], ['atrasados', 'Atrasados'], ['hoje', 'Para hoje'], ['feitos', 'Concluídos'], ['todos', 'Todos']].map(([v, t]) => new Option(t, v)));
    const cfg = crud(alvo, { titulo: '', texto: 'Tarefas comerciais com data: retornos, propostas, cobranças e reativações. Os atrasados aparecem em vermelho.', filtros: [filtro],
        lista: () => api(`/painel/crm/lembretes?estado=${filtro.value}`), nome: x => x.titulo, podeEditar: ctx.A, podeExcluir: ctx.A,
        colunas: [['Para', x => dataBR(x.vencimento)], ['Lembrete', x => x.titulo], ['Cliente', x => el('button', { type: 'button', className: 'adm-link', textContent: x.cliente, onclick: () => crmFicha(alvo, ctx, x.cliente_id) })],
            ['Oportunidade', x => x.oportunidade || ''], ['Responsável', x => x.responsavel || ''], ['Situação', x => x.feito ? selo('Feito', 'ok') : x.atrasado ? selo('Atrasado', 'perigo') : selo('Pendente', 'aviso')]],
        camposNovo: [{ n: 'cliente_id', rotulo: 'Cliente', tipo: 'select', opcoes: ctx.opcoesCliente }, { n: 'titulo', rotulo: 'Lembrete' }, { n: 'vencimento', rotulo: 'Para quando', tipo: 'date' }, { n: 'responsavel_id', rotulo: 'Responsável', tipo: 'select', opcoes: ctx.opcoesEquipe }],
        camposEditar: [{ n: 'titulo', rotulo: 'Lembrete' }, { n: 'vencimento', rotulo: 'Para quando', tipo: 'date' }, { n: 'responsavel_id', rotulo: 'Responsável', tipo: 'select', opcoes: ctx.opcoesEquipe }, { n: 'feito', rotulo: 'Concluído', tipo: 'check' }],
        ler: x => x, ajustar: c => numerar(c),
        novo: { rotulo: 'Novo lembrete', salvar: async c => { await api('/painel/crm/lembretes', { metodo: 'POST', corpo: c }); await ctx.kpis(); } },
        editar: async (x, c) => { await api(`/painel/crm/lembretes/${x.id}`, { metodo: 'PATCH', corpo: c }); await ctx.kpis(); },
        excluir: async x => { await api(`/painel/crm/lembretes/${x.id}`, { metodo: 'DELETE' }); await ctx.kpis(); },
        extras: (x, tentar, botao) => ctx.A ? [botao(x.feito ? 'Reabrir' : 'Concluir', () => tentar(async () => { await api(`/painel/crm/lembretes/${x.id}`, { metodo: 'PATCH', corpo: { feito: !x.feito } }); await ctx.kpis(); }))] : [] });
    filtro.addEventListener('change', () => cfg.recarregar());
}

// ----- relatórios de conversão -----
async function crmConversao(alvo, ctx) {
    const f = el('form', { className: 'adm-barra-ferramentas', role: 'search' });
    f.innerHTML = `<label>De <input type="date" name="de"></label><label>Até <input type="date" name="ate"></label>
        <label>Origem <select name="origem"><option value="">Todas</option>${ORIGENS_CRM.map(([v, t]) => `<option value="${v}">${t}</option>`).join('')}</select></label>
        <label>Responsável <select name="responsavel"><option value="">Todos</option>${ctx.equipe.map(r => `<option value="${r.id}">${r.nome}</option>`).join('')}</select></label><button type="submit" class="adm-btn pri">Gerar</button>`;
    const saida = el('div');
    alvo.replaceChildren(el('p', { textContent: 'Conversão das oportunidades criadas no período: quantas chegaram a cada etapa do funil e quantas viraram venda.' }), f, saida);
    const gerar = async () => {
        ctx.aviso.textContent = '';
        const q = new URLSearchParams([...new FormData(f)].filter(([, v]) => v)).toString();
        const r = await api(`/painel/crm/conversao${q ? '?' + q : ''}`);
        const larga = c => { c.classList.add('adm-larga'); return c; };
        const tabela = (titulo, linhas) => larga(cartaoGrafico(titulo, tabelaSimples([['', x => x.nome === 'Sem informação' ? x.nome : ORIGEM_NOME[x.nome] || x.nome], ['Oportunidades', x => x.oportunidades], ['Vendas', x => x.vendas], ['Perdidas', x => x.perdidas], ['Conversão', x => pct(x.taxa)], ['Valor ganho', x => reais(x.valor_ganho)]], linhas, 'Sem dados.')));
        saida.replaceChildren(el('p', { className: 'adm-aviso', textContent: r.aviso }),
            el('div', { className: 'adm-kpis' }, kpiCrm(pct(r.taxa_conversao), 'Taxa de conversão', `${r.vendas} venda(s) em ${r.total} oportunidade(s)`), kpiCrm(r.abertas, 'Em aberto'), kpiCrm(r.perdidas, 'Perdidas'), kpiCrm(reais(r.valor_ganho), 'Valor ganho'),
                kpiCrm(reais(r.ticket_medio), 'Ticket médio'), kpiCrm(r.dias_ate_fechar === null ? '—' : `${String(r.dias_ate_fechar).replace('.', ',')} dias`, 'Tempo até fechar')),
            el('p', {}, el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Baixar CSV', onclick: () => baixarCsv('crm-oportunidades.csv', ['Nº', 'Criada em', 'Cliente', 'Oportunidade', 'Etapa', 'Origem', 'Responsável', 'Valor (R$)', 'Fechada em'], r.linhas.map(l => [l[0], l[1], l[2], l[3], l[4], ORIGEM_NOME[l[5]], l[6], String(l[7]).replace('.', ','), l[8]])) }),
                ' ', el('button', { type: 'button', className: 'adm-btn', textContent: 'Imprimir', onclick: () => window.print() })),
            el('div', { className: 'adm-grade-cartoes' },
                cartaoGrafico('Funil de conversão', barrasH(r.etapas.map(e => ({ nome: `${e.rotulo} · ${pct(e.sobre_total)}`, valor: e.alcancaram })), v => String(v))),
                cartaoGrafico('Oportunidades criadas e vendas por mês', html(graficoLinhas('Oportunidades criadas e vendas por mês', r.meses, [{ nome: 'Criadas', valores: r.mensal.criadas }, { nome: 'Vendas', valores: r.mensal.vendas }]))),
                larga(cartaoGrafico('Conversão entre etapas', tabelaSimples([['Etapa', x => x.rotulo], ['Chegaram', x => x.alcancaram], ['% do total', x => pct(x.sobre_total)], ['% da etapa anterior', x => pct(x.sobre_anterior)]], r.etapas))),
                tabela('Por origem', r.por_origem), tabela('Por responsável', r.por_responsavel), tabela('Destinos com mais oportunidades', r.por_destino),
                larga(cartaoGrafico('Motivos de perda', r.motivos_perda.length ? barrasH(r.motivos_perda.map(m => ({ nome: m.nome, valor: m.quantidade })), v => `${v}`) : el('p', { textContent: 'Nenhuma oportunidade perdida no período.' })))));
    };
    f.addEventListener('submit', e => { e.preventDefault(); gerar().catch(err => { ctx.aviso.textContent = msgErro(err); }); });
    await gerar();
}

// ----- avaliações: moderação -----
const SIT_AV = { pendente: ['Aguardando moderação', 'aviso'], aprovada: ['Publicada', 'ok'], rejeitada: ['Rejeitada', 'perigo'] };
async function secaoAvaliacoes(alvo, p) {
    const lista = el('div'), topo = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    const filtro = el('select', { ariaLabel: 'Filtrar por situação' }, new Option('Todas', ''), new Option('Aguardando moderação', 'pendente'), new Option('Publicadas', 'aprovada'), new Option('Rejeitadas', 'rejeitada'));
    async function carregar() {
        const r = await api(`/painel/avaliacoes${filtro.value ? `?status=${filtro.value}` : ''}`), k = r.kpis;
        topo.replaceChildren(el('div', { className: 'adm-kpis' }, kpiCrm(k.pendentes, 'Aguardando moderação'), kpiCrm(k.aprovadas, 'Publicadas'), kpiCrm(k.rejeitadas, 'Rejeitadas'), kpiCrm(k.media ? String(k.media).replace('.', ',') : '—', 'Nota média publicada')));
        const decidir = (a, acao) => async () => {
            if (acao === 'aprovar') { try { await api(`/painel/avaliacoes/${a.id}/moderar`, { metodo: 'POST', corpo: { acao } }); await carregar(); } catch (e) { aviso.textContent = msgErro(e); } return; }
            abrirForm('Rejeitar avaliação', [{ n: 'motivo', rotulo: 'Motivo (o cliente vê)', tipo: 'area' }], {}, async v => { await api(`/painel/avaliacoes/${a.id}/moderar`, { metodo: 'POST', corpo: { acao, motivo: v.motivo } }); await carregar(); });
        };
        lista.replaceChildren(...(r.itens.length ? r.itens.map(a => el('article', { className: 'adm-cartao' },
            el('p', {}, el('strong', { textContent: `${a.autor} ` }), el('small', { textContent: `${a.email} · ${a.destino} · ${a.pacote} · ${dataBR(a.criado_em)} ` }), selo(...SIT_AV[a.status])),
            el('p', { className: 'estrelas-txt', textContent: `${'★'.repeat(a.nota)}${'☆'.repeat(5 - a.nota)}  ${a.nota}/5` }),
            el('p', {}, ...['hospedagem', 'atendimento', 'passeios'].filter(x => a[x]).map(x => el('span', { textContent: `${x}: ${a[x]}/5  ` }))),
            el('p', { textContent: a.comentario }),
            ...(a.fotos.length ? [el('div', { className: 'av-fotos' }, ...a.fotos.map(u => el('img', { src: u, alt: 'Foto enviada pelo cliente', loading: 'lazy' })))] : []),
            ...(a.motivo ? [el('p', {}, el('strong', { textContent: 'Motivo da rejeição: ' }), a.motivo)] : []),
            ...(p.editar ? [el('p', {}, ...(a.status !== 'aprovada' ? [el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Aprovar e publicar', onclick: decidir(a, 'aprovar') }), ' '] : []),
                ...(a.status !== 'rejeitada' ? [el('button', { type: 'button', className: 'adm-btn', textContent: a.status === 'aprovada' ? 'Despublicar' : 'Rejeitar', onclick: decidir(a, 'rejeitar') })] : []))] : []))) : [el('p', { textContent: 'Nenhuma avaliação neste filtro.' })]));
    }
    filtro.addEventListener('change', () => carregar().catch(e => { aviso.textContent = msgErro(e); }));
    alvo.replaceChildren(el('h2', { textContent: 'Avaliações' }), el('p', { textContent: 'Só viagens concluídas são avaliadas. Nada aparece nas páginas dos destinos antes da aprovação. Dados fictícios.' }), topo, el('div', { className: 'adm-barra-ferramentas' }, filtro), aviso, lista);
    await carregar();
}

// ----- programa de indicação -----
const SIT_IND = { cadastrada: ['Cadastrada', 'aviso'], convertida: ['Convertida', 'ok'], cancelada: ['Venda cancelada', 'perigo'], recusada: ['Recusada', 'perigo'] };
const SIT_BEN = { pendente: ['A aprovar', 'aviso'], liberado: ['Disponível', 'ok'], utilizado: ['Utilizado', ''], cancelado: ['Cancelado', 'perigo'], expirado: ['Expirado', 'perigo'] };
async function secaoIndicacoes(alvo, p) {
    const topo = el('div'), corpo = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    const filtro = el('select', { ariaLabel: 'Filtrar indicações' }, new Option('Todas as indicações', ''), ...Object.entries(SIT_IND).map(([v, [t]]) => new Option(t, v)));
    const campos = [{ n: 'ativo', rotulo: 'Programa ativo', tipo: 'check' }, { n: 'tipo', rotulo: 'Tipo do bônus do indicador', tipo: 'select', opcoes: [['fixo', 'Valor fixo (R$)'], ['percentual', 'Percentual da venda (%)']] },
        { n: 'valor_indicador', rotulo: 'Bônus do indicador (R$ ou %)', tipo: 'number', passo: '0.01' }, { n: 'teto', rotulo: 'Teto do bônus do indicador em R$ (opcional)', tipo: 'number', passo: '0.01' },
        { n: 'valor_indicado', rotulo: 'Bônus de boas-vindas do indicado (R$)', tipo: 'number', passo: '0.01' }, { n: 'minimo', rotulo: 'Venda mínima para valer (R$)', tipo: 'number', passo: '0.01' },
        { n: 'limite_por_indicador', rotulo: 'Máximo de indicações por cliente', tipo: 'number' }, { n: 'validade_dias', rotulo: 'Validade do benefício (dias)', tipo: 'number' },
        { n: 'aprovacao_manual', rotulo: 'Aprovar bônus manualmente antes de liberar', tipo: 'check' }];
    async function carregar() {
        const r = await api(`/painel/indicacoes${filtro.value ? `?status=${filtro.value}` : ''}`), k = r.kpis, g = r.regras;
        topo.replaceChildren(el('div', { className: 'adm-kpis' }, kpiCrm(k.indicacoes, 'Indicações'), kpiCrm(k.convertidas, 'Convertidas em venda', `${pct(k.taxa)} de conversão`), kpiCrm(reais(k.vendas), 'Vendas geradas'),
            kpiCrm(reais(k.a_aprovar), 'Bônus a aprovar'), kpiCrm(reais(k.liberado), 'Bônus disponíveis'), kpiCrm(reais(k.utilizado), 'Bônus utilizados')),
            el('section', { className: 'adm-cartao' }, el('h3', { textContent: 'Regras do programa' }),
                el('p', { textContent: `${g.ativo ? 'Ativo' : 'Pausado'} · indicador ganha ${g.tipo === 'percentual' ? `${pct(g.valor_indicador)} da venda${g.teto ? ` (teto ${reais(g.teto)})` : ''}` : reais(g.valor_indicador)} · indicado ganha ${reais(g.valor_indicado)} · venda mínima ${reais(g.minimo)} · até ${g.limite_por_indicador} indicações por cliente · validade ${g.validade_dias} dias · ${g.aprovacao_manual ? 'bônus aprovado manualmente' : 'bônus liberado automaticamente'}` }),
                ...(p.editar ? [el('button', { type: 'button', className: 'adm-btn pri', textContent: 'Editar regras', onclick: () => abrirForm('Regras do programa de indicação', campos, g, async v => { await api('/painel/indicacoes/regras', { metodo: 'PUT', corpo: v }); await carregar(); }) })] : [])));
        const mudar = (b, status) => async () => { try { await api(`/painel/indicacoes/beneficios/${b.id}`, { metodo: 'POST', corpo: { status } }); await carregar(); } catch (e) { aviso.textContent = msgErro(e); } };
        const acoes = b => el('span', {}, ...(p.editar ? [['pendente', 'liberado', 'Liberar'], ['liberado', 'utilizado', 'Marcar usado'], ['pendente', 'cancelado', 'Cancelar'], ['liberado', 'cancelado', 'Cancelar']].filter(([de]) => de === b.status).map(([, para, t]) => el('button', { type: 'button', className: 'adm-btn', textContent: t, onclick: mudar(b, para) })) : []));
        corpo.replaceChildren(
            cartaoGrafico('Quem mais indica', tabelaSimples([['Cliente', x => x.nome], ['Indicados', x => x.indicados], ['Convertidos', x => x.convertidas]], r.ranking, 'Sem indicações ainda.')),
            cartaoGrafico('Indicações', tabelaSimples([['Data', x => dataBR(x.data)], ['Indicador', x => x.indicador], ['Indicado', x => x.indicado], ['Código', x => x.codigo], ['Situação', x => selo(...SIT_IND[x.status])], ['Venda', x => x.venda ? reais(x.venda) : '—'], ['Observação', x => x.motivo || '']], r.indicacoes, 'Nenhuma indicação neste filtro.')),
            cartaoGrafico('Benefícios', tabelaSimples([['Cliente', x => x.cliente], ['Origem', x => x.papel === 'indicador' ? 'Indicador' : 'Indicado'], ['Valor', x => reais(x.valor)], ['Situação', x => selo(...SIT_BEN[x.status])], ['Validade', x => dataBR(x.validade)], ['', acoes]], r.beneficios, 'Nenhum benefício ainda.')));
    }
    filtro.addEventListener('change', () => carregar().catch(e => { aviso.textContent = msgErro(e); }));
    alvo.replaceChildren(el('h2', { textContent: 'Indicações' }), el('p', { textContent: 'Bônus só nascem quando o indicado paga uma reserva própria; cadastro sozinho não rende nada. Benefícios são registrados, sem desconto real. Dados fictícios.' }), topo, el('div', { className: 'adm-barra-ferramentas' }, filtro), aviso, corpo);
    await carregar();
}

const SECOES = { dashboard, clientes: secaoClientes, destinos: secaoDestinos, pacotes: secaoPacotes, servicos: secaoServicos, reservas: secaoReservas, orcamentos: secaoOrcamentos, financeiro: secaoFinanceiro,
    promocoes: secaoPromocoes, avaliacoes: secaoAvaliacoes, indicacoes: secaoIndicacoes, fornecedores: secaoFornecedores, atendimento: secaoAtendimento, crm: secaoCRM, relatorios: secaoRelatorios, usuarios: secaoUsuarios, configuracoes: secaoConfiguracoes };

// ---------- navegação e sessão ----------
let MENU = [], ordem = 0;
async function mostrar() {
    const [hid, ...resto] = location.hash.slice(1).split('/');
    const id = MENU.some(s => s.id === hid) ? hid : MENU[0].id, p = { ...MENU.find(s => s.id === id), resto: id === hid ? resto : [] }, minha = ++ordem;
    document.querySelectorAll('#adm-menu a').forEach(a => a.removeAttribute('aria-current'));
    document.querySelector(`#adm-menu a[data-id="${id}"]`)?.setAttribute('aria-current', 'page');
    $('#adm-titulo').textContent = p.rotulo; document.title = `${p.rotulo} | Painel Val Turismos`;
    const alvo = el('div', { className: 'adm-secao' });
    $('#adm-conteudo').replaceChildren(alvo);
    try { await SECOES[id](alvo, p); } catch (e) { if (minha === ordem) alvo.replaceChildren(el('p', { role: 'alert', textContent: msgErro(e) })); }
}
window.addEventListener('hashchange', () => { if (MENU.length) mostrar(); });

async function iniciar() {
    let m;
    try { m = await api('/painel/menu'); } catch (e) {
        $('#adm-app').hidden = true; $('#adm-entrada').hidden = false;
        $('#adm-aviso').textContent = e.codigo === 'nao_autenticado' ? 'Entre com uma conta da equipe.' : e.codigo === 'sem_permissao' ? 'Esta conta é de cliente. O painel é só da equipe (a sua área está em "Área do cliente").' : e.mensagem;
        return;
    }
    MENU = m.secoes;
    $('#adm-entrada').hidden = true; $('#adm-app').hidden = false;
    $('#adm-nome').textContent = m.usuario.nome; $('#adm-papel').textContent = m.usuario.papel === 'admin' ? '(administrador)' : '(atendente)';
    $('#adm-menu').replaceChildren(el('ul', {}, ...MENU.map(s => { const a = el('a', { href: `#${s.id}`, textContent: s.rotulo }); a.dataset.id = s.id; return el('li', {}, a); })));
    await mostrar();
}
$('#form-entrar').addEventListener('submit', async e => {
    e.preventDefault();
    try { await api('/auth/login', { metodo: 'POST', corpo: Object.fromEntries(new FormData(e.target)) }); e.target.senha.value = ''; await iniciar(); } catch (err) { resumo(e.target).textContent = msgErro(err); }
});
$('#sair').addEventListener('click', async () => { await api('/auth/logout', { metodo: 'POST' }); MENU = []; location.hash = ''; await iniciar(); });
iniciar();
