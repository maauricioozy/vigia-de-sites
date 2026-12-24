"""O arquivo de configuração: o que ele aceita, o que recusa e com que frase."""
import os
import re
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from vigia import config as c

EXEMPLO = (Path(__file__).resolve().parent.parent / "config.exemplo.toml").read_text(encoding="utf-8")


def erro(funcao, *a) -> str:
    try:
        funcao(*a)
    except c.ErroDeConfig as e:
        return str(e)
    return ""


class ArquivoDeExemplo(unittest.TestCase):
    def test_funciona_do_jeito_que_vem(self):
        lido = c.ler_texto(EXEMPLO)
        self.assertEqual([s.nome for s in lido.sites], ["Padaria do Bairro", "Oficina do Beto"])
        self.assertEqual(lido.sites[0].precisa_ter, "Encomendar")
        self.assertEqual([x.nome for x in lido.canais_do_site(lido.sites[1])], ["Celular da equipe"])

    def test_os_ajustes_mostrados_sao_os_de_fabrica(self):
        self.assertEqual(c.replace(c.ler_texto(EXEMPLO), sites=(), canais=()), c.Config())

    def test_cada_canal_comentado_funciona_quando_se_apaga_o_sinal(self):
        blocos = [re.sub(r"(?m)^# ", "", b) for b in EXEMPLO.split("# [[aviso]]\n")[1:]]
        canais = [c.montar_canal(tomllib.loads(b)) for b in blocos]
        self.assertEqual({x.tipo for x in canais} | {"ntfy"}, set(c.CANAIS))


class Leitura(unittest.TestCase):
    def test_arquivo_vazio_vale_os_ajustes_de_fabrica(self):
        self.assertEqual(c.ler_texto(""), c.Config())

    def test_erro_de_escrita_diz_a_linha(self):
        self.assertIn("perto da linha 3", erro(c.ler_texto, "[vigia]\nporta = 9000\nmoeda = \"R$\nx = 1"))

    def test_arquivo_do_bloco_de_notas_com_marca_no_comeco(self):
        with tempfile.TemporaryDirectory() as p:
            arquivo = Path(p) / "config.toml"
            arquivo.write_bytes("[vigia]\nmoeda = \"€\"\n".encode("utf-8-sig"))
            self.assertEqual(c.ler(arquivo).moeda, "€")
            arquivo.write_bytes("[vigia]\nmoeda = \"€\"\n".encode("utf-16"))
            self.assertIn("Salve de novo escolhendo UTF-8", erro(c.ler, arquivo))

    def test_o_que_esta_errado_vira_frase_e_nunca_uma_lista_vazia(self):
        for texto, pedaco in (
            ("[outro]", "Não conheço o bloco [outro]"),
            ("[site]\nendereco = \"a.example\"", "Use colchetes duplos: [[site]]"),
            ("[vigia]\nintervalo = 5", "não conheço o campo \"intervalo\""),
            ("[vigia]\nconferir_a_cada_minutos = \"5\"", "precisa ser um número"),
            ("[vigia]\nconferir_a_cada_minutos = 0", "entre 1 e 1.440"),
            ("[vigia]\nconferir_a_cada_minutos = true", "precisa ser um número"),
            ("[vigia]\nvigiar_dominio = \"sim\"", "true ou false"),
            ("[vigia]\nsinal_de_vida = \"hc-ping.com/x\"", "começar com https://"),
            ("[[site]]\nnome = \"Kiwi\"", "falta o endereço"),
            ("[[site]]\nendereco = \"kiwi\"", "não parece um site"),
            ("[[site]]\nendereco = \"ftp://kiwi.example\"", "precisa ser de um site"),
            ("[[site]]\nendereco = \"kiwi.example/uma pagina\"", "precisa ser de um site"),
            ("[[site]]\nendereco = \"kiwi.example:porta\"", "não entendi o endereço"),
            ("[[site]]\nendereco = \"kiwi.example\"\nanuncio = \"bing\"", "google, meta, os-dois ou nao"),
            ("[[site]]\nendereco = \"kiwi.example\"\nverba_por_dia = -1", "verba_por_dia"),
            ("[[site]]\nendereco = \"kiwi.example\"\navisos = [\"Sumiu\"]", "que não existe"),
            ("[[site]]\nendereco = \"kiwi.example\"\n[[site]]\nendereco = \"https://kiwi.example\"", "aparece duas vezes"),
            ("[[aviso]]\ntipo = \"pombo\"", "em tipo, use"),
            ("[[aviso]]\ntipo = \"telegram\"\nrobo = \"x\"", "falta preencher \"conversa\""),
            ("[[aviso]]\ntipo = \"discord\"\nendereco = \"discord.example/x\"", "começar com https://"),
            ("[[aviso]]\ntipo = \"ntfy\"\nassunto = \"a\"\n[[aviso]]\ntipo = \"ntfy\"\nassunto = \"b\"", "dois avisos com o nome"),
        ):
            with self.subTest(texto=texto):
                self.assertIn(pedaco, erro(c.ler_texto, texto))

    def test_no_painel_a_frase_vem_sem_nome_de_campo_do_arquivo(self):
        self.assertEqual(erro(c.montar_geral, {"conferir_a_cada_minutos": 0}, ""), "O intervalo entre as visitas precisa ficar entre 1 e 1.440.")
        self.assertEqual(erro(c.montar_site, {"endereco": ""}, ""), "Falta o endereço da página.")
        self.assertNotIn("_", erro(c.montar_site, {"endereco": "kiwi.example", "verba_por_dia": -1}, ""))

    def test_enderecos_que_as_pessoas_digitam(self):
        for digitado, fica in (("kiwi.example/promo", "https://kiwi.example/promo"), (" https://kiwi.example ", "https://kiwi.example"),
                               ("http://192.168.0.10:8080/x", "http://192.168.0.10:8080/x"), ("padariaaçúcar.example", "https://padariaaçúcar.example"),
                               ("localhost:3000", "https://localhost:3000")):
            self.assertEqual(c.montar_site({"endereco": digitado}).endereco, fica)

    def test_anuncio_escrito_de_outro_jeito(self):
        for escrito, fica in (("Não", "nao"), ("Os dois", "os-dois"), ("GOOGLE", "google"), ("", "nao")):
            self.assertEqual(c.montar_site({"endereco": "kiwi.example", "anuncio": escrito}).anuncio, fica)


