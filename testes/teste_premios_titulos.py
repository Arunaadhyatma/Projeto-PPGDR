import unittest

from parsers.premios_titulos import extrair_premios_titulos

from coleta.navegador_lattes import processar_html_curriculo


class TestPremiosTitulos(unittest.TestCase):

    def test_extrai_anos_premios_e_instituicoes(self):
        html = """
        <div class="title-wrapper">
            <a name="PremiosTitulos">
                <h1>Prêmios e títulos</h1>
            </a>

            <div class="layout-cell layout-cell-12 data-cell">
                <div class="layout-cell layout-cell-3">2025</div>
                <div class="layout-cell layout-cell-9">
                    Prêmio de Pesquisa, categoria Desenvolvimento Regional,
                    Universidade Exemplo.
                </div>

                <div class="layout-cell layout-cell-3">2023</div>
                <div class="layout-cell layout-cell-9">
                    Título de Mérito Acadêmico, Instituto Fictício.
                </div>
            </div>
        </div>
        """

        self.assertEqual(extrair_premios_titulos(html), [
            {
                "ano": 2025,
                "premio_titulo": (
                    "Prêmio de Pesquisa, categoria Desenvolvimento Regional"
                ),
                "instituicao_concedente": "Universidade Exemplo",
            },
            {
                "ano": 2023,
                "premio_titulo": "Título de Mérito Acadêmico",
                "instituicao_concedente": "Instituto Fictício",
            },
        ])

    def test_secao_ausente(self):
        html = "<html><body><h1>Outro conteúdo</h1></body></html>"

        self.assertEqual(extrair_premios_titulos(html), [])

    def test_registro_sem_instituicao(self):
        html = """
        <a name="PremiosTitulos"></a>
        <div class="data-cell">
            <div>2024</div>
            <div>Menção honrosa</div>
        </div>
        """

        self.assertEqual(extrair_premios_titulos(html), [
            {
                "ano": 2024,
                "premio_titulo": "Menção honrosa",
                "instituicao_concedente": None,
            },
        ])

    def test_ano_invalido(self):
        html = """
        <a name="PremiosTitulos"></a>
        <div class="data-cell">
            <div>Não informado</div>
            <div>Prêmio Exemplo, Fundação Fictícia.</div>
        </div>
        """

        registros = extrair_premios_titulos(html)

        self.assertEqual(len(registros), 1)
        self.assertIsNone(registros[0]["ano"])
        self.assertEqual(registros[0]["premio_titulo"], "Prêmio Exemplo")

    def test_ignora_descricao_vazia(self):
        html = """
        <a name="PremiosTitulos"></a>
        <div class="data-cell">
            <div>2024</div>
            <div>   </div>
        </div>
        """

        self.assertEqual(extrair_premios_titulos(html), [])

    def test_integra_premios_ao_processamento_do_curriculo(self):
        html = """
        <div class="title-wrapper">
            <a name="PremiosTitulos">
                <h1>Prêmios e títulos</h1>
            </a>
            <div class="data-cell">
                <div>2025</div>
                <div>Prêmio de Pesquisa, Universidade Exemplo.</div>
            </div>
        </div>
        """

        resultado = processar_html_curriculo(html, "")

        self.assertEqual(resultado["premios_titulos"], [
            {
                "ano": 2025,
                "premio_titulo": "Prêmio de Pesquisa",
                "instituicao_concedente": "Universidade Exemplo",
            },
        ])

if __name__ == "__main__":
    unittest.main()