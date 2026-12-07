const form = document.getElementById("form-perfil");
const campos = [form.nome, form.email, form.telefone, form.senha];
const btnEditar = document.getElementById("btn-editar");
let editando = false;

// Mostra ou limpa o erro de um campo (borda vermelha + mensagem)
function erro(id, mensagem) {
  const campo = document.getElementById(id);
  campo.classList.toggle("invalido", Boolean(mensagem));
  campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
  document.getElementById("erro-" + id).textContent = mensagem || "";
}

// Máscara do telefone: (44) 99999-9999
form.telefone.addEventListener("input", () => {
  const d = form.telefone.value.replace(/\D/g, "").slice(0, 11);
  let r = d;
  if (d.length > 7) r = `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  else if (d.length > 2) r = `(${d.slice(0, 2)}) ${d.slice(2)}`;
  else if (d.length > 0) r = `(${d}`;
  form.telefone.value = r;
});

// Editar perfil / Salvar
form.addEventListener("submit", (e) => {
  e.preventDefault();

  if (!editando) {
    editando = true;
    campos.forEach((c) => c.removeAttribute("readonly"));
    btnEditar.textContent = "Salvar";
    form.nome.focus();
    return;
  }

  const nome = form.nome.value.trim();
  const email = form.email.value.trim();
  const digitos = form.telefone.value.replace(/\D/g, "");
  const senha = form.senha.value;
  let valido = true;

  if (!nome) { erro("nome", "Informe o nome completo."); valido = false; } else erro("nome", "");
  if (!email) { erro("email", "Informe o e-mail."); valido = false; }
  else if (!/^\S+@\S+\.\S+$/.test(email)) { erro("email", "Digite um e-mail válido."); valido = false; }
  else erro("email", "");
  if (digitos.length !== 11) { erro("telefone", "Informe o telefone com DDD: (44) 99999-9999."); valido = false; }
  else erro("telefone", "");
  if (senha.length < 8) { erro("senha", "A senha deve ter no mínimo 8 caracteres."); valido = false; }
  else erro("senha", "");

  if (!valido) return;

  // BACK: ao integrar, enviar os dados atualizados ao servidor aqui.
  document.getElementById("nome-tutor").textContent = nome;
  document.getElementById("avatar").textContent = nome.charAt(0).toUpperCase();
  campos.forEach((c) => c.setAttribute("readonly", ""));
  btnEditar.textContent = "Editar perfil";
  editando = false;
});

// Exclusão de conta
const modalConfirmar = document.getElementById("modal-confirmar");
const modalExcluida = document.getElementById("modal-excluida");
const btnExcluir = document.getElementById("btn-excluir");

function fecharConfirmacao() {
  modalConfirmar.hidden = true;
  btnExcluir.focus();
}

btnExcluir.addEventListener("click", () => {
  modalConfirmar.hidden = false;
  document.getElementById("confirmar-nao").focus();
});
document.getElementById("confirmar-nao").addEventListener("click", fecharConfirmacao);
document.getElementById("confirmar-fechar").addEventListener("click", fecharConfirmacao);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !modalConfirmar.hidden) fecharConfirmacao();
});

document.getElementById("confirmar-sim").addEventListener("click", () => {
  // BACK: ao integrar, o servidor exclui o tutor e os pets antes de mostrar o modal.
  modalConfirmar.hidden = true;
  modalExcluida.hidden = false;
});
