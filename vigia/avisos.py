"""Monta as mensagens e entrega em cada canal.

Todo envio passa pela fila gravada em disco (ver servico.py). Aqui cada canal só tenta uma vez e diz o que deu errado.
"""
from __future__ import annotations

import json
import re
import smtplib
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from urllib.parse import quote

from . import __version__, frases, rede
from .config import Canal, ErroDeConfig

PRAZO = 20


class ErroDeEnvio(Exception):
    """`definitivo`: insistir não adianta, alguém precisa corrigir o ajuste. `descartar`: o canal recusou o próprio texto."""

    def __init__(self, frase: str, definitivo: bool = False, descartar: bool = False, esperar: float = 0):
        super().__init__(frase)
        self.definitivo, self.descartar, self.esperar = definitivo, descartar, esperar


# ------------------------------------------------------------------ texto

ROTULO = {"fora": "🔴 Fora do ar", "quebrada": "🔴 Página quebrada", "bloqueada": "⚪ Não consigo conferir", "lenta": "🟡 Página lenta",
          "atencao": "🟡 Atenção"}
AINDA = {"fora": "🔴 Ainda fora do ar", "quebrada": "🔴 Ainda quebrada"}


def _verba(e: dict) -> str:
    if e.get("anuncio", "nao") == "nao":
        return ""
    quem = frases.ANUNCIO[e["anuncio"]]
    if not e.get("verba"):
        return f"{quem} ligado para esta página."
    por_hora = frases.dinheiro(e["verba"] / 24, e["moeda"])
    return f"{quem}: {frases.dinheiro(e['verba'], e['moeda'])} por dia para esta página, cerca de {por_hora} por hora."


def titulo_do_evento(e: dict) -> str:
    if e["tipo"] == "fechou":
        return f"🟢 Voltou: {e['nome']}"
    if e["tipo"] in ("certificado", "dominio"):
        return f"🟡 {'Certificado' if e['tipo'] == 'certificado' else 'Domínio'} vencendo: {e['nome']}" if e.get("falta", 0) >= 0 \
            else f"🔴 Domínio vencido: {e['nome']}"
    if e["tipo"] in ("parado", "sistema", "teste"):
        return e["titulo"]
    if e["instavel"] and e["grupo"] == "queda":
        return f"🔴 {'Ainda cai e volta' if e['tipo'] == 'lembrete' else 'Cai e volta'}: {e['nome']}"
    return f"{(AINDA if e['tipo'] == 'lembrete' else ROTULO).get(e['estado'], ROTULO[e['estado']])}: {e['nome']}"


def _linhas(e: dict, agora: float) -> list[str]:
    if e["tipo"] in ("certificado", "dominio", "parado", "sistema", "teste"):
        return [e["frase"]]
    if e["tipo"] == "fechou":
        ini, fim = e["inicio"], e["fim"]
        saida = [f"Ficou com problema de {frases.quando(ini, agora)} a {frases.quando(fim, agora)} ({frases.duracao(fim - ini)})."]
        if e.get("parado"):
            a, b = e["parado"]
            saida.append(f"O vigia ficou parado de {frases.quando(a, agora)} a {frases.quando(b, agora)}, então a volta pode ter sido antes.")
        elif e.get("verba") and e.get("anuncio") != "nao":
            gasto = frases.dinheiro(e["verba"] * (fim - ini) / 86400, e["moeda"])
            saida.append(f"Verba estimada nesse tempo: {gasto} (a verba do dia dividida por 24 horas).")
        if e.get("anuncio", "nao") != "nao":
            saida.append("Se você pausou o anúncio, já pode ligar de novo.")
        return saida + [e["endereco"]]
    saida = [e["frase"]]
    desde = f"Desde {frases.quando(e['inicio'], agora)}"
    calado = not e.get("lembrar")       # quem ligou os lembretes recebe outros avisos antes disso
    if e["instavel"]:
        saida.append(f"Problema desde {frases.quando(e['inicio'], agora)}. A página ora abre, ora falha." +
                     " Só aviso de novo se ela cair de vez ou quando passar 30 minutos sem falhar." * calado)
    elif e["tipo"] == "lembrete":
        saida.append(f"{desde}, há {frases.duracao(agora - e['inicio'])}.")
    elif e.get("de_vez"):
        saida.append(f"{desde}, todas as visitas falharam. Antes disso ela caía e voltava." + " Só aviso de novo quando ela passar 30 minutos sem falhar." * calado)
    else:
        saida.append(f"{desde}. Conferi {frases.vezes(e['vezes'])} antes de avisar.")
    if e.get("so_para"):
        saida.append(frases.SO_PARA[e["so_para"]])
    if e["grupo"] == "queda" and _verba(e):
        saida.append(_verba(e))
    fazer = "pause o anúncio até resolver. " if e["grupo"] == "queda" and e.get("anuncio", "nao") != "nao" else ""
    saida.append(f"O que fazer: {fazer + e['dica'] if fazer else e['dica'][:1].lower() + e['dica'][1:]}")
    return saida + [e["endereco"]]


