// Página "Minha conta": entrar, criar conta, ver, pagar (simulado) e cancelar reservas. Fala com a API em /api.
const $ = s => document.querySelector(s);
const aviso = $('#conta-aviso');
const reais = c => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const dataBR = iso => new Date(`${iso}T12:00`).toLocaleDateString('pt-BR');

// Tema claro/escuro (o tema inicial já foi aplicado no <head>).
const raiz = document.documentElement;
const botaoTema = $('.theme-toggle');
botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});

async function api(caminho, opcoes = {}) {
    let r;
    try {
        r = await fetch(`/api${caminho}`, { method: opcoes.metodo || 'GET', headers: { 'Content-Type': 'application/json' },
            body: opcoes.corpo ? JSON.stringify(opcoes.corpo) : opcoes.metodo ? '{}' : undefined });
    } catch (e) {
        throw { mensagem: 'Não consegui falar com o servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' };
    }
    const dados = await r.json().catch(() => ({}));
    if (!r.ok) throw dados.erro || { mensagem: 'Erro inesperado.' };
    return dados;
}

const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.values(e.campos).join(' ') : e.mensagem;

// ---- entrada ----
document.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('[data-aba]').forEach(o => o.setAttribute('aria-pressed', o === b));
    $('#form-entrar').hidden = b.dataset.aba !== 'entrar';
    $('#form-criar').hidden = b.dataset.aba !== 'criar';
}));

function dadosDe(form) { return Object.fromEntries(new FormData(form)); }
const resumo = form => form.querySelector('.reserva-resumo');

$('#form-entrar').addEventListener('submit', async e => {
    e.preventDefault();
    try { await api('/auth/login', { metodo: 'POST', corpo: dadosDe(e.target) }); await iniciar(); }
    catch (err) { resumo(e.target).textContent = msgErro(err); }
});

$('#form-criar').addEventListener('submit', async e => {
    e.preventDefault();
    const dados = dadosDe(e.target);
    try {
        await api('/auth/cadastro', { metodo: 'POST', corpo: dados });
        await api('/auth/login', { metodo: 'POST', corpo: { email: dados.email, senha: dados.senha } });
        await iniciar();
    } catch (err) { resumo(e.target).textContent = msgErro(err); }
});

$('#sair').addEventListener('click', async () => { await api('/auth/logout', { metodo: 'POST' }); await iniciar(); });

// ---- reservas ----
const ESTADOS = { pendente: 'Aguardando pagamento', confirmada: 'Confirmada', cancelada: 'Cancelada', concluida: 'Concluída' };

function cartaoReserva(r, equipe) {
    const caixa = document.createElement('article');
    caixa.className = 'conta-reserva';
    const titulo = document.createElement('p');
    const estado = Object.assign(document.createElement('span'), { className: `estado ${r.status}`, textContent: ESTADOS[r.status] });
    titulo.append(Object.assign(document.createElement('strong'), { textContent: `Reserva #${r.id} ` }), estado);
    caixa.append(titulo);
    if (equipe) caixa.append(Object.assign(document.createElement('p'), { textContent: `Cliente: ${r.cliente}` }));
    r.itens.forEach(i => caixa.append(Object.assign(document.createElement('p'), {
        textContent: `${i.nome} (${i.destino}): ${i.saida_data ? 'saída ' + dataBR(i.saida_data) : i.data_desejada ? 'data desejada ' + dataBR(i.data_desejada) : 'datas a combinar'}`
    })));
    caixa.append(Object.assign(document.createElement('p'), {
        textContent: `${r.pessoas} ${r.pessoas === 1 ? 'pessoa' : 'pessoas'}${r.desconto_percentual ? `, ${r.desconto_percentual}% de desconto (${r.plano})` : ''}. Total: ${reais(r.valor_total_centavos)}`
    }));
    const acoes = document.createElement('div');
    acoes.className = 'conta-acoes';
    if (r.status === 'pendente' && !equipe) acoes.append(formPagamento(r));
    if (['pendente', 'confirmada'].includes(r.status)) {
        const cancelar = Object.assign(document.createElement('button'), { type: 'button', className: 'btn btn-sec', textContent: 'Cancelar' });
        cancelar.addEventListener('click', () => acao(() => api(`/reservas/${r.id}/cancelar`, { metodo: 'POST' })));
        acoes.append(cancelar);
    }
    if (equipe && r.status === 'pendente') acoes.append(botaoStatus(r, 'confirmada', 'Confirmar'));
    if (equipe && r.status === 'confirmada') acoes.append(botaoStatus(r, 'concluida', 'Concluir'));
    caixa.append(acoes);
    return caixa;
}

