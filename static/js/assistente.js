/*
  assistente.js — botão "Ouvir a mensagem" da assistente virtual.

  Usa a síntese de voz que já vem no navegador (Web Speech API), em português.
  Não envia nada para a internet por conta própria e não custa nada.
  Se o navegador não tiver voz, o botão simplesmente não aparece.
*/
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var botao = document.querySelector("[data-ouvir]");
    var fala = document.querySelector("[data-fala]");
    if (!botao || !fala || !("speechSynthesis" in window) || !window.SpeechSynthesisUtterance) {
      return;
    }

    var rotulo = botao.querySelector("span");
    botao.hidden = false;

    function escolherVoz() {
      var vozes = window.speechSynthesis.getVoices() || [];
      for (var i = 0; i < vozes.length; i++) {
        if (vozes[i].lang && vozes[i].lang.toLowerCase().indexOf("pt-br") === 0) { return vozes[i]; }
      }
      for (var j = 0; j < vozes.length; j++) {
        if (vozes[j].lang && vozes[j].lang.toLowerCase().indexOf("pt") === 0) { return vozes[j]; }
      }
      return null;
    }

    function parar() {
      window.speechSynthesis.cancel();
      rotulo.textContent = "Ouvir a mensagem";
      botao.setAttribute("aria-pressed", "false");
    }

    botao.setAttribute("aria-pressed", "false");
    botao.addEventListener("click", function () {
      if (window.speechSynthesis.speaking) { parar(); return; }
      var texto = fala.innerText || fala.textContent;
      var frase = new window.SpeechSynthesisUtterance(texto);
      frase.lang = "pt-BR";
      frase.rate = 0.9; // um pouco mais devagar, para ficar mais claro
      var voz = escolherVoz();
      if (voz) { frase.voice = voz; }
      frase.onend = parar;
      frase.onerror = parar;
      rotulo.textContent = "Parar de ouvir";
      botao.setAttribute("aria-pressed", "true");
      window.speechSynthesis.speak(frase);
    });

    // Ao sair da página, a voz para.
    window.addEventListener("pagehide", function () { window.speechSynthesis.cancel(); });
  });
})();
