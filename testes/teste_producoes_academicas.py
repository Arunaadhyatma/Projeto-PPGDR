import unittest

from parsers.producoes_academicas import extrair_producoes_academicas


class TestProducoesAcademicas(unittest.TestCase):

    def test_extrai_categorias_relevantes(self):
        html = """
        <a name="ProducoesCientificas"></a>
        <div class="data-cell">
            <div class="cita-artigos">
                Artigos completos publicados em periódicos
            </div>
            <span class="transform">
                AUTOR EXEMPLO. Artigo fictício. 2025.
                <span class="informacao-artigo"
                      data-tipo-ordenacao="ano">2025</span>
                <a class="icone-doi"
                   href="https://doi.org/10.1234/exemplo"></a>
                <span class="citado">Citado 8 vezes</span>
            </span>

            <div class="cita-artigos">
                Livros publicados/organizados ou edições
            </div>
            <span class="transform">
                AUTOR EXEMPLO. Livro fictício. 2024.
            </span>

            <div class="cita-artigos">
                Capítulos de livros publicados
            </div>
            <span class="transform">
                AUTOR EXEMPLO. Capítulo fictício. 2023.
            </span>

            <div class="cita-artigos">
                Resumos publicados em anais de congressos
            </div>
            <span class="transform">
                AUTOR EXEMPLO. Resumo fictício. 2022.
            </span>
        </div>
        """

        producoes = extrair_producoes_academicas(html)

        self.assertEqual(len(producoes), 3)
        self.assertEqual(
            [p["tipo_producao"] for p in producoes],
            ["Artigo", "Livro", "Capítulo de livro"],
        )
        self.assertEqual(
            [p["ano"] for p in producoes],
            [2025, 2024, 2023],
        )
        self.assertEqual(producoes[0]["doi"], "10.1234/exemplo")
        self.assertIsNone(producoes[1]["doi"])
        self.assertIsNone(producoes[2]["doi"])
        self.assertEqual(
            producoes[0]["texto_original"],
            "AUTOR EXEMPLO. Artigo fictício. 2025.",
        )

    def test_secao_ausente(self):
        self.assertEqual(
            extrair_producoes_academicas("<html></html>"),
            [],
        )


if __name__ == "__main__":
    unittest.main()