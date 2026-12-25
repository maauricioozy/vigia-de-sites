"""Visita a página do jeito que chega quem clicou no anúncio: pelo celular e com o código do clique no endereço."""
from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from urllib.parse import urljoin, urlsplit, urlunsplit

from . import __version__, avaliacao, frases, rede

NAVEGADOR = {
    "celular": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Mobile Safari/537.36",
    "computador": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
}
SALTOS = 15


@dataclass
class Visita:
    endereco: str
    final: str
    status: int = 0
    html: str = ""
    segundos: float = 0.0
    falha: str = ""
    detalhe: str = ""
    e_html: bool = True
    cortado: bool = False
    enorme: bool = False
    ilegivel: bool = False
    aplicativo: bool = False    # mandou abrir o WhatsApp, o telefone ou outro aplicativo
    texto: str | None = None    # JSON e parecidos: serve só para procurar o texto que a pessoa pediu
    ip: str = ""
    certificado: rede.Certificado | None = None
    cabecalhos: object = None

    def cabecalho(self, nome: str) -> str:
        return (self.cabecalhos.get(nome) or "") if self.cabecalhos is not None else ""


def com_clique(endereco: str, anuncio: str) -> str:
    """Acrescenta gclid ou fbclid como o Google e a Meta fazem. O valor muda a cada visita, como num clique de verdade, e por
    isso a página não vem de uma cópia guardada. O começo diz quem é, para o dono do site reconhecer."""
    nomes = {"google": ("gclid",), "meta": ("fbclid",), "os-dois": ("gclid", "fbclid")}.get(anuncio, ())
    p = urlsplit(endereco)
    novos = [f"{n}=VigiaDeSites-{secrets.token_urlsafe(32)}" for n in nomes if f"{n}=" not in p.query]
    if not novos:
        return endereco
    return urlunsplit(p._replace(query="&".join(([p.query] if p.query else []) + novos)))


def _texto(corpo: bytes, tipo: str) -> str:
    if corpo.startswith(b"\xef\xbb\xbf"):
        return corpo[3:].decode("utf-8", "replace")
    achado = re.search(r"charset=[\"']?([\w-]+)", tipo, re.I) or re.search(rb"charset=[\"']?([\w-]+)", corpo[:2048], re.I)
    nome = achado.group(1) if achado else "utf-8"
    nome = nome.decode("ascii", "ignore") if isinstance(nome, bytes) else nome
    try:
        return corpo.decode(nome)
    except (LookupError, UnicodeError):
        try:
            return corpo.decode("utf-8")
        except UnicodeDecodeError:
            return corpo.decode("cp1252", "replace")


def _salto_na_pagina(html: str) -> str:
    """Página que só existe para mandar o visitante a outra, por <meta http-equiv=refresh>."""
    inicio = re.sub(r"<(noscript|script|style)\b.*?</\1\s*>", " ", html[:20000], flags=re.I | re.S)
    for tag in re.findall(r"<meta\b[^>]*>", inicio, re.I):
        if re.search(r"http-equiv\s*=\s*[\"']?refresh", tag, re.I):
            m = re.search(r"content\s*=\s*(\"[^\"]*\"|'[^']*')", tag, re.I)
            n = re.match(r"\s*(\d+)(?:\.\d*)?\s*[;,]\s*(?:url\s*=\s*)?[\"']?([^\"'>]+)", m.group(1)[1:-1], re.I) if m else None
            if n and int(n.group(1)) <= 2:
                return n.group(2).strip().replace("&amp;", "&")
    return ""


class _Cookies:
    """Guarda os cookies durante uma visita só. Sem isso, site que grava um cookie e recarrega vira um laço sem fim."""

    def __init__(self):
        self._tudo: dict[tuple[str, str], str] = {}

    def guardar(self, host: str, linhas: list[str]):
        for linha in linhas:
            par, *resto = linha.split(";")
            nome, igual, valor = par.strip().partition("=")
            if not igual:
                continue
            dono = next((r.split("=", 1)[1].strip().lstrip(".").lower() for r in resto if r.strip().lower().startswith("domain=")), host)
            if host == dono or host.endswith("." + dono):
                self._tudo[(dono, nome)] = valor

    def para(self, host: str) -> str:
        return "; ".join(f"{n}={v}" for (dono, n), v in self._tudo.items() if host == dono or host.endswith("." + dono))


