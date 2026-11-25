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
            { n: 'categorias', rotulo: 'Categorias', tipo: 'multi', opcoes: [['praias', 'Praias'], ['serras', 'Serras'], ['natureza', 'Natureza'], ['aventura', 'Aventura'], ['cultural', 'Cultural'], ['romantico', 'Românticas'], ['familia', 'Em família']] },
            { n: 'pontos', rotulo: 'Pontos turísticos (um por linha)', tipo: 'area' }, { n: 'atracoes', rotulo: 'Principais atrações (uma por linha)', tipo: 'area' }, { n: 'passeios', rotulo: 'Sugestões de passeios (um por linha)', tipo: 'area' },
            { n: 'latitude', rotulo: 'Latitude', tipo: 'number', passo: 'any' }, { n: 'longitude', rotulo: 'Longitude', tipo: 'number', passo: 'any' }, { n: 'fotos', rotulo: 'Quantidade de fotos', tipo: 'number', padrao: 0 },
            { n: 'publicado', rotulo: 'Publicado no site', tipo: 'check' }],
        ajustar: c => { if (c.pais.trim() === 'Brasil') delete c.estado; else delete c.uf; return c; },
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

function secaoServicos(alvo, p) {
    const abas = { voos: 'Passagens aéreas', hoteis: 'Hospedagens', veiculos: 'Aluguel de veículos', documentos: 'Documentos dos clientes' };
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
        titulo: 'Reservas', texto: 'Acompanhe e altere o andamento das reservas. Cancelar devolve as vagas e estorna pagamentos aprovados.', filtros: [filtro],
        lista: () => api(`/reservas${filtro.value ? `?status=${filtro.value}` : ''}`), nome: x => `Reserva #${x.id}`, podeEditar: p.editar, podeExcluir: p.editar && !p.so_admin.includes('excluir'),
        colunas: [['Nº', x => x.id], ['Data', x => dataBR(x.criado_em)], ['Cliente', x => x.cliente], ['Pacotes', x => lista(x.itens.map(i => i.nome))], ['Pessoas', x => x.pessoas], ['Total', x => reais(x.valor_total)], ['Status', x => selo(...ESTADOS_RES[x.status])]],
        campos: [{ n: 'cliente_id', rotulo: 'Cliente', tipo: 'select', opcoes: async () => (await api('/painel/clientes')).map(c => [c.id, c.nome]) }, { n: 'pacote', rotulo: 'Pacote', tipo: 'select', opcoes: opcoesPacote },
            { n: 'pessoas', rotulo: 'Pessoas (1 a 10)', tipo: 'number', padrao: 2 }, { n: 'data_desejada', rotulo: 'Data da viagem (com 7 dias ou mais de antecedência)', tipo: 'date' }],
        novo: p.so_admin.includes('criar') ? null : { rotulo: 'Nova reserva', salvar: c => api('/painel/reservas', { metodo: 'POST', corpo: { cliente_id: Number(c.cliente_id), pessoas: c.pessoas, itens: [{ pacote: c.pacote, data_desejada: c.data_desejada }] } }) },
        excluir: x => api(`/painel/reservas/${x.id}`, { metodo: 'DELETE' }),
        extras: (x, tentar, botao) => [...(x.status === 'pendente' ? [botao('Confirmar', () => tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'confirmada' } })))] : []),
            ...(x.status === 'confirmada' ? [botao('Concluir', () => tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'concluida' } })))] : []),
            ...(['pendente', 'confirmada'].includes(x.status) ? [botao('Cancelar', () => { if (confirm(`Cancelar a reserva #${x.id}?`)) tentar(() => api(`/reservas/${x.id}/status`, { metodo: 'PATCH', corpo: { status: 'cancelada' } })); })] : [])] });
    filtro.addEventListener('change', () => cfg.recarregar());
}

const ESTADOS_ORC = { novo: 'Novo', em_contato: 'Em contato', orcado: 'Orçado', fechado: 'Fechado', perdido: 'Perdido' };
function secaoOrcamentos(alvo, p) {
    const filtro = el('select', { ariaLabel: 'Filtrar por status' }, new Option('Todos os status', ''), ...Object.entries(ESTADOS_ORC).map(([k, v]) => new Option(v, k)));
    const cfg = crud(alvo, {
        titulo: 'Orçamentos', texto: 'Pedidos de hospedagem e roteiro. Registre a resposta e o valor estimado; o cliente acompanha pelo site.', filtros: [filtro],
        lista: () => api(`/orcamentos${filtro.value ? `?status=${filtro.value}` : ''}`), nome: x => `Pedido #${x.id}`, podeEditar: p.editar, podeExcluir: p.editar && !p.so_admin.includes('excluir'),
        colunas: [['Nº', x => x.id], ['Data', x => dataBR(x.criado_em)], ['Nome', x => x.nome], ['Telefone', x => x.telefone], ['Serviço', x => x.servico], ['Destino', x => x.destino || ''], ['Valor', x => x.valor_estimado ? reais(x.valor_estimado) : ''],
            ['Status', x => selo(ESTADOS_ORC[x.status], x.status === 'fechado' ? 'ok' : x.status === 'perdido' ? 'perigo' : 'aviso')]],
        camposNovo: [{ n: 'servico', rotulo: 'Serviço', tipo: 'select', opcoes: [['roteiro', 'Roteiro personalizado'], ['hospedagem', 'Hospedagem']] }, { n: 'nome', rotulo: 'Nome do cliente' }, { n: 'telefone', rotulo: 'Telefone com DDD', tipo: 'tel' },
            { n: 'pessoas', rotulo: 'Pessoas', tipo: 'number', padrao: 2 }, { n: 'destino', rotulo: 'Destino', tipo: 'select', opcoes: async () => [['', 'Sem destino definido'], ...await opcoesDestino()] }, { n: 'data_desejada', rotulo: 'Data desejada', tipo: 'date' }, { n: 'mensagem', rotulo: 'Mensagem', tipo: 'area' }],
        camposEditar: [{ n: 'status', rotulo: 'Status', tipo: 'select', opcoes: Object.entries(ESTADOS_ORC) }, { n: 'valor_estimado', rotulo: 'Valor estimado (R$)', tipo: 'number', passo: '0.01', vazio_null: true }, { n: 'resposta', rotulo: 'Resposta para o cliente', tipo: 'area' }],
        ajustar: (c, x) => { if (!x) { for (const k of ['destino', 'data_desejada', 'mensagem']) if (c[k] === '') delete c[k]; } return c; },
        novo: { rotulo: 'Novo pedido', salvar: c => api('/painel/orcamentos', { metodo: 'POST', corpo: c }) },
        editar: (x, c) => api(`/orcamentos/${x.id}`, { metodo: 'PATCH', corpo: c }), excluir: x => api(`/painel/orcamentos/${x.id}`, { metodo: 'DELETE' }) });
    filtro.addEventListener('change', () => cfg.recarregar());
}

