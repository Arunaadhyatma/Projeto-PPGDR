import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coleta import reprocessar_pacote as fluxo
from coleta.validacao import calcular_hash


class TestReprocessarPacote(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.pasta = Path(self.temporario.name)
        self.caminho = self.pasta / "original.json"
        self.html = '<h2 class="nome">Pessoa Fictícia</h2><p>ID Lattes: 1234567890123456</p>'
        self.conteudo = {"versao": 1, "curriculos": [{
            "referencia": "curriculo_001", "html": self.html,
            "dados": {"id_lattes": "1234567890123456", "formacao": [{"curso": "Lic"}],
                      "origem_fila": {"id_fila": "FICTICIO"}},
        }], "contexto_lote": {"completo": False}, "erros_locais": ["erro antigo"]}

    def gravar(self):
        self.caminho.write_text(json.dumps({"conteudo": self.conteudo,
            "hash_conteudo": calcular_hash(self.conteudo),
            "parecer": {"estado": "aprovado"}}), encoding="utf-8")

    def test_reextrai_mesmo_html_preserva_origem_e_original(self):
        self.gravar()
        original = self.caminho.read_bytes()
        with patch.object(fluxo, "processar_html_curriculo", return_value={"formacao": [{"curso": "Lic.Plena"}]}), patch.object(fluxo, "preparar_pacote_validacao") as gerar:
            fluxo.reprocessar_pacote(self.caminho)
        dados = gerar.call_args.args[0][0]
        self.assertEqual(dados["formacao"][0]["curso"], "Lic.Plena")
        self.assertEqual(dados["html_validacao"], self.html)
        self.assertEqual(dados["origem_fila"], {"id_fila": "FICTICIO"})
        self.assertEqual(gerar.call_args.kwargs["contexto_lote"], {"completo": False})
        self.assertEqual(self.caminho.read_bytes(), original)

    def test_novo_pacote_recalcula_erros_hash_e_exige_revisao(self):
        self.gravar()
        novo = fluxo.reprocessar_pacote(self.caminho)
        pacote = json.loads(novo.read_text(encoding="utf-8"))
        self.assertNotEqual(novo, self.caminho)
        self.assertEqual(pacote["parecer"]["estado"], "pendente")
        self.assertEqual(pacote["hash_conteudo"], calcular_hash(pacote["conteudo"]))
        self.assertNotIn("erro antigo", pacote["conteudo"]["erros_locais"])

    def test_hash_incorreto_bloqueia_antes_dos_parsers(self):
        self.gravar()
        pacote = json.loads(self.caminho.read_text(encoding="utf-8"))
        pacote["conteudo"]["versao"] = 2
        self.caminho.write_text(json.dumps(pacote), encoding="utf-8")
        with patch.object(fluxo, "processar_html_curriculo") as extrair, self.assertRaises(ValueError):
            fluxo.reprocessar_pacote(self.caminho)
        extrair.assert_not_called()

    def test_identidade_divergente_bloqueia(self):
        self.conteudo["curriculos"][0]["dados"]["id_lattes"] = "9999999999999999"
        self.gravar()
        with self.assertRaises(ValueError):
            fluxo.reprocessar_pacote(self.caminho)
        self.assertEqual(len(list(self.pasta.glob("*.json"))), 1)

    def test_html_ausente_bloqueia(self):
        self.conteudo["curriculos"][0]["html"] = None
        self.gravar()
        with self.assertRaises(ValueError):
            fluxo.reprocessar_pacote(self.caminho)

    def test_falha_no_segundo_item_nao_gera_pacote_parcial(self):
        self.conteudo["curriculos"].append({"referencia": "curriculo_002", "html": "", "dados": {}})
        self.gravar()
        with patch.object(fluxo, "preparar_pacote_validacao") as gerar, self.assertRaises(ValueError):
            fluxo.reprocessar_pacote(self.caminho)
        gerar.assert_not_called()

    def test_cruzamento_automatico_e_revalidado(self):
        self.conteudo["curriculos"][0]["dados"]["selecao_automatica"] = {"criterios": {"ano_conclusao": 2003}}
        self.gravar()
        with patch.object(fluxo, "validar_formacao_automatica", side_effect=RuntimeError("Divergência")) as validar, patch.object(fluxo, "preparar_pacote_validacao") as gerar, self.assertRaises(RuntimeError):
            fluxo.reprocessar_pacote(self.caminho)
        validar.assert_called_once()
        gerar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
