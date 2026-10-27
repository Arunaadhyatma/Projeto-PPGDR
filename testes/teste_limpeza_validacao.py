import json
import tempfile
import unittest
from pathlib import Path

from coleta.limpeza_validacao import descartar_lote


class TestLimpezaValidacao(unittest.TestCase):

    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)

        self.pasta = Path(temporaria.name)
        self.lote_id = "a" * 32
        self.outro_id = "b" * 32

        self.original = self.pasta / f"lote_{self.lote_id}.json"
        self.revisao = self.pasta / (
            f"lote_{self.lote_id}_revisao_{'c' * 32}.json"
        )
        self.outro = self.pasta / f"lote_{self.outro_id}.json"

        self.gravar(self.original, self.lote_id)
        self.gravar(self.revisao, self.lote_id)
        self.gravar(self.outro, self.outro_id)

        self.csv = self.pasta / "formacao.csv"
        self.csv.write_text(
            "id_pesquisa,curso\nEGR_0001,Curso fictício\n",
            encoding="utf-8",
        )

    def gravar(self, caminho, lote_id):
        caminho.write_text(
            json.dumps({"conteudo": {"lote_id": lote_id}}),
            encoding="utf-8",
        )

    def test_remove_apenas_original_e_revisoes_do_lote(self):
        outro_original = self.outro.read_bytes()
        csv_original = self.csv.read_bytes()

        removidos = descartar_lote(self.original)

        self.assertEqual(removidos, 2)
        self.assertFalse(self.original.exists())
        self.assertFalse(self.revisao.exists())
        self.assertEqual(self.outro.read_bytes(), outro_original)
        self.assertEqual(self.csv.read_bytes(), csv_original)

    def test_identificador_divergente_impede_toda_exclusao(self):
        self.gravar(self.revisao, self.outro_id)

        with self.assertRaises(ValueError):
            descartar_lote(self.original)

        self.assertTrue(self.original.exists())
        self.assertTrue(self.revisao.exists())
        self.assertTrue(self.outro.exists())
        self.assertTrue(self.csv.exists())

    def test_json_invalido_impede_toda_exclusao(self):
        self.revisao.write_text("JSON inválido", encoding="utf-8")

        with self.assertRaises(json.JSONDecodeError):
            descartar_lote(self.original)

        self.assertTrue(self.original.exists())
        self.assertTrue(self.revisao.exists())
        self.assertTrue(self.outro.exists())

    def test_rejeita_revisao_como_pacote_original(self):
        with self.assertRaises(ValueError):
            descartar_lote(self.revisao)

        self.assertTrue(self.original.exists())
        self.assertTrue(self.revisao.exists())

    def test_rejeita_pacote_sem_identificador(self):
        self.original.write_text(
            json.dumps({"conteudo": {}}),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            descartar_lote(self.original)

        self.assertTrue(self.original.exists())
        self.assertTrue(self.revisao.exists())


if __name__ == "__main__":
    unittest.main()