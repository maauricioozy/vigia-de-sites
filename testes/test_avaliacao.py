"""A página que veio é a página que a pessoa espera ver? Aqui ficam as que enganam: quebradas com status 200 e boas que parecem quebradas."""
import unicodedata
import unittest

from testes.apoio import BOA, TEXTO, html
from vigia import avaliacao, config, frases
from vigia.checagem import Visita

MENU = " ".join(f"<a href='/m{i}'>Seção {i} da loja</a>" for i in range(60))
SITE = config.Site("Kiwi", "https://kiwi.example/lp")
CONHECIDA = {"host": "kiwi.example", "caminho": "/lp", "tamanhos": [len(TEXTO)] * 5, "fechava": 5, "sinais": {}}


def ler(pagina: str = BOA, status: int = 200, final: str = "https://kiwi.example/lp", ref=None, site=SITE, **mais) -> avaliacao.Leitura:
    return avaliacao.avaliar(Visita(endereco=site.endereco, final=final, status=status, html=pagina, **mais), site, ref)


class QuebradaComStatus200(unittest.TestCase):
    PAGINAS = (
        ("wordpress", html("Ateliê Kiwi", "<p>There has been a critical error on this website.</p>")),
        ("wordpress", html("WordPress › Erro", "<p>Ocorreu um erro crítico neste site.</p>")),
        ("wordpress", html("Kiwi", "<p>Há um erro crítico no seu site. Verifique o e-mail do administrador.</p>")),
        ("wordpress", f"<html><head><title>Kiwi</title></head><body><nav>{MENU}</nav><p>{TEXTO * 8}</p><!DOCTYPE html><html><head><title>WordPress › Error"
                      "</title></head><body><p>There has been a critical error on this website.</p><p>Learn more about troubleshooting WordPress.</p></body></html>"),
        ("banco-de-dados", html("Error", "<h1>Error establishing a database connection</h1>")),
        ("banco-de-dados", html("Erro", "<h1>Erro ao estabelecer uma conexão com o banco de dados</h1>")),
        ("banco-de-dados", html("Kiwi", "SQLSTATE[HY000] [2002] Connection refused")),
        ("php", "<br /><b>Fatal error</b>:  Uncaught Error: Call to undefined function get_header() in /home/kiwi/index.php:12 "
                "Stack trace: #0 {main} thrown in <b>/home/kiwi/index.php</b> on line <b>12</b><br />"),
        ("php", f"<html><head><title>Kiwi</title></head><body><h1>Kiwi</h1><p>{TEXTO}</p><b>Parse error</b>: syntax error in x.php on line 9"),
        ("suspensa", html("Account Suspended", "<h1>This Account has been suspended.</h1>")),
        ("suspensa", html("Kiwi", "<p>Conta suspensa. Entre em contato com o financeiro.</p>")),
        ("a-venda", html("kiwi.example", "<h1>This domain is for sale</h1><p>Buy this domain today.</p>")),
        ("a-venda", html("Kiwi", "<h1>Este domínio está à venda</h1>")),
        ("a-venda", html("kiwi.example", "<script src='https://img.sedoparking.com/x.js'></script><p>Links relacionados</p>")),
        ("pasta-aberta", html("Index of /", "<h1>Index of /</h1><a href='x/'>x/</a>")),
        ("pagina-padrao", html("Welcome to nginx!", "<h1>Welcome to nginx!</h1><p>If you see this page, the web server is installed.</p>")),
        ("pagina-padrao", html("Apache2 Ubuntu Default Page: It works", "<p>It works!</p>")),
        ("nao-encontrada", html("Ateliê Kiwi", f"<nav>{MENU}</nav><h1>Página não encontrada</h1><p>O endereço não existe.</p>")),
        ("nao-encontrada", html("404 - Kiwi", "<h1>404</h1><p>Nada por aqui.</p>")),
        ("nao-encontrada", html("Página não encontrada | Kiwi", "<p>Volte ao início.</p>")),
        ("nao-encontrada", f"<html><head><title>Kiwi</title></head><body class='blog error404'><p>{TEXTO}</p></body></html>"),
        ("manutencao", html("Kiwi", "<p>Briefly unavailable for scheduled maintenance. Check back in a minute.</p>")),
        ("manutencao", html("Site em manutenção", "<p>Voltamos já.</p>")),
        ("erro-na-tela", html("Kiwi", "<h1>Internal Server Error</h1>")),
        ("erro-na-tela", html("502 Bad Gateway", "<p>Try again.</p>")),
        ("em-branco", ""),
        ("em-branco", "<html><head><title>Kiwi</title></head><body></body></html>"),
        ("em-branco", "<html><head><title>Kiwi</title><script async src='https://www.googletagmanager.com/gtag/js?id=G-X'></script>"
                      "<script>gtag('config','G-X')</script></head><body></body></html>"),
    )

    def test_cada_tela_de_erro_conhecida(self):
        for causa, pagina in self.PAGINAS:
            with self.subTest(causa=causa, pagina=pagina[:90]):
                l = ler(pagina)
                self.assertEqual((l.estado, l.causa), ("quebrada", causa))
                self.assertTrue(l.frase and l.dica)

    def test_vale_a_mesma_leitura_quando_a_pessoa_disse_que_e_assim_mesmo(self):
        for causa, pagina in self.PAGINAS:
            with self.subTest(causa=causa):
                self.assertEqual(ler(pagina, ref={"aceitas": [causa]}).estado, "ok")


