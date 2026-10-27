import unittest

from tratamento.normalizacao import extrair_curso
from coleta.navegador_lattes import processar_html_curriculo

class TestCursoMestrado(unittest.TestCase):

    def test_extrai_curso_de_mestrado_em_andamento(self):
        self.assertEqual(
            extrair_curso("Mestrado em andamento em Educação."),
            "Educação",
        )

    def test_preserva_curso_de_mestrado_concluido(self):
        self.assertEqual(
            extrair_curso("Mestrado em Desenvolvimento Regional."),
            "Desenvolvimento Regional",
        )

    def test_integra_mestrado_em_andamento_ao_curriculo(self):
        html = """
        <div class="title-wrapper">
            <a name="FormacaoAcademicaTitulacao"></a>
            <div class="data-cell">
                <div>
                    <div class="layout-cell-pad-5">2025</div>
                </div>
                <div>
                    <div class="layout-cell-pad-5">
                        Mestrado em andamento em Educação.
                        <br>
                        Universidade Fictícia, UFIC, Brasil.
                    </div>
                </div>
            </div>
        </div>
        """

        resultado = processar_html_curriculo(html, "")
        formacoes = resultado["formacao"]

        self.assertEqual(len(formacoes), 1)

        registro = formacoes[0]

        self.assertEqual(registro["curso"], "Educação")
        self.assertEqual(registro["tipo_formacao"], "Mestrado")
        self.assertEqual(registro["situacao"], "Em andamento")
        self.assertEqual(registro["ano_inicio"], 2025)
        self.assertIsNone(registro["ano_fim"])


if __name__ == "__main__":
    unittest.main()