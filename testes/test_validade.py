"""Vencimento do domínio e do certificado."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from testes.apoio import Falso
from vigia import rede, validade


class ConsultaAoRegistro(unittest.TestCase):
    def setUp(self):
        self.s = Falso()
        self.addCleanup(self.s.fechar)
        self.s.rotas["/lista"] = json.dumps({"services": [[["br", "com"], [self.s.url + "/rdap/"]]]})
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        remendo = mock.patch.object(validade, "LISTA", self.s.url + "/lista")
        remendo.start()
        self.addCleanup(remendo.stop)

    def registro(self, dominio: str, *eventos):
        self.s.rotas[f"/rdap/domain/{dominio}"] = json.dumps({"events": [{"eventAction": a, "eventDate": d} for a, d in eventos]})

    def test_le_a_data_de_vencimento(self):
        self.registro("kiwi.com.br", ("registration", "2020-01-01T00:00:00Z"), ("expiration", "2027-02-01T12:00:00Z"))
        r = validade.consultar("kiwi.com.br", self.pasta)
        self.assertEqual((r["erro"], datetime.fromtimestamp(r["vence"], timezone.utc).isoformat()), ("", "2027-02-01T12:00:00+00:00"))

    def test_a_lista_de_registros_fica_guardada(self):
        self.registro("kiwi.com", ("expiration", "2027-02-01T12:00:00Z"))
        validade.consultar("kiwi.com", self.pasta)
        validade.consultar("kiwi.com", self.pasta)
        self.assertEqual([p.caminho for p in self.s.pedidos].count("/lista"), 1)

    def test_quando_o_registro_e_do_nome_de_cima(self):
        self.registro("kiwi.com", ("expiration", "2027-02-01T12:00:00Z"))
        self.assertTrue(validade.consultar("loja.kiwi.com", self.pasta)["vence"])

    def test_nao_saber_nunca_vira_tudo_certo(self):
        self.registro("semdata.com.br", ("registration", "2020-01-01T00:00:00Z"))
        self.s.rotas["/rdap/domain/ocupado.com"] = (500, "erro")
        for dominio, pedaco, tentar in (("semdata.com.br", "não informou a data", False), ("ocupado.com", "erro 500", True),
                                        ("naoexiste.com", "não conhece", False), ("kiwi.zz", "não informa a data", False)):
            r = validade.consultar(dominio, self.pasta)
            self.assertIsNone(r["vence"])
            self.assertIn(pedaco, r["erro"])
            self.assertEqual(r.get("tentar", False), tentar)
        with mock.patch.object(rede, "pedir", side_effect=rede.Falha("tempo")):
            self.assertIn("Não consegui falar", validade.consultar("kiwi.com", self.pasta)["erro"])


class QuaisDominios(unittest.TestCase):
    def test_so_o_que_a_pessoa_registrou(self):
        for host, dominio in (("www.kiwi.com.br", "kiwi.com.br"), ("lp.kiwi.com", "kiwi.com"), ("pãodoce.com.br", "xn--podoce-3ta.com.br"), ("loja.myshopify.com", ""),
                              ("kiwi.github.io", ""), ("192.168.0.1", ""), ("localhost", ""), ("kiwi.example", ""), ("roteador.lan", "")):
            self.assertEqual(validade.dominio_a_vigiar(host), dominio, host)


class QuandoAvisar(unittest.TestCase):
    def test_degrau_da_vez(self):
        for falta, degrau in ((20, None), (14, 14), (6.5, 7), (2, 3), (0.5, 1), (-3, 1)):
            self.assertEqual(validade.degrau(falta, (14, 7, 3, 1)), degrau)

    def test_certificado_curto_avisa_mais_perto_do_fim(self):
        dia = 86400
        self.assertEqual(validade.degraus_do_certificado(0, 90 * dia), (14.0, 7.0, 3.0, 1.0))
        self.assertEqual(validade.degraus_do_certificado(0, 40 * dia), (10.0, 7.0, 3.0, 1.0))
        self.assertEqual(validade.degraus_do_certificado(0, 6 * dia), (1.5, 1.0))


if __name__ == "__main__":
    unittest.main()
