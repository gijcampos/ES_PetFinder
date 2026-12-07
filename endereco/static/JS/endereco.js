
    const lerJSON = (id) => JSON.parse(document.getElementById(id).textContent);
    const paraTela = (e) => e && { ...e, estado: ESTADOS[e.uf] || e.uf };

    const Dados = {
      async obter() {
        return paraTela(lerJSON("endereco-salvo"));
      },
      async salvar(endereco) {
        f.cep.value = soDigitos(endereco.cep);   // o banco guarda só os 8 dígitos
        f.estado.value = endereco.uf;            // e a sigla do estado
        form.submit();
      },
      async excluir() {
        document.getElementById("form-excluir").submit();
      }
    };

    //if (!Dados.chave()) location.replace("tela_login.html");

    /* ---------- Constantes e utilitários ---------- */
    const ESTADOS = { AC:"Acre", AL:"Alagoas", AP:"Amapá", AM:"Amazonas", BA:"Bahia", CE:"Ceará", DF:"Distrito Federal", ES:"Espírito Santo", GO:"Goiás", MA:"Maranhão", MT:"Mato Grosso", MS:"Mato Grosso do Sul", MG:"Minas Gerais", PA:"Pará", PB:"Paraíba", PR:"Paraná", PE:"Pernambuco", PI:"Piauí", RJ:"Rio de Janeiro", RN:"Rio Grande do Norte", RS:"Rio Grande do Sul", RO:"Rondônia", RR:"Roraima", SC:"Santa Catarina", SP:"São Paulo", SE:"Sergipe", TO:"Tocantins" };
    const CAMPOS = ["cep", "rua", "numero", "bairro", "cidade", "estado"];
    const OBRIGATORIO = "Este campo é obrigatório.";
    const semAcento = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    const soDigitos = (s) => s.replace(/\D/g, "");
    const ufDe = (texto) => {
      const t = semAcento(texto);
      return Object.keys(ESTADOS).find((uf) => uf.toLowerCase() === t || semAcento(ESTADOS[uf]) === t) || null;
    };

    const form = document.getElementById("form-endereco");
    const f = form.elements;
    let endereco = null;     // endereço salvo (ou null)
    let modo = "cadastro";   // "cadastro" | "visualizar" | "editar"
    let cepCache = { cep: null, res: null };

    document.getElementById("lista-estados").innerHTML = Object.values(ESTADOS).map((n) => `<option value="${n}">`).join("");

    const params = new URLSearchParams(location.search);
    if (params.has("id")) document.getElementById("voltar").href += "?id=" + encodeURIComponent(params.get("id"));

    function mensagem(campo, texto, invalido = true) {
      const el = f[campo];
      el.classList.toggle("invalido", Boolean(texto) && invalido);
      el.setAttribute("aria-invalid", texto && invalido ? "true" : "false");
      document.getElementById("erro-" + campo).textContent = texto || "";
    }
    const limparErros = () => CAMPOS.forEach((c) => mensagem(c, ""));

    /* ---------- Modal (Figma 4.1 a 4.4) ---------- */
    function abrirModal({ titulo, texto, botoes = [], pequeno = false, aoFechar }) {
      const retorno = document.activeElement;
      const fundo = document.createElement("div");
      fundo.className = "fundo-modal";
      fundo.innerHTML = `<div class="modal ${pequeno ? "pequeno" : ""}" role="dialog" aria-modal="true" aria-labelledby="modal-titulo">
        <button class="fechar" type="button" aria-label="Fechar">X</button>
        <h2 id="modal-titulo"></h2><p></p><div class="botoes" hidden></div></div>`;
      fundo.querySelector("h2").textContent = titulo;
      fundo.querySelector("p").textContent = texto;

      function fechar(chamar = true) {
        fundo.remove();
        document.removeEventListener("keydown", teclas);
        if (retorno && retorno.focus) retorno.focus();
        if (chamar && aoFechar) aoFechar();
      }
      function teclas(e) {
        if (e.key === "Escape") return fechar();
        if (e.key !== "Tab") return;
        const itens = [...fundo.querySelectorAll("button")];
        const i = itens.indexOf(document.activeElement);
        if (e.shiftKey && i <= 0) { e.preventDefault(); itens[itens.length - 1].focus(); }
        else if (!e.shiftKey && i === itens.length - 1) { e.preventDefault(); itens[0].focus(); }
      }
      fundo.querySelector(".fechar").addEventListener("click", () => fechar());

      const area = fundo.querySelector(".botoes");
      botoes.forEach((b) => {
        const el = document.createElement("button");
        el.type = "button"; el.className = "botao " + b.cor; el.textContent = b.rotulo;
        el.addEventListener("click", () => { fechar(false); if (b.acao) b.acao(); });
        el.dataset.padrao = b.padrao ? "1" : "";
        area.appendChild(el);
      });
      area.hidden = botoes.length === 0;

      document.body.appendChild(fundo);
      document.addEventListener("keydown", teclas);
      (fundo.querySelector('[data-padrao="1"]') || fundo.querySelector(".fechar")).focus();
    }

    /* ---------- Modos da tela ---------- */
    function setModo(m) {
      modo = m;
      const ler = m === "visualizar";
      CAMPOS.forEach((c) => { f[c].disabled = ler; });
      document.getElementById("acoes-vista").hidden = !ler;
      document.getElementById("acoes-form").hidden = ler;
    }
    function preencher(e) {
      CAMPOS.forEach((c) => { f[c].value = e ? e[c] : ""; });
      limparErros();
    }

    /* ---------- CEP: consulta ViaCEP e preenchimento automático ---------- */
    async function consultarCep(cep) {
      if (cepCache.cep === cep) return cepCache.res;
      let res;
      try {
        const r = await fetch(`https://viacep.com.br/ws/${cep}/json/`);
        if (r.status === 400) res = { ok: false, motivo: "invalido" };
        else if (!r.ok) res = { ok: false, motivo: "rede" };
        else {
          const d = await r.json();
          res = d.erro ? { ok: false, motivo: "invalido" } : { ok: true, dados: d };
        }
      } catch { res = { ok: false, motivo: "rede" }; }
      if (res.motivo !== "rede") cepCache = { cep, res };
      return res;
    }

    async function buscarCep() {
      const cep = soDigitos(f.cep.value);
      if (cep.length !== 8) return;
      mensagem("cep", "Buscando CEP…", false);
      const res = await consultarCep(cep);
      if (soDigitos(f.cep.value) !== cep) return;   // o usuário mudou o CEP enquanto buscava
      if (res.ok) {
        const d = res.dados;
        f.rua.value = d.logradouro || ""; f.bairro.value = d.bairro || "";
        f.cidade.value = d.localidade || ""; f.estado.value = ESTADOS[d.uf] || d.uf || "";
        CAMPOS.forEach((c) => mensagem(c, ""));
        (f.rua.value ? f.numero : f.rua).focus();
      } else if (res.motivo === "invalido") {
        mensagem("cep", "CEP inválido.");
      } else {
        mensagem("cep", "Não foi possível consultar o CEP agora. Preencha os campos manualmente.", false);
      }
    }

    f.cep.addEventListener("input", () => {   // máscara 00000-000
      const d = soDigitos(f.cep.value).slice(0, 8);
      f.cep.value = d.length > 5 ? d.slice(0, 5) + "-" + d.slice(5) : d;
      mensagem("cep", "");
      if (d.length === 8) buscarCep();
    });
    f.cep.addEventListener("blur", () => { if (soDigitos(f.cep.value).length === 8) buscarCep(); });

    /* ---------- Validação ---------- */
    async function validar() {
      let enderecoInvalido = false;
      CAMPOS.forEach((c) => { if (!f[c].value.trim()) mensagem(c, OBRIGATORIO); else if (c !== "cep") mensagem(c, ""); });

      const cep = soDigitos(f.cep.value);
      let uf = null;
      if (f.estado.value.trim()) {
        uf = ufDe(f.estado.value);
        if (!uf) { mensagem("estado", "Informe um estado válido."); enderecoInvalido = true; }
      }
      if (f.numero.value.trim() && !/^[0-9A-Za-z\/\- ]{1,10}$/.test(f.numero.value.trim())) mensagem("numero", "Informe um número válido ou S/N.");

      if (f.cep.value.trim()) {
        if (cep.length !== 8) { mensagem("cep", "CEP inválido."); enderecoInvalido = true; }
        else {
          const res = await consultarCep(cep);
          if (res.ok) {   // confere cidade e estado com o CEP
            mensagem("cep", "");
            if (f.cidade.value.trim() && semAcento(f.cidade.value) !== semAcento(res.dados.localidade || "")) { mensagem("cidade", "A cidade não confere com o CEP."); enderecoInvalido = true; }
            if (uf && uf !== res.dados.uf) { mensagem("estado", "O estado não confere com o CEP."); enderecoInvalido = true; }
          } else if (res.motivo === "invalido") { mensagem("cep", "CEP inválido."); enderecoInvalido = true; }
          else mensagem("cep", "");   // sem internet: não dá para conferir, segue com os dados digitados
        }
      }

      const primeiro = form.querySelector(".invalido");
      if (!primeiro) return { ok: true, uf };
      if (enderecoInvalido) abrirModal({ titulo: "ERRO", texto: "Endereço inválido!", aoFechar: () => primeiro.focus() });
      else primeiro.focus();
      return { ok: false };
    }

    /* ---------- Ações ---------- */
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("btn-salvar");
      btn.disabled = true;
      try {
        const v = await validar();
        if (!v.ok) return;
        await Dados.salvar({
          cep: f.cep.value.trim(), rua: f.rua.value.trim(), numero: f.numero.value.trim(),
          bairro: f.bairro.value.trim(), cidade: f.cidade.value.trim(),
          estado: ESTADOS[v.uf], uf: v.uf
        });
      } finally { btn.disabled = false; }
    });

    document.getElementById("btn-cancelar").addEventListener("click", () => {
      if (modo === "editar") { preencher(endereco); setModo("visualizar"); document.getElementById("btn-editar").focus(); }
      else { preencher(null); f.cep.focus(); }
    });
    document.getElementById("btn-editar").addEventListener("click", () => { setModo("editar"); f.cep.focus(); });
    document.getElementById("btn-excluir").addEventListener("click", () => {
      abrirModal({
        titulo: "Atenção!", texto: "Você tem certeza que deseja excluir esse endereço?", pequeno: true,
        botoes: [
          { rotulo: "Sim", cor: "verde", acao: async () => {
            await Dados.excluir();
          } },
          { rotulo: "Não", cor: "vermelho", padrao: true }
        ]
      });
    });

    /* ---------- Início ---------- */
    (async () => {
      endereco = await Dados.obter();
      const enviado = paraTela(lerJSON("endereco-enviado"));
      const erros = lerJSON("erros-servidor");

      if (enviado) {   // o Django recusou o envio: volta com o que foi digitado e mostra os erros
        preencher(enviado);
        setModo(endereco ? "editar" : "cadastro");
        Object.entries(erros).forEach(([campo, textos]) => {
          const c = campo === "logradouro" ? "rua" : campo;
          if (CAMPOS.includes(c)) mensagem(c, textos.join(" "));
          else abrirModal({ titulo: "ERRO", texto: textos.join(" ") });
        });
      } else if (endereco) { preencher(endereco); setModo("visualizar"); }
      else setModo("cadastro");

      lerJSON("mensagens").forEach((m) =>
        abrirModal({ titulo: m.tipo === "success" ? "Parabéns!" : "Atenção!", texto: m.texto }));
    })();
