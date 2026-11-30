// Serviços avulsos (servicos.html): passagens, hospedagens e aluguel de veículos. Dados locais e fictícios, vindos de /api/servicos.
const $ = s => document.querySelector(s);
const no = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const brl = v => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
const dataBR = iso => new Date(`${iso}T12:00`).toLocaleDateString('pt-BR');
const hm = min => `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`;
const CAMPOS = { origem: 'Origem', destino: 'Destino', ida: 'Ida', volta: 'Volta', passageiros: 'Passageiros', entrada: 'Entrada', saida: 'Saída', hospedes: 'Hóspedes',
    cidade: 'Cidade', retirada_local: 'Local de retirada', devolucao_local: 'Local de devolução', retirada: 'Retirada', devolucao: 'Devolução', voo_ida: 'Voo de ida', hotel: 'Hotel', quarto: 'Quarto',
    veiculo: 'Veículo', nome: 'Nome', telefone: 'Telefone', categoria_min: 'Categoria' };
const CATEGORIA = { economico: 'Econômico', compacto: 'Compacto', sedan: 'Sedan', suv: 'SUV', minivan: 'Minivan', executivo: 'Executivo' };
const SEM_SERVIDOR = 'Esta página precisa do servidor. Rode o back-end (python -m backend.run) e abra por http://127.0.0.1:5000.';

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
    catch (e) { throw { mensagem: SEM_SERVIDOR }; }
    if (!(r.headers.get('content-type') || '').includes('json')) throw { mensagem: SEM_SERVIDOR };
    const dados = await r.json();
    if (!r.ok) throw dados.erro || { mensagem: 'Erro inesperado.' };
    return dados;
}
const msgErro = e => e.campos && Object.keys(e.campos).length ? Object.entries(e.campos).map(([k, v]) => `${CAMPOS[k] || k}: ${v}`).join(' | ') : e.mensagem;
const erro = $('#serv-erro');

// abas
function aba(nome) {
    document.querySelectorAll('[data-aba]').forEach(b => { b.setAttribute('aria-selected', b.dataset.aba === nome); b.setAttribute('aria-pressed', b.dataset.aba === nome); });
    ['voos', 'hoteis', 'veiculos'].forEach(n => { $(`#painel-${n}`).hidden = n !== nome; });
    erro.textContent = '';
    history.replaceState(null, '', `#${nome}`);
}
document.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => aba(b.dataset.aba)));
const amanha = new Date(Date.now() + 864e5).toISOString().slice(0, 10);
document.querySelectorAll('input[type=date]').forEach(i => { i.min = amanha; });
const ligarDatas = (f, a, b) => f[a].addEventListener('change', () => { f[b].min = f[a].value || amanha; if (f[b].value && f[b].value < f[a].value) f[b].value = f[a].value; });
const F = n => document.querySelector(`[data-form=${n}]`);
ligarDatas(F('voos'), 'ida', 'volta'); ligarDatas(F('hoteis'), 'entrada', 'saida'); ligarDatas(F('veiculos'), 'retirada', 'devolucao');

const dados = f => Object.fromEntries([...new FormData(f)].map(([k, v]) => [k, v === '' ? null : ['passageiros', 'hospedes', 'categoria_min'].includes(k) ? Number(v) : v]));
const nulos = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v === null ? '' : v]));

// cotação
const dlg = $('#dlg-sim'), fo = $('#form-orc'), aviso = fo.querySelector('.reserva-resumo');
let cotacao = null;
function abrirCotacao(texto, corpo) {
    cotacao = corpo; fo.reset(); aviso.textContent = ''; $('#dlg-sim-resumo').textContent = texto; dlg.showModal();
}
$('#cancelar-orc').addEventListener('click', () => dlg.close());
fo.addEventListener('submit', async e => {
    e.preventDefault();
    try {
        const r = await api('/servicos/orcamento', { ...cotacao, nome: fo.nome.value, telefone: fo.telefone.value });
        aviso.replaceChildren(no('strong', { textContent: `Pedido nº ${r.id} enviado!` }), ' Guarde o número: com ele e o seu telefone você acompanha a cotação.');
        fo.querySelector('button[type=submit]').hidden = true; fo.nome.disabled = fo.telefone.disabled = true;
    } catch (err) { aviso.textContent = msgErro(err); }
});
dlg.addEventListener('close', () => { fo.querySelector('button[type=submit]').hidden = false; fo.nome.disabled = fo.telefone.disabled = false; });

const caixa = n => document.querySelector(`[data-res=${n}]`);
const nota = (txt) => no('p', { className: 'sim-obs', textContent: txt });
async function buscar(tipo, f, desenhar) {
    erro.textContent = '';
    const corpo = dados(f);
    try { const r = await api(`/servicos/${tipo}/busca`, corpo); caixa(tipo).hidden = false; caixa(tipo).replaceChildren(...desenhar(r, corpo), nota(r.aviso)); caixa(tipo).scrollIntoView({ block: 'nearest' }); }
    catch (err) { erro.textContent = msgErro(err); }
}

