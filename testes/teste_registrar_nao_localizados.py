import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coleta.registrar_nao_localizados import registrar_nao_localizados


class TestRegistrarNaoLocalizados(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.pasta = Path(temporario.name)
        self.arquivo = self.pasta / "fila_candidatos_mestrado.json"
        self.fila = {"candidatos": [{"id_fila": "FICT_1", "nome_busca": "Pessoa Fictícia",
            "ano_defesa_informado": 2003, "nivel_formacao": "Mestrado", "status_coleta": "pendente"}]}
        self.arquivo.write_text(json.dumps(self.fila), encoding="utf-8")

    def executar(self):
        return registrar_nao_localizados("Mestrado", ["FICT_1"], data_busca="2026-01-01",
            observacao="Busca manual sem currículo correspondente.", pasta=self.pasta)

    def test_cancelar_preserva_bytes(self):
        antes = self.arquivo.read_bytes()
        with patch("builtins.input", return_value="N"), patch("builtins.print"):
            self.assertFalse(self.executar())
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_confirmar_atualiza_somente_fila(self):
        with patch("builtins.input", side_effect=["inválido", "S"]), patch("builtins.print"):
            self.assertTrue(self.executar())
        fila = json.loads(self.arquivo.read_text(encoding="utf-8"))
        self.assertEqual(fila["candidatos"][0]["status_coleta"], "nao_localizado")
        self.assertEqual(list(self.pasta.iterdir()), [self.arquivo])

    def test_mudanca_concorrente_nao_e_sobrescrita(self):
        alterado = b'{"candidatos": [], "alteracao": true}'
        def confirmar(_):
            self.arquivo.write_bytes(alterado)
            return "S"
        with patch("builtins.input", side_effect=confirmar), patch("builtins.print"), self.assertRaises(RuntimeError):
            self.executar()
        self.assertEqual(self.arquivo.read_bytes(), alterado)

    def test_nivel_divergente_bloqueia_antes_da_confirmacao(self):
        self.fila["candidatos"][0]["nivel_formacao"] = "Doutorado"
        self.arquivo.write_text(json.dumps(self.fila), encoding="utf-8")
        with patch("builtins.input") as confirmar, self.assertRaises(ValueError):
            self.executar()
        confirmar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
