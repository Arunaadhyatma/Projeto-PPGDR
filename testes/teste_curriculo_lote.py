import unittest
from unittest.mock import patch

from coleta import curriculo_lote


class TestCurriculoLote(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "id": "aba_ficticia",
            "type": "page",
            "url": "https://lattes.cnpq.br/1234567890123456",
        }

        self.candidato = {"nome": "Pessoa Fictícia"}

        self.html = """
        <html>
            <body>
                <h2 class="nome">Pessoa Fictícia</h2>
                <p>ID Lattes: 1234567890123456</p>
                <p class="resumo">Pesquisa educação.</p>

                <div class="title-wrapper">
                    <a name="FormacaoAcademicaTitulacao"></a>
                    <div class="data-cell">
                        <div>
                            <div class="layout-cell-pad-5">
                                2020 - 2022
                            </div>
                        </div>
                        <div>
                            <div class="layout-cell-pad-5">
                                Mestrado em Educação.
                                <br>
                                Universidade Fictícia, UFIC, Brasil.
                            </div>
                        </div>
                    </div>
                </div>
            </body>
        </html>
        """

        leitura_patch = patch.object(
            curriculo_lote,
            "ler_html_aba",
            return_value=self.html,
        )
        self.ler = leitura_patch.start()
        self.addCleanup(leitura_patch.stop)

        processamento_patch = patch.object(
            curriculo_lote,
            "processar_html_curriculo",
            wraps=curriculo_lote.processar_html_curriculo,
        )
        self.processar = processamento_patch.start()
        self.addCleanup(processamento_patch.stop)

    def test_confere_e_extrai_usando_uma_unica_leitura(self):
        resultado = curriculo_lote.extrair_curriculo_confirmado(
            self.aba,
            self.candidato,
        )

        self.ler.assert_called_once_with(self.aba)
        self.processar.assert_called_once()
        self.assertEqual(
            self.processar.call_args.args[0],
            self.html,
        )

        self.assertEqual(
            resultado["id_lattes"],
            "1234567890123456",
        )
        self.assertEqual(resultado["html_validacao"], self.html)
        self.assertEqual(
            resultado["resumo_curriculo"],
            "Pesquisa educação.",
        )
        self.assertEqual(len(resultado["formacao"]), 1)
        self.assertEqual(
            resultado["formacao"][0]["curso"],
            "Educação",
        )
        self.assertNotIn("nome", resultado)

    def test_aceita_diferencas_de_acentos_caixa_e_espacos(self):
        resultado = curriculo_lote.extrair_curriculo_confirmado(
            self.aba,
            {"nome": "  PESSOA   FICTICIA  "},
        )

        self.assertEqual(len(resultado["formacao"]), 1)

    def test_nome_divergente_bloqueia_processamento(self):
        with self.assertRaises(RuntimeError):
            curriculo_lote.extrair_curriculo_confirmado(
                self.aba,
                {"nome": "Outra Pessoa"},
            )

        self.processar.assert_not_called()

    def test_pagina_nao_carregada_bloqueia_processamento(self):
        self.ler.return_value = """
        <html><body>Confirme que você é humano.</body></html>
        """

        with self.assertRaises(RuntimeError):
            curriculo_lote.extrair_curriculo_confirmado(
                self.aba,
                self.candidato,
            )

        self.processar.assert_not_called()

    def test_dois_elementos_de_nome_bloqueiam_processamento(self):
        self.ler.return_value = self.html.replace(
            "</body>",
            '<h2 class="nome">Outra Pessoa</h2></body>',
        )

        with self.assertRaises(RuntimeError):
            curriculo_lote.extrair_curriculo_confirmado(
                self.aba,
                self.candidato,
            )

        self.processar.assert_not_called()

    def test_nome_esperado_invalido_nao_le_a_aba(self):
        for nome in (None, "", "   ", 123):
            with self.subTest(nome=nome):
                with self.assertRaises(ValueError):
                    curriculo_lote.extrair_curriculo_confirmado(
                        self.aba,
                        {"nome": nome},
                    )

        self.ler.assert_not_called()
        self.processar.assert_not_called()

    def test_dominio_inadequado_nao_le_a_aba(self):
        aba = {
            **self.aba,
            "url": "https://example.org/",
        }

        with self.assertRaises(ValueError):
            curriculo_lote.extrair_curriculo_confirmado(
                aba,
                self.candidato,
            )

        self.ler.assert_not_called()
        self.processar.assert_not_called()

    def test_id_lattes_ausente_bloqueia_processamento(self):
        self.ler.return_value = self.html.replace(
            "ID Lattes: 1234567890123456",
            "Identificador não informado.",
        )

        with self.assertRaises(RuntimeError):
            curriculo_lote.extrair_curriculo_confirmado(
                self.aba,
                self.candidato,
            )

        self.processar.assert_not_called()


if __name__ == "__main__":
    unittest.main()