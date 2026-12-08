"use strict";

// Clínicas reais vindas do Django (views.listar -> services.listar_clinicas_com_status).
// Como o banco ainda não guarda coordenadas geográficas da clínica, distribuímos os pinos
// em posições predefinidas sobre o mapa ilustrativo.
const POSICOES_MAPA = [
  { x: 46.4, y: 44.9 }, { x: 21.1, y: 22.9 }, { x: 78.8, y: 63.1 },
  { x: 16.9, y: 76.5 }, { x: 84.4, y: 17.6 }, { x: 61.9, y: 82.2 },
  { x: 32.0, y: 58.0 }, { x: 68.0, y: 34.0 },
];

const CONFIG = window.CLINICA_CONFIG || {};
const dadosEl = document.getElementById("dados-clinicas");
const CLINICAS_RAW = dadosEl ? JSON.parse(dadosEl.textContent) : [];

const CLINICAS = CLINICAS_RAW.map((c, i) => ({
  id: c.id_clinica,
  numero: i + 1,
  nome: c.nome,
  endereco: c.endereco,
  telefone: c.telefone || "",
  detalhe: c.detalhe_horario || "",
  aberto: Boolean(c.aberta),
  favorita: Boolean(c.favorita),
  horariosSemana: c.horarios_semana || [],
  ...POSICOES_MAPA[i % POSICOES_MAPA.length],
}));

const VOCE = { x: 42.2, y: 57.4 };

const $palco = document.getElementById("palco");
const $lista = document.getElementById("lista");
const $form = document.getElementById("busca");
const $texto = document.getElementById("texto-busca");
const $filtroAbertas = document.getElementById("filtro-abertas");

let selecionada = null;

if ($palco) $palco.append(criarVoce());
desenhar();

if ($texto) $texto.addEventListener("input", desenhar);
if ($filtroAbertas) $filtroAbertas.addEventListener("change", desenhar);
if ($form) $form.addEventListener("submit", (e) => { e.preventDefault(); desenhar(); });

function urlComId(template, id) {
  return String(template || "").replace(/\/0\/?$/, `/${id}/`);
}

function desenhar() {
  const texto = $texto ? $texto.value : "";
  const apenasAbertas = $filtroAbertas ? $filtroAbertas.checked : false;
  const palavras = normalizar(texto.trim()).split(/\s+/).filter(Boolean);

  const visiveis = CLINICAS.filter((c) => {
    if (apenasAbertas && !c.aberto) return false;
    const alvo = normalizar(`${c.nome} ${c.endereco}`);
    return palavras.every((p) => alvo.includes(p));
  });

  $palco.querySelectorAll(".pino").forEach((p) => p.remove());
  if (!visiveis.some((c) => c.numero === selecionada)) selecionada = null;

  if (!CLINICAS.length) {
    const li = el("li", "aviso", "Nenhuma clínica cadastrada ainda.");
    $lista.replaceChildren(li);
    return;
  }

  if (!visiveis.length) {
    $lista.replaceChildren(el("li", "aviso", "Nenhuma clínica encontrada com os filtros atuais."));
    return;
  }

  $lista.replaceChildren(...visiveis.map(criarItem));
  visiveis.forEach((c) => $palco.append(criarPino(c)));
  marcarSelecao();
}

function criarPino(c) {
  const b = el("button", "pino");
  b.type = "button";
  b.dataset.numero = c.numero;
  b.style.left = c.x + "%";
  b.style.top = c.y + "%";
  b.setAttribute("aria-label", `${c.numero}. ${c.nome}`);
  b.title = c.nome;
  b.innerHTML = svgPino(c.numero);
  b.addEventListener("click", () => selecionar(c.numero, true));
  return b;
}

