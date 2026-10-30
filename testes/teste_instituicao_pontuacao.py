from copy import deepcopy
import unittest
from coleta.navegador_lattes import processar_html_curriculo
from coleta.populacao import instituicao_e_furb,validar_populacao,ForaDaPopulacaoError
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.procurar_candidato import descricao_compativel

class TestInstituicaoPontuacao(unittest.TestCase):
    def test_sem_sigla_ou_pais_e_ponto_final_nao_recusa_mestrado(self):
        html='''<a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
        <div class="layout-cell-3"><div class="layout-cell-pad-5">2005 - 2007</div></div>
        <div class="layout-cell-9"><div class="layout-cell-pad-5">Mestrado em Desenvolvimento Regional.<br>
        Universidade Regional de Blumenau.<br>Título: Trabalho fictício, Ano de Obtenção: 2007.</div></div></div>'''
        c=processar_html_curriculo(html,'');antes=deepcopy(c)
        self.assertEqual(c['formacao'][0]['instituicao'],'Universidade Regional de Blumenau.')
        self.assertIsNone(c['formacao'][0]['sigla_instituicao']);self.assertIsNone(c['formacao'][0]['pais'])
        validar_populacao(c)
        self.assertEqual(validar_formacao_automatica(c,{'nivel_formacao':'Mestrado','ano_conclusao':2007})['ano_fim_periodo'],2007)
        self.assertEqual(c,antes)

    def test_variantes_observadas_nao_dependem_de_pontuacao_final(self):
        for instituicao in ('Universidade Regional de Blumenau.', ' Fundação Universidade Regional de Blumenau. ',
                            'FURB.', 'Universidade Regional de Blumenau - FURB'):
            with self.subTest(instituicao=instituicao):self.assertTrue(instituicao_e_furb(instituicao))
        for instituicao in ('Outra Universidade - FURB.', 'Universidade Regional de Blumenau Fictícia.', None,42):
            with self.subTest(instituicao=instituicao):self.assertFalse(instituicao_e_furb(instituicao))

    def test_descricao_com_ponto_e_comparacao_academica_usam_a_mesma_regra(self):
        self.assertTrue(descricao_compativel({'nome':'Pessoa Fictícia','descricao':
            'Mestrado em Desenvolvimento Regional pela Universidade Regional de Blumenau., Brasil(2007)'},'Pessoa Fictícia'))

if __name__=='__main__':unittest.main()
