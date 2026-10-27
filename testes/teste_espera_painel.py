import unittest
from unittest.mock import patch

from coleta import busca_lattes as fluxo


class TestEsperaPainel(unittest.TestCase):
    def test_aguarda_ausencia_temporaria_sem_pedir_enter(self):
        conferencia = {'candidato': {'nome':'Pessoa Fictícia'}}
        with patch.object(fluxo,'conferir_detalhes_candidato',side_effect=[
                fluxo.PainelNaoCarregadoError(), conferencia]) as conferir, \
             patch.object(fluxo.time,'sleep'),patch('builtins.print'), \
             patch('builtins.input',side_effect=AssertionError('Não pedir Enter')):
            self.assertEqual(fluxo.aguardar_detalhes_candidato({},{}),conferencia)
            self.assertEqual(conferir.call_count,2)

    def test_painel_de_outro_candidato_interrompe_imediatamente(self):
        with patch.object(fluxo,'conferir_detalhes_candidato',side_effect=RuntimeError('Outro candidato')) as conferir, \
             patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'Outro candidato'):
                fluxo.aguardar_detalhes_candidato({},{})
            conferir.assert_called_once()

    def test_timeout_interrompe_sem_repetir_abertura(self):
        with patch.object(fluxo.time,'monotonic',side_effect=[0,61]),patch('builtins.print'), \
             patch.object(fluxo,'abrir_detalhes_candidato') as abrir:
            with self.assertRaisesRegex(RuntimeError,'prazo'):
                fluxo.aguardar_detalhes_candidato({},{})
            abrir.assert_not_called()

    def test_estado_real_ausente_permite_espera(self):
        candidato={'acao_detalhe':"javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"}
        leitura={'resultados':[candidato],'aba':{'id':'ABA_FICTICIA'}}
        with patch.object(fluxo,'ler_resultados_busca',return_value={**leitura,'html':'<div></div>'}):
            with self.assertRaises(fluxo.PainelNaoCarregadoError):
                fluxo.conferir_detalhes_candidato(leitura,candidato)


if __name__ == '__main__':
    unittest.main()
