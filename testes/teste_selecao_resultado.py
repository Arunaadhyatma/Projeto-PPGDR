import io
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from unittest.mock import patch

from coleta.selecao_resultado import confirmar_candidato, confirmar_resumo_candidato


class TestSelecaoResultado(unittest.TestCase):

    def setUp(self):
        self.leitura = {
            "resultados": [
                {
                    "posicao": 1,
                    "nome": "Pessoa Exemplo",
                    "descricao": "Mestrado em Educação.",
                    "acao_detalhe": "javascript:abreDetalhe('FICTICIO_A')",
                },
                {
                    "posicao": 2,
                    "nome": "Pessoa Exemplo",
                    "descricao": "Doutorado em Desenvolvimento Regional.",
                    "acao_detalhe": "javascript:abreDetalhe('FICTICIO_B')",
                },
            ],
        }

    def escolher(self, respostas):
        with patch(
            "builtins.input",
            side_effect=respostas,
        ), redirect_stdout(io.StringIO()):
            return confirmar_candidato(
                self.leitura,
                "Pessoa Exemplo",
            )

    def test_confirma_candidato_escolhido_entre_homonimos(self):
        escolhido = self.escolher(["2", "s"])

        self.assertEqual(
            escolhido,
            self.leitura["resultados"][1],
        )

    def test_zero_cancela_sem_pedir_confirmacao(self):
        with patch(
            "builtins.input",
            side_effect=["0"],
        ) as perguntar, redirect_stdout(io.StringIO()):
            escolhido = confirmar_candidato(
                self.leitura,
                "Pessoa Exemplo",
            )

        self.assertIsNone(escolhido)
        self.assertEqual(perguntar.call_count, 1)

    def test_recusa_confirmacao(self):
        with patch('builtins.input', return_value='n'), redirect_stdout(io.StringIO()):
            self.assertFalse(confirmar_resumo_candidato({'candidato':self.leitura['resultados'][0]}))

    def test_confirmacao_vazia_nao_aprova(self):
        with patch('builtins.input', side_effect=['','n']) as perguntar, redirect_stdout(io.StringIO()):
            self.assertFalse(confirmar_resumo_candidato({'candidato':self.leitura['resultados'][0]}))
        self.assertEqual(perguntar.call_count,2)

    def test_repete_pergunta_apos_entrada_invalida(self):
        escolhido = self.escolher(["abc", "9", "2", "s"])

        self.assertEqual(
            escolhido,
            self.leitura["resultados"][1],
        )

    def test_selecao_basica_nao_confirma_identidade_antes_do_resumo(self):
        self.leitura["resultados"] = [
            self.leitura["resultados"][0]
        ]

        with patch(
            "builtins.input",
            side_effect=["1"],
        ) as perguntar, redirect_stdout(io.StringIO()):
            escolhido = confirmar_candidato(
                self.leitura,
                "Pessoa Exemplo",
            )

        self.assertIsNotNone(escolhido)
        self.assertEqual(perguntar.call_count, 1)

    def test_sem_candidatos_nao_faz_perguntas(self):
        self.leitura["resultados"] = []

        with patch("builtins.input") as perguntar:
            with redirect_stdout(io.StringIO()):
                escolhido = confirmar_candidato(
                    self.leitura,
                    "Pessoa Exemplo",
                )

        self.assertIsNone(escolhido)
        perguntar.assert_not_called()

    def test_devolve_copia_sem_modificar_leitura(self):
        original = deepcopy(self.leitura)

        escolhido = self.escolher(["1", "s"])
        escolhido["nome"] = "Nome alterado no teste"

        self.assertEqual(self.leitura, original)

    def test_rejeita_leitura_sem_lista_de_resultados(self):
        with self.assertRaises(ValueError):
            confirmar_candidato({}, "Pessoa Exemplo")


if __name__ == "__main__":
    unittest.main()
