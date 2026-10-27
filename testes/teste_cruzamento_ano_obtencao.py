import unittest
from copy import deepcopy

from coleta.selecao_resultado import validar_formacao_automatica, DivergenciaFormacaoError


class TestCruzamentoAnoObtencao(unittest.TestCase):
    def setUp(self):
        self.formacao = {'tipo_formacao':'Mestrado','curso':'Desenvolvimento Regional',
            'instituicao':'Fundação Universidade Regional de Blumenau','situacao':'Concluída',
            'ano_fim':2002,'ano_obtencao':2003}
        self.criterios = {'nivel_formacao':'Mestrado','ano_conclusao':2003}

    def conferir(self):
        return validar_formacao_automatica({'formacao':[self.formacao]},self.criterios)

    def test_obtencao_explicita_confirma_sem_alterar_periodo(self):
        original=deepcopy(self.formacao)
        self.assertEqual(self.conferir(),{'campo_ano_utilizado':'ano_obtencao',
                                         'ano_utilizado':2003,'ano_fim_periodo':2002})
        self.assertEqual(self.formacao,original)

    def test_sem_obtencao_usa_fim_do_periodo(self):
        self.formacao['ano_obtencao']=None
        self.criterios['ano_conclusao']=2002
        self.assertEqual(self.conferir()['campo_ano_utilizado'],'ano_fim')

    def test_registro_antigo_sem_chave_continua_compativel(self):
        self.formacao.pop('ano_obtencao')
        self.criterios['ano_conclusao']=2002
        self.assertEqual(self.conferir()['ano_utilizado'],2002)

    def test_obtencao_divergente_nao_e_ignorada_mesmo_com_periodo_igual(self):
        self.formacao.update(ano_obtencao=2004,ano_fim=2003)
        with self.assertRaisesRegex(DivergenciaFormacaoError,r'2003.*2004 \(ano_obtencao\)'):
            self.conferir()

    def test_ano_igual_nao_compensa_instituicao_errada(self):
        self.formacao['instituicao']='Universidade Fictícia'
        with self.assertRaisesRegex(DivergenciaFormacaoError,'nível, ao curso e à FURB'):
            self.conferir()

    def test_formacao_em_andamento_nao_e_aceita(self):
        self.formacao['situacao']='Em andamento'
        with self.assertRaises(DivergenciaFormacaoError):self.conferir()

    def test_valor_explicito_invalido_nao_aciona_fallback(self):
        self.formacao.update(ano_obtencao='2003',ano_fim=2003)
        with self.assertRaisesRegex(DivergenciaFormacaoError,'inválido'):
            self.conferir()


if __name__ == '__main__':
    unittest.main()