def montar(eventos: list[dict], agora: float) -> tuple[str, str]:
    """(título, texto). Vários acontecimentos juntos viram uma mensagem só."""
    if len(eventos) == 1:
        e = eventos[0]
        return titulo_do_evento(e), "\n".join(_linhas(e, agora))
    # de cada página vale a última notícia: quem caiu e já voltou não pede para pausar o anúncio
    ultima = {(e.get("site"), e["nome"]): e for e in eventos if e.get("grupo") == "queda" and e["tipo"] != "lembrete"}
    caidas = [e for e in ultima.values() if e["tipo"] == "abriu"]
    quedas, voltas = len(caidas), len(ultima) - len(caidas)
    outros = sum(1 for e in eventos if e.get("grupo") != "queda" or e["tipo"] == "lembrete")
    partes = [f"{quedas} {'página' if quedas == 1 else 'páginas'} com problema"] * bool(quedas)
    partes += [f"{voltas} {'voltou' if voltas == 1 else 'voltaram'}"] * bool(voltas)
    partes += [f"{outros} {'outro aviso' if outros == 1 else 'outros avisos'}"] * bool(outros)
    titulo = ("🔴 " if quedas else "🟢 " if voltas and not outros else "🟡 ") + ", ".join(partes)
    corpo = []
    verba = sum(e.get("verba") or 0 for e in caidas if e.get("anuncio") != "nao")
    if verba:
        corpo.append(f"Verba apontando para essas páginas: {frases.dinheiro(verba, eventos[0]['moeda'])} por dia. Pause os anúncios até resolver.")
    for e in eventos:
        if len(eventos) <= 5:
            corpo.append(titulo_do_evento(e) + "\n" + "\n".join(x for x in _linhas(e, agora) if not x.startswith(("O que fazer: pause", "Se você pausou"))))
        else:
            quando = f"de {frases.quando(e['inicio'], agora)} a {frases.quando(e['fim'], agora)}" if e["tipo"] == "fechou" else \
                f"desde {frases.quando(e['inicio'], agora)}. {e['frase']}" if "inicio" in e else e["frase"]
            corpo.append(f"{titulo_do_evento(e)}, {quando}" if "inicio" in e else f"{titulo_do_evento(e)}. {quando}")
    return titulo, ("\n\n" if len(eventos) <= 5 else "\n").join(corpo)


def _medir(texto: str, tipo: str) -> int:
    if tipo == "ntfy":
        return len(texto.encode("utf-8"))
    if tipo == "slack":
        return len(_slack(texto))
    return len(texto.encode("utf-16-le")) // 2


# folga de alguns caracteres sobre o limite que cada serviço publica
LIMITES = {"telegram": 4000, "discord": 1900, "slack": 3800, "ntfy": 3600, "whatsapp": 4000}


def partir(titulo: str, texto: str, tipo: str) -> list[str]:
    """Divide pelo tamanho que o canal aceita, sem cortar uma linha ao meio quando dá."""
    limite = LIMITES.get(tipo)
    if not limite:
        return [texto]
    limite -= _medir(titulo, tipo) + 12
    partes, atual = [], ""
    for linha in texto.split("\n"):
        while _medir(linha, tipo) > limite:
            corte = limite // 4
            partes += [atual, linha[:corte]] if atual else [linha[:corte]]
            atual, linha = "", linha[corte:]
        junto = f"{atual}\n{linha}" if atual else linha
        if _medir(junto, tipo) > limite:
            partes.append(atual)
            atual = linha
        else:
            atual = junto
    return [p.strip("\n") for p in partes + [atual] if p.strip()] or [texto]


# ------------------------------------------------------------------ entrega

