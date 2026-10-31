import unittest

from parsers.orientacoes import extrair_orientacoes


class TestSupervisaoFinanciador(unittest.TestCase):
    def extrair(self, texto, tipo='Supervisão de pós-doutorado'):
        html = ('<a name="Orientacoes"></a><div class="data-cell">'
                '<div class="inst_back">Orientações concluídas</div>'
                f'<div class="cita-artigos">{tipo}</div>'
                f'<span class="transform">{texto}</span></div>')
        return extrair_orientacoes(html)[0]

    def test_extrai_ano_e_instituicao_com_financiador(self):
        for ano in (2023, 2024):
            with self.subTest(ano=ano):
                r = self.extrair(f'Pessoa Fictícia. {ano}. Universidade Fictícia, Fundação de Pesquisa Fictícia. Professor Exemplo.')
                self.assertEqual(r, {'situacao':'Concluída',
                    'tipo_orientacao':'Supervisão de pós-doutorado', 'ano':ano,
                    'curso':None, 'instituicao':'Universidade Fictícia', 'papel':None})

    def test_preserva_papel_explicitamente_declarado(self):
        r = self.extrair('Pessoa Fictícia. 2024. Universidade Fictícia, Agência Fictícia. Supervisor: Professor Exemplo.')
        self.assertEqual(r['papel'], 'Supervisor')

    def test_nao_aplica_formato_a_outra_categoria(self):
        r = self.extrair('Pessoa Fictícia. 2024. Universidade Fictícia, Agência Fictícia. Professor Exemplo.',
                        tipo='Dissertação de mestrado')
        self.assertIsNone(r['ano'])
        self.assertIsNone(r['instituicao'])

    def test_sem_ano_declarado_nao_inventa_valor(self):
        r = self.extrair('Pessoa Fictícia. Universidade Fictícia, Agência Fictícia. Professor Exemplo.')
        self.assertIsNone(r['ano'])
        self.assertIsNone(r['instituicao'])
