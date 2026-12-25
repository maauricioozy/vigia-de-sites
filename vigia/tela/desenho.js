/* Transforma em tela o retrato que o vigia manda. Aqui nada guarda estado: quem lembra o que está aberto é o painel.js. */
import { contar, data, dia, dinheiro, duracao, el, ha, hora, porcento, quando, segundos } from "./base.js";

const ESTADO = {
  ok: ["No ar", "bom", "certo"],
  conferindo: ["Conferindo de novo", "atencao", "girando"],
  esperando: ["Primeira visita", "mudo", "girando"],
  fora: ["Fora do ar", "ruim", "errado"],
  quebrada: ["Quebrada", "ruim", "errado"],
  bloqueada: ["Sem conferir", "mudo", "duvida"],
  lenta: ["Lenta", "atencao", "relogio"],
  atencao: ["Atenção", "atencao", "aviso"],
  pausada: ["Pausada", "mudo", "pausa"],
};
const TRACO = {
  certo: "M5.5 10.4l3 3L14.6 7", errado: "M6.6 6.6l6.8 6.8M13.4 6.6l-6.8 6.8", aviso: "M10 5.6v5M10 14.2v.1", relogio: "M10 5.8V10l2.7 1.8",
  duvida: "M7.9 8a2.2 2.2 0 1 1 3.2 2c-.8.4-1.1.9-1.1 1.6M10 14.3v.1", pausa: "M8 7v6M12 7v6", girando: "M10 3.2A6.8 6.8 0 1 1 3.2 10",
  calendario: "M4.2 5.4h11.6v10.8H4.2zM4.2 8.8h11.6M7.4 3.6v3.2M12.6 3.6v3.2", alerta: "M10 3.4l7.2 12.8H2.8zM10 8.2v3.6M10 13.9v.1",
  seta: "M5.5 7.8L10 12.2l4.5-4.4", mais: "M10 4.5v11M4.5 10h11", fechar: "M5.5 5.5l9 9M14.5 5.5l-9 9",
  sol: "M10 6.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 0 0 0-6.8M10 2.4v1.4M10 16.2v1.4M2.4 10h1.4M16.2 10h1.4M4.6 4.6l1 1M14.4 14.4l1 1M4.6 15.4l1-1M14.4 5.6l1-1",
  lua: "M15.8 11.9A6.4 6.4 0 0 1 8.1 4.2a6.4 6.4 0 1 0 7.7 7.7", computador: "M3.5 4.5h13v8.6h-13zM7.5 16h5M10 13.2V16",
};

export const icone = nome => el("svg.icone", { viewBox: "0 0 20 20", "aria-hidden": "true", "data-i": nome }, el("path", { d: TRACO[nome] }));
export const botao = (rotulo, acao, mais = {}) => el(`button${mais.classe ? "." + mais.classe : ""}`, { type: "button", "data-acao": acao, "data-id": mais.id, disabled: mais.parado, title: mais.titulo },
  mais.icone && icone(mais.icone), rotulo);
const selo = (tom, nome) => el("span.selo", { "data-tom": tom, "aria-hidden": "true" }, icone(nome));
const curto = endereco => endereco.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
const ruim = p => p.ligado && (p.estado === "fora" || p.estado === "quebrada");
const comVerba = p => p.ligado && p.anuncio !== "nao" && p.verba_por_dia > 0;

export const paginasComProblema = s => s.sites.filter(ruim);

export function estadoDe(p) {
  const [rotulo, tom, nome] = ESTADO[p.ligado ? p.estado : "pausada"];
  if (p.voltando) return { rotulo: "Voltando", tom, nome: "girando" };
  return { rotulo: p.instavel ? "Cai e volta" : rotulo, tom, nome };
}

/* ------------------------------------------------------------------ topo e faixas */

const TEMA = { "": ["computador", "Tema do computador"], claro: ["sol", "Tema claro"], escuro: ["lua", "Tema escuro"] };