def _slack(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _json(endereco: str, corpo: dict | None, cabecalhos: dict | None = None, metodo: str = "POST") -> tuple[int, dict, str, rede.Resposta]:
    dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8") if corpo is not None else None
    cab = {"User-Agent": f"VigiaDeSites/{__version__}", "Accept": "application/json", **(cabecalhos or {})}
    if dados is not None:
        cab["Content-Type"] = "application/json; charset=utf-8"
    try:
        r = rede.pedir(metodo, endereco, cab, dados, prazo=rede.Prazo(PRAZO), exigir_certificado=True)
    except rede.Falha as e:
        frase, _ = frases.da_causa(e.causa, host="do serviço de avisos", limite=str(PRAZO))
        raise ErroDeEnvio(f"Não consegui falar com o serviço. {frase}") from None
    except ValueError:
        raise ErroDeEnvio("O endereço do aviso está escrito errado.", definitivo=True) from None
    texto = r.corpo.decode("utf-8", "replace")
    try:
        lido = json.loads(texto)
    except ValueError:
        lido = {}
    return r.status, lido if isinstance(lido, dict) else {}, texto, r


def _conferir(status: int, dados: dict, r: rede.Resposta, servico: str) -> None:
    if 200 <= status < 300:
        return
    if status == 429:
        pedido = (dados.get("parameters") or {}).get("retry_after") or dados.get("retry_after") or r.cabecalho("Retry-After") or 30
        try:
            espera = float(pedido)
        except ValueError:
            espera = 30.0
        raise ErroDeEnvio(f"O {servico} pediu para esperar um pouco.", esperar=min(max(espera, 1), 3600) + 1)
    if status in (401, 403, 404, 410) or 300 <= status < 400:
        raise ErroDeEnvio(f"O {servico} recusou o endereço ou a chave (erro {status}). Confira o ajuste deste aviso.", definitivo=True)
    if status in (400, 413, 422):
        raise ErroDeEnvio(f"O {servico} não aceitou a mensagem (erro {status}).", descartar=True)
    raise ErroDeEnvio(f"O {servico} respondeu com o erro {status}.")


def _telegram(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    base = c.valor("servidor", "https://api.telegram.org").rstrip("/")
    # sem parse_mode: um "<" no nome do site não pode derrubar o aviso
    status, dados, _, r = _json(f"{base}/bot{c.valor('robo')}/sendMessage",
                                {"chat_id": c.valor("conversa"), "text": f"{titulo}\n{texto}", "link_preview_options": {"is_disabled": True}})
    motivo = str(dados.get("description", "")).lower()
    if status == 401 or status == 404:
        raise ErroDeEnvio("O Telegram não reconheceu a chave do robô.", definitivo=True)
    if "chat not found" in motivo:
        raise ErroDeEnvio("O Telegram não achou a conversa. Mande um \"oi\" para o robô e escolha a conversa de novo.", definitivo=True)
    if status == 403:
        raise ErroDeEnvio("O robô está bloqueado ou saiu dessa conversa do Telegram.", definitivo=True)
    _conferir(status, dados, r, "Telegram")


def _discord(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    e = c.valor("endereco")
    status, dados, _, r = _json(e + ("&" if "?" in e else "?") + "wait=true",
                                {"content": f"**{titulo}**\n{texto}", "allowed_mentions": {"parse": []}})
    _conferir(status, dados, r, "Discord")


def _slack_envio(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    status, dados, corpo, r = _json(c.valor("endereco"), {"text": f"*{_slack(titulo)}*\n{_slack(texto)}"})
    _conferir(status, dados, r, "Slack")
    if corpo.strip() != "ok":
        raise ErroDeEnvio("O Slack respondeu, mas não confirmou o envio.")


def _ntfy(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    grave = any(e.get("grupo") == "queda" and e["tipo"] != "fechou" for e in eventos)
    corpo = {"topic": c.valor("assunto"), "title": titulo, "message": texto, "priority": 4 if grave else 3}
    if len(eventos) == 1 and eventos[0].get("endereco"):
        corpo["click"] = eventos[0]["endereco"]
    chave = c.valor("chave")
    status, dados, _, r = _json(c.valor("servidor", "https://ntfy.sh").rstrip("/") + "/", corpo, {"Authorization": f"Bearer {chave}"} if chave else None)
    _conferir(status, dados, r, "ntfy")


def _whatsapp(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    numero = c.valor("numero")
    numero = numero if "@" in numero else re.sub(r"\D", "", numero)
    destino = f"{c.valor('servidor').rstrip('/')}/message/sendText/{quote(c.valor('instancia'), safe='')}"
    completo, chave = f"{titulo}\n{texto}", {"apikey": c.valor("chave")}
    status, dados, _, r = _json(destino, {"number": numero, "text": completo}, chave)
    if status == 400 and "textMessage" in json.dumps(dados):  # Evolution API 1.x usa outro formato
        status, dados, _, r = _json(destino, {"number": numero, "textMessage": {"text": completo}}, chave)
    _conferir(status, dados, r, "WhatsApp (Evolution API)")


def _webhook(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    campos = ("tipo", "nome", "endereco", "estado", "causa", "frase", "dica", "inicio", "fim", "instavel", "de_vez", "so_para",
              "anuncio", "verba")
    status, dados, _, r = _json(c.valor("endereco"), {"app": "vigia-de-sites", "titulo": titulo, "texto": texto,
                                                      "eventos": [{k: e[k] for k in campos if k in e} for e in eventos]})
    _conferir(status, dados, r, "endereço")


def _email(c: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    servidor, porta = c.valor("servidor"), int(c.valor("porta", "587"))
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = titulo, c.valor("de"), c.valor("para")
    m["Date"], m["Message-ID"] = formatdate(localtime=True), make_msgid(domain="vigia-de-sites.local")
    m.set_content(texto)
    ctx = rede.contexto_do_sistema()
    # sem o "[127.0.0.1]", o Python procuraria na rede o nome deste computador e o contaria ao servidor de e-mail
    comum = {"local_hostname": "[127.0.0.1]", "timeout": PRAZO}
    try:
        with (smtplib.SMTP_SSL(servidor, porta, context=ctx, **comum) if porta == 465 else smtplib.SMTP(servidor, porta, **comum)) as s:
            if porta != 465:
                s.ehlo()
                if s.has_extn("starttls"):
                    s.starttls(context=ctx)
                    s.ehlo()
                elif servidor not in ("127.0.0.1", "localhost"):
                    raise ErroDeEnvio("O servidor de e-mail não oferece conexão segura, e a senha iria aberta. Tente a porta 465.", definitivo=True)
            if c.valor("usuario"):
                s.login(c.valor("usuario"), c.valor("senha"))
            s.send_message(m)
    except smtplib.SMTPAuthenticationError:
        raise ErroDeEnvio("O e-mail recusou o usuário ou a senha. No Gmail, use uma senha de app.", definitivo=True) from None
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused):
        raise ErroDeEnvio("O servidor de e-mail recusou o remetente ou o destinatário.", definitivo=True) from None
    except (smtplib.SMTPException, OSError) as e:
        raise ErroDeEnvio(f"Não consegui falar com o servidor de e-mail ({type(e).__name__}).") from None


ENTREGA = {"telegram": _telegram, "discord": _discord, "slack": _slack_envio, "email": _email, "ntfy": _ntfy, "whatsapp": _whatsapp,
           "webhook": _webhook}


def enviar(canal: Canal, titulo: str, texto: str, eventos: list[dict]) -> None:
    try:
        ENTREGA[canal.tipo](canal, titulo, texto, eventos)
    except ErroDeConfig as e:
        raise ErroDeEnvio(str(e), definitivo=True) from None


def conversas_do_telegram(robo: str, servidor: str = "") -> list[dict]:
    """Depois que a pessoa manda um "oi" para o robô, lista as conversas dele. Evita caçar o número da conversa na mão."""
    status, dados, _, r = _json(f"{(servidor or 'https://api.telegram.org').rstrip('/')}/bot{robo}/getUpdates", None, metodo="GET")
    if status in (401, 404):
        raise ErroDeEnvio("O Telegram não reconheceu a chave do robô.", definitivo=True)
    if status == 409:
        raise ErroDeEnvio("Este robô já está ligado a outro programa. Crie um só para o vigia.", definitivo=True)
    _conferir(status, dados, r, "Telegram")
    achadas = {}
    for u in dados.get("result", []):
        for bloco in u.values():
            chat = bloco.get("chat") if isinstance(bloco, dict) else None
            if chat and "id" in chat:
                nome = chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or str(chat["id"])
                achadas[chat["id"]] = {"id": str(chat["id"]), "nome": nome}
    return list(achadas.values())