def visitar(endereco: str, aparelho: str = "celular", anuncio: str = "google", limite: float = 20) -> Visita:
    prazo = rede.Prazo(limite)
    comeco = time.monotonic()
    atual = com_clique(endereco, anuncio)
    v = Visita(endereco=endereco, final=atual)
    cookies = _Cookies()
    so_publico, salto = False, 0
    try:
        for salto in range(SALTOS + 1):
            host = (urlsplit(atual).hostname or "").lower()
            cabecalhos = {
                "User-Agent": NAVEGADOR[aparelho],
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Upgrade-Insecure-Requests": "1",
                "X-Vigia-de-Sites": __version__,
            }
            if cookies.para(host):
                cabecalhos["Cookie"] = cookies.para(host)
            r = rede.pedir("GET", atual, cabecalhos, prazo=prazo, so_publico=so_publico)
            if salto == 0:
                # site público que manda para um endereço da rede de casa não é seguido
                so_publico = rede.publico(r.ip)
            v.certificado = r.certificado or v.certificado
            cookies.guardar(host, r.cookies)
            v.final, v.status, v.cabecalhos, v.ip = atual, r.status, r.cabecalhos, r.ip
            proximo = r.cabecalho("Location") if r.status in (301, 302, 303, 307, 308) else ""
            v.html = ""
            if not proximo:
                tipo = r.cabecalho("Content-Type")
                v.e_html = avaliacao.le_conteudo(tipo)
                v.cortado, v.enorme, v.ilegivel = r.cortado, r.enorme, r.ilegivel
                v.html = _texto(r.corpo, tipo) if v.e_html else ""
                codigo = not v.e_html and not r.ilegivel and avaliacao.TIPO_DE_CODIGO.match(tipo.strip().lower())
                v.texto = _texto(r.corpo, tipo) if codigo else None
                # só página montada pelo navegador pula sozinha: no código mostrado como texto, o <meta refresh> não vale
                proximo = _salto_na_pagina(v.html) if r.status < 400 and v.html and avaliacao.como_abre(v) == "pagina" else ""
                if not proximo or "/.well-known/sgcaptcha" in proximo:
                    break
            novo = urljoin(atual, _arrumar(proximo)).split("#")[0]
            esquema = urlsplit(novo).scheme
            if esquema not in ("http", "https"):
                # whatsapp://, tel: e parecidos abrem um aplicativo: a página cumpriu o papel dela
                v.aplicativo = not _digitado_errado(novo, esquema) and \
                    esquema not in ("", "javascript", "data", "about", "file", "blob", "ftp", "localhost")
                break
            atual = novo
        else:
            raise rede.Falha("redirecionamentos")
    except rede.Falha as e:
        v.falha = "redirecionamentos" if e.causa == "tempo" and salto >= 8 else e.causa
        v.detalhe = e.detalhe
        v.final = atual
    except ValueError:
        v.falha, v.final = "resposta-invalida", atual
    v.segundos = time.monotonic() - comeco
    return v


def _digitado_errado(endereco: str, esquema: str) -> bool:
    """htttps://loja e loja.com.br:443/x não abrem aplicativo nenhum: o navegador mostra erro. O ponto sozinho não basta para dizer
    isso, porque vnd.youtube: é um aplicativo."""
    return SequenceMatcher(None, esquema, "https").ratio() > 0.65 or "." in esquema and endereco[len(esquema) + 1:][:1].isdigit()


def _arrumar(local: str) -> str:
    """O cabeçalho Location chega em latin-1; quem escreve acento nele quase sempre mandou UTF-8."""
    try:
        return local.encode("latin-1").decode("utf-8").strip()
    except (UnicodeEncodeError, UnicodeDecodeError):
        return local.strip()


def scripts_sumidos(v: Visita, scripts: tuple[str, ...], aparelho: str, limite: float = 8) -> bool:
    """Página montada por JavaScript chega vazia. O vigia não a monta, mas confere se os arquivos que a montam existem.
    Só acusa quando nenhum dos arquivos do próprio site carrega."""
    casa = avaliacao.dominio_principal(urlsplit(v.final).hostname or "")
    alvos = [u for u in (urljoin(v.final, s) for s in scripts) if avaliacao.dominio_principal(urlsplit(u).hostname or "") == casa][:4]
    if not alvos:
        return False
    prazo = rede.Prazo(limite)
    for u in alvos:
        try:
            r = rede.pedir("GET", u, {"User-Agent": NAVEGADOR[aparelho], "Accept": "*/*", "Referer": v.final}, prazo=prazo)
        except rede.Falha:
            return False  # sem certeza, não acusa
        # hospedagem de aplicativo devolve a página inicial, com status 200, no lugar do arquivo que falta
        if r.status < 400 and "html" not in r.cabecalho("Content-Type").lower():
            return False
        if r.status not in (404, 410) and r.status >= 400:
            return False
    return True


def checar(site, ref: dict | None = None, lenta_a_partir_de: float = 8, limite: float = 20) -> avaliacao.Leitura:
    v = visitar(site.endereco, site.aparelho, site.anuncio, limite)
    l = avaliacao.avaliar(v, site, ref, lenta_a_partir_de, limite)
    if l.estado == "ok" and l.scripts and "script-sumiu" not in (ref or {}).get("aceitas", ()):
        if scripts_sumidos(v, l.scripts, site.aparelho):
            l.estado, l.causa = "quebrada", "script-sumiu"
            l.frase, l.dica = frases.da_causa("script-sumiu")
    return l


def so_para_quem(site, ref: dict | None = None, limite: float = 20) -> str:
    """Depois de confirmada a queda, descobre se ela só acontece com o código do clique ou só no celular.
    A visita normal é repetida no fim: se o site voltou no meio da conferência, a conclusão não vale."""
    def abre(**troca) -> bool:
        return checar(replace(site, **troca), ref, 999, limite).grupo in ("ok", "atencao")

    achado = ""
    if site.tem_anuncio and abre(anuncio="nao"):
        achado = "clique"
    elif site.aparelho == "celular" and abre(aparelho="computador"):
        achado = "celular"
    return achado if achado and not abre() else ""
