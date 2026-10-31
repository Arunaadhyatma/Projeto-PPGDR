from copy import deepcopy
import unittest
from unittest.mock import Mock,patch,call

from coleta import coleta_lote_assistida as lote
from coleta import espera_resultados as espera
from coleta.estado_pagina import StaleFileHandleError,EstadoColetaError


class TestRepeticaoStale(unittest.TestCase):
    def setUp(self):
        self.item={'nome_busca':'Pessoa Fictícia','id_fila':'FICT_1','nivel_formacao':'Mestrado','ano_defesa_informado':2009}
        self.registro={'estado':'pendente'}

    def test_resposta_normal_nao_espera_nem_repete(self):
        with patch.object(lote,'preparar_nova_consulta',return_value={'id':'BUSCA'}), \
             patch.object(lote,'executar_busca_assistida',return_value={'id_lattes':'1234567890123456'}) as coletar, \
             patch.object(lote,'_esperar_servidor') as esperar,patch('builtins.print'):
            resultado=lote._coletar_com_repeticao(self.item,self.registro)
        coletar.assert_called_once();esperar.assert_not_called()
        self.assertEqual(resultado['id_lattes'],'1234567890123456')

    def test_erros_repetidos_aguardam_300_segundos_e_mantem_mesmo_candidato(self):
        a=StaleFileHandleError('Stale file handle');a.diagnostico_interrupcao={'html':'<p>Stale file handle</p>'}
        b=StaleFileHandleError('Stale file handle')
        ordem=Mock();preparar=Mock(return_value={'id':'BUSCA'});coletar=Mock(side_effect=[a,b,{'id_lattes':'1234567890123456'}]);esperar=Mock()
        for nome,m in [('preparar',preparar),('coletar',coletar),('esperar',esperar)]:ordem.attach_mock(m,nome)
        with patch.multiple(lote,preparar_nova_consulta=preparar,executar_busca_assistida=coletar,_esperar_servidor=esperar),patch('builtins.print'):
            lote._coletar_com_repeticao(self.item,self.registro)
        self.assertEqual(esperar.call_args_list,[call(300),call(300)])
        self.assertEqual([c[0] for c in ordem.mock_calls],['preparar','coletar','esperar','preparar','coletar','esperar','preparar','coletar'])
        self.assertTrue(all(c.args[0]=='Pessoa Fictícia' and c.kwargs['egresso']==self.item for c in coletar.call_args_list))
        self.assertEqual(len(self.registro['falhas_temporarias_servidor']),2)
        self.assertEqual(self.registro['falhas_temporarias_servidor'][0]['diagnostico_interrupcao'],a.diagnostico_interrupcao)

    def test_outro_erro_nao_autoriza_repeticao(self):
        with patch.object(lote,'preparar_nova_consulta',return_value={}), \
             patch.object(lote,'executar_busca_assistida',side_effect=EstadoColetaError('Identidade divergente')) as coletar, \
             patch.object(lote,'_esperar_servidor') as esperar,patch('builtins.print'),self.assertRaisesRegex(EstadoColetaError,'Identidade divergente'):
            lote._coletar_com_repeticao(self.item,self.registro)
        coletar.assert_called_once();esperar.assert_not_called()

    def test_interrupcao_na_espera_nao_refaz_pesquisa(self):
        with patch.object(lote,'preparar_nova_consulta',return_value={}), \
             patch.object(lote,'executar_busca_assistida',side_effect=StaleFileHandleError('Stale file handle')) as coletar, \
             patch.object(lote,'_esperar_servidor',side_effect=KeyboardInterrupt),patch('builtins.print'),self.assertRaises(KeyboardInterrupt):
            lote._coletar_com_repeticao(self.item,self.registro)
        coletar.assert_called_once()
        self.assertEqual(len(self.registro['falhas_temporarias_servidor']),1)

    def test_espera_so_termina_apos_o_intervalo_inteiro(self):
        with patch.object(lote.time,'monotonic',side_effect=[0,0,299,300]),patch.object(lote.time,'sleep') as dormir:
            lote._esperar_servidor(300)
        self.assertEqual(dormir.call_count,2)
        self.assertTrue(all(c.args[0]<=1 for c in dormir.call_args_list))

    def test_detector_gera_erro_especifico_e_preserva_html(self):
        html='<input name="parametrosBusca" value="Pessoa Fictícia"><div class="tit_form">Erro</div><div class="resultado"><ol><li>Stale file handle</li></ol></div>'
        with self.assertRaises(StaleFileHandleError) as captura:
            espera.conferir_resultados_carregados({'html':html,'resultados':[]},'Pessoa Fictícia')
        self.assertEqual(captura.exception.diagnostico_interrupcao['html'],html)
