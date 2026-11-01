import json
import unittest
from unittest.mock import MagicMock, patch

from coleta import busca_lattes as busca, cdp_lattes as cdp


class TestCliqueBuscar(unittest.TestCase):
    def setUp(self):
        self.aba = {"type": "page", "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
                    "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/page/ficticia"}
        self.socket = MagicMock()

    def avaliacao(self, valor):
        return json.dumps({"id": 1, "result": {"result": {"value": valor}}})

    def executar(self, respostas):
        self.socket.recv.side_effect = respostas
        with patch.object(cdp, "create_connection", return_value=self.socket), patch("builtins.print"):
            return busca.acionar_busca(self.aba, "Pessoa Fictícia")

    def enviados(self):
        return [json.loads(c.args[0]) for c in self.socket.send.call_args_list]

    def test_busca_envia_um_press_e_um_release(self):
        retorno = self.executar([
            self.avaliacao({"pronto_para_clique": True, "x": 40, "y": 50}),
            json.dumps({"id": 2, "result": {}}), json.dumps({"id": 3, "result": {}}),
        ])
        self.assertEqual(retorno, {"acionado": True})
        mensagens = self.enviados()
        self.assertEqual([x["method"] for x in mensagens],
                         ["Runtime.evaluate", "Input.dispatchMouseEvent", "Input.dispatchMouseEvent"])
        self.assertEqual([x["params"]["type"] for x in mensagens[1:]], ["mousePressed", "mouseReleased"])
        self.assertTrue(all(x["params"]["x"] == 40 and x["params"]["y"] == 50 for x in mensagens[1:]))
        self.socket.close.assert_called_once_with(timeout=0)

    def test_botao_encoberto_bloqueia_sem_eventos_de_mouse(self):
        with self.assertRaisesRegex(RuntimeError, "encoberto"):
            self.executar([self.avaliacao({"botao_encoberto": True})])
        self.assertEqual(len(self.enviados()), 1)
        self.socket.close.assert_called_once_with(timeout=0)

    def test_falha_da_conferencia_na_pagina_nao_clica(self):
        resposta = {"id": 1, "result": {"result": {}, "exceptionDetails": {"text": "Formulário divergente"}}}
        with self.assertRaises(RuntimeError):
            self.executar([json.dumps(resposta)])
        self.assertEqual(len(self.enviados()), 1)

    def test_coordenadas_invalidas_nao_enviam_mouse(self):
        with self.assertRaises(RuntimeError):
            self.executar([self.avaliacao({"pronto_para_clique": True, "x": -1, "y": 50})])
        self.assertEqual(len(self.enviados()), 1)

    def test_resposta_perdida_nao_repete_clique(self):
        resultado = self.executar([
            self.avaliacao({"pronto_para_clique": True, "x": 40, "y": 50}), TimeoutError(),
        ])
        self.assertEqual(resultado, {"acionamento_incerto": True})
        self.assertEqual(len(self.enviados()), 2)
        self.socket.close.assert_called_once_with(timeout=0)

    def test_fluxo_aguarda_resultados_depois_de_clique_incerto(self):
        from coleta import busca_assistida as fluxo
        leitura = {"resultados": []}
        with patch.object(fluxo,"preencher_nome_busca"),patch.object(fluxo,"definir_filtro_formacao"),patch.object(fluxo,"conferir_filtro_formacao"), \
             patch.object(busca, "executar_script_busca", side_effect=cdp.AcionamentoIncertoError) as executar, \
             patch.object(fluxo, "aguardar_resultados", return_value=leitura) as aguardar, \
             patch.object(fluxo, "selecionar_com_paginacao", return_value=(leitura, None)), \
             patch("builtins.print"):
            self.assertIsNone(fluxo.executar_busca_assistida("Pessoa Fictícia", aba_busca=self.aba))
        executar.assert_called_once()
        aguardar.assert_called_once_with("Pessoa Fictícia", aba_busca=self.aba)


if __name__ == "__main__":
    unittest.main()
