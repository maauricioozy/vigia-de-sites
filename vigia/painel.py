"""O painel: uma página servida só para este computador, sem conta e sem nada vindo da internet.

Outro site aberto no navegador não pode mexer no vigia: o endereço pedido é conferido, e toda mudança exige a ficha que só a
página do painel recebe.
"""
from __future__ import annotations

import json
import logging
import os
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

from . import __version__, avisos, config as cfg, frases, inicio_automatico

log = logging.getLogger("vigia")

LIMITE = 200_000
TIPOS = {"html": "text/html; charset=utf-8", "css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8", "svg": "image/svg+xml"}
ARQUIVOS = ("index.html", "estilo.css", "tema.js", "base.js", "desenho.js", "janelas.js", "painel.js", "icone.svg", "icone-fora.svg")


class Servidor(ThreadingHTTPServer):
    """O do Python, ao ligar, pergunta à rede qual é o nome de 127.0.0.1, e há rede que leva segundos para responder."""
    daemon_threads = True

    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Painel(Servidor):
    # no Windows, "reaproveitar a porta" deixaria dois programas atendendo no mesmo endereço
    allow_reuse_address = os.name != "nt"

    def __init__(self, vigia, portas, demonstracao=None, ao_desligar=None):
        self.vigia, self.demonstracao, self.ao_desligar = vigia, demonstracao, ao_desligar
        self.ficha = secrets.token_urlsafe(24)
        self.processo = secrets.token_hex(4)
        self.abrir_demonstracao = None
        ultimo = None
        for porta in portas:
            try:
                super().__init__(("127.0.0.1", porta), Atende)
                break
            except OSError as e:
                ultimo = e
        else:
            raise ultimo or OSError("nenhuma porta livre")

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        log.debug("conexão do painel interrompida", exc_info=True)

    @property
    def endereco(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/"

    def ligar(self) -> "Painel":
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True, name="painel").start()
        return self


def pasta_curta(pasta: Path) -> str:
    """Abre no Explorador do mesmo jeito, e a foto da tela não mostra o nome de usuário do computador."""
    try:
        resto = pasta.relative_to(Path.home())
    except ValueError:
        return str(pasta)
    return f"%USERPROFILE%\\{resto}" if os.name == "nt" else f"~/{resto}"


def _texto(d: dict, campo: str) -> str:
    v = d.get(campo, "")
    if not isinstance(v, str):
        raise cfg.ErroDeConfig("Pedido inválido.")
    return v


def _canal(vigia, d: dict) -> tuple[str, cfg.Canal]:
    """O painel nunca recebe os segredos de volta. Campo secreto vazio quer dizer "deixe como está"."""
    antigo = _texto(d, "antigo")
    dados = d.get("aviso")
    if not isinstance(dados, dict):
        raise cfg.ErroDeConfig("Pedido inválido.")
    velho = vigia.config.canal(antigo) if antigo else None
    if velho and velho.tipo == dados.get("tipo"):
        for campo, _, segredo in cfg.CANAIS[velho.tipo]:
            if segredo and not str(dados.get(campo, "")).strip() and velho.dados.get(campo):
                dados[campo] = velho.dados[campo]
    return antigo, cfg.montar_canal(dados, "")


def varios_sites(vigia, d: dict) -> dict:
    """Uma página por linha. Linha repetida ou torta é devolvida para a pessoa ver, sem impedir as outras."""
    c, novos, recusados = vigia.config, 0, []
    linhas = [x for x in _texto(d, "texto").splitlines() if x.strip()]
    if len(linhas) > 1000:
        raise cfg.ErroDeConfig("São mais de 1.000 páginas de uma vez. Divida em partes menores.")
    for linha in linhas:
        try:
            c = cfg.trocar_site(c, None, cfg.montar_site({"endereco": linha.strip(), "anuncio": _texto(d, "anuncio") or "google"}, ""))
            novos += 1
        except cfg.ErroDeConfig as e:
            recusados.append({"linha": linha.strip()[:120], "motivo": str(e)})
    if novos:
        vigia.salvar_config(c)
    return {"novos": novos, "recusados": recusados}


