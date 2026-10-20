import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from coleta.coletar_egressos import (
    preparar_curriculos,
    mostrar_resumo,
    salvar_curriculos,
)


class TestFluxoPremiosTitulos(unittest.TestCase):

    def test_premios_atravessam_preparacao_resumo_e_salvamento(self):
        premios = [{
            "ano": 2025,
            "premio_titulo": "Prêmio de Pesquisa",
            "instituicao_concedente": "Universidade Exemplo",
        }]

        curriculo = {
            "id_lattes": "1234567890123456",
            "formacao": [],
            "atuacao_profissional": [],
            "atividades_profissionais": [],
            "producoes_academicas": [],
            "citacoes": [],
            "orientacoes": [],
            "premios_titulos": premios,
            "resumo_curriculo": None,
            "ultima_atualizacao_lattes": None,
        }

        with patch(
            "coleta.coletar_egressos.buscar_por_id_lattes",
            return_value={"id_pesquisa": "EGR_0001"},
        ):
            preparados = preparar_curriculos([curriculo])

        self.assertEqual(preparados[0]["premios_titulos"], premios)

        saida = io.StringIO()
        with redirect_stdout(saida):
            mostrar_resumo(preparados)

        self.assertIn(
            "Prêmios e títulos encontrados: 1",
            saida.getvalue(),
        )

        with patch(
            "coleta.coletar_egressos.salvar_coleta"
        ) as salvar_mock:
            with patch(
                "coleta.coletar_egressos.cadastrar_identificador"
            ) as cadastrar_mock:
                salvar_curriculos(preparados)

        cadastrar_mock.assert_not_called()
        salvar_mock.assert_called_once()

        argumentos = salvar_mock.call_args.args
        self.assertEqual(argumentos[0], "EGR_0001")
        self.assertEqual(argumentos[1]["premios_titulos"], premios)
        self.assertNotIn("id_lattes", argumentos[1])


if __name__ == "__main__":
    unittest.main()