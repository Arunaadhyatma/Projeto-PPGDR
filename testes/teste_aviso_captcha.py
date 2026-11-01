import contextlib
import io
import sys
import unittest
from unittest.mock import MagicMock, patch

from coleta import aviso_operador
from coleta import espera_resultados as fluxo
from coleta.estado_pagina import EstadoColetaError


class RelogioFalso:
    """Tempo simulado: dormir apenas avança o relógio, sem esperar de verdade."""

    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, segundos):
        self.t += segundos


class TestAvisoDeCaptcha(unittest.TestCase):
    def executar(self, *, chegada=None, estado_ate=None, estados=None, com_aba=True, **opcoes):
        """Roda aguardar_resultados com relógio simulado.

        chegada: instante em que os resultados passam a existir (None = nunca).
        estados: função(t) -> estado observado na página.
        Devolve (resultado ou exceção, relógio, lista de avisos).
        """
        relogio = RelogioFalso()
        avisos = []

        def localizar():
            if chegada is not None and relogio.t >= chegada:
                return {"html": "", "resultados": []}
            raise fluxo.ResultadosIndisponiveisError()

        def observar(aba):
            return estados(relogio.t)

        saida = io.StringIO()
        with patch.object(fluxo.time, "monotonic", relogio.monotonic), \
             patch.object(fluxo.time, "sleep", relogio.sleep), \
             patch.object(fluxo, "localizar_resultados_busca", localizar), \
             patch.object(fluxo, "observar_pagina", observar), \
             patch.object(fluxo, "conferir_resultados_carregados",
                          return_value={"quantidade": 1, "pagina": 1}), \
             patch.object(fluxo.aviso_operador, "avisar", side_effect=avisos.append), \
             contextlib.redirect_stdout(saida):
            try:
                desfecho = fluxo.aguardar_resultados(
                    "Pessoa Fictícia", aba_busca=object() if com_aba else None, **opcoes)
            except EstadoColetaError as erro:
                desfecho = erro
        return desfecho, relogio, avisos

    def test_captcha_visivel_suspende_o_prazo_ate_ser_resolvido(self):
        desfecho, relogio, avisos = self.executar(
            chegada=300, estados=lambda t: "captcha" if t < 290 else "carregando")
        self.assertIsInstance(desfecho, dict)  # chegou, mesmo muito depois dos 60 s
        self.assertGreater(relogio.t, 290)
        self.assertTrue(any("CAPTCHA" in a for a in avisos))

    def test_lembra_o_operador_a_cada_minuto_enquanto_o_desafio_continua(self):
        _, _, avisos = self.executar(chegada=200, estados=lambda t: "captcha")
        self.assertTrue(3 <= len(avisos) <= 5, avisos)

    def test_captcha_nao_resolvido_para_depois_do_limite_e_avisa(self):
        desfecho, relogio, avisos = self.executar(chegada=None, estados=lambda t: "captcha")
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertIn("prazo", str(desfecho))
        self.assertIn("continuava visível após 30 minuto", str(desfecho))
        self.assertTrue(1800 <= relogio.t <= 1800 + 60 + 5, relogio.t)
        self.assertIn("não foi resolvido", avisos[-1])

    def test_espera_de_captcha_pode_ser_reduzida(self):
        desfecho, relogio, _ = self.executar(chegada=None, estados=lambda t: "captcha", espera_captcha=120)
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertTrue(180 <= relogio.t <= 190, relogio.t)

    def test_sem_espera_de_captcha_o_prazo_normal_vale(self):
        desfecho, relogio, _ = self.executar(chegada=None, estados=lambda t: "captcha", espera_captcha=0)
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertTrue(60 <= relogio.t <= 65, relogio.t)

    def test_prazo_volta_a_correr_quando_o_desafio_some(self):
        desfecho, relogio, _ = self.executar(
            chegada=None, estados=lambda t: "captcha" if t < 100 else "formulario")
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertTrue(155 <= relogio.t <= 175, relogio.t)

    def test_parada_sem_causa_conhecida_avisa_sem_afirmar_captcha(self):
        desfecho, relogio, avisos = self.executar(chegada=None, estados=lambda t: "formulario")
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertEqual(len(avisos), 1)
        self.assertIn("não avançou", avisos[0])
        self.assertNotIn("CAPTCHA", avisos[0])
        self.assertTrue(60 <= relogio.t <= 65, relogio.t)

    def test_sem_aba_para_observar_so_avisa_no_fim(self):
        desfecho, _, avisos = self.executar(chegada=None, com_aba=False)
        self.assertIsInstance(desfecho, EstadoColetaError)
        self.assertEqual(len(avisos), 1)
        self.assertNotIn("CAPTCHA", avisos[0])

    def test_resultado_dentro_do_prazo_nao_avisa(self):
        desfecho, _, avisos = self.executar(chegada=30, estados=lambda t: "carregando")
        self.assertIsInstance(desfecho, dict)
        self.assertEqual(avisos, [])

    def test_espera_de_captcha_invalida_e_recusada(self):
        for valor in (-1, True, "30"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                fluxo.aguardar_resultados("Pessoa Fictícia", espera_captcha=valor)


class TestAvisoOperador(unittest.TestCase):
    def test_mostra_a_mensagem_destacada(self):
        saida = io.StringIO()
        with patch.object(aviso_operador, "_tocar_som"), contextlib.redirect_stdout(saida):
            aviso_operador.avisar("Resolva o desafio.")
        self.assertIn("ATENÇÃO: Resolva o desafio.", saida.getvalue())

    def test_falha_de_som_nao_interrompe(self):
        falso = MagicMock()
        falso.Beep.side_effect = RuntimeError("sem placa de som")
        with patch.dict(sys.modules, {"winsound": falso}), contextlib.redirect_stdout(io.StringIO()):
            aviso_operador.avisar("Aviso fictício.")
        falso.Beep.assert_called()

    def test_sem_winsound_usa_o_sinal_do_terminal(self):
        saida = io.StringIO()
        with patch.dict(sys.modules, {"winsound": None}), contextlib.redirect_stdout(saida):
            aviso_operador.avisar("Aviso fictício.")
        self.assertIn("\a", saida.getvalue())

    def test_mensagem_vazia_e_recusada(self):
        for valor in ("", "  ", None):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                aviso_operador.avisar(valor)


if __name__ == "__main__":
    unittest.main()
