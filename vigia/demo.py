"""A demonstração: o vigia de verdade, conferindo sites de mentira que você derruba com um botão.

Sites, verbas e histórico são inventados. As visitas, a regra de confirmação, o texto e a entrega dos avisos são os mesmos do
programa; só os tempos são mais curtos, para não precisar esperar cinco minutos.
"""
from __future__ import annotations

import atexit
import json
import random
import re
import shutil
import tempfile
import threading
import time
import webbrowser
from html import escape
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import avaliacao, avisos, banco as bd, config as cfg, frases, incidente, rede
from .painel import Painel, Servidor
from .servico import Vigia

# host, caminho, nome, frase, detalhes, botão, cor, anúncio, verba por dia, demora em segundos
SITES = (
    ("padariadobairro.example", "/natal", "Padaria do Bairro", "Ceia de Natal pronta para levar", ("Panetone da casa", "Rabanada", "Peru assado"),
     "Encomendar pelo WhatsApp", "#9a3412", "google", 120.0, 0.9),
    ("ateliekiwi.example", "/encomendas", "Ateliê Kiwi", "Bolos e tortas por encomenda", ("Bolo de aniversário", "Torta de limão", "Doces para festa"),
     "Pedir orçamento", "#3f6212", "meta", 80.0, 1.2),
    ("estudiodaana.example", "/aula-gratis", "Estúdio da Ana", "Sua primeira aula de dança é por nossa conta", ("Turmas à noite", "Todos os níveis", "Perto do metrô"),
     "Marcar minha aula", "#6b21a8", "os-dois", 150.0, 0.7),
    ("petcaramelo.example", "/banho", "Pet Caramelo", "Banho e tosa com busca em casa", ("Busca e entrega", "Agenda no mesmo dia", "Produtos neutros"),
     "Agendar pelo WhatsApp", "#b45309", "google", 60.0, 1.6),
    ("violaodojorge.example", "/matricula", "Violão do Jorge", "Aprenda violão em 12 aulas", ("Do zero", "Aula individual", "Material incluído"),
     "Quero me matricular", "#1e3a8a", "meta", 45.0, 1.0),
    ("oficinadobeto.example", "/", "Oficina do Beto", "Revisão sem susto na conta", ("Orçamento na hora", "Peças com nota", "Leva e traz"),
     "Falar com o Beto", "#334155", "nao", 0.0, 0.5),
)
MODOS = ("boa", "fora", "wordpress", "clique")


