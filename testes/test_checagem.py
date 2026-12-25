"""A visita inteira, com servidor de verdade neste computador: redirecionamento, cookie, clique do anúncio e celular."""
import re
import time
import unittest
from unittest import mock

from testes.apoio import BOA, TEXTO, ComServidor, html
from vigia import avaliacao, checagem, config, rede

SITE = config.Site("Kiwi", "http://kiwi.example/lp")
APP = "<html><head><title>Kiwi</title></head><body><div id='root'></div><script src='/app.js'></script></body></html>"


class ComoQuemClicouNoAnuncio(ComServidor):
    def visitar(self, **k):
        checagem.checar(config.replace(SITE, **k))
        return self.servidor.pedidos[-1]

    def test_chega_pelo_celular_e_com_o_codigo_do_clique(self):
        p = self.visitar()
        self.assertEqual(p.metodo, "GET")
        self.assertIn("Mobile", p.cabecalhos["User-Agent"])
        self.assertTrue(p.busca["gclid"][0].startswith("VigiaDeSites-"))
        self.assertNotIn("fbclid", p.busca)

    def test_cada_anuncio_com_o_seu_codigo(self):
        self.assertEqual(set(self.visitar(anuncio="meta").busca), {"fbclid"})
        self.assertEqual(set(self.visitar(anuncio="os-dois").busca), {"gclid", "fbclid"})
        self.assertEqual(self.visitar(anuncio="nao").busca, {})
        self.assertNotIn("Mobile", self.visitar(aparelho="computador").cabecalhos["User-Agent"])

    def test_respeita_o_que_ja_esta_no_endereco(self):
        p = self.visitar(endereco="http://kiwi.example/lp?utm_source=google&gclid=meu")
        self.assertEqual(p.busca, {"utm_source": ["google"], "gclid": ["meu"]})

    def test_o_codigo_muda_a_cada_visita(self):
        self.assertNotEqual(self.visitar().busca["gclid"], self.visitar().busca["gclid"])


class SoParaQuemVemDoAnuncio(ComServidor):
    def achado(self, site=SITE) -> str:
        self.assertEqual(checagem.checar(site).estado, "fora")
        return checagem.so_para_quem(site)

    def test_pagina_que_so_quebra_com_o_clique(self):
        self.servidor.rotas["/lp"] = lambda p: (500, "erro") if "gclid" in p.busca else BOA
        self.assertEqual(self.achado(), "clique")

    def test_pagina_que_so_quebra_no_celular(self):
        self.servidor.rotas["/lp"] = lambda p: (500, "erro") if "Mobile" in p.cabecalhos["User-Agent"] else BOA
        self.assertEqual(self.achado(), "celular")

    def test_pagina_fora_para_todo_mundo(self):
        self.servidor.rotas["/lp"] = (500, "erro")
        self.assertEqual(self.achado(), "")

    def test_site_que_voltou_no_meio_da_conferencia_nao_culpa_o_clique(self):
        self.servidor.rotas["/lp"] = (500, "erro")
        self.assertEqual(checagem.checar(SITE).estado, "fora")
        self.servidor.rotas["/lp"] = BOA
        self.assertEqual(checagem.so_para_quem(SITE), "")


