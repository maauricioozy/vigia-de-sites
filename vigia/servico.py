"""Junta tudo: agenda as visitas, aplica a regra de incidente, grava e entrega os avisos.

A memória manda e o banco é a cópia (ver banco.py). Tudo que fala com a rede roda fora da trava, em linhas próprias, para que um
site lento não atrase os outros nem o painel.
"""
from __future__ import annotations

import logging
import math
import queue
import random
import secrets
import threading
import time
from collections import deque
from dataclasses import asdict, replace
from pathlib import Path

from . import avaliacao, avisos, banco as bd, checagem, config as cfg, frases, incidente, rede, validade

log = logging.getLogger("vigia")

ESPERAS = (30, 120, 300, 900, 3600)     # novas tentativas de um aviso que não saiu
DESISTE = 24 * 3600
PARADO = 180                            # sem dar um passo por este tempo, o computador dormiu ou foi desligado
SINAL = 300                             # de quanto em quanto tempo dá o sinal de vida
JUNTOS = 8                              # visitas ao mesmo tempo
POR_SERVIDOR = 3


class Equipe:
    """Linhas de trabalho que não seguram o programa na hora de fechar."""

    def __init__(self, quantas: int, nome: str):
        self._fila: queue.SimpleQueue = queue.SimpleQueue()
        for i in range(quantas):
            threading.Thread(target=self._trabalhar, daemon=True, name=f"{nome}-{i}").start()

    def fazer(self, f, *a):
        self._fila.put((f, a))

    def _trabalhar(self):
        while True:
            f, a = self._fila.get()
            try:
                f(*a)
            except Exception:  # noqa: BLE001
                log.exception("erro numa tarefa")


class NaHora:
    """Nos testes, tudo acontece em ordem, com relógio de mentira."""

    def fazer(self, f, *a):
        f(*a)


def _decidindo(maquina: dict) -> int:
    """Quantas visitas já apontam para uma queda ou uma volta que ainda não se confirmou."""
    aberto = maquina["incidente"]
    if aberto and aberto["grupo"] == "queda":
        return int(aberto["boas"] == 1)
    return maquina["suspeitas"].get("queda", {}).get("vezes", 0)


def _olhado(a: float, b: float, pausas: list[tuple[float, float]]) -> float:
    """Segundos entre `a` e `b` em que o vigia estava olhando."""
    return max(0.0, b - a) - sum(max(0.0, min(b, d) - max(a, c)) for c, d in pausas)


