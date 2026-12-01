/*
  acessibilidade.js — botões "Letra menor", "Letra maior" e "Modo escuro",
  e a opção "Mostrar senha" dos formulários.

  As escolhas ficam guardadas no próprio navegador (localStorage), para a
  pessoa não precisar ajustar de novo a cada página. Não guardamos nenhum
  dado pessoal aqui: só "tamanho da letra" e "tema".

  O tema e o tamanho da letra já são aplicados pelo static/js/tema.js, que
  roda no <head> do base.html antes de a página aparecer, para não "piscar".
*/
(function () {
  "use strict";

  var raiz = document.documentElement;
  var NIVEIS = ["1", "2", "3", "4"];
  var NOMES = ["pequena", "normal", "grande", "muito grande"];
  var PADRAO = 1; // posição de "2" na lista acima

  // localStorage pode estar bloqueado (modo anônimo, por exemplo).
  // Por isso todo acesso fica dentro de try/catch: se falhar, o site continua.
  function ler(chave) {
    try { return window.localStorage.getItem(chave); } catch (erro) { return null; }
  }
  function guardar(chave, valor) {
    try { window.localStorage.setItem(chave, valor); } catch (erro) { /* sem problema */ }
  }

  // Avisa leitores de tela sobre a mudança (região "aria-live" do base.html).
  function anunciar(texto) {
    var regiao = document.getElementById("anuncio-acessibilidade");
    if (regiao) { regiao.textContent = texto; }
  }

  /* ---------- Tamanho da letra ---------- */

  function nivelAtual() {
    var posicao = NIVEIS.indexOf(raiz.getAttribute("data-fonte"));
    return posicao === -1 ? PADRAO : posicao;
  }

  function atualizarBotoesLetra() {
    var nivel = nivelAtual();
    var menor = document.querySelector('[data-acao="letra-menor"]');
    var maior = document.querySelector('[data-acao="letra-maior"]');
    if (menor) { menor.disabled = nivel === 0; }
    if (maior) { maior.disabled = nivel === NIVEIS.length - 1; }
  }

  function mudarLetra(passo) {
    var nivel = Math.min(Math.max(nivelAtual() + passo, 0), NIVEIS.length - 1);
    raiz.setAttribute("data-fonte", NIVEIS[nivel]);
    guardar("ar-fonte", NIVEIS[nivel]);
    atualizarBotoesLetra();
    anunciar("Tamanho da letra: " + NOMES[nivel] + ".");
  }

  /* ---------- Tema claro / escuro ---------- */

  function atualizarBotaoTema() {
    var botao = document.querySelector('[data-acao="tema"]');
    if (botao) {
      botao.setAttribute("aria-pressed", raiz.getAttribute("data-tema") === "escuro" ? "true" : "false");
    }
  }

  function alternarTema() {
    var novo = raiz.getAttribute("data-tema") === "escuro" ? "claro" : "escuro";
    raiz.setAttribute("data-tema", novo);
    guardar("ar-tema", novo);
    atualizarBotaoTema();
    anunciar(novo === "escuro" ? "Modo escuro ligado." : "Modo escuro desligado.");
  }

  /* ---------- Mostrar senha ---------- */

  function ligarMostrarSenha() {
    var caixas = document.querySelectorAll("[data-mostrar-senha]");
    Array.prototype.forEach.call(caixas, function (caixa) {
      caixa.addEventListener("change", function () {
        var formulario = caixa.closest("form");
        if (!formulario) { return; }
        var senhas = formulario.querySelectorAll('input[data-senha], input[type="password"]');
        Array.prototype.forEach.call(senhas, function (campo) {
          campo.setAttribute("data-senha", "");
          campo.type = caixa.checked ? "text" : "password";
        });
      });
    });
  }

  /* ---------- Resumo de erros ---------- */

  // Quando um formulário volta com erros, levamos o foco para o resumo dos
  // erros. Assim o leitor de tela lê o que precisa ser corrigido.
  function focarResumoDeErros() {
    var resumo = document.querySelector("[data-focar]");
    if (resumo) { resumo.focus(); }
  }

  /* ---------- Liga tudo quando a página termina de carregar ---------- */

  document.addEventListener("DOMContentLoaded", function () {
    var menor = document.querySelector('[data-acao="letra-menor"]');
    var maior = document.querySelector('[data-acao="letra-maior"]');
    var tema = document.querySelector('[data-acao="tema"]');

    if (menor) { menor.addEventListener("click", function () { mudarLetra(-1); }); }
    if (maior) { maior.addEventListener("click", function () { mudarLetra(1); }); }
    if (tema) { tema.addEventListener("click", alternarTema); }

    atualizarBotoesLetra();
    atualizarBotaoTema();
    ligarMostrarSenha();
    focarResumoDeErros();
  });
})();
