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
