import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from coleta import coleta_lote_assistida as fluxo
from coleta.validacao import calcular_hash
from coleta.validacoes_locais import CAMPOS_LISTAS


class TestColetaLoteAssistida(unittest.TestCase):
    def setUp(self):
        self.lote = [
            {"id_fila": f"FILA_{i:04d}", "nivel_formacao": "Mestrado",
             "ano_defesa_informado": 2010, "nome_busca": f"Pessoa Fictícia {i}",
             "status_coleta": "pendente"}
            for i in (1, 2, 3)
        ]

    def curriculo(self, numero):
        return {
            **{campo: [] for campo in CAMPOS_LISTAS},
            "id_lattes": f"{numero:016d}",
            "resumo_curriculo": None,
            "ultima_atualizacao_lattes": None,
            "html_validacao": "<p>Conteúdo fictício</p>",
        }

    def executar(self, resultados, *, preparacoes=None, decisoes=None):
        original = deepcopy(self.lote)
        with tempfile.TemporaryDirectory() as pasta:
            with patch.object(fluxo, "executar_busca_assistida", side_effect=resultados), \
                 patch("builtins.input", side_effect=decisoes or ["e"]), \
                 patch.object(fluxo, "preparar_nova_consulta", side_effect=preparacoes):
                caminho = fluxo.executar_lote(self.lote, pasta=Path(pasta))
            pacote = json.loads(caminho.read_text(encoding="utf-8")) if caminho else None
            arquivos = list(Path(pasta).iterdir())
            self.assertEqual(len(arquivos), 1 if pacote else 0)
        self.assertEqual(self.lote, original)
        if pacote:
            self.assertEqual(pacote["hash_conteudo"], calcular_hash(pacote["conteudo"]))
            self.assertEqual(pacote["parecer"]["estado"], "pendente")
        return pacote

    def test_completo_gera_um_pacote_com_origem_e_sem_modificar_fila(self):
        pacote = self.executar([self.curriculo(i) for i in (1, 2, 3)])
        conteudo = pacote["conteudo"]
        self.assertEqual(conteudo["erros_locais"], [])
        self.assertTrue(conteudo["contexto_lote"]["completo"])
        self.assertEqual(conteudo["contexto_lote"]["total_extraido"], 3)
        self.assertEqual(conteudo["curriculos"][0]["dados"]["origem_fila"]["id_fila"], "FILA_0001")

    def test_falha_preserva_primeiro_e_identifica_pendentes(self):
        pacote = self.executar([self.curriculo(1), RuntimeError("falha fictícia")])
        contexto = pacote["conteudo"]["contexto_lote"]
        self.assertFalse(contexto["completo"])
        self.assertEqual(contexto["total_planejado"], 3)
        self.assertEqual(contexto["total_extraido"], 1)
        self.assertEqual([x["estado"] for x in contexto["selecionados"]],
                         ["extraido", "nao_concluido", "pendente"])

    def test_cancelamento_entre_pessoas_preserva_primeiro(self):
        pacote = self.executar([self.curriculo(1)], preparacoes=[None, KeyboardInterrupt()])
        self.assertEqual(len(pacote["conteudo"]["curriculos"]), 1)
        self.assertFalse(pacote["conteudo"]["contexto_lote"]["completo"])

    def test_ctrl_c_preserva_primeiro(self):
        pacote = self.executar([self.curriculo(1), KeyboardInterrupt()])
        self.assertEqual(pacote["conteudo"]["contexto_lote"]["motivo_interrupcao"],
                         "interrompido_pelo_usuario")

    def test_nenhuma_extracao_nao_cria_pacote(self):
        self.assertIsNone(self.executar([None]))

    def test_pular_primeira_continua_demais_e_mantem_lote_parcial(self):
        pacote = self.executar([None, self.curriculo(2), self.curriculo(3)], decisoes=["p"])
        contexto = pacote["conteudo"]["contexto_lote"]
        self.assertFalse(contexto["completo"])
        self.assertEqual(contexto["total_extraido"], 2)
        self.assertEqual(contexto["selecionados"][0]["estado"], "pulado_sem_extracao")
        self.assertEqual(contexto["selecionados"][1]["referencia"], "curriculo_001")

    def test_opcao_invalida_nao_pula_sem_confirmacao(self):
        pacote = self.executar([None, self.curriculo(2), self.curriculo(3)], decisoes=["x", "p"])
        self.assertEqual(pacote["conteudo"]["contexto_lote"]["total_extraido"], 2)

    def test_pular_todas_nao_gera_pacote_vazio(self):
        self.assertIsNone(self.executar([None, None, None], decisoes=["p", "p", "p"]))

    def test_mesmo_curriculo_duas_vezes_interrompe_sem_duplicar(self):
        pacote = self.executar([self.curriculo(1), self.curriculo(1)])
        self.assertEqual(len(pacote["conteudo"]["curriculos"]), 1)
        self.assertFalse(pacote["conteudo"]["contexto_lote"]["completo"])

    def test_contexto_incluido_no_hash(self):
        pacote = self.executar([self.curriculo(1), None])
        pacote["conteudo"]["contexto_lote"]["completo"] = True
        self.assertNotEqual(pacote["hash_conteudo"], calcular_hash(pacote["conteudo"]))

    def test_lote_vazio_nao_inicia_busca(self):
        with patch.object(fluxo, "executar_busca_assistida") as busca:
            self.assertIsNone(fluxo.executar_lote([]))
            busca.assert_not_called()

    def test_lote_completo_nao_pede_enter_entre_pessoas(self):
        with patch('builtins.input', side_effect=AssertionError('Nenhuma pausa esperada')):
            # O helper normalmente simula decisões de pular; aqui exercita o
            # fluxo completo diretamente para detectar qualquer input novo.
            with tempfile.TemporaryDirectory() as pasta, \
                 patch.object(fluxo,'preparar_nova_consulta'), \
                 patch.object(fluxo,'executar_busca_assistida',side_effect=[self.curriculo(i) for i in (1,2,3)]):
                caminho=fluxo.executar_lote(self.lote,pasta=Path(pasta))
                self.assertIsNotNone(caminho)

    def test_fechamento_nao_confirmado_preserva_extracao_e_nao_busca_proxima(self):
        curriculo = {**self.curriculo(1), '_fechamento_pendente': True}
        pacote = self.executar([curriculo])
        self.assertEqual(len(pacote['conteudo']['curriculos']), 1)
        self.assertNotIn('_fechamento_pendente', pacote['conteudo']['curriculos'][0]['dados'])
        self.assertEqual(pacote['conteudo']['contexto_lote']['motivo_interrupcao'],
                         'fechamento_da_aba_nao_confirmado')


if __name__ == "__main__":
    unittest.main()
