// Área do cliente: entrar, criar conta, recuperar senha e painel com os registros do próprio cliente. Fala com /api.
const $ = s => document.querySelector(s);
const aviso = $('#cli-aviso');
const reais = c => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const dataBR = iso => iso ? new Date(`${iso.slice(0, 10)}T12:00`).toLocaleDateString('pt-BR') : '';
const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.values(e.campos).join(' ') : e.mensagem;
const dadosDe = f => Object.fromEntries(new FormData(f));
const resumo = f => f.querySelector('.reserva-resumo');

const raiz = document.documentElement;
const botaoTema = $('.theme-toggle');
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

// ---- entrada ----
document.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('[data-aba]').forEach(o => o.setAttribute('aria-pressed', o === b));
    $('#form-entrar').hidden = b.dataset.aba !== 'entrar';
    $('#form-criar').hidden = b.dataset.aba !== 'criar';
    $('#bloco-recuperar').hidden = b.dataset.aba !== 'recuperar';
}));

const enviar = (form, fn) => form.addEventListener('submit', async e => {
    e.preventDefault();
    try { await fn(dadosDe(form)); } catch (err) { resumo(form).textContent = msgErro(err); }
});
enviar($('#form-entrar'), async d => { await api('/auth/login', { metodo: 'POST', corpo: d }); await iniciar(); });
enviar($('#form-criar'), async d => {
    await api('/auth/cadastro', { metodo: 'POST', corpo: d });
    await api('/auth/login', { metodo: 'POST', corpo: { email: d.email, senha: d.senha } });
    await iniciar();
});
enviar($('#form-recuperar'), async d => {
    const r = await api('/auth/recuperar', { metodo: 'POST', corpo: d });
    $('#form-redefinir').hidden = false;
    $('#msg-codigo').textContent = r.mensagem + (r.codigo_demonstrativo ? ` ${r.aviso_demo} Código: ${r.codigo_demonstrativo}` : '');
    resumo($('#form-recuperar')).textContent = '';
});
enviar($('#form-redefinir'), async d => {
    await api('/auth/redefinir', { metodo: 'POST', corpo: { ...d, email: $('#form-recuperar').email.value } });
    $('#form-redefinir').reset(); $('#form-redefinir').hidden = true;
    document.querySelector('[data-aba="entrar"]').click();
    resumo($('#form-entrar')).textContent = 'Senha redefinida. Entre com a nova senha.';
});
$('#sair').addEventListener('click', async () => { await api('/auth/logout', { metodo: 'POST' }); location.hash = ''; await iniciar(); });

// ---- painel ----
let P = null;       // último painel carregado
let aba = 'visao';
const ESTADOS = { pendente: 'Aguardando pagamento', confirmada: 'Confirmada', cancelada: 'Cancelada', concluida: 'Concluída' };
const ASSUNTOS = { duvida: 'Dúvida', alteracao: 'Alteração', cancelamento: 'Cancelamento', pagamento: 'Pagamento', outro: 'Outro' };
const STATUS_SOL = { aberta: 'Aberta', em_andamento: 'Em andamento', resolvida: 'Resolvida' };
const STATUS_ORC = { novo: 'Novo', em_contato: 'Em contato', orcado: 'Orçado', fechado: 'Fechado', perdido: 'Perdido' };
const METODOS = { pix: 'Pix', cartao: 'Cartão', boleto: 'Boleto' };
const PAG = { aprovado: 'Aprovado', pendente: 'Pendente', recusado: 'Recusado', estornado: 'Estornado' };
const TIPOS = { atividade: 'Atividade', passeio: 'Passeio', ponto: 'Ponto turístico', refeicao: 'Refeição', traslado: 'Traslado', info: 'Informação' };

const ABAS = [['visao', 'Visão geral'], ['proximas', 'Próximas viagens'], ['historico', 'Histórico'], ['reservas', 'Minhas reservas'], ['orcamentos', 'Meus orçamentos'],
    ['pagamentos', 'Pagamentos'], ['comprovantes', 'Comprovantes'], ['vouchers', 'Vouchers'], ['documentos', 'Documentos'], ['atendimento', 'Atendimento'],
    ['roteiro', 'Meu roteiro'], ['roteiros', 'Roteiros salvos'], ['dados', 'Meus dados']];

