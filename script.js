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

// Filtro de pacotes por região.
const filtros = document.querySelectorAll('.filtro');
const pacotes = document.querySelectorAll('.pacote');

filtros.forEach(filtro => filtro.addEventListener('click', () => {
    filtros.forEach(outro => outro.setAttribute('aria-pressed', outro === filtro));
    pacotes.forEach(pacote => {
        pacote.hidden = filtro.dataset.regiao !== 'todos' && pacote.dataset.regiao !== filtro.dataset.regiao;
    });
}));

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
const pasta = pacote => `./images/destinos/${pacote.dataset.slug}`;

const comCapa = [];

pacotes.forEach(pacote => {
    // Sem foto de capa, fica o degradê com a sigla do estado.
    comCapa.push(carregar(`${pasta(pacote)}/capa.jpg`).then(img => {
        img.alt = '';
        pacote.querySelector('.pacote-capa').prepend(img);
        return pacote;
    }, () => null));

    const ver = document.createElement('button');
    ver.type = 'button';
    ver.className = 'btn btn-sec';
    ver.textContent = 'Ver fotos';
    pacote.querySelector('a.btn').before(ver);

    pacote.addEventListener('click', e => {
        if (!e.target.closest('a')) abrir(pacote);
    });
});

async function abrir(pacote) {
    const nome = pacote.dataset.destino; // o texto alternativo das fotos usa o lugar, não o nome do pacote
    const pedido = ++ultimoPedido;

    corpoDetalhe.replaceChildren(
        pacote.querySelector('h3').cloneNode(true),
        ...[...pacote.querySelectorAll('.pacote-corpo p')].map(p => p.cloneNode(true)),
        ...[...pacote.querySelectorAll('.guia')].map(g => g.cloneNode(true)),
        pacote.querySelector('a.btn').cloneNode(true)
    );
    galeria.replaceChildren();
    detalhe.setAttribute('aria-label', `${pacote.querySelector('h3').textContent}, ${nome}`);
    detalhe.showModal();
    detalhe.focus(); // sem isso o foco cai no ×, que ganha um anel laranja mesmo após um toque

    const resultados = await Promise.allSettled(
        Array.from({ length: MAX_FOTOS }, (_, i) => carregar(`${pasta(pacote)}/${i + 1}.jpg`))
    );
    if (pedido !== ultimoPedido) return; // abriram outro card enquanto as fotos carregavam
    const fotos = resultados.filter(r => r.status === 'fulfilled').map(r => r.value);
    fotos.forEach((img, i) => { img.alt = `${nome}, foto ${i + 1} de ${fotos.length}`; });
    galeria.replaceChildren(...fotos);
}

// Fecha ao clicar no fundo, no ×, ou no botão do pacote (que leva aos planos). ESC já é nativo.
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

// "Destinos em Destaque": até 4 pacotes que têm foto de capa. Clicar abre a janela do pacote.
Promise.all(comCapa).then(lista => {
    const destaques = lista.filter(Boolean).slice(0, 4);
    if (!destaques.length) return;
    const area = document.querySelector('#destaques');
    area.querySelector('.list-destaques').replaceChildren(...destaques.map(pacote => {
        const rotulo = document.createElement('span');
        rotulo.className = 'destaque-rotulo';
        const texto = document.createElement('span');
        texto.append(
            Object.assign(document.createElement('strong'), { textContent: pacote.querySelector('h3').textContent }),
            Object.assign(document.createElement('small'), { textContent: pacote.querySelector('.pacote-local').textContent.replace(' · ', ' (') + ')' })
        );
        rotulo.append(texto);
        const botao = document.createElement('button');
        botao.type = 'button';
        botao.className = 'destaque';
        botao.append(Object.assign(new Image(), { src: pacote.querySelector('.pacote-capa img').src, alt: '' }), rotulo);
        botao.addEventListener('click', () => abrir(pacote));
        return botao;
    }));
    area.hidden = false;
});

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
