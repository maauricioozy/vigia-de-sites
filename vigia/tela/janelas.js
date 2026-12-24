/* As janelas de página, avisos e ajustes. Cada uma é montada ao abrir e não é redesenhada enquanto a pessoa digita. */
import { $, contar, el, lerNumero, pedir, quando, segundos } from "./base.js";
import { botao, icone } from "./desenho.js";

const janela = $("#janela");
let atualizar = async () => {};
export const aoSalvar = f => { atualizar = f; };

function abrir(titulo, ...conteudo) {
  janela.replaceChildren(el("header", null, el("h2", { id: "titulo-da-janela" }, titulo), el("button.quieto", { type: "button", "aria-label": "Fechar", "data-fechar": true }, icone("fechar"))),
    ...conteudo.flat(Infinity).filter(Boolean));
  $("[data-fechar]", janela).onclick = fechar;
  if (!janela.open) janela.showModal();
  janela.scrollTop = 0;
}
export const fechar = () => janela.close();

const campo = (rotulo, entrada, ajuda) => el("label.campo", null, el("span", null, rotulo), entrada, ajuda && el("small", null, ajuda));
const texto = (name, value, mais) => el("input", { name, value: value ?? "", type: "text", autocomplete: "off", spellcheck: "false", ...mais });
const marcar = (name, rotulo, ligado, ajuda, value) => el("label.marcar", null, el("input", { type: "checkbox", name, checked: ligado, value }), el("span", null, rotulo, ajuda && el("small", null, ajuda)));
const escolha = (name, titulo, opcoes, atual) => el("fieldset.escolha", null, el("legend", null, titulo),
  opcoes.map(([valor, rotulo]) => el("label", null, el("input", { type: "radio", name, value: valor, checked: valor === atual }), el("span", null, rotulo))));

/** Liga um botão a uma tarefa: trava enquanto ela anda e mostra o erro na própria janela. */
function ligar(b, f) {
  b.addEventListener("click", async e => {
    e.preventDefault();
    const onde = $(".resposta-da-janela", b.closest("form") ?? janela);
    b.disabled = true;
    try {
      await f(onde);
    } catch (erro) {
      onde.replaceChildren(el("p", { "data-tom": "ruim" }, erro.message));
      onde.scrollIntoView({ block: "nearest" });
    } finally {
      b.disabled = false;
    }
  });
  return b;
}

/** Apagar pede um segundo clique no mesmo botão. */
function comCerteza(b, pergunta, f) {
  const antes = b.textContent;
  let certeza = false;
  return ligar(b, async onde => {
    if (certeza) return f(onde);
    certeza = true;
    b.textContent = pergunta;
    setTimeout(() => { certeza = false; b.textContent = antes; }, 4000);
  });
}

const resposta = () => el("div.resposta-da-janela", { "aria-live": "polite" });
const formulario = (...filhos) => el("form", { novalidate: true }, ...filhos);
/** É de envio para a tecla Enter valer em qualquer campo da janela. */
const principal = rotulo => el("button.principal", { type: "submit" }, rotulo);

/* ------------------------------------------------------------------ página */

const ANUNCIOS = [["google", "Google"], ["meta", "Meta"], ["os-dois", "Os dois"], ["nao", "Sem anúncio"]];

