import unittest
from unittest.mock import Mock, patch

from coleta import paginacao_busca as paginas
from coleta import busca_assistida as busca
from coleta.selecao_resultado import validar_formacao_automatica


class TestSelecaoAutomatica(unittest.TestCase):
    def setUp(self):
        self.egresso={'nome_busca':'Pessoa Fictícia','nivel_formacao':'Mestrado','ano_defesa_informado':2003}
        self.candidato={'nome':'Pessoa Fictícia','descricao':
            'Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau, Brasil(2003)',
            'acao_detalhe':"javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"}
        self.html='''<input name="parametrosBusca" value=" 'Pessoa Fictícia'">
          <input name="intCPaginaAtual" value="1">
          <div class="tit_form">Resultados de 1 - 1 dos 1 encontrados para: Pessoa Fictícia</div>
          <div class="resultado"><ol><li>Pessoa Fictícia</li></ol></div>'''
        self.leitura={'html':self.html,'resultados':[self.candidato],'aba':{'id':'ABA_FICTICIA'}}
        self.criterios={'nome':'Pessoa Fictícia','nivel_formacao':'Mestrado',
                        'curso':'Desenvolvimento Regional','instituicao':'FURB','ano_conclusao':2003}
        self.curriculo={'formacao':[{'tipo_formacao':'Mestrado','curso':'Desenvolvimento Regional',
            'instituicao':'Fundação Universidade Regional de Blumenau','ano_fim':2003,'situacao':'Concluída'}]}

    def test_pagina_completa_seleciona_sem_input_e_registra_criterios(self):
        manual=Mock(side_effect=AssertionError('Não deveria pedir seleção'))
        with patch('builtins.print'),patch('builtins.input',side_effect=AssertionError('Não pedir entrada')):
            leitura,candidato=paginas.selecionar_com_paginacao(self.leitura,'Pessoa Fictícia',
                                                             selecionar=manual,egresso=self.egresso)
        self.assertEqual(candidato,self.candidato)
        self.assertEqual(leitura['selecao_automatica']['criterios'],self.criterios)
        manual.assert_not_called()

    def test_busca_com_mais_resultados_permanece_manual(self):
        self.leitura['html']=self.html.replace('dos 1 encontrados','dos 36 encontrados')
        manual=Mock(return_value=self.candidato)
        with patch('builtins.print'):
            leitura,_=paginas.selecionar_com_paginacao(self.leitura,'Pessoa Fictícia',selecionar=manual,egresso=self.egresso)
        manual.assert_called_once()
        self.assertNotIn('selecao_automatica',leitura)

    def test_unico_doutor_abre_resumo_sem_aprovar_cruzamento(self):
        self.candidato['descricao']='Doutorado em Outra Área pela Universidade Fictícia, Brasil(2010)'
        manual=Mock(return_value=None)
        with patch('builtins.print'):
            leitura,candidato=paginas.selecionar_com_paginacao(self.leitura,'Pessoa Fictícia',selecionar=manual,egresso=self.egresso)
        manual.assert_not_called()
        self.assertEqual(candidato,self.candidato)
        self.assertIn('selecao_automatica',leitura)

    def test_nome_da_consulta_deve_corresponder_a_fila(self):
        with self.assertRaises(ValueError):
            paginas.selecionar_com_paginacao(self.leitura,'Outra Pessoa',selecionar=Mock(),egresso=self.egresso)

    def test_formacao_extraida_confirma_os_criterios(self):
        validar_formacao_automatica(self.curriculo,self.criterios)

    def test_formacao_extraida_divergente_bloqueia(self):
        self.curriculo['formacao'][0]['ano_fim']=None
        with self.assertRaises(RuntimeError):validar_formacao_automatica(self.curriculo,self.criterios)

    def simular_fluxo(self, compativel):
        if not compativel:self.curriculo['formacao'][0]['ano_fim']=None
        decisao={'criterios':self.criterios,'motivo':'Correspondência fictícia'}
        nomes=('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados',
               'selecionar_com_paginacao','abrir_detalhes_candidato','aguardar_detalhes_candidato',
               'capturar_ids_curriculos','acionar_abertura_curriculo','aguardar_curriculo_confirmado','fechar_aba_extraida',
               'aguardar_previa_candidato','confirmar_resumo_candidato')
        mocks={n:Mock() for n in nomes}
        mocks['aguardar_resultados'].return_value=self.leitura
        mocks['confirmar_resumo_candidato'].return_value=True
        mocks['selecionar_com_paginacao'].return_value=({**self.leitura,'selecao_automatica':decisao},self.candidato)
        mocks['capturar_ids_curriculos'].return_value={'ANTIGA'}
        mocks['aguardar_curriculo_confirmado'].return_value=({'id':'NOVA'},self.curriculo)
        with patch.multiple(busca,**mocks),patch('builtins.print'):
            if compativel:
                resultado=busca.executar_busca_assistida('Pessoa Fictícia',egresso=self.egresso)
                self.assertTrue(resultado['selecao_automatica']['formacao_confirmada_no_curriculo'])
                mocks['fechar_aba_extraida'].assert_called_once()
                return resultado
            else:
                with self.assertRaises(RuntimeError):busca.executar_busca_assistida('Pessoa Fictícia',egresso=self.egresso)
                mocks['fechar_aba_extraida'].assert_not_called()

    def test_fluxo_registra_evidencia_apos_confirmacao_da_formacao(self):
        self.simular_fluxo(True)

    def test_fluxo_prossegue_e_registra_turma_diferente_da_lista(self):
        self.curriculo['formacao'][0]['ano_fim'] = 2002
        resultado = self.simular_fluxo(True)
        evidencia = resultado['selecao_automatica']
        self.assertEqual(evidencia['ano_utilizado'], 2002)
        self.assertEqual(evidencia['ano_fila_informado'], 2003)
        self.assertTrue(evidencia['divergencia_ano_fila'])

    def test_fluxo_divergente_deixa_aba_aberta_para_conferencia(self):
        self.simular_fluxo(False)


if __name__ == '__main__':
    unittest.main()
