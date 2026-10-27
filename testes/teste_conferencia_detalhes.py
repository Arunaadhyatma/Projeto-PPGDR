import unittest
from copy import deepcopy
from unittest.mock import patch

from coleta import busca_lattes as busca


def html_painel(identificador):
    return f"""
    <div class="moldal">
        <iframe class="iframe-modal"
                src="/buscatextual/preview.do?metodo=apresentar&amp;id={identificador}">
        </iframe>
        <a id="idbtnabrircurriculo">Abrir Currículo</a>
    </div>
    """


class TestConferenciaDetalhes(unittest.TestCase):

    def setUp(self):
        self.candidato = {
            "posicao": 1,
            "nome": "Pessoa Exemplo",
            "descricao": "Doutorado em Desenvolvimento Regional.",
            "acao_detalhe": (
                "javascript:abreDetalhe('FICTICIO_A','Pessoa_Exemplo',123,)"
            ),
        }

        self.leitura = {
            "aba": {"id": "aba_ficticia"},
            "resultados": [deepcopy(self.candidato)],
        }

        self.atual = {
            "aba": {"id": "aba_ficticia"},
            "html": html_painel("FICTICIO_A"),
            "resultados": deepcopy(self.leitura["resultados"]),
        }

    def test_confirma_painel_correspondente_sem_modificar_leitura(self):
        original = deepcopy(self.leitura)

        with patch.object(
            busca,
            "ler_resultados_busca",
            return_value=self.atual,
        ) as ler:
            conferencia = busca.conferir_detalhes_candidato(
                self.leitura,
                self.candidato,
            )

        ler.assert_called_once_with(self.leitura["aba"])
        self.assertEqual(self.leitura, original)

        self.assertEqual(
            conferencia["detalhes"]["identificador_previa"],
            "FICTICIO_A",
        )
        self.assertEqual(conferencia["html"], self.atual["html"])
        self.assertEqual(conferencia["candidato"], self.candidato)

        conferencia["candidato"]["nome"] = "Nome alterado no teste"
        self.assertEqual(self.candidato["nome"], "Pessoa Exemplo")

    def test_rejeita_painel_de_outro_candidato(self):
        self.atual["html"] = html_painel("FICTICIO_B")

        with patch.object(
            busca,
            "ler_resultados_busca",
            return_value=self.atual,
        ):
            with self.assertRaises(RuntimeError):
                busca.conferir_detalhes_candidato(
                    self.leitura,
                    self.candidato,
                )

    def test_rejeita_resultados_modificados(self):
        self.atual["resultados"][0]["descricao"] = "Outra descrição."

        with patch.object(
            busca,
            "ler_resultados_busca",
            return_value=self.atual,
        ):
            with self.assertRaises(RuntimeError):
                busca.conferir_detalhes_candidato(
                    self.leitura,
                    self.candidato,
                )

    def test_rejeita_painel_ausente(self):
        self.atual["html"] = "<html></html>"

        with patch.object(
            busca,
            "ler_resultados_busca",
            return_value=self.atual,
        ):
            with self.assertRaises(RuntimeError):
                busca.conferir_detalhes_candidato(
                    self.leitura,
                    self.candidato,
                )

    def test_rejeita_candidato_fora_da_leitura(self):
        outro = {
            **self.candidato,
            "acao_detalhe": "javascript:abreDetalhe('FICTICIO_B')",
        }

        with patch.object(
            busca,
            "ler_resultados_busca",
        ) as ler:
            with self.assertRaises(ValueError):
                busca.conferir_detalhes_candidato(
                    self.leitura,
                    outro,
                )

        ler.assert_not_called()

    def test_rejeita_acao_nao_reconhecida(self):
        self.candidato["acao_detalhe"] = "javascript:outraFuncao()"
        self.leitura["resultados"] = [deepcopy(self.candidato)]

        with patch.object(
            busca,
            "ler_resultados_busca",
        ) as ler:
            with self.assertRaises(ValueError):
                busca.conferir_detalhes_candidato(
                    self.leitura,
                    self.candidato,
                )

        ler.assert_not_called()


if __name__ == "__main__":
    unittest.main()