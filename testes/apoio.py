"""Servidores e relógio de mentira. Os testes não falam com a internet nem mandam aviso a ninguém."""
from __future__ import annotations

import json
import logging
import shutil
import socketserver
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from vigia import avaliacao, config, frases, rede
from vigia.painel import Servidor
from vigia.servico import Vigia

logging.getLogger("vigia").addHandler(logging.NullHandler())
logging.getLogger("vigia").propagate = False

TEXTO = ("O Ateliê Kiwi faz pães, bolos e tortas todos os dias, com entrega no bairro. Escolha o seu pedido, chame no WhatsApp "
         "e retire na loja a partir das oito da manhã. ") * 5


def html(titulo: str, corpo: str) -> str:
    return f"<!doctype html><html><head><title>{titulo}</title></head><body>{corpo}</body></html>"


BOA = html("Ateliê Kiwi", f"<h1>Ateliê Kiwi</h1><p>{TEXTO}</p>")


class Pedido:
    def __init__(self, h: BaseHTTPRequestHandler):
        p = urlsplit(h.path)
        self.metodo, self.caminho, self.busca = h.command, p.path, parse_qs(p.query)
        self.cabecalhos = h.headers
        self.corpo = h.rfile.read(int(h.headers.get("Content-Length") or 0))
        self.canal = h

    @property
    def json(self) -> dict:
        return json.loads(self.corpo or b"{}")


