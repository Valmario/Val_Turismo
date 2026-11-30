// Planejador inteligente de viagens (DEMONSTRATIVO). Chama /api/planejador/gerar (regras locais, sem IA externa) e desenha o plano; salvar exige login de cliente.
const $ = s => document.querySelector(s);
const no = (tag, props = {}, ...filhos) => { const { dataset, ...resto } = props; const e = Object.assign(document.createElement(tag), resto); Object.assign(e.dataset, dataset); e.append(...filhos); return e; };
const NS = 'http://www.w3.org/2000/svg';
const sv = (tag, attrs = {}, ...filhos) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...filhos); return e; };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const SITUACAO = { cabe: ['Dentro do orçamento', 'ok'], apertado: ['Um pouco acima do orçamento', 'alerta'], acima: ['Acima do orçamento', 'erro'] };
// contorno esquemático do Brasil (lon, lat), só para situar origem e destino: não é um mapa geográfico preciso
const BRASIL = [[-51.6, 4.3], [-50, 1.8], [-50.2, -.2], [-48.5, -.7], [-46, -1], [-44.5, -2.4], [-42, -2.8], [-40, -2.9], [-38.5, -3.7], [-37.2, -4.5], [-35.2, -5.3], [-34.8, -7], [-34.9, -8.2], [-35.5, -9.2],
    [-36.5, -10.5], [-37.2, -11.5], [-38.5, -13], [-39, -15], [-39.2, -17.5], [-40, -19.8], [-40.9, -21.8], [-41.8, -22.8], [-43.2, -23], [-45, -23.6], [-46.8, -24.5], [-48.5, -26], [-48.6, -28], [-50, -30],
    [-51.5, -32], [-53.4, -33.7], [-53.5, -32.5], [-55.5, -30.5], [-57.6, -30.2], [-56, -28.2], [-54.5, -27], [-53.7, -25.7], [-54.6, -24], [-55.4, -23], [-57.6, -22.2], [-58.2, -20.2], [-57.9, -17.5],
    [-58.5, -16.3], [-60.2, -15], [-60.2, -13.5], [-62, -12], [-65.4, -10.4], [-68, -11], [-70.6, -11], [-72.8, -9.5], [-73.8, -7.3], [-72, -5], [-70, -4.2], [-69.5, -1.5], [-69.9, 1], [-67, 1.8],
    [-65, 1.2], [-64, 2.5], [-60.5, 5.2], [-59.8, 2.7], [-58, 1.5], [-56, 2], [-54, 2.2], [-52.5, 2.5]];
const proj = (lon, lat) => [((lon + 74) / 40 * 400).toFixed(1), ((6 - lat) / 40 * 400).toFixed(1)];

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

async function api(caminho, { metodo = 'GET', corpo } = {}) {
    let r;
    try { r = await fetch(`/api${caminho}`, { method: metodo, headers: { 'Content-Type': 'application/json' }, body: corpo ? JSON.stringify(corpo) : metodo !== 'GET' ? '{}' : undefined }); }
    catch (e) { throw { mensagem: 'Não consegui falar com o servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' }; }
    if (!(r.headers.get('content-type') || '').includes('json')) throw { mensagem: 'O planejador precisa do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.' };
    const dados = await r.json().catch(() => ({}));
    if (!r.ok) throw { ...(dados.erro || { mensagem: 'Erro inesperado.' }), status: r.status };
    return dados;
}
const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.values(e.campos).join(' ') : e.mensagem;

const form = $('#form-plan'), saida = $('#plan-resultado');
let atual = null;      // último plano gerado
let salvoId = null;    // id do roteiro salvo que está na tela

function entradaDoForm() {
    const f = form, n = nome => Number(f[nome].value);
    return { origem: f.origem.value, destino: f.destino.value, orcamento: n('orcamento'), viajantes: n('viajantes'), criancas: n('criancas'), dias: n('dias'), periodo: f.periodo.value,
        tipo_viagem: f.tipo_viagem.value, preferencias: [...form.querySelectorAll('[name=pref]:checked')].map(c => c.value) };
}
function preencher(e) {
    for (const k of ['origem', 'destino', 'orcamento', 'viajantes', 'criancas', 'dias', 'periodo', 'tipo_viagem']) form[k].value = e[k];
    form.querySelectorAll('[name=pref]').forEach(c => { c.checked = e.preferencias.includes(c.value); });
}