export function topo(s, tema, conferindo) {
  const demo = s?.demonstracao;
  return [
    el("a.marca", { href: "/", "aria-label": "Vigia de Sites" }, el("strong", null, "Vigia de Sites"), el("i")),
    el("span#pulso.pulso", { id: "pulso" }),
    el("nav", null,
      s && s.sites.some(p => p.ligado) && !demo && botao(conferindo ? "Conferindo" : "Conferir agora", "conferir", { parado: conferindo }),
      s && !demo && botao("Avisos", "avisos"),
      s && !demo && botao("Ajustes", "ajustes"),
      el("button.quieto", { type: "button", "data-acao": "tema", title: TEMA[tema][1], "aria-label": `${TEMA[tema][1]}. Trocar` }, icone(TEMA[tema][0])),
      s && s.sites.length > 0 && !demo && botao("Adicionar página", "nova", { classe: "principal", icone: "mais" })),
  ];
}

export function pulso(s, agora) {
  if (!s.sites.some(p => p.ligado)) return "";
  if (!s.ultima_leitura) return "Fazendo a primeira visita";
  return `Última visita ${ha(Math.max(0, agora - s.ultima_leitura))}`;
}

/** O programa responde, mas a parte que visita as páginas parou. */
export const travado = s => s.parado_ha > 90;

const faixa = (nivel, texto, ...resto) => el("div.faixa", { "data-k": texto, "data-nivel": nivel }, icone(nivel === "dica" ? "computador" : "alerta"), el("p", null, texto), ...resto);

export function faixas(s, mudo, semDica) {
  if (mudo) {
    return [faixa("grave", "O vigia não está respondendo, então ninguém está conferindo as páginas. Abra o programa de novo. Esta tela volta sozinha.")];
  }
  const lista = s.problemas.map(p => faixa(p.nivel, p.texto, p.acao && botao(s.avisos.length ? "Ver avisos" : "Escolher onde receber", p.acao)));
  if (travado(s)) lista.push(faixa("grave", "O vigia travou e parou de visitar as páginas. Desligue em Ajustes e abra de novo."));
  if (!lista.length && !semDica && !s.demonstracao && s.sites.length && s.inicio.como === "botao" && !s.inicio.ligado) {
    lista.push(faixa("dica", "Se este computador reiniciar, eu não volto sozinho.", botao("Abrir junto com o Windows", "inicio"), botao("Agora não", "sem-dica", { classe: "quieto" })));
  }
  return lista;
}

/* ------------------------------------------------------------------ situação geral */

const nomes = lista => lista.length <= 3 ? lista.map(p => p.nome).join(", ").replace(/, ([^,]*)$/, " e $1")
  : `${lista.slice(0, 2).map(p => p.nome).join(", ")} e mais ${lista.length - 2}`;

function manchete(s, parado) {
  if (parado) return ["mudo", "duvida", "Sem notícia das páginas", s.ultima_leitura ? `A última visita foi ${quando(s.ultima_leitura, Date.now() / 1000).replace(/^(?=\d\d:)/, "às ").replace(/^(?=\d\d\/)/, "em ")}. O que aparece abaixo é de antes disso.` : "Nenhuma visita foi feita ainda."];
  const r = s.resumo, fora = paginasComProblema(s), duvida = s.sites.filter(p => p.ligado && p.estado === "conferindo");
  if (fora.length === 1) {
    return ["ruim", "errado", `${fora[0].nome}: ${estadoDe(fora[0]).rotulo.toLowerCase()}`, `Desde ${quando(fora[0].desde, s.agora)}. ${fora[0].frase}`];
  }
  if (fora.length) return ["ruim", "errado", `${fora.length} páginas com problema`, `${nomes(fora)}.`];
  if (duvida.length) {
    return ["atencao", "girando", duvida.length === 1 ? "Uma página falhou" : `${duvida.length} páginas falharam`,
      `${nomes(duvida)}. Estou conferindo de novo antes de avisar.`];
  }
  if (!r.total) return ["mudo", "pausa", "Tudo pausado", "Nenhuma página está sendo conferida."];
  const novas = s.sites.filter(p => p.ligado && p.estado === "esperando").length;
  if (novas) {
    return ["mudo", "girando", "Fazendo a primeira visita",
      novas === r.total ? "O resultado aparece em alguns segundos." : `Já conferi ${r.total - novas} de ${contar(r.total, "página", "páginas")}, e nada fora do ar.`];
  }
  const anuncio = s.sites.filter(p => p.ligado && p.anuncio !== "nao").length;
  const ressalvas = [r.atencao && contar(r.atencao, "pede atenção", "pedem atenção"), r.sem_conferir && contar(r.sem_conferir, "não me deixa conferir", "não me deixam conferir")].filter(Boolean);
  return ["bom", "certo", ressalvas.length ? "Nada fora do ar" : "Tudo no ar",
    ressalvas.length ? `De ${contar(r.total, "página", "páginas")}, ${ressalvas.join(" e ")}.` : `${contar(r.total, "página conferida", "páginas conferidas")}${anuncio ? `, ${anuncio} com anúncio` : ""}.`];
}

