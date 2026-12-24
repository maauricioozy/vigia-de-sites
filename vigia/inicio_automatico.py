"""Liga e desliga a abertura junto com o Windows, pela lista de programas de inicialização do próprio usuário (sem administrador)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

CHAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME = "Vigia de Sites"
RAIZ = Path(__file__).resolve().parent.parent


def _empacotado() -> bool:
    """O Python da Microsoft Store grava no registro numa cópia só dele, que o Windows não lê ao ligar."""
    import ctypes
    tamanho = ctypes.c_uint32(0)
    try:
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(tamanho), None) == 122
    except (AttributeError, OSError):
        return False


def comando(pasta: Path | None = None) -> str:
    sem_janela = Path(sys.executable).with_name("pythonw.exe")
    partes = [str(sem_janela if sem_janela.exists() else sys.executable), str(RAIZ / "iniciar.pyw"), "--sem-navegador"]
    if pasta and pasta != Path.home() / ".vigia-de-sites":
        partes += ["--pasta", str(pasta)]
    return " ".join(f'"{p}"' if " " in p or not p.startswith("--") else p for p in partes)


def _ler() -> str:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE) as k:
            return str(winreg.QueryValueEx(k, NOME)[0])
    except OSError:
        return ""


def situacao() -> dict:
    """`como`: "botao" quando o painel sabe ligar; "na-mao" quando a pessoa precisa seguir as instruções do README."""
    if os.name != "nt" or _empacotado():
        return {"como": "na-mao", "ligado": False}
    return {"como": "botao", "ligado": bool(_ler())}


def ligar(pasta: Path | None = None) -> None:
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CHAVE, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, NOME, 0, winreg.REG_SZ, comando(pasta))


def desligar() -> None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, NOME)
    except FileNotFoundError:
        pass


def _so_opcoes(linha: str) -> str:
    return linha.partition('iniciar.pyw"')[2]


def acompanhar_mudanca_de_pasta(pasta: Path) -> None:
    """Mudar o programa de lugar, ou trocar de Python, deixaria o início automático apontando para o nada, sem aviso nenhum."""
    if os.name != "nt" or _empacotado():
        return
    gravado, certo = _ler(), comando(pasta)
    # as opções iguais dizem que é este mesmo vigia, e não outro com a própria pasta de dados
    if gravado and _so_opcoes(gravado) == _so_opcoes(certo) and not all(Path(p).exists() for p in re.findall('"([^"]+)"', gravado)[:2]):
        ligar(pasta)
