import unittest
from unittest.mock import MagicMock, patch

from coleta import busca_lattes as busca


HTML_RESULTADOS = """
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


class TestLocalizarResultadosBusca(unittest.TestCase):

    def setUp(self):
        self.aba_atual = {
            "id": "nova_aba_resultados",
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

        resposta = MagicMock()
        resposta.__enter__.return_value = resposta

        opener = MagicMock()
        opener.open.return_value = resposta

        substituicoes = [
            patch.object(busca, "build_opener", return_value=opener),
            patch.object(
                busca.json,
                "load",
                return_value=[self.aba_atual],
            ),
            patch.object(
                busca,
                "ler_html_aba",
                return_value=HTML_RESULTADOS,
            ),
            patch.object(busca, "acionar_busca"),
        ]

        mocks = []

        for substituicao in substituicoes:
            mocks.append(substituicao.start())
            self.addCleanup(substituicao.stop)

        _, self.listar, self.ler, self.acionar = mocks

    def test_usa_aba_atual_sem_repetir_pesquisa(self):
        leitura = busca.localizar_resultados_busca()

        self.ler.assert_called_once_with(self.aba_atual)
        self.acionar.assert_not_called()

        self.assertEqual(
            leitura["aba"]["id"],
            "nova_aba_resultados",
        )
        self.assertEqual(
            leitura["resultados"][0]["nome"],
            "Pessoa Exemplo",
        )
        self.assertEqual(leitura["html"], HTML_RESULTADOS)

    def test_ignora_formulario_e_encontra_resultados(self):
        formulario = {
            **self.aba_atual,
            "id": "aba_formulario",
        }

        self.listar.return_value = [
            formulario,
            self.aba_atual,
        ]

        self.ler.side_effect = [
            '<div id="busca_simples"></div>',
            HTML_RESULTADOS,
        ]

        leitura = busca.localizar_resultados_busca()

        self.assertEqual(leitura["aba"], self.aba_atual)
        self.assertEqual(self.ler.call_count, 2)
        self.acionar.assert_not_called()

    def test_rejeita_duas_paginas_de_resultados(self):
        segunda = {
            **self.aba_atual,
            "id": "outra_aba_resultados",
        }

        self.listar.return_value = [
            self.aba_atual,
            segunda,
        ]

        with self.assertRaises(RuntimeError):
            busca.localizar_resultados_busca()

        self.acionar.assert_not_called()

    def test_rejeita_ausencia_de_resultados_reconhecidos(self):
        self.ler.return_value = "<html>Carregando...</html>"

        with self.assertRaises(RuntimeError):
            busca.localizar_resultados_busca()

        self.acionar.assert_not_called()

    def test_rejeita_resposta_invalida_do_navegador(self):
        self.listar.return_value = {"abas": []}

        with self.assertRaises(ValueError):
            busca.localizar_resultados_busca()

        self.ler.assert_not_called()
        self.acionar.assert_not_called()


if __name__ == "__main__":
    unittest.main()