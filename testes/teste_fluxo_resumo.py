import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from coleta.coletar_egressos import (
    preparar_curriculos,
    mostrar_resumo,
    salvar_curriculos,
)


class TestFluxoResumo(unittest.TestCase):

    def test_resumo_atravessa_preparacao_e_salvamento(self):
        curriculo = {
            "id_lattes": "1234567890123456",
            "formacao": [],
            "atuacao_profissional": [],
            "atividades_profissionais": [],
            "producoes_academicas": [],
            "citacoes": [],
            "orientacoes": [],
            "premios_titulos": [],
            "resumo_curriculo": "Desenvolve pesquisas sobre educação.",
            "ultima_atualizacao_lattes": None,
        }

        with patch(
            "coleta.coletar_egressos.buscar_por_id_lattes",
            return_value={"id_pesquisa": "EGR_0001"},
        ):
            preparados = preparar_curriculos([curriculo])

        self.assertEqual(
            preparados[0]["resumo_curriculo"],
            curriculo["resumo_curriculo"],
        )

        saida = io.StringIO()
        with redirect_stdout(saida):
            mostrar_resumo(preparados)

        self.assertIn(
            "Resumo do currículo encontrado: Sim",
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

        identificador, dados = salvar_mock.call_args.args

        self.assertEqual(identificador, "EGR_0001")
        self.assertEqual(
            dados["resumo_curriculo"],
            curriculo["resumo_curriculo"],
        )
        self.assertNotIn("id_lattes", dados)


if __name__ == "__main__":
    unittest.main()