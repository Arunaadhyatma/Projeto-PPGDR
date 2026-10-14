import unittest

from parsers.citacoes import extrair_citacoes


class TestCitacoes(unittest.TestCase):

    def test_extrai_fontes_de_citacao(self):
        html = """
        <div class="layout-cell layout-cell-12 data-cell">

            <a name="Citacoes"></a>

            <div class="science_cont">
                <div class="web_s">
                    Web of Science
                </div>

                Data: 16/06/2025
            </div>

            <div class="science_cont">
                <div class="web_s">
                    SCOPUS
                </div>

                <div class="trab">
                    Total de trabalhos: 5
                </div>

                <div class="cita">
                    Total de citações: 13
                </div>

                Data: 18/06/2025
            </div>

            <div class="science_cont">
                <div class="web_s">
                    Google Scholar
                </div>

                <div class="trab">
                    Total de trabalhos: 54
                </div>

                <div class="cita">
                    Total de citações: 261
                </div>

                Data: 30/07/2025
            </div>

        </div>
        """

        registros = extrair_citacoes(html)

        self.assertEqual(len(registros), 3)

        self.assertEqual(
            registros[0]["fonte"],
            "Web of Science"
        )

        self.assertIsNone(
            registros[0]["total_citacoes"]
        )

        self.assertEqual(
            registros[1]["total_trabalhos"],
            5
        )

        self.assertEqual(
            registros[1]["total_citacoes"],
            13
        )

        self.assertEqual(
            registros[2]["total_trabalhos"],
            54
        )

        self.assertEqual(
            registros[2]["total_citacoes"],
            261
        )

        self.assertEqual(
            registros[2]["data_referencia_fonte"],
            "30/07/2025"
        )


if __name__ == "__main__":
    unittest.main()