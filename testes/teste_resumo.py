import unittest

from parsers.resumo import extrair_resumo

from coleta.navegador_lattes import processar_html_curriculo


class TestResumo(unittest.TestCase):

    def test_extrai_resumo_sem_indicacao_de_autoria(self):
        html = """
        <div class="title-wrapper">
            <p class="resumo">
                Possui formação em área fictícia.
                Atua em <strong>pesquisa regional</strong>.
                <span class="texto">
                    (Texto informado pelo autor)
                </span>
            </p>
        </div>
        """

        self.assertEqual(
            extrair_resumo(html),
            "Possui formação em área fictícia. "
            "Atua em pesquisa regional.",
        )

    def test_preserva_resumo_sem_indicacao_de_autoria(self):
        html = """
        <p class="resumo">Desenvolve pesquisas sobre educação.</p>
        """

        self.assertEqual(
            extrair_resumo(html),
            "Desenvolve pesquisas sobre educação.",
        )

    def test_preserva_outro_conteudo_em_span_texto(self):
        html = """
        <p class="resumo">
            Atua em <span class="texto">desenvolvimento regional</span>.
        </p>
        """

        self.assertIn(
            "desenvolvimento regional",
            extrair_resumo(html),
        )

    def test_resumo_ausente(self):
        self.assertIsNone(extrair_resumo("<html></html>"))

    def test_resumo_vazio(self):
        self.assertIsNone(
            extrair_resumo('<p class="resumo">   </p>')
        )

    def test_resumo_apenas_com_indicacao_de_autoria(self):
        html = """
        <p class="resumo">
            <span class="texto">(Texto informado pelo autor)</span>
        </p>
        """

        self.assertIsNone(extrair_resumo(html))

    def test_integra_resumo_ao_processamento_do_curriculo(self):
        html = """
        <p class="resumo">
            Desenvolve pesquisas sobre educação.
            <span class="texto">(Texto informado pelo autor)</span>
        </p>
        """

        resultado = processar_html_curriculo(html, "")

        self.assertEqual(
            resultado["resumo_curriculo"],
            "Desenvolve pesquisas sobre educação.",
        )

    def test_processamento_sem_resumo(self):
        resultado = processar_html_curriculo("<html></html>", "")

        self.assertIn("resumo_curriculo", resultado)
        self.assertIsNone(resultado["resumo_curriculo"])


if __name__ == "__main__":
    unittest.main()