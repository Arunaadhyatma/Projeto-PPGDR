from testes.populacao_ficticia import formacao_elegivel
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, call, patch

from coleta import busca_assistida as fluxo


class TestBuscaAssistida(unittest.TestCase):

    def setUp(self):
        nomes = (
            "localizar_aba_busca", "preencher_nome_busca", "acionar_busca",
            "aguardar_usuario", "aguardar_resultados",
            "confirmar_candidato", "abrir_detalhes_candidato",
            "aguardar_detalhes_candidato", "capturar_ids_curriculos",
            "acionar_abertura_curriculo", "aguardar_curriculo_confirmado",
            "fechar_aba_extraida",
            "aguardar_previa_candidato", "confirmar_resumo_candidato",
        )
        self.mocks = {nome: Mock() for nome in nomes}
        substituicao = patch.multiple(fluxo, **self.mocks)
        substituicao.start()
        self.addCleanup(substituicao.stop)

        self.aba = {"id": "busca_ficticia"}
        self.leitura = {"resultados": [{"nome": "Pessoa Exemplo"}]}
        self.escolhido = {"nome": "Pessoa Exemplo"}
        self.conferencia = {"referencia_ficticia": "painel"}
        self.ids = {"aba_antiga"}
        self.nova = {"id": "aba_nova"}
        self.curriculo = {"resumo_curriculo": "Texto fictício.", "formacao": [formacao_elegivel()]}

        self.mocks["localizar_aba_busca"].return_value = self.aba
        self.mocks["aguardar_usuario"].return_value = True
        self.mocks["aguardar_resultados"].return_value = self.leitura
        self.mocks["confirmar_candidato"].return_value = self.escolhido
        self.mocks["aguardar_detalhes_candidato"].return_value = self.conferencia
        self.mocks["confirmar_resumo_candidato"].return_value = True
        self.mocks["capturar_ids_curriculos"].return_value = self.ids
        self.mocks["aguardar_curriculo_confirmado"].return_value = (self.nova, self.curriculo)

    def executar(self):
        with redirect_stdout(io.StringIO()):
            return fluxo.executar_busca_assistida("  Pessoa   Exemplo  ")

    def test_captura_antes_da_abertura_e_extrai_somente_nova_aba(self):
        ordem = Mock()
        for nome in (
            "capturar_ids_curriculos",
            "acionar_abertura_curriculo",
            "aguardar_curriculo_confirmado",
            "fechar_aba_extraida",
        ):
            ordem.attach_mock(self.mocks[nome], nome)

        resultado = self.executar()

        self.assertEqual(resultado, self.curriculo)
        self.mocks["preencher_nome_busca"].assert_called_once_with(
            self.aba, "Pessoa Exemplo"
        )
        self.mocks["acionar_busca"].assert_called_once_with(
            self.aba, "Pessoa Exemplo"
        )
        self.assertEqual(ordem.mock_calls, [
            call.capturar_ids_curriculos(),
            call.acionar_abertura_curriculo(self.conferencia),
            call.aguardar_curriculo_confirmado(self.ids, self.escolhido),
            call.fechar_aba_extraida(self.nova, self.ids, self.curriculo),
        ])

    def test_timeout_dos_resultados_nao_abre_detalhes(self):
        self.mocks["aguardar_resultados"].side_effect = RuntimeError('Prazo esgotado')
        with self.assertRaises(RuntimeError):self.executar()
        self.mocks["abrir_detalhes_candidato"].assert_not_called()
        self.mocks["aguardar_curriculo_confirmado"].assert_not_called()

    def test_sem_candidato_confirmado_nao_abre_detalhes(self):
        self.mocks["confirmar_candidato"].return_value = None
        self.assertIsNone(self.executar())
        self.mocks["abrir_detalhes_candidato"].assert_not_called()
        self.mocks["acionar_abertura_curriculo"].assert_not_called()

    def test_timeout_no_painel_nao_abre_curriculo(self):
        self.mocks["aguardar_detalhes_candidato"].side_effect = RuntimeError('Prazo esgotado')
        with self.assertRaises(RuntimeError):self.executar()
        self.mocks["acionar_abertura_curriculo"].assert_not_called()
        self.mocks["aguardar_curriculo_confirmado"].assert_not_called()

    def test_timeout_apos_abertura_nao_fecha_aba(self):
        self.mocks["aguardar_curriculo_confirmado"].side_effect = RuntimeError('Prazo esgotado')
        with self.assertRaises(RuntimeError):self.executar()
        self.mocks["acionar_abertura_curriculo"].assert_called_once()
        self.mocks["fechar_aba_extraida"].assert_not_called()

    def test_sem_nova_aba_nao_extrai_ou_escolhe_aba_antiga(self):
        self.mocks["aguardar_curriculo_confirmado"].side_effect = RuntimeError('Nenhuma aba nova')
        with self.assertRaises(RuntimeError):
            self.executar()
        self.mocks["fechar_aba_extraida"].assert_not_called()

    def test_falha_na_abertura_nao_repete_clique(self):
        self.mocks["acionar_abertura_curriculo"].side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.executar()
        self.mocks["acionar_abertura_curriculo"].assert_called_once()
        self.mocks["aguardar_curriculo_confirmado"].assert_not_called()

    def test_nome_vazio_nao_inicia_busca(self):
        with self.assertRaises(ValueError):
            fluxo.executar_busca_assistida("   ")
        self.mocks["localizar_aba_busca"].assert_not_called()

    def test_falha_na_extracao_nao_fecha_aba(self):
        self.mocks['aguardar_curriculo_confirmado'].side_effect = RuntimeError('Falha fictícia')
        with self.assertRaises(RuntimeError):self.executar()
        self.mocks['fechar_aba_extraida'].assert_not_called()

    def test_falha_no_fechamento_preserva_dados_e_sinaliza_interrupcao(self):
        self.mocks['fechar_aba_extraida'].side_effect = RuntimeError('Falha fictícia')
        resultado = self.executar()
        self.assertEqual(resultado['resumo_curriculo'], self.curriculo['resumo_curriculo'])
        self.assertTrue(resultado['_fechamento_pendente'])


if __name__ == "__main__":
    unittest.main()
