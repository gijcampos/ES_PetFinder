"use strict";

// ===== DADOS FICTÍCIOS =====
// Nomes, endereços, posições e distâncias são inventados, só para demonstrar a tela.
// x e y são porcentagens da imagem do mapa (mapa-campo-mourao.svg, 711 x 523).

const CLINICAS_FICTICIAS = [
  { nome: "Clínica Veterinária Bicho Feliz", endereco: "Av. dos Pioneiros, 1240 - Centro, Campo Mourão - PR, 87300-120",
    aberto: true, favorita: true, x: 46.4, y: 44.9 },
  { nome: "Clínica Veterinária Patas do Campo", endereco: "Av. Ipê Amarelo, 385 - Jardim Primavera, Campo Mourão - PR, 87302-040",
    aberto: false, favorita: false, x: 21.1, y: 22.9 },
  { nome: "Hospital Veterinário Mourão 24h", endereco: "Rod. BR-487, 2100 - Parque Industrial, Campo Mourão - PR, 87309-500",
    aberto: true, favorita: false, x: 78.8, y: 63.1 },
  { nome: "Clínica Veterinária Amigo Fiel", endereco: "Rua Sabiá, 77 - Vila Esperança, Campo Mourão - PR, 87305-210",
    aberto: true, favorita: false, x: 16.9, y: 76.5 },
  { nome: "Clínica Veterinária Lago Azul", endereco: "Rua do Lago, 910 - Jardim Universitário, Campo Mourão - PR, 87303-330",
    aberto: false, favorita: false, x: 84.4, y: 17.6 },
  { nome: "Clínica Veterinária Pet Vida", endereco: "Rua das Hortênsias, 1530 - Jardim das Flores, Campo Mourão - PR, 87306-060",
    aberto: true, favorita: false, x: 61.9, y: 82.2 },
];

// Posição fictícia do usuário no mapa ("Você está aqui").
const VOCE = { x: 42.2, y: 57.4 };

// Escala do mapa: a largura da imagem (711 px) representa 5 km.
const MAPA_LARGURA_PX = 711;
const MAPA_ALTURA_PX = 523;
const METROS_POR_PX = 5000 / MAPA_LARGURA_PX;

// Distância em linha reta até o usuário, arredondada de 50 em 50 m.
// A lista fica ordenada da mais perto para a mais longe, e o número do pino segue essa ordem.
const CLINICAS = CLINICAS_FICTICIAS
  .map((c) => ({ ...c, metros: distanciaAteVoce(c) }))
  .sort((a, b) => a.metros - b.metros)
  .map((c, i) => ({ ...c, numero: i + 1 }));

const $palco = document.getElementById("palco");
const $lista = document.getElementById("lista");
const $form = document.getElementById("busca");
const $texto = document.getElementById("texto-busca");

let selecionada = null;

$palco.append(criarVoce());
desenhar("");

$texto.addEventListener("input", () => desenhar($texto.value));
$form.addEventListener("submit", (e) => { e.preventDefault(); desenhar($texto.value); });

function desenhar(texto) {
  const palavras = normalizar(texto.trim()).split(/\s+/).filter(Boolean);
  const visiveis = CLINICAS.filter((c) => {
    const nome = normalizar(c.nome);
    return palavras.every((p) => nome.includes(p));
  });

  $palco.querySelectorAll(".pino").forEach((p) => p.remove());
  if (!visiveis.some((c) => c.numero === selecionada)) selecionada = null;

  if (!visiveis.length) {
    $lista.replaceChildren(el("li", "aviso", "Nenhuma clínica encontrada com esse nome."));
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

function criarItem(c) {
  const li = el("li", "clinica");
  li.tabIndex = 0;
  li.dataset.numero = c.numero;

  const topo = el("div", "topo");
  topo.insertAdjacentHTML("beforeend", svgPino(""));
  const nome = el("h2", "nome", c.nome);
  if (c.favorita) {
    const estrela = el("span", "estrela", "★");
    estrela.setAttribute("aria-label", "Clínica favorita");
    nome.append(" ", estrela);
  }
  topo.append(nome);

  const aberta = c.aberto;
  li.append(
    topo,
    el("p", "endereco", c.endereco),
    el("p", "distancia", textoDistancia(c.metros)),
    el("span", "status " + (aberta ? "aberta" : "fechada"), aberta ? "ABERTA" : "FECHADA")
  );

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

function distanciaAteVoce(c) {
  const dx = (c.x - VOCE.x) / 100 * MAPA_LARGURA_PX;
  const dy = (c.y - VOCE.y) / 100 * MAPA_ALTURA_PX;
  const metros = Math.hypot(dx, dy) * METROS_POR_PX;
  return Math.max(50, Math.round(metros / 50) * 50);
}

function textoDistancia(m) {
  if (m < 1000) return `Cerca de ${m} m de distância`;
  const km = (m / 1000).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return `Cerca de ${km} km de distância`;
}

function normalizar(t) {
  return t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
}

function el(tag, classe, texto) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto) e.textContent = texto;
  return e;
}