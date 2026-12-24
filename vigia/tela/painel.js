/* O painel: busca o retrato da situação, desenha e responde aos cliques. */
import { $, $$, el, hora, pedir, por, segundos } from "./base.js";
import * as desenho from "./desenho.js";
import { aoSalvar, janelaDaPagina, janelaDosAjustes, janelaDosAvisos, temJanela } from "./janelas.js";

let s = null;                       // último retrato que o vigia mandou
let mudo = false;                   // o vigia parou de responder
let todas = false;                  // mostrar o histórico inteiro de quedas
let conferindo = false;             // a pessoa pediu uma visita a todas agora
let semDica = lembrar("sem-dica");  // ela já dispensou a sugestão de abrir com o Windows
let largura = 600;                  // do gráfico, medida na tela
const abertas = new Set();
const detalhes = new Map();
const tabelas = new Set();
const lab = { host: "", direto: false };

const tema = () => document.documentElement.dataset.tema ?? "";

/** Preferência só deste navegador. Sem permissão para guardar, vale até fechar a aba. */
function lembrar(chave, valor) {
  try {
    if (valor === undefined) return localStorage.getItem(chave);
    if (valor) localStorage.setItem(chave, valor);
    else localStorage.removeItem(chave);
  } catch { /* navegador com armazenamento bloqueado */ }
  return valor;
}

function desenhar() {
  const problemas = s ? desenho.paginasComProblema(s).length : 0, parado = mudo || Boolean(s && desenho.travado(s));
  document.title = parado ? "Vigia parado" : problemas ? `(${problemas}) página${problemas > 1 ? "s" : ""} com problema` : "Vigia de Sites";
  $('link[rel="icon"]').href = parado || problemas ? "icone-fora.svg" : "icone.svg";
  por($("#topo"), desenho.topo(s, tema(), conferindo));
  if (!s) return por($("#faixas"), mudo ? desenho.faixas({ problemas: [] }, true) : []);
  const palco = $("#palco"), demo = s.demonstracao;
  document.body.dataset.modo = !s.sites.length ? "vazio" : demo ? "demonstracao" : "";
  document.body.toggleAttribute("data-parado", parado);
  por($("#faixas"), desenho.faixas(s, mudo, semDica));
  if (!s.sites.length) por(palco, desenho.vazio());
  else {
    por(palco, demo && desenho.laboratorio(s, lab.host, lab.direto),
      el("div.meio", null, demo && el("div.titulo", null, el("h2", null, "2. O vigia percebe")), desenho.geral(s, parado), desenho.paginas(s, abertas, detalhes, largura, tabelas), desenho.quedas(s, todas)),
      desenho.mensagens(s));
  }
  por($("#pe"), desenho.pe(s));
  for (const x of $$("[data-peso]")) x.style.flexGrow = x.dataset.peso;
  marcarTempo();
  const figura = $(".detalhe figure"), medida = figura?.clientWidth;
  if (medida && Math.abs(medida - largura) > 1) {
    largura = medida;
    desenhar();
  }
}

function marcarTempo() {
  const pulso = $("#pulso");
  if (s && pulso) pulso.textContent = mudo ? "Sem resposta" : desenho.pulso(s, Date.now() / 1000);
}

async function buscarDetalhe(id) {
  try {
    const d = await pedir(`/api/site?id=${encodeURIComponent(id)}`);
    if (d.leituras) detalhes.set(id, d);
  } catch { /* a faixa de "sem resposta" já conta o que houve */ }
}

async function buscar() {
  try {
    const novo = await pedir("/api/situacao");
    if (s && novo.processo !== s.processo && !temJanela()) return location.reload();
    const mudou = p => { const antes = s?.sites.find(x => x.id === p.id); return !antes || antes.ultima !== p.ultima; };
    const buscarDe = novo.sites.filter(p => abertas.has(p.id) && (mudou(p) || !detalhes.has(p.id)));
    s = novo;
    mudo = false;
    conferindo &&= s.sites.some(p => p.visitando);
    await Promise.all(buscarDe.map(p => buscarDetalhe(p.id)));
  } catch (erro) {
    mudo = Boolean(erro.semResposta);
  }
  desenhar();
  return s;
}

let proxima = 0;
async function ronda() {
  clearTimeout(proxima);
  await buscar();
  const agitado = s?.sites.some(p => p.visitando || p.estado === "conferindo" || p.estado === "esperando");
  proxima = setTimeout(ronda, s?.demonstracao ? 700 : document.hidden ? 15000 : agitado ? 2000 : 5000);
}

/* ------------------------------------------------------------------ cliques */

let some = 0;
function recado(texto) {
  const r = $("#recado");
  r.textContent = texto;
  r.hidden = false;
  clearTimeout(some);
  some = setTimeout(() => { r.hidden = true; }, 6000);
}

const alternar = (conjunto, id) => conjunto.delete(id) || conjunto.add(id);
const site = id => s.sites.find(p => p.id === id);

