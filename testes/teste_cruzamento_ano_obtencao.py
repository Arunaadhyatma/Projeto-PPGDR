import unittest
from copy import deepcopy

from coleta.selecao_resultado import validar_formacao_automatica, DivergenciaFormacaoError


class TestCruzamentoAnoObtencao(unittest.TestCase):
    def setUp(self):
        self.formacao = {'tipo_formacao': 'Mestrado', 'curso': 'Desenvolvimento Regional',
            'instituicao': 'Fundação Universidade Regional de Blumenau', 'situacao': 'Concluída',
            'ano_fim': 2003, 'ano_obtencao': 2005}
        self.criterios = {'nivel_formacao': 'Mestrado', 'ano_conclusao': 2003}

    def conferir(self):
        return validar_formacao_automatica({'formacao': [self.formacao]}, self.criterios)

    def test_fim_do_periodo_confirma_sem_alterar_ano_obtencao(self):
        original = deepcopy(self.formacao)
        self.assertEqual(self.conferir(), {'campo_ano_utilizado': 'ano_fim',
                                         'ano_utilizado': 2003, 'ano_fim_periodo': 2003,
                                         'ano_fila_informado': 2003, 'divergencia_ano_fila': False})
        self.assertEqual(self.formacao, original)

    def test_sem_obtencao_continua_usando_fim_do_periodo(self):
        self.formacao['ano_obtencao'] = None
        self.assertEqual(self.conferir()['campo_ano_utilizado'], 'ano_fim')

    def test_registro_antigo_sem_chave_continua_compativel(self):
        self.formacao.pop('ano_obtencao')
        self.assertEqual(self.conferir()['ano_utilizado'], 2003)

    def test_periodo_define_turma_mesmo_quando_lista_e_obtencao_diferem(self):
        self.formacao.update(ano_obtencao=2003, ano_fim=2002)
        original = deepcopy(self.formacao)
        resultado = self.conferir()
        self.assertEqual(resultado['ano_utilizado'], 2002)
        self.assertEqual(resultado['ano_fila_informado'], 2003)
        self.assertTrue(resultado['divergencia_ano_fila'])
        self.assertEqual(self.formacao, original)

    def test_ano_igual_nao_compensa_instituicao_errada(self):
        self.formacao['instituicao'] = 'Universidade Fictícia'
        with self.assertRaisesRegex(DivergenciaFormacaoError, 'nível, ao curso e à FURB'):
            self.conferir()

    def test_formacao_em_andamento_e_sinalizada_sem_redefinir_ano(self):
        self.formacao['situacao'] = 'Em andamento'
        antes=deepcopy(self.formacao)
        resultado=self.conferir()
        self.assertEqual(resultado['situacao_lattes'],'Em andamento')
        self.assertIsNone(resultado['ano_utilizado'])
        self.assertFalse(resultado['conclusao_confirmada_no_lattes'])
        self.assertEqual(self.formacao,antes)

    def test_fim_ausente_ou_invalido_nao_usa_obtencao_como_substituto(self):
        for fim in (None, '2003', True, 0, -1, 9999):
            self.formacao.update(ano_fim=fim, ano_obtencao=2003)
            with self.subTest(fim=fim), self.assertRaisesRegex(DivergenciaFormacaoError, 'inválido'):
                self.conferir()


if __name__ == '__main__':
    unittest.main()
