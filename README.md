# Val_Turismo

Este é um projeto criado para demonstrar a aplicação de conceitos e aplicações da propriedade flexbox na criação de layouts responsivos. O layout de uma agência fictícia de turismo foi desenvolvido seguindo as orientações da aula "Posicionando elementos com Flexbox em CSS", ministrada por Karen Santos na plataforma Digital Innovation One Inc.

## Tecnologias Utilizadas
- HTML5
- CSS3 (flexbox, grid e variáveis CSS)
- JavaScript puro, sem dependências

## Funcionalidades
- **Layout responsivo** com flexbox, funcionando de 320px até telas grandes, com estrutura semântica (`nav`, `main`, `section`).
- **Tema claro e escuro:** o botão no cabeçalho alterna o tema. O site começa no tema do sistema e lembra a escolha da pessoa.
- **Pacotes por região:** 12 destinos no Ceará, no Nordeste e no Brasil, com filtro por região.
- **Acessibilidade:** foco visível no teclado, filtros e botão de tema com `aria-pressed`, contraste revisado nos dois temas e respeito a `prefers-reduced-motion`.

Os preços dos pacotes são ilustrativos, apenas para demonstração.

## Estrutura
- `index.html`: conteúdo da página.
- `style.css`: estilos e cores dos dois temas (variáveis no topo do arquivo).
- `script.js`: botão de tema e filtro de pacotes.

Para ver o site, abra o `index.html` no navegador.

## Deploy
https://valturismo.netlify.app

![val-turismo](./val-turismo.gif)
