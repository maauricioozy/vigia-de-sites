/* Peças de uso geral: criar elementos, atualizar só o que mudou, falar com o vigia e escrever números e datas. */

export const $ = (seletor, onde = document) => onde.querySelector(seletor);
export const $$ = (seletor, onde = document) => [...onde.querySelectorAll(seletor)];

const SVG = "http://www.w3.org/2000/svg";
const DE_DESENHO = new Set(["svg", "g", "path", "circle", "line", "rect", "text"]);

/** el("li.pagina", {"data-id": 1}, "texto", outroElemento). Texto entra sempre como texto, nunca como HTML: nome e título de
    página vêm de fora. */
export function el(nome, atributos, ...filhos) {
  const [tag, ...classes] = nome.split(".");
  const e = DE_DESENHO.has(tag) ? document.createElementNS(SVG, tag) : document.createElement(tag);
  if (classes.length) e.setAttribute("class", classes.join(" "));
  for (const [k, v] of Object.entries(atributos ?? {})) {
    if (v !== false && v !== null && v !== undefined) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...filhos.flat(Infinity).filter(f => f || f === 0));
  return e;
}

/** Leva um desenho ao outro mexendo só no que mudou. Foco, rolagem e animação sobrevivem à atualização de cada segundo.
    Filhos com data-k são reconhecidos pela chave, mesmo quando mudam de lugar. */
export function casar(velho, novo) {
  if (velho.nodeName !== novo.nodeName) return velho.replaceWith(novo);
  if (velho.nodeType === Node.TEXT_NODE) {
    if (velho.data !== novo.data) velho.data = novo.data;
    return;
  }
  for (const { name } of [...velho.attributes]) {
    if (name !== "style" && !novo.hasAttribute(name)) velho.removeAttribute(name);
  }
  for (const { name, value } of [...novo.attributes]) {
    if (velho.getAttribute(name) !== value) velho.setAttribute(name, value);
  }
  const chave = n => n?.dataset?.k;
  const porChave = new Map([...velho.children].filter(chave).map(n => [chave(n), n]));
  let atual = velho.firstChild;
  for (const n of [...novo.childNodes]) {
    const v = chave(n) ? porChave.get(chave(n)) : chave(atual) ? null : atual;
    if (!v || v.nodeName !== n.nodeName) {
      velho.insertBefore(n, atual);
      continue;
    }
    if (v === atual) atual = atual.nextSibling;
    else velho.insertBefore(v, atual);
    casar(v, n);
  }
  while (atual) {
    const proximo = atual.nextSibling;
    atual.remove();
    atual = proximo;
  }
}

/** Troca o conteúdo de um elemento aproveitando o que já estava nele. */
export function por(onde, ...filhos) {
  const novo = onde.cloneNode(false);
  novo.append(...filhos.flat(Infinity).filter(Boolean));
  casar(onde, novo);
}

const FICHA = $('meta[name="ficha"]').content;

/** Fala com o vigia. O erro que volta já é uma frase pronta para mostrar. */
export async function pedir(caminho, dados) {
  let r, j;
  try {
    // programa congelado também é silêncio: sem prazo, a tela ficaria mostrando uma situação velha
    const signal = AbortSignal.timeout(dados === undefined ? 15000 : 120000);
    r = await fetch(caminho, dados === undefined ? { signal } : { signal, method: "POST", headers: { "X-Ficha": FICHA, "Content-Type": "application/json" }, body: JSON.stringify(dados) });
    j = await r.json();
  } catch {
    const erro = new Error("O vigia não respondeu. Abra o programa de novo.");
    erro.semResposta = true;
    throw erro;
  }
  if (j.recarregar) location.reload();
  if (!r.ok) throw new Error(j.erro);
  return j;
}

/* ------------------------------------------------------------------ números e datas */

const L = "pt-BR";
export const dinheiro = (v, moeda) => `${moeda} ${v.toLocaleString(L, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
export const segundos = ms => `${(ms / 1000).toLocaleString(L, { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`;
export const porcento = v => `${(Math.floor(v * 10000) / 100).toLocaleString(L, { maximumFractionDigits: v > 0.9995 && v < 1 ? 2 : 1 })}%`;
export const contar = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
export const hora = ts => new Date(ts * 1000).toLocaleTimeString(L, { hour: "2-digit", minute: "2-digit" });
export const dia = ts => new Date(ts * 1000).toLocaleDateString(L, { day: "2-digit", month: "2-digit" });
export const data = ts => new Date(ts * 1000).toLocaleDateString(L);

export function quando(ts, agora) {
  const meiaNoite = t => new Date(t * 1000).setHours(0, 0, 0, 0);
  const dias = Math.round((meiaNoite(agora) - meiaNoite(ts)) / 86400000);
  return dias === 0 ? hora(ts) : dias === 1 ? `ontem às ${hora(ts)}` : `${dia(ts)} às ${hora(ts)}`;
}

export function duracao(s) {
  const m = Math.round(s / 60);
  if (m < 1) return "menos de 1 min";
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  if (h < 48) return m % 60 ? `${h}h${String(m % 60).padStart(2, "0")}` : `${h}h`;
  return `${Math.floor(h / 24)} dias${h % 24 ? ` e ${h % 24}h` : ""}`;
}

export const ha = s => s < 5 ? "agora mesmo" : s < 60 ? `há ${Math.floor(s)} s` : `há ${duracao(s)}`;

/** Aceita "1.200,50", "1200.50" e "R$ 80". Devolve NaN quando não é um número. */
export function lerNumero(texto) {
  let t = texto.replace(/[^\d.,-]/g, "");
  if (!t) return texto.trim() ? NaN : 0;
  if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
  else if (/^\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
  return Number(t);
}