function botaoStatus(r, status, rotulo) {
    const b = Object.assign(document.createElement('button'), { type: 'button', className: 'btn', textContent: rotulo });
    b.addEventListener('click', () => acao(() => api(`/reservas/${r.id}/status`, { metodo: 'PATCH', corpo: { status } })));
    return b;
}

function formPagamento(r) {
    const d = document.createElement('details');
    d.append(Object.assign(document.createElement('summary'), { textContent: 'Pagar (simulado)' }));
    const f = document.createElement('form');
    f.className = 'reserva';
    f.noValidate = true;
    f.innerHTML = `
        <label class="campo">Forma de pagamento
            <select name="metodo"><option value="pix">Pix</option><option value="cartao">Cartão</option><option value="boleto">Boleto</option></select></label>
        <div class="cartao" hidden>
            <label class="campo">Número <input name="numero" inputmode="numeric" autocomplete="off" placeholder="4242 4242 4242 4242"></label>
            <label class="campo">Validade <input name="validade" placeholder="MM/AA" autocomplete="off"></label>
            <label class="campo">CVV <input name="cvv" inputmode="numeric" autocomplete="off"></label>
            <label class="campo">Nome no cartão <input name="nome" autocomplete="off"></label>
        </div>
        <button type="submit" class="btn">Pagar</button>
        <p class="reserva-resumo" role="alert"></p>`;
    f.metodo.addEventListener('change', () => { f.querySelector('.cartao').hidden = f.metodo.value !== 'cartao'; });
    f.addEventListener('submit', async e => {
        e.preventDefault();
        const corpo = { metodo: f.metodo.value };
        if (corpo.metodo === 'cartao') corpo.cartao = { numero: f.numero.value, validade: f.validade.value, cvv: f.cvv.value, nome: f.nome.value };
        try {
            const p = await api(`/reservas/${r.id}/pagamentos`, { metodo: 'POST', corpo });
            f.querySelector('.cartao').querySelectorAll('input').forEach(i => { i.value = ''; }); // não deixa dados do cartão na tela
            if (p.status === 'recusado') { resumo(f).textContent = 'Pagamento recusado (simulação). Tente outra forma de pagamento.'; return; }
            await listar();
            aviso.textContent = p.status === 'pendente' ? 'Boleto gerado (simulação). A equipe confirma a compensação.' : 'Pagamento aprovado (simulação). Reserva confirmada!';
        } catch (err) { resumo(f).textContent = msgErro(err); }
    });
    d.append(f);
    return d;
}

async function acao(fn) {
    try { await fn(); await listar(); if (usuario.papel !== 'cliente') await Promise.all([listarOrcamentos(), resumoOrcamentos()]); } catch (err) { aviso.textContent = msgErro(err); }
}

async function listar() {
    const reservas = await api('/reservas');
    const lista = $('#lista-reservas');
    lista.replaceChildren(...(reservas.length ? reservas.map(r => cartaoReserva(r, usuario.papel !== 'cliente'))
        : [Object.assign(document.createElement('p'), { textContent: 'Você ainda não tem reservas. Escolha um pacote no site e clique em "Quero este pacote".' })]));
}