const ACOES = {
  async abrir(id) {
    alternar(abertas, id);
    if (abertas.has(id) && !detalhes.has(id)) await buscarDetalhe(id);
  },
  tabela: id => { alternar(tabelas, id); },
  todas: () => { todas = !todas; },
  tema() {
    const ordem = ["", "claro", "escuro"], novo = ordem[(ordem.indexOf(tema()) + 1) % 3];
    if (novo) document.documentElement.dataset.tema = novo;
    else delete document.documentElement.dataset.tema;
    lembrar("tema", novo);
  },
  "sem-dica": () => { semDica = lembrar("sem-dica", "sim"); },
  inicio: async () => { await pedir("/api/inicio", { ligar: true }); recado("Pronto. Quando o computador ligar, eu ligo junto."); await buscar(); },
  nova: () => janelaDaPagina(s),
  editar: id => janelaDaPagina(s, site(id)),
  avisos: () => janelaDosAvisos(s),
  ajustes: () => janelaDosAjustes(s),
  async conferir(id) {
    conferindo = !id;
    desenhar();
    await pedir("/api/conferir", { id: id ?? "" });
    setTimeout(ronda, 700);           // o vigia leva até meio segundo para começar
  },
  normal: async id => { await pedir("/api/site/normal", { id }); recado("Combinado. Não aviso mais sobre isto nesta página."); await buscar(); },
  ligar: async id => { await pedir("/api/site/ligar", { id, ligado: !site(id).ligado }); await buscar(); },
  demonstracao: async () => { open((await pedir("/api/demonstracao", {})).endereco, "_blank", "noopener"); },
  mexer: async id => { const [host, como] = id.split("|"); await pedir("/api/mexer", { host, como }); await buscar(); },
  chegada: id => { lab.direto = id === "direto"; },
};

document.addEventListener("click", async e => {
  const b = e.target.closest("button[data-acao]");
  const acao = b && ACOES[b.dataset.acao];
  if (!acao) return;
  try {
    await acao(b.dataset.id);
    desenhar();
  } catch (erro) {
    recado(erro.message);
  }
});
document.addEventListener("change", e => {
  if (e.target.dataset.acao === "escolher") {
    lab.host = e.target.value;
    desenhar();
  }
});
document.addEventListener("submit", e => {
  e.preventDefault();
  if (e.target.dataset.acao === "primeira") janelaDaPagina(s, null, new FormData(e.target).get("endereco").trim());
});

/* ------------------------------------------------------------------ dica ao passar o mouse */

const dica = $("#dica");

function apontar(e) {
  const alvo = e.target.closest?.("[data-dica], [data-tira], [data-dias], [data-grafico]");
  let texto = "";
  for (const m of $$(".mira.vista")) if (m.parentNode !== alvo) m.classList.remove("vista");
  if (alvo && s) {
    const caixa = alvo.getBoundingClientRect(), parte = Math.min(0.9999, Math.max(0, (e.clientX - caixa.left) / caixa.width));
    if (alvo.dataset.dica) texto = alvo.dataset.dica;
    else if (alvo.dataset.tira) {
      const p = site(alvo.dataset.tira);
      texto = p ? desenho.dicaDaTira(p, Math.floor(parte * p.horas.length), s.agora) : "";
    } else if (alvo.dataset.dias) {
      const d = detalhes.get(alvo.dataset.dias);
      texto = d ? desenho.dicaDoDia(d.dias[Math.floor(parte * d.dias.length)]) : "";
    } else texto = mirar(alvo, parte * caixa.width, caixa.width);
  }
  dica.hidden = !texto;
  if (!texto) return;
  dica.textContent = texto;
  const x = Math.min(innerWidth - dica.offsetWidth - 8, Math.max(8, e.clientX - dica.offsetWidth / 2));
  const y = e.clientY - dica.offsetHeight - 14;
  dica.style.transform = `translate(${x}px, ${y < 8 ? e.clientY + 20 : y}px)`;
}

function mirar(svg, x, tamanho) {
  const d = detalhes.get(svg.dataset.grafico);
  if (!d) return "";
  const m = desenho.escalas(d, s.agora, tamanho);
  const l = m.boas.reduce((a, b) => !a || Math.abs(m.x(b.ts) - x) < Math.abs(m.x(a.ts) - x) ? b : a, null);
  if (!l) return "";
  const [linha, ponto] = $$(".mira", svg);
  for (const k of ["x1", "x2"]) linha.setAttribute(k, m.x(l.ts));
  ponto.setAttribute("cx", m.x(l.ts));
  ponto.setAttribute("cy", m.y(l.ms));
  linha.classList.add("vista");
  ponto.classList.add("vista");
  return `${segundos(l.ms)}\n${hora(l.ts)}`;
}

document.addEventListener("pointermove", apontar);
document.addEventListener("pointerdown", apontar);
document.addEventListener("pointerleave", () => { dica.hidden = true; });
document.addEventListener("scroll", () => { dica.hidden = true; }, { passive: true });
document.addEventListener("visibilitychange", () => { if (!document.hidden) ronda(); });
addEventListener("resize", () => { if (s) desenhar(); });
aoSalvar(buscar);
setInterval(marcarTempo, 1000);
ronda();
