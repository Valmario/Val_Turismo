// Página mapa.html: monta o mapa completo e o botão de tema. O destino pode vir de ?destino=slug.
const raiz = document.documentElement, botaoTema = document.querySelector('.theme-toggle');
botaoTema.setAttribute('aria-pressed', raiz.dataset.tema === 'escuro');
botaoTema.addEventListener('click', () => {
    const escuro = raiz.dataset.tema !== 'escuro';
    raiz.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.setAttribute('aria-pressed', escuro);
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch (e) {}
});
document.querySelectorAll('a[data-ficticio]').forEach(a => a.addEventListener('click', e => e.preventDefault()));
ValMapa.montar(document.getElementById('mapa-pagina'), { destino: new URLSearchParams(location.search).get('destino'), altura: 560 });