class Caminho(ComServidor):
    def test_hospedagem_que_entrega_o_arquivo_em_vez_da_pagina(self):
        ref = {}
        for _ in range(3):
            ref = avaliacao.aprender(ref, checagem.checar(SITE, ref), 0.0)
        self.servidor.rotas["/lp"] = (200, "<?php require 'pagina.php';", {"Content-Type": "application/x-httpd-php"})
        l = checagem.checar(SITE, ref)
        self.assertEqual((l.estado, l.causa), ("quebrada", "virou-arquivo"))

    def test_segue_redirecionamento_e_guarda_o_destino_final(self):
        self.servidor.rotas.update({"/lp": (301, "", {"Location": "/nova#topo"}), "/nova": BOA})
        l = checagem.checar(SITE)
        self.assertEqual((l.estado, l.caminho), ("ok", "/nova"))

    def test_site_que_grava_um_cookie_e_recarrega(self):
        self.servidor.rotas["/lp"] = lambda p: BOA if "visto=1" in (p.cabecalhos["Cookie"] or "") else \
            (302, "", {"Location": p.canal.path, "Set-Cookie": ["visto=1; Path=/; HttpOnly", "outro=2; Domain=.kiwi.example"]})
        self.assertEqual(checagem.checar(SITE).estado, "ok")
        self.assertIn("outro=2", self.servidor.pedidos[-1].cabecalhos["Cookie"])

    def test_cookie_nao_vaza_para_outro_site(self):
        self.apelidar("outra.example", self.servidor)
        self.servidor.rotas.update({"/lp": (302, "", {"Location": "http://outra.example/b", "Set-Cookie": "segredo=1"}), "/b": BOA})
        checagem.checar(SITE)
        self.assertIsNone(self.servidor.pedidos[-1].cabecalhos["Cookie"])

    def test_laco_sem_fim(self):
        self.servidor.rotas["/lp"] = lambda p: (302, "", {"Location": p.canal.path})
        self.assertEqual(checagem.checar(SITE).causa, "redirecionamentos")

    def test_pulo_feito_pela_propria_pagina(self):
        self.servidor.rotas.update({"/lp": html("", "").replace("<title>", "<meta http-equiv='refresh' content='0; url=/ok'><title>"), "/ok": BOA})
        self.assertEqual(checagem.checar(SITE).caminho, "/ok")

    def test_pulo_demorado_ou_so_para_quem_nao_tem_javascript_e_ignorado(self):
        for tag in ("<meta http-equiv='refresh' content='300'>", "<meta http-equiv='refresh' content='30; url=/x'>",
                    "<noscript><meta http-equiv='refresh' content='0; url=/x'></noscript>"):
            self.servidor.rotas.update({"/lp": BOA.replace("<title>", tag + "<title>"), "/x": (500, "")})
            self.assertEqual(checagem.checar(SITE).estado, "ok", tag)

    def test_pagina_que_abre_o_aplicativo_do_whatsapp(self):
        self.servidor.rotas["/lp"] = (302, BOA, {"Location": "whatsapp://send?phone=0"})
        self.assertNotEqual(checagem.visitar(SITE.endereco).falha, "resposta-invalida")
        for destino in ("whatsapp://send?phone=0", "vnd.youtube://watch?v=0", "tel:+550000000000", "intent://send#Intent;end", "fb-messenger://user/0"):
            self.servidor.rotas["/lp"] = (302, "", {"Location": destino})
            self.assertEqual(checagem.checar(SITE).estado, "ok", destino)

    def test_destino_digitado_errado_nao_e_aplicativo(self):
        for destino in ("htttps://kiwi.example/promo", "ttps://kiwi.example/promo", "httos://kiwi.example/promo", "kiwi.example:443/promo",
                        "localhost:8080/promo", "about:blank", "ftp://kiwi.example/promo"):
            with self.subTest(destino):
                self.servidor.rotas["/lp"] = lambda p, d=destino: (302, "", {"Location": d})
                self.assertEqual(checagem.checar(SITE).estado, "fora")

    def test_tipo_repetido_vale_o_ultimo_que_diz_algo_como_no_navegador(self):
        for tipo, causa in ((["text/plain"], "virou-codigo"), ("text/html, text/plain", "virou-codigo"), ("text/plain, text/html; charset=utf-8", ""),
                            (["*/*"], ""), (["lixo"], "")):
            with self.subTest(tipo=tipo):
                self.servidor.rotas["/lp"] = (200, BOA, {"Content-Type": tipo})
                self.assertEqual(checagem.checar(SITE).causa, causa)

    def test_pagina_que_vira_codigo_na_tela(self):
        def cru(tipo, corpo):
            """Sem passar pelo apoio, que sempre põe um Content-Type."""
            def responder(p):
                p.canal.send_response(200)
                for k, v in (("Content-Type", tipo), ("Connection", "close")):
                    if v is not None:
                        p.canal.send_header(k, v)
                p.canal.end_headers()
                p.canal.wfile.write(corpo.encode("utf-8"))
                p.canal.close_connection = True
            return responder
        php = "<?php\nrequire __DIR__ . '/wp-blog-header.php';\n"
        for tipo in ("text/plain", None):
            with self.subTest(tipo=tipo):
                self.servidor.rotas["/lp"] = cru(tipo, php)
                self.assertEqual(checagem.checar(SITE).causa, "virou-codigo")
        for tipo in ("charset=utf-8", "*/*", None):
            with self.subTest(pagina_boa_com_tipo=tipo):
                self.servidor.rotas["/lp"] = cru(tipo, BOA)
                self.assertEqual(checagem.checar(SITE).estado, "ok")
        # mostrada como texto, a página não pula sozinha para outra
        self.servidor.rotas["/lp"] = cru("text/plain", BOA.replace("<title>", "<meta http-equiv='refresh' content='0; url=/ok'><title>"))
        l = checagem.checar(SITE)
        self.assertEqual((l.causa, l.caminho), ("virou-codigo", "/lp"))

    def test_texto_obrigatorio_em_endereco_de_sistema(self):
        site = config.replace(SITE, precisa_ter="funcionando")
        for corpo, estado in (('{"loja": "funcionando"}', "ok"), ('{"loja": "parada"}', "quebrada")):
            self.servidor.rotas["/lp"] = (200, corpo, {"Content-Type": "application/json"})
            self.assertEqual(checagem.checar(site).estado, estado)

    def test_site_publico_que_manda_para_a_rede_de_casa_nao_e_seguido(self):
        self.servidor.rotas["/lp"] = (302, "", {"Location": f"http://127.0.0.1:{self.servidor.server_port}/roteador"})
        with mock.patch.object(rede, "publico", side_effect=lambda ip, vez=iter([True]): next(vez, False)):
            self.assertEqual(checagem.checar(SITE).causa, "rede-interna")
        self.assertEqual([p.caminho for p in self.servidor.pedidos], ["/lp"])