/** Para onde a verba do dia está indo: um pedaço por página, do tamanho da verba dela. */
function verba(s) {
  const lista = s.sites.filter(comVerba);
  if (!lista.length) return null;
  return el("div.verbas", { role: "img", "aria-label": lista.map(p => `${p.nome}: ${dinheiro(p.verba_por_dia, s.moeda)}, ${estadoDe(p).rotulo.toLowerCase()}`).join("; ") },
    lista.map(p => el("i", { "data-k": p.id, "data-tom": estadoDe(p).tom, "data-peso": p.verba_por_dia, "data-dica": `${p.nome}\n${dinheiro(p.verba_por_dia, s.moeda)} por dia. ${estadoDe(p).rotulo}.` })));
}

export function geral(s, parado) {
  const [tom, nome, titulo, resto] = manchete(s, parado), r = s.resumo;
  const risco = r.verba_em_risco > 0, abrindo = s.sites.filter(comVerba).every(p => ["ok", "lenta", "atencao"].includes(p.estado));
  return el("section.geral", { "data-tom": tom, "aria-live": "polite" },
    el("div.manchete", null, selo(tom, nome), el("div", null, el("h2", null, titulo), el("p", null, resto))),
    r.verba_total > 0 && !parado ? el("div.numero", null, el("strong", null, dinheiro(risco ? r.verba_em_risco : r.verba_total, s.moeda)), el("span", null, " por dia"),
      el("p", null, risco ? "de anúncio levando gente para página com problema" : abrindo ? "de anúncio em páginas que estão abrindo" : "de anúncio nas páginas que eu vigio")) : null,
    !parado && verba(s));
}

/* ------------------------------------------------------------------ páginas */

const TIRA = [["queda", "página com problema"], ["bloqueio", "sem conseguir conferir"], ["lentidao", "lentidão"], ["atencao", "atenção"], ["piscou", "falha curta"], ["ok", "no ar"], ["vazio", "sem visita"]];
const LEGENDA = [["ok", "no ar"], ["atencao", "atenção"], ["bloqueio", "sem conseguir conferir"], ["queda", "página com problema"]];

/** Vinte e quatro horas em 48 barras. Problema é mais alto, além de ter outra cor. */
function tira(p) {
  const n = p.horas.length;
  const alto = q => q === "ok" ? 14 : q === "vazio" ? 4 : q === "piscou" ? 18 : 24;
  return el("svg.tira", { viewBox: `0 0 ${n * 6 - 2} 24`, preserveAspectRatio: "none", "data-tira": p.id, role: "img", "aria-label": `Últimas 24 horas de ${p.nome}` },
    TIRA.map(([q]) => {
      const d = p.horas.map((h, i) => h === q ? `M${i * 6} 24v-${alto(q)}h4v${alto(q)}z` : "").join("");
      return d && el("path", { "data-q": q, d });
    }));
}

export function dicaDaTira(p, i, agora) {
  const passo = 1800, inicio = (Math.floor(agora / passo) + 1 - p.horas.length + i) * passo;
  return `${hora(inicio)} a ${hora(Math.min(inicio + passo, agora))}\n${TIRA.find(([q]) => q === p.horas[i])[1]}`;
}

function vencimento(tipo, v) {
  const oque = tipo === "certificado" ? "Certificado" : "Domínio";
  if (v.falta < 0) return `${oque} vencido há ${contar(-v.falta, "dia", "dias")}`;
  return `${oque} vence ${v.falta === 0 ? "hoje" : v.falta === 1 ? "amanhã" : `em ${v.falta} dias`}`;
}

