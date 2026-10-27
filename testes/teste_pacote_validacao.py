import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from coleta.pacote_validacao import (gerar_pacote_validacao, preparar_pacote_validacao)
from coleta.validacao import (
    ValidacaoPendenteError,
    calcular_hash,
    verificar_liberacao,
)


class TestPacoteValidacao(unittest.TestCase):

    def setUp(self):
        self.curriculos = [{
            "referencia": "curriculo_001",
            "dados": {
                "formacao": [],
                "resumo_curriculo": "Pesquisa educação e ciência.",
            },
            "html": (
                '<p class="resumo">'
                "Pesquisa educação e ciência."
                "</p>"
            ),
        }]

    def test_gera_pacote_pendente_com_dados_e_evidencias(self):
        with tempfile.TemporaryDirectory() as temporaria:
            pasta = Path(temporaria) / "validacao"

            caminho = gerar_pacote_validacao(
                self.curriculos,
                [],
                pasta=pasta,
            )

            pacote = json.loads(caminho.read_text(encoding="utf-8"))

            self.assertEqual(caminho.parent, pasta)
            self.assertEqual(
                pacote["conteudo"]["curriculos"],
                self.curriculos,
            )
            self.assertEqual(
                pacote["conteudo"]["erros_locais"],
                [],
            )
            self.assertEqual(
                pacote["hash_conteudo"],
                calcular_hash(pacote["conteudo"]),
            )
            self.assertEqual(pacote["parecer"]["estado"], "pendente")
            self.assertIsNone(pacote["parecer"]["hash_revisado"])

            with self.assertRaises(ValidacaoPendenteError):
                verificar_liberacao(
                    pacote["conteudo"],
                    pacote["conteudo"]["erros_locais"],
                    pacote["parecer"],
                )

    def test_preserva_erros_locais_no_pacote(self):
        with tempfile.TemporaryDirectory() as temporaria:
            erros = ["curriculo_001: campo obrigatório ausente."]

            caminho = gerar_pacote_validacao(
                self.curriculos,
                erros,
                pasta=Path(temporaria),
            )

            pacote = json.loads(caminho.read_text(encoding="utf-8"))

            self.assertEqual(
                pacote["conteudo"]["erros_locais"],
                erros,
            )

    def test_gera_arquivos_distintos_sem_sobrescrever(self):
        with tempfile.TemporaryDirectory() as temporaria:
            pasta = Path(temporaria)

            primeiro = gerar_pacote_validacao(
                self.curriculos, [], pasta=pasta,
            )
            original = primeiro.read_bytes()

            segundo = gerar_pacote_validacao(
                self.curriculos, [], pasta=pasta,
            )

            self.assertNotEqual(primeiro, segundo)
            self.assertTrue(segundo.exists())
            self.assertEqual(primeiro.read_bytes(), original)

    def test_alteracoes_em_evidencias_ou_erros_mudam_hash(self):
        with tempfile.TemporaryDirectory() as temporaria:
            caminho = gerar_pacote_validacao(
                self.curriculos,
                [],
                pasta=Path(temporaria),
            )

            pacote = json.loads(caminho.read_text(encoding="utf-8"))
            conteudo = pacote["conteudo"]
            hash_original = pacote["hash_conteudo"]

            conteudo["curriculos"][0]["html"] = "<p>Alterado</p>"

            self.assertNotEqual(
                calcular_hash(conteudo),
                hash_original,
            )

            hash_com_html_alterado = calcular_hash(conteudo)
            conteudo["erros_locais"].append("Erro fictício.")

            self.assertNotEqual(
                calcular_hash(conteudo),
                hash_com_html_alterado,
            )

class TestPreparacaoPacoteValidacao(unittest.TestCase):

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
            "ultima_atualizacao_lattes": "26/10/2026",
            "html_validacao": (
                '<p class="resumo">Pesquisa educação.</p>'
            ),
        }

    def test_organiza_pacote_sem_modificar_curriculo_original(self):
        original = deepcopy(self.curriculo)

        with tempfile.TemporaryDirectory() as temporaria:
            caminho = preparar_pacote_validacao(
                [self.curriculo],
                pasta=Path(temporaria),
            )

            pacote = json.loads(caminho.read_text(encoding="utf-8"))

        self.assertEqual(self.curriculo, original)
        self.assertEqual(pacote["conteudo"]["erros_locais"], [])
        self.assertEqual(pacote["parecer"]["estado"], "pendente")
        self.assertEqual(
            pacote["hash_conteudo"],
            calcular_hash(pacote["conteudo"]),
        )

        item = pacote["conteudo"]["curriculos"][0]

        self.assertEqual(item["referencia"], "curriculo_001")
        self.assertEqual(item["html"], original["html_validacao"])
        self.assertNotIn("html_validacao", item["dados"])

        dados_esperados = {
            campo: valor
            for campo, valor in original.items()
            if campo != "html_validacao"
        }

        self.assertEqual(item["dados"], dados_esperados)
        self.assertEqual(item["contagens"], {
            "formacao": 0,
            "atuacao_profissional": 0,
            "atividades_profissionais": 0,
            "producoes_academicas": 0,
            "citacoes": 0,
            "orientacoes": 0,
            "premios_titulos": 0,
        })

    def test_registra_erro_e_impede_liberacao_mesmo_com_aprovacao(self):
        del self.curriculo["citacoes"]

        with tempfile.TemporaryDirectory() as temporaria:
            caminho = preparar_pacote_validacao(
                [self.curriculo],
                pasta=Path(temporaria),
            )

            pacote = json.loads(caminho.read_text(encoding="utf-8"))

        conteudo = pacote["conteudo"]

        self.assertIn(
            "curriculo_001: campo citacoes ausente.",
            conteudo["erros_locais"],
        )

        parecer = {
            "estado": "aprovado",
            "hash_revisado": calcular_hash(conteudo),
        }

        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(
                conteudo,
                conteudo["erros_locais"],
                parecer,
            )

    def test_rejeita_lote_vazio_sem_criar_arquivos(self):
        with tempfile.TemporaryDirectory() as temporaria:
            pasta = Path(temporaria) / "validacao"

            with self.assertRaises(ValueError):
                preparar_pacote_validacao([], pasta=pasta)

            self.assertFalse(pasta.exists())


if __name__ == "__main__":
    unittest.main()