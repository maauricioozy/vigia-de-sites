"""python -m vigia: liga o vigia e abre o painel no navegador."""
from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import time
import webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import __version__

log = logging.getLogger("vigia")


def pasta_de_dados(escolhida: str = "") -> Path:
    return Path(escolhida or os.environ.get("VIGIA_DADOS") or Path.home() / ".vigia-de-sites").expanduser().resolve()


class _Ajuda(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "Uso: ")


class Trava:
    """Um vigia por pasta de dados. Dois ao mesmo tempo mandariam cada aviso em dobro. O sistema solta a trava sozinho
    quando o programa termina, mesmo que ele caia."""

    def __init__(self, caminho: Path):
        self.caminho, self._f = caminho, None

    def pegar(self) -> bool:
        f = open(self.caminho, "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self._f = f
        return True


def mostrar(texto: str) -> None:
    """Sem janela de terminal, um erro no começo passaria despercebido."""
    if sys.stderr is not None:
        print(texto, file=sys.stderr)
    elif os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Vigia de Sites", 0x30)


def _anotar_em(pasta: Path) -> None:
    arquivo = RotatingFileHandler(pasta / "vigia.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.setLevel(logging.INFO)
    log.addHandler(arquivo)
    log.propagate = False


def _painel_aberto(pasta: Path) -> str:
    """Endereço do painel do vigia que já está rodando nesta pasta."""
    try:
        return json.loads((pasta / "painel.json").read_text(encoding="utf-8"))["endereco"]
    except (OSError, ValueError, KeyError):
        return ""


def conferir(endereco: str, anuncio: str, aparelho: str) -> int:
    """Uma visita só, com o resultado no terminal. Saída 0: no ar; 1: fora ou quebrada; 2: abriu com ressalva ou não deu para conferir."""
    from . import checagem, config, frases
    try:
        site = config.montar_site({"endereco": endereco, "anuncio": anuncio, "aparelho": aparelho}, "Página")
    except config.ErroDeConfig as e:
        print(e)
        return 2
    l = checagem.checar(site)
    print(f"{frases.ESTADOS[l.estado]}: {site.endereco}")
    if l.frase:
        print(l.frase, l.dica)
    if l.grupo == "queda" and l.status:
        so = checagem.so_para_quem(site)
        if so:
            print(frases.SO_PARA[so])
    if l.status:
        print(f"Resposta em {frases.numero(l.segundos)} s." + (f" Título: {l.titulo}" if l.titulo else ""))
    if l.sinais:
        print("Achei na página: " + ", ".join(frases.SINAIS[s] for s in l.sinais) + ".")
    return {"ok": 0, "queda": 1}.get(l.grupo, 2)


def ligar(pasta: Path, abrir: bool) -> int:
    from . import config, demo, inicio_automatico
    from .painel import Painel
    from .servico import Vigia

    pasta.mkdir(parents=True, exist_ok=True)
    trava = Trava(pasta / "vigia.trava")
    fim = time.monotonic() + 10
    while not trava.pegar():
        # outro vigia nesta pasta: já aberto, ainda abrindo ou terminando de desligar
        if endereco := _painel_aberto(pasta):
            if abrir:
                webbrowser.open(endereco)
            return 0
        if time.monotonic() > fim:
            mostrar("O Vigia de Sites já está rodando, mas o painel não respondeu. Reinicie o computador ou feche o programa pelo Gerenciador de Tarefas.")
            return 1
        time.sleep(0.3)
    _anotar_em(pasta)
    log.info("vigia %s ligado", __version__)
    aberto = pasta / "painel.json"
    aberto.unlink(missing_ok=True)
    vigia = Vigia(pasta)
    if not vigia.arquivo.exists() and not vigia.erro_config:
        vigia.salvar_config(config.Config())
    porta = vigia.config.porta
    painel = Painel(vigia, [*range(porta, min(porta + 10, 65536)), 0], ao_desligar=vigia.parar.set)
    painel.abrir_demonstracao = demo.abrir_ao_lado
    painel.ligar()
    aberto.write_text(json.dumps({"endereco": painel.endereco, "processo": os.getpid()}), encoding="utf-8")
    try:
        inicio_automatico.acompanhar_mudanca_de_pasta(pasta)
    except OSError:
        log.exception("não consegui conferir o início automático")
    if sys.stdout is not None:
        print(f"Painel: {painel.endereco}  (Ctrl+C desliga o vigia)", flush=True)
    if abrir:
        webbrowser.open(painel.endereco)
    for sinal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sinal, lambda *_: vigia.parar.set())
    try:
        vigia.rodar()
    finally:
        aberto.unlink(missing_ok=True)
        painel.shutdown()
        vigia.banco.fechar()
        log.info("vigia desligado")
    return 0


def principal(args: list[str] | None = None) -> int:
    if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ajuda = argparse.ArgumentParser(prog="python -m vigia", usage="%(prog)s [opções]", add_help=False, formatter_class=_Ajuda,
                                    description="Avisa quando a página do seu anúncio cai ou quebra.")
    p = ajuda.add_argument_group("Opções")
    p.add_argument("-h", "--ajuda", "--help", action="help", help="mostra esta ajuda")
    p.add_argument("--versao", action="version", version=f"Vigia de Sites {__version__}", help="mostra a versão")
    p.add_argument("--sem-navegador", action="store_true", help="liga o vigia sem abrir o painel")
    p.add_argument("--pasta", default="", help="onde ficam a configuração e o histórico (padrão: .vigia-de-sites na sua pasta de usuário)")
    p.add_argument("--demo", action="store_true", help="abre a demonstração, com sites e avisos inventados")
    p.add_argument("--conferir", metavar="ENDERECO", help="visita uma página uma vez e mostra o resultado")
    p.add_argument("--anuncio", default="google", choices=("google", "meta", "os-dois", "nao"), help="com --conferir: de qual anúncio vem o visitante")
    p.add_argument("--aparelho", default="celular", choices=("celular", "computador"), help="com --conferir: aparelho do visitante")
    a = ajuda.parse_args(args)
    if a.conferir:
        return conferir(a.conferir, a.anuncio, a.aparelho)
    if a.demo:
        from . import demo
        return demo.rodar(navegador=not a.sem_navegador)
    pasta = pasta_de_dados(a.pasta)
    try:
        return ligar(pasta, abrir=not a.sem_navegador)
    except Exception as e:  # noqa: BLE001
        log.exception("o vigia não ligou")
        mostrar(f"O Vigia de Sites não conseguiu ligar.\n\n{type(e).__name__}: {e}\n\nO detalhe está em {pasta / 'vigia.log'}.")
        return 1


if __name__ == "__main__":
    sys.exit(principal())