const vazio = t => el('p', { className: 'cli-vazio', textContent: t });
const selo = (texto, cls = '') => el('span', { className: `estado ${cls}`, textContent: texto });
const cartao = (...filhos) => el('article', { className: 'conta-reserva' }, ...filhos);
const linha = (rotulo, valor) => el('p', {}, el('strong', { textContent: `${rotulo}: ` }), String(valor));

function baixar(nome, texto) {
    const url = URL.createObjectURL(new Blob([texto], { type: 'text/plain;charset=utf-8' }));
    const a = el('a', { href: url, download: nome });
    document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}
const dlg = $('#dlg-texto');
let textoAberto = { nome: '', texto: '' };
function abrirTexto(titulo, nome, texto) {
    $('#dlg-titulo').textContent = titulo; $('#dlg-corpo').textContent = texto; textoAberto = { nome, texto };
    dlg.showModal();
}
$('#dlg-fechar').addEventListener('click', () => dlg.close());
$('#dlg-baixar').addEventListener('click', () => baixar(textoAberto.nome, textoAberto.texto));
const botaoTexto = (rotulo, titulo, nome, texto) => el('button', { type: 'button', className: 'btn btn-sec', textContent: rotulo, onclick: () => abrirTexto(titulo, nome, texto) });

async function recarregar() { P = await api('/cliente/painel'); desenharAbas(); mostrar(); }

function desenharAbas() {
    const n = { proximas: P.resumo.proximas, historico: P.resumo.historico, reservas: P.resumo.reservas, orcamentos: P.resumo.orcamentos, atendimento: P.resumo.solicitacoes_abertas };
    $('#cli-abas').replaceChildren(...ABAS.map(([id, rotulo]) => el('button', {
        type: 'button', className: 'filtro', role: 'tab', textContent: n[id] ? `${rotulo} (${n[id]})` : rotulo,
        ariaSelected: String(id === aba), onclick: () => { location.hash = id; }
    })));
    $('#cli-abas').querySelectorAll('.filtro').forEach((b, i) => b.setAttribute('aria-pressed', ABAS[i][0] === aba));
}

function mostrar() {
    const h = location.hash.slice(1);
    aba = ABAS.some(a => a[0] === h) ? h : aba;
    desenharAbas();
    const alvo = $('#cli-painel');
    alvo.replaceChildren(...PAINEIS[aba]());
}
window.addEventListener('hashchange', () => { if (P) mostrar(); });

// Cartão de uma viagem (próximas, histórico, vouchers).
function cartaoViagem(v) {
    const c = cartao(el('p', {}, el('strong', { textContent: `${v.nome} ` }), selo(ESTADOS[v.status], v.status)),
        linha('Destino', v.destino), linha('Reserva', `#${v.reserva_id}`),
        linha('Datas', v.data ? `${dataBR(v.data)} a ${dataBR(v.retorno)} (${v.dias} dias, ${v.noites} noites)` : 'a combinar com a equipe'),
        linha('Passageiros', v.pessoas), linha('Hospedagem', v.hospedagem));
    const acoes = el('div', { className: 'conta-acoes' }, el('button', { type: 'button', className: 'btn', textContent: 'Ver roteiro', onclick: () => { roteiroEscolhido = `${v.reserva_id}/${v.pacote}`; location.hash = 'roteiro'; } }));
    if (v.voucher) acoes.append(botaoTexto('Ver voucher', `Voucher ${v.voucher}`, `voucher-${v.voucher}.txt`, v.voucher_texto));
    c.append(acoes);
    return c;
}
const listaViagens = (grupo, vazioTxt) => () => { const l = P.viagens.filter(v => v.grupo === grupo); return l.length ? l.map(cartaoViagem) : [vazio(vazioTxt)]; };

function formPagamento(r) {
    const f = el('form', { className: 'reserva', noValidate: true });
    f.innerHTML = `<label class="campo">Forma de pagamento (simulada)
        <select name="metodo"><option value="pix">Pix</option><option value="boleto">Boleto</option></select></label>
        <button type="submit" class="btn">Pagar</button><p class="reserva-resumo" role="alert"></p>
        <small>Para pagar com cartão, use a página <a href="./conta.html">Minha conta</a>.</small>`;
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api(`/reservas/${r.id}/pagamentos`, { metodo: 'POST', corpo: { metodo: f.metodo.value } }); await recarregar(); aviso.textContent = 'Pagamento registrado (simulação).'; }
        catch (err) { resumo(f).textContent = msgErro(err); }
    });
    return el('details', {}, el('summary', { textContent: 'Pagar (simulado)' }), f);
}