// ---- mapa esquemático ----
function mapa(p) {
    const [ox, oy] = proj(p.origem.lon, p.origem.lat), [dx, dy] = proj(p.destino.lon, p.destino.lat);
    const meio = [(+ox + +dx) / 2, Math.min(+oy, +dy) - 40];
    const marca = (x, y, cor, rotulo, raio = 6) => sv('g', {}, sv('circle', { cx: x, cy: y, r: raio, fill: cor, stroke: '#fff', 'stroke-width': 2 }),
        sv('text', { x: +x + 9, y: +y + 4, class: 'mapa-rotulo' }, rotulo));
    const svg = sv('svg', { viewBox: '0 0 400 400', role: 'img', 'aria-label': `Mapa esquemático: de ${p.origem.nome} a ${p.destino.nome}`, class: 'plan-mapa-svg' },
        sv('polygon', { points: BRASIL.map(([lo, la]) => proj(lo, la).join(',')).join(' '), class: 'mapa-brasil' }),
        ...p.sugestoes.map(s => { const [x, y] = proj(s.lon, s.lat); return sv('circle', { cx: x, cy: y, r: 3.5, class: 'mapa-outro' }, sv('title', {}, s.nome)); }));
    if (p.origem.nome !== p.destino.nome && Math.hypot(ox - dx, oy - dy) > 12) svg.append(sv('path', { d: `M${ox},${oy} Q${meio[0]},${meio[1]} ${dx},${dy}`, class: 'mapa-rota' }));
    svg.append(marca(ox, oy, '#2563eb', p.origem.nome), marca(dx, dy, '#e11d48', p.destino.nome, 7));
    return no('figure', { className: 'plan-mapa' }, svg, no('figcaption', { textContent: 'Mapa esquemático do Brasil, sem escala: situa origem (azul), destino (vermelho) e outras sugestões (pontos cinza). Não use para navegação.' }));
}

// ---- partes do plano ----
function galeria(d) {
    if (!d.fotos.length) return no('div', { className: 'destino-sem-foto', textContent: d.nome });
    const principal = no('img', { src: `./${d.fotos[0]}`, alt: `Foto ilustrativa de ${d.nome}`, className: 'plan-foto' });
    return no('div', { className: 'plan-galeria' }, principal, no('div', { className: 'plan-mini' }, ...d.fotos.map((f, i) => no('button', { type: 'button', 'aria-label': `Foto ${i + 1}`, onclick: () => { principal.src = `./${f}`; } }, no('img', { src: `./${f}`, alt: '', loading: 'lazy' })))));
}
const nota = pt => no('span', { className: 'plan-nota', textContent: `${pt.total}/100`, title: `Tipo ${pt.tipo}/35 · preferências ${pt.preferencias}/20 · orçamento ${pt.orcamento}/30 · época ${pt.epoca}/15` });

