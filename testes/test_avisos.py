"""Cada canal contra um receptor de mentira neste computador, com as regras que o serviço de verdade publica."""
import re
import unittest
from email import message_from_string, policy
from unittest import mock

from testes.apoio import Correio, Falso
from vigia import avisos, config, frases

AGORA = 1_800_000_000.0
CAIU = {"tipo": "abriu", "nome": "Ateliê <Kiwi> & Filhos", "endereco": "https://kiwi.example/lp", "anuncio": "google", "verba": 240.0, "moeda": "R$",
        "grupo": "queda", "estado": "fora", "causa": "http-500", "frase": "O servidor travou ao montar a página (erro 500).", "dica": "Chame quem cuida do site.",
        "inicio": AGORA - 360, "vezes": 6, "instavel": False}
VOLTOU = {**CAIU, "tipo": "fechou", "fim": AGORA, "inicio": AGORA - 3600}


class Texto(unittest.TestCase):
    def test_a_queda_diz_o_que_houve_desde_quando_e_o_que_fazer(self):
        titulo, texto = avisos.montar([CAIU], AGORA)
        self.assertEqual(titulo, "🔴 Fora do ar: Ateliê <Kiwi> & Filhos")
        for pedaco in ("erro 500", f"Desde {frases.quando(AGORA - 360, AGORA)}", "Conferi 6 vezes", "R$ 240,00 por dia", "R$ 10,00 por hora",
                       "pause o anúncio até resolver", "https://kiwi.example/lp"):
            self.assertIn(pedaco, texto)

    def test_a_volta_diz_quanto_durou_e_a_verba_estimada(self):
        titulo, texto = avisos.montar([VOLTOU], AGORA)
        self.assertTrue(titulo.startswith("🟢 Voltou"))
        self.assertIn("(1h)", texto)
        self.assertIn("R$ 10,00", texto)

    def test_cai_e_volta_e_caiu_de_vez_dizem_coisas_diferentes(self):
        desde = frases.quando(CAIU["inicio"], AGORA)
        for evento, titulo, frase, promessa in (
                ({**CAIU, "instavel": True}, "🔴 Cai e volta", f"Problema desde {desde}. A página ora abre, ora falha.",
                 "Só aviso de novo se ela cair de vez ou quando passar 30 minutos sem falhar."),
                ({**CAIU, "de_vez": True}, "🔴 Fora do ar", f"Desde {desde}, todas as visitas falharam. Antes disso ela caía e voltava.",
                 "Só aviso de novo quando ela passar 30 minutos sem falhar.")):
            t, texto = avisos.montar([evento], AGORA)
            self.assertTrue(t.startswith(titulo), t)
            self.assertIn(f"{frase} {promessa}", texto)
            _, texto = avisos.montar([{**evento, "lembrar": True}], AGORA)
            self.assertIn(frase, texto)
            self.assertNotIn("Só aviso de novo", texto, "quem ligou os lembretes recebe outros avisos antes disso")
        t, texto = avisos.montar([{**CAIU, "tipo": "lembrete", "instavel": True, "lembrar": True}], AGORA)
        self.assertTrue(t.startswith("🔴 Ainda cai e volta"), t)
        self.assertIn("ora abre, ora falha", texto)

    def test_queda_de_outro_dia_traz_o_dia(self):
        _, texto = avisos.montar([{**VOLTOU, "inicio": AGORA - 3 * 86400}], AGORA)
        self.assertRegex(texto, r"de \d\d/\d\d às \d\d:\d\d a")

    def test_varias_juntas_somam_a_verba(self):
        titulo, texto = avisos.montar([CAIU, {**CAIU, "nome": "Outra", "verba": 60.0}, {**VOLTOU, "nome": "Terceira"}], AGORA)
        self.assertEqual(titulo, "🔴 2 páginas com problema, 1 voltou")
        self.assertIn("R$ 300,00 por dia", texto)

    def test_de_cada_pagina_vale_a_ultima_noticia(self):
        """A internet do vigia falta por uma hora, e a mensagem que sai depois traz a queda e a volta."""
        titulo, texto = avisos.montar([CAIU, VOLTOU], AGORA)
        self.assertEqual(titulo, "🟢 1 voltou")
        self.assertNotIn("Pause", texto)
        titulo, texto = avisos.montar([CAIU, VOLTOU, {**CAIU, "instavel": True}], AGORA)
        self.assertEqual(titulo, "🔴 1 página com problema")
        self.assertIn("R$ 240,00 por dia. Pause os anúncios", texto)
        titulo, _ = avisos.montar([VOLTOU, {**CAIU, "nome": "Outra", "grupo": "lentidao", "estado": "lenta"}], AGORA)
        self.assertEqual(titulo, "🟡 1 voltou, 1 outro aviso")

    def test_nenhuma_mensagem_usa_travessao(self):
        for causa in frases.CAUSAS:
            frase, dica = frases.da_causa(causa)
            self.assertNotRegex("".join(avisos.montar([{**CAIU, "frase": frase, "dica": dica}], AGORA)), "[\u2013\u2014]")

    def test_texto_grande_e_dividido_sem_perder_linha_nem_passar_do_limite(self):
        linhas = [f"🔴 Página número {i} <com sinal> & acento está fora do ar" for i in range(400)] + ["x" * 9000]
        for tipo, limite in (("telegram", 4096), ("discord", 2000), ("slack", 4000), ("ntfy", 4096), ("whatsapp", 4096)):
            partes = avisos.partir("🔴 400 páginas", "\n".join(linhas), tipo)
            self.assertEqual("".join(partes).replace("\n", ""), "".join(linhas), tipo)
            for p in partes:
                inteiro = f"**🔴 400 páginas (99/99)**\n{p}"
                tamanho = len(inteiro.encode()) if tipo == "ntfy" else len(avisos._slack(inteiro)) if tipo == "slack" else len(inteiro.encode("utf-16-le")) // 2
                self.assertLessEqual(tamanho, limite, tipo)