export function janelaDaPagina(s, pagina, endereco = "") {
  const p = pagina ?? { endereco, nome: "", anuncio: "google", verba_por_dia: 0, aparelho: "celular", precisa_ter: "", avisos: [], ligado: true };
  const f = formulario(
    campo("Endereço da página", texto("endereco", p.endereco, { inputmode: "url", placeholder: "seusite.com.br/promocao" }),
      pagina && "Se você trocar o endereço, o histórico desta página recomeça do zero."),
    campo("Nome", texto("nome", p.nome, { maxlength: 80, placeholder: "Como ela aparece nos avisos" })),
    escolha("anuncio", "Quem chega nela vem de anúncio?", ANUNCIOS, p.anuncio),
    el("div.so-com-anuncio", null, campo("Verba por dia", texto("verba", p.verba_por_dia ? p.verba_por_dia.toLocaleString("pt-BR") : "", { inputmode: "decimal", placeholder: `${s.moeda} 0,00` }),
      "Serve para mostrar quanto dinheiro está indo para uma página fora do ar. Eu não acesso a sua conta de anúncios.")),
    el("details", { open: Boolean(p.precisa_ter || p.avisos.length || p.aparelho !== "celular") }, el("summary", null, "Mais opções"),
      campo("Texto que precisa aparecer na página", texto("precisa_ter", p.precisa_ter, { maxlength: 200, placeholder: "Por exemplo: Encomendar pelo WhatsApp" }),
        "Se este texto sumir, eu aviso. Copie do jeito que ele aparece na página."),
      escolha("aparelho", "Visitar como quem está no", [["celular", "Celular"], ["computador", "Computador"]], p.aparelho),
      s.avisos.length > 1 && el("fieldset", null, el("legend", null, "Avisar em"), s.avisos.map(a => marcar("avisos", a.nome, !p.avisos.length || p.avisos.includes(a.nome), "", a.nome)))),
    resposta(),
    el("div.botoes", null, principal(pagina ? "Salvar" : "Vigiar esta página"), botao("Testar agora", "", { classe: "testar" }),
      pagina ? botao("Apagar", "", { classe: "apagar" }) : botao("Colar várias de uma vez", "", { classe: "varias" })));

  const ler = () => {
    const d = new FormData(f), anuncio = d.get("anuncio"), verba = lerNumero(d.get("verba"));
    if (Number.isNaN(verba)) throw new Error("A verba por dia precisa ser um número, como 80 ou 120,50.");
    const marcados = d.getAll("avisos"), todos = s.avisos.length < 2 || marcados.length === s.avisos.length;
    if (!todos && !marcados.length) throw new Error("Escolha pelo menos um lugar para avisar. Para não ser avisado, pause a página.");
    return { endereco: d.get("endereco"), nome: d.get("nome"), anuncio, verba_por_dia: anuncio === "nao" ? 0 : verba, precisa_ter: d.get("precisa_ter"),
      aparelho: d.get("aparelho"), avisos: s.avisos.length < 2 ? p.avisos : todos ? [] : marcados, ligado: p.ligado };
  };
  const testar = async onde => {
    const site = ler();
    onde.replaceChildren(el("p", null, "Visitando a página..."));
    const r = await pedir("/api/site/testar", { site });
    if (!$("[name=nome]", f).value && r.titulo) $("[name=nome]", f).value = r.titulo.split(/\s[|·:–—-]\s/)[0].trim().slice(0, 60);
    onde.replaceChildren(...resultado(r, s));
  };
  ligar($(".principal", f), async () => {
    await pedir("/api/site/salvar", { id: pagina?.id ?? "", site: ler() });
    fechar();
    await atualizar();
  });
  ligar($(".testar", f), testar);
  if (pagina) {
    comCerteza($(".apagar", f), "Apagar com o histórico?", async () => { await pedir("/api/site/apagar", { id: pagina.id }); fechar(); await atualizar(); });
  } else {
    $(".varias", f).onclick = () => janelaDeVarias();
  }
  abrir(pagina ? "Editar página" : "Vigiar uma página", f);
  if (!pagina && endereco) $(".testar", f).click();
  else $("[name=endereco]", f).focus();
}

function resultado(r, s) {
  const linhas = r.estado === "ok" ? [el("p", { "data-tom": "bom" }, el("strong", null, "Está no ar."), ` Abriu em ${segundos(r.ms)}.`)]
    : [el("p", { "data-tom": r.estado === "fora" || r.estado === "quebrada" ? "ruim" : "atencao" }, el("strong", null, r.frase), ` ${r.dica}`)];
  if (r.titulo) linhas.push(el("p", null, `Título: ${r.titulo}`));
  if (r.sinais.length) linhas.push(el("p", null, `Achei na página: ${r.sinais.map(x => s.frases.sinais[x]).join(", ")}. Se algum deles sumir, eu aviso.`));
  if (r.foi_para_inicial) linhas.push(el("p", { "data-tom": "atencao" }, "Este endereço leva para a página inicial do site. Confira se é a página certa."));
  if (r.destino) linhas.push(el("p", { "data-tom": "atencao" }, `Este endereço leva para outro site: ${r.destino}.`));
  if (r.js) linhas.push(el("p", null, "Esta página é montada por JavaScript. Eu confiro se ela responde e se os arquivos dela carregam, mas não vejo o texto pronto."));
  return linhas;
}

