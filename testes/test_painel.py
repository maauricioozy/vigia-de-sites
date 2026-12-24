"""O painel por HTTP, do jeito que o navegador fala com ele."""
import http.client
import json
import re
import threading
import unittest
from importlib import resources
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from testes.apoio import ComCenario, Falso
from vigia import config, painel
from vigia.painel import Painel

TELA = resources.files("vigia").joinpath("tela")


class ComPainel(ComCenario):
    def setUp(self):
        self.c = self.cenario()
        self.p = self.ligar()

    def ligar(self, portas=(0,), **k) -> Painel:
        p = Painel(self.c.vigia, portas, **k).ligar()
        self.addCleanup(p.server_close)
        self.addCleanup(p.shutdown)
        return p

    def pedir(self, metodo: str, caminho: str, corpo=None, p: Painel | None = None, **cab):
        p = p or self.p
        c = http.client.HTTPConnection("127.0.0.1", p.server_port, timeout=10)
        self.addCleanup(c.close)
        if metodo == "POST":
            corpo = corpo if isinstance(corpo, bytes) else json.dumps(corpo or {}).encode()
            cab.setdefault("X_Ficha", p.ficha)
        c.request(metodo, caminho, corpo, {k.replace("_", "-"): v for k, v in cab.items() if v is not None})
        r = c.getresponse()
        r.texto = r.read().decode("utf-8")
        return r

    def manda(self, caminho: str, corpo=None, **k) -> tuple[int, dict]:
        r = self.pedir("POST", caminho, corpo, **k)
        return r.status, json.loads(r.texto)


class Tela(ComPainel):
    def test_tudo_o_que_a_pagina_pede_vem_deste_computador(self):
        r = self.pedir("GET", "/")
        self.assertEqual(r.status, 200)
        self.assertIn(f'content="{self.p.ficha}"', r.texto)
        for nome in re.findall(r'(?:src|href)="([^"#]+)"', r.texto):
            self.assertEqual(self.pedir("GET", "/" + nome.lstrip("/")).status, 200, nome)
        for nome in painel.ARQUIVOS:
            texto = TELA.joinpath(nome).read_text(encoding="utf-8")
            self.assertNotRegex(texto, r"(?:src|href)=[\"']https?:|url\(\s*[\"']?https?:|@import|fetch\([\"'`]https?:", nome)

    def test_cabecalhos_de_protecao(self):
        r = self.pedir("GET", "/")
        self.assertIn("default-src 'none'; script-src 'self'", r.getheader("Content-Security-Policy"))
        self.assertEqual((r.getheader("X-Frame-Options"), r.getheader("Cache-Control")), ("DENY", "no-store"))
        self.assertNotRegex(TELA.joinpath("index.html").read_text(encoding="utf-8"), r"<script(?![^>]*src=)|\son\w+=|\sstyle=")

    def test_nao_entrega_outros_arquivos(self):
        for caminho in ("/../config.py", "/%2e%2e/config.py", "/tela/index.html", "/config.toml", "/api/nada"):
            self.assertEqual(self.pedir("GET", caminho).status, 404, caminho)

    def test_retrato(self):
        self.c.rodar(1)
        s = json.loads(self.pedir("GET", "/api/situacao").texto)
        self.assertEqual((s["sites"][0]["nome"], s["sites"][0]["estado"], s["resumo"]["ok"]), ("Kiwi", "ok", 1))
        d = json.loads(self.pedir("GET", f"/api/site?id={s['sites'][0]['id']}").texto)
        self.assertEqual((len(d["leituras"]), len(d["dias"])), (1, 30))


