"""O que precisa sobreviver a um desligamento: situação de cada página, incidentes e avisos por enviar.

A memória do programa manda e o arquivo é a cópia. Se o disco encher, o vigia continua certo e avisa uma vez só; se o arquivo
estragar, ele é guardado de lado e isso é dito em voz alta, em vez de recomeçar calado.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path

log = logging.getLogger("vigia")

TABELAS = """
CREATE TABLE IF NOT EXISTS estados (site TEXT PRIMARY KEY, dados TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS leituras (site TEXT NOT NULL, ts REAL NOT NULL, estado TEXT NOT NULL, causa TEXT, ms INTEGER,
                                     PRIMARY KEY (site, ts)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS incidentes (id TEXT PRIMARY KEY, site TEXT NOT NULL, nome TEXT, grupo TEXT, estado TEXT, causa TEXT,
                                       frase TEXT, so_para TEXT, inicio REAL, fim REAL, instavel INTEGER, verba REAL);
CREATE INDEX IF NOT EXISTS incidentes_inicio ON incidentes (inicio);
CREATE INDEX IF NOT EXISTS incidentes_site ON incidentes (site, inicio);
CREATE TABLE IF NOT EXISTS eventos (id TEXT PRIMARY KEY, ts REAL, dados TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fila (id TEXT PRIMARY KEY, ordem REAL, canal TEXT, titulo TEXT, texto TEXT, eventos TEXT, criado REAL,
                                 tentativas INTEGER, proxima REAL, enviado REAL, erro TEXT, desistiu INTEGER);
CREATE TABLE IF NOT EXISTS pausas (inicio REAL PRIMARY KEY, fim REAL, motivo TEXT);
CREATE TABLE IF NOT EXISTS guardados (chave TEXT PRIMARY KEY, valor TEXT);
"""


class Banco:
    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.problema = ""
        self.estragado = ""       # nome da cópia, quando o arquivo antigo não abriu
        self._trava = threading.RLock()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._con = self._abrir()
        except sqlite3.DatabaseError as e:
            if isinstance(e, sqlite3.OperationalError) and "malformed" not in str(e):
                raise
            novo = caminho.with_name(f"{caminho.name}.estragado-{time.strftime('%Y%m%d-%H%M%S')}")
            caminho.replace(novo)
            self.estragado = novo.name
            log.error("o arquivo de histórico não abriu; guardei como %s e comecei outro", novo.name)
            self._con = self._abrir()

    def _abrir(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.caminho, check_same_thread=False, timeout=10)
        try:
            if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("malformed")
            con.executescript(TABELAS)
        except BaseException:
            con.close()
            raise
        return con

    def fechar(self):
        with self._trava:
            self._con.close()

    def gravar(self, *operacoes: tuple[str, tuple]) -> bool:
        """Tudo ou nada. Devolve False, e deixa a explicação em `problema`, se o disco não aceitar."""
        with self._trava:
            try:
                with self._con:
                    for sql, dados in operacoes:
                        self._con.execute(sql, dados)
                self.problema = ""
                return True
            except sqlite3.Error as e:
                if not self.problema:
                    log.error("não consegui gravar: %s", e)
                self.problema = ("O disco está cheio" if "full" in str(e) else "Não consigo gravar no disco") + \
                    ". Os avisos continuam, mas o histórico está parado."
                return False

    def ler(self, sql: str, dados: tuple = ()) -> list[tuple]:
        with self._trava:
            try:
                return self._con.execute(sql, dados).fetchall()
            except sqlite3.Error as e:
                log.error("não consegui ler: %s", e)
                return []

    def guardado(self, chave: str, padrao=None):
        r = self.ler("SELECT valor FROM guardados WHERE chave = ?", (chave,))
        return json.loads(r[0][0]) if r else padrao

    def limpar(self, agora: float) -> bool:
        dia = 86400
        return self.gravar(("DELETE FROM leituras WHERE ts < ?", (agora - 8 * dia,)),
                           ("DELETE FROM fila WHERE criado < ? AND (enviado IS NOT NULL OR desistiu = 1)", (agora - 60 * dia,)),
                           ("DELETE FROM pausas WHERE fim < ?", (agora - 60 * dia,)),
                           ("DELETE FROM incidentes WHERE fim IS NOT NULL AND fim < ?", (agora - 400 * dia,)))


def guardar(chave: str, valor) -> tuple[str, tuple]:
    return "INSERT OR REPLACE INTO guardados VALUES (?, ?)", (chave, json.dumps(valor, ensure_ascii=False))


def estado(site: str, dados: dict) -> tuple[str, tuple]:
    return "INSERT OR REPLACE INTO estados VALUES (?, ?)", (site, json.dumps(dados, ensure_ascii=False))


def leitura(site: str, ts: float, estado_: str, causa: str, ms: int) -> tuple[str, tuple]:
    return "INSERT OR REPLACE INTO leituras VALUES (?, ?, ?, ?, ?)", (site, ts, estado_, causa, ms)


def esquecer(site: str) -> list[tuple[str, tuple]]:
    return [(f"DELETE FROM {t} WHERE site = ?", (site,)) for t in ("estados", "leituras", "incidentes")]
