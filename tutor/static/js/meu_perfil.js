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

function liberarEdicao() {
  editando = true;
  campos.forEach((c) => c.removeAttribute("readonly"));
  btnEditar.textContent = "Salvar";
}

// Máscara do telefone: (44) 99999-9999
function mascararTelefone() {
  const d = form.telefone.value.replace(/\D/g, "").slice(0, 11);
  let r = d;
  if (d.length > 7) r = `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  else if (d.length > 2) r = `(${d.slice(0, 2)}) ${d.slice(2)}`;
  else if (d.length > 0) r = `(${d}`;
  form.telefone.value = r;
}
form.telefone.addEventListener("input", mascararTelefone);
mascararTelefone(); // formata o telefone que veio do banco (só números)

// Se o servidor devolveu erros, já abre os campos para correção
if (document.querySelector(".erro-campo:not(:empty)")) liberarEdicao();

// Editar perfil / Salvar
form.addEventListener("submit", (e) => {
  // 1º clique: libera os campos. Não envia.
  if (!editando) {
    e.preventDefault();
    liberarEdicao();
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
  // Senha em branco = manter a atual
  if (senha && senha.length < 8) { erro("senha", "A senha deve ter no mínimo 8 caracteres."); valido = false; }
  else erro("senha", "");

  // Tudo certo: o formulário segue para o Django. Com erro, bloqueia o envio.
  if (!valido) e.preventDefault();
});

// Exclusão de conta
const modalConfirmar = document.getElementById("modal-confirmar");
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
// O botão "Sim" é submit do formulário de exclusão (POST em tutor:excluir_perfil).