const medida = (valor, nome) => el("span.medida", null, el("b", null, valor), el("small", null, nome));

export function pagina(p, s, aberta, d, largura, emTabela) {
  const e = estadoDe(p);
  const perto = Object.entries(p.validades).filter(([, v]) => v.vence && (v.perto || v.falta < 0));
  return el("li.pagina", { "data-k": p.id, "data-tom": e.tom, "data-visitando": p.visitando },
    el("button.linha", { type: "button", "data-acao": "abrir", "data-id": p.id, "aria-expanded": String(aberta) },
      selo(e.tom, e.nome),
      el("span.quem", null, el("strong", null, p.nome), el("small", null, p.ligado && p.estado === "ok" ? curto(p.endereco) : [el("em", null, e.rotulo), ` ${curto(p.endereco)}`])),
      tira(p),
      p.ms && p.ligado && !ruim(p) ? medida(segundos(p.ms), "resposta") : el("span.medida"),
      medida(p.anuncio === "nao" ? "" : p.verba_por_dia ? dinheiro(p.verba_por_dia, s.moeda) : "", p.anuncio === "nao" ? "sem anúncio" : p.verba_por_dia ? "por dia" : "com anúncio"),
      icone("seta")),
    p.ligado && p.frase && el("div.motivo", null,
      el("p", null, el("strong", null, p.frase), " ", p.estado === "conferindo" ? "Estou conferindo de novo antes de avisar." : p.dica),
      p.so_para && el("p", null, s.frases.so_para[p.so_para]),
      p.estado !== "conferindo" && el("p.fraco", null, `Desde ${quando(p.desde, s.agora)}, há ${duracao(s.agora - p.desde)}.`)),
    p.ligado && perto.length > 0 && el("ul.vencendo", null, perto.map(([tipo, v]) => el("li", null, icone("calendario"), vencimento(tipo, v)))),
    p.erro_do_vigia && el("p.motivo", null, `O vigia tropeçou ao conferir esta página: ${p.erro_do_vigia}`),
    aberta && detalhe(p, s, d, largura, emTabela));
}

/** Quem precisa de você vem primeiro. Suspeita ainda não muda ninguém de lugar, porque quase sempre passa sozinha. */
const vez = p => !p.ligado ? 4 : ruim(p) ? 0 : p.estado === "lenta" || p.estado === "atencao" ? 1 : p.estado === "bloqueada" ? 2 : 3;

export function paginas(s, abertas, detalhes, largura, tabelas) {
  const bloqueio = s.sites.some(p => p.horas.includes("bloqueio"));
  return el("section.paginas", null,
    el("div.titulo", null, el("h2", null, "Páginas"),
      el("ul.legenda", { "aria-label": "Cores das últimas 24 horas" }, el("li", null, "24 horas:"),
        LEGENDA.filter(([q]) => q !== "bloqueio" || bloqueio).map(([q, nome]) => el("li", { "data-q": q }, el("i"), nome)))),
    el("ul.lista", null, s.sites.toSorted((a, b) => vez(a) - vez(b)).map(p => pagina(p, s, abertas.has(p.id), detalhes.get(p.id), largura, tabelas.has(p.id)))));
}

/* ------------------------------------------------------------------ detalhe de uma página */

const EMBAIXO = 22, EM_CIMA = 10, NA_ESQUERDA = 42, ALTURA = 156;
const teto = v => [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40, 60].find(n => n >= v) ?? 60;

export function escalas(d, agora, largura) {
  const boas = d.leituras.filter(l => l.grupo !== "queda");
  const maximo = teto(Math.max(1000, ...boas.map(l => l.ms)) / 1000);
  const inicio = agora - 86400;
  return { boas, maximo, inicio, x: ts => NA_ESQUERDA + (ts - inicio) / 86400 * (largura - NA_ESQUERDA - 4),
    y: ms => EM_CIMA + (1 - ms / 1000 / maximo) * (ALTURA - EM_CIMA - EMBAIXO) };
}

