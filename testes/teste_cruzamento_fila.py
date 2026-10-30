import unittest
from copy import deepcopy

from coleta.selecao_resultado import avaliar_correspondencias


class TestCruzamentoFila(unittest.TestCase):
    def setUp(self):
        self.egresso = {'nome_busca':'Pessoa Fictícia', 'nivel_formacao':'Mestrado',
                        'ano_defesa_informado':2003}
        self.candidato = {'nome':'Pessoa Fictícia', 'descricao':
            'Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau, Brasil(2003)',
            'acao_detalhe':"javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"}

    def avaliar(self, resultados=None, egresso=None, completa=True):
        return avaliar_correspondencias([self.candidato] if resultados is None else resultados,
                                        self.egresso if egresso is None else egresso, busca_completa=completa)

    def test_correspondencia_completa_unica_sem_mutacao(self):
        original=deepcopy(self.candidato)
        resultado=self.avaliar()
        self.assertEqual(resultado['estado'],'automatico')
        self.assertEqual(resultado['candidato'],original)
        resultado['candidato']['nome']='Alterado'
        self.assertEqual(self.candidato,original)

    def test_busca_incompleta_nao_autoriza_selecao(self):
        self.assertEqual(self.avaliar(completa=False)['estado'],'manual')

    def test_dois_compativeis_exigem_escolha_manual(self):
        outro={**self.candidato,'acao_detalhe':"javascript:abreDetalhe('K_OUTRO','Pessoa',1,)"}
        self.assertEqual(self.avaliar([self.candidato,outro])['estado'],'manual')

    def test_homonimo_doutor_com_mestrado_nao_visivel_exige_conferencia(self):
        outro={**self.candidato,'descricao':'Doutorado em Outra Área pela Universidade Fictícia, Brasil(2010)'}
        self.assertEqual(self.avaliar([self.candidato,outro])['estado'],'manual')

    def test_doutor_nao_e_descartado_como_nao_egresso(self):
        self.candidato['descricao']='Doutorado em Outra Área pela Universidade Fictícia, Brasil(2010)'
        self.assertEqual(self.avaliar()['estado'],'automatico')

    def test_ano_da_lista_divergente_exige_confirmacao_no_curriculo(self):
        self.assertEqual(self.avaliar(egresso={**self.egresso,'ano_defesa_informado':2004})['estado'],'automatico')

    def test_instituicao_da_lista_nao_substitui_conferencia_final(self):
        self.candidato['descricao']=self.candidato['descricao'].replace('Fundação Universidade Regional de Blumenau','Universidade Fictícia')
        self.assertEqual(self.avaliar()['estado'],'automatico')

    def test_curso_semelhante_nao_e_equivalente(self):
        self.candidato['descricao']=self.candidato['descricao'].replace('Desenvolvimento Regional','Desenvolvimento Regional e Meio Ambiente')
        self.assertEqual(self.avaliar()['estado'],'automatico')

    def test_nome_abreviado_nao_e_equivalente(self):
        self.candidato['nome']='Pessoa F.'
        self.assertEqual(self.avaliar()['estado'],'manual')

    def test_tolera_acentos_caixa_e_espacos(self):
        self.candidato['nome']='  PESSOA   FICTICIA '
        self.assertEqual(self.avaliar()['estado'],'automatico')

    def test_furb_como_sigla_explicita(self):
        self.candidato['descricao']=self.candidato['descricao'].replace('Fundação Universidade Regional de Blumenau','FURB')
        self.assertEqual(self.avaliar()['estado'],'automatico')

    def test_sem_ano_na_fila_exige_manual(self):
        self.assertEqual(self.avaliar(egresso={**self.egresso,'ano_defesa_informado':None})['estado'],'manual')


if __name__ == '__main__':
    unittest.main()
