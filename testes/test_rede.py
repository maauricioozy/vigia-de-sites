"""O pedido HTTP: prazo total, compactação, vários endereços e certificado de segurança."""
import gzip
import shutil
import socket
import ssl
import subprocess
import tempfile
import time
import unittest
import zlib
from datetime import datetime, timezone
from email.utils import formatdate
from pathlib import Path
from unittest import mock

from testes.apoio import BOA, ComServidor, Falso
from vigia import rede


def porta_fechada() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Pedido(ComServidor):
    def pedir(self, endereco="http://kiwi.example/", prazo=5.0, **k) -> rede.Resposta:
        return rede.pedir("GET", endereco, prazo=rede.Prazo(prazo), **k)

    def causa(self, *a, **k) -> str:
        with self.assertRaises(rede.Falha) as e:
            self.pedir(*a, **k)
        return e.exception.causa

    def test_servidor_que_manda_um_byte_por_vez_nao_prende_a_visita(self):
        def goteja(p):
            p.canal.send_response(200)
            p.canal.end_headers()
            for _ in range(60):
                p.canal.wfile.write(b"<p>gota</p>")
                time.sleep(0.1)
        self.servidor.rotas["*"] = goteja
        comeco = time.monotonic()
        self.assertEqual(self.causa(prazo=0.7), "tempo")
        self.assertLess(time.monotonic() - comeco, 2)

    def test_servidor_mudo(self):
        self.servidor.rotas["*"] = lambda p: time.sleep(2)
        self.assertEqual(self.causa(prazo=0.5), "tempo")

    def test_servidor_que_desliga_sem_responder(self):
        self.servidor.rotas["*"] = lambda p: None
        self.assertEqual(self.causa(), "fechou")

    def test_compactacoes_que_os_servidores_usam(self):
        dados = BOA.encode()
        puro = zlib.compressobj(9, zlib.DEFLATED, -15)
        for nome, corpo in (("gzip", gzip.compress(dados)), ("deflate", zlib.compress(dados)), ("deflate", puro.compress(dados) + puro.flush())):
            self.servidor.rotas["*"] = (200, corpo, {"Content-Encoding": nome})
            self.assertEqual(self.pedir().corpo, dados)
        self.servidor.rotas["*"] = (200, b"\x8b\x05\x80", {"Content-Encoding": "br"})
        self.assertTrue(self.pedir().ilegivel)

    def test_resposta_cortada_no_meio(self):
        self.servidor.rotas["*"] = (200, "metade", {"Content-Length": "5000"})
        r = self.pedir()
        self.assertEqual((r.status, r.cortado, r.corpo), (200, True, b"metade"))
        self.servidor.rotas["*"] = "inteira"
        self.assertFalse(self.pedir().cortado)

    def test_pagina_enorme_para_no_limite(self):
        self.servidor.rotas["*"] = (200, b"a" * (rede.LIMITE_BYTES + 500_000))
        r = self.pedir()
        self.assertEqual((r.enorme, r.cortado), (True, False))
        self.assertLess(len(r.corpo), rede.LIMITE_BYTES + 100_000)

    def test_endereco_com_acento_e_espaco(self):
        self.pedir("http://kiwi.example/promoção de natal?q=pão")
        self.assertEqual(self.servidor.pedidos[-1].canal.path, "/promo%C3%A7%C3%A3o%20de%20natal?q=p%C3%A3o")

    def test_servidor_desligado(self):
        rede.MAPA["kiwi.example"] = ("127.0.0.1", porta_fechada())
        self.assertEqual(self.causa(prazo=8), "conexao")

    def test_tenta_o_segundo_endereco_quando_o_primeiro_recusa(self):
        destinos = [(socket.AF_INET, "127.0.0.1", porta_fechada()), (socket.AF_INET, "127.0.0.1", self.servidor.server_port)]
        with mock.patch.object(rede, "resolver", return_value=destinos):
            self.assertEqual(self.pedir(prazo=10).status, 200)

    def test_nome_que_nao_existe_e_dns_que_nao_responde(self):
        for sintoma, causa in ((socket.gaierror(socket.EAI_NONAME, "x"), "dns"), (socket.gaierror(socket.EAI_AGAIN, "x"), "dns-demorou"),
                               (lambda *a, **k: time.sleep(2), "dns-demorou")):
            with mock.patch("socket.getaddrinfo", side_effect=sintoma):
                self.assertEqual(self.causa("http://outro.example/", prazo=0.5), causa)

    def test_https_num_servidor_que_so_fala_http(self):
        self.assertEqual(self.causa("https://kiwi.example/"), "tls")


class InternetDaqui(unittest.TestCase):
    def setUp(self):
        self.s = Falso({"/a": (204, "")})
        self.addCleanup(self.s.fechar)
        remendo = mock.patch.object(rede, "NEUTROS", ((f"{self.s.url}/a", 204, b""), (f"{self.s.url}/b", 200, b"success")))
        remendo.start()
        self.addCleanup(remendo.stop)

    def test_com_internet_mede_o_relogio(self):
        tem, diferenca = rede.internet_daqui()
        self.assertTrue(tem)
        self.assertLess(abs(diferenca), 5)
        with mock.patch("http.server.BaseHTTPRequestHandler.date_time_string", return_value=formatdate(time.time() - 7200, usegmt=True)):
            self.assertAlmostEqual(rede.internet_daqui()[1], 7200, delta=5)

    def test_wifi_que_pede_login_nao_conta_como_internet(self):
        self.s.rotas = {"*": (200, "<h1>Entre com o seu quarto</h1>")}
        self.assertFalse(rede.internet_daqui()[0])

    def test_um_dos_enderecos_basta(self):
        self.s.rotas = {"/a": (500, ""), "/b": (200, "success\n")}
        self.assertTrue(rede.internet_daqui()[0])