/** Tempo de resposta em 24 horas. A linha se interrompe durante uma queda, que aparece como faixa. */
function grafico(p, s, d, largura) {
  const { boas, maximo, inicio, x, y } = escalas(d, s.agora, largura);
  const quedas = s.incidentes.filter(i => i.site === p.id && i.grupo === "queda" && (i.fim ?? s.agora) > inicio);
  let linha = "", antes = null;
  for (const l of boas) {
    const junto = antes && l.ts - antes < 3600 && !quedas.some(q => q.inicio <= l.ts && (q.fim ?? s.agora) >= antes);
    linha += `${junto ? "L" : "M"}${x(l.ts).toFixed(1)} ${y(l.ms).toFixed(1)}`;
    antes = l.ts;
  }
  const horas = [];
  const primeira = new Date(inicio * 1000);
  primeira.setHours(primeira.getHours() + 1, 0, 0, 0);
  for (let t = primeira.getTime() / 1000; t < s.agora; t += 3600) if (new Date(t * 1000).getHours() % (largura < 460 ? 6 : 3) === 0) horas.push(t);
  const base = y(0);
  return el("svg.grafico", { viewBox: `0 0 ${largura} ${ALTURA}`, height: ALTURA, "data-grafico": p.id, role: "img", "aria-label": `Tempo de resposta de ${p.nome} nas últimas 24 horas` },
    [0, maximo / 2, maximo].map(v => el("g", null, el("line.grade", { x1: NA_ESQUERDA, x2: largura - 4, y1: y(v * 1000), y2: y(v * 1000) }),
      el("text", { x: NA_ESQUERDA - 8, y: y(v * 1000) + 4, "text-anchor": "end" }, `${v.toLocaleString("pt-BR")} s`))),
    horas.map(t => el("text", { x: x(t), y: ALTURA - 5, "text-anchor": "middle" }, `${new Date(t * 1000).getHours()}h`)),
    quedas.map(q => el("rect.queda", { x: x(Math.max(q.inicio, inicio)), y: EM_CIMA, width: Math.max(2, x(q.fim ?? s.agora) - x(Math.max(q.inicio, inicio))), height: base - EM_CIMA })),
    linha && el("path.linha-do-tempo", { d: linha }),
    el("line.mira", { y1: EM_CIMA, y2: base }), el("circle.mira", { r: 4 }));
}

/** Os mesmos números do gráfico, hora a hora, para quem prefere ler ou usa leitor de tela. */
function tabela(d) {
  const horas = new Map();
  for (const l of d.leituras) {
    const k = Math.floor(l.ts / 3600) * 3600;
    if (!horas.has(k)) horas.set(k, []);
    horas.get(k).push(l);
  }
  return el("table", null, el("thead", null, el("tr", null, ["Hora", "Visitas", "Resposta", "Falhas"].map(t => el("th", { scope: "col" }, t)))),
    el("tbody", null, [...horas].reverse().map(([k, lista]) => {
      const ms = lista.filter(l => l.grupo !== "queda").map(l => l.ms).sort((a, b) => a - b);
      return el("tr", null, el("td.num", null, hora(k)), el("td.num", null, lista.length), el("td.num", null, ms.length ? segundos(ms[Math.floor(ms.length / 2)]) : ""),
        el("td.num", null, lista.length - ms.length));
    })));
}

function trintaDias(p, d) {
  const alto = x => !x.vigiado ? 4 : x.fora ? 28 : 16;
  return el("svg.tira.alta", { viewBox: "0 0 268 28", preserveAspectRatio: "none", "data-dias": p.id, role: "img", "aria-label": `Últimos 30 dias de ${p.nome}` },
    ["vazio", "ok", "queda"].map(q => {
      const dd = d.dias.map((x, i) => (x.vigiado ? x.fora ? "queda" : "ok" : "vazio") === q ? `M${i * 9} 28v-${alto(x)}h7v${alto(x)}z` : "").join("");
      return dd && el("path", { "data-q": q, d: dd });
    }));
}

export const dicaDoDia = x => `${dia(x.dia)}\n${!x.vigiado ? "ainda não vigiava" : x.fora ? `${duracao(x.fora * 60)} com problema` : "sem queda"}`;

function validade(tipo, v) {
  if (!v) return null;
  return el("div", null, el("dt", null, tipo === "certificado" ? "Certificado de segurança" : "Registro do domínio"),
    el("dd", null, v.vence ? `${vencimento(tipo, v).replace(/^\S+ /, "")} (${data(v.vence)})` : v.erro || "sem data"));
}

