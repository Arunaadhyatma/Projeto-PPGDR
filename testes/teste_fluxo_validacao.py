import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from coleta import coletar_egressos as fluxo


class TestFluxoValidacao(unittest.TestCase):

    def test_gera_pacote_sem_preparar_identificadores_ou_salvar(self):
        curriculos = [{"referencia_ficticia": "curriculo_001"}]
        caminho = Path("pacote_ficticio.json")

        with patch.object(
            fluxo,
            "coletar_curriculos_abertos",
            return_value=curriculos,
        ) as coletar, patch.object(
            fluxo,
            "preparar_pacote_validacao",
            return_value=caminho,
        ) as gerar, patch.object(
            fluxo,
            "preparar_curriculos",
        ) as preparar, patch.object(
            fluxo,
            "salvar_curriculos",
        ) as salvar, patch.object(
            fluxo,
            "cadastrar_identificador",
        ) as cadastrar, patch.object(
            fluxo,
            "salvar_coleta",
        ) as persistir, patch(
            "builtins.input",
        ) as perguntar:
            saida = io.StringIO()

            with redirect_stdout(saida):
                fluxo.main()

        coletar.assert_called_once_with(incluir_html=True)
        gerar.assert_called_once_with(curriculos)

        preparar.assert_not_called()
        salvar.assert_not_called()
        cadastrar.assert_not_called()
        persistir.assert_not_called()
        perguntar.assert_not_called()

        self.assertIn("PENDENTE DE REVISÃO", saida.getvalue())
        self.assertIn(str(caminho.resolve()), saida.getvalue())

    def test_falha_na_extracao_nao_gera_pacote_nem_salva(self):
        with patch.object(
            fluxo,
            "coletar_curriculos_abertos",
            side_effect=RuntimeError("Falha fictícia."),
        ), patch.object(
            fluxo,
            "preparar_pacote_validacao",
        ) as gerar, patch.object(
            fluxo,
            "preparar_curriculos",
        ) as preparar, patch.object(
            fluxo,
            "salvar_curriculos",
        ) as salvar, patch(
            "builtins.input",
        ) as perguntar:
            saida = io.StringIO()

            with redirect_stdout(saida):
                fluxo.main()

        gerar.assert_not_called()
        preparar.assert_not_called()
        salvar.assert_not_called()
        perguntar.assert_not_called()

        self.assertIn(
            "Não foi possível gerar o pacote",
            saida.getvalue(),
        )
        self.assertNotIn("PENDENTE DE REVISÃO", saida.getvalue())

    def test_falha_na_geracao_do_pacote_nao_salva(self):
        with patch.object(
            fluxo,
            "coletar_curriculos_abertos",
            return_value=[{"referencia_ficticia": "curriculo_001"}],
        ), patch.object(
            fluxo,
            "preparar_pacote_validacao",
            side_effect=OSError("Falha fictícia de gravação."),
        ), patch.object(
            fluxo,
            "preparar_curriculos",
        ) as preparar, patch.object(
            fluxo,
            "salvar_curriculos",
        ) as salvar, patch(
            "builtins.input",
        ) as perguntar:
            saida = io.StringIO()

            with redirect_stdout(saida):
                fluxo.main()

        preparar.assert_not_called()
        salvar.assert_not_called()
        perguntar.assert_not_called()

        self.assertIn(
            "Não foi possível gerar o pacote",
            saida.getvalue(),
        )
        self.assertNotIn("PENDENTE DE REVISÃO", saida.getvalue())


if __name__ == "__main__":
    unittest.main()