function custos(c, orc) {
    const [txt, cls] = SITUACAO[c.situacao], max = Math.max(...c.linhas.map(l => l.valor), 1);
    return no('section', { className: 'plan-bloco', id: 'plan-custos' }, no('h3', { textContent: 'Estimativa de gastos' }),
        no('p', { className: `plan-situacao ${cls}`, textContent: `${txt}: total estimado ${brl(c.total)} para um orçamento de ${brl(orc)} (${brl(c.por_pessoa)} por pessoa). Temporada ${c.temporada}.` }),
        no('div', { className: 'plan-barras' }, ...c.linhas.map(l => no('div', { className: 'plan-barra' }, no('span', { textContent: l.item }),
            no('div', { className: 'plan-trilho' }, no('i', { style: `width:${Math.round(l.valor / max * 100)}%` })), no('strong', { textContent: brl(l.valor) })))),
        no('p', { className: 'plan-nota-peq', textContent: `Transporte: ${c.transporte.meio}${c.transporte.km ? `, cerca de ${c.transporte.km} km em linha reta` : ''}. Valores inventados para o estudo.` }));
}
function hospedagem(h) {
    if (!h.noites) return '';
    const dados = h.hotel ? [`${h.hotel.nome} (${'★'.repeat(h.hotel.categoria)})`, `${h.hotel.localizacao} · ${h.quartos} quarto(s) ${h.quarto}, diária de ${brl(h.diaria)} por quarto, ${h.noites} noite(s): ${brl(h.total)}`] : [h.quarto, `${h.quartos} quarto(s), ${h.noites} noite(s): ${brl(h.total)}`];
    return no('section', { className: 'plan-bloco' }, no('h3', { textContent: 'Hospedagem sugerida' }), no('p', {}, no('strong', { textContent: dados[0] })), no('p', { textContent: dados[1] }),
        ...(h.alternativas?.length ? [no('p', { className: 'plan-nota-peq', textContent: 'Outras opções cadastradas: ' + h.alternativas.map(a => `${a.nome} (${brl(a.total)})`).join(' · ') })] : []));
}
function alimentacao(a) {
    return no('section', { className: 'plan-bloco' }, no('h3', { textContent: 'Alimentação' }), no('p', { textContent: `Café da manhã típico: ${a.cafe}.` }),
        no('ul', {}, ...a.pratos.map(p => no('li', {}, no('strong', { textContent: p.prato }), ` · ${p.lugar} · ${p.faixa} por pessoa`))), no('p', { className: 'plan-nota-peq', textContent: `${a.dica} (Tipos de lugar ilustrativos, sem estabelecimentos reais.)` }));
}
function roteiro(d) {
    const ICONE = { passeio: '🚤', atracao: '📍', ponto: '📍', refeicao: '🍽️', logistica: '🧳', livre: '🌴' };
    return no('section', { className: 'plan-bloco', id: 'plan-roteiro' }, no('h3', { textContent: 'Programação diária' }),
        ...d.roteiro.map(dia => no('article', { className: 'plan-dia' }, no('h4', { textContent: `Dia ${dia.dia}` }),
            no('ol', {}, ...dia.itens.map(i => no('li', { className: `plan-item ${i.tipo}` }, no('span', { className: 'plan-hora', textContent: i.periodo }),
                no('div', {}, no('strong', { textContent: `${ICONE[i.tipo] || ''} ${i.titulo}`.trim() }), no('small', { textContent: i.detalhe }),
                    ...(i.mapa ? [no('a', { href: i.mapa, target: '_blank', rel: 'noopener noreferrer', className: 'plan-mapa-link', textContent: 'Ver no mapa (abre o OpenStreetMap)' })] : []))))))));
}

function desenhar(p, titulo) {
    atual = p;
    const d = p.destino, e = p.entrada;
    const sug = p.sugestoes.map(s => no('article', { className: 'destino-card plan-sug' }, s.capa ? no('div', { className: 'destino-foto' }, no('img', { src: `./${s.capa}`, alt: '', loading: 'lazy' })) : '',
        no('div', { className: 'destino-info' }, no('h3', { textContent: s.nome }), nota(s.pontuacao), no('p', { textContent: s.motivos[0] }),
            no('p', { className: 'camp-info', textContent: `Custo estimado ${brl(s.total)} · ${SITUACAO[s.situacao][0].toLowerCase()}` }),
            no('button', { type: 'button', className: 'btn-borda', textContent: 'Planejar este destino', onclick: () => { form.destino.value = s.slug; form.requestSubmit(); } }))));
    const salvar = no('button', { type: 'button', className: 'btn', id: 'plan-salvar', textContent: salvoId ? 'Roteiro salvo no seu perfil' : 'Salvar no meu perfil', disabled: !!salvoId, onclick: () => salvarRoteiro() });
    saida.replaceChildren(
        no('p', { className: 'aviso-demo plan-selo', textContent: `DEMONSTRATIVO · ${p.aviso}` }),
        no('div', { className: 'plan-topo' }, no('div', {}, no('h2', { id: 'plan-titulo', tabIndex: -1, textContent: titulo || `${d.nome} · ${e.dias} dias` }),
            no('p', { textContent: `${p.escolhido_pelo_usuario ? 'Destino escolhido por você' : 'Melhor combinação encontrada'} · saindo de ${p.origem.nome} · ${e.viajantes} viajante(s) · ${e.periodo.split('-').reverse().join('/')}` }), nota(d.pontuacao)),
            no('div', { className: 'plan-acoes' }, salvar, no('button', { type: 'button', className: 'btn-borda', textContent: 'Imprimir / salvar em PDF', onclick: () => window.print() }))),
        no('p', { className: 'plan-salvo', id: 'plan-msg', role: 'status' }),
        no('div', { className: 'plan-grade' }, galeria(d), mapa(p)),
        no('p', { textContent: d.descricao }), no('p', { className: 'plan-nota-peq', textContent: `Melhor época: ${d.melhor_epoca}` }),
        ...(d.pacote ? [no('p', {}, 'Pacote da agência neste destino: ', no('a', { href: `./index.html?q=${encodeURIComponent(d.nome)}#pacotes`, textContent: `${d.pacote.nome}, a partir de ${brl(d.pacote.preco)} por pessoa` }))] : []),
        custos(d.custos, e.orcamento), ...d.dicas.map(t => no('p', { className: 'plan-dica', textContent: `Dica: ${t}` })),
        hospedagem(d.custos.hospedagem), alimentacao(d.alimentacao), roteiro(d),
        no('section', { className: 'plan-bloco' }, no('h3', { textContent: 'Atrações e passeios deste destino' }), no('p', { textContent: `Atrações: ${d.atracoes.join(', ')}.` }), no('p', { textContent: `Passeios: ${d.passeios.join(', ')}.` })),
        no('section', { className: 'plan-bloco' }, no('h3', { textContent: 'Outros destinos sugeridos' }), no('div', { className: 'list-destinos' }, ...sug)),
        no('details', { className: 'plan-bloco plan-como' }, no('summary', { textContent: 'Como o planejador decidiu' }),
            no('ul', {}, ...p.metodo.map(m => no('li', { textContent: m }))), no('p', { textContent: `Por que ${d.nome}:` }), no('ul', {}, ...d.motivos.map(m => no('li', { textContent: m })))));
    saida.hidden = false;
}