const CHEGA = { google: "clique no anúncio do Google (com gclid)", meta: "clique no anúncio da Meta (com fbclid)", "os-dois": "clique nos anúncios do Google e da Meta", nao: "endereço direto, sem clique de anúncio" };

function detalhe(p, s, d, largura, emTabela) {
  const fato = (nome, valor) => valor && el("div", null, el("dt", null, nome), el("dd", null, valor));
  const paraAceitar = p.ligado && ["quebrada", "bloqueada", "atencao"].includes(p.estado);
  return el("div.detalhe", null,
    d ? [
      el("figure", null, el("figcaption", null, "Tempo de resposta em 24 horas", d.leituras.length > 1 && botao(emTabela ? "Ver em gráfico" : "Ver em tabela", "tabela", { classe: "texto", id: p.id })),
        d.leituras.length < 2 ? el("p.fraco", null, "O gráfico aparece depois de algumas visitas.") : emTabela ? tabela(d) : grafico(p, s, d, largura)),
      el("figure", null, el("figcaption", null, "30 dias", p.disponibilidade !== null && el("span", null, `${porcento(p.disponibilidade)} do tempo no ar`)), trintaDias(p, d)),
    ] : el("p.fraco", null, "Buscando o histórico."),
    el("dl", null,
      fato("Como eu visito", `${p.aparelho === "celular" ? "Celular" : "Computador"}, ${CHEGA[p.anuncio]}`),
      fato("O que achei na página", p.sinais.map(x => s.frases.sinais[x]).join(", ")),
      fato("Texto que precisa aparecer", p.precisa_ter),
      validade("certificado", p.validades.certificado), validade("dominio", p.validades.dominio),
      fato("Avisos vão para", (p.avisos.length ? p.avisos : s.avisos.map(a => a.nome)).join(", ")),
      p.js && fato("Montada por JavaScript", "confiro se os arquivos dela carregam, mas não vejo a página pronta")),
    el("div.botoes", null,
      el("a.botao", { href: p.endereco, target: "_blank", rel: "noreferrer" }, "Abrir a página"),
      p.ligado && botao(p.visitando ? "Conferindo" : "Conferir agora", "conferir", { id: p.id, parado: p.visitando }),
      !s.demonstracao && [
        paraAceitar && botao("É assim mesmo", "normal", { id: p.id, titulo: "A página está certa. O vigia aprende e para de avisar sobre isto." }),
        botao("Editar", "editar", { id: p.id }),
        botao(p.ligado ? "Pausar" : "Voltar a vigiar", "ligar", { id: p.id })]));
}

/* ------------------------------------------------------------------ histórico e avisos */

export function quedas(s, todas) {
  const lista = s.incidentes.filter(i => i.grupo === "queda"), r = s.resumo;
  if (!lista.length) return null;
  const visiveis = todas ? lista : lista.slice(0, 6);
  return el("section.quedas", null,
    el("div.titulo", null, el("h2", null, "Quedas"),
      r.quedas_no_mes > 0 && el("p.fraco", null, `Em 30 dias: ${contar(r.quedas_no_mes, "queda", "quedas")}, ${duracao(r.fora_no_mes)} no total`,
        r.verba_no_mes >= 0.01 && `, cerca de ${dinheiro(r.verba_no_mes, s.moeda)} de anúncio nesse tempo`, ".")),
    el("table", null,
      el("thead", null, el("tr", null, ["Quando", "Página", "O que aconteceu", "Durou"].map(t => el("th", { scope: "col" }, t)))),
      el("tbody", null, visiveis.map(i => el("tr", { "data-k": i.id },
        el("td.num", null, quando(i.inicio, s.agora)), el("td", null, i.nome),
        el("td", null, i.frase, i.so_para && ` ${s.frases.so_para[i.so_para].split(". ")[0]}.`),
        el("td.num", null, i.fim ? duracao(i.fim - i.inicio) : el("em", null, "agora"),
          i.parado >= 60 && el("small", null, `${duracao(i.parado)} sem vigiar`)))))),
    lista.length > visiveis.length && el("div.botoes", null, botao(`Ver todas (${lista.length})`, "todas")));
}