class Protecao(ComPainel):
    """Um site aberto em outra aba não pode ler nem mexer no vigia."""

    def test_dominio_de_fora_apontado_para_este_computador(self):
        for metodo, caminho in (("GET", "/"), ("GET", "/api/situacao"), ("POST", "/api/desligar")):
            for host in ("malvado.example", f"malvado.example:{self.p.server_port}", "127.0.0.1"):
                self.assertEqual(self.pedir(metodo, caminho, Host=host).status, 403)

    def test_mudanca_sem_a_ficha_da_pagina(self):
        for ficha in (None, "", "errada", "ficção"):
            status, r = self.manda("/api/desligar", X_Ficha=ficha)
            self.assertEqual((status, r["recarregar"]), (403, True))

    def test_mudanca_pedida_por_outra_origem(self):
        self.assertEqual(self.manda("/api/conferir", {"id": ""}, Origin="https://malvado.example")[0], 403)
        self.assertEqual(self.manda("/api/conferir", {"id": ""}, Origin="null")[0], 403)
        self.assertEqual(self.manda("/api/conferir", {"id": ""}, Origin=self.p.endereco.rstrip("/"))[0], 200)

    def test_pedido_torto_ou_enorme(self):
        self.assertEqual(self.manda("/api/conferir", b"{nada")[0], 400)
        self.assertEqual(self.manda("/api/conferir", b"[1]")[0], 404)
        self.assertEqual(self.manda("/api/conferir", {"id": 5})[0], 400)
        self.assertEqual(self.manda("/api/conferir", b"x" * 900_000), (413, {"erro": "É texto demais de uma vez. Divida em partes menores."}))
        self.assertIn("mais de 1.000", self.manda("/api/site/varios", {"texto": "a.example\n" * 1001})[1]["erro"])
        self.assertEqual(self.pedir("GET", "/api/desligar").status, 404)


class Botoes(ComPainel):
    ROBO = "robo-secreto-da-ana"

    def arquivo(self) -> config.Config:
        return config.ler(self.c.pasta / "config.toml")

    def test_acrescentar_mudar_e_apagar_uma_pagina(self):
        status, r = self.manda("/api/site/salvar", {"site": {"nome": "Beto", "endereco": "beto.example", "verba_por_dia": 50}})
        self.assertEqual(status, 200)
        self.assertEqual(self.arquivo().sites[1].endereco, "https://beto.example")
        self.manda("/api/site/salvar", {"id": r["id"], "site": {"nome": "Oficina", "endereco": "beto.example"}})
        self.assertEqual([s.nome for s in self.arquivo().sites], ["Kiwi", "Oficina"])
        self.manda("/api/site/ligar", {"id": r["id"], "ligado": False})
        self.assertFalse(self.arquivo().sites[1].ligado)
        self.manda("/api/site/apagar", {"id": r["id"]})
        self.assertEqual(len(self.arquivo().sites), 1)

    def test_erro_de_preenchimento_vira_frase_e_nao_grava(self):
        for corpo, pedaco in (({"site": {"endereco": ""}}, "Falta o endereço"), ({"site": {"endereco": "kiwi"}}, "não parece um site"),
                              ({"site": {"endereco": "https://kiwi.example/lp"}}, "já está na lista"), ({}, "Falta o endereço")):
            status, r = self.manda("/api/site/salvar", corpo)
            self.assertEqual(status, 400)
            self.assertIn(pedaco, r["erro"])
        self.assertEqual(len(self.arquivo().sites), 1)

    def test_varias_paginas_de_uma_vez(self):
        _, r = self.manda("/api/site/varios", {"texto": "a.example\n\nhttps://kiwi.example/lp\nb.example/x\nisso não é site", "anuncio": "meta"})
        self.assertEqual((r["novos"], [x["linha"] for x in r["recusados"]]), (2, ["https://kiwi.example/lp", "isso não é site"]))
        self.assertEqual([s.anuncio for s in self.arquivo().sites], ["google", "meta", "meta"])

    def test_segredo_nunca_volta_ao_navegador_e_nao_precisa_ser_redigitado(self):
        aviso = {"nome": "Ana", "tipo": "telegram", "robo": self.ROBO, "conversa": "42"}
        self.assertEqual(self.manda("/api/aviso/salvar", {"aviso": aviso})[0], 200)
        self.assertNotIn(self.ROBO, self.pedir("GET", "/api/situacao").texto)
        self.assertEqual(self.manda("/api/aviso/salvar", {"antigo": "Ana", "aviso": {**aviso, "nome": "Ana Lima", "robo": "", "conversa": "43"}})[0], 200)
        self.assertEqual(self.arquivo().canal("Ana Lima").dados, {"robo": self.ROBO, "conversa": "43"})
        self.assertIsNone(self.arquivo().canal("Ana"))
        self.assertEqual(self.manda("/api/aviso/apagar", {"nome": "Ana Lima"})[0], 200)
        self.assertIsNone(self.arquivo().canal("Ana Lima"))

    def test_conversas_do_telegram_com_a_chave_ja_salva(self):
        s = Falso({f"/bot{self.ROBO}/getUpdates": '{"ok": true, "result": [{"message": {"chat": {"id": 7, "first_name": "Ana"}}}]}'})
        self.addCleanup(s.fechar)
        self.manda("/api/aviso/salvar", {"aviso": {"nome": "Ana", "tipo": "telegram", "robo": self.ROBO, "conversa": "42"}})
        self.assertEqual(self.manda("/api/aviso/conversas", {"antigo": "Ana", "robo": "", "servidor": s.url}), (200, {"conversas": [{"id": "7", "nome": "Ana"}]}))
        self.assertIn("Cole primeiro", self.manda("/api/aviso/conversas", {"robo": "", "servidor": s.url})[1]["erro"])

    def test_ajustes(self):
        self.assertEqual(self.manda("/api/geral", {"conferir_a_cada_minutos": 10, "moeda": "US$"})[0], 200)
        self.assertEqual((self.arquivo().conferir_a_cada_minutos, self.arquivo().moeda, len(self.arquivo().sites)), (10, "US$", 1))
        self.assertIn("entre 1 e 1.440", self.manda("/api/geral", {"conferir_a_cada_minutos": 0})[1]["erro"])

    def test_disco_cheio_vira_frase_e_nao_perde_a_lista(self):
        with mock.patch("os.fsync", side_effect=OSError(28, "No space left on device")), self.assertLogs("vigia", "ERROR"):
            status, r = self.manda("/api/site/salvar", {"site": {"endereco": "beto.example"}})
        self.assertEqual(status, 500)
        self.assertIn("Não consegui gravar no disco", r["erro"])
        self.assertEqual([s.nome for s in self.arquivo().sites], ["Kiwi"])

    def test_desligar(self):
        desligou = threading.Event()
        p = self.ligar(ao_desligar=desligou.set)
        self.assertEqual(self.manda("/api/desligar", p=p)[0], 200)
        self.assertTrue(desligou.wait(5))