class Vigia:
    def __init__(self, pasta: Path, *, ao_vivo: bool = True, relogio=time.time, checar=checagem.checar,
                 so_para_quem=checagem.so_para_quem, internet=rede.internet_daqui, enviar=avisos.enviar,
                 dominio=validade.consultar, sorteio=random.uniform, agrupar: tuple[float, float] = (20, 120)):
        self.pasta = pasta
        self.arquivo = pasta / "config.toml"
        self.relogio, self._checar, self._so_para_quem = relogio, checar, so_para_quem
        self._internet, self._enviar, self._dominio, self._sorteio = internet, enviar, dominio, sorteio
        self._agrupar = agrupar
        self.outras_regras: dict = {}               # a demonstração anda mais depressa
        self.folga = 0.5
        self.dominio_de = validade.dominio_a_vigiar
        self._visitas = Equipe(JUNTOS, "visita") if ao_vivo else NaHora()
        self._entregas = Equipe(3, "entrega") if ao_vivo else NaHora()
        self.trava = threading.RLock()
        self.parar = threading.Event()

        self.banco = bd.Banco(pasta / "vigia.db")
        self.config = cfg.Config()
        self.erro_config = ""
        self.sumiu_config = False
        self._visto_em: tuple | None = None
        self._olhou_config = 0.0

        self.estados: dict[str, dict] = {}
        for site, dados in self.banco.ler("SELECT site, dados FROM estados"):
            self.estados[site] = bd.json.loads(dados)
            inc = self.estados[site]["maquina"]["incidente"]
            if inc and inc["instavel"] and "de_vez" not in inc:
                # a versão 1.0.0 não guarda desde quando a página não abre, e o que a 1.0.1 guardou pode ter ficado velho com ela
                linha = self.banco.ler("SELECT MIN(ts) FROM leituras WHERE site = ? AND estado IN ('fora', 'quebrada') AND ts > COALESCE((SELECT "
                                       "MAX(ts) FROM leituras WHERE site = ? AND estado IN ('ok', 'lenta', 'atencao')), 0) AND ts > "
                                       "COALESCE((SELECT MAX(fim) FROM pausas), 0)", (site, site))
                inc["sem_abrir"] = linha[0][0] if linha else None
        self.proxima: dict[str, float] = {}
        self.visitando: dict[str, str] = {}         # site -> servidor
        self.eventos: list[dict] = [bd.json.loads(d) for (d,) in self.banco.ler("SELECT dados FROM eventos ORDER BY ts")]
        self.fila: list[dict] = [dict(zip(("id", "ordem", "canal", "titulo", "texto", "eventos", "criado", "tentativas", "proxima", "erro"), x))
                                 for x in self.banco.ler("SELECT id, ordem, canal, titulo, texto, eventos, criado, tentativas, proxima, erro "
                                                         "FROM fila WHERE enviado IS NULL AND desistiu = 0 ORDER BY ordem")]
        for f in self.fila:
            f["eventos"] = bd.json.loads(f["eventos"])
        self.entregando: set[str] = set()
        self.canais: dict[str, dict] = {}           # nome -> último resultado, para o painel
        self.validades: dict[str, dict] = self.banco.guardado("validades", {})
        self.ultima_leitura: float | None = self.banco.guardado("ultima_leitura")
        self.ultimo_passo: float = self.banco.guardado("ultimo_passo") or relogio()
        self._gravou_passo = 0.0
        self.sem_internet_desde: float | None = self.banco.guardado("sem_internet_desde")
        if self.sem_internet_desde and (self.ultima_leitura or 0) - self.sem_internet_desde > 600:
            self.sem_internet_desde = None          # houve visita depois disso: só a volta não ficou gravada
            self.banco.gravar(bd.guardar("sem_internet_desde", None))
        self._acordou = 0.0                         # quando a ronda voltou da última parada
        self.relogio_errado = 0.0
        self._deu_certo: deque = deque(maxlen=50)   # (instante, site) das leituras que chegaram a uma resposta
        self._ultima_prova = (-1e9, True, 0.0)
        self._ultimo_despacho = -1e9
        self._ultimo_sinal = -1e9
        self.sinal: dict = {}
        self._limpou = 0.0
        self._historicos: dict[str, tuple] = {}
        self.recarregar(forcar=True)
        if self.banco.estragado:
            self._anunciar_a_todos("sistema", "🟡 O histórico do vigia estragou", "O arquivo de histórico não abriu. Guardei uma cópia "
                                   f"({self.banco.estragado}) e comecei outro. As páginas continuam vigiadas, mas quedas que já estavam "
                                   "abertas vão gerar um aviso novo.")

    # -------------------------------------------------------------- configuração

    @property
    def regras(self) -> incidente.Regras:
        c = self.config
        # quem pede para avisar em 1 minuto não pode esperar três visitas; quem pede 0 é avisado na primeira falha
        visitas = min(3, 1 + math.ceil(c.confirmar_por_minutos * 60 / self._pressa()))
        return incidente.Regras(**{"confirmar": c.confirmar_por_minutos * 60, "visitas": visitas, "lembrar": c.lembrar_a_cada_horas * 3600,
                                   **self.outras_regras})

    def _pressa(self) -> float:
        """De quanto em quanto tempo visita uma página enquanto decide."""
        return min(self.config.reconferir_a_cada_segundos, self.config.conferir_a_cada_minutos * 60)

    def recarregar(self, forcar: bool = False) -> None:
        """Lê o arquivo de novo quando ele muda. Com erro, ou se ele sumir, segue valendo a última configuração boa, que também
        fica guardada no banco: um arquivo estragado não pode deixar as páginas sem vigia depois de reiniciar."""
        try:
            s = self.arquivo.stat()
            marca = (s.st_mtime_ns, s.st_size)
        except OSError:
            marca = ()
        if marca == self._visto_em and not forcar:
            return
        primeira, self._visto_em = self._visto_em is None, marca
        boa = self.banco.guardado("config", "")
        try:
            # vazio é o que sobra quando a gravação é interrompida, por exemplo com o disco cheio
            tem_texto = bool(marca) and bool(self.arquivo.read_bytes().strip())
            self.sumiu_config = not tem_texto and bool(boa)
            if self.sumiu_config:
                raise cfg.ErroDeConfig(f"O arquivo config.toml {'está vazio' if marca else 'sumiu da pasta de dados'}. "
                                       "Salve qualquer ajuste no painel para criá-lo de novo.")
            nova = cfg.ler(self.arquivo) if marca else cfg.Config()
        except (cfg.ErroDeConfig, OSError) as e:
            self.erro_config = str(e)
            log.warning("config.toml: %s", e)
            if primeira and boa:
                self._aplicar(cfg.ler_texto(boa))
            return
        self.erro_config = ""
        self._aplicar(nova)
        texto = cfg.escrever(nova)
        if marca and texto != boa:
            self.banco.gravar(bd.guardar("config", texto))

    def _aplicar(self, nova: cfg.Config) -> None:
        with self.trava:
            antes, self.config = self.config, nova
            ids = {s.id for s in nova.sites}
            agora = self.relogio()
            for sumiu in set(self.estados) - ids:
                # O histórico fica. Só o botão Apagar o destrói: quem cortou uma página do arquivo sem querer pode colar de volta.
                self._encerrar_calado(sumiu, agora)
                self.estados.pop(sumiu)
                self.proxima.pop(sumiu, None)
                orfaos = [e["id"] for e in self.eventos if e.get("site") == sumiu]
                self.eventos = [e for e in self.eventos if e["id"] not in orfaos]
                self.banco.gravar(("DELETE FROM estados WHERE site = ?", (sumiu,)), *(("DELETE FROM eventos WHERE id = ?", (i,)) for i in orfaos))
            ligados = [s for s in nova.sites if s.ligado]
            for i, s in enumerate(ligados):
                if s.id not in self.proxima:
                    self.proxima[s.id] = agora + min(i * 0.3, 30)
            for s in nova.sites:
                if not s.ligado:
                    self.proxima.pop(s.id, None)
                    e = self.estados.get(s.id)
                    if e and (e["maquina"]["incidente"] or e["maquina"]["suspeitas"]):
                        self._encerrar_calado(s.id, agora)
            mudaram = {c.nome for c in nova.canais if antes.canal(c.nome) != c}
            for f in self.fila:
                if f["canal"] in mudaram:
                    f["proxima"] = agora      # ajuste corrigido: tenta já
            for nome in list(self.canais):
                if nome in mudaram or not nova.canal(nome):
                    self.canais.pop(nome)

    def salvar_config(self, nova: cfg.Config) -> None:
        if self.erro_config and not self.sumiu_config:
            raise cfg.ErroDeConfig("O arquivo config.toml está com erro. Conserte o arquivo antes, para não perder o que há nele. " + self.erro_config)
        with self.trava:
            cfg.gravar(self.arquivo, nova)
            self.recarregar(forcar=True)

    def apagar_site(self, id_: str) -> None:
        with self.trava:
            self.salvar_config(cfg.tirar_site(self.config, id_))
            self.banco.gravar(*bd.esquecer(id_))

    def salvar_canal(self, antigo: str, novo: cfg.Canal) -> None:
        """Trocar o nome de um aviso não pode perder o que já está na fila dele."""
        with self.trava:
            self.salvar_config(cfg.trocar_canal(self.config, antigo or None, novo))
            if not antigo or antigo == novo.nome:
                return
            for f in self.fila:
                if f["canal"] == antigo:
                    f.update(canal=novo.nome, proxima=self.relogio())
            for e in self.eventos:
                e["canais"] = [novo.nome if c == antigo else c for c in e["canais"]]
            self.banco.gravar(("UPDATE fila SET canal = ? WHERE canal = ?", (novo.nome, antigo)))

    def _site(self, id_: str) -> cfg.Site | None:
        return next((s for s in self.config.sites if s.id == id_), None)

    # -------------------------------------------------------------- laço principal

    def rodar(self) -> None:
        while not self.parar.is_set():
            try:
                self.passo()
            except Exception:  # noqa: BLE001
                log.exception("erro na ronda")
            self.parar.wait(self.folga)

    def passo(self) -> None:
        agora = self.relogio()
        if abs(agora - self._olhou_config) >= 2:
            self._olhou_config = agora
            self.recarregar()
        self._notar_parada(agora)
        self._marcar_visitas(agora)
        self._conferir_validades(agora)
        self._despachar(agora)
        self._entregar(agora)
        self._dar_sinal(agora)
        if agora - self._limpou > 86400:
            self._limpou = agora
            self.banco.limpar(agora)

    def _notar_parada(self, agora: float) -> None:
        parado = agora - self.ultimo_passo
        if parado > PARADO:
            log.info("fiquei parado por %s", frases.duracao(parado))
            with self.trava:
                # as duas pausas não contam o mesmo tempo: a da internet acaba onde a do computador começa
                self._internet_voltou(max(self.ultimo_passo, self.sem_internet_desde or 0))
                self._pausa(self.ultimo_passo, agora, "desligado")
                self._acordou = agora
                for i, s in enumerate(s for s in self.config.sites if s.ligado):
                    self.proxima[s.id] = agora + min(i * 0.3, 30)
                if self.config.avisar_se_ficou_parado and parado > 600 and self.config.sites:
                    self._anunciar_a_todos("parado", "🟡 O vigia ficou parado",
                                           f"De {frases.quando(self.ultimo_passo, agora)} a {frases.quando(agora, agora)} ninguém conferiu as páginas.")
        elif parado < -60:
            log.info("o relógio do computador foi atrasado em %s", frases.duracao(-parado))
            self._relogio_voltou(agora)
        self.ultimo_passo = agora
        if abs(agora - self._gravou_passo) >= 30:
            self._gravou_passo = agora
            self.banco.gravar(bd.guardar("ultimo_passo", agora))

    def _relogio_voltou(self, agora: float) -> None:
        """O que foi anotado com a hora adiantada passa a contar de agora. Sem isso, nenhuma queda se confirmaria e nenhum aviso
        sairia até o relógio alcançar aquela hora."""
        def acertar(x, chave=""):
            if isinstance(x, dict):
                return {k: acertar(v, k) for k, v in x.items()}
            if isinstance(x, list):
                return [acertar(v, chave) for v in x]
            return min(x, agora) if isinstance(x, float) and chave != "vence" else x
        with self.trava:
            self.estados, self.eventos, self.fila = acertar(self.estados), acertar(self.eventos), acertar(self.fila)
            self.validades = acertar(self.validades)
            self.proxima = {k: agora for k in self.proxima}
            self._ultimo_despacho = self._ultimo_sinal = -1e9
            self._deu_certo.clear()                     # prova colhida "no futuro" valeria por horas
            self._ultima_prova = (-1e9, True, 0.0)
            self._limpou = 0.0
            self._acordou = min(self._acordou, agora)
            if self.sem_internet_desde:
                self.sem_internet_desde = min(self.sem_internet_desde, agora)
                self.banco.gravar(bd.guardar("sem_internet_desde", self.sem_internet_desde))
            self.banco.gravar(("UPDATE incidentes SET inicio = ? WHERE fim IS NULL AND inicio > ?", (agora, agora)))

    def _pausa(self, inicio: float, fim: float, motivo: str) -> None:
        for e in self.estados.values():
            e["maquina"] = incidente.esquecer_suspeitas(e["maquina"])
            aberto = e["maquina"]["incidente"]
            if aberto and fim - inicio >= 60:       # pausa de segundos não muda a hora da volta
                antes = aberto.get("parado")        # a página não foi vista com problema desde então
                aberto["parado"] = [antes[0] if antes else inicio, fim]
        self.banco.gravar(("INSERT OR REPLACE INTO pausas VALUES (?, ?, ?)", (inicio, fim, motivo)),
                          *(bd.estado(k, e) for k, e in self.estados.items()))

    # -------------------------------------------------------------- visitas

    def _marcar_visitas(self, agora: float) -> None:
        with self.trava:
            vencidas = sorted((t, k) for k, t in self.proxima.items() if t <= agora and k not in self.visitando)
            for _, k in vencidas:
                site = self._site(k)
                if not site:
                    self.proxima.pop(k, None)
                    continue
                servidor = cfg.urlsplit(site.endereco).hostname or ""
                if len(self.visitando) >= JUNTOS or sum(1 for v in self.visitando.values() if v == servidor) >= POR_SERVIDOR:
                    continue
                self.visitando[k] = servidor
                self.proxima[k] = math.inf
                self._visitas.fazer(self._visitar, site)

    def _visitar(self, site: cfg.Site) -> None:
        inicio = self.relogio()
        espera = 60.0
        try:
            with self.trava:
                e = self.estados.get(site.id) or self._estado_novo(inicio)
                ref = dict(e["ref"])
                m, c, regras = e["maquina"], self.config, self.regras
                aberto = m["incidente"] or {}
                seguidas = 1 + m["suspeitas"].get("queda", {}).get("vezes", 0) if aberto.get("grupo") != "queda" else 0
                # a visita que vai dizer "caiu de vez" também precisa saber para quem a página quebra
                de_vez = aberto.get("instavel") and "de_vez" not in aberto and inicio - (aberto.get("sem_abrir") or inicio) >= regras.janela
                investiga = seguidas == min(2, regras.visitas) or de_vez
            l = self._checar(site, ref, c.lento_a_partir_de_segundos, c.desistir_em_segundos)
            if self._atravessou_parada(inicio):
                espera = 0.0
                return
            if l.grupo == "queda" and not self._internet_ok(site, l, inicio):
                espera = 30.0
                return
            # descobre antes do aviso para quem a página quebra. Servidor mudo está mudo para todos.
            respondeu = l.status or l.causa in ("redirecionamentos", "fechou")
            so_para = self._so_para_quem(site, ref, c.desistir_em_segundos) if l.grupo == "queda" and investiga and respondeu else None
            with self.trava:
                if self._atravessou_parada(inicio):
                    espera = 0.0
                    return
                if self._site(site.id) == site and site.ligado:
                    self._registrar(site, l, min(inicio, self.relogio()), so_para)
                    espera = self._intervalo(site.id, inicio)
        except Exception as erro:  # noqa: BLE001
            log.exception("erro ao conferir uma página")
            with self.trava:
                e = self.estados.setdefault(site.id, self._estado_novo(inicio))
                e["erro_do_vigia"] = f"{type(erro).__name__}: {erro}"[:200]
        finally:
            with self.trava:
                self.visitando.pop(site.id, None)
                # se alguém pediu outra visita enquanto esta andava, o pedido vale: a página pode ter mudado no meio
                if self.proxima.get(site.id) == math.inf:
                    self.proxima[site.id] = self.relogio() + espera

    def _atravessou_parada(self, inicio: float) -> bool:
        """O computador dormiu no meio da visita. A resposta, boa ou ruim, não diz nada de antes nem de agora: visita de novo."""
        return inicio < self._acordou or self.relogio() - inicio > PARADO + 4 * self.config.desistir_em_segundos

    def _estado_novo(self, agora: float) -> dict:
        return {"desde": agora, "maquina": incidente.novo(), "ref": {}, "ultima": None, "so_para": "", "menores": {}}

    def _intervalo(self, id_: str, agora: float) -> float:
        c = self.config
        m = self.estados[id_]["maquina"]
        aberto = m["incidente"]
        # visita mais vezes enquanto decide: suspeita de queda, volta por confirmar, queda recente ou página que cai e volta e parou de abrir
        if "queda" in m["suspeitas"] or aberto and (aberto["boas"] or aberto["grupo"] == "queda" and agora - aberto["inicio"] < 3600 or
                                                    aberto["instavel"] and aberto.get("sem_abrir") and "de_vez" not in aberto):
            return self._pressa()
        return c.conferir_a_cada_minutos * 60 * self._sorteio(0.9, 1.1)

    def _internet_ok(self, site: cfg.Site, l: avaliacao.Leitura, inicio: float) -> bool:
        """Antes de acusar um site, confere se o problema não é daqui. Só serve prova colhida depois que esta visita começou: a
        internet pode ter caído há poucos segundos."""
        certificado = l.causa.startswith("certificado-")    # pode ser o relógio daqui, e isso só quem está fora diz
        with self.trava:
            if not certificado:
                if not self.sem_internet_desde and any(t >= inicio and k != site.id for t, k in self._deu_certo):
                    return True     # outra página abriu
                # Resposta com o certificado do próprio site só pode ter vindo dele. No http não dá para saber: no Wi-Fi de hotel,
                # quem responde é a tela de entrada, que manda para um endereço com certificado também
                if l.status and l.certificado and site.endereco.lower().startswith("https:"):
                    self._internet_voltou(inicio)
                    return True
            quando, tem, desvio = self._ultima_prova
        if quando < inicio:
            agora = self.relogio()
            tem, desvio = self._internet()
            self._ultima_prova = (agora, tem, desvio)
        with self.trava:
            if not tem:
                if not self.sem_internet_desde:
                    self.sem_internet_desde = inicio
                    self.banco.gravar(bd.guardar("sem_internet_desde", inicio))     # o vigia pode ser reiniciado antes de ela voltar
                return False
            self._internet_voltou(inicio)
            self.relogio_errado = desvio if abs(desvio) > 86400 else 0.0
        # com o relógio do computador errado em mais de um dia, todo certificado bom parece vencido
        return not (self.relogio_errado and certificado)

    def _internet_voltou(self, agora: float) -> None:
        if self.sem_internet_desde:
            # a visita que prova a volta pode ter começado antes de a internet cair
            self._pausa(self.sem_internet_desde, max(agora, self.sem_internet_desde), "internet")
            self.sem_internet_desde = None
            self.banco.gravar(bd.guardar("sem_internet_desde", None))

    def _mora_em(self, site: cfg.Site) -> set[str]:
        ultima = (self.estados.get(site.id) or {}).get("ultima") or {}
        return {x for x in (cfg.urlsplit(site.endereco).hostname, ultima.get("ip")) if x}

    def _olhar_vizinhas(self, site: cfg.Site, agora: float) -> None:
        """O que derruba uma página costuma derrubar as outras do mesmo servidor, e elas voltam juntas. Visitar todas agora faz o
        servidor que caiu virar uma mensagem só."""
        casa = self._mora_em(site)
        for s in self.config.sites:
            if s.id != site.id and s.id in self.proxima and s.id not in self.visitando and casa & self._mora_em(s):
                ultima = (self.estados.get(s.id) or {}).get("ultima") or {}
                self.proxima[s.id] = min(self.proxima[s.id], max(agora, ultima.get("ts", 0) + self._pressa() / 2))

    def _registrar(self, site: cfg.Site, l: avaliacao.Leitura, ts: float, so_para: str | None) -> None:
        e = self.estados.setdefault(site.id, self._estado_novo(ts))
        e.pop("erro_do_vigia", None)
        if l.status:
            self._deu_certo.append((ts, site.id))
        if l.certificado and l.grupo != "queda":
            self.relogio_errado = 0.0
        if l.grupo != "queda":
            self._internet_voltou(ts)
            e["so_para"] = ""
        elif so_para is not None:
            e["so_para"] = so_para
        antes = e["maquina"]
        e["maquina"], acontecidos = incidente.avancar(antes, l.grupo, l.causa, ts, self.regras)
        e["ref"] = avaliacao.aprender(e["ref"], l, ts)
        e["ultima"] = {"ts": ts, "estado": l.estado, "causa": l.causa, "frase": l.frase, "dica": l.dica, "ms": round(l.segundos * 1000),
                       "status": l.status, "titulo": l.titulo, "sinais": list(l.sinais), "js": l.monta_com_js, "host": l.host,
                       "ip": l.ip or (e["ultima"] or {}).get("ip", ""), "caminho": l.caminho}
        if _decidindo(e["maquina"]) == 1:
            self._olhar_vizinhas(site, ts)
        ops = [bd.leitura(site.id, ts, l.estado, l.causa, round(l.segundos * 1000))]
        for tipo, inc in acontecidos:
            ops += self._acontecer(site, e, tipo, inc, l, ts)
        if l.certificado:
            self._ver_certificado(l.host, l.certificado, ts)
        self.ultima_leitura = ts
        self.banco.gravar(*ops, bd.estado(site.id, e), bd.guardar("ultima_leitura", ts))

    def _acontecer(self, site: cfg.Site, e: dict, tipo: str, inc: dict, l: avaliacao.Leitura, ts: float) -> list[tuple]:
        base = {"nome": site.nome, "endereco": site.endereco, "site": site.id, "anuncio": site.anuncio, "verba": site.verba_por_dia,
                "lembrar": bool(self.config.lembrar_a_cada_horas)}
        if tipo == "abriu":
            inc["id"] = e["maquina"]["incidente"]["id"] = secrets.token_hex(6)
            herdado = e.pop("herdado", None)
            if herdado and inc["grupo"] != "queda":
                e["maquina"]["incidente"]["herdado"] = herdado
            avisa = True
            if inc["grupo"] != "queda":
                # lentidão, bloqueio e sinal que sumiu: no máximo um aviso por dia de cada tipo
                avisa = ts - e["menores"].get(l.causa, -1e9) > 86400
                if avisa:
                    e["menores"][l.causa] = ts
            e["maquina"]["incidente"]["avisei"] = avisa
            if avisa:
                self._anunciar(site, {**base, "tipo": "abriu", "grupo": inc["grupo"], "estado": l.estado, "causa": l.causa, "frase": l.frase,
                                      "dica": l.dica, "inicio": inc["inicio"], "vezes": inc["vezes"], "instavel": inc["instavel"],
                                      "so_para": e["so_para"] if inc["grupo"] == "queda" else ""}, ts)
            return [("INSERT INTO incidentes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
                     (inc["id"], site.id, site.nome, inc["grupo"], l.estado, l.causa, l.frase, e["so_para"], inc["inicio"],
                      int(inc["instavel"]), site.verba_por_dia if site.tem_anuncio else 0))]
        if tipo in ("lembrete", "caiu_de_vez"):
            if inc["grupo"] == "queda":
                de_vez = bool(inc.get("de_vez"))
                self._anunciar(site, {**base, "tipo": "abriu" if tipo == "caiu_de_vez" else "lembrete", "grupo": "queda", "estado": l.estado,
                                      "causa": l.causa, "frase": l.frase, "dica": l.dica, "inicio": inc["sem_abrir" if de_vez else "inicio"],
                                      "vezes": inc["vezes"], "instavel": inc["instavel"] and not de_vez, "de_vez": de_vez, "so_para": e["so_para"]}, ts)
            return []
        fecha = [("UPDATE incidentes SET fim = ? WHERE id = ?", (inc["fim"], inc.get("id", "")))]
        if tipo == "trocou":
            # a queda virou bloqueio: a volta ainda precisa ser avisada quando der para conferir
            if inc["grupo"] == "queda":
                e["herdado"] = [inc["inicio"], inc.get("parado")]
            return fecha
        inicio, parado = inc.get("herdado") or [inc["inicio"], None]
        parado = inc.get("parado") or parado
        if inc["grupo"] == "queda" or inc.get("herdado"):
            self._anunciar(site, {**base, "tipo": "fechou", "grupo": "queda", "inicio": inicio, "fim": inc["fim"], "parado": parado}, ts)
        return fecha

    def _encerrar_calado(self, id_: str, agora: float) -> None:
        e = self.estados[id_]
        inc = e["maquina"]["incidente"]
        ops = [("UPDATE incidentes SET fim = ? WHERE id = ?", (agora, inc.get("id", "")))] if inc else []
        # quem acabou de mexer na página já sabe da queda; o aviso dela que ainda não saiu perdeu o sentido
        calados = [x for x in self.eventos if x.get("site") == id_ and x["tipo"] in ("abriu", "lembrete")]
        self.eventos = [x for x in self.eventos if x not in calados]
        ops += [("DELETE FROM eventos WHERE id = ?", (x["id"],)) for x in calados]
        e["maquina"] = {**incidente.novo(), "ultima_volta": None}
        self.banco.gravar(*ops, bd.estado(id_, e))

    # -------------------------------------------------------------- certificado e domínio

    def _ver_certificado(self, host: str, c: rede.Certificado, agora: float) -> None:
        chave = f"certificado:{host}"
        v = self.validades.get(chave, {})
        mudou = v.get("vence") != c.fim
        if mudou:
            v = {"vence": c.fim, "inicio": c.inicio, "avisado": None, "incompleto": c.incompleto}
            self.validades[chave] = v
        falta = (c.fim - agora) / 86400
        d = validade.degrau(falta, validade.degraus_do_certificado(c.inicio, c.fim))
        if d is not None and (v["avisado"] is None or d < v["avisado"]):
            v["avisado"] = d
            sites = [s for s in self.config.sites if s.ligado and (cfg.urlsplit(s.endereco).hostname == host or
                                                                   (self.estados.get(s.id, {}).get("ultima") or {}).get("host") == host)]
            self._anunciar_validade("certificado", host, int(falta), c.fim, sites, agora)
            mudou = True
        if mudou:
            self.banco.gravar(bd.guardar("validades", self.validades))

    def _conferir_validades(self, agora: float) -> None:
        if not self.config.vigiar_dominio or self.sem_internet_desde:
            return
        with self.trava:
            for s in self.config.sites:
                d = self.dominio_de(cfg.urlsplit(s.endereco).hostname or "") if s.ligado else ""
                v = self.validades.setdefault(f"dominio:{d}", {}) if d else None
                if v is None or v.get("proxima", 0) > agora:
                    continue
                v["proxima"] = agora + 3600     # enquanto a consulta não volta
                self._entregas.fazer(self._consultar_dominio, d)

    def _consultar_dominio(self, d: str) -> None:
        r = self._dominio(d, self.pasta)
        agora = self.relogio()
        with self.trava:
            v = self.validades.setdefault(f"dominio:{d}", {})
            v["proxima"] = agora + (6 * 3600 if r.get("tentar") else 86400 * self._sorteio(0.9, 1.1))
            v["erro"] = r["erro"]
            if r["vence"]:
                if v.get("vence") != r["vence"]:
                    v.update(vence=r["vence"], avisado=None)
                falta = (r["vence"] - agora) / 86400
                dias = int(falta // 1)
                degrau = validade.degrau(dias, validade.DIAS_DO_DOMINIO)
                if degrau is not None and (v.get("avisado") is None or degrau < v["avisado"]):
                    v["avisado"] = degrau
                    sites = [s for s in self.config.sites if s.ligado and self.dominio_de(cfg.urlsplit(s.endereco).hostname or "") == d]
                    self._anunciar_validade("dominio", d, dias, r["vence"], sites, agora)
            self.banco.gravar(bd.guardar("validades", self.validades))

    # -------------------------------------------------------------- avisos

    def _anunciar_validade(self, tipo: str, nome: str, falta: int, vence: float, sites: list[cfg.Site], agora: float) -> None:
        if not sites:
            return
        frase = (frases.certificado_vencendo if tipo == "certificado" else frases.dominio_vencendo)(nome, falta, vence)
        self._guardar_evento({"tipo": tipo, "nome": nome, "falta": falta, "vence": vence, "frase": frase,
                              "canais": sorted({c.nome for s in sites for c in self.config.canais_do_site(s)})}, agora)

    def _anunciar_a_todos(self, tipo: str, titulo: str, frase: str) -> None:
        self._guardar_evento({"tipo": tipo, "titulo": titulo, "nome": "", "frase": frase, "canais": [c.nome for c in self.config.canais]}, self.relogio())

    def _anunciar(self, site: cfg.Site, evento: dict, agora: float) -> None:
        self._guardar_evento({**evento, "canais": [c.nome for c in self.config.canais_do_site(site)]}, agora)

    def _guardar_evento(self, evento: dict, agora: float) -> None:
        evento = {"id": secrets.token_hex(6), "ts": agora, "moeda": self.config.moeda, **evento}
        self.eventos.append(evento)
        self.banco.gravar(("INSERT OR REPLACE INTO eventos VALUES (?, ?, ?)", (evento["id"], agora, bd.json.dumps(evento, ensure_ascii=False))))

    def _despachar(self, agora: float) -> None:
        """Junta o que aconteceu perto e põe na fila. Quarenta sites da mesma hospedagem não podem virar quarenta mensagens."""
        with self.trava:
            if not self.eventos:
                return
            outras = any(s.ligado and s.id in self.estados and _decidindo(self.estados[s.id]["maquina"]) for s in self.config.sites)
            # quem caiu de vez costuma ter vizinhas no mesmo servidor, que completam o prazo logo depois
            juntar = outras or any(e.get("de_vez") for e in self.eventos) or agora - self._ultimo_despacho < 600
            espera = self._agrupar[1] if juntar else self._agrupar[0]
            if agora - self.eventos[0]["ts"] < espera:
                return
            juntos, self.eventos = self.eventos, []
            self._ultimo_despacho = agora
            ops = [("DELETE FROM eventos WHERE id = ?", (e["id"],)) for e in juntos]
            for canal in self.config.canais:
                meus = [e for e in juntos if canal.nome in e["canais"]]
                if meus:
                    ops += self._por_na_fila(canal, meus, agora)
            self.banco.gravar(*ops)

    def _por_na_fila(self, canal: cfg.Canal, eventos: list[dict], agora: float) -> list[tuple]:
        titulo, texto = avisos.montar(eventos, agora)
        partes = avisos.partir(titulo, texto, canal.tipo)
        ops = []
        for i, parte in enumerate(partes):
            f = {"id": secrets.token_hex(8), "ordem": agora + i / 1000, "canal": canal.nome,
                 "titulo": titulo + (f" ({i + 1} de {len(partes)})" if len(partes) > 1 else ""), "texto": parte,
                 "eventos": eventos if i == 0 else [], "criado": agora, "tentativas": 0, "proxima": agora, "erro": ""}
            self.fila.append(f)
            ops.append(("INSERT INTO fila VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, NULL, '', 0)",
                        (f["id"], f["ordem"], f["canal"], f["titulo"], f["texto"], bd.json.dumps(f["eventos"], ensure_ascii=False), agora, agora)))
        return ops

    def _entregar(self, agora: float) -> None:
        """Um aviso por vez em cada canal, na ordem: "voltou" nunca chega antes de "caiu"."""
        with self.trava:
            vistos: set[str] = set()
            for f in list(self.fila):
                if f["canal"] in vistos:
                    continue
                vistos.add(f["canal"])
                if f["canal"] in self.entregando or f["proxima"] > agora:
                    continue
                canal = self.config.canal(f["canal"])
                if canal is None:
                    self._tirar_da_fila(f, agora, "O aviso foi apagado das configurações.")
                    continue
                self.entregando.add(f["canal"])
                self._entregas.fazer(self._entregar_um, canal, f)

    def _entregar_um(self, canal: cfg.Canal, f: dict) -> None:
        erro: avisos.ErroDeEnvio | None = None
        texto, agora = f["texto"], self.relogio()
        if agora - f["criado"] > 900:
            texto = f"Aviso atrasado: era para ter chegado {frases.quando(f['criado'], agora, preposicao=True)}.\n{texto}"
        try:
            self._enviar(canal, f["titulo"], texto, f["eventos"])
        except avisos.ErroDeEnvio as e:
            erro = e
        except Exception as e:  # noqa: BLE001
            log.exception("erro ao enviar um aviso")
            erro = avisos.ErroDeEnvio(f"Erro inesperado ao enviar ({type(e).__name__}).")
        agora = self.relogio()
        with self.trava:
            self.entregando.discard(canal.nome)
            self.canais[canal.nome] = {"ts": agora, "ok": erro is None, "erro": str(erro or "")}
            if erro is None:
                self.fila = [x for x in self.fila if x["id"] != f["id"]]
                self.banco.gravar(("UPDATE fila SET enviado = ?, erro = '' WHERE id = ?", (agora, f["id"])))
                return
            log.warning("aviso pelo canal %s não saiu: %s", canal.tipo, erro)
            f["tentativas"] += 1
            f["erro"] = str(erro)
            if agora - f["criado"] > DESISTE or erro.descartar and f["tentativas"] >= 3:
                self._tirar_da_fila(f, agora, str(erro))
                return
            espera = erro.esperar or (900 if erro.definitivo else ESPERAS[min(f["tentativas"], len(ESPERAS)) - 1])
            f["proxima"] = agora + espera
            self.banco.gravar(("UPDATE fila SET tentativas = ?, proxima = ?, erro = ? WHERE id = ?", (f["tentativas"], f["proxima"], f["erro"], f["id"])))

    def _tirar_da_fila(self, f: dict, agora: float, erro: str) -> None:
        self.fila = [x for x in self.fila if x["id"] != f["id"]]
        self.banco.gravar(("UPDATE fila SET desistiu = 1, erro = ? WHERE id = ?", (erro, f["id"])))

    def _dar_sinal(self, agora: float) -> None:
        """Avisa um serviço de fora que o vigia está vivo. Se este computador morrer, é ele quem percebe."""
        endereco = self.config.sinal_de_vida
        ligados = any(s.ligado for s in self.config.sites)      # sem nenhuma, não há visita que descubra a volta da internet
        if not endereco or agora - self._ultimo_sinal < SINAL or self.sem_internet_desde and ligados:
            return
        if ligados and (self.ultima_leitura is None or agora - self.ultima_leitura > self.config.conferir_a_cada_minutos * 120 + 60):
            return      # rodando sem visitar nada não é estar vivo
        self._ultimo_sinal = agora
        self._entregas.fazer(self._mandar_sinal, endereco)

    def _mandar_sinal(self, endereco: str) -> None:
        try:
            endereco = cfg.Canal("sinal de vida", "webhook", {"endereco": endereco}).valor("endereco")
            r = rede.pedir("GET", endereco, {"User-Agent": "VigiaDeSites"}, prazo=rede.Prazo(15), exigir_certificado=True)
            erro = "" if r.status < 300 else f"O serviço respondeu com o erro {r.status}."
        except (rede.Falha, cfg.ErroDeConfig, ValueError) as e:
            erro = str(e) if isinstance(e, cfg.ErroDeConfig) else "Não consegui falar com o serviço."
        self.sinal = {"ts": self.relogio(), "erro": erro}

    # -------------------------------------------------------------- pedidos do painel

    def conferir_agora(self, id_: str = "") -> None:
        with self.trava:
            for k in self.proxima:
                if k == id_ or not id_ and k not in self.visitando:
                    self.proxima[k] = 0.0

    def e_assim_mesmo(self, id_: str) -> None:
        with self.trava:
            e = self.estados.get(id_)
            site = self._site(id_)
            if not e or not site or not e["ultima"]:
                return
            causa = (e["maquina"]["incidente"] or {}).get("causa_agora") or e["ultima"]["causa"]
            if causa == "texto-sumiu":
                self.salvar_config(cfg.trocar_site(self.config, id_, replace(site, precisa_ter="")))
            elif causa:
                e["ref"] = avaliacao.aceitar(e["ref"], causa)
            self._encerrar_calado(id_, self.relogio())
            e["ultima"].update(estado="ok", causa="", frase="", dica="")
            self.proxima[id_] = 0.0

    def experimentar(self, site: cfg.Site) -> dict:
        """Uma visita só, para mostrar antes de salvar. Não entra no histórico."""
        with self.trava:        # página já cadastrada: vale o que o vigia sabe dela, para não dizer aqui o contrário do painel
            ref = next((dict(self.estados[s.id]["ref"]) for s in self.config.sites if s.endereco == site.endereco and s.id in self.estados), {})
        l = self._checar(site, ref, self.config.lento_a_partir_de_segundos, self.config.desistir_em_segundos)
        pedido, chegou = cfg.urlsplit(site.endereco), l
        inicial = chegou.caminho in ("", "/") and pedido.path not in ("", "/")
        return {"estado": l.estado, "frase": l.frase, "dica": l.dica, "ms": round(l.segundos * 1000), "titulo": l.titulo, "js": l.monta_com_js,
                "sinais": list(l.sinais), "foi_para_inicial": inicial and l.estado == "ok",
                "destino": l.host if avaliacao.dominio_principal(l.host) != avaliacao.dominio_principal(pedido.hostname or "") and l.status else ""}

    def testar_canal(self, canal: cfg.Canal) -> None:
        titulo = "✅ Teste do Vigia de Sites"
        texto = "Se você está lendo isto, os avisos vão chegar aqui."
        self._enviar(canal, titulo, texto, [{"tipo": "teste", "titulo": titulo, "nome": "", "frase": texto}])

    # -------------------------------------------------------------- retrato para o painel

    def situacao(self) -> dict:
        agora = self.relogio()
        with self.trava:
            c = self.config
            sites = [self._retrato(s, agora) for s in c.sites]
            ligados = [s for s in sites if s["ligado"]]
            fora = [s for s in ligados if s["estado"] in ("fora", "quebrada")]
            problemas = []
            if self.erro_config:
                problemas.append({"nivel": "grave", "texto": self.erro_config + (" Enquanto isso, vale a última configuração boa." if c.sites
                                                                                 else " Nenhuma página está sendo vigiada.")})
            if self.banco.problema:
                problemas.append({"nivel": "grave", "texto": self.banco.problema})
            if self.sem_internet_desde and ligados:
                problemas.append({"nivel": "grave", "texto": f"Este computador está sem internet desde {frases.quando(self.sem_internet_desde, agora)}. As páginas não estão sendo conferidas."})
            if self.relogio_errado:
                problemas.append({"nivel": "atencao", "texto": "O relógio deste computador está errado em mais de um dia. Acerte a data para o vigia conferir os certificados."})
            for nome, r in self.canais.items():
                if not r["ok"]:
                    problemas.append({"nivel": "grave", "acao": "avisos", "texto": f"O aviso \"{nome}\" não está saindo. {r['erro']}"})
            if c.sites and not c.canais:
                problemas.append({"nivel": "atencao", "acao": "avisos", "texto": "Você ainda não disse para onde mandar os avisos. Sem isso, só este painel mostra as quedas."})
            mes = agora - 30 * 86400
            pausas = self._pausas(mes, agora)
            nomes = {s.id: s.nome for s in c.sites}
            destes = f"site IN ({', '.join('?' * len(nomes))})"
            quedas = [(max(a, mes), b or agora, v or 0) for a, b, v in self.banco.ler(
                f"SELECT inicio, fim, verba FROM incidentes WHERE {destes} AND grupo = 'queda' AND (fim IS NULL OR fim > ?)", (*nomes, mes))]
            incidentes = [dict(zip(("id", "site", "nome", "grupo", "estado", "causa", "frase", "so_para", "inicio", "fim", "instavel", "verba"), x))
                          for x in self.banco.ler("SELECT id, site, nome, grupo, estado, causa, frase, so_para, inicio, fim, instavel, verba "
                                                  f"FROM incidentes WHERE {destes} ORDER BY inicio DESC LIMIT 60", tuple(nomes))]
            for i in incidentes:
                i["nome"] = nomes[i["site"]]
                i["parado"] = i["fim"] - i["inicio"] - _olhado(i["inicio"], i["fim"], pausas) if i["fim"] else 0
            enviados = [dict(zip(("id", "canal", "titulo", "texto", "criado", "enviado", "erro", "desistiu", "tentativas"), x))
                        for x in self.banco.ler("SELECT id, canal, titulo, texto, criado, enviado, erro, desistiu, tentativas FROM fila ORDER BY ordem DESC LIMIT 30")]
            return {
                "agora": agora, "moeda": c.moeda, "problemas": problemas, "sites": sites, "incidentes": incidentes, "enviados": enviados,
                "ultima_leitura": self.ultima_leitura, "parado_ha": max(0.0, agora - self.ultimo_passo),
                "resumo": {"total": len(ligados), "fora": len(fora), "ok": sum(1 for s in ligados if s["estado"] == "ok"),
                           "atencao": sum(1 for s in ligados if s["estado"] in ("lenta", "atencao")),
                           "conferindo": sum(1 for s in ligados if s["estado"] in ("conferindo", "esperando")),
                           "sem_conferir": sum(1 for s in ligados if s["estado"] == "bloqueada"),
                           "verba_em_risco": sum(s["verba_por_dia"] for s in fora if s["anuncio"] != "nao"),
                           "quedas_no_mes": len(quedas), "fora_no_mes": sum(_olhado(a, b, pausas) for a, b, _ in quedas),
                           "verba_no_mes": sum(v * _olhado(a, b, pausas) / 86400 for a, b, v in quedas),
                           "verba_total": sum(s["verba_por_dia"] for s in ligados if s["anuncio"] != "nao")},
                "avisos": [{"nome": x.nome, "tipo": x.tipo, "ultimo": self.canais.get(x.nome),
                            "na_fila": sum(1 for f in self.fila if f["canal"] == x.nome),
                            "dados": {k: cfg.mascarar(x.dados[k]) if segredo else x.dados[k] for k, _, segredo in cfg.CANAIS[x.tipo] if x.dados.get(k)}}
                           for x in c.canais],
                "geral": {k: v for k, v in asdict(c).items() if k not in ("sites", "canais")}, "sinal": self.sinal,
            }

    def _retrato(self, s: cfg.Site, agora: float) -> dict:
        e = self.estados.get(s.id) or {}
        u = e.get("ultima")
        m = e.get("maquina") or incidente.novo()
        inc = m["incidente"]
        host = cfg.urlsplit(s.endereco).hostname or ""
        if inc:
            linha = self.banco.ler("SELECT estado, causa, frase FROM incidentes WHERE id = ?", (inc.get("id", ""),))
            estado = u["estado"] if avaliacao.GRUPO.get(u["estado"]) == inc["grupo"] else (linha[0][0] if linha else "fora")
            frase, dica = (u["frase"], u["dica"]) if avaliacao.GRUPO.get(u["estado"]) == inc["grupo"] else (linha[0][2] if linha else "", "")
        elif not u:
            estado, frase, dica = "esperando", "", ""
        elif u["estado"] == "ok":
            estado, frase, dica = "ok", "", ""
        else:
            # leitura ruim que ainda não se confirmou: nem "no ar", nem "fora do ar"
            estado, frase, dica = "conferindo", u["frase"], u["dica"]
        validades = {}
        for tipo, chave in (("certificado", f"certificado:{(u or {}).get('host') or host}"), ("dominio", f"dominio:{self.dominio_de(host)}")):
            v = self.validades.get(chave)
            if v and (v.get("vence") or v.get("erro")):
                falta = None if not v.get("vence") else int((v["vence"] - agora) // 86400)
                validades[tipo] = {"vence": v.get("vence"), "falta": falta, "erro": v.get("erro", ""), "perto": v.get("avisado") is not None}
        return {
            "id": s.id, "nome": s.nome, "endereco": s.endereco, "anuncio": s.anuncio, "verba_por_dia": s.verba_por_dia, "aparelho": s.aparelho,
            "precisa_ter": s.precisa_ter, "avisos": list(s.avisos), "ligado": s.ligado, "estado": estado, "frase": frase, "dica": dica,
            "causa": (inc or {}).get("causa_agora", ""), "desde": (inc.get("de_vez") and inc.get("sem_abrir") or inc["inicio"]) if inc else e.get("desde"),
            "instavel": bool(inc and inc["instavel"] and not inc.get("de_vez")), "voltando": bool(inc and inc["boas"]),
            "so_para": e.get("so_para", "") if estado in ("fora", "quebrada") else "",
            "ultima": u and u["ts"], "ms": u and u["ms"], "titulo": u and u["titulo"], "sinais": u["sinais"] if u else [], "js": bool(u and u["js"]),
            "visitando": s.id in self.visitando, "erro_do_vigia": e.get("erro_do_vigia", ""), "validades": validades,
            **self._historico(s.id, e.get("desde", agora), (u and u["ts"], inc and inc.get("id"), agora // 60), agora),
        }

    def _historico(self, id_: str, desde: float, marca: tuple, agora: float) -> dict:
        """O painel pede o retrato a cada poucos segundos. Com centenas de páginas, só refaz a conta de quem mudou."""
        feito = self._historicos.get(id_)
        if not feito or feito[0] != marca:
            feito = self._historicos[id_] = (marca, {"horas": self._barras(id_, agora),
                                                     "disponibilidade": self._disponibilidade(id_, desde, agora - 30 * 86400, agora)})
        return feito[1]

    def _barras(self, id_: str, agora: float, quantas: int = 48, passo: float = 1800) -> list[str]:
        """Uma barra a cada meia hora, com o pior que aconteceu nela."""
        fim = (int(agora // passo) + 1) * passo
        inicio = fim - quantas * passo
        saida = ["vazio"] * quantas
        ordem = {"vazio": 0, "ok": 1, "piscou": 2, "lentidao": 3, "atencao": 3, "bloqueio": 4, "queda": 5}
        for ts, estado in self.banco.ler("SELECT ts, estado FROM leituras WHERE site = ? AND ts >= ? ORDER BY ts", (id_, inicio)):
            i = min(quantas - 1, int((ts - inicio) // passo))
            novo = "piscou" if avaliacao.GRUPO.get(estado) == "queda" else "ok"
            if ordem[novo] > ordem[saida[i]]:
                saida[i] = novo
        for grupo, a, b in self.banco.ler("SELECT grupo, inicio, fim FROM incidentes WHERE site = ? AND (fim IS NULL OR fim > ?)", (id_, inicio)):
            for i in range(max(0, int((a - inicio) // passo)), min(quantas - 1, int(((b or agora) - inicio) // passo)) + 1):
                if ordem[grupo] > ordem[saida[i]] and saida[i] != "vazio":
                    saida[i] = grupo
        return saida

    def _pausas(self, inicio: float, agora: float) -> list[tuple[float, float]]:
        """Trechos em que ninguém olhou as páginas, em ordem e sem contar duas vezes o que se sobrepõe."""
        saida: list[tuple[float, float]] = []
        sem_internet = self.sem_internet_desde
        for a, b in [*self.banco.ler("SELECT inicio, fim FROM pausas WHERE fim > ? ORDER BY inicio", (inicio,)),
                     *([(sem_internet, agora)] if sem_internet else [])]:
            a, b = max(a, inicio, saida[-1][1] if saida else 0), min(b, agora)
            if b > a:
                saida.append((a, b))
        return saida

    def _disponibilidade(self, id_: str, desde: float, inicio: float, agora: float) -> float | None:
        """Parte do tempo vigiado em que a página estava boa. Tempo com o vigia parado não conta para nenhum lado."""
        inicio = max(inicio, desde)
        pausas = self._pausas(inicio, agora)
        quedas = [(max(a, inicio), min(b or agora, agora)) for a, b in
                  self.banco.ler("SELECT inicio, fim FROM incidentes WHERE site = ? AND grupo = 'queda' AND (fim IS NULL OR fim > ?)", (id_, inicio))]
        vigiado = _olhado(inicio, agora, pausas)
        if vigiado < 600:
            return None
        fora = sum(_olhado(a, b, pausas) for a, b in quedas)
        return max(0.0, min(1.0, 1 - fora / vigiado))

    def detalhes(self, id_: str) -> dict:
        agora = self.relogio()
        with self.trava:
            if not self._site(id_):
                return {}
            leituras = self.banco.ler("SELECT ts, ms, estado, causa FROM leituras WHERE site = ? AND ts BETWEEN ? AND ? ORDER BY ts",
                                      (id_, agora - 86400, agora))
            return {"leituras": [{"ts": t, "ms": ms, "grupo": avaliacao.GRUPO.get(e, "ok"), "causa": c} for t, ms, e, c in leituras],
                    "dias": self._dias(id_, agora)}

    def _dias(self, id_: str, agora: float) -> list[dict]:
        """Minutos com problema em cada um dos últimos 30 dias, sem o tempo em que o vigia estava parado."""
        hoje = time.localtime(agora)
        saida = []
        desde = (self.estados.get(id_) or {}).get("desde", agora)
        quedas = self.banco.ler("SELECT inicio, fim FROM incidentes WHERE site = ? AND grupo = 'queda'", (id_,))
        pausas = self._pausas(agora - 31 * 86400, agora)
        for n in range(29, -1, -1):
            a = time.mktime((hoje.tm_year, hoje.tm_mon, hoje.tm_mday - n, 0, 0, 0, 0, 0, -1))
            b = time.mktime((hoje.tm_year, hoje.tm_mon, hoje.tm_mday - n + 1, 0, 0, 0, 0, 0, -1))
            fora = sum(_olhado(max(i, a), min(f or agora, b), pausas) for i, f in quedas)
            saida.append({"dia": a, "vigiado": b > desde, "fora": round(fora / 60)})
        return saida