function entrega(m, s) {
  if (m.enviado) return `Entregue às ${hora(m.enviado)}`;
  if (m.desistiu) return `Não saiu. ${m.erro}`;
  return m.tentativas ? `Tentando de novo. ${m.erro}` : "Enviando";
}

export function mensagens(s) {
  const demo = s.demonstracao;
  return el("section.mensagens", null,
    el("div.titulo", null, el("h2", null, demo ? "3. O aviso chega no celular" : "Avisos enviados")),
    s.enviados.length ? el("ol", null, s.enviados.slice(0, demo ? 6 : 12).map(m => el("li", { "data-k": m.id, "data-falhou": !m.enviado && m.tentativas > 0 },
      el("strong", null, m.titulo), m.texto.split("\n").filter(Boolean).map(t => el("p", null, t)),
      el("small", null, `${quando(m.criado, s.agora)} · ${m.canal} · ${entrega(m, s)}`))))
      : el("p.fraco", null, s.avisos.length ? "Nenhum aviso até agora. É assim que deve ser." : "Os avisos que eu mandar aparecem aqui."));
}

export const pe = s => [
  el("p", null, s.demonstracao ? "Demonstração: os sites, as verbas, o histórico e o celular são inventados. As visitas, a conferência e o texto dos avisos são do programa de verdade, com tempos mais curtos."
    : "As visitas e os avisos saem direto deste computador."),
  !s.demonstracao && s.sites.length > 0 && botao("Ver a demonstração", "demonstracao", { classe: "texto" })];

/* ------------------------------------------------------------------ primeira vez e demonstração */

export const vazio = () => el("section.vazio", null,
  el("h1", null, "Qual página eu vigio?"),
  el("p", null, "Cole o endereço da página para onde o seu anúncio leva. Eu visito como quem clicou nele e digo o que encontrei."),
  el("form", { "data-acao": "primeira", novalidate: true }, el("input", { name: "endereco", type: "text", inputmode: "url", autocomplete: "off", spellcheck: "false", placeholder: "seusite.com.br/promocao", "aria-label": "Endereço da página" }),
    el("button.principal", { type: "submit" }, "Testar")),
  el("p.fraco", null, "Ainda não quer usar a sua página? ", botao("Veja a demonstração", "demonstracao", { classe: "texto" }), "."));

const MODOS = [["fora", "Derrubar o servidor"], ["wordpress", "Dar erro no WordPress"], ["clique", "Quebrar só no anúncio"]];

export function laboratorio(s, host, direto) {
  const d = s.demonstracao, p = d.paginas.find(x => x.host === host) ?? d.paginas[0];
  const site = s.sites.find(x => x.endereco.includes(p.host));
  const busca = direto ? "" : site.anuncio === "meta" ? "?fbclid=Ab3x" : "?gclid=Cj0K";
  return el("section.laboratorio", null,
    el("div.titulo", null, el("h2", null, "1. Estrague uma página")),
    el("label", null, el("span.escondido", null, "Página de mentira"), el("select", { "data-acao": "escolher" }, d.paginas.map(x => el("option", { value: x.host, selected: x.host === p.host }, x.nome)))),
    el("div.telefone", null, el("span.barra", null, `${curto(site.endereco)}${site.anuncio === "nao" ? "" : busca}`),
      el("div.visor", null, el("iframe", { "data-k": `${p.host}${p.como}${busca}`, src: `${d.sites}/ver/${p.host}${site.anuncio === "nao" ? "" : busca}`, sandbox: "", tabindex: "-1", title: `Como o visitante vê ${p.nome}` }))),
    site.anuncio !== "nao" && el("div.chegada", { role: "group", "aria-label": "Como o visitante chega" },
      botao("Pelo anúncio", "chegada", { classe: direto ? "" : "ligado", id: "anuncio" }), botao("Direto", "chegada", { classe: direto ? "ligado" : "", id: "direto" })),
    el("div.defeitos", null, p.como === "boa"
      ? MODOS.filter(([m]) => m !== "clique" || site.anuncio !== "nao").map(([m, nome], i) => botao(nome, "mexer", { classe: i ? "" : "perigo", id: `${p.host}|${m}` }))
      : botao("Consertar a página", "mexer", { classe: "principal", id: `${p.host}|boa` })));
}
