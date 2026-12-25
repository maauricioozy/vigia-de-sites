"""Decide se a página que veio é a página que a pessoa espera ver.

"Respondeu 200" não basta: WordPress quebrado, domínio à venda e página apagada também respondem 200.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser
from statistics import median
from urllib.parse import urlsplit

from . import frases

GRUPO = {"ok": "ok", "atencao": "atencao", "lenta": "lentidao", "bloqueada": "bloqueio", "quebrada": "queda", "fora": "queda"}


@dataclass
class Leitura:
    estado: str
    causa: str = ""
    frase: str = ""
    dica: str = ""
    segundos: float = 0.0
    status: int = 0
    titulo: str = ""
    host: str = ""
    ip: str = ""
    caminho: str = ""
    tamanho: int = 0
    fecha: bool = False
    monta_com_js: bool = False
    sinais: tuple[str, ...] = ()
    scripts: tuple[str, ...] = field(default=(), repr=False)
    certificado: object = None
    arquivo: bool = False       # o navegador não montou uma página: baixou, mostrou código, imagem ou PDF

    @property
    def grupo(self) -> str:
        return GRUPO[self.estado]


def simples(texto: str) -> str:
    """Sem acento, sem maiúscula e com espaço único, para comparar textos."""
    # estas duas viram 18 e 8 letras: uma página feita só delas crescia seis vezes e segurava o vigia. Aqui, cada uma vale por uma
    texto = texto.replace("\ufdfa", "\ufdd0").replace("\ufdfb", "\ufdd1")
    # em pedaços: num texto enorme, o normalize do Python demora minutos com letra que vira várias
    aberto = "".join(unicodedata.normalize("NFKD", texto[i:i + 4096]) for i in range(0, len(texto), 4096))
    # uma pergunta por letra diferente, e não por letra do texto, que pode ter milhões
    acentos = "".join(c for c in set(aberto) if unicodedata.combining(c))
    sem = re.sub(f"[{acentos}]+", "", aberto) if acentos else aberto
    return " ".join(sem.replace("’", "'").replace("…", "...").split()).lower()


def _sem_escapes(texto: str) -> str:
    """JSON e JavaScript escrevem é como \\u00e9 e / como \\/: a pessoa procura o texto como ele aparece."""
    def abrir(m: re.Match) -> str:
        return chr(int(m[1], 16)) if m[1] else {"n": "\n", "t": "\t", "r": "\r"}.get(m[2], m[2])
    return re.sub(r"\\(?:u([0-9a-fA-F]{4})|(.))", abrir, texto).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def _falta(procurado: str, *onde: str) -> bool:
    """O texto que a pessoa pediu não está em nenhum destes lugares."""
    procurado = simples(procurado)
    return not any(procurado in simples(t) or "\\" in t and procurado in simples(_sem_escapes(t)) for t in onde)


# ------------------------------------------------------------------ o que há na página

SEM_FIM = re.compile(r"<[a-zA-Z/!?]")
FIM_DO_COMENTARIO = re.compile(r"-->|(?<!<!)--!>")


class Pagina(HTMLParser):
    VISUAL = {"img", "video", "picture", "canvas", "svg", "iframe", "object", "embed", "audio", "frame", "input", "button",
              "select", "textarea"}
    MUDOS = {"script", "style", "noscript", "template"}
    CAMPOS = {"text", "email", "tel", "number", "date", ""}

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.titulo = ""
        self.h1: list[str] = []
        self.classe = ""
        self.visuais = 0
        self.scripts: list[str] = []
        self.codigo = 0          # tamanho do JavaScript escrito dentro da página
        self.formulario = False
        self.fecha = False
        self._partes: list[str] = []
        self._mudo: list[str] = []
        self._svg = 0
        self._em_titulo = self._em_h1 = self._em_busca = self._em_form = self._conta_codigo = False
        try:
            self.feed(html)
            # Tag ou comentário que nunca fecha: dali em diante o navegador não mostra nada, e aqui também não se lê. O leitor
            # do Python 3.11.9 e do 3.12.10 tentaria de novo a cada "<" até o fim, e uma página assim o segurava por minutos.
            if not SEM_FIM.match(self.rawdata):
                self.close()
        except (AssertionError, ValueError):
            pass  # HTML muito torto: vale o que deu para ler
        self.texto = re.sub(r"\s+", " ", " ".join(self._partes)).strip()

    # Onde acabam um comentário e um "<!...>", igual ao navegador. O leitor do Python 3.11.9 e do 3.12.10 não sabe fechar um
    # "<![endif]-->" solto, sobra de truque para o Internet Explorer, e deixaria o resto sem ler: página boa pareceria em branco,
    # e página quebrada passaria por boa.
    def parse_comment(self, i, report=True):
        fim = FIM_DO_COMENTARIO.search(self.rawdata, i + 2)
        return fim.end() if fim else -1

    def parse_html_declaration(self, i):
        return self.rawdata.find(">", i) + 1 or -1

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "svg":
            self._svg += 1
        if tag in self.MUDOS:
            if tag == "script":
                tipo = a.get("type", "").lower()
                roda = tipo in ("", "module", "text/javascript", "application/javascript")
                if a.get("src") and roda:
                    self.scripts.append(a["src"])
                self._conta_codigo = roda
            self._mudo.append(tag)
            return
        if self._mudo:
            return
        if tag == "title" and not self._svg and not self.titulo:
            self._em_titulo = True
        elif tag == "h1":
            self._em_h1 = True
            self.h1.append("")
        elif tag == "body":
            self.classe = a.get("class", "").lower()
        elif tag == "form":
            self._em_form = True
            self._em_busca = "search" in (a.get("role", "") + a.get("class", "")).lower()
        if tag in self.VISUAL and not (tag == "input" and a.get("type") == "hidden"):
            self.visuais += 1
        if "url(" in a.get("style", ""):
            self.visuais += 1
        if tag in ("input", "textarea", "select") and self._em_form and not self._em_busca and a.get("name") != "s":
            if tag != "input" or a.get("type", "").lower() in self.CAMPOS:
                self.formulario = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.MUDOS or tag == "svg":
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.MUDOS:
            if tag in self._mudo:
                while self._mudo and self._mudo.pop() != tag:
                    pass
            return
        if tag == "svg":
            self._svg = max(0, self._svg - 1)
        elif tag == "title":
            self._em_titulo = False
        elif tag == "h1":
            self._em_h1 = False
        elif tag == "form":
            self._em_form = False
        elif tag == "html":
            self.fecha = True

    def handle_data(self, dados):
        if self._mudo:
            if self._mudo[-1] == "script" and self._conta_codigo:
                self.codigo += len(dados.strip())
            return
        if self._em_titulo:
            self.titulo = re.sub(r"\s+", " ", self.titulo + dados)[:300]
            return
        if self._em_h1:
            self.h1[-1] = re.sub(r"\s+", " ", self.h1[-1] + dados)[:300]
        if dados.strip():
            self._partes.append(dados)


SINAIS = {
    "whatsapp": re.compile(r"wa\.me/|api\.whatsapp\.com/|web\.whatsapp\.com/send|whatsapp://send|wa\.link/", re.I),
    "telefone": re.compile(r"href=[\"']?tel:", re.I),
    "google": re.compile(r"googletagmanager\.com/|google-analytics\.com/|\bgtag\(\s*[\"']config", re.I),
    "meta": re.compile(r"connect\.facebook\.net/|\bfbq\(\s*[\"']init", re.I),
}
SO_MEDICAO = re.compile(r"googletagmanager|google-analytics|googleadservices|doubleclick|facebook\.net|hotjar|clarity\.ms|tiktok|"
                        r"/_vercel/|/cdn-cgi/|analytics|gtag|pixel|cookie|consent", re.I)


# ------------------------------------------------------------------ padrões de página quebrada (sempre sem acento)

def _r(*partes: str) -> re.Pattern:
    return re.compile("|".join(partes))


_SOLTO = r"(?:ops|oops|opa|ooops|ah nao|desculpe|sorry)?[!,.\s]*"
SO_404 = re.compile(_SOLTO + r"(?:(?:erro|error|http|status|codigo)\s*)*404[\s:!.-]*(?:error|erro)?[!.]*$")
NAO_ENCONTRADA = _r(
    _SOLTO + r"(?:(?:erro|error|http|status|codigo)\s*)*404[\s:!.-]*(?:(?:page|file|pagina) )?(?:not found|nao encontrad[ao])[!.]*$",
    _SOLTO + r"(?:(?:a|esta|essa|sua|the|this|that) )?(?:pagina|page|conteudo|url|arquivo)(?: (?:solicitad[ao]|requested|que voce \w+|"
             r"you requested|you(?:'re| are) looking for))? ?(?:nao (?:foi |pode ser )?(?:encontrad[ao]|localizad[ao])|nao existe(?: mais)?|"
             r"(?:was )?not found|(?:can't|cannot|could not|couldn't) be found|doesn't exist|inexistente|indisponivel)[!.]*$",
    r"(?:not found|nada (?:foi )?encontrado|nao encontrad[ao])[!.]*$")
WORDPRESS = _r(r"there has been a critical error on (?:this|your) web ?site",
               r"(?:ha|houve|ocorreu) um erro critico (?:no seu|neste|nesse|em seu) (?:site|website)",
               r"(?:the|this) site is experiencing technical difficulties",
               r"o site esta (?:enfrentando|passando por|com) dificuldades tecnicas")
BANCO = _r(r"error establishing a database connection", r"erro ao estabelecer (?:uma )?(?:conexao|ligacao) (?:com o|ao) banco de dados",
           r"(?:nao foi possivel|could not|unable to|failed to|can't) (?:se )?(?:conectar|connect) (?:ao|com o|to)(?: the| local)? ?(?:banco de dados|database|mysql)",
           r"sqlstate\[\w+\] ?\[\d+\]", r"database connection (?:failed|error)")
PHP = re.compile(r"(?:fatal error|parse error|erro fatal) ?: .{0,600}? on line \d+", re.S)
ERRO_NA_TELA = _r(r"internal server error", r"service (?:temporarily )?unavailable", r"\bbad gateway\b", r"gateway time-?out",
                  r"bandwidth limit exceeded", r"resource limit is reached", r"limite de (?:recursos|banda|trafego) (?:excedid|atingid)",
                  r"too many connections", r"an error occurred in the application", r"the website encountered an unexpected error",
                  r"upstream (?:connect error|request timeout)", r"(?:shop|loja) (?:is currently|esta) (?:unavailable|indisponivel)",
                  r"this domain isn't connected to a website yet", r"deployment (?:has been|is) (?:paused|disabled)")
CODIGO_ANTES = re.compile(r"^(?:(?:erro|error|http|status)[\s:]*)*\d{3}[\s:!.|-]*")
MANUTENCAO = _r(r"briefly unavailable for scheduled maintenance", r"indisponivel (?:\w+ )?(?:para|por|devido a) (?:uma )?manutencao")
TITULO_MANUTENCAO = _r(r"(?:(?:o |este |nosso )?site )?(?:esta )?em (?:manutencao|construcao)[!.]*$",
                       r"(?:site )?(?:under|down for) (?:maintenance|construction)[!.]*$", r"maintenance(?: mode)?$")
SUSPENSA = _r(r"account (?:has been |is )?suspended", r"(?:esta |sua )?conta (?:foi |esta )?suspensa",
              r"(?:site|website|hospedagem|dominio) (?:foi |esta |has been |is )?(?:temporariamente )?(?:suspens[oa]|suspended)",
              r"contact your hosting provider for more information")
A_VENDA = _r(r"(?:this |the )?(?:web address|domain)(?: name)? (?:is|may be) (?:available )?for sale", r"dominio (?:esta )?a venda",
             r"buy this domain", r"compr(?:e|ar) este dominio", r"(?:domain|dominio) (?:is |esta )?(?:parked|estacionado)")
ESTACIONAMENTO = re.compile(r"sedoparking\.com|parkingcrew\.net|bodis\.com|parklogic\.com|parking-lander|cashparking|"
                            r"hugedomains\.com|afternic\.com/forsale|dan\.com/buy-domain|sedo\.com/search/details", re.I)
PASTA = re.compile(r"index of /")
PADRAO = _r(r"welcome to nginx", r"apache2 \w+ default page", r"iis windows(?: server)?$", r"test page for the (?:apache|nginx)",
            r"it works!?$", r"default web site page", r"welcome to (?:centos|openresty|caddy)", r"(?:plesk|cpanel).*default")
ROBO_TITULO = _r(r"just a moment\.*$", r"um momento\.*$", r"one moment, please\.*$", r"attention required! \| cloudflare", r"ddos-guard",
                 r"access denied", r"acesso negado", r"(?:verifying|verificando).{0,20}(?:human|humano)", r"human verification",
                 r"(?:security|bot|robot) (?:check|verification|challenge)", r"are you (?:a )?(?:human|robot)", r"checking your browser",
                 r"sucuri website firewall", r"you are being redirected")
ROBO_HTML = re.compile(r"/cdn-cgi/challenge-platform/h/|_cf_chl_opt|_Incapsula_Resource|sucuri_cloudproxy|px-captcha|"
                       r"/\.well-known/sgcaptcha|awsWafCookieDomainList|captcha-delivery\.com", re.I)
SEGUNDO_NIVEL = {"com", "net", "org", "gov", "edu", "co", "gob", "ac", "or", "ne", "gen", "ltd", "biz", "info"}


def dominio_principal(host: str) -> str:
    """lp.padaria.com.br e www.padaria.com.br são o mesmo site: padaria.com.br."""
    partes = host.lower().removeprefix("www.").rstrip(".").split(".")
    if len(partes) <= 2 or partes[-1].isdigit():
        return ".".join(partes)
    # no .br o registro é sempre no terceiro nível (com.br, med.br, adv.br...); as poucas exceções não atrapalham a comparação
    n = 3 if partes[-1] == "br" or len(partes[-1]) == 2 and partes[-2] in SEGUNDO_NIVEL else 2
    return ".".join(partes[-n:])


def _pedacos(titulo: str) -> list[str]:
    """"Página não encontrada | Padaria" vira os dois pedaços. Os dois-pontos ficam: "Erro 404: como resolver" é artigo."""
    return [p.strip() for p in re.split(r"\s[|»·•–—-]\s|\s*\|\s*", titulo) if p.strip()]


def _robo(v, pag: Pagina, titulo: str) -> bool:
    if v.cabecalho("cf-mitigated").lower() == "challenge" or v.cabecalho("x-amzn-waf-action"):
        return True
    curta = len(pag.texto) < 1200
    if ROBO_TITULO.match(titulo) and (curta or v.status in (403, 429, 503)):
        return True
    return bool(ROBO_HTML.search(v.html)) and (len(pag.texto) < 400 or v.status in (202, 403, 429, 503))


def _quebrada(v, pag: Pagina, titulo: str) -> str:
    """Procura na página as telas de erro que chegam com status 200. Devolve a causa, ou texto vazio."""
    texto = simples(pag.texto)
    n = len(texto)
    h1 = [simples(h) for h in pag.h1]
    # o WordPress que quebra no meio escreve o erro por último; artigo que cita a frase tem texto depois dela
    erro = next(reversed([*WORDPRESS.finditer(texto)]), None)
    if erro and (n < 900 or n - erro.end() < 300):
        return "wordpress"
    if n < 1500 and (BANCO.search(texto) or BANCO.search(titulo)):
        return "banco-de-dados"
    erro = PHP.search(texto)
    # artigo que ensina a corrigir o erro tem texto depois dele e fecha o HTML; página que morreu, não
    if erro and (n - (erro.end() - erro.start()) < 400 or not pag.fecha):
        return "php"
    if "suspendedpage" in v.final or n < 900 and (SUSPENSA.search(texto) or SUSPENSA.match(titulo)):
        return "suspensa"
    if ESTACIONAMENTO.search(v.final) or n < 1500 and (ESTACIONAMENTO.search(v.html) or A_VENDA.search(texto) or A_VENDA.search(titulo)):
        return "a-venda"
    if PASTA.match(titulo):
        return "pasta-aberta"
    if n < 3500 and PADRAO.match(titulo):
        return "pagina-padrao"
    if "error404" in pag.classe.split() or any(NAO_ENCONTRADA.match(h) for h in h1):
        return "nao-encontrada"
    pedacos = _pedacos(titulo)
    no_titulo = any(NAO_ENCONTRADA.match(p) or SO_404.match(p) for p in pedacos)
    # "Erro 404" sozinho também é nome de artigo: aí o título da aba traz uma frase com 404 no meio
    if n < 900 and (no_titulo or any(SO_404.match(h) for h in h1) and "404" not in titulo):
        return "nao-encontrada"
    if re.search(r"/(?:404|not-found|pagina-nao-encontrada|nao-encontrad[ao])(?:\.\w+)?/?$", urlsplit(v.final).path.lower()):
        return "nao-encontrada"
    if n < 900 and (MANUTENCAO.search(texto) or any(TITULO_MANUTENCAO.match(x) for x in [titulo, *h1])):
        return "manutencao"
    if n < 600 and (ERRO_NA_TELA.search(texto) or ERRO_NA_TELA.match(CODIGO_ANTES.sub("", titulo))):
        return "erro-na-tela"
    if n < 3 and not pag.visuais:
        monta = [s for s in pag.scripts if not SO_MEDICAO.search(s)]
        if not monta and (pag.codigo < 400 or SINAIS["google"].search(v.html) and pag.codigo < 1500):
            return "em-branco"
    return ""


def _mudou(v, l: Leitura, site, ref: dict) -> str:
    """Compara com o que a página costuma ser. Só vale depois de uma leitura boa."""
    if ref.get("host"):
        antes, agora = dominio_principal(ref["host"]), dominio_principal(l.host)
        if agora != antes and agora != dominio_principal(urlsplit(site.endereco).hostname or ""):
            return "outro-site"
        if l.caminho in ("", "/") and ref.get("caminho", "/") not in ("", "/") and agora == antes:
            return "foi-para-a-inicial"
    tamanhos = ref.get("tamanhos") or []
    if len(tamanhos) >= 3 and not v.enorme:
        costuma = median(tamanhos)
        if ref.get("fechava", 0) >= 3 and not l.fecha and (v.cortado or l.tamanho < costuma * 0.85):
            return "cortada"
        if costuma >= 600 and l.tamanho < 150 and l.tamanho < costuma * 0.1:
            return "encolheu"
    return ""


# ------------------------------------------------------------------ o que o navegador faz com a resposta

UM_DIA = 86400
# sem um "tipo/subtipo" que diga algo, o navegador decide pelo começo do conteúdo
TIPO_QUE_DIZ_ALGO = re.compile(r"(?!(?:unknown|application)/unknown\b)[\w.+-]+/[\w.+-]+")
TIPO_DE_PAGINA = re.compile(r"[^;]*(?:html|[/+]xml\b)")
TIPO_DE_MIDIA = re.compile(r"(?:image|video|audio)/|application/pdf")
TIPO_DE_CODIGO = re.compile(r"text/plain|[^;]*(?:json|javascript|css)")
COMECO_DE_PAGINA = re.compile(r"<(?:[a-z!]|\?xml)", re.I)
# antes do código pode vir espaço, comentário e a linha do XML. O "+" e o "?>" não deixam voltar atrás: sem eles, uma página só de
# comentários seguraria o vigia
CODIGO_DE_PAGINA = re.compile(r"(?>[\s\ufeff]+|<!--.*?-->|<\?xml\b[^>]*>)*+<(?:\?php|!doctype\s+html|html|head|body|meta|title)\b", re.I | re.S)


def le_conteudo(tipo: str) -> bool:
    """Página, texto puro e resposta sem tipo: o que vem dentro diz se está boa. PDF e imagem bastam abrir. JSON também, a não ser
    que a pessoa tenha pedido um texto."""
    tipo = tipo.strip().lower()
    if TIPO_DE_MIDIA.match(tipo):
        return False
    return not TIPO_QUE_DIZ_ALGO.match(tipo) or bool(TIPO_DE_PAGINA.match(tipo)) or tipo.startswith("text/plain")


def _comeco(v) -> str:
    return v.html.lstrip("\ufeff \t\r\n")[:100]


def como_abre(v) -> str:
    """O que o navegador faz com a resposta: monta a "pagina", mostra o "codigo", baixa o "arquivo" ou exibe a "midia"."""
    tipo = v.cabecalho("Content-Type").strip().lower()
    if v.cabecalho("Content-Disposition").strip().lower().startswith("attachment"):
        return "arquivo"
    if TIPO_DE_MIDIA.match(tipo):
        return "midia"
    if not TIPO_QUE_DIZ_ALGO.match(tipo):
        comeco = _comeco(v)
        return "arquivo" if not v.e_html else "pagina" if v.ilegivel or not comeco or COMECO_DE_PAGINA.match(comeco) else "codigo"
    if TIPO_DE_PAGINA.match(tipo):
        return "pagina"
    return "codigo" if TIPO_DE_CODIGO.match(tipo) else "arquivo"


def avaliar(v, site, ref: dict | None = None, lenta_a_partir_de: float = 8, limite: float = 20) -> Leitura:
    """`v` é a visita; `ref` é o que o vigia aprendeu das leituras boas; `ref["aceitas"]`, o que a pessoa disse ser normal."""
    ref = ref or {}
    aceitas = set(ref.get("aceitas", ()))
    destino = urlsplit(v.final)
    l = Leitura("ok", segundos=v.segundos, status=v.status, host=destino.hostname or "", ip=v.ip, caminho=destino.path or "/",
                certificado=v.certificado)

    def problema(estado: str, causa: str, **dados) -> Leitura:
        l.estado, l.causa = estado, causa
        l.frase, l.dica = frases.da_causa(causa, host=l.host, limite=f"{limite:g}", destino=l.host, **dados)
        return l

    if v.falha:
        ts = float(v.detalhe) if v.falha.startswith("certificado-") and v.detalhe.replace(".", "", 1).isdigit() else 0
        return problema("fora", v.falha, data=frases.data(ts) if ts else "data desconhecida")

    pag = Pagina(v.html)
    titulo = simples(pag.titulo)
    l.titulo, l.tamanho, l.fecha = pag.titulo.strip()[:120], len(pag.texto), pag.fecha
    l.sinais = tuple(n for n, r in SINAIS.items() if r.search(v.html)) + (("formulario",) if pag.formulario else ())

    if v.aplicativo and not pag.texto:
        # mandou abrir o WhatsApp ou o telefone: não há página para conferir, só o texto que a pessoa pediu
        if site.precisa_ter and _falta(site.precisa_ter, v.html):
            return problema("quebrada", "texto-sumiu", texto=site.precisa_ter)
        l.arquivo = True
        return l
    if _robo(v, pag, titulo):
        return l if "robo" in aceitas else problema("bloqueada", "robo")
    if v.status in (403, 406, 429):
        causa = f"http-{v.status}"
        return l if causa in aceitas else problema("bloqueada", causa)
    if not 200 <= v.status < 300:
        return problema("fora", f"http-{v.status}")
    como = como_abre(v)
    l.arquivo = como != "pagina" or _comeco(v).startswith(("{", "["))       # há sistema que manda JSON dizendo que é página
    causa = {"codigo": "virou-codigo", "arquivo": "virou-arquivo"}.get(como, "")
    if causa and causa not in aceitas:
        # O código do próprio site à mostra é defeito desde a primeira visita. O resto, só em endereço que costuma abrir como
        # página: JSON, planilha e texto puro vigiados de propósito bastam abrir
        tipo = v.cabecalho("Content-Type").lower()
        cru = "php" in tipo and "serialized" not in tipo or como == "codigo" and bool(CODIGO_DE_PAGINA.match(v.html[:20000]))
        if cru or ref.get("paginas", ref.get("fechava", 0)) >= 3 and not ref.get("arquivo"):
            # "Internal Server Error" em texto puro é erro do servidor, e dizer isso ajuda mais
            dentro = "" if cru or not v.e_html else _quebrada(v, pag, titulo)
            return problema("quebrada", causa if dentro in ("", "em-branco", *aceitas) else dentro)
    if not v.e_html or v.ilegivel:
        # numa resposta enorme, lida só até o limite, o texto pode vir depois
        if site.precisa_ter and v.texto is not None and not v.enorme and _falta(site.precisa_ter, v.texto):
            return problema("quebrada", "texto-sumiu", texto=site.precisa_ter)
        return l

    causa = _quebrada(v, pag, titulo)
    if causa == "em-branco" and como != "pagina" and v.html.strip():
        causa = ""      # "OK" e "1" em texto puro são a resposta inteira, não uma página vazia
    if causa and causa not in aceitas:
        return problema("quebrada", causa)
    if site.precisa_ter and _falta(site.precisa_ter, pag.texto + " " + pag.titulo, v.html):
        return problema("quebrada", "texto-sumiu", texto=site.precisa_ter)
    pedido = urlsplit(site.endereco).path.lower()
    if re.search(r"/wp-login\.php$", l.caminho) and "wp-login" not in pedido and "pede-login" not in aceitas:
        return problema("quebrada", "pede-login")
    causa = _mudou(v, l, site, ref)
    if causa and causa not in aceitas:
        return problema("quebrada", causa)

    l.monta_com_js = como == "pagina" and l.tamanho < 40 and not pag.visuais and bool(pag.scripts or pag.codigo > 400)
    if l.monta_com_js:
        l.scripts = tuple(s for s in pag.scripts if not SO_MEDICAO.search(s))
    if v.segundos >= lenta_a_partir_de:
        return problema("lenta", "lenta", segundos=frases.numero(v.segundos))
    for sinal, vezes in (ref.get("sinais") or {}).items():
        if vezes >= 3 and sinal not in l.sinais and f"sinal-{sinal}" not in aceitas:
            return problema("atencao", f"sinal-{sinal}")
    return l


def aprender(ref: dict, l: Leitura, agora: float) -> dict:
    """Atualiza o que é normal nesta página. Só leitura boa ensina."""
    if l.estado != "ok" or not l.status:
        return ref
    novo = dict(ref)
    novo["host"], novo["caminho"] = l.host, l.caminho
    novo["tamanhos"] = ([*ref.get("tamanhos", []), l.tamanho])[-7:]
    novo["fechava"] = min(9, ref.get("fechava", 0) + 1) if l.fecha else 0
    # Endereço de sistema que mostra uma página por um tempo não vira página: só depois de um dia inteiro assim, contado da
    # primeira vez que ele abriu como página. E página conhecida que entrega um PDF uma vez continua sendo página.
    era = ref.get("paginas", ref.get("fechava", 0))
    novo["paginas"] = 0 if l.arquivo or l.status >= 400 else min(9, era + 1)
    if l.arquivo and era < 3 or ref.get("arquivo") and not era:
        novo["arquivo"] = agora
    elif agora - ref.get("arquivo", 0) >= UM_DIA:
        novo["arquivo"] = 0
    if novo["paginas"] >= 9 and not novo.get("arquivo") and ref.get("aceitas"):
        # voltou a ser página: se virar arquivo de novo, é notícia de novo
        novo["aceitas"] = [c for c in ref["aceitas"] if c not in ("virou-codigo", "virou-arquivo")]
    antes = ref.get("sinais") or {}
    novo["sinais"] = {s: min(9, antes.get(s, 0) + 1) for s in l.sinais}
    return novo


def aceitar(ref: dict, causa: str, l: Leitura | None = None) -> dict:
    """A pessoa disse que é assim mesmo: o que mudou passa a ser o normal."""
    novo = dict(ref)
    if causa in ("outro-site", "foi-para-a-inicial", "encolheu", "cortada", "virou-codigo", "virou-arquivo"):
        for k in ("host", "caminho", "tamanhos", "fechava", "paginas"):
            novo.pop(k, None)
    if causa in ("virou-codigo", "virou-arquivo"):
        novo.pop("sinais", None)
        novo["arquivo"] = 1.0       # a próxima visita acerta a hora: só um dia inteiro como página desfaz o que a pessoa disse
    if causa.startswith("sinal-"):
        novo["sinais"] = {k: v for k, v in (ref.get("sinais") or {}).items() if k != causa[6:]}
    elif causa not in ("outro-site", "foi-para-a-inicial", "encolheu", "cortada"):
        novo["aceitas"] = sorted({*ref.get("aceitas", ()), causa})
    return novo
