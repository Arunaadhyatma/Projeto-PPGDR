import unittest
from unittest.mock import patch

from coleta import busca_lattes


class TestLeituraResultadosBusca(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "id": "aba_ficticia",
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

        self.html = """
        <div class="resultado">
            <ol>
                <li>
                    <a href="javascript:abreDetalhe('FICTICIO_A')">
                        Pessoa Exemplo
                    </a>
                    <br>Doutorado em Desenvolvimento Regional.
                </li>
            </ol>
        </div>
        """

    def test_le_uma_vez_e_preserva_evidencia(self):
        with patch.object(
            busca_lattes,
            "ler_html_aba",
            return_value=self.html,
        ) as ler:
            leitura = busca_lattes.ler_resultados_busca(self.aba)

        ler.assert_called_once_with(self.aba)

        self.assertEqual(leitura["html"], self.html)
        self.assertEqual(leitura["aba"], self.aba)
        self.assertIsNot(leitura["aba"], self.aba)

        self.assertEqual(leitura["resultados"], [{
            "posicao": 1,
            "nome": "Pessoa Exemplo",
            "descricao": "Doutorado em Desenvolvimento Regional.",
            "acao_detalhe": "javascript:abreDetalhe('FICTICIO_A')",
        }])

    def test_pagina_nao_reconhecida_interrompe_leitura(self):
        for html in (
            "<html><body>Carregando...</body></html>",
            "<html><body>Confirme que você é humano.</body></html>",
        ):
            with self.subTest(html=html):
                with patch.object(
                    busca_lattes,
                    "ler_html_aba",
                    return_value=html,
                ):
                    with self.assertRaises(RuntimeError):
                        busca_lattes.ler_resultados_busca(self.aba)

    def test_lista_vazia_reconhecida_retorna_sem_candidatos(self):
        html = '<div class="resultado"><ol></ol></div>'

        with patch.object(
            busca_lattes,
            "ler_html_aba",
            return_value=html,
        ):
            leitura = busca_lattes.ler_resultados_busca(self.aba)

        self.assertEqual(leitura["resultados"], [])
        self.assertEqual(leitura["html"], html)

    def test_rejeita_aba_inadequada_sem_ler_html(self):
        for url in (
            "https://example.org/",
            "https://buscatextual.cnpq.br/buscatextual/visualizacv.do",
        ):
            with self.subTest(url=url):
                aba = {**self.aba, "url": url}

                with patch.object(
                    busca_lattes,
                    "ler_html_aba",
                ) as ler:
                    with self.assertRaises(ValueError):
                        busca_lattes.ler_resultados_busca(aba)

                ler.assert_not_called()

    def test_propaga_falha_de_leitura(self):
        with patch.object(
            busca_lattes,
            "ler_html_aba",
            side_effect=TimeoutError("Falha fictícia."),
        ) as ler:
            with self.assertRaises(TimeoutError):
                busca_lattes.ler_resultados_busca(self.aba)

        ler.assert_called_once_with(self.aba)


if __name__ == "__main__":
    unittest.main()