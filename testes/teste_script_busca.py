import json
import unittest
from unittest.mock import MagicMock, patch

from coleta import cdp_lattes


class TestScriptBusca(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
            "webSocketDebuggerUrl": (
                "ws://127.0.0.1:9222/devtools/page/aba_ficticia"
            ),
        }

        self.conexao = MagicMock()

        conexao_patch = patch.object(
            cdp_lattes,
            "create_connection",
            return_value=self.conexao,
        )
        self.conectar = conexao_patch.start()
        self.addCleanup(conexao_patch.stop)

        tempo_patch = patch.object(
            cdp_lattes.time,
            "monotonic",
            return_value=0,
        )
        self.tempo = tempo_patch.start()
        self.addCleanup(tempo_patch.stop)

    def resposta(self, valor):
        return json.dumps({
            "id": 1,
            "result": {
                "result": {
                    "type": "object",
                    "value": valor,
                }
            },
        })

    def test_executa_e_devolve_resultado(self):
        self.conexao.recv.return_value = self.resposta({"ok": True})

        resultado = cdp_lattes.executar_script_busca(
            self.aba,
            "({ok: true})",
        )

        self.assertEqual(resultado, {"ok": True})

        enviado = json.loads(
            self.conexao.send.call_args.args[0]
        )

        self.assertEqual(enviado["method"], "Runtime.evaluate")
        self.assertEqual(
            enviado["params"]["expression"],
            "({ok: true})",
        )
        self.assertTrue(enviado["params"]["userGesture"])
        self.assertTrue(enviado["params"]["returnByValue"])
        self.assertGreater(enviado["params"]["timeout"], 0)
        self.conexao.close.assert_called_once_with(timeout=0)

    def test_ignora_eventos_antes_da_resposta(self):
        self.conexao.recv.side_effect = [
            json.dumps({"method": "Runtime.consoleAPICalled"}),
            self.resposta({"ok": True}),
        ]

        resultado = cdp_lattes.executar_script_busca(
            self.aba,
            "({ok: true})",
        )

        self.assertEqual(resultado, {"ok": True})
        self.assertEqual(self.conexao.recv.call_count, 2)
        self.conexao.close.assert_called_once_with(timeout=0)

    def test_erro_cdp_fecha_conexao(self):
        self.conexao.recv.return_value = json.dumps({
            "id": 1,
            "error": {"message": "Falha fictícia"},
        })

        with self.assertRaises(RuntimeError):
            cdp_lattes.executar_script_busca(self.aba, "1")

        self.conexao.close.assert_called_once_with(timeout=0)

    def test_excecao_na_pagina_fecha_conexao(self):
        self.conexao.recv.return_value = json.dumps({
            "id": 1,
            "result": {
                "result": {"type": "object"},
                "exceptionDetails": {"text": "Falha fictícia"},
            },
        })

        with self.assertRaises(RuntimeError):
            cdp_lattes.executar_script_busca(self.aba, "1")

        self.conexao.close.assert_called_once_with(timeout=0)

    def test_excecao_na_pagina_informa_o_motivo_sem_o_rastro(self):
        self.conexao.recv.return_value = json.dumps({
            "id": 1,
            "result": {
                "result": {"type": "object"},
                "exceptionDetails": {"text": "Uncaught", "exception": {
                    "description": "Error: A prévia não é inequívoca.\n    at <anonymous>:3:9"}},
            },
        })

        with self.assertRaises(RuntimeError) as contexto:
            cdp_lattes.executar_script_busca(self.aba, "1")

        self.assertIn("A prévia não é inequívoca", str(contexto.exception))
        self.assertNotIn("anonymous", str(contexto.exception))

    def test_rejeita_resultado_sem_valor(self):
        self.conexao.recv.return_value = json.dumps({
            "id": 1,
            "result": {"result": {"type": "undefined"}},
        })

        with self.assertRaises(RuntimeError):
            cdp_lattes.executar_script_busca(self.aba, "1")

        self.conexao.close.assert_called_once_with(timeout=0)

    def test_timeout_na_leitura_fecha_conexao(self):
        self.conexao.recv.side_effect = TimeoutError(
            "Tempo fictício esgotado."
        )

        with self.assertRaises(TimeoutError):
            cdp_lattes.executar_script_busca(self.aba, "1")

        self.conexao.close.assert_called_once_with(timeout=0)

    def test_respeita_limite_total_de_tempo(self):
        self.tempo.side_effect = [0, 1, 11]

        with self.assertRaises(TimeoutError):
            cdp_lattes.executar_script_busca(
                self.aba,
                "1",
                timeout=10,
            )

        self.conexao.recv.assert_not_called()
        self.conexao.close.assert_called_once_with(timeout=0)

    def test_rejeita_aba_fora_da_busca(self):
        for url in (
            "https://example.org/",
            "https://buscatextual.cnpq.br/buscatextual/visualizacv.do",
        ):
            with self.subTest(url=url):
                aba = {**self.aba, "url": url}

                with self.assertRaises(ValueError):
                    cdp_lattes.executar_script_busca(aba, "1")

        self.conectar.assert_not_called()

    def test_rejeita_websocket_externo(self):
        aba = {
            **self.aba,
            "webSocketDebuggerUrl": "ws://example.org:9222/aba",
        }

        with self.assertRaises(RuntimeError):
            cdp_lattes.executar_script_busca(aba, "1")

        self.conectar.assert_not_called()

    def test_rejeita_script_vazio_e_tempo_invalido(self):
        with self.assertRaises(ValueError):
            cdp_lattes.executar_script_busca(self.aba, "   ")

        with self.assertRaises(ValueError):
            cdp_lattes.executar_script_busca(
                self.aba,
                "1",
                timeout=0,
            )

        self.conectar.assert_not_called()


if __name__ == "__main__":
    unittest.main()