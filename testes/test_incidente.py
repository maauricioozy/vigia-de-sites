import unittest

from vigia.incidente import Regras, avancar, esquecer_suspeitas, novo


def rodar(sequencia, passo=60, regras=Regras()):
    """Devolve [(minuto, evento, minuto em que começou, minuto em que acabou, instável)]."""
    e, saida, ts = novo(), [], 0
    for grupo in sequencia:
        e, eventos = avancar(e, grupo, "x", ts, regras)
        saida += [(ts // 60, nome, d["inicio"] // 60, d["fim"] // 60 if "fim" in d else None, d["instavel"]) for nome, d in eventos]
        ts += passo
    return saida


Q, O, B, L = "queda", "ok", "bloqueio", "lentidao"


class RegraDeIncidente(unittest.TestCase):
    def test_queda_e_volta_sao_dois_acontecimentos(self):
        self.assertEqual(rodar([O] + [Q] * 10 + [O] * 5), [(6, "abriu", 1, None, False), (12, "fechou", 1, 11, False)])

    def test_piscada_nao_abre_incidente(self):
        self.assertEqual(rodar([O, Q, Q, O, Q, O, O, Q, O]), [])

    def test_tres_falhas_seguidas_em_menos_tempo_que_o_combinado_ainda_esperam(self):
        self.assertEqual(rodar([Q, Q, Q, Q, O]), [])
        self.assertEqual(rodar([Q, Q, Q], regras=Regras(confirmar=0)), [(2, "abriu", 0, None, False)])

    def test_quem_pede_aviso_na_primeira_falha_e_atendido(self):
        ja = Regras(confirmar=0, visitas=1)
        self.assertEqual(rodar([O, Q], regras=ja), [(1, "abriu", 1, None, False)])
        self.assertEqual(rodar([L, L, O, B, B], regras=ja), [], "a pressa vale para queda, não para lentidão nem bloqueio")

    def test_pagina_que_cai_e_volta_sem_parar_abre_um_incidente_so(self):
        eventos = rodar([Q, Q, O] * 40)
        self.assertEqual([e[1] for e in eventos], ["abriu"])
        self.assertTrue(eventos[0][4])

    def test_instavel_so_fecha_depois_de_trinta_minutos_sem_falhar(self):
        eventos = rodar([Q, Q, O] * 10 + [O] * 40)
        self.assertEqual([e[1] for e in eventos], ["abriu", "fechou"])
        self.assertGreaterEqual(eventos[1][0] - eventos[1][3], 30)

    def test_nova_queda_logo_depois_da_volta_ja_nasce_instavel(self):
        eventos = rodar(([Q] * 40 + [O] * 20) * 5)
        self.assertEqual([(e[1], e[4]) for e in eventos], [("abriu", False), ("fechou", False), ("abriu", True)])

    def test_instavel_que_cai_de_vez_e_noticia_nova(self):
        eventos = rodar([Q] * 8 + [O] * 5 + [Q] * 300 + [O] * 40)
        self.assertEqual([(e[0], e[1]) for e in eventos], [(5, "abriu"), (9, "fechou"), (18, "abriu"), (73, "caiu_de_vez"), (343, "fechou")])

    def test_cair_de_vez_e_dito_uma_vez_so_por_incidente(self):
        eventos = rodar([Q] * 8 + [O] * 5 + ([Q] * 70 + [O] * 20) * 6)
        self.assertEqual([e[1] for e in eventos], ["abriu", "fechou", "abriu", "caiu_de_vez"])

    def test_voltar_lenta_e_cair_de_novo_continua_no_mesmo_incidente(self):
        instavel = [Q] * 8 + [O] * 5 + [Q] * 10
        self.assertEqual([e[1] for e in rodar(instavel + ([L] * 4 + [Q] * 10) * 4 + [O] * 40)], ["abriu", "fechou", "abriu", "fechou"])
        eventos = rodar(instavel + [L] * 40)
        self.assertEqual([e[:2] for e in eventos], [(5, "abriu"), (9, "fechou"), (18, "abriu"), (53, "fechou"), (53, "abriu")])

    def test_quem_caiu_de_vez_duas_vezes_fica_anotado_e_so_avisa_a_primeira(self):
        e, nomes, ts = novo(), [], 0
        for grupo in [Q] * 8 + [O] * 5 + [Q] * 70 + [O] * 5 + [Q] * 70:
            e, eventos = avancar(e, grupo, "x", ts, Regras())
            nomes += [n for n, _ in eventos]
            ts += 60
        self.assertEqual(nomes.count("caiu_de_vez"), 1)
        self.assertTrue(e["incidente"]["de_vez"])
        antes = e["incidente"]["sem_abrir"]
        self.assertEqual(esquecer_suspeitas(e)["incidente"]["sem_abrir"], antes, "depois de dormir, o painel mostra a mesma hora do aviso")

    def test_uma_visita_boa_recomeca_a_conta_de_cair_de_vez(self):
        self.assertNotIn("caiu_de_vez", [e[1] for e in rodar([Q] * 8 + [O] * 5 + ([Q] * 59 + [O]) * 6)])

    def test_tempo_sem_visitar_nao_conta_como_pagina_fora(self):
        e, ts = novo(), 0
        for grupo in [Q] * 8 + [O] * 5 + [Q] * 30:
            e, _ = avancar(e, grupo, "x", ts, Regras())
            ts += 60
        self.assertTrue(e["incidente"]["instavel"])
        e, eventos = avancar(esquecer_suspeitas(e), Q, "x", ts + 5 * 3600, Regras())
        self.assertEqual(eventos, [])

    def test_uma_leitura_boa_no_meio_da_queda_nao_fecha(self):
        self.assertEqual([e[1] for e in rodar([Q] * 10 + [O] + [Q] * 10)], ["abriu"])

    def test_bloqueio_nao_prova_que_o_site_voltou(self):
        self.assertEqual([e[1] for e in rodar([Q] * 10 + [B] * 10)], ["abriu"])

    def test_bloqueio_no_meio_da_queda_nao_recomeca_nada(self):
        self.assertEqual([e[1] for e in rodar([Q] * 10 + ([B] * 3 + [Q] * 3) * 20 + [O] * 40)], ["abriu", "fechou"])

    def test_quem_falha_sem_parar_por_mais_que_a_janela_nao_esta_caindo_e_voltando(self):
        eventos = rodar([Q] * 100 + [O] * 10 + [Q] * 100, regras=Regras(confirmar=3600))
        self.assertEqual([(e[1], e[4]) for e in eventos], [("abriu", False), ("fechou", False), ("abriu", False)])

    def test_bloqueio_demora_mais_para_virar_aviso(self):
        self.assertEqual(rodar([B] * 30), [])
        self.assertEqual([e[1] for e in rodar([B] * 32)], ["abriu"])

    def test_lentidao_derruba_a_suspeita_de_queda(self):
        self.assertNotIn("abriu", [e[1] for e in rodar([Q, Q, L, Q, Q, L, O])])

    def test_lenta_que_cai_troca_de_incidente(self):
        eventos = rodar([L] * 5 + [Q] * 10)
        self.assertEqual([e[1] for e in eventos], ["abriu", "trocou", "abriu"])

    def test_lembrete_no_ritmo_pedido(self):
        eventos = rodar([Q] * 200, regras=Regras(lembrar=3600))
        self.assertEqual([e[0] for e in eventos if e[1] == "lembrete"], [65, 125, 185])