const SERVICOS = { hospedagem: 'Hospedagem', roteiro: 'Roteiro personalizado' };
const STATUS_ORC = { novo: 'Novo', em_contato: 'Em contato', orcado: 'Orçado', fechado: 'Fechado', perdido: 'Perdido' };
const DETALHES = { standard: 'quarto standard', superior: 'quarto superior', familia: 'quarto família', casal: 'casal', grupo: 'grupo', sozinho: 'viajando sozinho(a)',
    tranquilo: 'ritmo tranquilo', moderado: 'ritmo moderado', intenso: 'ritmo intenso' };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };

async function resumoOrcamentos() {
    const r = await api('/orcamentos/resumo');
    const max = Math.max(1, ...r.por_dia.map(d => d.n));
    const kpi = (valor, rotulo) => el('div', { className: 'kpi' }, el('strong', { textContent: valor }), el('span', { textContent: rotulo }));
    const barras = el('div', { className: 'orc-barras', role: 'img', ariaLabel: 'Pedidos por dia nos últimos 14 dias: ' + (r.por_dia.map(d => `${dataBR(d.dia)} ${d.n}`).join(', ') || 'nenhum') });
    barras.append(...r.por_dia.map(d => el('span', { title: `${dataBR(d.dia)}: ${d.n}`, style: `height:${Math.round(100 * d.n / max)}%` })));
    $('#resumo-orcamentos').replaceChildren(kpi(r.total, 'pedidos'), kpi(r.por_status.novo, 'novos'), kpi(r.por_status.fechado, 'fechados'),
        kpi(`${String(r.taxa_fechamento).replace('.', ',')}%`, 'fechados ÷ total'),
        kpi(`${r.por_servico.hospedagem || 0} / ${r.por_servico.roteiro || 0}`, 'hospedagem / roteiro'),
        el('div', { className: 'kpi' }, barras, el('span', { textContent: 'últimos 14 dias' })));
}

function cartaoOrcamento(o) {
    const caixa = el('article', { className: 'conta-reserva' });
    const detalhes = [o.noites && `${o.noites} noites`, DETALHES[o.quarto], DETALHES[o.viajantes], DETALHES[o.ritmo]].filter(Boolean);
    const linhas = [`${o.nome}, WhatsApp ${o.telefone}`,
        `${o.destino || 'Destino em aberto'}, ${o.pessoas} ${o.pessoas === 1 ? 'pessoa' : 'pessoas'}${o.data_desejada ? ', por volta de ' + dataBR(o.data_desejada) : ''}${detalhes.length ? ' · ' + detalhes.join(', ') : ''}`];
    if (o.mensagem) linhas.push(`"${o.mensagem}"`);
    caixa.append(el('p', {}, el('strong', { textContent: `Pedido #${o.id}: ${SERVICOS[o.servico]} ` }),
        el('span', { className: `estado ${o.status === 'novo' ? 'pendente' : ''}`, textContent: STATUS_ORC[o.status] })),
        ...linhas.map(l => el('p', { textContent: l })));

    const f = el('form', { className: 'orc-edicao' });
    const status = el('select', { name: 'status' }, ...Object.entries(STATUS_ORC).map(([v, t]) => new Option(t, v, false, v === o.status)));
    const valor = el('input', { type: 'number', name: 'valor_estimado', min: '0.01', max: '1000000', step: '0.01', value: o.valor_estimado ?? '' });
    const resposta = el('textarea', { name: 'resposta', rows: 2, maxLength: 500, value: o.resposta || '' });
    const msg = el('p', { className: 'reserva-resumo', role: 'status' });
    f.append(el('label', {}, 'Status ', status), el('label', {}, 'Valor estimado (R$) ', valor),
        el('label', { className: 'larga' }, 'Resposta ao cliente (ele vê ao acompanhar o pedido) ', resposta),
        el('button', { type: 'submit', className: 'btn', textContent: 'Salvar' }), msg);
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try {
            await api(`/orcamentos/${o.id}`, { metodo: 'PATCH', corpo: { status: status.value, resposta: resposta.value, valor_estimado: valor.value === '' ? null : Number(valor.value) } });
            await Promise.all([listarOrcamentos(), resumoOrcamentos()]);
        } catch (err) { msg.textContent = msgErro(err); }
    });
    caixa.append(f);

    if (o.reserva_id) caixa.append(el('p', { textContent: `Virou a reserva #${o.reserva_id}.` }));
    else if (o.destino) {  // gerar reserva: o pedido não tem conta, então a equipe informa o e-mail do cliente cadastrado
        const g = el('form', { className: 'orc-edicao' });
        const email = el('input', { type: 'email', name: 'cliente_email', required: true, placeholder: 'cliente@exemplo.com', autocomplete: 'off' });
        const m2 = el('p', { className: 'reserva-resumo', role: 'status' });
        const dia = el('input', { type: 'date', name: 'data_desejada', value: o.data_desejada || '', min: new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10) });
        g.append(el('label', { className: 'larga' }, 'Gerar reserva para o cliente (e-mail cadastrado) ', email), el('label', {}, 'Data da viagem (mín. 7 dias à frente) ', dia), el('button', { type: 'submit', className: 'btn', textContent: 'Gerar reserva' }), m2);
        g.addEventListener('submit', async e => {
            e.preventDefault();
            try { await api(`/orcamentos/${o.id}/reserva`, { metodo: 'POST', corpo: { cliente_email: email.value, ...(dia.value ? { data_desejada: dia.value } : {}) } }); await listar(); await Promise.all([listarOrcamentos(), resumoOrcamentos()]); }
            catch (err) { m2.textContent = msgErro(err); }
        });
        caixa.append(g);
    }
    return caixa;
}