class _Trata(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _tudo(self):
        p = Pedido(self)
        self.server.pedidos.append(p)
        r = self.server.rotas.get(p.caminho, self.server.rotas.get("*", (404, "nada aqui")))
        try:
            r = r(p) if callable(r) else r
            if r is None:
                return
            status, corpo, *resto = r if isinstance(r, tuple) else (200, r)
            dados = corpo if isinstance(corpo, bytes) else corpo.encode("utf-8")
            self.send_response(status)
            cab = {"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(dados)), "Connection": "close"}
            for k, v in [*{**cab, **{k: v for k, v in (resto[0] if resto else {}).items() if not isinstance(v, list)}}.items(),
                         *((k, x) for k, v in (resto[0] if resto else {}).items() if isinstance(v, list) for x in v)]:
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(dados)
        except OSError:
            pass
        self.close_connection = True

    do_GET = do_POST = do_HEAD = _tudo


class Falso(Servidor):
    """rotas: caminho -> texto, (status, corpo), (status, corpo, cabeçalhos) ou função que recebe o Pedido."""

    def __init__(self, rotas: dict | None = None, ctx=None):
        self.rotas, self.pedidos = rotas or {}, []
        super().__init__(("127.0.0.1", 0), _Trata)
        if ctx:
            self.socket = ctx.wrap_socket(self.socket, server_side=True)
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def handle_error(self, *a):
        pass

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    def fechar(self):
        self.shutdown()
        self.server_close()


class Correio(socketserver.ThreadingTCPServer):
    """Servidor de e-mail falso: aceita a conversa SMTP e guarda as mensagens."""
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.mensagens: list[str] = []
        super().__init__(("127.0.0.1", 0), _Smtp)
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def fechar(self):
        self.shutdown()
        self.server_close()


class _Smtp(socketserver.StreamRequestHandler):
    def _diz(self, t: str):
        self.wfile.write(t.encode() + b"\r\n")

    def handle(self):
        self._diz("220 correio de mentira")
        while linha := self.rfile.readline():
            verbo = linha.decode().strip().upper()
            if verbo.startswith("EHLO"):
                self.server.saudacao = verbo
                self._diz("250-oi")
                self._diz("250 8BITMIME")
            elif verbo == "DATA":
                self._diz("354 pode mandar")
                partes = []
                while (x := self.rfile.readline()) not in (b".\r\n", b""):
                    partes.append(x)
                self.server.mensagens.append(b"".join(partes).decode("utf-8", "replace"))
                self._diz("250 recebido")
            elif verbo == "QUIT":
                self._diz("221 tchau")
                return
            else:
                self._diz("250 ok")


# ------------------------------------------------------------------ o vigia com relógio de mentira

class Relogio:
    def __init__(self, inicio: float = 1_800_000_000.0):
        self.agora = inicio

    def __call__(self) -> float:
        return self.agora


def leitura(estado: str = "ok", causa: str = "", **mais) -> avaliacao.Leitura:
    dados = {"segundos": 1.0, "status": 200, "titulo": "Ateliê Kiwi", "host": "kiwi.example", "caminho": "/", "tamanho": 900, "fecha": True}
    frase, dica = frases.da_causa(causa) if causa else ("", "")
    return avaliacao.Leitura(estado, causa, frase, dica, **{**dados, **mais})


CAIU = leitura("fora", "http-500", status=500)


class Cenario:
    """Um vigia inteiro sem rede. `paginas[nome]` diz o que a visita encontra: uma Leitura ou uma função do minuto."""

    def __init__(self, nomes=("Kiwi",), canais=("Celular",), pasta: Path | None = None, relogio: Relogio | None = None, **geral):
        self.pasta = pasta or Path(tempfile.mkdtemp(prefix="vigia-teste-"))
        self.relogio = relogio or Relogio()
        self.zero = self.relogio.agora
        self.paginas: dict = {}
        self.internet = True
        self.enviados: list[tuple[float, str, str, str]] = []   # minuto, canal, título, texto
        self.recusar = None                                     # função que levanta ErroDeEnvio, quando for o caso
        self.dominio = {"vence": None, "erro": "sem consulta no teste"}
        self.so_para = ""
        if pasta is None:
            sites = tuple(config.Site(nome=n, endereco=f"https://{avaliacao.simples(n).replace(' ', '-')}.example/lp", verba_por_dia=100) for n in nomes)
            geral.setdefault("vigiar_dominio", False)
            config.gravar(self.pasta / "config.toml", config.Config(
                sites=sites, canais=tuple(config.Canal(c, "webhook", {"endereco": "http://127.0.0.1:9/x"}) for c in canais), **geral))
        self.vigia = Vigia(self.pasta, ao_vivo=False, relogio=self.relogio, checar=self._checar, so_para_quem=lambda *a: self.so_para,
                           internet=lambda: (self.internet, 0.0), enviar=self._enviar, dominio=lambda d, p: self.dominio, sorteio=lambda a, b: 1.0)
        # meses de relógio falso gravam milhares de vezes; esperar o disco confirmar cada uma levaria minutos
        self.vigia.banco._con.executescript("PRAGMA synchronous = OFF; PRAGMA journal_mode = MEMORY;")

    @property
    def minuto(self) -> float:
        return (self.relogio.agora - self.zero) / 60

    def _checar(self, site, ref, lenta, limite):
        p = self.paginas.get(site.nome, leitura())
        return p(self.minuto) if callable(p) else p

    def _enviar(self, canal, titulo, texto, eventos):
        if self.recusar:
            self.recusar()
        self.enviados.append((round(self.minuto, 1), canal.nome, titulo, texto))

    def rodar(self, minutos: float, passo: float = 10):
        fim = self.relogio.agora + minutos * 60
        while self.relogio.agora < fim:
            self.vigia.passo()
            self.relogio.agora += passo

    def reiniciar(self, parado: float = 1) -> "Cenario":
        self.vigia.banco.fechar()
        self.relogio.agora += parado * 60
        novo = Cenario(pasta=self.pasta, relogio=self.relogio)
        novo.zero, novo.paginas, novo.internet = self.zero, self.paginas, self.internet
        novo.enviados, novo.recusar = self.enviados, self.recusar
        return novo

    @property
    def titulos(self) -> list[str]:
        return [t for _, _, t, _ in self.enviados]

    def fechar(self):
        self.vigia.banco.fechar()
        shutil.rmtree(self.pasta, ignore_errors=True)


class ComCenario(unittest.TestCase):
    def cenario(self, *a, **k) -> Cenario:
        c = Cenario(*a, **k)
        self.addCleanup(c.fechar)
        return c


class ComServidor(unittest.TestCase):
    """kiwi.example passa a responder neste computador."""

    def setUp(self):
        self.servidor = Falso({"*": BOA})
        self.addCleanup(self.servidor.fechar)
        self.apelidar("kiwi.example", self.servidor)

    def apelidar(self, host: str, servidor: Falso):
        rede.MAPA[host] = ("127.0.0.1", servidor.server_port)
        self.addCleanup(rede.MAPA.pop, host, None)
