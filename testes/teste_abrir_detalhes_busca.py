import unittest
from copy import deepcopy
from unittest.mock import patch

from coleta import busca_lattes as busca


class TestAbrirDetalhesBusca(unittest.TestCase):

    def setUp(self):
        self.candidato = {
            "posicao": 1,
            "nome": "Pessoa Exemplo",
            "descricao": "Doutorado em Desenvolvimento Regional.",
            "acao_detalhe": "javascript:abreDetalhe('FICTICIO_A')",
        }

        self.leitura = {
            "aba": {
                "id": "aba_resultados_ficticia",
                "type": "page",
                "url": (
                    "https://buscatextual.cnpq.br"
                    "/buscatextual/busca.do"
                ),
            },
            "html": "<html>Fotografia fictícia.</html>",
            "resultados": [deepcopy(self.candidato)],
        }

    def test_aciona_na_aba_da_leitura_sem_modificar_dados(self):
        original = deepcopy(self.leitura)

        with patch.object(
            busca,
            "executar_script_busca",
            return_value={"detalhes_acionados": True},
        ) as executar:
            resultado = busca.abrir_detalhes_candidato(
                self.leitura,
                self.candidato,
            )

        executar.assert_called_once()

        aba, script = executar.call_args.args
        self.assertEqual(aba, self.leitura["aba"])
        self.assertIsInstance(script, str)
        self.assertTrue(script.strip())

        self.assertEqual(resultado, {"detalhes_acionados": True})
        self.assertEqual(self.leitura, original)

    def test_rejeita_candidato_de_outra_leitura(self):
        outro = {
            **self.candidato,
            "acao_detalhe": "javascript:abreDetalhe('FICTICIO_B')",
        }

        with patch.object(
            busca,
            "executar_script_busca",
        ) as executar:
            with self.assertRaises(ValueError):
                busca.abrir_detalhes_candidato(
                    self.leitura,
                    outro,
                )

        executar.assert_not_called()

    def test_rejeita_candidato_modificado_apos_selecao(self):
        alterado = {
            **self.candidato,
            "descricao": "Descrição diferente.",
        }

        with patch.object(
            busca,
            "executar_script_busca",
        ) as executar:
            with self.assertRaises(ValueError):
                busca.abrir_detalhes_candidato(
                    self.leitura,
                    alterado,
                )

        executar.assert_not_called()

    def test_rejeita_resposta_sem_confirmacao(self):
        for resposta in (
            None,
            {},
            {"detalhes_acionados": False},
        ):
            with self.subTest(resposta=resposta):
                with patch.object(
                    busca,
                    "executar_script_busca",
                    return_value=resposta,
                ):
                    with self.assertRaises(RuntimeError):
                        busca.abrir_detalhes_candidato(
                            self.leitura,
                            self.candidato,
                        )

    def test_falha_na_acao_nao_provoca_nova_tentativa(self):
        with patch.object(
            busca,
            "executar_script_busca",
            side_effect=TimeoutError("Falha fictícia."),
        ) as executar:
            with self.assertRaises(TimeoutError):
                busca.abrir_detalhes_candidato(
                    self.leitura,
                    self.candidato,
                )

        executar.assert_called_once()

    def test_rejeita_leitura_sem_resultados(self):
        with patch.object(
            busca,
            "executar_script_busca",
        ) as executar:
            with self.assertRaises(ValueError):
                busca.abrir_detalhes_candidato(
                    {"aba": self.leitura["aba"]},
                    self.candidato,
                )

        executar.assert_not_called()


if __name__ == "__main__":
    unittest.main()