function janelaDeVarias() {
  const f = formulario(
    campo("Uma página por linha", el("textarea", { name: "texto", rows: 8, spellcheck: "false", placeholder: "seusite.com.br/promocao\noutrosite.com.br" })),
    escolha("anuncio", "Quem chega nelas vem de anúncio?", ANUNCIOS, "google"),
    resposta(),
    el("div.botoes", null, principal("Vigiar todas")));
  ligar($(".principal", f), async onde => {
    const d = new FormData(f), r = await pedir("/api/site/varios", { texto: d.get("texto"), anuncio: d.get("anuncio") });
    await atualizar();
    if (!r.recusados.length && r.novos) return fechar();
    $("textarea", f).value = r.recusados.map(x => x.linha).join("\n");
    onde.replaceChildren(el("p", null, `${contar(r.novos, "página entrou", "páginas entraram")} na lista.`), ...r.recusados.map(x => el("p", { "data-tom": "ruim" }, `${x.linha}: ${x.motivo}`)));
  });
  abrir("Colar várias páginas", f);
  $("textarea", f).focus();
}

/* ------------------------------------------------------------------ avisos */

/** Sem as letras que se confundem na hora de copiar da tela para o celular. */
const sorteio = n => Array.from(crypto.getRandomValues(new Uint8Array(n)), b => "abcdefghjkmnpqrstuvwxyz23456789"[b % 31]).join("");

const CANAL = {
  telegram: { nome: "Telegram", resumo: "Gratuito, chega como mensagem no celular.",
    passos: ["No Telegram, abra uma conversa com @BotFather e mande /newbot.", "Escolha um nome e um usuário terminado em bot. Ele responde com a chave do robô (token). Cole aqui embaixo.", "Abra a conversa com o seu robô, mande \"oi\" e clique em Achar a conversa. Para avisar um grupo, coloque o robô nele e clique em Achar a conversa."],
    campos: [["robo", "Chave do robô", "123456:ABC..."], ["conversa", "Número da conversa", "aparece sozinho"]] },
  discord: { nome: "Discord", resumo: "Mensagem num canal do seu servidor.",
    passos: ["No Discord, abra as configurações do canal, depois Integrações e Webhooks.", "Crie um webhook e clique em Copiar URL do webhook."],
    campos: [["endereco", "Endereço do webhook", "https://discord..."]] },
  slack: { nome: "Slack", resumo: "Mensagem num canal da equipe.",
    passos: ["Em api.slack.com/apps, clique em Create New App, dê um nome e escolha a equipe.", "Abra Incoming Webhooks e ligue Activate Incoming Webhooks.", "Clique em Add New Webhook to Workspace, escolha o canal e copie o endereço que aparece."],
    campos: [["endereco", "Endereço do webhook", "https://hooks..."]] },
  email: { nome: "E-mail", resumo: "Por um e-mail que você já tem.",
    passos: ["No Gmail, ligue a verificação em duas etapas e crie uma senha de app em myaccount.google.com/apppasswords.", "Servidor do Gmail: smtp.gmail.com, porta 587.", "Conta de trabalho ou de escola pode não ter senha de app. Nesse caso, peça os dados de envio a quem cuida do e-mail."],
    campos: [["servidor", "Servidor de saída (SMTP)", "smtp.gmail.com"], ["porta", "Porta", "587", true], ["usuario", "Usuário", "voce@exemplo.com", true], ["senha", "Senha de app", "", true], ["de", "De", "voce@exemplo.com"], ["para", "Para", "equipe@exemplo.com"]] },
  ntfy: { nome: "ntfy", resumo: "Gratuito e sem cadastro, chega como notificação.",
    passos: ["Instale o aplicativo ntfy no celular.", "Nele, assine (Subscribe) o assunto que já está escrito aqui embaixo, letra por letra.", "Esse nome funciona como senha: quem souber lê os avisos."],
    inicial: () => ({ assunto: `vigia-${sorteio(10)}` }),
    campos: [["assunto", "Assunto", "vigia-9f3k2x7q"]] },
  whatsapp: { nome: "WhatsApp", resumo: "Para quem já tem um servidor Evolution API.",
    passos: ["Use o endereço, a instância e a chave do seu servidor Evolution API.", "Evite o número principal da empresa: não é um canal oficial da Meta."],
    campos: [["servidor", "Endereço do servidor", "https://evolution.exemplo.com"], ["instancia", "Instância", ""], ["chave", "Chave (apikey)", ""], ["numero", "Número ou grupo", "5511..."]] },
  webhook: { nome: "Webhook", resumo: "Manda os dados para n8n, Make, Zapier ou o seu sistema.",
    passos: ["Cole o endereço que recebe um POST com JSON."],
    campos: [["endereco", "Endereço", "https://..."]] },
};
const SEGREDO = new Set(["robo", "senha", "chave"]);
const segredo = (tipo, nome) => SEGREDO.has(nome) || nome === "endereco" || nome === "assunto";

