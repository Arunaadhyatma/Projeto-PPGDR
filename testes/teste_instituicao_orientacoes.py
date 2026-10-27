import unittest

from parsers.orientacoes import extrair_orientacoes


class TestInstituicaoOrientacoes(unittest.TestCase):
    def extrair(self, instituicao, financiador='', *, andamento=False):
        etapa = 'em andamento' if andamento else 'concluídas'
        ano = 'Início: 2026.' if andamento else '2024.'
        papel = '(Orientador).' if andamento else 'Orientador: Pessoa Fictícia.'
        texto = f'''Pessoa Fictícia. Pesquisa fictícia. {ano}
          Trabalho de Conclusão de Curso. (Graduação em Curso Fictício)
          - {instituicao}{financiador}. {papel}'''
        html = f'''<div><a name="Orientacoes"></a><div class="data-cell">
          <div class="inst_back">Orientações {etapa}</div>
          <div class="cita-artigos">Trabalho de conclusão de curso de graduação</div>
          <span class="transform">{texto}</span></div></div>'''
        return extrair_orientacoes(html)[0]

    def test_preserva_nome_completo_do_instituto(self):
        nome = 'Instituto Federal de Educação, Ciência e Tecnologia de Santa Catarina'
        registro = self.extrair(nome)
        self.assertEqual(registro['instituicao'], nome)
        self.assertEqual(registro['ano'], 2024)
        self.assertEqual(registro['curso'], 'Curso Fictício')
        self.assertEqual(registro['papel'], 'Orientador')

    def test_preserva_estado_abreviado(self):
        nome = 'Instituto Federal de Educação, Ciência e Tecnologia de SC'
        self.assertEqual(self.extrair(nome)['instituicao'], nome)

    def test_nao_incorpora_financiador_apos_instituto(self):
        nome = 'Instituto Federal de Educação, Ciência e Tecnologia de Santa Catarina'
        self.assertEqual(self.extrair(nome, ', Conselho Nacional de Desenvolvimento Científico e Tecnológico')['instituicao'], nome)

    def test_instituicao_convencional_continua_sem_financiador(self):
        self.assertEqual(self.extrair('Universidade Fictícia', ', Fundação Fictícia de Pesquisa')['instituicao'],
                         'Universidade Fictícia')

    def test_instituicao_sem_virgula_permanece_igual(self):
        self.assertEqual(self.extrair('Instituto Federal de Santa Catarina')['instituicao'],
                         'Instituto Federal de Santa Catarina')

    def test_funciona_em_andamento(self):
        nome = 'Instituto Federal de Educação, Ciência e Tecnologia de SC'
        registro = self.extrair(nome, ', Financiador Fictício', andamento=True)
        self.assertEqual(registro['instituicao'], nome)
        self.assertEqual(registro['ano'], 2026)
        self.assertEqual(registro['situacao'], 'Em andamento')

    def test_preserva_capitalizacao_declarada(self):
        nome = 'INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DE SC'
        self.assertEqual(self.extrair(nome)['instituicao'], nome)


if __name__ == '__main__':
    unittest.main()