class RedeInterna(unittest.TestCase):
    def test_sabe_o_que_e_endereco_publico(self):
        for ip, publico in (("8.8.8.8", True), ("127.0.0.1", False), ("192.168.0.1", False), ("10.0.0.5", False), ("169.254.169.254", False), ("::1", False),
                            ("2606:4700::1111", True), ("nada", False)):
            self.assertEqual(rede.publico(ip), publico, ip)


CONFIG = """[req]
distinguished_name = nome
[nome]
[raiz]
basicConstraints = critical,CA:TRUE
keyUsage = keyCertSign,cRLSign
[ca]
default_ca = casa
[casa]
database = lista.txt
serial = serial.txt
new_certs_dir = .
default_md = sha256
policy = livre
unique_subject = no
[livre]
commonName = supplied
"""


@unittest.skipUnless(shutil.which("openssl"), "sem o programa openssl não dá para criar os certificados de teste")
class Certificados(unittest.TestCase):
    """Cria uma autoridade só para o teste, na hora, e apaga no fim."""

    @classmethod
    def setUpClass(cls):
        cls.pasta = Path(tempfile.mkdtemp(prefix="vigia-teste-"))
        cls.addClassCleanup(shutil.rmtree, cls.pasta, ignore_errors=True)
        for nome, texto in (("ca.cnf", CONFIG), ("lista.txt", ""), ("serial.txt", "01\n"), ("nomes.cnf", "subjectAltName = DNS:kiwi.example\n")):
            (cls.pasta / nome).write_text(texto, encoding="ascii", newline="\n")
        cls.openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "raiz.key", "-out", "raiz.crt", "-days", "2", "-subj", "/CN=Raiz de teste",
                    "-config", "ca.cnf", "-extensions", "raiz")
        cls.openssl("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "site.key", "-out", "site.csr", "-subj", "/CN=kiwi.example", "-config", "ca.cnf")
        ano = datetime.now(timezone.utc).year
        for nome, de, ate in (("bom", ano - 1, ano + 1), ("vencido", 2020, 2021), ("futuro", ano + 2, ano + 3)):
            cls.openssl("ca", "-batch", "-notext", "-config", "ca.cnf", "-cert", "raiz.crt", "-keyfile", "raiz.key", "-in", "site.csr", "-out", f"{nome}.crt",
                        "-startdate", f"{de}0201120000Z", "-enddate", f"{ate}0201120000Z", "-extfile", "nomes.cnf")
        cls.fim = datetime(ano + 1, 2, 1, 12, tzinfo=timezone.utc).timestamp()

    @classmethod
    def openssl(cls, *a):
        subprocess.run(["openssl", *a], cwd=cls.pasta, check=True, capture_output=True, stdin=subprocess.DEVNULL)

    def setUp(self):
        rede._contextos.clear()
        self.addCleanup(rede._contextos.clear)
        rede._contexto().load_verify_locations(self.pasta / "raiz.crt")
        self.windows = mock.patch.object(rede, "_windows_confia", return_value=False)
        self.windows.start()
        self.addCleanup(self.windows.stop)

    def subir(self, nome: str, host: str = "kiwi.example"):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.pasta / f"{nome}.crt", self.pasta / "site.key")
        s = Falso({"*": BOA}, ctx)
        self.addCleanup(s.fechar)
        rede.MAPA[host] = ("127.0.0.1", s.server_port)
        self.addCleanup(rede.MAPA.pop, host, None)

    def pedir(self, host: str = "kiwi.example", **k) -> rede.Resposta:
        return rede.pedir("GET", f"https://{host}/", prazo=rede.Prazo(8), **k)

    def falha(self, host: str = "kiwi.example", **k) -> rede.Falha:
        with self.assertRaises(rede.Falha) as e:
            self.pedir(host, **k)
        return e.exception

    def test_certificado_bom_traz_a_data_do_vencimento(self):
        self.subir("bom")
        r = self.pedir()
        self.assertEqual((r.status, r.certificado.fim, r.certificado.incompleto), (200, self.fim, False))

    def test_python_sem_autoridades_usa_as_do_mac(self):
        """Sem isso, no Mac todo site pareceria inseguro e nenhum aviso sairia."""
        self.subir("bom")
        rede._contextos.clear()
        with (mock.patch.object(rede.ssl, "create_default_context", lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)),
              mock.patch.object(rede, "RAIZES_DO_MAC", self.pasta / "raiz.crt")):
            self.assertEqual(self.pedir().status, 200)

    def test_vencido_diz_quando_venceu(self):
        self.subir("vencido")
        e = self.falha()
        self.assertEqual((e.causa, datetime.fromtimestamp(float(e.detalhe), timezone.utc).date().isoformat()), ("certificado-vencido", "2021-02-01"))

    def test_que_ainda_nao_vale(self):
        self.subir("futuro")
        self.assertEqual(self.falha().causa, "certificado-futuro")

    def test_de_outro_endereco(self):
        self.subir("bom", "outra.example")
        self.assertEqual(self.falha("outra.example").causa, "certificado-nome")

    def test_de_autoridade_que_ninguem_conhece(self):
        self.subir("bom")
        rede._contextos.clear()
        self.assertEqual(self.falha().causa, "certificado-desconhecido")

    def test_cadeia_incompleta_que_o_windows_aceita(self):
        self.subir("bom")
        rede._contextos.clear()
        rede._windows_confia.return_value = True
        self.assertTrue(self.pedir().certificado.incompleto)
        # o aviso leva senha e chave: aí não há meio-termo
        self.assertEqual(self.falha(exigir_certificado=True).causa, "certificado-desconhecido")


if __name__ == "__main__":
    unittest.main()