def _pagina(s: tuple) -> str:
    host, _, nome, frase, detalhes, botao, cor, anuncio, *_ = s
    tags = {"google": "gtag('config','AW-000000000')", "meta": "fbq('init','000000000000000')"}
    medicao = ";".join(tags[k] for k in (("google", "meta") if anuncio == "os-dois" else (anuncio,)) if k in tags)
    itens = "".join(f"<li>{escape(d)}</li>" for d in detalhes)
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(nome)} | {escape(frase)}</title><style>
body{{margin:0;font:16px/1.5 "Segoe UI",system-ui,sans-serif;color:#1c1917;background:#fffdf8}}
header{{padding:14px 20px;font-weight:600;color:{cor}}}
main{{padding:28px 20px 32px;background:{cor};color:#fff}}h1{{font-size:27px;line-height:1.15;margin:0 0 14px;font-weight:650}}
ul{{margin:0 0 22px;padding-left:20px}}a{{display:block;text-align:center;background:#fff;color:{cor};font-weight:650;padding:13px;border-radius:8px;text-decoration:none}}
section{{padding:22px 20px;color:#57534e}}</style><script>function gtag(){{}}function fbq(){{}}{medicao}</script></head><body><header>{escape(nome)}</header><main><h1>{escape(frase)}</h1>
<ul>{itens}</ul><a href="https://wa.me/5500000000000">{escape(botao)}</a></main><section>Atendemos de segunda a sábado, das oito às dezoito. Fale com a
gente pelo WhatsApp e receba a resposta no mesmo dia. Este site é inventado e faz parte da demonstração do Vigia de Sites.</section></body></html>"""


FORA = """<!doctype html><html><head><title>500 Internal Server Error</title><style>body{font:16px/1.5 serif;margin:20px}</style></head><body>
<h1>Internal Server Error</h1><p>The server encountered an internal error and was unable to complete your request.</p></body></html>"""
WORDPRESS = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>WordPress &rsaquo; Erro</title><style>
body{background:#f1f1f1;font:15px/1.5 "Segoe UI",system-ui,sans-serif;color:#444;margin:0;padding:24px 16px}
div{background:#fff;border:1px solid #ccd0d4;padding:18px 22px}</style></head><body><div><p>Ocorreu um erro crítico neste site.</p></div></body></html>"""


class _Sites(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        d: Demonstracao = self.server.demonstracao
        p = urlsplit(self.path)
        host, espera = (self.headers.get("Host") or "").split(":")[0], True
        ver = p.path.startswith("/ver/")      # a pré-visualização ao lado do painel
        if ver:
            host, espera = p.path.split("/")[2], False
        site = next((s for s in SITES if s[0] == host), None)
        if site is None:
            status, corpo = 404, "<h1>Not Found</h1>"
        else:
            modo = d.modos[host]
            quebrou = modo == "fora" or modo == "clique" and any(k in parse_qs(p.query) for k in ("gclid", "fbclid"))
            status, corpo = (500, FORA) if quebrou else (200, WORDPRESS) if modo == "wordpress" else (200, _pagina(site))
            if espera:
                time.sleep(max(0.05, d.sorte.gauss(site[9], site[9] * 0.12)) if status == 200 else 0.1)
        dados = (re.sub("<script>.*?</script>", "", corpo) if ver else corpo).encode("utf-8")
        try:
            self.send_response(status)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(dados))), ("Cache-Control", "no-store"), ("Connection", "close")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(dados)
        except OSError:
            pass
        self.close_connection = True


class _Celular(BaseHTTPRequestHandler):
    """Faz o papel do Telegram: recebe a mensagem que o vigia manda e guarda para a tela mostrar."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        self.server.demonstracao.mensagens.append({"ts": time.time(), "texto": str(d.get("text", ""))})
        dados = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)


def _servidor(tratador, demonstracao) -> Servidor:
    s = Servidor(("127.0.0.1", 0), tratador)
    s.demonstracao = demonstracao
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    return s


class Demonstracao:
    def __init__(self):
        self.sorte = random.Random(7)
        self.modos = {s[0]: "boa" for s in SITES}
        self.mensagens: list[dict] = []
        self._sites, self._celular = _servidor(_Sites, self), _servidor(_Celular, self)
        for s in SITES:
            rede.MAPA[s[0]] = ("127.0.0.1", self._sites.server_port, "sem certificado")
        self.pasta = Path(tempfile.mkdtemp(prefix="vigia-demonstracao-"))
        canal = cfg.Canal("Celular da Ana", "telegram", {"robo": "robo-da-demonstracao", "conversa": "1",
                                                          "servidor": f"http://127.0.0.1:{self._celular.server_port}"})
        config = cfg.Config(sites=tuple(cfg.Site(nome=s[2], endereco=f"https://{s[0]}{s[1]}", anuncio=s[7], verba_por_dia=s[8]) for s in SITES),
                            canais=(canal,), conferir_a_cada_minutos=0.05, reconferir_a_cada_segundos=1.5, confirmar_por_minutos=0.05)
        semear(self.pasta, config, self.sorte)
        # o arquivo só aceita tempos de gente; os curtos da demonstração entram por cima, depois de ligar
        cfg.gravar(self.pasta / "config.toml", cfg.replace(config, conferir_a_cada_minutos=1, reconferir_a_cada_segundos=15, confirmar_por_minutos=1))
        self.vigia = Vigia(self.pasta, agrupar=(0.6, 0.6), internet=lambda: (True, 0.0), dominio=lambda d, pasta: {"vence": None, "erro": ""})
        self.vigia.outras_regras = {"janela": 6, "estavel": 6}
        self.vigia.folga = 0.1
        self.vigia.dominio_de = lambda host: host
        self.vigia._aplicar(config)

    @property
    def endereco_dos_sites(self) -> str:
        return f"http://127.0.0.1:{self._sites.server_port}"

    def mexer(self, host: str, como: str) -> None:
        if host in self.modos and como in MODOS:
            self.modos[host] = como

    def retrato(self) -> dict:
        return {"sites": self.endereco_dos_sites, "mensagens": self.mensagens[-20:],
                "paginas": [{"host": s[0], "nome": s[2], "como": self.modos[s[0]]} for s in SITES]}

    def fechar(self) -> None:
        self.vigia.parar.set()
        for s in (self._sites, self._celular):
            s.shutdown()
            s.server_close()
        self.vigia.banco.fechar()
        shutil.rmtree(self.pasta, ignore_errors=True)


def semear(pasta: Path, c: cfg.Config, sorte: random.Random) -> None:
    """Um mês de histórico inventado, para os gráficos não nascerem vazios."""
    b = bd.Banco(pasta / "vigia.db")
    agora, dia = time.time(), 86400
    # página, começou há quantas horas, durou quantos minutos, estado, causa
    casos = ((0, 6.2, 34, "fora", "http-500"), (3, 15.4, 50, "lenta", "lenta"), (1, 76, 22, "fora", "tempo"), (2, 171, 95, "quebrada", "wordpress"),
             (4, 262, 48, "fora", "certificado-vencido"), (0, 408, 41, "quebrada", "banco-de-dados"), (3, 551, 126, "fora", "http-503"))
    ops, ruins = [], []
    for n, ha, dura, estado, causa in casos:
        s, ini = c.sites[n], agora - ha * 3600
        fim = ini + dura * 60
        frase, dica = frases.da_causa(causa, limite="20", segundos="9,4", data=frases.data(ini))
        ruins.append((s.id, ini, fim, estado, causa))
        ops.append(("INSERT INTO incidentes VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?, 0, ?)",
                    (f"demo{n}{int(ha)}", s.id, s.nome, avaliacao.GRUPO[estado], estado, causa, frase, ini, fim, s.verba_por_dia)))
        if ha < 100:
            e = {"nome": s.nome, "endereco": s.endereco, "anuncio": s.anuncio, "verba": s.verba_por_dia, "moeda": c.moeda, "grupo": avaliacao.GRUPO[estado],
                 "estado": estado, "causa": causa, "frase": frase, "dica": dica, "inicio": ini, "fim": fim, "vezes": 6, "instavel": False}
            for tipo, quando in (("abriu", ini + 330), ("fechou", fim + 60)):
                if tipo == "abriu" or e["grupo"] == "queda":
                    titulo, texto = avisos.montar([{**e, "tipo": tipo}], quando)
                    ops.append(("INSERT INTO fila VALUES (?, ?, ?, ?, ?, '[]', ?, 0, ?, ?, '', 0)",
                                (f"demo{n}{int(ha)}{tipo}", quando, c.canais[0].nome, titulo, texto, quando, quando, quando)))
    for i, s in enumerate(c.sites):
        demora = SITES[i][9]
        ts, curta = agora - dia, agora - 9.7 * 3600 if i == 4 else agora      # uma falha que passou sozinha, sem virar aviso
        while ts < agora - 20:
            ruim = next((r for r in ruins if r[0] == s.id and r[1] <= ts < r[2]), None)
            if ts >= curta:
                ruim, curta = (s.id, ts, ts, "fora", "tempo"), agora
            hora = time.localtime(ts).tm_hour
            ms = 1000 * max(0.15, sorte.gauss(demora * (1.25 if 18 <= hora <= 22 else 1), demora * 0.14))
            ops.append(bd.leitura(s.id, ts, ruim[3] if ruim else "ok", ruim[4] if ruim else "", 9400 if ruim and ruim[3] == "lenta" else round(ms)))
            ts += 300 + sorte.uniform(-20, 20)
        ops.append(bd.estado(s.id, {"desde": agora - 30 * dia, "maquina": incidente.novo(), "ref": {}, "ultima": None, "so_para": "", "menores": {}}))
    validades = {}
    for i, falta in enumerate((71, 64, 9, 80, 52, 38)):
        validades[f"certificado:{SITES[i][0]}"] = {"vence": agora + falta * dia, "inicio": agora - 10 * dia, "avisado": 14 if falta < 14 else None}
    for i, falta in enumerate((212, 340, 128, 23, 301, 95)):
        validades[f"dominio:{SITES[i][0]}"] = {"vence": agora + falta * dia, "avisado": 30 if falta <= 30 else None, "erro": "", "proxima": agora + dia}
    ops += [bd.guardar("validades", validades), bd.guardar("ultimo_passo", agora)]
    b.gravar(*ops)
    b.fechar()


_aberta: Painel | None = None


def abrir(porta: int = 0) -> Painel:
    global _aberta
    if _aberta is None:
        d = Demonstracao()
        atexit.register(d.fechar)
        _aberta = Painel(d.vigia, [porta, 0], demonstracao=d).ligar()
        threading.Thread(target=d.vigia.rodar, daemon=True, name="demonstracao").start()
    return _aberta


def abrir_ao_lado() -> str:
    return abrir().endereco


def rodar(navegador: bool = True) -> int:
    p = abrir(8799)
    print(f"Demonstração: {p.endereco}  (Ctrl+C fecha)", flush=True)
    if navegador:
        webbrowser.open(p.endereco)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