class Canais(unittest.TestCase):
    def setUp(self):
        self.s = Falso({"*": (200, "{}")})
        self.addCleanup(self.s.fechar)

    def canal(self, tipo: str, **dados) -> config.Canal:
        campos = {"telegram": {"robo": "ROBO", "conversa": "42", "servidor": self.s.url}, "discord": {"endereco": self.s.url + "/gancho"},
                  "slack": {"endereco": self.s.url + "/gancho"}, "ntfy": {"assunto": "kiwi", "servidor": self.s.url}, "webhook": {"endereco": self.s.url + "/gancho"},
                  "whatsapp": {"servidor": self.s.url + "/", "instancia": "minha loja", "chave": "CHAVE", "numero": "+55 (00) 90000-0000"}}[tipo]
        return config.montar_canal({"tipo": tipo, **campos, **dados})

    def enviar(self, tipo: str, eventos=(CAIU,), **dados):
        avisos.enviar(self.canal(tipo, **dados), *avisos.montar(list(eventos), AGORA), list(eventos))
        return self.s.pedidos[-1]

    def recusa(self, tipo: str, resposta, **dados) -> avisos.ErroDeEnvio:
        self.s.rotas = {"*": resposta}
        with self.assertRaises(avisos.ErroDeEnvio) as e:
            self.enviar(tipo, **dados)
        return e.exception

    def test_telegram(self):
        p = self.enviar("telegram")
        self.assertEqual((p.caminho, p.json["chat_id"]), ("/botROBO/sendMessage", "42"))
        self.assertIn("Ateliê <Kiwi> & Filhos", p.json["text"])
        self.assertNotIn("parse_mode", p.json)

    def test_discord_nao_marca_ninguem(self):
        p = self.enviar("discord", eventos=[{**CAIU, "nome": "@everyone"}])
        self.assertEqual((p.busca, p.json["allowed_mentions"]), ({"wait": ["true"]}, {"parse": []}))
        self.assertTrue(p.json["content"].startswith("**🔴 Fora do ar: @everyone**"))

    def test_slack_com_os_sinais_trocados_e_a_resposta_conferida(self):
        self.s.rotas = {"*": (200, "ok")}
        self.assertIn("Ateliê &lt;Kiwi&gt; &amp; Filhos", self.enviar("slack").json["text"])
        self.assertFalse(self.recusa("slack", (200, "outra coisa")).definitivo)

    def test_ntfy(self):
        p = self.enviar("ntfy", chave="CHAVE")
        self.assertEqual((p.caminho, p.json["topic"], p.json["priority"], p.json["click"]), ("/", "kiwi", 4, "https://kiwi.example/lp"))
        self.assertEqual(p.cabecalhos["Authorization"], "Bearer CHAVE")
        self.assertEqual(self.enviar("ntfy", eventos=[VOLTOU]).json["priority"], 3)

    def test_whatsapp_nas_duas_versoes_da_evolution(self):
        p = self.enviar("whatsapp")
        self.assertEqual((p.canal.path, p.cabecalhos["apikey"], p.json["number"]), ("/message/sendText/minha%20loja", "CHAVE", "5500900000000"))
        self.assertIn("Fora do ar", p.json["text"])
        self.s.rotas = {"*": lambda p: (201, "{}") if "textMessage" in p.json else (400, '{"response": {"message": ["requires property \\"textMessage\\""]}}')}
        self.assertIn("Fora do ar", self.enviar("whatsapp").json["textMessage"]["text"])

    def test_webhook_manda_os_campos_separados(self):
        d = self.enviar("webhook").json
        self.assertEqual((d["app"], d["eventos"][0]["causa"], d["eventos"][0]["verba"]), ("vigia-de-sites", "http-500", 240.0))
        e = self.enviar("webhook", eventos=[{**CAIU, "de_vez": True, "lembrar": True}]).json["eventos"][0]
        self.assertTrue(e["de_vez"])
        self.assertNotIn("lembrar", e)

    def test_ajuste_errado_e_definitivo_e_servico_fora_nao(self):
        for tipo in ("telegram", "discord", "slack", "ntfy", "whatsapp", "webhook"):
            with self.subTest(tipo=tipo):
                self.assertTrue(self.recusa(tipo, (401, "{}")).definitivo)
                self.assertTrue(self.recusa(tipo, (404, "{}")).definitivo)
                fora = self.recusa(tipo, (502, "<h1>Bad Gateway</h1>"))
                self.assertEqual((fora.definitivo, fora.descartar), (False, False))
        self.assertTrue(self.recusa("telegram", (400, '{"description": "Bad Request: chat not found"}')).definitivo)
        self.assertTrue(self.recusa("telegram", (403, '{"description": "Forbidden: bot was blocked by the user"}')).definitivo)

    def test_texto_recusado_nao_tranca_a_fila(self):
        self.assertTrue(self.recusa("discord", (400, '{"content": ["Must be 2000 or fewer in length."]}')).descartar)

    def test_espera_o_tempo_que_o_servico_pede(self):
        for tipo, resposta, espera in (("telegram", (429, '{"parameters": {"retry_after": 35}}'), 36), ("discord", (429, '{"retry_after": 1.5}'), 2.5),
                                       ("slack", (429, "", {"Retry-After": "7"}), 8), ("webhook", (429, "", {"Retry-After": "amanhã"}), 31)):
            self.assertEqual(self.recusa(tipo, resposta).esperar, espera, tipo)

    def test_o_segredo_nao_aparece_na_mensagem_de_erro(self):
        for resposta in ((401, "{}"), (404, "{}"), (429, "{}"), (500, "{}"), lambda p: None):
            self.assertNotIn("ROBO", str(self.recusa("telegram", resposta)))

    def test_escolher_a_conversa_do_telegram(self):
        self.s.rotas = {"/botROBO/getUpdates": (200, '{"ok": true, "result": [{"update_id": 1, "message": {"chat": {"id": 42, "first_name": "Ana"}}},'
                                                     '{"update_id": 2, "my_chat_member": {"chat": {"id": -100, "title": "Equipe"}}},'
                                                     '{"update_id": 3, "message": {"chat": {"id": 42, "first_name": "Ana", "last_name": "Lima"}}}]}')}
        self.assertEqual(avisos.conversas_do_telegram("ROBO", self.s.url), [{"id": "42", "nome": "Ana Lima"}, {"id": "-100", "nome": "Equipe"}])
        self.s.rotas = {"*": (409, "{}")}
        with self.assertRaisesRegex(avisos.ErroDeEnvio, "outro programa"):
            avisos.conversas_do_telegram("ROBO", self.s.url)