async function listarOrcamentos() {
    const p = new URLSearchParams([...new FormData($('#filtros-orc'))].filter(([, v]) => v));
    const lista = await api('/orcamentos' + (p.size ? `?${p}` : ''));
    $('#lista-orcamentos').replaceChildren(...(lista.length ? lista.map(cartaoOrcamento) : [el('p', { textContent: 'Nenhum pedido encontrado.' })]));
}

let atrasoBusca;
$('#filtros-orc').addEventListener('input', () => { clearTimeout(atrasoBusca); atrasoBusca = setTimeout(() => listarOrcamentos().catch(err => { aviso.textContent = msgErro(err); }), 250); });
$('#filtros-orc').addEventListener('submit', e => e.preventDefault());

// ---- destinos (só admin): cadastrar, editar, publicar e excluir ----
const msgCampos = e => e.campos && Object.keys(e.campos).length ? Object.entries(e.campos).map(([k, v]) => `${k}: ${v}`).join(' | ') : e.mensagem;
const fd = $('#form-destino'), dlg = $('#dlg-destino');
let editando = null; // endereço (slug) do destino em edição; null = novo

const alternarPais = () => {
    const br = fd.pais.value.trim() === 'Brasil';
    fd.querySelector('[data-so=br]').hidden = !br;
    fd.querySelector('[data-so=fora]').hidden = br;
};
fd.pais.addEventListener('input', alternarPais);

function abrirDestino(d) {
    editando = d ? d.slug : null;
    fd.reset();
    $('#dlg-destino-titulo').textContent = d ? `Editar: ${d.nome}` : 'Novo destino';
    if (d) {
        for (const k of ['nome', 'pais', 'estado', 'cidade', 'descricao', 'melhor_epoca', 'latitude', 'longitude', 'fotos']) fd[k].value = d[k];
        if (d.uf) fd.uf.value = d.uf;
        for (const k of ['pontos', 'atracoes', 'passeios']) fd[k].value = d[k].join('\n');
        fd.querySelectorAll('[name=categorias]').forEach(c => { c.checked = d.categorias.includes(c.value); });
        fd.publicado.checked = d.publicado;
    }
    resumo(fd).textContent = '';
    alternarPais();
    dlg.showModal();
}