export function janelaDosAvisos(s) {
  abrir("Onde receber os avisos",
    s.avisos.length ? el("ul.canais", null, s.avisos.map(a => {
      const b = el("button", { type: "button" }, el("strong", null, a.nome), el("small", null, a.ultimo ? a.ultimo.ok ? `${CANAL[a.tipo].nome}. Último aviso entregue: ${quando(a.ultimo.ts, s.agora)}.` : `${CANAL[a.tipo].nome}. Não está saindo: ${a.ultimo.erro}` : `${CANAL[a.tipo].nome}. Nenhum aviso desde que o programa abriu.`), icone("seta"));
      b.onclick = () => janelaDoCanal(s, a.tipo, a);
      return el("li", { "data-tom": a.ultimo && !a.ultimo.ok ? "ruim" : "" }, b);
    })) : null,
    el("h3", null, s.avisos.length ? "Acrescentar outro" : "Escolha um"),
    el("ul.tipos", null, Object.entries(CANAL).map(([tipo, c]) => {
      const b = el("button", { type: "button" }, el("strong", null, c.nome), el("small", null, c.resumo));
      b.onclick = () => janelaDoCanal(s, tipo);
      return el("li", null, b);
    })));
}

function janelaDoCanal(s, tipo, canal) {
  const c = CANAL[tipo], dados = canal?.dados ?? c.inicial?.() ?? {};
  const visiveis = new Set(c.campos.map(([k]) => k));
  const livre = n => !s.avisos.some(a => a.nome === n);
  const nome = canal?.nome ?? [c.nome, ...Array.from({ length: 50 }, (_, i) => `${c.nome} ${i + 2}`)].find(livre);
  const f = formulario(
    el("ol.passos", null, c.passos.map(p => el("li", null, p))),
    c.campos.map(([k, rotulo, exemplo]) => campo(rotulo, texto(k, canal && segredo(tipo, k) ? "" : dados[k], { placeholder: canal && segredo(tipo, k) && dados[k] ? `${dados[k]}  (em branco, continua a mesma)` : exemplo }))),
    tipo === "telegram" && el("div.achar", null, botao("Achar a conversa", "", { classe: "conversas" }), el("div.conversas-achadas")),
    campo("Nome deste aviso", texto("nome", nome, { maxlength: 60 })),
    Object.entries(dados).filter(([k]) => !visiveis.has(k) && !segredo(tipo, k)).map(([k, v]) => el("input", { type: "hidden", name: k, value: v })),
    resposta(),
    el("div.botoes", null, principal("Salvar"), botao("Mandar um teste", "", { classe: "testar" }), canal && botao("Apagar", "", { classe: "apagar" })));

  const ler = () => {
    const d = Object.fromEntries([...new FormData(f)].map(([k, v]) => [k, v.trim()]));
    const falta = c.campos.find(([k, , , opcional]) => !d[k] && !opcional && !(canal && segredo(tipo, k) && dados[k]));
    if (falta) throw new Error(`Falta preencher: ${falta[1]}.`);
    return { antigo: canal?.nome ?? "", aviso: { tipo, ...d } };
  };
  ligar($(".principal", f), async () => {
    await pedir("/api/aviso/salvar", ler());
    janelaDosAvisos(await atualizar());
  });
  ligar($(".testar", f), async onde => {
    onde.replaceChildren(el("p", null, "Enviando..."));
    await pedir("/api/aviso/testar", ler());
    onde.replaceChildren(el("p", { "data-tom": "bom" }, "Enviei. Veja se a mensagem de teste chegou."));
  });
  if (canal) comCerteza($(".apagar", f), "Apagar este aviso?", async () => { await pedir("/api/aviso/apagar", { nome: canal.nome }); janelaDosAvisos(await atualizar()); });
  if (tipo === "telegram") {
    ligar($(".conversas", f), async onde => {
      const { conversas } = await pedir("/api/aviso/conversas", { robo: $("[name=robo]", f).value, antigo: canal?.nome ?? "", servidor: dados.servidor ?? "" });
      onde.replaceChildren();
      const usar = x => { $("[name=conversa]", f).value = x.id; };
      if (conversas.length === 1) usar(conversas[0]);
      $(".conversas-achadas", f).replaceChildren(...conversas.length
        ? conversas.map(x => { const b = el("button", { type: "button" }, x.nome); b.onclick = () => usar(x); return b; })
        : [el("p", null, "Ainda não há mensagem para o robô. Abra a conversa com ele, mande \"oi\" e clique de novo.")]);
    });
  }
  abrir(canal ? canal.nome : c.nome, f);
}

