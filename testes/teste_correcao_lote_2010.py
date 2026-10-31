import unittest
from parsers.premios_titulos import separar_descricao,extrair_premios_titulos
from coleta.populacao import instituicao_e_furb,validar_populacao,ForaDaPopulacaoError
from copy import deepcopy

class TestPremioInstituicaoIngles(unittest.TestCase):
    def test_certificado_cambridge_preserva_titulo_e_entidade(self):
        self.assertEqual(separar_descricao('Certificado fictício de idioma, University of Cambridge - ESOL Examinations.'),
                         ('Certificado fictício de idioma','University of Cambridge - ESOL Examinations'))
    def test_university_college_inteiro_como_entidade(self):
        self.assertEqual(separar_descricao('Distinção acadêmica, University College London.'),
                         ('Distinção acadêmica','University College London'))
    def test_nome_sem_entidade_final_nao_inferido(self):
        texto='Certificado fictício de idioma.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_extracao_nao_mistura_registros(self):
        html='<a name="PremiosTitulos"></a><div class="data-cell"><div>2008</div><div>Certificado, University of Cambridge - ESOL Examinations.</div><div>2009</div><div>Menção, contexto sem entidade.</div></div>'
        r=extrair_premios_titulos(html)
        self.assertEqual(r,[{'ano':2008,'premio_titulo':'Certificado','instituicao_concedente':'University of Cambridge - ESOL Examinations'},
                            {'ano':2009,'premio_titulo':'Menção, contexto sem entidade.','instituicao_concedente':None}])

class TestInstituicaoFurbPrefixo(unittest.TestCase):
    def test_grafia_observada_e_variacoes_de_traco(self):
        for texto in ('FURB - Universidade Regional de Blumenau','FURB–Universidade Regional de Blumenau.',
                      'FURB — Fundação Universidade Regional de Blumenau','Universidade Regional de Blumenau–FURB'):
            self.assertTrue(instituicao_e_furb(texto),texto)
    def test_nao_aceita_mencao_a_furb_em_outra_entidade(self):
        for texto in ('Universidade Fictícia - FURB','Convênio com a FURB','FURB - Universidade de outra cidade'):
            self.assertFalse(instituicao_e_furb(texto),texto)
    def test_elegibilidade_preserva_nome_do_curso_e_anos(self):
        c={'formacao':[{'tipo_formacao':'Mestrado','curso':'Mestrado em Desenvolvimento Regional',
                       'situacao':'Concluída','instituicao':'FURB - Universidade Regional de Blumenau',
                       'ano_inicio':2009,'ano_fim':2010,'ano_obtencao':2011}],
           'origem_fila':{'ano_defesa_informado':2010}}
        antes=deepcopy(c)
        self.assertEqual(validar_populacao(c)['formacao_numero'],1)
        self.assertEqual(c,antes)
    def test_instituicao_furb_nao_valida_curso_diferente(self):
        c={'formacao':[{'tipo_formacao':'Mestrado','curso':'Direito','situacao':'Concluída',
                       'instituicao':'FURB - Universidade Regional de Blumenau'}]}
        with self.assertRaises(ForaDaPopulacaoError):validar_populacao(c)

if __name__=='__main__':unittest.main()
