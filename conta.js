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
    try { await fn(); await listar(); if (usuario.papel !== 'cliente') await listarOrcamentos(); } catch (err) { aviso.textContent = msgErro(err); }
}

async function listar() {
    const reservas = await api('/reservas');
    const lista = $('#lista-reservas');
    lista.replaceChildren(...(reservas.length ? reservas.map(r => cartaoReserva(r, usuario.papel !== 'cliente'))
        : [Object.assign(document.createElement('p'), { textContent: 'Você ainda não tem reservas. Escolha um pacote no site e clique em "Quero este pacote".' })]));
}

const SERVICOS = { hospedagem: 'Hospedagem', roteiro: 'Roteiro personalizado' };

async function listarOrcamentos() {
    const lista = await api('/orcamentos');
    $('#lista-orcamentos').replaceChildren(...(lista.length ? lista.map(o => {
        const caixa = document.createElement('article');
        caixa.className = 'conta-reserva';
        const t = document.createElement('p');
        t.append(Object.assign(document.createElement('strong'), { textContent: `Pedido #${o.id}: ${SERVICOS[o.servico]} ` }),
            Object.assign(document.createElement('span'), { className: `estado ${o.status === 'novo' ? 'pendente' : ''}`, textContent: o.status === 'novo' ? 'Novo' : 'Atendido' }));
        const linhas = [`${o.nome}, WhatsApp ${o.telefone}`, `${o.destino || 'Destino em aberto'}, ${o.pessoas} ${o.pessoas === 1 ? 'pessoa' : 'pessoas'}${o.data_desejada ? ', por volta de ' + dataBR(o.data_desejada) : ''}`];
        if (o.mensagem) linhas.push(`"${o.mensagem}"`);
        caixa.append(t, ...linhas.map(l => Object.assign(document.createElement('p'), { textContent: l })));
        if (o.status === 'novo') {
            const b = Object.assign(document.createElement('button'), { type: 'button', className: 'btn', textContent: 'Marcar como atendido' });
            b.addEventListener('click', () => acao(() => api(`/orcamentos/${o.id}/atendido`, { metodo: 'PATCH' })));
            caixa.append(b);
        }
        return caixa;
    }) : [Object.assign(document.createElement('p'), { textContent: 'Nenhum pedido de orçamento ainda.' })]));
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
    if (usuario.papel !== 'cliente') await listarOrcamentos();
}

iniciar();
