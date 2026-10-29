import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from coleta import busca_assistida as busca
from coleta import coleta_lote_assistida as lote
from coleta.validacoes_locais import CAMPOS_LISTAS


class TestReutilizarAbaBusca(unittest.TestCase):
    def setUp(self):
        self.aba={'id':'BUSCA_FICTICIA','type':'page','url':'https://buscatextual.cnpq.br/buscatextual/busca.do'}

    def test_aba_fornecida_nao_e_localizada_novamente(self):
        with patch.object(busca,'localizar_aba_busca') as localizar, \
             patch.object(busca,'preencher_nome_busca') as preencher, \
             patch.object(busca,'acionar_busca'), \
             patch.object(busca,'aguardar_resultados',return_value={'resultados':[]}), \
             patch.object(busca,'selecionar_com_paginacao',return_value=({},None)),patch('builtins.print'):
            self.assertIsNone(busca.executar_busca_assistida('Pessoa Fictícia',aba_busca=self.aba))
            localizar.assert_not_called()
            preencher.assert_called_once_with(self.aba,'Pessoa Fictícia')

    def test_falha_no_preenchimento_nao_aciona_busca(self):
        with patch.object(busca,'preencher_nome_busca',side_effect=RuntimeError('Aba mudou')), \
             patch.object(busca,'acionar_busca') as acionar,patch('builtins.print'):
            with self.assertRaisesRegex(busca.PreparacaoBuscaError,'pesquisa não foi acionada'):
                busca.executar_busca_assistida('Pessoa Fictícia',aba_busca=self.aba)
            acionar.assert_not_called()

    def test_falha_apos_acionamento_nao_repete_clique(self):
        with patch.object(busca,'preencher_nome_busca'), \
             patch.object(busca,'acionar_busca',side_effect=RuntimeError('Resposta perdida')) as acionar, \
             patch('builtins.print'):
            with self.assertRaisesRegex(busca.PreparacaoBuscaError,'confirmar o acionamento'):
                busca.executar_busca_assistida('Pessoa Fictícia',aba_busca=self.aba)
            acionar.assert_called_once()

    def test_sem_aba_fornecida_mantem_localizacao_da_busca_individual(self):
        with patch.object(busca,'localizar_aba_busca',return_value=self.aba) as localizar, \
             patch.object(busca,'preencher_nome_busca'),patch.object(busca,'acionar_busca'), \
             patch.object(busca,'aguardar_resultados',return_value={}), \
             patch.object(busca,'selecionar_com_paginacao',return_value=({},None)),patch('builtins.print'):
            busca.executar_busca_assistida('Pessoa Fictícia')
            localizar.assert_called_once()

    def test_lote_encaminha_a_aba_retornada_pela_preparacao(self):
        candidato={'id_fila':'FILA_0001','nome_busca':'Pessoa Fictícia',
                   'nivel_formacao':'Mestrado','ano_defesa_informado':2003,'status_coleta':'pendente'}
        curriculo={**{c:[] for c in CAMPOS_LISTAS},'id_lattes':'1234567890123456',
                   'resumo_curriculo':None,'ultima_atualizacao_lattes':None,'html_validacao':'<p>Fictício</p>'}
        with tempfile.TemporaryDirectory() as pasta,patch('builtins.print'), \
             patch.object(lote,'preparar_nova_consulta',return_value=self.aba), \
             patch.object(lote,'executar_busca_assistida',return_value=curriculo) as executar:
            caminho=lote.executar_lote([candidato],pasta=Path(pasta))
            self.assertIsNotNone(caminho)
            executar.assert_called_once_with('Pessoa Fictícia',egresso=candidato,aba_busca=self.aba)


if __name__ == '__main__':
    unittest.main()