class PorEmail(unittest.TestCase):
    def setUp(self):
        self.s = Correio()
        self.addCleanup(self.s.fechar)

    def canal(self, **dados):
        return config.montar_canal({"tipo": "email", "servidor": "127.0.0.1", "porta": str(self.s.server_address[1]), "de": "vigia@exemplo.com.br",
                                    "para": "ana@exemplo.com.br", **dados})

    def test_mensagem_chega_inteira_e_com_acento(self):
        avisos.enviar(self.canal(), *avisos.montar([CAIU], AGORA), [CAIU])
        m = message_from_string(self.s.mensagens[0], policy=policy.default)
        self.assertEqual((m["To"], m["Subject"]), ("ana@exemplo.com.br", "🔴 Fora do ar: Ateliê <Kiwi> & Filhos"))
        self.assertIn("travou ao montar a página", m.get_content())

    def test_nao_conta_ao_servidor_o_nome_deste_computador(self):
        with mock.patch("socket.getfqdn", side_effect=AssertionError("procurou na rede o nome do computador")):
            avisos.enviar(self.canal(), "t", "x", [])
        self.assertEqual(self.s.saudacao, "EHLO [127.0.0.1]")

    def test_senha_nunca_sai_por_conexao_aberta(self):
        # 127.0.0.1 é a exceção dos testes; com qualquer outro nome, sem TLS não há envio
        with mock.patch("socket.getaddrinfo", side_effect=lambda h, *a, _g=__import__("socket").getaddrinfo, **k: _g("127.0.0.1", *a, **k)):
            with self.assertRaises(avisos.ErroDeEnvio) as e:
                avisos.enviar(self.canal(servidor="smtp.exemplo.com.br", usuario="ana", senha="SEGREDO"), "t", "x", [])
        self.assertTrue(e.exception.definitivo)
        self.assertEqual(self.s.mensagens, [])
        self.assertNotIn("SEGREDO", str(e.exception))

    def test_servidor_desligado_tenta_de_novo_depois(self):
        porta = str(self.s.server_address[1])
        self.s.fechar()
        with self.assertRaises(avisos.ErroDeEnvio) as e:
            avisos.enviar(self.canal(porta=porta), "t", "x", [])
        self.assertFalse(e.exception.definitivo)


class LigadoAoCodigo(unittest.TestCase):
    def test_todo_canal_da_configuracao_sabe_entregar(self):
        self.assertEqual(set(avisos.ENTREGA), set(config.CANAIS))

    def test_a_tela_oferece_os_mesmos_canais(self):
        from importlib import resources
        tela = resources.files("vigia").joinpath("tela", "janelas.js").read_text(encoding="utf-8")
        bloco = tela[tela.index("const CANAL"):]
        for tipo in config.CANAIS:
            self.assertRegex(bloco, rf"(?m)^\s*[\"']?{re.escape(tipo)}[\"']?:")


if __name__ == "__main__":
    unittest.main()
