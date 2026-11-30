// Pesquisa de pacotes e simulação demonstrativa de custos (simulador.html). Fala com /api/simulacao; precisa do servidor.
const $ = s => document.querySelector(s);
const no = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const dataBR = iso => new Date(`${iso}T12:00`).toLocaleDateString('pt-BR');
const TRANSPORTE = { aviao: 'Aéreo', onibus: 'Ônibus', translado: 'Translado', local: 'Transporte local' };
const ROTULO = { nacional: 'Nacional', internacional: 'Internacional', familiar: 'Familiar', romantico: 'Romântico', excursao: 'Excursão', promocional: 'Promocional' };
const CAMPOS = { origem: 'Origem', destino: 'Destino', ida: 'Data de ida', volta: 'Data de retorno', adultos: 'Adultos', criancas: 'Crianças', idades: 'Idades',
    hospedagem: 'Hospedagem', transporte: 'Transporte', orcamento: 'Orçamento', cupom: 'Cupom', pacote: 'Pacote', nome: 'Nome', telefone: 'Telefone' };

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

async function api(caminho, corpo) {
    let r;
    try { r = await fetch(`/api${caminho}`, corpo ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) } : undefined); }
    catch (e) { throw { mensagem: 'O simulador precisa do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' }; }
    if (!(r.headers.get('content-type') || '').includes('json')) throw { mensagem: 'O simulador precisa do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' };
    const dados = await r.json();
    if (!r.ok) throw dados.erro || { mensagem: 'Erro inesperado.' };
    return dados;
}
const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.entries(e.campos).map(([k, v]) => `${CAMPOS[k] || k}: ${v}`).join(' | ') : e.mensagem;

const form = $('#form-sim'), filtros = $('#sim-filtros'), erro = $('#sim-erro');
const amanha = new Date(Date.now() + 864e5).toISOString().slice(0, 10);
form.ida.min = amanha; form.volta.min = amanha;
form.ida.addEventListener('change', () => { form.volta.min = form.ida.value || amanha; if (form.volta.value && form.volta.value < form.ida.value) form.volta.value = form.ida.value; });

// um campo de idade por criança
function idades() {
    const n = Math.max(0, Math.min(9, Number(form.criancas.value) || 0)), caixa = $('#idades');
    const atuais = [...caixa.querySelectorAll('input')].map(i => i.value);
    caixa.querySelectorAll('label').forEach(l => l.remove());
    for (let i = 0; i < n; i++) caixa.append(no('label', {}, `Criança ${i + 1} `, no('input', { type: 'number', min: 0, max: 17, required: true, value: atuais[i] ?? '', name: 'idade', ariaLabel: `Idade da criança ${i + 1}` })));
    caixa.hidden = n === 0;
}
form.criancas.addEventListener('input', idades);
form.addEventListener('reset', () => setTimeout(() => { idades(); $('#sim-resultado').hidden = true; erro.textContent = ''; }));

function corpo() {
    const num = v => v === '' ? null : Number(v);
    return { origem: form.origem.value, destino: form.destino.value, ida: form.ida.value, volta: form.volta.value, adultos: num(form.adultos.value), criancas: num(form.criancas.value),
        idades: [...form.querySelectorAll('[name=idade]')].map(i => num(i.value)), hospedagem: form.hospedagem.value, transporte: form.transporte.value, orcamento: num(form.orcamento.value), ...(form.cupom.value.trim() && { cupom: form.cupom.value.trim() }) };
}

let ultima = null, enviado = null;
const doLink = new URLSearchParams(location.search).get('cupom');  // vindo da página de promoções
if (doLink) form.cupom.value = doLink.slice(0, 20).toUpperCase();

form.addEventListener('submit', async e => {
    e.preventDefault(); erro.textContent = '';
    enviado = corpo();
    try { ultima = await api('/simulacao', enviado); } catch (err) { erro.textContent = msgErro(err); return; }
    $('#sim-resultado').hidden = false;
    const dest = $('#sim-filtros [name=destino]'), nomes = new Map(ultima.resultados.map(r => [r.destino_slug, r.destino]));
    dest.replaceChildren(new Option('Todos', ''), ...[...nomes].map(([s, n]) => new Option(n, s)));
    filtros.reset();
    desenhar();
    $('#sim-titulo').focus();
});
filtros.addEventListener('input', () => desenhar());
filtros.addEventListener('reset', () => setTimeout(desenhar));
filtros.addEventListener('submit', e => e.preventDefault());

