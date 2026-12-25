"""O comportamento que a pessoa sente: quando chega aviso, quantos chegam e o que eles dizem."""
import random
import re
import sqlite3
import unittest

from testes.apoio import CAIU, Cenario, ComCenario, Falso, Relogio, leitura
from vigia import avisos, banco, config, frases, rede

DIA = 86400
SEM_REDE = leitura("fora", "dns", status=0)


class RelogioQueAnda(Relogio):
    """Anda um pouquinho a cada olhada, como o de verdade: duas horas lidas em seguida nunca são iguais."""
    def __call__(self) -> float:
        self.agora += 0.0005
        return self.agora


def entre(a, b, ruim=CAIU):
    return lambda m: ruim if a <= m < b else leitura()


class QuedaEVolta(ComCenario):
    def test_uma_queda_e_uma_volta_geram_um_aviso_cada(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(30, 60)
        c.rodar(180)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertLessEqual(c.enviados[0][0], 30 + 11)
        self.assertLessEqual(c.enviados[1][0], 60 + 5)
        self.assertIn("erro 500", c.enviados[0][3])
        self.assertIn("R$ 100,00 por dia", c.enviados[0][3])
        self.assertRegex(c.enviados[1][3], r"\((2[5-9]|3[0-5]) min\)")

    def test_piscada_nao_avisa(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m % 40 < 3 else leitura()
        c.rodar(600)
        self.assertEqual(c.enviados, [])

    def test_site_instavel_nao_vira_enxurrada(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m < 300 and m % 60 < 40 else leitura()
        c.rodar(400)
        self.assertLessEqual(len(c.enviados), 4)
        self.assertIn("🔴 Cai e volta: Kiwi", c.titulos)
        self.assertEqual(c.titulos[-1], "🟢 Voltou: Kiwi")

    def test_caiu_voltou_e_caiu_de_vez(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m < 10 or 25 <= m < 300 else leitura()
        c.rodar(60)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi", "🔴 Cai e volta: Kiwi"])
        self.assertTrue(c.vigia.situacao()["sites"][0]["instavel"])
        c.rodar(400)
        self.assertEqual(c.titulos[3:], ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertRegex(c.enviados[3][3], "Desde .*, todas as visitas falharam")
        self.assertIn("Antes disso ela caía e voltava.", c.enviados[3][3])
        self.assertLessEqual(c.enviados[3][0], 25 + 60 + 12)

    def test_pagina_que_segue_abrindo_entre_as_visitas_nao_caiu_de_vez(self):
        """De 15 em 15 minutos, cinco visitas seguidas podem acertar só os trechos ruins de uma página que abre o tempo todo entre elas."""
        for semente in range(3):
            c, sorte = self.cenario(conferir_a_cada_minutos=15), random.Random(semente)
            trechos = [CAIU if sorte.random() < 0.7 else leitura() for _ in range(721)]
            c.paginas["Kiwi"] = lambda m, trechos=trechos: trechos[int(m // 2)]
            c.rodar(1440, passo=20)
            self.assertIn("🔴 Cai e volta: Kiwi", c.titulos)
            self.assertEqual([texto for *_, texto in c.enviados if "caía e voltava" in texto], [])

    def test_quem_caiu_de_vez_so_pelo_anuncio_fica_sabendo_e_o_painel_concorda(self):
        c = self.cenario()
        c.so_para = "clique"
        c.paginas["Kiwi"] = lambda m: CAIU if m < 10 or 25 <= m < 45 or m >= 50 else leitura()
        c.rodar(130)
        _, _, titulo, texto = c.enviados[-1]
        s = c.vigia.situacao()["sites"][0]
        self.assertEqual((titulo, s["instavel"]), ("🔴 Fora do ar: Kiwi", False))
        self.assertIn(f"Desde {frases.quando(s['desde'], c.relogio.agora)}, todas as visitas falharam", texto)
        self.assertIn("Só acontece para quem chega pelo anúncio", texto)

    def test_vizinhas_que_caem_de_vez_saem_na_mesma_mensagem(self):
        nomes = [f"Loja {i}" for i in range(10)]
        c = self.cenario(nomes)
        for n in nomes:
            c.paginas[n] = lambda m: leitura("fora", "http-500", status=500, ip="203.0.113.5") if m < 10 or m >= 25 else leitura(ip="203.0.113.5")
        c.rodar(120)
        self.assertEqual([t for m, _, t, _ in c.enviados if m > 60], ["🔴 10 páginas com problema"])

    def test_queda_aberta_pela_versao_1_0_0_tambem_ganha_o_aviso(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m < 10 or m >= 25 else leitura()
        c.rodar(45)
        (id_, e), = c.vigia.estados.items()
        del e["maquina"]["incidente"]["sem_abrir"]      # essa versão não guardava desde quando a página não abre
        c.vigia.banco.gravar(banco.estado(id_, e))
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        c.rodar(60)
        self.assertEqual(c.titulos[-1], "🔴 Fora do ar: Kiwi")
        self.assertLessEqual(c.enviados[-1][0], 25 + 60 + 12)

    def test_ida_e_volta_para_a_versao_1_0_0_nao_inventa_que_ela_caiu_de_vez(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m < 10 or m >= 25 and (m - 25) % 20 < 6 else leitura()
        c.rodar(127)
        (id_, e), = c.vigia.estados.items()
        self.assertTrue(e["maquina"]["incidente"]["instavel"])
        e["maquina"]["incidente"]["sem_abrir"] = c.zero + 25 * 60       # a 1.0.0 não mexe no que a 1.0.1 anotou, e o valor fica velho
        c.vigia.banco.gravar(banco.estado(id_, e))
        antes = len(c.enviados)
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        c.rodar(120)
        self.assertEqual(c.titulos[antes:], [])

    def test_queda_nova_depois_de_uma_hora_fora_nao_e_cai_e_volta(self):
        """Quem pediu para ser avisado só depois de uma hora: quando o aviso sai, a página já está fora sem parar há uma hora."""
        c = self.cenario(confirmar_por_minutos=60)
        c.paginas["Kiwi"] = lambda m: CAIU if m < 100 or 115 <= m < 600 else leitura()
        c.rodar(300)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi", "🔴 Fora do ar: Kiwi"])

    def test_erro_e_bloqueio_alternados_viram_um_aviso_so(self):
        c, barrada = self.cenario(), leitura("bloqueada", "http-403", status=403)
        c.paginas["Kiwi"] = lambda m: leitura() if m < 60 or m > 400 else CAIU if int((m - 60) / 3) % 2 == 0 else barrada
        c.rodar(440)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertRegex(c.enviados[1][3], r"\(5h4\d\)")

    def test_site_que_falha_em_duas_de_cada_tres_visitas_avisa(self):
        c = self.cenario()
        vez = iter(range(10**6))
        c.paginas["Kiwi"] = lambda m: CAIU if next(vez) % 3 else leitura()
        c.rodar(60)
        self.assertEqual(c.titulos, ["🔴 Cai e volta: Kiwi"])

    def test_sem_anuncio_tambem_avisa_mas_nao_fala_de_verba(self):
        c = self.cenario()
        s = c.vigia.config.sites[0]
        c.vigia.salvar_config(config.trocar_site(c.vigia.config, s.id, config.replace(s, anuncio="nao")))
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        self.assertEqual(len(c.enviados), 1)
        self.assertNotIn("R$", c.enviados[0][3])
        self.assertNotIn("anúncio", c.enviados[0][3])

    def test_diz_quando_so_quebra_para_quem_vem_do_anuncio(self):
        c = self.cenario()
        c.paginas["Kiwi"], c.so_para = CAIU, "clique"
        c.rodar(20)
        self.assertIn("Só acontece para quem chega pelo anúncio", c.enviados[0][3])

    def test_o_tempo_ate_avisar_e_o_que_a_pessoa_escolheu(self):
        for minutos, esperado in ((0, 5), (1, 6), (2, 7), (5, 10)):
            with self.subTest(confirmar=minutos):
                c = self.cenario(confirmar_por_minutos=minutos)
                c.so_para = "clique"
                c.paginas["Kiwi"] = lambda m: CAIU if m >= 4 else leitura()
                c.rodar(20)
                self.assertEqual(len(c.enviados), 1)
                self.assertAlmostEqual(c.enviados[0][0], esperado, delta=1)
                self.assertIn("Só acontece para quem chega pelo anúncio", c.enviados[0][3])

    def test_quarenta_paginas_da_mesma_hospedagem_cabem_em_poucas_mensagens(self):
        nomes = [f"Loja {i:02d}" for i in range(40)]
        c = self.cenario(nomes)
        for n in nomes:
            c.paginas[n] = entre(20, 60)
        c.rodar(120)
        self.assertLessEqual(len(c.enviados), 6)
        for tipo in ("🔴", "🟢"):
            juntos = "\n".join(t + "\n" + x for _, _, t, x in c.enviados if t.startswith(tipo))
            self.assertEqual({n for n in nomes if n in juntos}, set(nomes), tipo)

    def test_paginas_do_mesmo_servidor_caem_e_voltam_em_uma_mensagem_so(self):
        nomes = [f"Loja {i}" for i in range(10)]
        c = self.cenario(nomes)
        for n in nomes:
            c.paginas[n] = lambda m: CAIU if 20 <= m < 60 else leitura(ip="203.0.113.7")
        c.rodar(1)
        for i, s in enumerate(c.vigia.config.sites):    # cada página tem a sua hora de ser visitada, espalhada nos 5 minutos
            c.vigia.proxima[s.id] = c.relogio.agora + i * 30
        c.rodar(100)
        self.assertEqual(c.titulos, ["🔴 10 páginas com problema", "🟢 10 voltaram"])

    def test_queda_num_servidor_nao_apressa_as_paginas_dos_outros(self):
        c, visitas = self.cenario(["Kiwi", "Vizinha", "Longe"]), {"Kiwi": [], "Vizinha": [], "Longe": []}

        def pagina(nome, ip, cai=999):
            return lambda m: visitas[nome].append(m) or (CAIU if m >= cai else leitura(ip=ip))

        c.paginas = {"Kiwi": pagina("Kiwi", "203.0.113.7", cai=20), "Vizinha": pagina("Vizinha", "203.0.113.7"), "Longe": pagina("Longe", "203.0.113.8")}
        c.rodar(1)
        for s in c.vigia.config.sites[1:]:
            c.vigia.proxima[s.id] -= 150    # no meio do caminho entre uma visita e outra da Kiwi
        c.rodar(29)
        caiu = min(m for m in visitas["Kiwi"] if m >= 20)
        espera = {n: min(m for m in visitas[n] if m >= caiu) - caiu for n in ("Vizinha", "Longe")}
        self.assertLess(espera["Vizinha"], 0.5)
        self.assertGreater(espera["Longe"], 2)

    def test_lembrete_e_opcional(self):
        c = self.cenario(lembrar_a_cada_horas=1)
        c.paginas["Kiwi"] = CAIU
        c.rodar(200)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"] + ["🔴 Ainda fora do ar: Kiwi"] * 3)

    def test_lembrete_de_pagina_que_cai_e_volta_diz_isso(self):
        c = self.cenario(lembrar_a_cada_horas=1)
        c.paginas["Kiwi"] = lambda m: CAIU if m % 30 < 20 else leitura()
        c.rodar(300)
        self.assertEqual(set(c.titulos[2:]), {"🔴 Cai e volta: Kiwi", "🔴 Ainda cai e volta: Kiwi"})
        self.assertNotIn("Só aviso de novo", "".join(texto for *_, texto in c.enviados))

    def test_quem_responde_no_painel_antes_do_aviso_nao_recebe_o_aviso(self):
        c = self.cenario(confirmar_por_minutos=0)
        c.paginas["Kiwi"] = CAIU
        c.rodar(0.2)
        self.assertEqual(c.vigia.situacao()["sites"][0]["estado"], "fora")
        self.assertEqual(c.enviados, [], "o aviso ainda espera os vizinhos para sair junto")
        c.vigia.e_assim_mesmo(c.vigia.config.sites[0].id)
        c.paginas["Kiwi"] = leitura()       # o que a visita passa a dizer de um problema aceito
        c.rodar(30)
        self.assertEqual(c.enviados, [])

    def test_pedido_de_conferir_no_meio_de_uma_visita_nao_se_perde(self):
        c, visitas = self.cenario(), []

        def pagina(minuto):
            visitas.append(minuto)
            if len(visitas) == 1:
                c.vigia.conferir_agora(c.vigia.config.sites[0].id)
            return leitura()
        c.paginas["Kiwi"] = pagina
        c.rodar(1)
        self.assertEqual(len(visitas), 2)

    def test_pausar_a_pagina_encerra_sem_avisar(self):
        c = self.cenario()
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        s = c.vigia.config.sites[0]
        c.vigia.salvar_config(config.trocar_site(c.vigia.config, s.id, config.replace(s, ligado=False)))
        c.paginas["Kiwi"] = leitura()
        c.rodar(60)
        self.assertEqual(len(c.enviados), 1)


class ProblemaDaqui(ComCenario):
    def test_internet_daqui_fora_nao_acusa_os_sites(self):
        c = self.cenario(["Kiwi", "Padaria"])
        fora = leitura("fora", "conexao", status=0)
        for n in ("Kiwi", "Padaria"):
            c.paginas[n] = entre(20, 80, fora)
        c.rodar(20)
        c.internet = False
        c.rodar(60)
        self.assertTrue(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.internet = True
        c.rodar(60)
        self.assertEqual(c.enviados, [])
        self.assertFalse(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        pausas = c.vigia.banco.ler("SELECT inicio, fim, motivo FROM pausas")
        self.assertEqual([p[2] for p in pausas], ["internet"])

    def test_internet_que_volta_junto_com_o_vigia_nao_vira_pagina_fora(self):
        c, fora = self.cenario(), leitura("fora", "conexao", status=0)
        c.paginas["Kiwi"] = lambda m: fora if m < 10 or m >= 25 else leitura()
        c.rodar(40)
        antes = list(c.titulos)
        c.internet = False
        c.rodar(88)
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        c.internet = True
        c.rodar(30)
        self.assertEqual(c.titulos, antes, "ninguém olhou a página por 88 minutos: não dá para dizer que ela caiu de vez")
        (inicio, fim, motivo), = c.vigia.banco.ler("SELECT inicio, fim, motivo FROM pausas")
        self.assertEqual(motivo, "internet")
        self.assertAlmostEqual((fim - inicio) / 60, 88, delta=3)

    def test_sem_internet_e_depois_desligado_as_paradas_nao_se_somam(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(10, 10**6, leitura("fora", "conexao", status=0))
        c.rodar(10)
        c.internet = False
        c.rodar(30)
        c = c.reiniciar(parado=300)
        self.addCleanup(c.fechar)
        c.internet = True
        c.rodar(10)
        (a, b), (d, e) = c.vigia.banco.ler("SELECT inicio, fim FROM pausas ORDER BY inicio")
        self.assertTrue(a < b <= d < e)
        self.assertAlmostEqual((e - a) / 60, 330, delta=5)

    def test_sem_nenhuma_pagina_ligada_o_painel_nao_fala_da_internet(self):
        c = self.cenario()
        c.paginas["Kiwi"] = leitura("fora", "conexao", status=0)
        c.internet = False
        c.rodar(10)
        self.assertTrue(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.vigia.salvar_config(config.replace(c.vigia.config, sites=(config.replace(c.vigia.config.sites[0], ligado=False),)))
        self.assertFalse(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]), "sem visitas, ninguém descobriria que ela voltou")

    def test_internet_que_cai_logo_depois_de_outra_pagina_abrir_nao_acusa_ninguem(self):
        c = self.cenario(["Kiwi", "Manga"], confirmar_por_minutos=1)
        for n in ("Kiwi", "Manga"):
            c.paginas[n] = lambda m: leitura() if c.internet else SEM_REDE
        c.rodar(20)
        kiwi, manga = (s.id for s in c.vigia.config.sites)
        c.vigia.proxima.update({kiwi: c.relogio.agora, manga: c.relogio.agora + 20})
        c.rodar(0.2, passo=2)
        c.internet = False
        c.rodar(6, passo=2)
        self.assertEqual(c.titulos, [])

    def test_relogio_que_volta_com_a_internet_fora_nao_acusa_ninguem(self):
        """A visita boa de antes do acerto ficou "no futuro": ela não prova que a internet está de pé agora."""
        c = self.cenario(["Kiwi", "Manga"])
        for n in ("Kiwi", "Manga"):
            c.paginas[n] = lambda m: leitura() if c.internet else SEM_REDE
        c.rodar(20)
        c.relogio.agora -= 3 * 3600
        c.internet = False
        c.rodar(60)
        self.assertEqual(c.titulos, [])

    def test_rede_que_barra_a_conferencia_da_internet_nao_cala_o_vigia(self):
        """Firewall de empresa pode barrar os três endereços de conferência. O erro que chega com o certificado do site é do site."""
        c = self.cenario()
        certificado = rede.Certificado(c.zero - 30 * DIA, c.zero + 300 * DIA)
        c.internet = False
        c.paginas["Kiwi"] = entre(60, 300, leitura("fora", "http-500", status=500, certificado=certificado))
        c.rodar(360)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertFalse(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]))

    def test_tela_de_entrada_do_wifi_nao_vira_pagina_quebrada(self):
        """No hotel, quem responde no lugar do site http é a tela de entrada, que manda para um endereço com certificado."""
        c = self.cenario()
        certificado = rede.Certificado(c.zero - 30 * DIA, c.zero + 300 * DIA)
        c.vigia.salvar_config(config.replace(c.vigia.config, sites=(config.replace(c.vigia.config.sites[0], endereco="http://kiwi.example/lp"),)))
        c.rodar(20)
        c.internet = False
        c.paginas["Kiwi"] = leitura("quebrada", "nao-encontrada", certificado=certificado, host="entrada.example")
        c.rodar(60)
        self.assertEqual(c.titulos, [])
        c.internet = True
        c.rodar(15)
        self.assertEqual(c.titulos, ["🔴 Página quebrada: Kiwi"])

    def test_wifi_que_demora_a_voltar_depois_do_sono_e_a_mesma_parada(self):
        c = self.cenario(relogio=RelogioQueAnda())
        c.paginas["Kiwi"] = lambda m: SEM_REDE if not c.internet else CAIU if 5 <= m < 60 else leitura()
        c.rodar(40)
        dormiu = c.relogio.agora
        c.relogio.agora += 10 * 3600
        c.internet = False
        c.rodar(0.5, passo=5)
        c.internet = True
        c.rodar(10)
        parado = re.search(r"ficou parado de (\d\d):(\d\d) a (\d\d):(\d\d)", c.enviados[-1][3])
        h1, m1, h2, m2 = map(int, parado.groups())
        self.assertAlmostEqual((h2 * 60 + m2 - h1 * 60 - m1) % 1440, 600, delta=2)
        self.assertIn(frases.quando(dormiu - 20, c.relogio.agora)[:4], parado[0])

    def test_parada_no_meio_da_queda_nao_poe_a_volta_em_duvida(self):
        """O vigia viu a página fora por horas depois de acordar. A volta foi vista, e a hora dela é certa."""
        c = self.cenario()
        c.paginas["Kiwi"] = entre(10, 480)
        c.rodar(60)
        c.relogio.agora += 1800
        c.rodar(420)
        self.assertNotIn("ficou parado", c.enviados[-1][3])
        self.assertIn("Verba estimada", c.enviados[-1][3])

    def test_queda_que_virou_bloqueio_e_o_computador_dormiu(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: leitura() if m < 60 or m > 300 else CAIU if m < 100 else leitura("bloqueada", "http-403", status=403)
        c.rodar(150)
        c.relogio.agora += 8 * 3600
        c.rodar(20)
        self.assertEqual(c.titulos[-1], "🟢 Voltou: Kiwi")
        self.assertIn("O vigia ficou parado", c.enviados[-1][3])

    def test_falta_de_internet_que_ficou_anotada_por_engano(self):
        """O disco encheu bem na hora de apagar a anotação, ou a pessoa passou um tempo com a versão 1.0.0."""
        c = self.cenario()
        c.paginas["Kiwi"] = entre(100, 160)
        c.rodar(600)
        antes = c.vigia.situacao()["resumo"]
        c.vigia.banco.gravar(banco.guardar("sem_internet_desde", c.zero + 60))
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        self.assertFalse(any("sem internet" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.rodar(30)
        agora = c.vigia.situacao()["resumo"]
        self.assertEqual((agora["quedas_no_mes"], agora["fora_no_mes"]), (antes["quedas_no_mes"], antes["fora_no_mes"]))
        self.assertEqual(c.vigia.banco.ler("SELECT * FROM pausas WHERE fim < inicio OR fim - inicio > 600"), [])

    def test_visita_que_comecou_antes_de_a_internet_cair_nao_grava_parada_negativa(self):
        c = self.cenario()
        c.rodar(20)
        c.vigia.sem_internet_desde = c.relogio.agora
        c.vigia._registrar(c.vigia.config.sites[0], leitura(), c.relogio.agora - 10, None)
        self.assertEqual(c.vigia.banco.ler("SELECT fim - inicio FROM pausas"), [(0.0,)])

    def test_visita_que_atravessa_o_sono_do_computador_nao_vale(self):
        """Ele dorme no meio da visita e acorda oito horas depois, com a rede ainda voltando: a falha não é de antes nem de agora."""
        for instavel in (False, True):
            for ronda_primeiro in (False, True):    # ao acordar, a ronda nota a parada antes ou depois de a visita terminar
                with self.subTest(instavel=instavel, ronda_primeiro=ronda_primeiro):
                    c, dormiu = self.cenario(), []

                    def pagina(m):
                        if m >= 50 and not dormiu:
                            c.relogio.agora += 8 * 3600
                            dormiu.append(c.minuto)
                            if ronda_primeiro:
                                c.vigia.passo()
                            return CAIU
                        return CAIU if dormiu and m < dormiu[0] + 3 or instavel and not dormiu and (m < 10 or 25 <= m < 45) else leitura()
                    c.paginas["Kiwi"] = pagina
                    c.rodar(50 + 8 * 60 + 60)
                    self.assertTrue(dormiu)
                    self.assertEqual([t for m, _, t, _ in c.enviados if m > 50 and "🔴" in t], [])
                    self.assertEqual(c.vigia.situacao()["sites"][0]["estado"], "ok")

    def test_relogio_acertado_logo_depois_do_sono_nao_cega_o_vigia(self):
        c = self.cenario()
        c.rodar(10)
        c.relogio.agora += 3600
        c.rodar(2)
        c.relogio.agora -= 3 * 3600
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"])

    def test_queda_de_verdade_enquanto_outro_site_abre(self):
        c = self.cenario(["Kiwi", "Padaria"])
        c.paginas["Kiwi"] = leitura("fora", "tempo", status=0)
        c.rodar(20)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"])

    def test_relogio_errado_nao_vira_certificado_vencido(self):
        c = self.cenario()
        c.vigia._internet = lambda: (True, -400 * DIA)
        c.paginas["Kiwi"] = leitura("fora", "certificado-futuro", status=0)
        c.rodar(60)
        self.assertEqual(c.enviados, [])
        self.assertTrue(any("relógio" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.vigia._internet = lambda: (True, 0.0)
        c.paginas["Kiwi"] = leitura(certificado=rede.Certificado(0, c.relogio.agora + 90 * DIA))
        c.rodar(10)
        self.assertEqual(c.vigia.situacao()["problemas"], [])

    def test_computador_desligado_no_meio_da_queda(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(10, 100)
        c.rodar(30)
        c = c.reiniciar(parado=300)
        self.addCleanup(c.fechar)
        c.rodar(30)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertIn("O vigia ficou parado", c.enviados[1][3])
        self.assertNotIn("Verba estimada", c.enviados[1][3])

    def test_avisa_que_ficou_parado_quando_a_pessoa_pede(self):
        c = self.cenario(avisar_se_ficou_parado=True)
        c.rodar(30)
        c = c.reiniciar(parado=120)
        self.addCleanup(c.fechar)
        c.rodar(5)
        self.assertEqual(c.titulos, ["🟡 O vigia ficou parado"])


    def test_relogio_atrasado_nao_deixa_o_vigia_mudo(self):
        def recusa():
            raise avisos.ErroDeEnvio("sem conexão")
        for momento in ("na suspeita", "com o aviso por sair", "com o aviso na fila", "depois de avisar", "com o vigia desligado"):
            with self.subTest(momento):
                c = self.cenario()
                c.rodar(10)
                c.paginas["Kiwi"] = CAIU
                c.recusar = recusa if momento == "com o aviso na fila" else None
                c.rodar({"na suspeita": 3, "com o aviso por sair": 0}.get(momento, 12))
                while momento == "com o aviso por sair" and not c.vigia.eventos:
                    c.rodar(1 / 6)
                c.recusar = None
                if momento == "com o vigia desligado":
                    c = c.reiniciar(parado=-180)
                    self.addCleanup(c.fechar)
                else:
                    c.relogio.agora -= 3 * 3600
                c.zero -= 3 * 3600
                c.rodar(15)
                self.assertGreaterEqual(c.vigia.situacao()["resumo"]["verba_no_mes"], 0)
                c.paginas["Kiwi"] = leitura()
                c.rodar(15)
                self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
                self.assertLess(c.enviados[0][0], 25)
                self.assertNotIn("R$ -", c.enviados[1][3])

    def test_sinal_de_vida_para_quando_as_visitas_param(self):
        fora = Falso({"*": "ok"})
        self.addCleanup(fora.fechar)
        c = self.cenario(sinal_de_vida=f"{fora.url}/vivo", conferir_a_cada_minutos=30)
        c.rodar(60)
        self.assertEqual(len(fora.pedidos), 12)     # de 5 em 5 minutos, por mais raras que sejam as visitas
        self.assertEqual(c.vigia.situacao()["sinal"]["erro"], "")
        c.relogio.agora -= 3600                     # relógio do computador atrasado em uma hora
        c.rodar(10)
        self.assertEqual(len(fora.pedidos), 14)
        fora.rotas["*"] = (404, "")
        c.rodar(5)
        self.assertIn("404", c.vigia.situacao()["sinal"]["erro"])
        c.vigia.proxima = dict.fromkeys(c.vigia.proxima, float("inf"))
        c.rodar(70)
        antes = len(fora.pedidos)
        c.rodar(30)
        self.assertEqual(len(fora.pedidos), antes)

    def test_sinal_de_vida_volta_mesmo_sem_nenhuma_pagina_ligada(self):
        """Sem internet, a pessoa desliga todas as páginas. Quando a internet volta, não há visita que descubra isso."""
        c, sinais = self.cenario(sinal_de_vida="http://127.0.0.1:9/vivo"), []
        c.vigia._mandar_sinal = lambda endereco: sinais.append(endereco)
        c.paginas["Kiwi"] = lambda m: leitura() if c.internet else SEM_REDE
        c.rodar(20)
        c.internet = False
        c.rodar(20)
        antes = len(sinais)
        c.rodar(20)
        self.assertEqual(len(sinais), antes, "sem internet e com página ligada, o sinal espera")
        c.vigia.salvar_config(config.replace(c.vigia.config, sites=(config.replace(c.vigia.config.sites[0], ligado=False),)))
        c.internet = True
        c.rodar(60)
        self.assertGreaterEqual(len(sinais) - antes, 11)


class Entrega(ComCenario):
    def test_envio_que_falha_e_tentado_de_novo_e_na_ordem(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(10, 40)

        def recusa():
            raise avisos.ErroDeEnvio("sem conexão")
        c.recusar = recusa
        c.rodar(180)
        self.assertEqual(c.enviados, [])
        self.assertTrue(any("não está saindo" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.recusar = None
        c.rodar(70)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])
        self.assertTrue(c.enviados[0][3].startswith("Aviso atrasado: era para ter chegado "))
        self.assertEqual(c.vigia.situacao()["problemas"], [])

    def test_aviso_na_fila_sobrevive_a_um_reinicio(self):
        c = self.cenario()
        c.paginas["Kiwi"] = CAIU

        def recusa():
            raise avisos.ErroDeEnvio("sem conexão")
        c.recusar = recusa
        c.rodar(20)
        c.recusar = None
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        c.rodar(20)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"])

    def test_queda_avisada_nao_repete_depois_de_reiniciar(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(5, 60)
        c.rodar(30)
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        c.rodar(60)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])

    def test_um_canal_quebrado_nao_segura_o_outro(self):
        c = self.cenario(canais=("Quebrado", "Bom"))
        c.paginas["Kiwi"] = CAIU
        original = c.vigia._enviar

        def enviar(canal, *a):
            if canal.nome == "Quebrado":
                raise avisos.ErroDeEnvio("chave errada", definitivo=True)
            original(canal, *a)
        c.vigia._enviar = enviar
        c.rodar(20)
        self.assertEqual([x[1] for x in c.enviados], ["Bom"])

    def test_trocar_o_nome_do_aviso_nao_perde_a_fila(self):
        c = self.cenario()
        c.paginas["Kiwi"] = CAIU

        def recusa():
            raise avisos.ErroDeEnvio("chave errada", definitivo=True)
        c.recusar = recusa
        c.rodar(15)
        c.recusar = None
        velho = c.vigia.config.canais[0]
        c.vigia.salvar_canal(velho.nome, config.Canal("Outro nome", velho.tipo, velho.dados))
        c.rodar(1)
        self.assertEqual([x[1] for x in c.enviados], ["Outro nome"])

    def test_mensagem_que_o_canal_recusa_nao_entope_a_fila(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(10, 40)

        def recusa():
            if c.minuto < 35:
                raise avisos.ErroDeEnvio("texto recusado", descartar=True)
        c.recusar = recusa
        c.rodar(120)
        self.assertEqual(c.titulos, ["🟢 Voltou: Kiwi"])

    def test_pagina_com_canal_proprio(self):
        c = self.cenario(["Kiwi", "Padaria"], canais=("A", "B"))
        s = c.vigia.config.sites[0]
        c.vigia.salvar_config(config.trocar_site(c.vigia.config, s.id, config.replace(s, avisos=("B",))))
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        self.assertEqual([x[1] for x in c.enviados], ["B"])


class Memoria(ComCenario):
    def test_disco_cheio_nao_repete_o_aviso(self):
        c = self.cenario()

        class SemEspaco:
            def __init__(self, con): self.con = con
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def close(self): self.con.close()

            def execute(self, sql, dados=()):
                if sql.startswith("SELECT"):
                    return self.con.execute(sql, dados)
                raise sqlite3.OperationalError("database or disk is full")
        c.rodar(10)
        c.vigia.banco._con = SemEspaco(c.vigia.banco._con)
        c.paginas["Kiwi"] = entre(15, 90)
        c.rodar(80)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"])
        self.assertTrue(any("disco está cheio" in p["texto"] for p in c.vigia.situacao()["problemas"]))
        c.rodar(60)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "🟢 Voltou: Kiwi"])

    def test_historico_estragado_e_guardado_e_avisado(self):
        c = self.cenario()
        c.rodar(10)
        c.vigia.banco.fechar()
        (c.pasta / "vigia.db").write_bytes(b"isto nao e um banco" * 300)
        novo = Cenario(pasta=c.pasta, relogio=c.relogio)
        self.addCleanup(novo.fechar)
        novo.rodar(5)
        self.assertEqual(novo.titulos, ["🟡 O histórico do vigia estragou"])
        self.assertEqual(len(list(c.pasta.glob("vigia.db.estragado-*"))), 1)

    def test_configuracao_com_erro_nao_para_o_vigia(self):
        c = self.cenario()
        c.rodar(10)
        bom = (c.pasta / "config.toml").read_text(encoding="utf-8")
        (c.pasta / "config.toml").write_text(bom.replace('nome = "Kiwi"', 'nome = "Kiwi'), encoding="utf-8")
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi"])
        self.assertIn("erro de escrita", c.vigia.situacao()["problemas"][0]["texto"])
        with self.assertRaises(config.ErroDeConfig):
            c.vigia.salvar_config(c.vigia.config)
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        self.assertEqual([s.nome for s in c.vigia.config.sites], ["Kiwi"])

    def test_configuracao_apagada_nao_zera_a_lista(self):
        c = self.cenario()
        c.rodar(10)
        (c.pasta / "config.toml").unlink()
        c.rodar(1)
        self.assertEqual(len(c.vigia.config.sites), 1)
        self.assertIn("sumiu", c.vigia.situacao()["problemas"][0]["texto"])
        c.vigia.salvar_config(c.vigia.config)
        self.assertTrue((c.pasta / "config.toml").exists())
        self.assertEqual(c.vigia.situacao()["problemas"], [])

    def test_configuracao_vazia_nao_zera_a_lista(self):
        """É o que sobra de uma gravação interrompida pelo disco cheio."""
        c = self.cenario()
        c.rodar(10)
        (c.pasta / "config.toml").write_bytes(b"\r\n")
        c.rodar(1)
        self.assertEqual(len(c.vigia.config.sites), 1)
        self.assertIn("vazio", c.vigia.situacao()["problemas"][0]["texto"])
        c = c.reiniciar()
        self.addCleanup(c.fechar)
        self.assertEqual(len(c.vigia.config.sites), 1)

    def test_pagina_cortada_do_arquivo_por_engano_volta_com_o_historico(self):
        c = self.cenario(nomes=("Kiwi", "Padaria"))
        c.paginas["Padaria"] = lambda m: CAIU if 20 <= m < 40 or m >= 58 else leitura()
        c.rodar(60)
        inteiro = (c.pasta / "config.toml").read_text(encoding="utf-8")
        padaria = c.vigia.config.sites[1].id
        (c.pasta / "config.toml").write_text(inteiro[:inteiro.rindex("[[site]]")], encoding="utf-8")
        c.rodar(10)
        self.assertEqual([s["nome"] for s in c.vigia.situacao()["sites"]], ["Kiwi"])
        self.assertEqual(c.vigia.situacao()["incidentes"], [])
        self.assertEqual(c.vigia.situacao()["resumo"]["quedas_no_mes"], 0)
        c.paginas["Padaria"] = leitura()
        (c.pasta / "config.toml").write_text(inteiro, encoding="utf-8")
        c.rodar(10)
        s = c.vigia.situacao()
        self.assertEqual([i["nome"] for i in s["incidentes"]], ["Padaria"])
        self.assertIn("queda", s["sites"][1]["horas"])
        self.assertGreater(len(c.vigia.detalhes(padaria)["leituras"]), 5)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Padaria", "🟢 Voltou: Padaria"])

    def test_apagar_pelo_painel_apaga_o_historico(self):
        c = self.cenario(nomes=("Kiwi", "Padaria"))
        c.paginas["Padaria"] = lambda m: CAIU if m < 20 else leitura()
        c.rodar(40)
        padaria = c.vigia.config.sites[1].id
        c.vigia.apagar_site(padaria)
        for tabela in ("leituras", "incidentes", "estados"):
            self.assertEqual(c.vigia.banco.ler(f"SELECT COUNT(*) FROM {tabela} WHERE site = ?", (padaria,)), [(0,)], tabela)
        self.assertGreater(c.vigia.banco.ler("SELECT COUNT(*) FROM leituras")[0][0], 5)

    def test_mudanca_no_arquivo_vale_sem_reiniciar(self):
        c = self.cenario()
        c.rodar(10)
        t = (c.pasta / "config.toml").read_text(encoding="utf-8")
        (c.pasta / "config.toml").write_text(t + '\n[[site]]\nnome = "Padaria"\nendereco = "https://padaria.example/"\n', encoding="utf-8")
        c.rodar(2)
        self.assertEqual([s.nome for s in c.vigia.config.sites], ["Kiwi", "Padaria"])


class AvisosMenores(ComCenario):
    def test_bloqueio_vira_um_aviso_so_e_nunca_queda(self):
        c = self.cenario()
        c.paginas["Kiwi"] = leitura("bloqueada", "robo", status=403)
        c.rodar(300)
        self.assertEqual(c.titulos, ["⚪ Não consigo conferir: Kiwi"])
        self.assertEqual(c.vigia.situacao()["resumo"]["fora"], 0)

    def test_leitura_barrada_ainda_sem_confirmacao_nao_aparece_como_no_ar(self):
        c = self.cenario()
        c.paginas["Kiwi"] = leitura("bloqueada", "http-403", status=403)
        c.rodar(2)
        self.assertEqual(c.vigia.situacao()["sites"][0]["estado"], "conferindo")

    def test_lentidao_avisa_uma_vez_por_dia(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: leitura("lenta", "lenta") if m % 120 < 60 else leitura()
        c.rodar(20 * 60, passo=30)
        self.assertEqual(c.titulos, ["🟡 Página lenta: Kiwi"])

    def test_queda_que_vira_bloqueio_ainda_avisa_a_volta(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if m < 20 else leitura("bloqueada", "robo", status=403) if m < 90 else leitura()
        c.rodar(150)
        self.assertEqual(c.titulos, ["🔴 Fora do ar: Kiwi", "⚪ Não consigo conferir: Kiwi", "🟢 Voltou: Kiwi"])

    def test_e_assim_mesmo(self):
        c = self.cenario()
        c.paginas["Kiwi"] = leitura("quebrada", "manutencao")
        c.rodar(20)
        self.assertEqual(c.titulos, ["🔴 Página quebrada: Kiwi"])
        id_ = c.vigia.config.sites[0].id
        c.vigia.e_assim_mesmo(id_)
        self.assertEqual(c.vigia.estados[id_]["ref"]["aceitas"], ["manutencao"])
        self.assertEqual(c.vigia.situacao()["sites"][0]["estado"], "ok")


class Validades(ComCenario):
    def test_certificado_avisa_em_cada_degrau_e_para_quando_renova(self):
        c = self.cenario(conferir_a_cada_minutos=60)
        fim = c.relogio.agora + 16 * DIA
        c.paginas["Kiwi"] = lambda m: leitura(certificado=rede.Certificado(fim - 90 * DIA, fim if m < 14 * 1440 else fim + 90 * DIA))
        c.rodar(20 * 1440, passo=170)
        self.assertEqual(c.titulos, ["🟡 Certificado vencendo: kiwi.example"] * 3)
        self.assertEqual([re.search(r"vence (.+?) \(", x[3]).group(1) for x in c.enviados], ["em 13 dias", "em 6 dias", "em 2 dias"])

    def test_dominio_vencido_nao_diz_menos_um_dia(self):
        c = self.cenario()
        c.vigia.salvar_config(config.replace(c.vigia.config, vigiar_dominio=True, sites=(config.Site("Padaria", "https://padaria-do-bairro.com.br/"),)))
        c.dominio = {"vence": c.relogio.agora - 0.5 * DIA, "erro": ""}
        c.rodar(5)
        self.assertEqual(c.titulos, ["🔴 Domínio vencido: padaria-do-bairro.com.br"])
        self.assertIn("venceu há 1 dia", c.enviados[0][3])
        self.assertNotIn("-1", c.enviados[0][3])

    def test_consulta_que_falha_aparece_no_painel(self):
        c = self.cenario()
        c.vigia.salvar_config(config.replace(c.vigia.config, vigiar_dominio=True, sites=(config.Site("Padaria", "https://padaria-do-bairro.com.br/"),)))
        c.dominio = {"vence": None, "erro": "Não consegui falar com o registro do domínio.", "tentar": True}
        c.rodar(5)
        self.assertIn("registro", c.vigia.situacao()["sites"][0]["validades"]["dominio"]["erro"])


class Retrato(ComCenario):
    def test_verba_em_risco_soma_so_o_que_esta_fora(self):
        c = self.cenario(["Kiwi", "Padaria", "Ana"])
        c.paginas["Kiwi"] = CAIU
        c.rodar(20)
        r = c.vigia.situacao()["resumo"]
        self.assertEqual((r["fora"], r["ok"], r["verba_em_risco"], r["verba_total"]), (1, 2, 100, 300))

    def test_disponibilidade_nao_conta_o_tempo_com_o_vigia_parado(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(60, 120)
        c.rodar(240)
        c = c.reiniciar(parado=6000)
        self.addCleanup(c.fechar)
        c.rodar(10)
        s = c.vigia.situacao()["sites"][0]
        self.assertAlmostEqual(s["disponibilidade"], 1 - 60 / 250, delta=0.03)

    def test_conta_do_mes_so_soma_o_tempo_vigiado(self):
        c = self.cenario()
        c.paginas["Kiwi"] = entre(60, 690)
        c.rodar(90)
        c = c.reiniciar(parado=600)
        self.addCleanup(c.fechar)
        c.rodar(30)
        r = c.vigia.situacao()["resumo"]
        self.assertAlmostEqual(r["fora_no_mes"] / 60, 30, delta=6)
        self.assertAlmostEqual(r["verba_no_mes"], 100 * 30 / 1440, delta=0.5)
        dias = c.vigia.detalhes(c.vigia.config.sites[0].id)["dias"]
        self.assertAlmostEqual(sum(d["fora"] for d in dias), 30, delta=6)
        c.paginas["Kiwi"] = leitura()
        c.rodar(30)
        queda = c.vigia.situacao()["incidentes"][0]
        self.assertAlmostEqual(queda["parado"] / 60, 600, delta=3, msg="a linha da queda explica por que ela durou mais que o total do mês")
        self.assertAlmostEqual((queda["fim"] - queda["inicio"] - queda["parado"]) / 60, c.vigia.situacao()["resumo"]["fora_no_mes"] / 60, delta=1)

    def test_a_internet_que_falta_agora_nao_aumenta_a_conta_da_queda(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: SEM_REDE if not c.internet else CAIU if m >= 60 else leitura()
        c.rodar(120)
        antes = c.vigia.situacao()["resumo"]["fora_no_mes"]
        c.internet = False
        c.rodar(600)
        self.assertAlmostEqual(c.vigia.situacao()["resumo"]["fora_no_mes"], antes, delta=600)
        self.assertGreater(antes, 3000)

    def test_a_queda_que_cai_e_volta_nao_soma_de_novo_a_queda_anterior(self):
        c = self.cenario()
        c.paginas["Kiwi"] = lambda m: CAIU if 60 <= m < 68 or 78 <= m < 82.8 or 90 <= m < 94.8 else leitura()
        c.rodar(200)
        quedas = c.vigia.banco.ler("SELECT inicio, fim FROM incidentes ORDER BY inicio")
        self.assertEqual(len(quedas), 2)
        self.assertLessEqual(quedas[0][1], quedas[1][0])

    def test_testar_agora_usa_o_que_o_vigia_ja_sabe_da_pagina(self):
        c, vistos = self.cenario(), []
        c.rodar(20)
        c.vigia._checar = lambda site, ref, *a: vistos.append(ref) or leitura()
        s = c.vigia.config.sites[0]
        for site in (s, config.Site("Nova", "https://nova.example/")):
            c.vigia.experimentar(site)
        self.assertEqual(vistos, [c.vigia.estados[s.id]["ref"], {}])
        self.assertTrue(vistos[0])

    def test_segredo_nao_sai_no_retrato(self):
        c = self.cenario()
        c.vigia.salvar_canal("", config.Canal("Tele", "telegram", {"robo": "segredo-muito-longo-1234", "conversa": "77"}))
        texto = repr(c.vigia.situacao())
        self.assertNotIn("segredo-muito-longo", texto)
        self.assertIn("1234", texto)


if __name__ == "__main__":
    unittest.main()
