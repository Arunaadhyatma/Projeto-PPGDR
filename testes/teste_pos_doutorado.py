import unittest

from parsers.formacao import extrair_formacao
from tratamento.normalizacao import normalizar_formacao
from coleta.navegador_lattes import processar_html_curriculo
from tratamento.normalizacao import identificar_tipo_formacao


class TestPosDoutorado(unittest.TestCase):

    def test_identifica_pos_doutorado(self):
        self.assertEqual(
            identificar_tipo_formacao("Pós-Doutorado."),
            "Pós-doutorado",
        )

    def test_identifica_pos_doutorado_sem_acento(self):
        self.assertEqual(
            identificar_tipo_formacao("Pos-Doutorado."),
            "Pós-doutorado",
        )

    def test_preserva_classificacao_de_doutorado(self):
        self.assertEqual(
            identificar_tipo_formacao(
                "Doutorado em Desenvolvimento Regional."
            ),
            "Doutorado",
        )

    def test_extrai_e_normaliza_secao_de_pos_doutorado(self):
        html = """
        <div class="title-wrapper">
            <a name="FormacaoAcademicaPosDoutorado">
                <h1>Pós-doutorado</h1>
            </a>

            <div class="layout-cell layout-cell-12 data-cell">
                <div class="layout-cell layout-cell-3">
                    <div class="layout-cell-pad-5">
                        <b>2022 - 2024</b>
                    </div>
                </div>

                <div class="layout-cell layout-cell-9">
                    <div class="layout-cell-pad-5">
                        Pós-Doutorado.
                        <br>
                        Universidade Fictícia, UFIC, Brasil.
                        <br>
                        Grande área: Ciências Sociais Aplicadas.
                    </div>
                </div>

                <div class="layout-cell layout-cell-3">
                    <div class="layout-cell-pad-5">
                        <b>2020 - 2021</b>
                    </div>
                </div>

                <div class="layout-cell layout-cell-9">
                    <div class="layout-cell-pad-5">
                        Pós-Doutorado.
                        <br>
                        Instituto Exemplo, IEX, Chile.
                        <br>
                        Grande área: Outros.
                    </div>
                </div>
            </div>
        </div>
        """

        registros = extrair_formacao(html)

        self.assertEqual(len(registros), 2)

        formacoes = [
            normalizar_formacao(registro)
            for registro in registros
        ]

        self.assertEqual(formacoes[0], {
            "periodo_original": "2022 - 2024",
            "ano_inicio": 2022,
            "ano_fim": 2024,
            "ano_obtencao": None,
            "tipo_formacao": "Pós-doutorado",
            "situacao": "Concluída",
            "curso": None,
            "instituicao": "Universidade Fictícia",
            "sigla_instituicao": "UFIC",
            "pais": "Brasil",
        })

        self.assertEqual(formacoes[1]["ano_inicio"], 2020)
        self.assertEqual(formacoes[1]["ano_fim"], 2021)
        self.assertEqual(
            formacoes[1]["tipo_formacao"],
            "Pós-doutorado",
        )
        self.assertEqual(
            formacoes[1]["instituicao"],
            "Instituto Exemplo",
        )
        self.assertEqual(formacoes[1]["pais"], "Chile")

    def test_integra_formacao_e_pos_doutorado_no_curriculo(self):
        html = """
        <div class="title-wrapper">
            <a name="FormacaoAcademicaTitulacao"></a>
            <div class="data-cell">
                <div>
                    <div class="layout-cell-pad-5">2015 - 2019</div>
                </div>
                <div>
                    <div class="layout-cell-pad-5">
                        Doutorado em Desenvolvimento Regional.
                        <br>
                        Universidade Exemplo, UEX, Brasil.
                    </div>
                </div>
            </div>
        </div>

        <div class="title-wrapper">
            <a name="FormacaoAcademicaPosDoutorado"></a>
            <div class="data-cell">
                <div>
                    <div class="layout-cell-pad-5">2022 - 2023</div>
                </div>
                <div>
                    <div class="layout-cell-pad-5">
                        Pós-Doutorado.
                        <br>
                        Instituto Fictício, IFIC, Chile.
                    </div>
                </div>
            </div>
        </div>
        """

        resultado = processar_html_curriculo(html, "")
        formacoes = resultado["formacao"]

        self.assertEqual(len(formacoes), 2)
        self.assertEqual(
            [registro["tipo_formacao"] for registro in formacoes],
            ["Doutorado", "Pós-doutorado"],
        )
        self.assertEqual(
            formacoes[0]["curso"],
            "Desenvolvimento Regional",
        )
        self.assertIsNone(formacoes[1]["curso"])
        self.assertEqual(
            formacoes[1]["instituicao"],
            "Instituto Fictício",
        )
        self.assertEqual(formacoes[1]["pais"], "Chile")

if __name__ == "__main__":
    unittest.main()