class Segredos(unittest.TestCase):
    def test_variavel_de_ambiente_no_lugar_da_senha(self):
        canal = c.montar_canal({"tipo": "ntfy", "assunto": "env:ASSUNTO_DE_TESTE"})
        with mock.patch.dict(os.environ, {"ASSUNTO_DE_TESTE": "kiwi"}):
            self.assertEqual(canal.valor("assunto"), "kiwi")
        with mock.patch.dict(os.environ, {"ASSUNTO_DE_TESTE": ""}):
            self.assertIn("ASSUNTO_DE_TESTE, que está vazia", erro(canal.valor, "assunto"))

    def test_mascara_mostra_no_maximo_o_final(self):
        self.assertEqual(c.mascarar("abcdefghijkl"), "•••• ijkl")
        self.assertEqual(c.mascarar("curto"), "••••")
        self.assertEqual(c.mascarar("env:MINHA_SENHA"), "env:MINHA_SENHA")


class Gravacao(unittest.TestCase):
    def setUp(self):
        p = tempfile.TemporaryDirectory()
        self.addCleanup(p.cleanup)
        self.arquivo = Path(p.name) / "config.toml"

    CHEIA = c.Config(
        sites=(c.Site("Aspas \" e barra \\ e # e 🍞", "https://kiwi.example/?a=1&b=[2]", "os-dois", 1234.56, "Peça \"já\"", "computador", ("Zé",), False),
               c.Site("Outra", "https://outra.example")),
        canais=(c.Canal("Zé", "email", {"servidor": "smtp.exemplo.com.br", "de": "a@exemplo.com.br", "para": "b@exemplo.com.br", "senha": "a\"b\\c#d"}),),
        conferir_a_cada_minutos=7.5, moeda="US$", sinal_de_vida="https://vivo.example/x")

    def test_grava_e_le_sem_perder_nada(self):
        c.gravar(self.arquivo, self.CHEIA)
        self.assertEqual(c.ler(self.arquivo), self.CHEIA)

    def test_guarda_a_versao_anterior(self):
        c.gravar(self.arquivo, self.CHEIA)
        c.gravar(self.arquivo, c.Config())
        self.assertEqual(c.ler(self.arquivo.with_name("config.anterior.toml")), self.CHEIA)

    def test_disco_cheio_no_meio_nao_estraga_o_arquivo(self):
        c.gravar(self.arquivo, self.CHEIA)
        with mock.patch("os.fsync", side_effect=OSError(28, "No space left on device")), self.assertRaises(OSError):
            c.gravar(self.arquivo, c.Config())
        self.assertEqual(c.ler(self.arquivo), self.CHEIA)

    def test_trocar_ou_apagar_um_aviso_acompanha_as_paginas(self):
        renomeado = c.trocar_canal(self.CHEIA, "Zé", c.replace(self.CHEIA.canais[0], nome="Maria"))
        self.assertEqual(renomeado.sites[0].avisos, ("Maria",))
        sem = c.tirar_canal(self.CHEIA, "Zé")
        self.assertEqual((sem.canais, sem.sites[0].avisos), ((), ()))

    def test_nao_deixa_repetir_pagina_nem_nome_de_aviso(self):
        self.assertIn("já está na lista", erro(c.trocar_site, self.CHEIA, None, c.Site("De novo", "https://outra.example")))
        self.assertIn("Já existe um aviso", erro(c.trocar_canal, self.CHEIA, None, self.CHEIA.canais[0]))
        self.assertEqual(len(c.trocar_site(self.CHEIA, self.CHEIA.sites[1].id, c.Site("Novo nome", "https://outra.example")).sites), 2)


if __name__ == "__main__":
    unittest.main()
