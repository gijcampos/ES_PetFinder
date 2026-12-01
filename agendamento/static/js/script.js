
// PetFinder - interações da tela de novo agendamento

const petSelect = document.getElementById("pet");
const dataFormatada = document.getElementById("data-formatada");
const tituloHorarios = document.getElementById("titulo-horarios");
const gradeHorarios = document.getElementById("grade-horarios");

// Horários e seus respectivos status
const horarios = [
  ["08:00", "disponivel"],
  ["08:30", "disponivel"],
  ["09:00", "disponivel"],
  ["09:30", "disponivel"],
  ["10:00", "disponivel"],
  ["10:30", "disponivel"],
  ["11:00", "ocupado"],
  ["11:30", "disponivel"],
  ["12:00", "disponivel"],
  ["12:30", "bloqueado"],
  ["13:00", "bloqueado"],
  ["13:30", "bloqueado"]
];

// Variáveis de controle
let dataSelecionada = new Date(2026, 9, 21);
let tipoSelecionado = "Consulta";
let horarioSelecionado = null;

// Formatação das datas
const formatoCompleto = new Intl.DateTimeFormat("pt-BR", {
  weekday: "short",
  day: "2-digit",
  month: "short",
  year: "numeric"
});

const formatoCurto = new Intl.DateTimeFormat("pt-BR", {
  weekday: "short",
  day: "2-digit",
  month: "short"
});

// Capitaliza a primeira letra
function capitalizar(texto) {
  return texto.charAt(0).toUpperCase() +
    texto.slice(1).replace(".", "");
}

// Atualiza a data exibida na tela
function atualizarData() {
  dataFormatada.textContent = capitalizar(
    formatoCompleto.format(dataSelecionada)
  );

  tituloHorarios.textContent =
    `Horários · ${capitalizar(formatoCurto.format(dataSelecionada))}`;
}

// Cria os botões de horários
function renderizarHorarios() {
  gradeHorarios.innerHTML = "";
  horarioSelecionado = null;

  horarios.forEach(([hora, status]) => {
    const botao = document.createElement("button");

    botao.type = "button";
    botao.className = `horario ${status}`;
    botao.textContent = hora;

    // Horários ocupados ou bloqueados
    if (status !== "disponivel") {
      botao.disabled = true;
      botao.setAttribute("aria-label", `${hora} - ${status}`);
    } else {
      botao.setAttribute("aria-pressed", "false");

      // Seleciona um horário disponível
      botao.addEventListener("click", () => {

        // Remove a seleção anterior
        document.querySelectorAll(".horario.selecionado")
          .forEach((item) => {
            item.classList.remove("selecionado");
            item.setAttribute("aria-pressed", "false");
          });

        // Marca o novo horário
        horarioSelecionado = hora;
        botao.classList.add("selecionado");
        botao.setAttribute("aria-pressed", "true");
      });
    }

    gradeHorarios.appendChild(botao);
  });
}

// Seleção do tipo de atendimento
document.querySelectorAll(".tipo-btn").forEach((botao) => {

  botao.addEventListener("click", () => {

    document.querySelectorAll(".tipo-btn")
      .forEach((item) => {
        item.classList.remove("selecionado");
      });

    botao.classList.add("selecionado");

    tipoSelecionado = botao.dataset.tipo;
  });
});

// Navegação para o dia anterior
document.getElementById("dia-anterior")
  .addEventListener("click", () => {

    dataSelecionada.setDate(
      dataSelecionada.getDate() - 1
    );

    atualizarData();
    renderizarHorarios();
  });

// Navegação para o próximo dia
document.getElementById("proximo-dia")
  .addEventListener("click", () => {

    dataSelecionada.setDate(
      dataSelecionada.getDate() + 1
    );

    atualizarData();
    renderizarHorarios();
  });

// Botão cancelar
document.getElementById("cancelar")
  .addEventListener("click", () => {

    horarioSelecionado = null;

    document.querySelectorAll(".horario.selecionado")
      .forEach((item) => {
        item.classList.remove("selecionado");
      });

    // Retorna o tipo para Consulta
    document.querySelectorAll(".tipo-btn")
      .forEach((item) => {
        item.classList.toggle(
          "selecionado",
          item.dataset.tipo === "Consulta"
        );
      });

    tipoSelecionado = "Consulta";
    petSelect.selectedIndex = 0;
  });

// Botão confirmar agendamento
document.getElementById("confirmar")
  .addEventListener("click", () => {

    // Verifica se existe horário selecionado
    if (!horarioSelecionado) {
      alert("Selecione um horário disponível para continuar.");
      return;
    }

    // Exibe os dados do agendamento
    alert(
      `Agendamento selecionado!
Pet: ${petSelect.value}
Atendimento: ${tipoSelecionado}
Data: ${dataSelecionada.toLocaleDateString("pt-BR")}
Horário: ${horarioSelecionado}`
    );
  });

// Inicialização da tela
atualizarData();
renderizarHorarios();