// ---- passagens ----
function cartaVoo(x, nome, escolhido, marcar) {
    const r = no('input', { type: 'radio', name: nome, value: x.id, onchange: () => marcar(x) });
    return no('label', { className: 'serv-item' }, r,
        no('span', { className: 'serv-item-corpo' },
            no('strong', { textContent: `${x.partida} → ${x.chegada}` }), no('span', { textContent: ` ${x.origem} - ${x.destino} · ${hm(x.duracao_min)} · ${x.escalas ? `${x.escalas} escala${x.escalas > 1 ? 's' : ''}` : 'direto'}` }),
            no('small', { textContent: `${x.companhia} (demonstrativa) · voo ${x.numero}${x.escalas_info ? ' · ' + x.escalas_info : ''} · ${x.bagagem}` })),
        no('span', { className: 'serv-preco', textContent: `${brl(x.preco)} por passageiro` }));
}
F('voos').addEventListener('submit', e => { e.preventDefault(); buscar('voos', e.target, (r, corpo) => {
    const esc = { ida: null, volta: null };
    const barra = no('p', { className: 'serv-barra' }); const botao = no('button', { type: 'button', className: 'btn', textContent: 'Solicitar cotação', disabled: true });
    const atualizar = () => {
        const pronto = esc.ida && (r.volta === null || esc.volta);
        botao.disabled = !pronto;
        const total = (esc.ida?.total || 0) + (esc.volta?.total || 0);
        barra.replaceChildren(pronto ? `Total demonstrativo para ${r.passageiros} ${r.passageiros === 1 ? 'passageiro' : 'passageiros'}: ` : 'Escolha os voos para ver o total. ', pronto ? no('strong', { textContent: brl(total) }) : '', ' ', botao);
    };
    botao.onclick = () => abrirCotacao(`Passagens ${corpo.origem} - ${corpo.destino}: total demonstrativo ${brl(esc.ida.total + (esc.volta?.total || 0))}. A equipe confirma os valores reais.`,
        { tipo: 'voo', ...nulos(corpo), voo_ida: esc.ida.id, ...(esc.volta && { voo_volta: esc.volta.id }) });
    const bloco = (titulo, lista, chave) => no('section', { className: 'serv-bloco' }, no('h3', { textContent: `${titulo} · ${dataBR(corpo[chave === 'ida' ? 'ida' : 'volta'])}` }),
        lista.length ? no('div', { className: 'serv-lista' }, ...lista.map(x => cartaVoo(x, `voo-${chave}`, esc[chave], v => { esc[chave] = v; atualizar(); })))
            : no('p', { textContent: 'Nenhum voo cadastrado para esta rota. Peça um orçamento de roteiro pela página inicial.' }));
    atualizar();
    return [bloco('Ida', r.ida, 'ida'), ...(r.volta !== null ? [bloco('Volta', r.volta, 'volta')] : []), barra];
}); });

// ---- hospedagens ----
const estrelas = n => '★'.repeat(n) + '☆'.repeat(5 - n);
F('hoteis').addEventListener('submit', e => { e.preventDefault(); buscar('hoteis', e.target, (r, corpo) => {
    const aviso = no('p', { className: 'serv-total', role: 'status', textContent: r.hoteis.length ? `${r.hoteis.length} ${r.hoteis.length === 1 ? 'hospedagem' : 'hospedagens'} para ${r.noites} ${r.noites === 1 ? 'noite' : 'noites'}.` : 'Nenhuma hospedagem encontrada. Tente outro destino ou categoria.' });
    return [aviso, no('div', { className: 'list-destinos sim-lista' }, ...r.hoteis.map(h => {
        const quartos = no('table', { className: 'sim-tabela' }, no('caption', { className: 'sr-only', textContent: `Quartos de ${h.nome}` }),
            no('tbody', {}, ...h.quartos.map(q => no('tr', {}, no('th', { scope: 'row', textContent: q.tipo }),
                no('td', { textContent: `${q.capacidade} ${q.capacidade === 1 ? 'pessoa' : 'pessoas'} · ${brl(q.diaria)}/diária${q.quartos_necessarios > 1 ? ` × ${q.quartos_necessarios} quartos` : ''}` }),
                no('td', {}, no('strong', { textContent: brl(q.total) }), ' ', no('button', { type: 'button', className: 'btn-borda', textContent: 'Cotar',
                    onclick: () => abrirCotacao(`${h.nome}, ${q.tipo}: ${r.noites} noites, total demonstrativo ${brl(q.total)}. A equipe confirma os valores reais.`, { tipo: 'hotel', ...nulos(corpo), hotel: h.id, quarto: q.tipo }) }))))));
        return no('article', { className: 'destino-card sim-card' },
            no('div', { className: 'destino-foto' }, h.capa ? no('img', { src: `./${h.capa}`, alt: '', loading: 'lazy' }) : no('div', { className: 'destino-sem-foto', textContent: h.destino })),
            no('div', { className: 'destino-info' },
                no('h3', {}, h.nome), no('p', { className: 'serv-estrelas', ariaLabel: `${h.categoria} estrelas`, textContent: estrelas(h.categoria) }),
                no('p', { className: 'destino-local', textContent: `${h.destino} · ${h.localizacao}` }),
                no('ul', { className: 'sim-sinais' }, ...h.comodidades.map(c => no('li', { className: 'sim-ok', textContent: c }))),
                no('p', { textContent: h.nota ? `Nota ${h.nota.toString().replace('.', ',')} de 10 (avaliações fictícias, demonstração)` : 'Sem avaliações' }),
                no('p', { className: 'sim-valor' }, 'A partir de ', no('strong', { textContent: brl(h.a_partir_de) }), no('small', { textContent: ` no período` })),
                quartos,
                ...(h.galeria.length > 1 ? [no('details', {}, no('summary', { textContent: `Fotografias (${h.galeria.length})` }), no('div', { className: 'serv-fotos' }, ...h.galeria.map((s, i) => no('img', { src: `./${s}`, alt: `${h.nome}, foto ${i + 1} (ilustrativa)`, loading: 'lazy' }))))] : []),
                ...(h.avaliacoes.length ? [no('details', {}, no('summary', { textContent: 'Avaliações fictícias (demonstração)' }), ...h.avaliacoes.map(a => no('p', { className: 'sim-obs', textContent: `${a.autor}, nota ${a.nota}: ${a.texto}` })))] : [])));
    }))];
}); });

