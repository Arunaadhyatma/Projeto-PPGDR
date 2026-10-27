import unittest
from copy import deepcopy

from coleta.fila_coleta import selecionar_lote


class TestFilaColeta(unittest.TestCase):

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
            self.candidato(
                "MES_0005",
                "Mestrado",
                2018,
                status="coletado",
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

    def test_seleciona_por_nivel_e_ano(self):
        lote = selecionar_lote(
            self.candidatos,
            nivel="Mestrado",
            ano=2018,
        )

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001", "MES_0002"],
        )

    def test_limita_quantidade_preservando_ordem(self):
        lote = selecionar_lote(
            self.candidatos,
            nivel="Mestrado",
            ano=2018,
            limite=1,
        )

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001"],
        )

    def test_seleciona_quantidade_sem_filtrar_ano(self):
        lote = selecionar_lote(
            self.candidatos,
            nivel="Mestrado",
            limite=3,
        )

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["MES_0001", "MES_0002", "MES_0003"],
        )

    def test_separa_mestrado_de_doutorado(self):
        lote = selecionar_lote(
            self.candidatos,
            nivel="Doutorado",
            ano=2018,
        )

        self.assertEqual(
            [p["id_fila"] for p in lote],
            ["DOUT_0001"],
        )

    def test_nao_altera_fila_original(self):
        original = deepcopy(self.candidatos)

        lote = selecionar_lote(
            self.candidatos,
            nivel="Mestrado",
        )

        lote[0]["status_coleta"] = "coletado"

        self.assertEqual(self.candidatos, original)

    def test_retorna_vazio_quando_nao_ha_correspondencia(self):
        self.assertEqual(
            selecionar_lote(
                self.candidatos,
                nivel="Doutorado",
                ano=2020,
            ),
            [],
        )

    def test_rejeita_limites_invalidos(self):
        for limite in (0, -1, True, "5", 1.5):
            with self.subTest(limite=limite):
                with self.assertRaises(ValueError):
                    selecionar_lote(
                        self.candidatos,
                        nivel="Mestrado",
                        limite=limite,
                    )

    def test_rejeita_ano_invalido(self):
        for ano in (True, "2018", 2018.5):
            with self.subTest(ano=ano):
                with self.assertRaises(ValueError):
                    selecionar_lote(
                        self.candidatos,
                        nivel="Mestrado",
                        ano=ano,
                    )

    def test_rejeita_nivel_desconhecido(self):
        with self.assertRaises(ValueError):
            selecionar_lote(
                self.candidatos,
                nivel="Graduação",
            )

    def test_rejeita_identificadores_repetidos(self):
        self.candidatos.append(deepcopy(self.candidatos[0]))

        with self.assertRaises(ValueError):
            selecionar_lote(
                self.candidatos,
                nivel="Mestrado",
            )

    def test_rejeita_candidato_com_campo_ausente(self):
        del self.candidatos[0]["status_coleta"]

        with self.assertRaises(ValueError):
            selecionar_lote(
                self.candidatos,
                nivel="Mestrado",
            )


if __name__ == "__main__":
    unittest.main()