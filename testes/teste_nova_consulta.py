import unittest
from unittest.mock import patch

from coleta import nova_consulta as fluxo


class TestNovaConsulta(unittest.TestCase):
    def test_formulario_pronto_nao_clica(self):
        with patch.object(fluxo, "localizar_pagina_busca", return_value=({"id": "atual"}, "formulario")), \
             patch.object(fluxo, "executar_script_busca") as clicar:
            self.assertEqual(fluxo.preparar_nova_consulta(), {"id": "atual"})
            clicar.assert_not_called()

    def test_resultados_clica_uma_vez_e_redescobre_nova_aba(self):
        with patch.object(fluxo, "localizar_pagina_busca", side_effect=[
            ({"id": "antiga"}, "resultados"),
            ({"id": "antiga"}, "resultados"),
            ({"id": "nova"}, "formulario"),
        ]), patch.object(fluxo, "executar_script_busca", return_value={"nova_consulta_acionada": True}) as clicar, \
             patch.object(fluxo.time, "sleep"):
            self.assertEqual(fluxo.preparar_nova_consulta(), {"id": "nova"})
            clicar.assert_called_once()
            self.assertEqual(clicar.call_args.args[0], {"id": "antiga"})

    def test_falha_no_clique_nao_repete(self):
        with patch.object(fluxo, "localizar_pagina_busca", return_value=({}, "resultados")), \
             patch.object(fluxo, "executar_script_busca", side_effect=RuntimeError("falha")) as clicar, \
             patch.object(fluxo.time, "monotonic", side_effect=[0, 11]):
            with self.assertRaises(RuntimeError):
                fluxo.preparar_nova_consulta()
            clicar.assert_called_once()

    def test_timeout_nao_repete_clique(self):
        with patch.object(fluxo, "localizar_pagina_busca", return_value=({}, "resultados")), \
             patch.object(fluxo, "executar_script_busca", return_value={"nova_consulta_acionada": True}) as clicar, \
             patch.object(fluxo.time, "monotonic", side_effect=[0, 11]):
            with self.assertRaises(RuntimeError):
                fluxo.preparar_nova_consulta(timeout=10)
            clicar.assert_called_once()

    def test_paginas_ambiguas_impedem_clique(self):
        with patch.object(fluxo, "localizar_pagina_busca", side_effect=RuntimeError("mais de uma aba")), \
             patch.object(fluxo, "executar_script_busca") as clicar:
            with self.assertRaises(RuntimeError):
                fluxo.preparar_nova_consulta()
            clicar.assert_not_called()

    def test_transicao_temporaria_nao_interrompe_espera(self):
        with patch.object(fluxo, "localizar_pagina_busca", side_effect=[
            ({"id": "antiga"}, "resultados"),
            fluxo.PaginaEmTransicaoError("carregando"),
            ({"id": "nova"}, "formulario"),
        ]), patch.object(fluxo, "executar_script_busca", return_value={"nova_consulta_acionada": True}) as clicar, \
             patch.object(fluxo.time, "sleep"):
            self.assertEqual(fluxo.preparar_nova_consulta(), {"id": "nova"})
            clicar.assert_called_once()

    def test_resposta_perdida_na_navegacao_confere_formulario_sem_repetir_clique(self):
        with patch.object(fluxo, "localizar_pagina_busca", side_effect=[
            ({"id": "antiga"}, "resultados"), ({"id": "nova"}, "formulario"),
        ]), patch.object(fluxo, "executar_script_busca", side_effect=RuntimeError("contexto destruído")) as clicar:
            self.assertEqual(fluxo.preparar_nova_consulta(), {"id": "nova"})
            clicar.assert_called_once()

    def test_botao_indisponivel_exibe_motivo_sem_esperar(self):
        with patch.object(fluxo, "localizar_pagina_busca", return_value=({}, "resultados")), \
             patch.object(fluxo, "executar_script_busca", return_value={"erro": "botao_indisponivel"}):
            with self.assertRaisesRegex(fluxo.NovaConsultaError, "botão Nova consulta"):
                fluxo.preparar_nova_consulta()

    def test_ambiguidade_durante_espera_interrompe_imediatamente(self):
        with patch.object(fluxo, "localizar_pagina_busca", side_effect=[
            ({}, "resultados"), fluxo.NovaConsultaError("Há mais de uma página"),
        ]), patch.object(fluxo, "executar_script_busca", return_value={"nova_consulta_acionada": True}) as clicar:
            with self.assertRaisesRegex(fluxo.NovaConsultaError, "mais de uma"):
                fluxo.preparar_nova_consulta()
            clicar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