// ---- veículos ----
let locais = {};
const cidade = F('veiculos').cidade;
function trocarCidade() {
    const l = locais[cidade.value] || [];
    for (const c of ['retirada_local', 'devolucao_local']) F('veiculos')[c].replaceChildren(...l.map(x => new Option(x, x)));
}
cidade.addEventListener('change', trocarCidade);
F('veiculos').addEventListener('submit', e => { e.preventDefault(); buscar('veiculos', e.target, (r, corpo) => [
    no('p', { className: 'serv-total', role: 'status', textContent: r.veiculos.length ? `${r.veiculos.length} ${r.veiculos.length === 1 ? 'veículo' : 'veículos'} para ${r.dias} ${r.dias === 1 ? 'diária' : 'diárias'}${r.taxa_devolucao ? `, com taxa de ${brl(r.taxa_devolucao)} por devolver em outro local` : ''}.` : 'Nenhum veículo encontrado. Tente outra categoria ou menos passageiros.' }),
    no('div', { className: 'list-destinos sim-lista' }, ...r.veiculos.map(x => no('article', { className: 'destino-card sim-card' },
        no('div', { className: 'destino-info' },
            no('p', { className: 'destino-local', textContent: `${CATEGORIA[x.categoria]} · ${x.cidade}` }), no('h3', {}, x.modelo),
            no('p', { textContent: `${x.passageiros} passageiros · ${x.malas} malas · câmbio ${x.cambio === 'manual' ? 'manual' : 'automático'}` }),
            no('p', { className: 'sim-obs', textContent: `Retirada: ${corpo.retirada_local}, ${dataBR(corpo.retirada)}. Devolução: ${corpo.devolucao_local}, ${dataBR(corpo.devolucao)}.` }),
            no('p', { className: 'sim-valor' }, 'Total demonstrativo ', no('strong', { textContent: brl(x.total) }), no('small', { textContent: ` (${brl(x.diaria)} × ${x.dias} diárias${x.taxa_devolucao ? ` + taxa ${brl(x.taxa_devolucao)}` : ''})` })),
            no('details', {}, no('summary', { textContent: 'Condições de locação' }), no('p', { className: 'sim-obs', textContent: x.condicoes })),
            no('button', { type: 'button', className: 'btn', textContent: 'Solicitar cotação', onclick: () => abrirCotacao(`${x.modelo} em ${x.cidade}: ${x.dias} diárias, total demonstrativo ${brl(x.total)}. A equipe confirma os valores reais.`, { tipo: 'veiculo', ...nulos(corpo), veiculo: x.id }) }))))) ]); });

// carga inicial
(async () => {
    try {
        const o = await api('/servicos/opcoes');
        $('#cidades-voo').replaceChildren(...o.cidades_voo.map(c => new Option(c, c)));
        F('hoteis').destino.append(...o.destinos_hotel.map(([s, n]) => new Option(n, s)));
        locais = o.locais_veiculo;
        cidade.replaceChildren(...Object.keys(locais).map(c => new Option(c, c)));
        trocarCidade();
    } catch (err) { erro.textContent = msgErro(err); }
    const h = location.hash.slice(1); if (['voos', 'hoteis', 'veiculos'].includes(h)) aba(h);
})();