class Atende(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "VigiaDeSites", ""
    timeout = 60

    def log_message(self, *a):
        pass

    # ---------------------------------------------------------- respostas

    def _responder(self, status: int, corpo: bytes, tipo: str) -> None:
        moldura = f"; frame-src {self.server.demonstracao.endereco_dos_sites}" if self.server.demonstracao else ""
        self.send_response(status)
        for k, v in (("Content-Type", tipo), ("Content-Length", str(len(corpo))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
                     ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                                 "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" + moldura)):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, dados, status: int = 200) -> None:
        self._responder(status, json.dumps(dados, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _da_casa(self) -> bool:
        """Barra o truque de apontar um domínio de fora para 127.0.0.1 e ler o painel pelo navegador da pessoa."""
        if self.headers.get("Host", "") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
            return True
        self.close_connection = True
        self._json({"erro": "Endereço recusado."}, 403)
        return False

    # ---------------------------------------------------------- leitura

    def do_GET(self):
        if not self._da_casa():
            return
        p = urlsplit(self.path)
        nome = p.path[1:] or "index.html"
        if nome in ARQUIVOS:
            corpo = resources.files(__package__).joinpath("tela", nome).read_bytes()
            if nome == "index.html":
                corpo = corpo.replace(b"{{ficha}}", self.server.ficha.encode())
            return self._responder(200, corpo, TIPOS[nome.rsplit(".", 1)[1]])
        if p.path == "/api/situacao":
            return self._json(self._situacao())
        if p.path == "/api/site":
            return self._json(self.server.vigia.detalhes((parse_qs(p.query).get("id") or [""])[0]))
        self._json({"erro": "Não existe."}, 404)

    def _situacao(self) -> dict:
        s = self.server
        d = s.vigia.situacao()
        d.update(processo=s.processo, versao=__version__, pasta=pasta_curta(s.vigia.pasta), inicio=inicio_automatico.situacao(),
                 frases={"so_para": frases.SO_PARA, "sinais": frases.SINAIS})
        if s.demonstracao:
            d["demonstracao"] = s.demonstracao.retrato()
        return d

    # ---------------------------------------------------------- mudanças

    def _corpo(self) -> bytes | None:
        """Lê tudo antes de responder, até para recusar: fechar com dados por ler derruba a conexão, e o navegador perde a resposta."""
        tamanho = self.headers.get("Content-Length") or "0"
        tamanho = int(tamanho) if tamanho.isdecimal() else 0
        if tamanho <= LIMITE:
            return self.rfile.read(tamanho)
        self.close_connection = True
        falta = min(tamanho, 50 * LIMITE)
        while falta > 0 and (pedaco := self.rfile.read(min(falta, 65536))):
            falta -= len(pedaco)
        return None

    def do_POST(self):
        corpo = self._corpo()
        if not self._da_casa():
            return
        origem = self.headers.get("Origin")
        if not secrets.compare_digest(self.headers.get("X-Ficha", "").encode(), self.server.ficha.encode()) or \
                origem and urlsplit(origem).netloc != self.headers.get("Host"):
            self.close_connection = True
            return self._json({"erro": "Esta página ficou velha. Recarregue o painel.", "recarregar": True}, 403)
        if corpo is None:
            return self._json({"erro": "É texto demais de uma vez. Divida em partes menores."}, 413)
        try:
            d = json.loads(corpo or b"{}")
            f = ACOES.get(urlsplit(self.path).path)
            if f is None or not isinstance(d, dict):
                return self._json({"erro": "Não existe."}, 404)
            if self.server.demonstracao and f in SO_DE_VERDADE:
                raise cfg.ErroDeConfig("Isto é só uma demonstração. Abra o Vigia de Sites de verdade para salvar.")
            self._json(f(self.server, d) or {"certo": True})
        except (cfg.ErroDeConfig, avisos.ErroDeEnvio) as e:
            self._json({"erro": str(e)}, 400)
        except ValueError:
            self._json({"erro": "Pedido inválido."}, 400)
        except OSError as e:
            log.exception("erro no painel")
            self._json({"erro": f"Não consegui gravar no disco ({e.strerror or type(e).__name__})."}, 500)
        except Exception:  # noqa: BLE001
            log.exception("erro no painel")
            self._json({"erro": "Deu um erro aqui dentro. Ele ficou anotado no arquivo vigia.log."}, 500)


# ------------------------------------------------------------------ o que cada botão faz

def _conferir(s, d):
    s.vigia.conferir_agora(_texto(d, "id"))


def _salvar_site(s, d):
    novo = cfg.montar_site(d.get("site") if isinstance(d.get("site"), dict) else {}, "")
    s.vigia.salvar_config(cfg.trocar_site(s.vigia.config, _texto(d, "id") or None, novo))
    s.vigia.conferir_agora(novo.id)
    return {"id": novo.id}


def _varios(s, d):
    return varios_sites(s.vigia, d)


def _apagar_site(s, d):
    s.vigia.apagar_site(_texto(d, "id"))


def _ligar_site(s, d):
    site = next((x for x in s.vigia.config.sites if x.id == d.get("id")), None)
    if site:
        s.vigia.salvar_config(cfg.trocar_site(s.vigia.config, site.id, cfg.replace(site, ligado=bool(d.get("ligado")))))


def _normal(s, d):
    s.vigia.e_assim_mesmo(_texto(d, "id"))


def _testar_site(s, d):
    return s.vigia.experimentar(cfg.montar_site(d.get("site") if isinstance(d.get("site"), dict) else {}, ""))


def _salvar_aviso(s, d):
    s.vigia.salvar_canal(*_canal(s.vigia, d))


def _apagar_aviso(s, d):
    s.vigia.salvar_config(cfg.tirar_canal(s.vigia.config, _texto(d, "nome")))


def _testar_aviso(s, d):
    s.vigia.testar_canal(_canal(s.vigia, d)[1])


def _conversas(s, d):
    robo, velho = _texto(d, "robo").strip(), s.vigia.config.canal(_texto(d, "antigo"))
    if not robo and velho:
        robo = velho.valor("robo")
    if not robo:
        raise cfg.ErroDeConfig("Cole primeiro a chave do robô.")
    return {"conversas": avisos.conversas_do_telegram(robo, _texto(d, "servidor").strip())}


def _geral(s, d):
    s.vigia.salvar_config(cfg.replace(s.vigia.config, **cfg.montar_geral(d, "")))


def _inicio(s, d):
    if inicio_automatico.situacao()["como"] != "botao":
        raise cfg.ErroDeConfig("Neste computador eu não consigo ligar isso sozinho. Os passos estão nas instruções do programa, em \"Deixar sempre ligado\".")
    inicio_automatico.ligar(s.vigia.pasta) if d.get("ligar") else inicio_automatico.desligar()


def _desligar(s, d):
    if s.ao_desligar:
        threading.Timer(0.5, s.ao_desligar).start()


def _demonstrar(s, d):
    if not s.abrir_demonstracao:
        raise cfg.ErroDeConfig("A demonstração já está aberta.")
    return {"endereco": s.abrir_demonstracao()}


def _mexer(s, d):
    if s.demonstracao:
        s.demonstracao.mexer(_texto(d, "host"), _texto(d, "como"))


ACOES = {"/api/conferir": _conferir, "/api/site/salvar": _salvar_site, "/api/site/varios": _varios, "/api/site/apagar": _apagar_site,
         "/api/site/ligar": _ligar_site, "/api/site/normal": _normal, "/api/site/testar": _testar_site, "/api/aviso/salvar": _salvar_aviso,
         "/api/aviso/apagar": _apagar_aviso, "/api/aviso/testar": _testar_aviso, "/api/aviso/conversas": _conversas, "/api/geral": _geral,
         "/api/inicio": _inicio, "/api/desligar": _desligar, "/api/demonstracao": _demonstrar, "/api/mexer": _mexer}
SO_DE_VERDADE = {_salvar_site, _varios, _apagar_site, _ligar_site, _normal, _salvar_aviso, _apagar_aviso, _geral, _inicio}
