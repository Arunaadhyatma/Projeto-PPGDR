import unittest
from copy import deepcopy
from unittest.mock import patch

from coleta import busca_lattes as busca


class TestAberturaCurriculo(unittest.TestCase):

    def setUp(self):
        self.conferencia = {
            "aba": {
                "id": "aba_ficticia",
                "type": "page",
                "url": (
                    "https://buscatextual.cnpq.br"
                    "/buscatextual/busca.do"
                ),
            },
            "candidato": {
                "nome": "Pessoa Exemplo",
                "acao_detalhe": (
                    "javascript:abreDetalhe("
                    "'FICTICIO_A','Pessoa_Exemplo',123,)"
                ),
            },
            "detalhes": {
                "identificador_previa": "FICTICIO_A",
            },
        }

    def test_aciona_uma_vez_sem_modificar_conferencia(self):
        original = deepcopy(self.conferencia)

        with patch.object(
            busca,
            "executar_script_busca",
            return_value={"abertura_acionada": True},
        ) as executar:
            resultado = busca.acionar_abertura_curriculo(
                self.conferencia
            )

        executar.assert_called_once()

        aba, script = executar.call_args.args
        self.assertEqual(aba, self.conferencia["aba"])
        self.assertIsInstance(script, str)
        self.assertTrue(script.strip())

        self.assertEqual(resultado, {"abertura_acionada": True})
        self.assertEqual(self.conferencia, original)

    def test_rejeita_previa_de_outro_candidato(self):
        self.conferencia["detalhes"]["identificador_previa"] = (
            "FICTICIO_B"
        )

        with patch.object(
            busca,
            "executar_script_busca",
        ) as executar:
            with self.assertRaises(ValueError):
                busca.acionar_abertura_curriculo(
                    self.conferencia
                )

        executar.assert_not_called()

    def test_rejeita_acao_do_candidato_nao_reconhecida(self):
        self.conferencia["candidato"]["acao_detalhe"] = (
            "javascript:outraFuncao()"
        )

        with patch.object(
            busca,
            "executar_script_busca",
        ) as executar:
            with self.assertRaises(ValueError):
                busca.acionar_abertura_curriculo(
                    self.conferencia
                )

        executar.assert_not_called()

    def test_rejeita_resposta_sem_confirmacao(self):
        respostas = [
            None,
            {},
            {"abertura_acionada": False},
        ]

        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with patch.object(
                    busca,
                    "executar_script_busca",
                    return_value=resposta,
                ):
                    with self.assertRaises(RuntimeError):
                        busca.acionar_abertura_curriculo(
                            self.conferencia
                        )

    def test_timeout_nao_repete_abertura(self):
        with patch.object(
            busca,
            "executar_script_busca",
            side_effect=TimeoutError("Falha fictícia."),
        ) as executar:
            with self.assertRaises(TimeoutError):
                busca.acionar_abertura_curriculo(
                    self.conferencia
                )

        executar.assert_called_once()

    def test_erro_da_pagina_nao_repete_abertura(self):
        with patch.object(
            busca,
            "executar_script_busca",
            side_effect=RuntimeError("Painel alterado."),
        ) as executar:
            with self.assertRaises(RuntimeError):
                busca.acionar_abertura_curriculo(
                    self.conferencia
                )

        executar.assert_called_once()


if __name__ == "__main__":
    unittest.main()