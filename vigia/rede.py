"""Um pedido HTTP com prazo total de verdade.

O urllib limita cada leitura do socket, e não o pedido inteiro: um servidor que manda um byte por segundo prende a visita
por horas. Aqui o prazo vale para tudo: achar o servidor, conectar, negociar o certificado e receber a página.
"""
from __future__ import annotations

import http.client
import io
import ipaddress
import os
import queue
import socket
import ssl
import subprocess
import threading
import time
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

LIMITE_BYTES = 3 * 1024 * 1024

# Endereços inventados da demonstração e dos testes: {"padaria.example": ("127.0.0.1", 5000)}. Com um terceiro item, o
# servidor de mentira atende https sem certificado.
MAPA: dict[str, tuple] = {}


class Falha(Exception):
    """O pedido não chegou a uma resposta. `causa` é um código curto; `detalhe` completa a frase para a pessoa."""

    def __init__(self, causa: str, detalhe: str = ""):
        super().__init__(causa, detalhe)
        self.causa = causa
        self.detalhe = detalhe


class Prazo:
    def __init__(self, segundos: float):
        self.fim = time.monotonic() + segundos

    def resta(self) -> float:
        r = self.fim - time.monotonic()
        if r <= 0:
            raise Falha("tempo")
        return r


@dataclass
class Certificado:
    inicio: float
    fim: float
    incompleto: bool = False


@dataclass
class Resposta:
    status: int
    cabecalhos: http.client.HTTPMessage
    corpo: bytes
    cortado: bool = False    # o servidor parou no meio
    enorme: bool = False     # quem parou fui eu, em LIMITE_BYTES
    ilegivel: bool = False
    certificado: Certificado | None = None
    cookies: list[str] = field(default_factory=list)
    ip: str = ""

    def cabecalho(self, nome: str) -> str:
        return self.cabecalhos.get(nome, "") or ""


# ------------------------------------------------------------------ endereço e conexão

def host_ascii(host: str) -> str:
    """padariaçúcar.com.br vira xn--...; endereço que já está em ASCII passa direto."""
    try:
        host.encode("ascii")
        return host
    except UnicodeEncodeError:
        try:
            return host.encode("idna").decode("ascii")
        except UnicodeError:
            raise Falha("dns", host) from None


def publico(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip.split("%")[0]).is_global
    except ValueError:
        return False


def resolver(host: str, porta: int, prazo: Prazo) -> list[tuple[int, str, int]]:
    if host in MAPA:
        ip, p = MAPA[host][:2]
        return [(socket.AF_INET, ip, p)]
    caixa: queue.SimpleQueue = queue.SimpleQueue()

    def buscar():
        # getaddrinfo não aceita prazo; numa linha própria, dá para desistir dele
        try:
            caixa.put(socket.getaddrinfo(host, porta, type=socket.SOCK_STREAM))
        except Exception as e:  # noqa: BLE001
            caixa.put(e)

    threading.Thread(target=buscar, daemon=True, name="dns").start()
    try:
        achado = caixa.get(timeout=min(prazo.resta(), 12))
    except queue.Empty:
        raise Falha("dns-demorou", host) from None
    if isinstance(achado, socket.gaierror):
        temporario = achado.errno in (socket.EAI_AGAIN, 11002)
        raise Falha("dns-demorou" if temporario else "dns", host)
    if isinstance(achado, Exception):
        raise Falha("dns", host)
    unicos: dict[tuple, None] = {}
    for familia, _, _, _, destino in achado:
        unicos[(familia, destino[0], destino[1])] = None
    return list(unicos)


def conectar(host: str, porta: int, prazo: Prazo, so_publico: bool) -> socket.socket:
    destinos = resolver(host, porta, prazo)
    if so_publico and host not in MAPA:
        destinos = [d for d in destinos if publico(d[1])]
        if not destinos:
            raise Falha("rede-interna", host)
    demorou = False
    for i, (familia, ip, p) in enumerate(destinos):
        s = socket.socket(familia, socket.SOCK_STREAM)
        try:
            # divide o tempo que resta: um endereço mudo não pode gastar a vez dos outros
            s.settimeout(max(2.0, prazo.resta() / (len(destinos) - i)) if i + 1 < len(destinos) else prazo.resta())
            s.connect((ip, p))
            return s
        except TimeoutError:
            demorou = True
            s.close()
        except OSError:
            s.close()
        except Falha:
            s.close()
            raise
    raise Falha("tempo" if demorou else "conexao", host)


