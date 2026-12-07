// PetFinder - tela de novo agendamento
// O envio é feito pelo formulário (POST em criar_agendamento). As regras de
// funcionamento são conferidas de novo no servidor (agendamento/views.py).

const form = document.getElementById("form-agendamento");
const petSelect = document.getElementById("pet");
const clinicaSelect = document.getElementById("clinica");
const dataFormatada = document.getElementById("data-formatada");
const tituloHorarios = document.getElementById("titulo-horarios");
const gradeHorarios = document.getElementById("grade-horarios");
const campoTipo = document.getElementById("tipo_atendimento");
const campoDataHora = document.getElementById("data_hora");

// Horários já reservados, por clínica: { "<id_clinica>": ["2026-12-10T08:00", ...] }
let ocupados = {};
try {
  ocupados = JSON.parse(document.getElementById("agendamentos-ocupados").textContent) || {};
} catch (e) { /* sem dados: tudo disponível */ }

// Mesmas regras do servidor: seg-sex 08:00-18:00, sábado 08:00-12:00, domingo fechado
const SLOTS = [];
for (let h = 8; h < 18; h++) {
  SLOTS.push(`${String(h).padStart(2, "0")}:00`, `${String(h).padStart(2, "0")}:30`);
}
function dentroDoFuncionamento(data, hora) {
  const dia = data.getDay();            // 0 = domingo, 6 = sábado
  const h = Number(hora.slice(0, 2));
  if (dia === 0) return false;
  if (dia === 6 && h >= 12) return false;
  return true;
}

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const hoje = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; };

let dataSelecionada = hoje();
let horarioSelecionado = null;

const formatoCompleto = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
const formatoCurto = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "short" });
const capitalizar = (t) => t.charAt(0).toUpperCase() + t.slice(1).replace(".", "");

function atualizarData() {
  dataFormatada.textContent = capitalizar(formatoCompleto.format(dataSelecionada));
  tituloHorarios.textContent = `Horários · ${capitalizar(formatoCurto.format(dataSelecionada))}`;
  document.getElementById("dia-anterior").disabled = dataSelecionada <= hoje();
}

function statusDoHorario(hora) {
  if (!dentroDoFuncionamento(dataSelecionada, hora)) return "bloqueado";
  const agora = new Date();
  const [h, m] = hora.split(":").map(Number);
  const quando = new Date(dataSelecionada); quando.setHours(h, m, 0, 0);
  if (quando <= agora) return "bloqueado";
  const lista = (clinicaSelect && ocupados[clinicaSelect.value]) || [];
  if (lista.includes(`${ymd(dataSelecionada)}T${hora}`)) return "ocupado";
  return "disponivel";
}

function renderizarHorarios() {
  gradeHorarios.innerHTML = "";
  horarioSelecionado = null;
  campoDataHora.value = "";

  SLOTS.forEach((hora) => {
    const status = statusDoHorario(hora);
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = `horario ${status}`;
    botao.textContent = hora;

    if (status !== "disponivel") {
      botao.disabled = true;
      botao.setAttribute("aria-label", `${hora} - ${status}`);
    } else {
      botao.setAttribute("aria-pressed", "false");
      botao.addEventListener("click", () => {
        document.querySelectorAll(".horario.selecionado").forEach((item) => {
          item.classList.remove("selecionado");
          item.setAttribute("aria-pressed", "false");
        });
        horarioSelecionado = hora;
        campoDataHora.value = `${ymd(dataSelecionada)}T${hora}`;
        botao.classList.add("selecionado");
        botao.setAttribute("aria-pressed", "true");
      });
    }
    gradeHorarios.appendChild(botao);
  });
}

// Tipo de atendimento (consulta, vacina ou exame)
document.querySelectorAll(".tipo-btn").forEach((botao) => {
  botao.addEventListener("click", () => {
    document.querySelectorAll(".tipo-btn").forEach((item) => item.classList.remove("selecionado"));
    botao.classList.add("selecionado");
    campoTipo.value = botao.dataset.tipo;
  });
});

document.getElementById("dia-anterior").addEventListener("click", () => {
  dataSelecionada.setDate(dataSelecionada.getDate() - 1);
  atualizarData();
  renderizarHorarios();
});
document.getElementById("proximo-dia").addEventListener("click", () => {
  dataSelecionada.setDate(dataSelecionada.getDate() + 1);
  atualizarData();
  renderizarHorarios();
});

// Mudar de clínica atualiza os horários ocupados
if (clinicaSelect) clinicaSelect.addEventListener("change", renderizarHorarios);

// Confirmar: só envia com pet, clínica e horário escolhidos
form.addEventListener("submit", (e) => {
  if (!petSelect.value) {
    e.preventDefault();
    alert("Cadastre um pet para agendar.");
    return;
  }
  if (!clinicaSelect || !clinicaSelect.value) {
    e.preventDefault();
    alert("Cadastre uma clínica para agendar.");
    return;
  }
  if (!horarioSelecionado || !campoDataHora.value) {
    e.preventDefault();
    alert("Selecione um horário disponível para continuar.");
  }
});

atualizarData();
renderizarHorarios();
