"""O programa inteiro em outro processo: ligar, avisar, morrer no meio da queda, voltar e desligar."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from testes.apoio import BOA, Falso
from vigia import __main__ as programa, config, inicio_automatico

RAIZ = Path(__file__).resolve().parent.parent
# o programa é o mesmo; muda só a espera para juntar avisos vizinhos, que de fábrica é de 20 segundos a 2 minutos
LIGAR = """
import sys
sys.path.insert(0, sys.argv.pop(1))
from vigia.servico import Vigia
Vigia.__init__.__kwdefaults__.update(agrupar=(0.5, 0.5), internet=lambda: (True, 0.0))
from vigia.__main__ import principal
sys.exit(principal())
"""


def ate(condicao, segundos: float = 20):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        r = condicao()
        if r:
            return r
        time.sleep(0.05)
    raise AssertionError("não aconteceu a tempo")


class PontaAPonta(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="vigia teste ção "))
        self.addCleanup(shutil.rmtree, self.pasta, ignore_errors=True)
        self.site, self.recebe = Falso({"*": BOA}), Falso({"*": (200, "ok")})
        self.addCleanup(self.site.fechar)
        self.addCleanup(self.recebe.fechar)
        config.gravar(self.pasta / "config.toml", config.Config(
            sites=(config.Site("Kiwi", f"{self.site.url}/lp", verba_por_dia=100),), canais=(config.Canal("Receptor", "webhook", {"endereco": self.recebe.url}),),
            conferir_a_cada_minutos=1, confirmar_por_minutos=0, reconferir_a_cada_segundos=15, vigiar_dominio=False))
        self.rodando = []

    def ligar(self) -> subprocess.Popen:
        (self.pasta / "painel.json").unlink(missing_ok=True)
        p = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", LIGAR, str(RAIZ), "--sem-navegador", "--pasta", str(self.pasta)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, cwd=tempfile.gettempdir())
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.kill)
        self.painel = ate(self.ler_painel)
        self.ficha = re.search(r'name="ficha" content="([^"]+)"', self.pedir("")).group(1)
        return p

    def ler_painel(self):
        try:
            return json.loads((self.pasta / "painel.json").read_text(encoding="utf-8"))["endereco"]
        except (OSError, ValueError):
            return ""

    def pedir(self, caminho: str, corpo=None) -> str:
        r = urllib.request.Request(self.painel + caminho, None if corpo is None else json.dumps(corpo).encode(),
                                   {} if corpo is None else {"X-Ficha": self.ficha})
        with urllib.request.urlopen(r, timeout=10) as resposta:
            return resposta.read().decode("utf-8")

    def estado(self) -> str:
        s = json.loads(self.pedir("api/situacao"))["sites"][0]
        return s["estado"] if s["ultima"] else ""

    def entregou_tudo(self) -> bool:
        # morto entre a chegada do aviso e a anotação de "entregue", o vigia manda de novo ao voltar: repetir é melhor que perder
        return json.loads(self.pedir("api/situacao"))["avisos"][0]["na_fila"] == 0

    def conferir(self) -> None:
        antes = len(self.site.pedidos)
        self.pedir("api/conferir", {"id": ""})
        ate(lambda: len(self.site.pedidos) > antes)

    @property
    def avisos(self) -> list[str]:
        return [p.json["titulo"] for p in self.recebe.pedidos]

    def test_uma_queda_e_uma_volta_um_aviso_cada_mesmo_se_o_programa_morrer_no_meio(self):
        p = self.ligar()
        ate(lambda: self.estado() == "ok")
        self.site.rotas["*"] = (500, "erro")
        self.conferir()
        ate(lambda: self.avisos and self.entregou_tudo())
        self.assertEqual(self.avisos, ["🔴 Fora do ar: Kiwi"])

        p.kill()
        p.wait(10)
        p = self.ligar()
        ate(lambda: self.estado() == "fora")
        self.conferir()
        self.site.rotas["*"] = BOA
        ate(lambda: self.conferir() or self.estado() == "ok")
        ate(lambda: len(self.avisos) > 1)
        self.conferir()
        time.sleep(1.5)
        self.assertEqual(self.avisos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])

        # abrir de novo não cria um segundo vigia
        outro = subprocess.run([sys.executable, "-B", "-X", "utf8", str(RAIZ / "iniciar.pyw"), "--sem-navegador", "--pasta", str(self.pasta)],
                               capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
        self.assertEqual((outro.returncode, outro.stdout), (0, b""))

        self.pedir("api/desligar", {})
        self.assertEqual(p.wait(15), 0)
        self.assertFalse((self.pasta / "painel.json").exists())
        self.assertIn("vigia desligado", (self.pasta / "vigia.log").read_text(encoding="utf-8"))

    def test_reabrir_enquanto_o_anterior_termina_de_desligar(self):
        trava = programa.Trava(self.pasta / "vigia.trava")
        self.assertTrue(trava.pegar())
        threading.Timer(1, lambda: trava._f.close()).start()
        self.ligar()
        ate(lambda: self.estado() == "ok")

    def test_conferir_uma_pagina_so_pelo_terminal(self):
        def rodar():
            r = subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "vigia", "--conferir", self.site.url], cwd=RAIZ, capture_output=True, timeout=60,
                               encoding="utf-8", stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout
        saida, texto = rodar()
        self.assertEqual(saida, 0, texto)
        self.assertIn("No ar", texto)
        self.site.rotas["*"] = (500, "erro")
        saida, texto = rodar()
        self.assertEqual(saida, 1, texto)
        self.assertIn("erro 500", texto)


class PythonAntigo(unittest.TestCase):
    def test_recebe_uma_explicacao(self):
        finge = "import runpy, sys; sys.version_info = (3, 9, 6); runpy.run_module('vigia', run_name='__main__')"
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", finge], cwd=RAIZ, capture_output=True, timeout=30, encoding="utf-8", stdin=subprocess.DEVNULL)
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertRegex(r.stderr, r"\AO Vigia de Sites precisa do Python 3\.11 ou mais novo.*\n\Z")


class Trava(unittest.TestCase):
    def test_um_vigia_por_pasta(self):
        with tempfile.TemporaryDirectory() as p:
            a, b = programa.Trava(Path(p) / "x"), programa.Trava(Path(p) / "x")
            self.assertTrue(a.pegar())
            self.assertFalse(b.pegar())
            a._f.close()
            self.assertTrue(b.pegar())
            b._f.close()

    def test_onde_ficam_os_dados(self):
        with mock.patch.dict(os.environ, {"VIGIA_DADOS": ""}):
            self.assertEqual(programa.pasta_de_dados(), (Path.home() / ".vigia-de-sites").resolve())
            os.environ["VIGIA_DADOS"] = tempfile.gettempdir()
            self.assertEqual(programa.pasta_de_dados(), Path(tempfile.gettempdir()).resolve())
            self.assertEqual(programa.pasta_de_dados("x"), Path("x").resolve())


@unittest.skipUnless(os.name == "nt", "o botão de início automático é só do Windows")
class InicioAutomatico(unittest.TestCase):
    """Usa uma chave só do teste, apagada no fim. A lista de programas de inicialização de verdade não é tocada."""

    def setUp(self):
        import winreg
        chave = f"Software\\VigiaDeSites-teste-{os.getpid()}"
        self.addCleanup(lambda: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, chave))
        winreg.CreateKey(winreg.HKEY_CURRENT_USER, chave).Close()
        for alvo, valor in (("CHAVE", chave), ("_empacotado", lambda: False)):
            m = mock.patch.object(inicio_automatico, alvo, valor)
            m.start()
            self.addCleanup(m.stop)

    def test_liga_e_desliga(self):
        self.assertEqual(inicio_automatico.situacao(), {"como": "botao", "ligado": False})
        inicio_automatico.ligar(Path("C:/meus dados"))
        self.assertTrue(inicio_automatico.situacao()["ligado"])
        self.assertTrue(inicio_automatico._ler().endswith('iniciar.pyw" --sem-navegador --pasta "C:\\meus dados"'))
        inicio_automatico.desligar()
        inicio_automatico.desligar()
        self.assertFalse(inicio_automatico.situacao()["ligado"])

    def test_programa_que_mudou_de_lugar(self):
        pasta = Path.home() / ".vigia-de-sites"
        with mock.patch.object(inicio_automatico, "RAIZ", Path("C:/pasta que nao existe mais")):
            inicio_automatico.ligar(pasta)
        inicio_automatico.acompanhar_mudanca_de_pasta(pasta)
        self.assertEqual(inicio_automatico._ler(), inicio_automatico.comando(pasta))

    def test_outro_vigia_com_a_propria_pasta_nao_e_atropelado(self):
        with mock.patch.object(inicio_automatico, "RAIZ", Path("C:/pasta que nao existe mais")):
            inicio_automatico.ligar(Path("C:/outra"))
        antes = inicio_automatico._ler()
        inicio_automatico.acompanhar_mudanca_de_pasta(Path.home() / ".vigia-de-sites")
        self.assertEqual(inicio_automatico._ler(), antes)

    def test_nunca_liga_sem_pedido(self):
        inicio_automatico.acompanhar_mudanca_de_pasta(Path.home() / ".vigia-de-sites")
        self.assertFalse(inicio_automatico.situacao()["ligado"])

    def test_python_da_loja_segue_as_instrucoes_a_mao(self):
        with mock.patch.object(inicio_automatico, "_empacotado", lambda: True):
            self.assertEqual(inicio_automatico.situacao()["como"], "na-mao")


if __name__ == "__main__":
    unittest.main()
