"""Abre o Vigia de Sites sem janela de terminal. No Windows, dois cliques neste arquivo bastam."""
import os
import subprocess
import sys


def avisar(texto):
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Vigia de Sites", 0x30)
    else:
        print(texto)


aqui = os.path.dirname(os.path.abspath(__file__))
if sys.version_info < (3, 11):
    avisar("O Vigia de Sites precisa do Python 3.11 ou mais novo. Baixe em python.org/downloads e tente de novo.")
    sys.exit(1)

if "--soltar" in sys.argv:
    # chamado pelo "Abrir o Vigia.cmd": abre outra cópia sem terminal e deixa a janela preta fechar
    sem_janela = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    resto = [a for a in sys.argv[1:] if a != "--soltar"]
    subprocess.Popen([sem_janela if os.path.exists(sem_janela) else sys.executable, os.path.abspath(__file__)] + resto, cwd=aqui,
                     creationflags=0x00000008 | 0x00000200, close_fds=True)
    sys.exit(0)

sys.path.insert(0, aqui)
sys.dont_write_bytecode = True
from vigia.__main__ import principal  # noqa: E402

sys.exit(principal())
