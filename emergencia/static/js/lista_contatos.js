"use strict";

// Pergunta antes de excluir: a lixeira só envia o formulário depois do "Excluir" no pop-up.
const popup = document.getElementById("popup-excluir");
const texto = document.getElementById("popup-texto");
let botaoPendente = null;

document.querySelectorAll(".excluir").forEach((botao) => {
  botao.addEventListener("click", (e) => {
    e.preventDefault();
    botaoPendente = botao;
    texto.textContent = `${botao.dataset.nome} será removido da lista.` +
      (botao.hasAttribute("data-principal") ? " Este é o contato principal: escolha outro depois." : "");
    popup.showModal();
  });
});

document.getElementById("popup-cancelar").addEventListener("click", () => {
  botaoPendente = null;
  popup.close();
});

document.getElementById("popup-confirmar").addEventListener("click", () => {
  const botao = botaoPendente;
  botaoPendente = null;
  popup.close();
  // requestSubmit com o botão da lixeira usa o formaction dele (/pets/<id>/excluir/)
  if (botao) botao.form.requestSubmit(botao);
});