const duracaoOk = (d, f) => !f || (f === 'curta' ? d <= 3 : f === 'media' ? d >= 4 && d <= 5 : d >= 6);

function sinal(ok, bom, ruim) { return no('li', { className: ok ? 'sim-ok' : 'sim-atencao', textContent: `${ok ? '✓' : '!'} ${ok ? bom : ruim}` }); }

function tabela(est) {
    return no('table', { className: 'sim-tabela' },
        no('caption', { className: 'sr-only', textContent: 'Estimativa de custos por item' }),
        no('tbody', {}, ...est.linhas.map(l => no('tr', {}, no('th', { scope: 'row', textContent: l.item }),
            no('td', { textContent: l.origem === 'pacote' ? 'parte do valor do pacote' : 'estimado' }), no('td', { textContent: brl(l.valor) })))),
        no('tfoot', {}, no('tr', {}, no('th', { scope: 'row', colSpan: 2, textContent: 'Valor estimado da viagem' }), no('td', { textContent: brl(est.total) }))));
}

function cupomLinha(c) {
    if (!c) return [];
    return [c.aplicavel ? no('p', { className: 'sim-cupom' }, `Cupom ${ultima.cupom.codigo}: −${brl(c.desconto)} → `, no('strong', { textContent: brl(c.total_final) }))
        : no('p', { className: 'sim-cupom sim-cupom-nao', textContent: c.motivo })];
}

function cartao(r) {
    const c = r.confere;
    const sinais = no('ul', { className: 'sim-sinais' }, sinal(c.data, 'Na sua data', 'Outra data'), sinal(c.duracao, 'Duração parecida', 'Duração diferente'),
        sinal(c.orcamento, 'Dentro do orçamento', 'Acima do orçamento'), ...(enviado.hospedagem !== 'indiferente' ? [sinal(c.hospedagem, 'Hospedagem como você pediu', 'Hospedagem diferente do pedido')] : []));
    const det = no('details', {}, no('summary', { textContent: 'Ver simulação de custos' }), tabela(r.estimativa),
        no('p', { className: 'sim-obs', textContent: 'Transporte, hospedagem e passeios mostram a parte do preço do pacote (divisão ilustrativa). Alimentação fora do pacote e outros gastos são estimativas demonstrativas.' }));
    return no('article', { className: 'destino-card sim-card' },
        no('div', { className: 'destino-foto' }, r.capa ? no('img', { src: `./${r.capa}`, alt: '', loading: 'lazy' }) : no('div', { className: 'destino-sem-foto', textContent: r.destino })),
        no('div', { className: 'destino-info' },
            no('h3', {}, no('a', { href: `./index.html?q=${encodeURIComponent(r.destino)}#pacotes`, textContent: r.nome })),
            no('p', { className: 'destino-local', textContent: `${r.destino} · ${r.categorias.map(x => ROTULO[x] || x).join(', ')}` }),
            no('p', { textContent: `Saída ${dataBR(r.saida.data)}, volta ${dataBR(r.saida.retorno)} · ${r.dias} dias / ${r.noites} noites · ${TRANSPORTE[r.transporte] || r.transporte}` }),
            no('p', { textContent: `Hospedagem: ${r.hospedagem}. ${r.saida.vagas_disponiveis} vagas na saída.` }),
            sinais,
            no('p', { className: 'sim-valor' }, 'Valor estimado ', no('strong', { textContent: brl(r.estimativa.total) }), no('small', { textContent: ` (pacote ${brl(r.total_pacote)} + extras)` })),
            ...cupomLinha(r.cupom),
            det,
            no('button', { type: 'button', className: 'btn', textContent: 'Solicitar orçamento', onclick: () => abrirOrcamento(r) })));
}

