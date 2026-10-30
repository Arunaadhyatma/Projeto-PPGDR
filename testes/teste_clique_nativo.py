import json
import unittest
from unittest.mock import MagicMock, patch

from coleta import cdp_lattes as cdp, busca_lattes as busca


class TestCliqueNativo(unittest.TestCase):
    def setUp(self):
        self.aba = {"type": "page", "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
                    "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/page/ficticia"}
        self.socket = MagicMock()
        self.socket.recv.side_effect = [
            json.dumps({"id": 1, "result": {"result": {"value": {"pronto_para_clique": True, "x": 50, "y": 75}}}}),
            json.dumps({"id": 2, "result": {}}), json.dumps({"id": 3, "result": {}})]

    def executar(self):
        with patch.object(cdp, "create_connection", return_value=self.socket):
            return cdp.executar_script_busca(self.aba, "script fictício", clique_nativo=True)

    def test_envia_um_press_e_um_release(self):
        self.assertEqual(self.executar(), {"abertura_acionada": True})
        enviados = [json.loads(c.args[0]) for c in self.socket.send.call_args_list]
        self.assertEqual([x["method"] for x in enviados], ["Runtime.evaluate", "Input.dispatchMouseEvent", "Input.dispatchMouseEvent"])
        self.assertEqual([x["params"]["type"] for x in enviados[1:]], ["mousePressed", "mouseReleased"])
        self.socket.close.assert_called_once()

    def test_sem_prontidao_nao_envia_mouse(self):
        self.socket.recv.side_effect = [json.dumps({"id": 1, "result": {"result": {"value": {"previa_carregando": True}}}})]
        self.assertEqual(self.executar(), {"previa_carregando": True})
        self.assertEqual(self.socket.send.call_count, 1)

    def test_resposta_perdida_nao_repete_evento(self):
        primeira = self.socket.recv.side_effect
        self.socket.recv.side_effect = [json.dumps({"id": 1, "result": {"result": {"value": {
            "pronto_para_clique": True, "x": 50, "y": 75}}}}), TimeoutError()]
        with self.assertRaises(cdp.AcionamentoIncertoError):
            self.executar()
        self.assertEqual(self.socket.send.call_count, 2)

    def test_coordenada_invalida_nao_clica(self):
        for x in (None, True, -1, float("inf"), "50"):
            with self.subTest(x=x):
                self.socket.send.reset_mock()
                self.socket.recv.side_effect = [json.dumps({"id": 1, "result": {"result": {"value": {
                    "pronto_para_clique": True, "x": x, "y": 75}}}})]
                with self.assertRaises(RuntimeError):
                    self.executar()
                self.assertEqual(self.socket.send.call_count, 1)

    def test_eventos_intercalados_nao_repetem_clique(self):
        self.socket.recv.side_effect = [
            json.dumps({"id": 1, "result": {"result": {"value": {"pronto_para_clique": True, "x": 50, "y": 75}}}}),
            json.dumps({"method": "Page.frameNavigated"}), json.dumps({"id": 2, "result": {}}),
            json.dumps({"method": "Page.windowOpen"}), json.dumps({"id": 3, "result": {}})]
        self.assertEqual(self.executar(), {"abertura_acionada": True})
        self.assertEqual(self.socket.send.call_count, 3)

    def conferencia(self):
        return {"aba": self.aba, "candidato": {"acao_detalhe": "javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"},
                "detalhes": {"identificador_previa": "K_FICTICIO"}}

    def test_abertura_incerta_vai_para_observacao(self):
        with patch.object(busca, "executar_script_busca", side_effect=cdp.AcionamentoIncertoError) as executar:
            self.assertEqual(busca.acionar_abertura_curriculo(self.conferencia()), {"abertura_incerta": True})
            executar.assert_called_once()

    def test_botao_encoberto_nao_e_clicado(self):
        with patch.object(busca, "executar_script_busca", return_value={"botao_encoberto": True}) as executar:
            with self.assertRaisesRegex(RuntimeError, "encoberto"):
                busca.acionar_abertura_curriculo(self.conferencia())
            executar.assert_called_once()

    def test_script_confere_funcao_interna_e_visibilidade_sem_click_sintetico(self):
        with patch.object(busca, "executar_script_busca", return_value={"abertura_acionada": True}) as executar:
            busca.acionar_abertura_curriculo(self.conferencia())
        script = executar.call_args.args[1]
        self.assertIn("contentWindow.abreCV", script)
        self.assertIn("elementFromPoint", script)
        self.assertNotIn("botao.click()", script)
        self.assertTrue(executar.call_args.kwargs["clique_nativo"])


if __name__ == "__main__":
    unittest.main()