class Portas(ComPainel):
    def test_porta_ocupada_pula_para_a_seguinte(self):
        segundo = self.ligar((self.p.server_port, 0))
        self.assertNotEqual(segundo.server_port, self.p.server_port)
        self.assertEqual(self.pedir("GET", "/", p=segundo).status, 200)

    def test_abrir_nao_espera_a_rede_dizer_o_nome_do_computador(self):
        with mock.patch("socket.getfqdn", side_effect=AssertionError("procurou na rede o nome do computador")):
            self.assertEqual(self.pedir("GET", "/", p=self.ligar()).status, 200)

    def test_so_atende_este_computador(self):
        self.assertEqual(self.p.server_address[0], "127.0.0.1")


class NaDemonstracao(ComPainel):
    def test_nao_deixa_salvar_por_engano(self):
        mexidas = []
        falsa = SimpleNamespace(endereco_dos_sites="http://127.0.0.1:1", retrato=lambda: {"mensagens": []}, mexer=lambda *a: mexidas.append(a))
        p = self.ligar(demonstracao=falsa)
        for caminho in ("/api/site/salvar", "/api/site/varios", "/api/site/apagar", "/api/site/ligar", "/api/site/normal", "/api/aviso/salvar",
                        "/api/aviso/apagar", "/api/geral", "/api/inicio"):
            status, r = self.manda(caminho, p=p)
            self.assertEqual(status, 400, caminho)
            self.assertIn("só uma demonstração", r["erro"])
        self.assertEqual(self.manda("/api/mexer", {"host": "a.example", "como": "fora"}, p=p)[0], 200)
        self.assertEqual(mexidas, [("a.example", "fora")])
        self.assertIn("frame-src http://127.0.0.1:1", self.pedir("GET", "/", p=p).getheader("Content-Security-Policy"))


class PastaMostrada(unittest.TestCase):
    def test_esconde_o_nome_de_usuario(self):
        self.assertNotIn(str(Path.home()), painel.pasta_curta(Path.home() / ".vigia-de-sites"))
        self.assertTrue(painel.pasta_curta(Path.home() / ".vigia-de-sites").endswith(".vigia-de-sites"))


if __name__ == "__main__":
    unittest.main()
