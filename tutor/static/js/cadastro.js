const form = document.getElementById("form-cadastro");

// Mostra ou limpa o erro de um campo (borda vermelha + mensagem)
function erro(id, mensagem) {
  const campo = document.getElementById(id);
  const texto = document.getElementById("erro-" + id);
  campo.classList.toggle("invalido", Boolean(mensagem));
  campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
  texto.textContent = mensagem || "";
}

// Máscara do telefone: (44) 99999-9999
const telefone = document.getElementById("telefone");
telefone.addEventListener("input", () => {
  const d = telefone.value.replace(/\D/g, "").slice(0, 11);
  let r = d;
  if (d.length > 7) r = `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  else if (d.length > 2) r = `(${d.slice(0, 2)}) ${d.slice(2)}`;
  else if (d.length > 0) r = `(${d}`;
  telefone.value = r;
});

form.addEventListener("submit", (e) => {
  const nome = form.nome.value.trim();
  const email = form.email.value.trim();
  const digitos = form.telefone.value.replace(/\D/g, "");
  const senha = form.senha.value;
  let valido = true;

  erro("nome", nome ? "" : "Informe o nome completo.");
  if (!nome) valido = false;

  if (!email) { erro("email", "Informe o e-mail."); valido = false; }
  else if (!/^\S+@\S+\.\S+$/.test(email)) { erro("email", "Digite um e-mail válido."); valido = false; }
  else erro("email", "");

  if (digitos.length !== 11) { erro("telefone", "Informe o telefone com DDD: (44) 99999-9999."); valido = false; }
  else erro("telefone", "");

  if (!senha) { erro("senha", "Informe a senha."); valido = false; }
  else if (senha.length < 8) { erro("senha", "A senha não atende aos requisitos."); valido = false; }
  else erro("senha", "");

  // Se algo estiver errado, bloqueia o envio. Se estiver tudo certo, o
  // formulário segue para o Django (POST em /tutor/cadastro/).
  if (!valido) e.preventDefault();
});