function desenhar() {
    const f = { preco: Number(filtros.preco.value) || 0, duracao: filtros.duracao.value, destino: filtros.destino.value, categoria: filtros.categoria.value, so: filtros.so_orcamento.checked };
    const ok = r => (!f.preco || r.estimativa.total <= f.preco) && duracaoOk(r.dias, f.duracao) && (!f.destino || r.destino_slug === f.destino) &&
        (!f.categoria || r.categorias.includes(f.categoria)) && (!f.so || r.confere.orcamento);
    const lista = ultima.resultados.filter(ok), nadata = lista.filter(r => r.confere.data), outras = lista.filter(r => !r.confere.data);
    $('#sim-titulo').textContent = `Sua viagem: ${ultima.dias} ${ultima.dias === 1 ? 'dia' : 'dias'}, ${ultima.pessoas} ${ultima.pessoas === 1 ? 'pessoa' : 'pessoas'}`;
    const nota = $('#sim-nota'); nota.hidden = !ultima.nota_origem; nota.textContent = ultima.nota_origem || '';
    $('#sim-total').textContent = lista.length ? `${nadata.length} ${nadata.length === 1 ? 'pacote' : 'pacotes'} na sua data` + (outras.length ? ` e ${outras.length} em outras datas.` : '.')
        : ultima.resultados.length ? 'Nenhum pacote passa nesses filtros. Tente afrouxar o preço ou a duração.' : 'Nenhum pacote cadastrado combina com esses dados. Veja a estimativa abaixo e peça um orçamento sob medida.';
    $('#sim-lista').replaceChildren(...nadata.map(cartao));
    $('#sim-outras').replaceChildren(...outras.map(cartao));
    $('#sim-outras-titulo').hidden = !outras.length;
    const livre = $('#sim-livre');
    if (!ultima.livre) { livre.replaceChildren(); return; }
    livre.replaceChildren(no('section', { className: 'sim-livre' }, no('h3', { textContent: 'Montar a viagem sem pacote' }),
        no('p', { textContent: `Estimativa demonstrativa para ${ultima.dias} dias, com os dados do seu pedido.` }), tabela(ultima.livre), ...cupomLinha(ultima.livre.cupom),
        no('button', { type: 'button', className: 'btn-borda', textContent: 'Solicitar orçamento sob medida', onclick: () => abrirOrcamento(null) })));
}

// ---- pedido de orçamento ----
const dlg = $('#dlg-sim'), fo = $('#form-orc'), aviso = fo.querySelector('.reserva-resumo');
let escolhido = null;
function abrirOrcamento(r) {
    escolhido = r; fo.reset(); aviso.textContent = '';
    const est = r ? r.estimativa : ultima.livre;
    const cup = (r || ultima.livre).cupom, com = cup && cup.aplicavel ? ` Com o cupom ${ultima.cupom.codigo}: ${brl(cup.total_final)}.` : '';
    $('#dlg-sim-resumo').textContent = `${r ? r.nome : 'Roteiro sob medida'}: valor estimado ${brl(est.total)} (demonstrativo).${com} A equipe confirma os valores reais no orçamento.`;
    dlg.showModal();
}
$('#cancelar-orc').addEventListener('click', () => dlg.close());
fo.addEventListener('submit', async e => {
    e.preventDefault();
    try {
        const r = await api('/simulacao/orcamento', { ...enviado, ...(escolhido && { pacote: escolhido.slug }), nome: fo.nome.value, telefone: fo.telefone.value });
        aviso.replaceChildren(no('strong', { textContent: `Pedido nº ${r.id} enviado!` }), r.cupom ? ` Cupom ${r.cupom.codigo} aplicado: −${brl(r.cupom.desconto)}.` : '', ' Guarde o número: com ele e o seu telefone você acompanha o orçamento.');
        fo.querySelector('button[type=submit]').hidden = true;
        fo.nome.disabled = fo.telefone.disabled = true;
    } catch (err) { aviso.textContent = msgErro(err); }
});
dlg.addEventListener('close', () => { fo.querySelector('button[type=submit]').hidden = false; fo.nome.disabled = fo.telefone.disabled = false; });

// destinos publicados no campo "Destino"
(async () => {
    try {
        const lista = await api('/destinos');
        form.destino.append(...lista.map(d => new Option(`${d.nome} (${d.estado || d.pais})`, d.slug)));
        const pre = new URLSearchParams(location.search).get('destino');
        if (pre) form.destino.value = pre;
    } catch (err) { erro.textContent = msgErro(err); }
})();