# ------------------------------------------------------------------ certificado

_contextos: dict[bool, ssl.SSLContext] = {}
_trava_ctx = threading.Lock()
_raizes: dict[str, tuple[float, bool]] = {}


RAIZES_DO_MAC = Path("/etc/ssl/cert.pem")


def contexto_do_sistema() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats().get("x509_ca") and RAIZES_DO_MAC.exists():
        ctx.load_verify_locations(RAIZES_DO_MAC)    # o Python do site oficial chega ao Mac sem nenhuma
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT  # o navegador aceita o que esta regra recusa: seria alarme falso
    return ctx


def _contexto(conferir: bool = True, novo: bool = False) -> ssl.SSLContext:
    with _trava_ctx:
        if novo or conferir not in _contextos:
            ctx = contexto_do_sistema()
            # servidor antigo que o navegador ainda abre também não pode virar alarme falso
            ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
            ctx.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20:ECDHE+AES:kRSA+AESGCM:kRSA+AES:!aNULL:!eNULL:!aPSK:!aSRP")
            ctx.set_alpn_protocols(["http/1.1"])
            if not conferir:
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            _contextos[conferir] = ctx
        return _contextos[conferir]


def _windows_confia(host: str, porta: int) -> bool:
    """O Windows só baixa uma autoridade certificadora quando um programa dele precisa dela, e o Python não dispara isso.
    Num computador recém-instalado, um site bom pareceria inseguro. O curl do próprio Windows faz o sistema buscar."""
    if os.name != "nt":
        return False
    chave = f"{host}:{porta}"
    quando, valeu = _raizes.get(chave, (0.0, False))
    if time.monotonic() - quando < 3600 and quando:
        return valeu
    curl = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    valeu = False
    if curl.exists():
        try:
            r = subprocess.run([str(curl), "--silent", "--head", "--output", "NUL", "--max-time", "8", "--ssl-no-revoke",
                                f"https://{chave}/"], stdin=subprocess.DEVNULL, capture_output=True, timeout=12,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            valeu = r.returncode in (0, 52, 56)  # 52 e 56: o certificado passou e a falha veio depois
        except (OSError, subprocess.SubprocessError):
            valeu = False
    _raizes[chave] = (time.monotonic(), valeu)
    return valeu


def _pedaco(b: bytes, i: int) -> tuple[int, int, int]:
    tipo, n = b[i], b[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(b[i:i + k], "big")
        i += k
    return tipo, i, i + n


def validade_do_certificado(der: bytes) -> tuple[float, float]:
    """Lê só as duas datas. O módulo ssl não as entrega quando o certificado é recusado, e é aí que elas mais importam."""
    _, i, _ = _pedaco(der, 0)
    _, i, _ = _pedaco(der, i)
    tipo, _, fim = _pedaco(der, i)
    if tipo == 0xA0:
        i = fim
    for _ in range(3):
        _, _, i = _pedaco(der, i)
    _, i, _ = _pedaco(der, i)
    datas = []
    for _ in range(2):
        tipo, a, i = _pedaco(der, i)
        t = der[a:i].decode("ascii").rstrip("Z")
        if tipo == 0x17:
            t = ("20" if int(t[:2]) < 50 else "19") + t
        datas.append(datetime.strptime(t[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).timestamp())
    return datas[0], datas[1]


def _datas(s: ssl.SSLSocket, incompleto: bool = False) -> Certificado | None:
    try:
        inicio, fim = validade_do_certificado(s.getpeercert(True) or b"")
        return Certificado(inicio, fim, incompleto)
    except (IndexError, ValueError):
        return None


def _negociar(host: str, porta: int, prazo: Prazo, so_publico: bool, ctx: ssl.SSLContext) -> ssl.SSLSocket:
    s = conectar(host, porta, prazo, so_publico)
    try:
        s.settimeout(prazo.resta())
        return ctx.wrap_socket(s, server_hostname=host)
    except BaseException:
        s.close()
        raise


def conectar_seguro(host: str, porta: int, prazo: Prazo, so_publico: bool, exigir: bool):
    try:
        s = _negociar(host, porta, prazo, so_publico, _contexto())
        return s, _datas(s)
    except ssl.SSLCertVerificationError as e:
        codigo = e.verify_code
    except TimeoutError:
        raise Falha("tempo", host) from None
    except ssl.SSLError as e:
        raise Falha("tls", getattr(e, "reason", "") or "") from None
    except OSError:
        raise Falha("fechou", host) from None

    if codigo in (19, 20, 21) and _windows_confia(host, porta):
        try:
            s = _negociar(host, porta, prazo, so_publico, _contexto(novo=True))
            return s, _datas(s)
        except (ssl.SSLError, OSError):
            if exigir:
                raise Falha("certificado-desconhecido", host) from None
            s = _sem_conferir(host, porta, prazo, so_publico)
            return s, _datas(s, incompleto=True)

    vence = ""
    if codigo in (9, 10):
        s = _sem_conferir(host, porta, prazo, so_publico)
        datas = _datas(s)
        s.close()
        if datas:
            vence = f"{datas.fim if codigo == 10 else datas.inicio:.0f}"
    causa = {10: "certificado-vencido", 9: "certificado-futuro", 62: "certificado-nome", 64: "certificado-nome"}
    raise Falha(causa.get(codigo, "certificado-desconhecido"), vence)


def _sem_conferir(host: str, porta: int, prazo: Prazo, so_publico: bool) -> ssl.SSLSocket:
    try:
        return _negociar(host, porta, prazo, so_publico, _contexto(conferir=False))
    except TimeoutError:
        raise Falha("tempo", host) from None
    except (ssl.SSLError, OSError):
        raise Falha("certificado-desconhecido", host) from None


# ------------------------------------------------------------------ pedido

class _Leitor(io.RawIOBase):
    def __init__(self, s, prazo: Prazo):
        self._s, self._prazo = s, prazo

    def readable(self):
        return True

    def readinto(self, b):
        self._s.settimeout(self._prazo.resta())
        return self._s.recv_into(b)


class _Cano:
    """O mínimo que o http.client usa de um socket, com o prazo total aplicado a cada leitura e escrita."""

    def __init__(self, s, prazo: Prazo):
        self._s, self._prazo = s, prazo

    def sendall(self, dados):
        self._s.settimeout(self._prazo.resta())
        self._s.sendall(dados)

    def makefile(self, *_a, **_k):
        return io.BufferedReader(_Leitor(self._s, self._prazo), 65536)

    def close(self):
        """O http.client fecha o socket antes de ler o corpo quando a conexão é de uso único. Quem fecha é pedir()."""


def _abrir_corpo(corpo: bytes, tipo: str) -> tuple[bytes, bool]:
    """Devolve (corpo aberto, ilegível)."""
    tipo = tipo.strip().lower()
    if not corpo or tipo in ("", "identity"):
        return corpo, False
    if tipo in ("gzip", "x-gzip", "deflate"):
        janelas = (31, 15, -15) if "gzip" in tipo else (15, -15, 31)
        for janela in janelas:  # há servidor que diz deflate e manda sem o cabeçalho zlib; o navegador aceita
            try:
                return zlib.decompressobj(janela).decompress(corpo, LIMITE_BYTES), False
            except zlib.error:
                continue
        raise Falha("resposta-invalida", "compactação")
    return b"", True


def pedir(metodo: str, endereco: str, cabecalhos: dict | None = None, corpo: bytes | None = None, *, prazo: Prazo,
          so_publico: bool = False, exigir_certificado: bool = False) -> Resposta:
    p = urlsplit(endereco)
    host = host_ascii(p.hostname or "")
    seguro = p.scheme == "https"
    porta = p.port or (443 if seguro else 80)
    certificado = None
    if seguro and len(MAPA.get(host, ())) < 3:
        s, certificado = conectar_seguro(host, porta, prazo, so_publico, exigir_certificado)
    else:
        s = conectar(host, porta, prazo, so_publico)
    c = http.client.HTTPConnection(host, porta)
    c.sock = _Cano(s, prazo)
    caminho = quote(p.path or "/", safe="/%:@!$&'()*+,;=~-._") + ("?" + quote(p.query, safe="/%:@!$&'()*+,;=~-._?") if p.query else "")
    mostrado = f"[{host}]" if ":" in host else host
    if p.port and p.port != (443 if seguro else 80):
        mostrado += f":{p.port}"
    try:
        ip = s.getpeername()[0]
        c.putrequest(metodo, caminho, skip_host=True, skip_accept_encoding=True)
        c.putheader("Host", mostrado)
        for k, v in (cabecalhos or {}).items():
            c.putheader(k, v)
        c.putheader("Connection", "close")
        if corpo is not None:
            c.putheader("Content-Length", str(len(corpo)))
        c.endheaders(corpo)
        r = c.getresponse()
        partes, total, cortado = [], 0, False
        while True:
            try:
                b = r.read1(65536)
            except http.client.IncompleteRead as e:
                b, cortado = e.partial, True
            except ConnectionError:
                b, cortado = b"", True
            partes.append(b)
            total += len(b)
            if not b or cortado or total >= LIMITE_BYTES:
                break
        cortado = cortado or not b and bool(r.length)    # prometeu um tamanho e mandou menos
        aberto, ilegivel = _abrir_corpo(b"".join(partes), r.headers.get("Content-Encoding", ""))
        # Content-Type repetido, ou com vírgula: vale o último que diz algo, como no navegador
        tipos = [t.strip() for linha in r.headers.get_all("Content-Type") or () for t in linha.split(",")]
        validos = [t for t in tipos if "/" in t.split(";")[0] and not t.lower().startswith(("*/*", "unknown/", "application/unknown"))]
        if len(tipos) > 1 and validos:
            del r.headers["Content-Type"]
            r.headers["Content-Type"] = validos[-1]
        return Resposta(status=r.status, cabecalhos=r.headers, corpo=aberto, cortado=cortado, enorme=total >= LIMITE_BYTES, ilegivel=ilegivel,
                        certificado=certificado, cookies=r.headers.get_all("Set-Cookie") or [], ip=ip)
    except TimeoutError:
        raise Falha("tempo", host) from None
    except http.client.RemoteDisconnected:
        raise Falha("fechou", host) from None
    except http.client.HTTPException:
        raise Falha("resposta-invalida", host) from None
    except OSError:
        raise Falha("fechou", host) from None
    finally:
        s.close()


# ------------------------------------------------------------------ a internet daqui

NEUTROS = (
    ("http://www.gstatic.com/generate_204", 204, b""),
    ("http://www.msftconnecttest.com/connecttest.txt", 200, b"Microsoft Connect Test"),
    ("http://detectportal.firefox.com/success.txt", 200, b"success"),
)


def internet_daqui() -> tuple[bool, float]:
    """(tem internet, diferença em segundos entre o relógio deste computador e o de fora).

    Os três endereços existem para isso. O texto da resposta é conferido porque o Wi-Fi de hotel e de aeroporto responde
    200 com a própria tela de entrada."""
    for endereco, status, texto in NEUTROS:
        try:
            r = pedir("GET", endereco, {"User-Agent": "Mozilla/5.0"}, prazo=Prazo(5))
        except Falha:
            continue
        if r.status == status and r.corpo.strip() == texto:
            try:
                fora = datetime.strptime(r.cabecalho("Date"), "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=timezone.utc)
                return True, time.time() - fora.timestamp()
            except ValueError:
                return True, 0.0
    return False, 0.0
