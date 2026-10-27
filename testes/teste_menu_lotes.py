import io
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from unittest.mock import patch

from coleta.menu_lotes import escolher_lote


class TestMenuLotes(unittest.TestCase):

    def setUp(self):
        self.candidatos = [
            self.candidato("MES_0001", "Mestrado", 2018),
            self.candidato("MES_0002", "Mestrado", 2018),
            self.candidato("MES_0003", "Mestrado", 2019),
            self.candidato("DOUT_0001", "Doutorado", 2018),
            self.candidato(
                "MES_0004",
                "Mestrado",
                2018,
                status="aguardando_conferencia",
            ),
        ]

    def candidato(self, identificador, nivel, ano, status="pendente"):
        return {
            "id_fila": identificador,
            "nome_busca": f"Pessoa Fictícia {identificador}",
            "nivel_formacao": nivel,
            "ano_defesa_informado": ano,
            "status_coleta": status,
        }

    def escolher(self, respostas, nivel="Mestrado"):
        with patch(
            "builtins.input",
            side_effect=respostas,
        ), redirect_stdout(io.StringIO()):
            return escolher_lote(self.candidatos, nivel)

    def test_seleciona_ano_inteiro(self):
        lote = self.escolher(["2018", ""])

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001", "MES_0002"],
        )

    def test_limita_quantidade_dentro_do_ano(self):
        lote = self.escolher(["2018", "1"])

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001"],
        )

    def test_seleciona_quantidade_sem_filtrar_ano(self):
        lote = self.escolher(["", "3"])

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001", "MES_0002", "MES_0003"],
        )

    def test_limite_maior_retorna_apenas_disponiveis(self):
        lote = self.escolher(["2018", "10"])

        self.assertEqual(len(lote), 2)

    def test_respeita_nivel_doutorado(self):
        lote = self.escolher(["2018", ""], nivel="Doutorado")

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["DOUT_0001"],
        )

    def test_rejeita_ano_sem_pendentes(self):
        with self.assertRaises(ValueError):
            self.escolher(["2020"])

    def test_rejeita_entrada_nao_numerica(self):
        for respostas in (["abc"], ["2018", "abc"]):
            with self.subTest(respostas=respostas):
                with self.assertRaises(ValueError):
                    self.escolher(respostas)

    def test_rejeita_limite_zero_ou_negativo(self):
        for limite in ("0", "-1"):
            with self.subTest(limite=limite):
                with self.assertRaises(ValueError):
                    self.escolher(["2018", limite])

    def test_sem_pendentes_nao_faz_perguntas(self):
        self.candidatos = []

        with patch("builtins.input") as perguntar:
            with redirect_stdout(io.StringIO()):
                lote = escolher_lote(self.candidatos, "Mestrado")

        self.assertEqual(lote, [])
        perguntar.assert_not_called()

    def test_preserva_fila_original(self):
        original = deepcopy(self.candidatos)

        lote = self.escolher(["2018", "1"])
        lote[0]["status_coleta"] = "coletado"

        self.assertEqual(self.candidatos, original)


if __name__ == "__main__":
    unittest.main()