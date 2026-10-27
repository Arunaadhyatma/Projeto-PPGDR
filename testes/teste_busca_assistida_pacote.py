import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from coleta import busca_assistida as fluxo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.validacao import calcular_hash


class TestBuscaAssistidaPacote(unittest.TestCase):

    def setUp(self):
        self.curriculo = {
            "id_lattes": "1234567890123456",
            "formacao": [],
            "atuacao_profissional": [],
            "atividades_profissionais": [],
            "producoes_academicas": [],
            "citacoes": [],
            "orientacoes": [],
            "premios_titulos": [],
            "resumo_curriculo": "Pesquisa educação.",
            "ultima_atualizacao_lattes": None,
            "html_validacao": '<p class="resumo">Pesquisa educação.</p>',
        }

    def test_opcao_gera_pacote_pendente_em_pasta_temporaria(self):
        with tempfile.TemporaryDirectory() as temporaria:
            pasta = Path(temporaria)

            def gerar(curriculos):
                return preparar_pacote_validacao(curriculos, pasta=pasta)

            saida = io.StringIO()

            with patch.object(
                fluxo, "executar_busca_assistida", return_value=self.curriculo
            ), patch.object(
                fluxo, "preparar_pacote_validacao", side_effect=gerar
            ) as preparar, redirect_stdout(saida):
                codigo = fluxo.main(["Pessoa Fictícia", "--gerar-pacote"])

            self.assertEqual(codigo, 0)
            preparar.assert_called_once_with([self.curriculo])
            arquivos = list(pasta.glob("lote_*.json"))
            self.assertEqual(len(arquivos), 1)
            pacote = json.loads(arquivos[0].read_text(encoding="utf-8"))
            self.assertEqual(pacote["parecer"]["estado"], "pendente")
            self.assertEqual(pacote["conteudo"]["erros_locais"], [])
            self.assertEqual(
                pacote["hash_conteudo"], calcular_hash(pacote["conteudo"])
            )
            item = pacote["conteudo"]["curriculos"][0]
            self.assertEqual(item["html"], self.curriculo["html_validacao"])
            self.assertEqual(item["dados"]["id_lattes"], self.curriculo["id_lattes"])
            self.assertIn("PENDENTE DE REVISÃO", saida.getvalue())
            self.assertNotIn("descartados ao encerrar", saida.getvalue())

    def test_sem_opcao_mantem_comportamento_em_memoria(self):
        with patch.object(
            fluxo, "executar_busca_assistida", return_value=self.curriculo
        ), patch.object(
            fluxo, "preparar_pacote_validacao"
        ) as preparar, redirect_stdout(io.StringIO()):
            codigo = fluxo.main(["Pessoa Fictícia"])

        self.assertEqual(codigo, 0)
        preparar.assert_not_called()

    def test_cancelamento_nao_gera_pacote(self):
        with patch.object(
            fluxo, "executar_busca_assistida", return_value=None
        ), patch.object(
            fluxo, "preparar_pacote_validacao"
        ) as preparar, redirect_stdout(io.StringIO()):
            codigo = fluxo.main(["Pessoa Fictícia", "--gerar-pacote"])

        self.assertEqual(codigo, 0)
        preparar.assert_not_called()

    def test_falha_na_busca_nao_gera_pacote(self):
        with patch.object(
            fluxo, "executar_busca_assistida", side_effect=RuntimeError()
        ), patch.object(
            fluxo, "preparar_pacote_validacao"
        ) as preparar, redirect_stdout(io.StringIO()):
            codigo = fluxo.main(["Pessoa Fictícia", "--gerar-pacote"])

        self.assertEqual(codigo, 1)
        preparar.assert_not_called()

    def test_falha_na_gravacao_nao_anuncia_pacote_pronto(self):
        saida = io.StringIO()
        with patch.object(
            fluxo, "executar_busca_assistida", return_value=self.curriculo
        ), patch.object(
            fluxo, "preparar_pacote_validacao", side_effect=OSError()
        ), redirect_stdout(saida):
            codigo = fluxo.main(["Pessoa Fictícia", "--gerar-pacote"])

        self.assertEqual(codigo, 1)
        self.assertNotIn("PENDENTE DE REVISÃO", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
