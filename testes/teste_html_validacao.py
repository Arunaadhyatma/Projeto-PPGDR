from testes.populacao_ficticia import HTML_FORMACAO
import unittest
from unittest.mock import patch

from coleta import navegador_lattes as navegador


class TestHtmlValidacao(unittest.TestCase):

    def setUp(self):
        self.aba = {"id": "aba_ficticia"}

        self.html = """
        <html>
            <body>
                <p>ID Lattes: 1234567890123456</p>

                <p class="resumo">
                    Desenvolve pesquisas sobre educação.
                </p>

                <div class="title-wrapper">
                    <a name="FormacaoAcademicaTitulacao"></a>
                    <div class="data-cell"></div>
                </div>
            </body>
        </html>
        """

        self.html = self.html.replace('<div class="data-cell"></div>', '<div class="data-cell">' + HTML_FORMACAO + '</div>')

    def test_preserva_html_da_mesma_leitura(self):
        with patch.object(
            navegador,
            "listar_abas_curriculos",
            return_value=[self.aba],
        ), patch.object(
            navegador,
            "ler_html_aba",
            return_value=self.html,
        ) as ler_mock, patch.object(
            navegador,
            "processar_html_curriculo",
            wraps=navegador.processar_html_curriculo,
        ) as processar_mock:
            curriculos = navegador.coletar_curriculos_abertos(
                incluir_html=True,
            )

        ler_mock.assert_called_once_with(self.aba)
        processar_mock.assert_called_once()

        self.assertEqual(
            processar_mock.call_args.args[0],
            self.html,
        )

        self.assertEqual(len(curriculos), 1)
        self.assertEqual(
            curriculos[0]["html_validacao"],
            self.html,
        )
        self.assertEqual(
            curriculos[0]["resumo_curriculo"],
            "Desenvolve pesquisas sobre educação.",
        )

    def test_retorno_padrao_nao_inclui_html(self):
        with patch.object(
            navegador,
            "listar_abas_curriculos",
            return_value=[self.aba],
        ), patch.object(
            navegador,
            "ler_html_aba",
            return_value=self.html,
        ) as ler_mock:
            curriculos = navegador.coletar_curriculos_abertos()

        ler_mock.assert_called_once_with(self.aba)

        self.assertEqual(len(curriculos), 1)
        self.assertNotIn("html_validacao", curriculos[0])
        self.assertEqual(
            curriculos[0]["resumo_curriculo"],
            "Desenvolve pesquisas sobre educação.",
        )


if __name__ == "__main__":
    unittest.main()