"""O caminho de quem só quer usar: dois cliques no arquivo de abrir, numa pasta com espaço, acento e parênteses."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
NAVEGADOR = b'start ""'
SISTEMA = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"


@unittest.skipUnless(os.name == "nt", "o arquivo de abrir é do Windows")
class DoisCliques(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="vigia teste ção "))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.programa, self.dados = self.base / "Vigia (novo) & cia", self.base / "dados"
        shutil.copytree(APP, self.programa, ignore=shutil.ignore_patterns("__pycache__", ".git*", "docs", "testes"))
        arquivo = self.programa / "Abrir o Vigia.cmd"
        texto = arquivo.read_bytes()
        self.assertIn(NAVEGADOR, texto)
        arquivo.write_bytes(texto.replace(NAVEGADOR, b"echo ABRIU"))     # teste não abre janela no computador de ninguém

    def abrir(self, **k) -> subprocess.CompletedProcess:
        arquivo = self.programa / "Abrir o Vigia.cmd"
        # as aspas de fora são as que o Explorer põe
        return subprocess.run(f'cmd.exe /s /c ""{arquivo}" --sem-navegador --pasta "{self.dados}""', capture_output=True, timeout=60,
                              creationflags=subprocess.CREATE_NO_WINDOW, **{"stdin": subprocess.DEVNULL, **k})

    def painel(self) -> str:
        fim = time.monotonic() + 20
        while time.monotonic() < fim:
            try:
                return json.loads((self.dados / "painel.json").read_text(encoding="utf-8"))["endereco"]
            except (OSError, ValueError, KeyError):
                time.sleep(0.1)
        self.fail("o painel não abriu")

    def desligar(self, endereco: str) -> None:
        with urllib.request.urlopen(endereco, timeout=10) as r:
            ficha = r.read().decode().split('name="ficha" content="')[1].split('"')[0]
        urllib.request.urlopen(urllib.request.Request(endereco.rstrip("/") + "/api/desligar", b"{}", {"X-Ficha": ficha, "Content-Type": "application/json"}), timeout=10).close()
        fim = time.monotonic() + 20
        while (self.dados / "painel.json").exists():
            self.assertLess(time.monotonic(), fim, "o programa não desligou")
            time.sleep(0.1)
        time.sleep(0.5)     # o Windows leva um instante para soltar os arquivos do processo

    def test_abre_uma_vez_so_e_desliga_pelo_painel(self):
        r = self.abrir()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        endereco = self.painel()
        self.addCleanup(lambda: (self.dados / "painel.json").exists() and self.desligar(endereco))
        dono = (self.dados / "painel.json").read_text(encoding="utf-8")
        self.assertEqual(self.abrir().returncode, 0)
        time.sleep(1.5)
        self.assertEqual((self.dados / "painel.json").read_text(encoding="utf-8"), dono, "o segundo clique abriu outro vigia")
        self.desligar(endereco)
        self.assertEqual([p.name for p in self.programa.rglob("__pycache__")], [], "sobrou lixo na pasta do programa")

    def sem_python(self, tecla: bytes, winget: str = "") -> tuple[int, str]:
        """Um Windows sem Python: o PATH só tem o sistema e um winget de mentira."""
        falso, pasta = self.base / "falso", self.base / "local" / "Programs" / "Python"
        falso.mkdir()
        pasta.mkdir(parents=True)
        if winget:
            (falso / "winget.cmd").write_text(winget, encoding="ascii", newline="\r\n")
        ambiente = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PY", "VIRTUAL_ENV"))}
        ambiente |= {"PATH": f"{SISTEMA};{falso}", "LocalAppData": str(self.base / "local"), "LIGACAO": str(pasta / "Python3"), "DE_VERDADE": sys.base_prefix}
        r = self.abrir(env=ambiente, input=tecla, stdin=None)
        self.addCleanup(lambda: (pasta / "Python3").exists() and os.rmdir(pasta / "Python3"))      # só a ligação, nunca o Python de verdade
        return r.returncode, r.stdout.decode("ascii", "replace")

    def test_sem_python_oferece_instalar_e_segue_sozinho(self):
        codigo, saida = self.sem_python(b"S", '@echo off\necho PEDIDO %*\nmklink /J "%LIGACAO%" "%DE_VERDADE%" >nul\n')
        self.assertIn("PEDIDO install -e --id Python.Python.3.14 --scope user", saida)
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn("ABRIU", saida)
        self.desligar(self.painel())

    def test_sem_python_quem_nao_quer_instalar_recebe_o_endereco(self):
        codigo, saida = self.sem_python(b"N", "@echo PEDIDO\n")
        self.assertNotIn("PEDIDO", saida)
        self.assertEqual((codigo, "ABRIU \"https://www.python.org/downloads/\"" in saida), (1, True), saida)

    def test_sem_python_e_sem_winget(self):
        codigo, saida = self.sem_python(b"")
        self.assertNotIn("[S,N]", saida)
        self.assertEqual((codigo, "ABRIU" in saida), (1, True), saida)

    def test_arquivo_aberto_de_dentro_do_zip(self):
        (self.programa / "iniciar.pyw").unlink()
        r = self.abrir()
        self.assertEqual((r.returncode, b"Extraia a pasta inteira" in r.stdout), (1, True))


if __name__ == "__main__":
    unittest.main()