function cartaoReserva(r) {
    const c = cartao(el('p', {}, el('strong', { textContent: `Reserva #${r.id} ` }), selo(ESTADOS[r.status], r.status)));
    r.itens.forEach(i => c.append(el('p', { textContent: `${i.nome} (${i.destino}): ${i.saida_data ? 'saída ' + dataBR(i.saida_data) : i.data_desejada ? 'data desejada ' + dataBR(i.data_desejada) : 'datas a combinar'}` })));
    c.append(el('p', { textContent: `${r.pessoas} ${r.pessoas === 1 ? 'pessoa' : 'pessoas'}${r.desconto_percentual ? `, ${r.desconto_percentual}% de desconto (${r.plano})` : ''}. Total: ${reais(r.valor_total_centavos)}` }));
    const acoes = el('div', { className: 'conta-acoes' });
    if (r.status === 'pendente') acoes.append(formPagamento(r));
    if (['pendente', 'confirmada'].includes(r.status)) acoes.append(el('button', {
        type: 'button', className: 'btn btn-sec', textContent: 'Cancelar reserva',
        onclick: async () => { if (!confirm(`Cancelar a reserva #${r.id}?`)) return; try { await api(`/reservas/${r.id}/cancelar`, { metodo: 'POST' }); await recarregar(); } catch (e) { aviso.textContent = msgErro(e); } }
    }));
    acoes.append(el('button', { type: 'button', className: 'btn btn-sec', textContent: 'Falar com a equipe', onclick: () => { solicitacaoReserva = r.id; location.hash = 'atendimento'; } }));
    c.append(acoes);
    return c;
}

function vincular() {
    const f = el('form', { className: 'reserva', noValidate: true });
    f.innerHTML = `<p>Fez um pedido sem estar logado? Informe o número do pedido e o WhatsApp usado nele para trazê-lo para a sua conta.</p>
        <label class="campo">Número do pedido <input name="numero" inputmode="numeric" required></label>
        <label class="campo">WhatsApp do pedido <input name="telefone" type="tel" required></label>
        <button type="submit" class="btn">Vincular pedido</button><p class="reserva-resumo" role="alert"></p>`;
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api('/cliente/orcamentos/vincular', { metodo: 'POST', corpo: dadosDe(f) }); await recarregar(); aviso.textContent = 'Pedido vinculado à sua conta.'; }
        catch (err) { resumo(f).textContent = msgErro(err); }
    });
    return el('details', {}, el('summary', { textContent: 'Vincular um pedido antigo' }), f);
}

function formSolicitacao() {
    const f = el('form', { className: 'reserva', noValidate: true });
    const opcoes = P.reservas.map(r => `<option value="${r.id}">Reserva #${r.id}</option>`).join('');
    f.innerHTML = `<label class="campo">Assunto <select name="assunto">${Object.entries(ASSUNTOS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
        <label class="campo">Reserva (opcional) <select name="reserva"><option value="">Nenhuma</option>${opcoes}</select></label>
        <label class="campo">Mensagem <textarea name="mensagem" rows="4" maxlength="500" required></textarea></label>
        <button type="submit" class="btn">Enviar solicitação</button><p class="reserva-resumo" role="alert"></p>`;
    if (solicitacaoReserva) f.reserva.value = solicitacaoReserva;
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api('/cliente/solicitacoes', { metodo: 'POST', corpo: dadosDe(f) }); solicitacaoReserva = ''; await recarregar(); aviso.textContent = 'Solicitação enviada. A equipe responde por aqui.'; }
        catch (err) { resumo(f).textContent = msgErro(err); }
    });
    return f;
}
let solicitacaoReserva = '';
let roteiroEscolhido = '';

