import unittest
from parsers.premios_titulos import separar_descricao


class TestPremiosComplementos(unittest.TestCase):
    def test_tcc_nao_e_interpretado_como_sigla_de_instituicao(self):
        texto = 'Prêmio fictício - Projetos de pesquisa, TCC e estágios, Entidade Fictícia.'
        self.assertEqual(separar_descricao(texto), (texto, None))

    def test_engenharias_integra_nome_da_unidade_institucional(self):
        texto = 'Menção fictícia, UNIDADE - UNIDADE ACADÊMICA DE CIÊNCIAS, ENGENHARIAS E TECNOLOGIAS - UNIVERSIDADE FICTÍCIA.'
        self.assertEqual(separar_descricao(texto), ('Menção fictícia',
            'UNIDADE - UNIDADE ACADÊMICA DE CIÊNCIAS, ENGENHARIAS E TECNOLOGIAS - UNIVERSIDADE FICTÍCIA'))


if __name__ == '__main__':
    unittest.main()
