"""Quando o registro do domínio vence, pelo RDAP, a consulta pública e gratuita dos próprios registros (no Brasil, o Registro.br)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin

from . import __version__, rede
from .avaliacao import dominio_principal

LISTA = "https://data.iana.org/rdap/dns.json"
DIAS_DO_DOMINIO = (30, 15, 7, 3, 1, 0)
# endereço emprestado de uma plataforma: o registro é dela, não da pessoa
PLATAFORMAS = {"wixsite.com", "netlify.app", "vercel.app", "github.io", "web.app", "firebaseapp.com", "pages.dev", "workers.dev",
               "myshopify.com", "lovable.app", "herokuapp.com", "blogspot.com", "wordpress.com", "webflow.io", "framer.website",
               "azurewebsites.net", "onrender.com", "carrd.co", "canva.site", "google.com", "hotmart.com", "kiwify.com.br"}


def dominio_a_vigiar(host: str) -> str:
    """Texto vazio quando não há registro para acompanhar: IP, rede local, final reservado ou plataforma."""
    d = dominio_principal(rede.host_ascii(host.lower()))
    if "." not in d or d.replace(".", "").isdigit() or d in PLATAFORMAS or host in rede.MAPA:
        return ""
    return "" if d.rsplit(".", 1)[1] in ("example", "exemplo", "test", "local", "localhost", "lan", "internal", "invalid") else d


def _json(endereco: str, prazo: rede.Prazo) -> tuple[int, dict]:
    for _ in range(4):
        r = rede.pedir("GET", endereco, {"User-Agent": f"VigiaDeSites/{__version__}", "Accept": "application/rdap+json, application/json"},
                       prazo=prazo)
        if r.status in (301, 302, 303, 307, 308) and r.cabecalho("Location"):
            endereco = urljoin(endereco, r.cabecalho("Location"))
            continue
        try:
            return r.status, json.loads(r.corpo.decode("utf-8", "replace"))
        except ValueError:
            return r.status, {}
    return 0, {}


def _servidores(pasta: Path, prazo: rede.Prazo) -> dict[str, str]:
    """A lista de quem responde por cada final (.br, .com). Muda pouco: vale por 30 dias."""
    arquivo = pasta / "rdap.json"
    try:
        if time.time() - arquivo.stat().st_mtime < 30 * 86400:
            return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    _, dados = _json(LISTA, prazo)
    mapa = {final: enderecos[0] for finais, enderecos in dados.get("services", []) for final in finais if enderecos}
    if mapa:
        try:
            arquivo.write_text(json.dumps(mapa), encoding="utf-8")
        except OSError:
            pass
    return mapa


def _data(texto: str) -> float | None:
    try:
        d = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError:
        return None


def consultar(dominio: str, pasta: Path) -> dict:
    """{"vence": instante ou None, "erro": texto}. "Não consegui saber" nunca vira "está tudo certo"."""
    prazo = rede.Prazo(25)
    try:
        base = _servidores(pasta, prazo).get(dominio.rsplit(".", 1)[-1])
        if not base:
            return {"vence": None, "erro": "O registro deste final de endereço não informa a data."}
        candidatos = [dominio] + ([dominio.split(".", 1)[1]] if dominio.count(".") >= 2 else [])
        for d in candidatos:
            status, dados = _json(f"{base.rstrip('/')}/domain/{quote(d)}", prazo)
            if status == 200:
                for ev in dados.get("events", []):
                    if ev.get("eventAction") == "expiration" and _data(str(ev.get("eventDate", ""))):
                        return {"vence": _data(ev["eventDate"]), "erro": ""}
                return {"vence": None, "erro": "O registro não informou a data."}
            if status not in (400, 404):
                return {"vence": None, "erro": f"O registro respondeu com o erro {status}.", "tentar": True}
        return {"vence": None, "erro": "O registro não conhece este domínio."}
    except rede.Falha:
        return {"vence": None, "erro": "Não consegui falar com o registro do domínio.", "tentar": True}


def degrau(falta: float, degraus: tuple) -> float | None:
    """O aviso da vez: com 6 dias e meio e os degraus 14, 7, 3 e 1, é o de 7."""
    valem = [d for d in degraus if falta <= d]
    return min(valem) if valem else None


def degraus_do_certificado(inicio: float, fim: float) -> tuple:
    """Certificado de 90 dias avisa com 14. Os novos, mais curtos, avisam com um quarto da validade: o de 6 dias, com 1 e meio."""
    primeiro = min(14.0, (fim - inicio) / 86400 / 4)
    return tuple(sorted({primeiro, *(d for d in (7.0, 3.0, 1.0) if d < primeiro)}, reverse=True))
