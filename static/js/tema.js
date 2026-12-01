/*
  tema.js — roda ANTES de a página aparecer (por isso não tem "defer").
  Aplica o tamanho da letra e o tema (claro/escuro) que a pessoa escolheu,
  para a página não "piscar" com o visual errado.
*/
(function () {
  var raiz = document.documentElement;
  raiz.className += " js";
  try {
    var fonte = localStorage.getItem("ar-fonte");
    if (fonte) { raiz.setAttribute("data-fonte", fonte); }
    var tema = localStorage.getItem("ar-tema");
    if (!tema && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) { tema = "escuro"; }
    if (tema) { raiz.setAttribute("data-tema", tema); }
  } catch (erro) { /* navegador bloqueou o localStorage: seguimos com o padrão */ }
})();
