from testes.populacao_ficticia import formacao_elegivel
import unittest
from unittest.mock import Mock, patch, call

from coleta import busca_assistida as busca
from coleta import paginacao_busca as paginas


class TestConfirmacaoResumo(unittest.TestCase):
    def setUp(self):
        self.candidato={'nome':'Pessoa Fictícia','descricao':'Descrição fictícia',
                        'acao_detalhe':"javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"}
        self.leitura={'aba':{'id':'BUSCA'},'resultados':[self.candidato], 'html': '''
          <input name="parametrosBusca" value="Pessoa Fictícia">
          <input name="intCPaginaAtual" value="1">
          <div class="tit_form">Resultado de 1 - 1 de 1 encontrado para: Pessoa Fictícia</div>
          <div class="resultado"><ol><li>Pessoa Fictícia</li></ol></div>'''}

    def test_unico_na_busca_abre_resumo_sem_pedir_numero(self):
        manual=Mock(side_effect=AssertionError('Não pedir número'))
        with patch('builtins.print'),patch('builtins.input',side_effect=AssertionError('Não pedir entrada')):
            _,candidato=paginas.selecionar_com_paginacao(self.leitura,'Pessoa Fictícia',selecionar=manual)
        self.assertEqual(candidato,self.candidato)
        manual.assert_not_called()

    def test_unico_nesta_pagina_com_outros_no_total_nao_e_unico_na_busca(self):
        self.leitura['html']=self.leitura['html'].replace('Resultado de 1 - 1 de 1 encontrado',
                                                        'Resultados de 1 - 1 dos 2 encontrados')
        manual=Mock(return_value=self.candidato)
        with patch('builtins.print'):
            paginas.selecionar_com_paginacao(self.leitura,'Pessoa Fictícia',selecionar=manual)
        manual.assert_called_once()

    def simular(self, aprovado):
        nomes=('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados',
               'selecionar_com_paginacao','abrir_detalhes_candidato','aguardar_detalhes_candidato',
               'aguardar_previa_candidato','confirmar_resumo_candidato','capturar_ids_curriculos',
               'acionar_abertura_curriculo','aguardar_curriculo_confirmado','fechar_aba_extraida')
        mocks={n:Mock() for n in nomes}
        conferencia={'candidato':self.candidato,'aba':{'id':'BUSCA'}}
        mocks['aguardar_resultados'].return_value=self.leitura
        mocks['selecionar_com_paginacao'].return_value=(self.leitura,self.candidato)
        mocks['aguardar_detalhes_candidato'].return_value=conferencia
        mocks['confirmar_resumo_candidato'].return_value=aprovado
        mocks['aguardar_curriculo_confirmado'].return_value=({'id':'NOVA'},{'html_validacao':'Fictício','formacao':[formacao_elegivel()]})
        ordem=Mock()
        for nome in ('abrir_detalhes_candidato','aguardar_detalhes_candidato','aguardar_previa_candidato',
                     'confirmar_resumo_candidato','acionar_abertura_curriculo'):
            ordem.attach_mock(mocks[nome],nome)
        with patch.multiple(busca,**mocks),patch('builtins.print'):
            resultado=busca.executar_busca_assistida('Pessoa Fictícia')
        self.assertEqual(ordem.mock_calls[:4],[
            call.abrir_detalhes_candidato(self.leitura,self.candidato),
            call.aguardar_detalhes_candidato(self.leitura,self.candidato),
            call.aguardar_previa_candidato(conferencia),
            call.confirmar_resumo_candidato(conferencia),
        ])
        return resultado,mocks

    def test_abre_e_carrega_resumo_antes_de_perguntar(self):
        resultado,mocks=self.simular(True)
        self.assertIsNotNone(resultado)
        mocks['acionar_abertura_curriculo'].assert_called_once()

    def test_recusa_apos_resumo_nao_abre_curriculo(self):
        resultado,mocks=self.simular(False)
        self.assertIsNone(resultado)
        mocks['acionar_abertura_curriculo'].assert_not_called()
        mocks['aguardar_curriculo_confirmado'].assert_not_called()


if __name__ == '__main__':
    unittest.main()