/* ------------------------------------------------------------------ ajustes */

const REPETIR = [[0, "não repetir"], [1, "a cada hora"], [3, "a cada 3 horas"], [6, "a cada 6 horas"], [12, "a cada 12 horas"], [24, "uma vez por dia"]];

export function janelaDosAjustes(s) {
  const g = s.geral, numero = (k, rotulo, unidade, ajuda) => campo(rotulo, el("span.com-unidade", null, texto(k, g[k].toLocaleString("pt-BR"), { inputmode: "decimal" }), unidade), ajuda);
  const repetir = REPETIR.some(([v]) => v === g.lembrar_a_cada_horas) ? REPETIR : [...REPETIR, [g.lembrar_a_cada_horas, `a cada ${g.lembrar_a_cada_horas} horas`]];
  const f = formulario(
    el("div.dois", null,
      numero("conferir_a_cada_minutos", "Visitar cada página a cada", "minutos"), numero("confirmar_por_minutos", "Avisar depois de", "minutos com problema", "Com menos de 5, falhas que passam sozinhas também viram aviso."),
      numero("lento_a_partir_de_segundos", "Lenta a partir de", "segundos"),
      campo("Enquanto estiver fora do ar", el("select", { name: "lembrar_a_cada_horas" }, repetir.map(([v, r]) => el("option", { value: v, selected: v === g.lembrar_a_cada_horas }, r))))),
    marcar("vigiar_dominio", "Avisar quando o registro do domínio estiver perto de vencer", g.vigiar_dominio, "Uma consulta por dia ao registro público."),
    marcar("avisar_se_ficou_parado", "Avisar quando eu ficar parado por mais de 10 minutos", g.avisar_se_ficou_parado, "Por exemplo, porque o computador dormiu. O aviso sai quando ele volta."),
    s.inicio.como === "botao" ? marcar("inicio", "Abrir junto com o Windows", s.inicio.ligado, "Sem isso, depois de reiniciar o computador ninguém vigia as páginas até você abrir o programa.")
      : el("p.fraco", null, "Para abrir junto com o computador, siga ", el("a", { href: "https://github.com/maauricioozy/vigia-de-sites#deixar-sempre-ligado", target: "_blank", rel: "noreferrer" }, "estes passos"), "."),
    campo("Sinal de vida", texto("sinal_de_vida", g.sinal_de_vida, { inputmode: "url", placeholder: "https://..." }),
      `Se este computador desligar, eu paro junto e não tenho como avisar. Um serviço gratuito como o healthchecks.io sente a falta do sinal e avisa você. Cole aqui o endereço que ele der.${s.sinal.ts ? s.sinal.erro ? ` Último sinal falhou: ${s.sinal.erro}` : ` Último sinal: ${quando(s.sinal.ts, s.agora)}.` : ""}`),
    campo("Moeda", texto("moeda", g.moeda, { maxlength: 6, size: 6 })),
    resposta(),
    el("div.botoes", null, principal("Salvar"), botao("Desligar o vigia", "", { classe: "apagar" })));

  ligar($(".principal", f), async () => {
    const d = new FormData(f), novo = {};
    for (const k of ["conferir_a_cada_minutos", "confirmar_por_minutos", "lento_a_partir_de_segundos"]) {
      novo[k] = lerNumero(d.get(k));
      if (Number.isNaN(novo[k])) throw new Error("Escreva só números nos tempos.");
    }
    await pedir("/api/geral", { ...novo, lembrar_a_cada_horas: Number(d.get("lembrar_a_cada_horas")), vigiar_dominio: d.has("vigiar_dominio"),
      avisar_se_ficou_parado: d.has("avisar_se_ficou_parado"), sinal_de_vida: d.get("sinal_de_vida").trim(), moeda: d.get("moeda").trim() || "R$" });
    if (s.inicio.como === "botao" && d.has("inicio") !== s.inicio.ligado) await pedir("/api/inicio", { ligar: d.has("inicio") });
    fechar();
    await atualizar();
  });
  comCerteza($(".apagar", f), "Ninguém vai vigiar. Desligar?", async onde => {
    await pedir("/api/desligar", {});
    onde.replaceChildren(el("p", null, "Desligado. Para voltar a vigiar, abra o programa de novo."));
  });
  abrir("Ajustes", f, el("p.fraco.pasta", null, `Versão ${s.versao}. Configuração e histórico em ${s.pasta}`));
}

janela.addEventListener("click", e => { if (e.target === janela) fechar(); });
export const temJanela = () => janela.open;