function formDados() {
    const p = P.perfil;
    const f = el('form', { className: 'reserva', noValidate: true });
    const campo = (rotulo, nome, tipo = 'text', extra = '') => `<label class="campo">${rotulo} <input name="${nome}" type="${tipo}" ${extra}></label>`;
    f.innerHTML = campo('Nome', 'nome', 'text', 'required autocomplete="name"') + campo('E-mail', 'email', 'email', 'required autocomplete="email"')
        + campo('WhatsApp / telefone', 'telefone', 'tel', 'required autocomplete="tel"') + campo('Cidade', 'cidade') + campo('Endereço', 'endereco', 'text', 'autocomplete="street-address"')
        + campo('Data de nascimento', 'data_nascimento', 'date') + campo('Contato de emergência (nome)', 'emergencia_nome') + campo('Contato de emergência (telefone)', 'emergencia_telefone', 'tel')
        + '<label class="campo" id="campo-senha-atual" hidden>Senha atual (necessária para trocar o e-mail) <input name="senha_atual" type="password" autocomplete="current-password"></label>'
        + '<button type="submit" class="btn">Salvar dados</button><p class="reserva-resumo" role="alert"></p>';
    for (const k of ['nome', 'email', 'telefone', 'cidade', 'endereco', 'data_nascimento', 'emergencia_nome', 'emergencia_telefone']) f[k].value = p[k] || '';
    f.email.addEventListener('input', () => { f.querySelector('#campo-senha-atual').hidden = f.email.value.trim().toLowerCase() === p.email; });
    f.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api('/cliente/perfil', { metodo: 'PATCH', corpo: dadosDe(f) }); await recarregar(); aviso.textContent = 'Dados atualizados.'; $('#cli-nome').textContent = P.perfil.nome; }
        catch (err) { resumo(f).textContent = msgErro(err); }
    });
    const s = el('form', { className: 'reserva', noValidate: true });
    s.innerHTML = `<h4>Trocar senha</h4>
        <label class="campo">Senha atual <input name="atual" type="password" autocomplete="current-password" required></label>
        <label class="campo">Nova senha <input name="nova" type="password" autocomplete="new-password" required></label>
        <small>Mínimo de 8 caracteres, com letras e números.</small>
        <button type="submit" class="btn">Trocar senha</button><p class="reserva-resumo" role="alert"></p>`;
    s.addEventListener('submit', async e => {
        e.preventDefault();
        try { await api('/cliente/senha', { metodo: 'POST', corpo: dadosDe(s) }); s.reset(); resumo(s).textContent = 'Senha alterada.'; }
        catch (err) { resumo(s).textContent = msgErro(err); }
    });
    return [el('h3', { textContent: 'Dados pessoais' }), f, s];
}

// ---- Meu roteiro ----
async function painelRoteiro() {
    const alvo = el('div', {});
    const viagens = P.viagens.filter(v => v.status !== 'cancelada');
    if (!viagens.length) { alvo.append(vazio('Quando você tiver uma reserva, o roteiro da viagem aparece aqui.')); return [el('h3', { textContent: 'Meu roteiro' }), alvo]; }
    const chave = v => `${v.reserva_id}/${v.pacote}`;
    if (!viagens.some(v => chave(v) === roteiroEscolhido)) roteiroEscolhido = chave(viagens[0]);
    const sel = el('select', { name: 'viagem', onchange: () => { roteiroEscolhido = sel.value; carregar(); } },
        ...viagens.map(v => el('option', { value: chave(v), textContent: `${v.nome} (reserva #${v.reserva_id})`, selected: chave(v) === roteiroEscolhido })));
    async function carregar() {
        alvo.replaceChildren(vazio('Carregando roteiro...'));
        try { alvo.replaceChildren(desenharRoteiro(await api(`/cliente/roteiro/${roteiroEscolhido}`))); }
        catch (e) { alvo.replaceChildren(vazio(msgErro(e))); }
    }
    carregar();
    return [el('h3', { textContent: 'Meu roteiro' }), el('label', { className: 'campo' }, 'Viagem ', sel), alvo];
}

function itemRoteiro(i) {
    const li = el('li', { className: 'rot-item' }, el('strong', { textContent: `${i.horario ? i.horario + ' · ' : ''}${i.titulo}` }), ' ', selo(TIPOS[i.tipo] || i.tipo, 'rot-tipo'));
    if (i.local) li.append(el('div', { textContent: `Local: ${i.local}` }));
    if (i.endereco) li.append(el('div', { textContent: `Endereço: ${i.endereco}` }));
    if (i.descricao) li.append(el('div', { className: 'rot-desc', textContent: i.descricao }));
    return li;
}
const secaoRoteiro = (titulo, itens, vazioTxt) => el('section', { className: 'rot-secao' }, el('h4', { textContent: titulo }),
    itens.length ? el('ul', { className: 'rot-lista' }, ...itens.map(itemRoteiro)) : vazio(vazioTxt));

function mapaViagem(slug) {
    const caixa = el('div', { className: 'rot-mapa' });
    if (window.ValMapa) setTimeout(() => ValMapa.montar(caixa, { destino: slug, regiao: false, altura: 380 }));
    return el('section', { className: 'rot-secao' }, el('h4', { textContent: 'Mapa da viagem' }), caixa);
}