// ---- gerar ----
form.addEventListener('submit', async ev => {
    ev.preventDefault(); $('#plan-erro').textContent = '';
    try { const p = await api('/planejador/gerar', { metodo: 'POST', corpo: entradaDoForm() }); salvoId = null; desenhar(p); $('#plan-titulo').focus(); }
    catch (e) { $('#plan-erro').textContent = msgErro(e); }
});
form.addEventListener('reset', () => { saida.hidden = true; atual = null; salvoId = null; setTimeout(() => { $('#plan-erro').textContent = ''; }, 0); });

// ---- salvar no perfil ----
const dlg = $('#dlg-plan-login'), formLogin = $('#form-plan-login');
async function salvarRoteiro() {
    const msg = $('#plan-msg');
    try {
        const r = await api('/planejador/roteiros', { metodo: 'POST', corpo: { entrada: atual.entrada } });
        salvoId = r.id; desenhar(atual, r.titulo);
        $('#plan-msg').replaceChildren('Roteiro salvo! Veja em ', no('a', { href: './cliente.html#roteiros', textContent: 'Área do cliente › Roteiros salvos' }), '.');
    } catch (e) {
        if (e.status === 401) { formLogin.querySelector('.reserva-resumo').textContent = ''; dlg.showModal(); }
        else msg.textContent = e.status === 403 ? 'Só contas de cliente podem salvar roteiros.' : msgErro(e);
    }
}
$('#plan-login-cancelar').addEventListener('click', () => dlg.close());
formLogin.addEventListener('submit', async ev => {
    ev.preventDefault();
    try { await api('/auth/login', { metodo: 'POST', corpo: { email: formLogin.email.value, senha: formLogin.senha.value } }); dlg.close(); formLogin.reset(); await salvarRoteiro(); }
    catch (e) { formLogin.querySelector('.reserva-resumo').textContent = msgErro(e); }
});

// ---- início ----
(async () => {
    try {
        const o = await api('/planejador/opcoes');
        form.origem.append(...o.origens.map(x => new Option(x, x)));
        form.destino.append(...o.destinos.map(x => new Option(x.nome, x.slug)));
        form.tipo_viagem.append(...o.tipos.map(x => new Option(x.nome, x.id)));
        $('#plan-prefs').append(...o.preferencias.map(x => no('label', { className: 'sim-check' }, no('input', { type: 'checkbox', name: 'pref', value: x.id }), ` ${x.nome}`)));
        const d = new Date(); d.setMonth(d.getMonth() + 2);
        form.periodo.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
        const id = new URLSearchParams(location.search).get('roteiro');
        if (id) {
            const r = await api(`/planejador/roteiros/${encodeURIComponent(id)}`);
            preencher(r.plano.entrada); salvoId = r.id; desenhar(r.plano, r.titulo);
        }
    } catch (e) { $('#plan-erro').textContent = msgErro(e); }
})();