class BoaQuePareceQuebrada(unittest.TestCase):
    PAGINAS = (
        ("página comum", BOA),
        ("só uma imagem com link", html("Promoção", "<a href='https://wa.me/5500000000000'><img src='/arte.png' alt='Natal'></a>")),
        ("artigo sobre erro 404", html("Como corrigir o erro 404 not found no seu site", f"<h1>Erro 404</h1><p>{TEXTO}</p>")),
        ("artigo curto sobre erro 404", html("Erro 404: como resolver", "<h1>Erro 404</h1><p>Confira o endereço e limpe o cache.</p>")),
        ("artigo sobre captcha", html("O que é captcha e quando usar", f"<h1>Captcha</h1><p>{TEXTO}</p>")),
        ("artigo sobre erro do WordPress", html("Erro crítico no WordPress", f"<h1>O que fazer</h1><p>A tela diz: há um erro "
                                                f"crítico no seu site.</p><p>{TEXTO * 3}</p>")),
        ("artigo sobre erro do PHP", html("Erro fatal", f"<p>Fatal error: Uncaught Error in x.php on line 12</p><p>{TEXTO}</p>")),
        ("artigo sobre banco de dados", html("Error establishing a database connection: o que é", f"<p>{TEXTO * 3}</p>")),
        ("imobiliária", html("Casas à venda", f"<h1>Casa à venda no bairro</h1><p>{TEXTO}</p>")),
        ("loja que vende manutenção", html("Manutenção de computadores", "<h1>Manutenção de computadores</h1><p>Atendemos em casa.</p>")),
        ("vídeo sem texto", html("Aula", "<video src='/a.mp4' controls></video>")),
        ("montada por JavaScript", "<html><head><title>Kiwi</title></head><body><div id='root'></div><script src='/app.js'></script></body></html>"),
        ("HTML torto", "<p>Ateliê Kiwi<div><b>Bolos e tortas todos os dias</p></i></section>"),
    )

    def test_nenhuma_vira_aviso(self):
        for nome, pagina in self.PAGINAS:
            with self.subTest(pagina=nome):
                l = ler(pagina)
                self.assertEqual((l.estado, l.causa), ("ok", ""))

    def test_pagina_que_vira_codigo(self):
        def tipo(t, ref=CONHECIDA):
            return ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": t})
        self.assertEqual(tipo("application/json").causa, "virou-codigo")
        self.assertEqual(tipo("application/pdf").estado, "ok")
        self.assertEqual(tipo("application/json", ref={"tamanhos": [0, 0, 0]}).estado, "ok", "endereço de sistema vigiado de propósito")
        self.assertEqual(tipo("application/json", ref=avaliacao.aceitar(CONHECIDA, "virou-codigo")).estado, "ok")

    def test_hospedagem_que_entrega_o_arquivo_em_vez_da_pagina(self):
        """O servidor deixa de rodar o PHP, responde 200 e manda o arquivo: quem clica no anúncio só vê um download."""
        def tipo(t, ref=CONHECIDA):
            return ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": t})
        for t in ("application/octet-stream", "application/x-httpd-php", "application/x-httpd-php82", "application/x-httpd-ea-php81", "text/x-php",
                  "application/zip"):
            with self.subTest(tipo=t):
                self.assertEqual(tipo(t).causa, "virou-arquivo")
                # quem vigia um .zip de propósito quer só saber se ele abre; o PHP do site nunca é para baixar
                self.assertEqual(tipo(t, ref={"tamanhos": [0, 0, 0]}).estado, "quebrada" if "php" in t else "ok")
                self.assertEqual(tipo(t, ref=avaliacao.aceitar(CONHECIDA, "virou-arquivo")).estado, "ok")
        for t in ("application/pdf", "Application/PDF; charset=binary", "image/jpeg", "video/mp4", "audio/mpeg"):
            with self.subTest(tipo=t):
                self.assertEqual(tipo(t).estado, "ok", "o navegador mostra na tela")
        self.assertEqual(tipo("application/vnd.php.serialized", ref={}).estado, "ok", "é resposta de sistema, não o código do site")

    def test_codigo_do_site_a_mostra_e_defeito_desde_a_primeira_visita(self):
        """A hospedagem parou de rodar o PHP e entrega o arquivo como texto: responde 200, tem bastante texto, e ninguém compra ali."""
        php = "<?php\nnamespace Kiwi;\ndefine('WP_USE_THEMES', true);\nrequire __DIR__ . '/wp-blog-header.php';\n"
        misturado = "<?php require 'topo.php'; ?>\n" + BOA
        for tipo in ("text/plain", "Text/Plain", "text/plain; charset=utf-8", " text/plain"):
            for pagina in (php, misturado, BOA, "\ufeff\r\n" + BOA, "<!-- topo -->\n" + BOA, "<title>Kiwi</title><p>Oi</p>",
                           '<?xml version="1.0"?>\n<!-- a --> <!-- b -->\n' + BOA, f"<!--{'x' * 9000}-->" + php, "<meta charset='utf-8'><p>Oi</p>"):
                for ref in ({}, CONHECIDA):
                    with self.subTest(tipo=tipo, pagina=pagina[:20], conhecida=bool(ref)):
                        l = ler(pagina, ref=ref, cabecalhos={"Content-Type": tipo})
                        self.assertEqual((l.estado, l.causa), ("quebrada", "virou-codigo"))
                        self.assertEqual(ler(pagina, ref=avaliacao.aceitar(ref, "virou-codigo"), cabecalhos={"Content-Type": tipo}).estado, "ok")
        for tipo in (None, "", "charset=utf-8", "*/*", "text", "unknown/unknown"):
            with self.subTest(sem_tipo=tipo):
                cabecalhos = {} if tipo is None else {"Content-Type": tipo}
                self.assertEqual(ler(php, cabecalhos=cabecalhos).causa, "virou-codigo")

    def test_sem_tipo_que_diga_algo_vale_o_conteudo_como_no_navegador(self):
        for tipo in (None, "", "charset=utf-8", "*/*", "application/unknown", "text/html", "TEXT/HTML; charset=utf-8", "application/xhtml+xml", "text/xml"):
            for ref in ({}, CONHECIDA):
                with self.subTest(tipo=tipo, conhecida=bool(ref)):
                    l = ler(BOA, ref=ref, cabecalhos={} if tipo is None else {"Content-Type": tipo})
                    self.assertEqual((l.estado, l.causa, l.arquivo), ("ok", "", False))
        for tipo in ("text/plain", "", "charset=utf-8"):
            for texto in ('{"status": "ok", "fila": 0}', "window.loja = {itens: []};", "Estamos funcionando normalmente."):
                with self.subTest(tipo=tipo, texto=texto):
                    self.assertEqual(ler(texto, cabecalhos={"Content-Type": tipo}).estado, "ok", "endereço de sistema vigiado de propósito")
                    self.assertEqual(ler(texto, ref=CONHECIDA, cabecalhos={"Content-Type": tipo}).causa, "virou-codigo")

    def test_pagina_que_o_navegador_baixa_em_vez_de_mostrar(self):
        def ler_com(valor, ref):
            return ler(BOA, ref=ref, cabecalhos={"Content-Type": "text/html", "Content-Disposition": valor})
        for valor in ("attachment", 'Attachment; filename="lp.html"'):
            self.assertEqual(ler_com(valor, CONHECIDA).causa, "virou-arquivo")
            self.assertEqual(ler_com(valor, {}).estado, "ok", "arquivo vigiado de propósito")
        self.assertEqual(ler_com("inline", CONHECIDA).estado, "ok")

    def test_pagina_que_nao_fecha_o_html_tambem_e_pagina_conhecida(self):
        ref = {}
        for _ in range(3):
            ref = avaliacao.aprender(ref, ler(BOA.replace("</html>", ""), cabecalhos={"Content-Type": "text/html"}), 0.0)
        self.assertEqual(ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": "application/json"}).causa, "virou-codigo")
        self.assertEqual(ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": "application/zip"}).causa, "virou-arquivo")

    def test_endereco_de_sistema_que_mostra_uma_pagina_por_um_tempo_nao_vira_alarme(self):
        """Um /saude que responde JSON e, durante uma troca de versão, mostra a página de aviso da hospedagem."""
        def json():
            return ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": "application/json"})
        for ritmo in (60, 600, 7200):
            with self.subTest(segundos_entre_as_visitas=ritmo):
                ref, agora = {}, 1_800_000_000.0
                for l in [json] * 5 + [ler] * 4 + [json]:
                    l = l()
                    self.assertEqual(l.estado, "ok")
                    ref, agora = avaliacao.aprender(ref, l, agora), agora + ritmo
                comeco = agora
                while agora - comeco < 30 * 3600:
                    ref = avaliacao.aprender(ref, ler(ref=ref), agora)
                    virou = "virou-codigo" if agora - comeco >= 86400 else ""
                    self.assertEqual(json().causa, virou, "só depois de um dia inteiro como página ele passa a ser página")
                    agora += ritmo

    def test_um_pdf_no_meio_nao_faz_esquecer_que_ali_ha_uma_pagina(self):
        ref = {}
        for i in range(12):
            pdf = ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": "application/pdf"})
            ref = avaliacao.aprender(ref, pdf if i == 5 else ler(ref=ref), 1_800_000_000.0 + 300 * i)
        self.assertEqual(ler("", ref=ref, e_html=False, cabecalhos={"Content-Type": "application/json"}).causa, "virou-codigo")

    def test_json_nunca_ensina_que_ali_ha_uma_pagina(self):
        """Há sistema que manda JSON dizendo que é página, e o que responde 403 de propósito. O dia em que alguém acerta o tipo não é queda."""
        certo = {"Content-Type": "application/json"}
        for corpo, status, cabecalhos, ref in ((' {"status": "ok"}', 200, {"Content-Type": "text/html"}, {}), ("[1, 2, 3]", 200, {"Content-Type": "text/html"}, {}),
                                               ('{"erro": "sem chave"}', 403, certo, {"aceitas": ["http-403"]})):
            with self.subTest(corpo=corpo):
                for i in range(12):
                    l = ler(corpo, status, ref=ref, cabecalhos=cabecalhos)
                    self.assertEqual(l.estado, "ok")
                    ref = avaliacao.aprender(ref, l, 1_800_000_000.0 + 300 * i)
                self.assertEqual(ler("", ref=ref, e_html=False, cabecalhos=certo).estado, "ok")

    def test_texto_puro_ainda_e_lido(self):
        texto = {"Content-Type": "text/plain"}
        for corpo in ("OK", "1"):
            self.assertEqual(ler(corpo, cabecalhos=texto).estado, "ok", "é a resposta inteira, não uma página vazia")
            self.assertEqual(ler(corpo, cabecalhos={"Content-Type": "text/html"}).causa, "em-branco")
        self.assertEqual(ler(" \n", cabecalhos=texto).causa, "em-branco")
        for ref in ({}, CONHECIDA):
            self.assertEqual(ler("Internal Server Error", ref=ref, cabecalhos=texto).causa, "erro-na-tela", "a notícia é o erro, não o jeito como ele veio")

    def test_assim_mesmo_vale_para_o_jeito_de_vir_e_nao_para_o_que_vem(self):
        texto = {"Content-Type": "text/plain"}
        ref = avaliacao.aceitar({**CONHECIDA, "sinais": {"whatsapp": 9}}, "virou-codigo")
        self.assertEqual(ler("Estamos funcionando.", ref=ref, cabecalhos=texto).estado, "ok", "o botão que saiu junto não é outra notícia")
        self.assertEqual(ler("Error establishing a database connection", ref=ref, cabecalhos=texto).causa, "banco-de-dados")
        self.assertEqual(ler(" ", ref=ref, cabecalhos=texto).causa, "em-branco")

    def test_assim_mesmo_deixa_de_valer_depois_de_um_dia_como_pagina(self):
        def texto():
            return ler(TEXTO, ref=ref, cabecalhos={"Content-Type": "text/plain"})
        ref, agora = avaliacao.aceitar(CONHECIDA, "virou-codigo"), 1_800_000_000.0
        for _ in range(500):
            ref, agora = avaliacao.aprender(ref, texto(), agora), agora + 300
        self.assertEqual(texto().estado, "ok")
        comeco = agora
        while agora - comeco < 30 * 3600:
            ref = avaliacao.aprender(ref, ler(ref=ref), agora)
            self.assertEqual(texto().estado, "quebrada" if agora - comeco >= 86400 else "ok", (agora - comeco) / 3600)
            agora += 300

    def test_texto_obrigatorio_vale_tambem_em_endereco_de_sistema(self):
        com = config.replace(SITE, precisa_ter='"status": "ok"')

        def json(texto, **mais):
            return ler("", site=com, e_html=False, texto=texto, cabecalhos={"Content-Type": "application/json"}, **mais)
        self.assertEqual(json('{"status":  "OK", "fila": 0}').estado, "ok")
        self.assertEqual(json('{"status": "fora"}').causa, "texto-sumiu")
        self.assertEqual(json("").causa, "texto-sumiu", "resposta vazia não tem o texto")
        self.assertEqual(ler("", site=com, e_html=False, cabecalhos={"Content-Type": "application/pdf"}).estado, "ok")
        self.assertEqual(ler("", site=com, ilegivel=True).estado, "ok", "o que não deu para ler não acusa ninguém")
        self.assertEqual(json('{"lista": [1, 2', enorme=True).estado, "ok", "o texto pode vir depois do limite de leitura")

    def test_texto_obrigatorio_escrito_do_jeito_que_o_json_escreve(self):
        com = config.replace(SITE, precisa_ter="Pães 🥐 em kiwi.example/loja")
        dados = r'{"frase": "P\u00e3es \ud83e\udd50 em kiwi.example\/loja", "torto": "\ud83e \q"}'
        json = {"Content-Type": "application/json"}
        self.assertEqual(ler("", site=com, e_html=False, texto=dados, cabecalhos=json).estado, "ok")
        self.assertEqual(ler("", site=com, e_html=False, texto=dados.replace("loja", "casa"), cabecalhos=json).causa, "texto-sumiu")
        self.assertEqual(ler(BOA + f"<script>window.loja = {dados}</script>", site=com).estado, "ok")
        self.assertEqual(ler("", 302, aplicativo=True, site=com).causa, "texto-sumiu")

    def test_texto_obrigatorio_vale_no_que_a_pessoa_disse_que_e_assim_mesmo(self):
        com = config.replace(SITE, precisa_ter="Escolha o seu pedido")
        for causa, cabecalhos in (("virou-codigo", {"Content-Type": "text/plain"}),
                                  ("virou-arquivo", {"Content-Type": "text/html", "Content-Disposition": "attachment"})):
            aceita = avaliacao.aceitar(CONHECIDA, causa)
            with self.subTest(causa=causa):
                self.assertEqual(ler("Escolha o SEU pedido", site=com, ref=aceita, cabecalhos=cabecalhos).estado, "ok")
                self.assertEqual(ler("Em manutenção", site=com, ref=aceita, cabecalhos=cabecalhos).causa, "texto-sumiu")

    def test_endereco_que_abre_um_aplicativo_esta_no_ar(self):
        self.assertEqual(ler("", 302, aplicativo=True).estado, "ok")
        self.assertEqual(ler("", 302, aplicativo=True, ref=CONHECIDA).estado, "ok")
        self.assertEqual(ler(html("Kiwi", ""), aplicativo=True).estado, "ok", "página vazia que só chama o WhatsApp")
        self.assertEqual(ler(html("Kiwi", "<h1>Internal Server Error</h1>"), aplicativo=True).causa, "erro-na-tela")
        self.assertEqual(ler("", 302).estado, "fora")
        com = config.replace(SITE, precisa_ter="Escolha o seu pedido")
        self.assertEqual(ler("", 302, aplicativo=True, site=com).causa, "texto-sumiu", "a página com o texto deu lugar ao WhatsApp")

    def test_arquivo_que_nao_e_pagina_basta_abrir(self):
        self.assertEqual(ler("", e_html=False).estado, "ok")
        self.assertEqual(ler("", ilegivel=True).estado, "ok")


class CompararTextos(unittest.TestCase):
    def test_simples_tira_todo_acento_que_existe_e_junta_os_espacos(self):
        acentos = "".join(c for c in map(chr, range(0x110000)) if unicodedata.combining(c))
        self.assertGreater(len(acentos), 800)
        self.assertEqual(avaliacao.simples(f"\u00a0 A{acentos}ção\x1c\u2028À\t VISTA… já ’ok’ \ufb01m\n"), "acao a vista... ja 'ok' fim")
        self.assertEqual(avaliacao.simples(""), "")

    def test_letra_que_vira_dezoito_vale_por_uma_e_a_pagina_nao_cresce(self):
        self.assertEqual(len(avaliacao.simples("\ufdfa\ufdfb" * 500)), 1000)
        self.assertNotEqual(avaliacao.simples("\ufdfa"), avaliacao.simples("\ufdfb"))
        self.assertIn(avaliacao.simples("Muhammad \ufdfa"), avaliacao.simples("<p>  muhammad\n\ufdfa</p>"))


class RespostaDoServidor(unittest.TestCase):
    def test_erro_do_servidor_e_queda_e_todo_codigo_tem_frase(self):
        for status in (400, 401, 402, 404, 410, 418, 451, 500, 502, 503, 504, 508, 509, 522, 530):
            with self.subTest(status=status):
                l = ler("<h1>x</h1>", status)
                self.assertEqual(l.estado, "fora")
                self.assertTrue(l.frase and l.dica)
                self.assertNotIn("{", l.frase + l.dica)

    def test_bloqueio_de_robo_nao_e_queda(self):
        desafio = html("Just a moment...", "<p>Checking your browser before accessing.</p>")
        for l in (ler("Forbidden", 403), ler("x", 406), ler("Slow down", 429), ler(desafio, 403), ler(desafio, 503), ler(desafio),
                  ler(BOA, cabecalhos={"cf-mitigated": "challenge"}), ler(html("", "<script>_cf_chl_opt={}</script>"), 503)):
            self.assertEqual((l.estado, l.grupo), ("bloqueada", "bloqueio"))

    def test_bloqueio_aceito_vira_no_ar(self):
        self.assertEqual(ler("Forbidden", 403, ref={"aceitas": ["http-403"]}).estado, "ok")
        self.assertEqual(ler(html("Just a moment...", ""), 503, ref={"aceitas": ["robo"]}).estado, "ok")
        self.assertEqual(ler("Forbidden", 404, ref={"aceitas": ["http-403"]}).estado, "fora")

    def test_todas_as_causas_tem_frase_completa(self):
        for causa in frases.CAUSAS:
            frase, dica = frases.da_causa(causa, host="kiwi.example", limite="20", data="01/02/2027", destino="x.example", texto="Pedir", segundos="9")
            self.assertNotRegex(frase + dica, r"[{}\u2013\u2014]")
            self.assertTrue(frase.endswith(".") and dica.endswith("."), causa)


class MudouDeUmaVisitaParaOutra(unittest.TestCase):
    def test_texto_obrigatorio(self):
        com = config.replace(SITE, precisa_ter="Escolha o  SEU pedido")
        self.assertEqual(ler(site=com).estado, "ok")
        self.assertEqual(ler(html("Kiwi", "<p>Loja fechada para balanço, volte em janeiro.</p>"), site=com).causa, "texto-sumiu")
        no_codigo = config.replace(SITE, precisa_ter="AW-000000000")
        self.assertEqual(ler(BOA + "<script>gtag('config','AW-000000000')</script>", site=no_codigo).estado, "ok")

    def test_endereco_que_passou_a_levar_para_outro_site(self):
        l = ler(final="https://loja-estranha.example/", ref=CONHECIDA)
        self.assertEqual(l.causa, "outro-site")
        self.assertIn("loja-estranha.example", l.frase)
        self.assertEqual(ler(final="https://www.kiwi.example/lp", ref=CONHECIDA).estado, "ok")

    def test_pagina_apagada_que_joga_o_visitante_na_inicial(self):
        self.assertEqual(ler(final="https://kiwi.example/", ref=CONHECIDA).causa, "foi-para-a-inicial")
        self.assertEqual(ler(final="https://kiwi.example/", ref={**CONHECIDA, "caminho": "/"}).estado, "ok")

    def test_depois_de_uma_tag_sem_fim_nao_se_le_mais_nada(self):
        """Os leitores de HTML das várias versões do Python discordam aqui; o navegador esconde o resto."""
        for resto in ("<meta <meta <meta", "<!-- nota <p>escondido</p>", '<a title="sem fim>texto</a>', "</p"):
            pag = avaliacao.Pagina("<p>Oi</p>" + resto)
            self.assertEqual((pag.texto, pag.fecha), ("Oi", False), resto)

    def test_marcacao_torta_que_o_navegador_perdoa_nao_esconde_a_pagina(self):
        """O <![endif]--> solto é sobra de truque para o Internet Explorer, e nem todo Python sabia onde ele acaba."""
        for torta in ("<!--[if lt IE 9]> <!-- nota --> <script src='a.js'></script> <![endif]-->", "<![if !IE]>", "<![ x ]>", "<!-->", "<!--->",
                      "<!-- nota --!>", "<![CDATA[ x ]]>", "<!ELEMENT br EMPTY>", "<?xml version='1.0'?>"):
            for depois in ("", "<script>if (a[0]>1) { b() }</script>"):
                pag = avaliacao.Pagina(f"<p>Um</p>{torta}<p>Dois</p>{depois}<p>Três</p></html>")
                self.assertEqual((pag.texto, pag.fecha), ("Um Dois Três", True), torta)

    def test_conteudo_que_encolheu_ou_veio_pela_metade(self):
        self.assertEqual(ler(html("Kiwi", "<p>Oi.</p>"), ref=CONHECIDA).causa, "encolheu")
        self.assertEqual(ler(BOA[:len(BOA) // 2], ref=CONHECIDA).causa, "cortada")
        self.assertEqual(ler(BOA[:len(BOA) // 2], ref={**CONHECIDA, "fechava": 0}).estado, "ok")
        quase = BOA.replace("</p></body></html>", "")
        self.assertEqual(ler(quase, ref=CONHECIDA).estado, "ok")
        self.assertEqual(ler(quase, ref=CONHECIDA, cortado=True).causa, "cortada")
        self.assertEqual(ler(BOA, ref=CONHECIDA, cortado=True).estado, "ok")
        self.assertEqual(ler(quase, ref=CONHECIDA, enorme=True).estado, "ok")

    def test_site_que_ficou_privado(self):
        self.assertEqual(ler(html("Acessar", f"<form><input name='log'></form>{TEXTO}"), final="https://kiwi.example/wp-login.php").causa, "pede-login")

    def test_botao_do_whatsapp_que_sumiu_vira_atencao_e_nao_queda(self):
        ref = {}
        for _ in range(3):
            ref = avaliacao.aprender(ref, ler(BOA + "<a href='https://wa.me/5500000000000'>Pedir</a>"), 0.0)
        l = ler(ref=ref)
        self.assertEqual((l.estado, l.causa, l.grupo), ("atencao", "sinal-whatsapp", "atencao"))
        self.assertEqual(ler(ref=avaliacao.aceitar(ref, "sinal-whatsapp")).estado, "ok")

    def test_sinal_que_ora_aparece_ora_nao_nao_incomoda(self):
        ref = {}
        for i in range(12):
            ref = avaliacao.aprender(ref, ler(BOA + ("<a href='tel:0'>Ligar</a>" if i % 2 else "")), 0.0)
        self.assertEqual(ler(ref=ref).estado, "ok")

    def test_leitura_ruim_nao_ensina_nada(self):
        self.assertEqual(avaliacao.aprender(CONHECIDA, ler("", 500), 0.0), CONHECIDA)

    def test_aceitar_a_mudanca_faz_dela_o_normal(self):
        mudou = ler(final="https://loja-nova.example/lp", ref=CONHECIDA)
        ref = avaliacao.aceitar(CONHECIDA, mudou.causa, mudou)
        self.assertEqual(ler(final="https://loja-nova.example/lp", ref=ref).estado, "ok")

    def test_lentidao(self):
        l = ler(segundos=9.43)
        self.assertEqual((l.estado, l.grupo), ("lenta", "lentidao"))
        self.assertIn("9,4 segundos", l.frase)


class DominioPrincipal(unittest.TestCase):
    def test_reconhece_o_mesmo_site(self):
        for host, principal in (("www.kiwi.com.br", "kiwi.com.br"), ("lp.kiwi.com.br", "kiwi.com.br"), ("lp.kiwi.med.br", "kiwi.med.br"),
                                ("kiwi.com", "kiwi.com"), ("a.b.kiwi.com", "kiwi.com"), ("lp.kiwi.co.uk", "kiwi.co.uk"), ("KIWI.example.", "kiwi.example"),
                                ("192.168.0.10", "192.168.0.10"), ("localhost", "localhost")):
            self.assertEqual(avaliacao.dominio_principal(host), principal)


if __name__ == "__main__":
    unittest.main()
