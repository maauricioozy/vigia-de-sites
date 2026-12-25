"""A regra que decide quando avisar: nem na primeira piscada, nem dez vezes pela mesma queda.

Função pura: recebe o que se sabia da página e a leitura nova, devolve o que se sabe agora e o que aconteceu. Não fala com a
rede, com o banco nem com o relógio, e por isso cada regra tem um teste.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass

PESO = {"ok": 0, "atencao": 1, "lentidao": 1, "bloqueio": 2, "queda": 3}
# o que uma leitura desmente: página lenta é página que abre, então derruba a suspeita de queda
DESMENTE = {"ok": ("queda", "bloqueio", "lentidao", "atencao"), "lentidao": ("queda", "bloqueio", "atencao"),
            "atencao": ("queda", "bloqueio", "lentidao"), "queda": ("bloqueio", "lentidao", "atencao"), "bloqueio": ()}


@dataclass(frozen=True)
class Regras:
    confirmar: float = 300          # segundos seguidos com problema antes de avisar
    visitas: int = 3                # visitas seguidas com problema antes de avisar uma queda, no mínimo
    vezes: int = 3                  # o mesmo, para lentidão, bloqueio e sinal que sumiu
    espera_menor: float = 1800      # o mesmo, para bloqueio e para sinal que sumiu
    estavel: float = 1800           # página que cai e volta só é dada como boa depois deste tempo sem falhar
    janela: float = 3600            # quanto tempo para trás conta para dizer que ela cai e volta
    lembrar: float = 0


def novo() -> dict:
    return {"suspeitas": {}, "incidente": None, "ultima_volta": None, "hora": []}


def esquecer_suspeitas(e: dict) -> dict:
    """Depois de um tempo sem visitar (computador desligado, sem internet), não dá para dizer "seguidas"."""
    e = copy.deepcopy(e)
    e["suspeitas"], e["hora"] = {}, []
    aberto = e["incidente"]
    if aberto:
        aberto.update(boas=0, primeira_boa=None)
        if not aberto.get("de_vez"):    # quem já foi avisado de que ela caiu de vez continua vendo a mesma hora
            aberto["sem_abrir"] = None
    return e


def avancar(e: dict, grupo: str, causa: str, ts: float, regras: Regras) -> tuple[dict, list[tuple[str, dict]]]:
    e = copy.deepcopy(e)
    eventos: list[tuple[str, dict]] = []
    ruim = grupo == "queda"
    e["hora"] = [x for x in e["hora"] if ts - x[0] < regras.janela][-119:] + [[ts, ruim]]

    for g in DESMENTE[grupo]:
        e["suspeitas"].pop(g, None)
    if grupo != "ok":
        s = e["suspeitas"].setdefault(grupo, {"inicio": ts, "vezes": 0})
        s.update(causa=causa, vezes=s["vezes"] + 1, ultima=ts)

    aberto = e["incidente"]
    # site barrado não prova que voltou; por isso o bloqueio não conta como leitura boa durante uma queda
    melhorou = bool(aberto) and PESO[grupo] < PESO[aberto["grupo"]] and not (grupo == "bloqueio" and aberto["grupo"] == "queda")
    if aberto:
        if grupo == aberto["grupo"]:
            aberto.update(boas=0, primeira_boa=None, causa_agora=causa, vezes=aberto["vezes"] + 1)
            aberto.pop("parado", None)      # vista com problema depois da parada: não foi ali que ela voltou
            if aberto["instavel"]:
                # quem foi avisado de que ela cai e volta precisa saber quando ela cai de vez: a decisão sobre o anúncio muda.
                # O prazo é a mesma janela que diz se uma página cai e volta, e a notícia sai uma vez só por incidente.
                aberto["sem_abrir"] = aberto.get("sem_abrir") or ts
                if not aberto.get("de_vez") and ts - aberto["sem_abrir"] >= regras.janela:
                    novidade, aberto["de_vez"] = "de_vez" not in aberto, True
                    if novidade:
                        aberto["avisado"] = ts
                        eventos.append(("caiu_de_vez", dict(aberto)))
            if regras.lembrar and ts - aberto["avisado"] >= regras.lembrar:
                aberto["avisado"] = ts
                eventos.append(("lembrete", dict(aberto)))
        elif melhorou:
            aberto["boas"] += 1
            aberto["primeira_boa"] = aberto["primeira_boa"] or ts
            aberto["sem_abrir"] = None
            if "de_vez" in aberto:
                aberto["de_vez"] = False  # já foi dito, e ela voltou a abrir
            calma = ts - aberto["primeira_boa"] >= regras.estavel if aberto["instavel"] else True
            if aberto["boas"] >= 2 and calma:
                eventos.append(("fechou", {**aberto, "fim": aberto["primeira_boa"]}))
                e["incidente"] = None
                if aberto["grupo"] == "queda":
                    e["ultima_volta"] = aberto["primeira_boa"]
        if e["incidente"] is None or grupo == aberto["grupo"]:
            e["suspeitas"].pop(aberto["grupo"], None)

    s = e["suspeitas"].get(grupo)
    if not s or e["incidente"] and (e["incidente"]["grupo"] == grupo or melhorou):
        return e, eventos       # voltar lenta conta como leitura boa, não como notícia nova
    falta = {"queda": regras.confirmar, "lentidao": 0}.get(grupo, regras.espera_menor)
    seguida = s["vezes"] >= (regras.visitas if ruim else regras.vezes) and ts - s["inicio"] >= falta
    inicio, vezes, instavel = s["inicio"], s["vezes"], False
    if ruim:
        ruins = [x[0] for x in e["hora"] if x[1]]
        sequencias = sum(1 for i, x in enumerate(e["hora"]) if x[1] and (i == 0 or not e["hora"][i - 1][1]))
        if not seguida and len(ruins) >= 5 and sequencias >= 3:
            # cai, volta, cai: nunca chega a três seguidas, mas quem clica no anúncio está perdendo a página
            seguida, instavel, vezes = True, True, len(ruins)
            inicio = next((t for t in ruins if t > (e["ultima_volta"] or 0)), s["inicio"])      # a queda anterior já foi contada
        if e["ultima_volta"] is not None and s["inicio"] - e["ultima_volta"] < regras.janela and ts - s["inicio"] < regras.janela:
            instavel = True         # quem falha há mais de uma hora sem parar não está caindo e voltando
    if not seguida:
        return e, eventos
    if e["incidente"]:
        eventos.append(("trocou", {**e["incidente"], "fim": s["inicio"]}))
    e["incidente"] = {"grupo": grupo, "causa": causa, "causa_agora": causa, "inicio": inicio, "confirmado": ts, "avisado": ts,
                      "vezes": vezes, "boas": 0, "primeira_boa": None, "instavel": instavel, "sem_abrir": s["inicio"]}
    e["suspeitas"].pop(grupo, None)
    eventos.append(("abriu", dict(e["incidente"])))
    return e, eventos
