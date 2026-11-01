from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coleta import busca_assistida as busca, coleta_lote_assistida as lote, espera_resultados as espera
from testes import teste_espera_resultados as fixtures


class TestPuloSemResultados(unittest.TestCase):
    def leitura(self, nome='Pessoa Fictícia'):
        return fixtures.TestEsperaResultados().leitura(nome, quantidade=0,
            resumo='Nenhum resultado foi encontrado para: '+nome)

    def test_zero_confirmado_dispensa_selecao(self):
        leitura=self.leitura()
        with patch.object(busca,'preencher_nome_busca'),patch.object(busca,'definir_filtro_formacao'),patch.object(busca,'conferir_filtro_formacao'),patch.object(busca,'acionar_busca'), \
             patch.object(espera,'localizar_resultados_busca',return_value=leitura), \
             patch.object(busca,'selecionar_com_paginacao') as selecionar,patch('builtins.print'), \
             patch('builtins.input',side_effect=AssertionError('Não pedir P/E')),self.assertRaises(espera.SemResultadosError):
            busca.executar_busca_assistida('Pessoa Fictícia',aba_busca={})
        selecionar.assert_not_called()

    def test_lista_vazia_nao_confirmada_nao_e_tratada_como_ausencia(self):
        with patch.object(busca,'preencher_nome_busca'),patch.object(busca,'definir_filtro_formacao'),patch.object(busca,'conferir_filtro_formacao'),patch.object(busca,'acionar_busca'), \
             patch.object(busca,'aguardar_resultados',return_value={'resultados':[]}), \
             patch.object(busca,'selecionar_com_paginacao',return_value=({},None)),patch('builtins.print'):
            self.assertIsNone(busca.executar_busca_assistida('Pessoa Fictícia',aba_busca={}))

    def test_stale_file_handle_nao_e_convertido_em_zero(self):
        leitura=self.leitura();leitura['html']=leitura['html'].replace('<ol></ol>','<ol><li>Stale file handle</li></ol>')
        with patch.object(espera,'localizar_resultados_busca',return_value=leitura),patch('builtins.print'), \
             self.assertRaises(espera.EstadoColetaError):
            espera.aguardar_resultados('Pessoa Fictícia')

    def test_zero_de_outra_pessoa_nao_confirma_ausencia(self):
        self.assertIsNone(espera.conferir_resultados_carregados(self.leitura('Outra Pessoa'),'Pessoa Fictícia'))

    def test_lote_pula_zero_e_coleta_os_demais_sem_pedir_entrada(self):
        candidatos=[{'id_fila':f'FICT_{n}','nome_busca':f'Pessoa Fictícia {n}',
            'nivel_formacao':'Mestrado','ano_defesa_informado':2002,'status_coleta':'pendente'} for n in (1,2)]
        original=deepcopy(candidatos)
        with tempfile.TemporaryDirectory() as pasta,patch.object(lote,'preparar_nova_consulta'), \
             patch.object(lote,'executar_busca_assistida',side_effect=[espera.SemResultadosError(),{'id_lattes':'1234567890123456'}]) as pesquisar, \
             patch.object(lote,'preparar_pacote_validacao',return_value=Path('ficticio.json')) as gerar, \
             patch('builtins.input',side_effect=AssertionError('Não pedir P/E')),patch('builtins.print'):
            lote.executar_lote(candidatos,pasta=Path(pasta))
        self.assertEqual(pesquisar.call_count,2)
        self.assertEqual(len(gerar.call_args.args[0]),1)
        contexto=gerar.call_args.kwargs['contexto_lote']
        self.assertEqual(contexto['selecionados'][0]['estado'],'pulado_sem_extracao')
        self.assertEqual(contexto['selecionados'][0]['motivo'],'busca_concluida_sem_resultados')
        self.assertEqual(candidatos,original)

    def test_todos_sem_resultados_termina_sem_pacote_vazio(self):
        candidato={'id_fila':'FICT_1','nome_busca':'Pessoa Fictícia','nivel_formacao':'Mestrado',
                   'ano_defesa_informado':2002,'status_coleta':'pendente'}
        with tempfile.TemporaryDirectory() as pasta,patch.object(lote,'preparar_nova_consulta'), \
             patch.object(lote,'executar_busca_assistida',side_effect=espera.SemResultadosError), \
             patch.object(lote,'preparar_pacote_validacao') as gerar, \
             patch('builtins.input',side_effect=AssertionError('Não pedir P/E')),patch('builtins.print'):
            self.assertIsNone(lote.executar_lote([candidato],pasta=Path(pasta)))
        gerar.assert_not_called()

    def test_busca_individual_sem_resultados_termina_normalmente(self):
        with patch.object(busca,'executar_busca_assistida',side_effect=espera.SemResultadosError),patch('builtins.print'):
            self.assertEqual(busca.main(['Pessoa Fictícia']),0)


if __name__=='__main__':unittest.main()