fd.addEventListener('submit', async e => {
    e.preventDefault();
    const corpo = { nome: fd.nome.value, pais: fd.pais.value.trim(), cidade: fd.cidade.value, descricao: fd.descricao.value, melhor_epoca: fd.melhor_epoca.value,
        categorias: [...fd.querySelectorAll('[name=categorias]:checked')].map(c => c.value), pontos: fd.pontos.value, atracoes: fd.atracoes.value, passeios: fd.passeios.value,
        latitude: fd.latitude.value === '' ? null : Number(fd.latitude.value), longitude: fd.longitude.value === '' ? null : Number(fd.longitude.value),
        fotos: Number(fd.fotos.value), publicado: fd.publicado.checked };
    if (corpo.pais === 'Brasil') corpo.uf = fd.uf.value; else corpo.estado = fd.estado.value;
    try {
        await api(editando ? `/admin/destinos/${editando}` : '/admin/destinos', { metodo: editando ? 'PATCH' : 'POST', corpo });
        dlg.close();
        await listarDestinosAdm();
    } catch (err) { resumo(fd).textContent = msgCampos(err); }
});
$('#cancelar-destino').addEventListener('click', () => dlg.close());
$('#novo-destino').addEventListener('click', () => abrirDestino(null));

function cartaoDestino(d) {
    const caixa = el('article', { className: 'conta-reserva' });
    const estado = el('span', { className: `estado ${d.publicado ? '' : 'pendente'}`, textContent: d.publicado ? 'Publicado' : 'Rascunho' });
    caixa.append(el('p', {}, el('strong', { textContent: `${d.nome} ` }), estado), el('p', { textContent: `${[d.cidade, d.estado, d.pais].filter(Boolean).join(', ')} · ${d.n_pacotes} pacote(s)` }));
    const acoes = el('div', { className: 'orc-edicao' });
    const botao = (texto, fn, classe = 'btn-borda') => el('button', { type: 'button', className: classe, textContent: texto, onclick: fn });
    const tentar = async fn => { try { await fn(); await listarDestinosAdm(); } catch (err) { $('#destinos-aviso').textContent = msgCampos(err); } };
    acoes.append(
        el('a', { className: 'btn-borda', href: `./destino.html?slug=${d.slug}`, textContent: 'Ver página' }),
        botao('Editar', () => abrirDestino(d)),
        botao(d.publicado ? 'Despublicar' : 'Publicar', () => tentar(() => api(`/admin/destinos/${d.slug}`, { metodo: 'PATCH', corpo: { publicado: !d.publicado } }))),
        botao('Excluir', () => { if (confirm(`Excluir o destino "${d.nome}"? Isso não pode ser desfeito.`)) tentar(() => api(`/admin/destinos/${d.slug}`, { metodo: 'DELETE' })); }));
    caixa.append(acoes);
    return caixa;
}

async function listarDestinosAdm() {
    $('#destinos-aviso').textContent = '';
    const lista = await api('/admin/destinos');
    $('#lista-destinos-adm').replaceChildren(...lista.map(cartaoDestino));
}

let usuario = null;
async function iniciar() {
    try { usuario = await api('/auth/eu'); } catch (e) {
        usuario = null;
        $('#conta-area').hidden = true;
        if (e.codigo === 'nao_autenticado') { $('#conta-entrada').hidden = false; aviso.textContent = 'Entre ou crie sua conta para ver suas reservas.'; }
        else { $('#conta-entrada').hidden = true; aviso.textContent = e.mensagem; }
        return;
    }
    $('#conta-entrada').hidden = true;
    $('#conta-area').hidden = false;
    aviso.textContent = '';
    $('#conta-nome').textContent = usuario.nome;
    $('#conta-papel').textContent = usuario.papel === 'cliente' ? '' : `(${usuario.papel})`;
    $('#titulo-reservas').textContent = usuario.papel === 'cliente' ? 'Minhas reservas' : 'Todas as reservas';
    await listar();
    $('#orcamentos-area').hidden = usuario.papel === 'cliente';
    if (usuario.papel !== 'cliente') await Promise.all([listarOrcamentos(), resumoOrcamentos()]);
    $('#destinos-area').hidden = usuario.papel !== 'admin';
    if (usuario.papel === 'admin') await listarDestinosAdm();
}

iniciar();
