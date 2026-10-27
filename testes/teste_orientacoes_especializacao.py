import unittest

from parsers.orientacoes import extrair_orientacoes


class TestOrientacoesEspecializacao(unittest.TestCase):
    def extrair(self, formacao):
        html = f'''<div><a name="Orientacoes"></a><div class="data-cell">
          <div class="inst_back">Orientações concluídas</div>
          <div class="cita-artigos">Monografia de conclusão de curso de aperfeiçoamento/especialização</div>
          <span class="transform">Pessoa Fictícia. Pesquisa fictícia.
          2024. 42 f. Monografia. {formacao}
          - Universidade Fictícia. Orientador: Pessoa Exemplo.</span>
          </div></div>'''
        return extrair_orientacoes(html)[0]

    def test_extrai_curso_no_formato_composto(self):
        registro = self.extrair('(Aperfeiçoamento/Especialização em MBA em mercado imobiliário)')
        self.assertEqual(registro['curso'], 'MBA em mercado imobiliário')
        self.assertEqual(registro['ano'], 2024)
        self.assertEqual(registro['instituicao'], 'Universidade Fictícia')
        self.assertEqual(registro['papel'], 'Orientador')

    def test_preserva_abreviacao_e_capitalizacao_do_curso(self):
        registro = self.extrair('(Aperfeiçoamento/Especialização em Pós-Graduação Admin. Rec. Humanos)')
        self.assertEqual(registro['curso'], 'Pós-Graduação Admin. Rec. Humanos')

    def test_especializacao_simples_continua_funcionando(self):
        registro = self.extrair('(Especialização em Gestão Pública)')
        self.assertEqual(registro['curso'], 'Gestão Pública')

    def test_sem_curso_nao_inventa_valor(self):
        self.assertIsNone(self.extrair('')['curso'])


if __name__ == '__main__':
    unittest.main()
