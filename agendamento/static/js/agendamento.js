// PetFinder - tela de novo agendamento
// Consulta os horários reais da clínica selecionada (expediente, 24h, feriados e reservas)
// via /agendamento/api/horarios/<id_clinica>/?data=AAAA-MM-DD.

const form = document.getElementById("form-agendamento");
const petSelect = document.getElementById("pet");
const clinicaSelect = document.getElementById("clinica");
const dataFormatada = document.getElementById("data-formatada");
const tituloHorarios = document.getElementById("titulo-horarios");
const gradeHorarios = document.getElementById("grade-horarios");
const observacaoEl = document.getElementById("observacao-horarios");
const campoTipo = document.getElementById("tipo_atendimento");
const campoDataHora = document.getElementById("data_hora");

const CONFIG = window.AGENDAMENTO_CONFIG || {};

let ocupadosFallback = {};
try {
  ocupadosFallback = JSON.parse(document.getElementById("agendamentos-ocupados").textContent) || {};
} catch (e) { /* sem dados */ }

let horariosClinicas = {};
try {
  horariosClinicas = JSON.parse(document.getElementById("horarios-clinicas").textContent) || {};
} catch (e) { /* sem dados */ }

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const hoje = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; };

let dataSelecionada = hoje();
let horarioSelecionado = null;
let requisicaoAtual = 0;

const formatoCompleto = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
const formatoCurto = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "short" });
const capitalizar = (t) => t.charAt(0).toUpperCase() + t.slice(1).replace(".", "");

function atualizarData() {
  dataFormatada.textContent = capitalizar(formatoCompleto.format(dataSelecionada));
  tituloHorarios.textContent = `Horários · ${capitalizar(formatoCurto.format(dataSelecionada))}`;
  document.getElementById("dia-anterior").disabled = dataSelecionada <= hoje();
}

function atualizarObservacaoClinica(ehFeriado) {
  if (!observacaoEl || !clinicaSelect || !clinicaSelect.value) return;
  const diaBr = String(dataSelecionada.getDay() + 1); // 1=Dom .. 7=Sáb
  const diasClinica = horariosClinicas[clinicaSelect.value] || {};
  const expediente = diasClinica[diaBr];

  if (!expediente) {
    observacaoEl.textContent = "A clínica selecionada não atende neste dia da semana.";
  } else if (expediente.eh_24h) {
    observacaoEl.textContent = "Atendimento 24 horas neste dia (inclusive em feriados).";
  } else if (ehFeriado) {
    observacaoEl.textContent = "Feriado: a clínica selecionada está fechada nesta data.";
  } else {
    observacaoEl.textContent = `Funcionamento neste dia: ${expediente.abre} às ${expediente.fecha}.`;
  }
}

function gerarSlotsGrade(disponiveis, ocupados) {
  const todos = new Set([...disponiveis, ...ocupados]);
  const diaBr = String(dataSelecionada.getDay() + 1);
  const expediente = clinicaSelect && clinicaSelect.value
    ? (horariosClinicas[clinicaSelect.value] || {})[diaBr]
    : null;

  if (expediente) {
    if (expediente.eh_24h) {
      for (let h = 0; h < 24; h++) {
        todos.add(`${pad(h)}:00`);
        todos.add(`${pad(h)}:30`);
      }
    } else if (expediente.abre && expediente.fecha) {
      const [hIni, mIni] = expediente.abre.split(":").map(Number);
      const [hFim, mFim] = expediente.fecha.split(":").map(Number);
      let min = hIni * 60 + mIni;
      const fim = hFim * 60 + mFim;
      while (min < fim) {
        todos.add(`${pad(Math.floor(min / 60))}:${pad(min % 60)}`);
        min += 30;
      }
    }
  }

  return Array.from(todos).sort();
}

function desenharSlots(disponiveis, ocupados, ehFeriado) {
  gradeHorarios.innerHTML = "";
  horarioSelecionado = null;
  campoDataHora.value = "";
  atualizarObservacaoClinica(ehFeriado);

  const dispSet = new Set(disponiveis);
  const ocupSet = new Set(ocupados);
  const slots = gerarSlotsGrade(disponiveis, ocupados);

  if (!slots.length) {
    const aviso = document.createElement("p");
    aviso.className = "observacao";
    aviso.textContent = ehFeriado
      ? "Clínica fechada neste feriado. Escolha outra data."
      : "Nenhum horário de atendimento para esta data.";
    gradeHorarios.appendChild(aviso);
    return;
  }

  slots.forEach((hora) => {
    const status = ocupSet.has(hora)
      ? "ocupado"
      : dispSet.has(hora)
        ? "disponivel"
        : "bloqueado";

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

async function renderizarHorarios() {
  gradeHorarios.innerHTML = "";
  horarioSelecionado = null;
  campoDataHora.value = "";

  if (!clinicaSelect || !clinicaSelect.value) {
    return;
  }

  const token = ++requisicaoAtual;
  const dataStr = ymd(dataSelecionada);
  const apiUrl = String(CONFIG.apiHorariosUrl || "/agendamento/api/horarios/0/")
    .replace(/\/0\/?$/, `/${encodeURIComponent(clinicaSelect.value)}/`) + `?data=${dataStr}`;

  try {
    const resp = await fetch(apiUrl);
    if (!resp.ok) throw new Error(resp.status);
    const dados = await resp.json();
    if (token !== requisicaoAtual) return;
    desenharSlots(
      dados.horarios_disponiveis || [],
      dados.horarios_ocupados || [],
      Boolean(dados.eh_feriado)
    );
  } catch (e) {
    if (token !== requisicaoAtual) return;
    // Fallback offline usando o mapa inicial de ocupados
    const listaOcup = (ocupadosFallback[clinicaSelect.value] || [])
      .filter((dt) => dt.startsWith(`${dataStr}T`))
      .map((dt) => dt.slice(11, 16));
    desenharSlots([], listaOcup, false);
  }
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
  if (dataSelecionada <= hoje()) return;
  dataSelecionada.setDate(dataSelecionada.getDate() - 1);
  atualizarData();
  renderizarHorarios();
});
document.getElementById("proximo-dia").addEventListener("click", () => {
  dataSelecionada.setDate(dataSelecionada.getDate() + 1);
  atualizarData();
  renderizarHorarios();
});

if (clinicaSelect) clinicaSelect.addEventListener("change", renderizarHorarios);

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