function desenharRoteiro(r) {
    const v = r.viagem;
    const topo = el('div', { className: 'rot-topo' }, el('img', { src: `./${v.capa}`, alt: '', width: 320, height: 200, loading: 'lazy' }),
        el('div', {}, el('h4', { textContent: v.destino }), linha('Pacote', v.nome), linha('Data da viagem', v.data ? `${dataBR(v.data)} a ${dataBR(v.retorno)}` : 'a combinar'),
            linha('Duração', `${v.dias} dias, ${v.noites} noites`), linha('Passageiros', v.pessoas), linha('Hospedagem', v.hospedagem), linha('Transporte', v.transporte)));
    const dias = r.programacao.map(d => el('section', { className: 'rot-secao' }, el('h4', { textContent: `Dia ${d.dia}${d.data ? ' · ' + dataBR(d.data) : ''}` }),
        d.itens.length ? el('ul', { className: 'rot-lista' }, ...d.itens.map(itemRoteiro)) : vazio('Dia livre.')));
    return el('div', {}, topo, el('p', { className: 'subtitulo', textContent: r.aviso }), el('h4', { textContent: 'Programação diária' }), ...dias,
        secaoRoteiro('Pontos turísticos e endereços', r.pontos_turisticos, 'Nenhum ponto cadastrado.'), secaoRoteiro('Passeios', r.passeios, 'Nenhum passeio cadastrado.'),
        secaoRoteiro('Informações importantes', r.informacoes, 'Sem informações adicionais.'), mapaViagem(v.destino_slug));
}