const ESTADOS_PAG = { aprovado: ['Aprovado', 'ok'], pendente: ['Pendente', 'aviso'], recusado: ['Recusado', 'perigo'], estornado: ['Estornado', 'perigo'] };
async function secaoFinanceiro(alvo, p) {
    const f = el('form', { className: 'adm-barra-ferramentas', role: 'search' });
    f.innerHTML = `<label>Status <select name="status"><option value="">Todos</option><option value="aprovado">Aprovado</option><option value="pendente">Pendente</option><option value="recusado">Recusado</option><option value="estornado">Estornado</option></select></label>
        <label>Forma <select name="metodo"><option value="">Todas</option><option value="pix">Pix</option><option value="cartao">Cartão</option><option value="boleto">Boleto</option></select></label>
        <label>De <input type="date" name="de"></label><label>Até <input type="date" name="ate"></label>`;
    const quadro = el('div'), aviso = el('p', { role: 'status', className: 'adm-aviso' });
    alvo.replaceChildren(el('h2', { textContent: 'Financeiro' }), f, aviso, quadro);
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

function secaoPromocoes(alvo, p) {
    crud(alvo, { titulo: 'Promoções', texto: 'Campanhas e cupons demonstrativos com período de validade. Elas ficam registradas aqui; o preço das reservas não usa o cupom.',
        ...crudGenerico('promocoes', { novo: 'Nova promoção', nome: x => x.titulo, extras: alternar('promocoes') }), podeEditar: p.editar, podeExcluir: p.editar,
        colunas: [['Promoção', x => x.titulo], ['Cupom', x => x.codigo], ['Desconto', x => `${x.desconto}%`], ['Validade', x => `${dataBR(x.inicio)} a ${dataBR(x.fim)}`], ['Pacote', x => x.pacote || 'Todos'], ['Situação', x => x.vigente ? selo('Vigente', 'ok') : selo(x.ativo ? 'Fora do período' : 'Inativa', 'aviso')]],
        campos: [{ n: 'titulo', rotulo: 'Título' }, { n: 'codigo', rotulo: 'Código do cupom (letras e números)' }, { n: 'desconto', rotulo: 'Desconto (%, de 1 a 50)', tipo: 'number' }, { n: 'inicio', rotulo: 'Início', tipo: 'date' }, { n: 'fim', rotulo: 'Fim', tipo: 'date' },
            { n: 'pacote_slug', rotulo: 'Pacote', tipo: 'select', opcoes: async () => [['', 'Todos os pacotes'], ...await opcoesPacote()], vazio_null: true }, { n: 'descricao', rotulo: 'Descrição', tipo: 'area' }, ATIVO] });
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
            const csv = () => { const linha = a => a.map(c => `"${String(c ?? '').replace(/"/g, '""')}"`).join(';'); const url = URL.createObjectURL(new Blob(['﻿' + [r.colunas, ...r.linhas].map(linha).join('\r\n')], { type: 'text/csv;charset=utf-8' }));
                const a = el('a', { href: url, download: `relatorio-${f.tipo.value}.csv` }); document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url); };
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

const SECOES = { dashboard, clientes: secaoClientes, destinos: secaoDestinos, pacotes: secaoPacotes, servicos: secaoServicos, reservas: secaoReservas, orcamentos: secaoOrcamentos, financeiro: secaoFinanceiro,
    promocoes: secaoPromocoes, fornecedores: secaoFornecedores, atendimento: secaoAtendimento, relatorios: secaoRelatorios, usuarios: secaoUsuarios, configuracoes: secaoConfiguracoes };

// ---------- navegação e sessão ----------
let MENU = [], ordem = 0;
async function mostrar() {
    const id = MENU.some(s => s.id === location.hash.slice(1)) ? location.hash.slice(1) : MENU[0].id, p = MENU.find(s => s.id === id), minha = ++ordem;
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
