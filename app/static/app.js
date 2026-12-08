// Comportamentos das telas. Fica num arquivo separado (e não em onclick="...")
// porque a política de segurança (CSP) bloqueia JavaScript escrito dentro do HTML.

// Formulários com data-confirmar pedem confirmação antes de enviar
document.addEventListener("submit", (evento) => {
  const mensagem = evento.target.dataset.confirmar;
  if (mensagem && !window.confirm(mensagem)) {
    evento.preventDefault();
  }
});

// Botões com data-imprimir abrem a janela de impressão
document.addEventListener("click", (evento) => {
  if (evento.target.closest("[data-imprimir]")) {
    window.print();
  }
});