class Conteudo(ComServidor):
    def test_acentos_em_qualquer_codificacao(self):
        for corpo, cab in ((html("Pães e bolos", TEXTO).encode("cp1252"), {"Content-Type": "text/html"}),
                           (html("Pães e bolos", TEXTO).encode("utf-8"), {"Content-Type": "text/html"}),
                           (html("Pães e bolos", TEXTO).encode("latin-1"), {"Content-Type": "text/html; charset=ISO-8859-1"}),
                           (html("Pães e bolos", TEXTO).encode("utf-8"), {"Content-Type": "text/html; charset=undefined"}),
                           (html("Pães e bolos", TEXTO).encode("utf-8-sig"), {"Content-Type": "text/html; charset=errado"})):
            self.servidor.rotas["/lp"] = (200, corpo, cab)
            self.assertEqual(checagem.checar(SITE).titulo, "Pães e bolos")

    def test_pdf_e_imagem_basta_abrir(self):
        self.servidor.rotas["/lp"] = (200, b"%PDF-1.7", {"Content-Type": "application/pdf"})
        self.assertEqual(checagem.checar(SITE).estado, "ok")

    def test_lentidao_e_medida_ate_o_fim_da_pagina(self):
        self.servidor.rotas["/lp"] = lambda p: time.sleep(0.6) or BOA
        self.assertEqual(checagem.checar(SITE, None, 0.5).estado, "lenta")

    def test_pagina_montada_por_javascript(self):
        self.servidor.rotas["/lp"] = APP
        for resposta, estado in (((200, "console.log(1)", {"Content-Type": "text/javascript"}), "ok"), ((404, "nada"), "quebrada"),
                                 ((200, APP), "quebrada"), ((500, "erro"), "ok")):
            self.servidor.rotas["/app.js"] = resposta
            l = checagem.checar(SITE)
            self.assertEqual((l.estado, l.monta_com_js), (estado, True))
        self.servidor.rotas["/app.js"] = (404, "nada")
        self.assertEqual(checagem.checar(SITE, {"aceitas": ["script-sumiu"]}).estado, "ok")

    def test_servidor_que_morre_no_meio_da_montagem(self):
        def morre(p):
            p.canal.send_response(200)
            p.canal.send_header("Transfer-Encoding", "chunked")
            p.canal.end_headers()
            pedaco = BOA.replace("</p></body></html>", "").encode()
            p.canal.wfile.write(b"%x\r\n%s\r\n" % (len(pedaco), pedaco))
        ref = {}
        for _ in range(3):
            ref = avaliacao.aprender(ref, checagem.checar(SITE, ref), 0.0)
        self.servidor.rotas["/lp"] = morre
        self.assertEqual(checagem.checar(SITE, ref).causa, "cortada")


class Defesa(ComServidor):
    """Páginas feitas para travar quem lê com expressão regular."""

    def test_pagina_hostil_nao_segura_o_vigia(self):
        for corpo in ("<" * 200_000, "<meta " * 30_000, "<!--x>" * 30_000, "<![endif]-->" * 30_000, "<a b=\"" * 30_000, "<script>" * 30_000,
                      "a: fatal error: " * 20_000, "<title>" + " |" * 50_000, "404 " * 50_000, "<h1>" + "erro " * 40_000 + "</h1>",
                      "<div>" * 100_000, "\ufdfa" * 600_000, "\ufdfa\u0301" * 360_000, "\u321d" * 600_000,
                      ("texto", "<!--x-->" * 60_000), ("texto", "<!--" * 100_000), ("texto", "<?xml " * 60_000)):
            with self.subTest(corpo=corpo[:30]):
                self.servidor.rotas["/lp"] = (200, corpo[1], {"Content-Type": "text/plain"}) if isinstance(corpo, tuple) else corpo
                comeco = time.monotonic()
                checagem.checar(SITE)
                self.assertLess(time.monotonic() - comeco, 4)

    def test_nada_da_pagina_entra_no_pedido_seguinte_sem_limpeza(self):
        self.servidor.rotas.update({"/lp": (302, "", {"Location": "/b?x=1 y%0d%0aX-Falso: 1"}), "/b": BOA})
        checagem.checar(SITE)
        self.assertIsNone(self.servidor.pedidos[-1].cabecalhos["X-Falso"])
        self.assertTrue(re.match(r"/b\?x=1%20y%0d%0aX-Falso:%201", self.servidor.pedidos[-1].canal.path))


if __name__ == "__main__":
    unittest.main()