function criarFormPost(action, textoBotao, classe, confirmarMsg) {
  const form = document.createElement("form");
  form.method = "post";
  form.action = action;
  form.className = "form-acao-inline";

  const csrf = document.createElement("input");
  csrf.type = "hidden";
  csrf.name = "csrfmiddlewaretoken";
  csrf.value = CONFIG.csrfToken || "";
  form.append(csrf);

  const btn = document.createElement("button");
  btn.type = "submit";
  btn.className = classe;
  btn.textContent = textoBotao;
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (confirmarMsg && !confirm(confirmarMsg)) {
      e.preventDefault();
    }
  });

  form.append(btn);
  return form;
}

function criarItem(c) {
  const li = el("li", "clinica");
  li.tabIndex = 0;
  li.dataset.numero = c.numero;

  const topo = el("div", "topo");
  topo.insertAdjacentHTML("beforeend", svgPino(c.numero));

  const nome = el("h2", "nome", c.nome);
  const favForm = criarFormPost(
    urlComId(CONFIG.urlFavorita, c.id),
    c.favorita ? "★" : "☆",
    "btn-estrela" + (c.favorita ? " ativa" : "")
  );
  favForm.querySelector("button").title = c.favorita ? "Remover dos favoritos" : "Marcar como favorita";
  favForm.querySelector("button").setAttribute("aria-label", favForm.querySelector("button").title);

  topo.append(nome, favForm);

  const statusSpan = el("span", "status " + (c.aberto ? "aberta" : "fechada"), c.aberto ? "ABERTA" : "FECHADA");

  const acoes = el("div", "clinica-acoes");
  const editarLink = el("a", "acao-link", "Editar");
  editarLink.href = urlComId(CONFIG.urlEditar, c.id);
  editarLink.addEventListener("click", (e) => e.stopPropagation());

  const excluirForm = criarFormPost(
    urlComId(CONFIG.urlExcluir, c.id),
    "Excluir",
    "acao-link acao-excluir",
    `Excluir a clínica "${c.nome}"?`
  );

  acoes.append(editarLink, excluirForm, statusSpan);

  li.append(topo, el("p", "endereco", c.endereco));
  if (c.telefone) li.append(el("p", "distancia", `Tel: ${c.telefone}`));
  if (c.detalhe) li.append(el("p", "distancia", c.detalhe));
  li.append(acoes);

  li.addEventListener("click", () => selecionar(c.numero, false));
  li.addEventListener("keydown", (e) => { if (e.key === "Enter") selecionar(c.numero, false); });
  return li;
}

function selecionar(numero, rolar) {
  selecionada = selecionada === numero && !rolar ? null : numero;
  marcarSelecao();
  if (rolar && selecionada) {
    const li = $lista.querySelector(`.clinica[data-numero="${selecionada}"]`);
    if (li) li.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
}

function marcarSelecao() {
  document.querySelectorAll(".clinica, .pino").forEach((e) =>
    e.classList.toggle("ativa", Number(e.dataset.numero) === selecionada));
}

function svgPino(numero) {
  const texto = numero === "" ? "" :
    `<text x="20" y="23.5" text-anchor="middle" font-size="12" font-weight="700" font-family="Montserrat, Arial, sans-serif" fill="#033960">${numero}</text>`;
  return `<svg viewBox="0 0 40 52" aria-hidden="true"><path d="M20 2C10 2 3 9.5 3 19c0 12 17 29 17 29s17-17 17-29C37 9.5 30 2 20 2z" fill="#d58386" stroke="#033960" stroke-width="3"/><circle cx="20" cy="19" r="9" fill="#fff"/>${texto}</svg>`;
}

function criarVoce() {
  const d = el("div", "voce");
  d.style.left = VOCE.x + "%";
  d.style.top = VOCE.y + "%";
  d.setAttribute("aria-label", "Você está aqui");
  d.title = "Você está aqui";
  d.append(el("span", "voce-texto", "Você está aqui"));
  return d;
}

function normalizar(t) {
  return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

function el(tag, classe, texto) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto) e.textContent = texto;
  return e;
}