const PAINEIS = {
    visao: () => [el('h3', { textContent: 'Visão geral' }), el('div', { className: 'orc-resumo' },
        ...[[P.resumo.proximas, 'próximas viagens'], [P.resumo.reservas, 'reservas'], [P.resumo.orcamentos, 'orçamentos'], [P.resumo.solicitacoes_abertas, 'solicitações abertas']]
            .map(([n, t]) => el('div', { className: 'kpi' }, el('strong', { textContent: n }), el('span', { textContent: t })))),
        el('p', { className: 'subtitulo', textContent: P.aviso }),
        ...(P.viagens.find(v => v.grupo === 'proximas') ? [el('h4', { textContent: 'Sua próxima viagem' }), cartaoViagem(P.viagens.find(v => v.grupo === 'proximas'))] : [vazio('Você ainda não tem viagens. Escolha um pacote no site.')])],
    proximas: () => [el('h3', { textContent: 'Próximas viagens' }), ...listaViagens('proximas', 'Nenhuma viagem marcada por enquanto.')()],
    historico: () => [el('h3', { textContent: 'Histórico de viagens' }), ...listaViagens('historico', 'As viagens concluídas aparecem aqui.')()],
    reservas: () => [el('h3', { textContent: 'Minhas reservas' }), ...(P.reservas.length ? P.reservas.map(cartaoReserva) : [vazio('Você ainda não tem reservas.')])],
    orcamentos: () => [el('h3', { textContent: 'Meus orçamentos' }), ...(P.orcamentos.length ? P.orcamentos.map(o => cartao(
        el('p', {}, el('strong', { textContent: `Pedido #${o.id} ` }), selo(STATUS_ORC[o.status] || o.status)),
        linha('Serviço', o.servico), linha('Enviado em', dataBR(o.criado_em)), ...(o.mensagem ? [el('p', { textContent: o.mensagem })] : []),
        ...(o.valor_estimado ? [linha('Valor estimado', brl(o.valor_estimado))] : []), ...(o.resposta ? [linha('Resposta da equipe', o.resposta)] : []))) : [vazio('Nenhum pedido de orçamento ainda.')]), vincular()],
    roteiros: () => [el('h3', { textContent: 'Roteiros salvos' }), el('p', { className: 'aviso-demo', textContent: 'Gerados pelo planejador demonstrativo (regras locais, sem IA externa). Valores e lugares são ilustrativos.' }),
        ...(P.roteiros.length ? P.roteiros.map(r => cartao(el('p', {}, el('strong', { textContent: r.titulo })), linha('Destino', r.destino), linha('Salvo em', dataBR(r.criado_em)), linha('Custo estimado', brl(r.total)),
            el('div', { className: 'conta-acoes' }, el('a', { className: 'btn btn-sec', href: `./planejador.html?roteiro=${r.id}`, textContent: 'Abrir roteiro' }),
                el('button', { type: 'button', className: 'btn-borda', textContent: 'Excluir', onclick: async () => { if (!confirm('Excluir este roteiro?')) return; try { await api(`/planejador/roteiros/${r.id}`, { metodo: 'DELETE' }); await recarregar(); } catch (e) { alert(msgErro(e)); } } })))) : [vazio('Você ainda não salvou roteiros.')]),
        el('p', {}, el('a', { href: './planejador.html', textContent: 'Planejar uma nova viagem' }))],
    pagamentos: () => [el('h3', { textContent: 'Pagamentos demonstrativos' }), ...(P.pagamentos.length ? P.pagamentos.map(p => cartao(
        el('p', {}, el('strong', { textContent: `${brl(p.valor)} ` }), selo(PAG[p.status] || p.status, p.status)),
        linha('Reserva', `#${p.reserva_id}`), linha('Forma', METODOS[p.metodo] + (p.cartao_final ? ` final ${p.cartao_final}` : '')), linha('Data', dataBR(p.criado_em)), linha('Código', p.codigo_transacao))) : [vazio('Nenhum pagamento registrado.')])],
    comprovantes: () => [el('h3', { textContent: 'Comprovantes fictícios' }), ...(P.comprovantes.length ? P.comprovantes.map(c => cartao(
        el('p', {}, el('strong', { textContent: c.numero })), linha('Valor', brl(c.valor)), linha('Reserva', `#${c.reserva_id}`),
        el('div', { className: 'conta-acoes' }, botaoTexto('Ver comprovante', c.numero, `${c.numero}.txt`, c.texto)))) : [vazio('Os comprovantes aparecem após pagamentos aprovados.')])],
    vouchers: () => { const l = P.viagens.filter(v => v.voucher); return [el('h3', { textContent: 'Vouchers demonstrativos' }), ...(l.length ? l.map(v => cartao(
        el('p', {}, el('strong', { textContent: v.voucher })), linha('Viagem', `${v.nome} (${v.destino})`), linha('Saída', dataBR(v.data)),
        el('div', { className: 'conta-acoes' }, botaoTexto('Ver voucher', `Voucher ${v.voucher}`, `voucher-${v.voucher}.txt`, v.voucher_texto)))) : [vazio('O voucher é liberado quando a reserva está confirmada.')])]; },
    documentos: () => [el('h3', { textContent: 'Documentos da viagem' }), ...(P.documentos.length ? P.documentos.map(d => cartao(
        el('p', {}, el('strong', { textContent: d.titulo })), linha('Reserva', `#${d.reserva_id}`),
        el('div', { className: 'conta-acoes' }, botaoTexto('Abrir', d.titulo, `${d.titulo.replace(/[^\w]+/g, '-').toLowerCase()}.txt`, d.conteudo)))) : [vazio('Nenhum documento por enquanto.')])],
    atendimento: () => [el('h3', { textContent: 'Solicitações de atendimento' }), formSolicitacao(), el('h4', { textContent: 'Minhas solicitações' }),
        ...(P.solicitacoes.length ? P.solicitacoes.map(s => cartao(
            el('p', {}, el('strong', { textContent: `${ASSUNTOS[s.assunto]} #${s.id} ` }), selo(STATUS_SOL[s.status], s.status === 'aberta' ? 'pendente' : s.status)),
            ...(s.reserva_id ? [linha('Reserva', `#${s.reserva_id}`)] : []), linha('Enviada em', dataBR(s.criado_em)), el('p', { textContent: s.mensagem }),
            ...(s.resposta ? [linha('Resposta da equipe', s.resposta)] : []))) : [vazio('Você ainda não enviou solicitações.')])],
    roteiro: () => { const alvo = el('div', {}); painelRoteiro().then(f => alvo.replaceChildren(...f)); return [alvo]; },
    dados: formDados,
};

async function iniciar() {
    let eu = null;
    try { eu = await api('/auth/eu'); } catch (e) { eu = null; }
    $('#cli-entrada').hidden = !!eu; $('#cli-area').hidden = !eu;
    if (!eu) { aviso.textContent = 'Entre ou crie sua conta para ver suas viagens.'; P = null; return; }
    if (eu.papel !== 'cliente') { location.replace('./conta.html'); return; }
    aviso.textContent = '';
    $('#cli-nome').textContent = eu.nome;
    try { await recarregar(); } catch (e) { aviso.textContent = msgErro(e); }
}
iniciar();
