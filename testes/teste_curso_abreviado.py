import unittest

from parsers.formacao import extrair_formacao
from tratamento.normalizacao import extrair_curso, normalizar_formacao


class TestCursoAbreviado(unittest.TestCase):
    def test_preserva_abreviacao_sem_espaco_apos_ponto(self):
        self.assertEqual(extrair_curso('Graduação em Lic.Plena em Área Fictícia.'),
                         'Lic.Plena em Área Fictícia')

    def test_preserva_abreviacao_com_espaco_apos_ponto(self):
        self.assertEqual(extrair_curso('Especialização em Adm. de Serviços Fictícios.'),
                         'Adm. de Serviços Fictícios')

    def test_nao_incorpora_carga_horaria(self):
        self.assertEqual(extrair_curso('Especialização em Adm. de Serviços Fictícios. (Carga horária: 360h).'),
                         'Adm. de Serviços Fictícios')

    def test_em_andamento_continua_reconhecido(self):
        self.assertEqual(extrair_curso('Graduação em andamento em Lic.Plena em Área Fictícia.'),
                         'Lic.Plena em Área Fictícia')

    def test_curso_sem_abreviacao_permanece_igual(self):
        self.assertEqual(extrair_curso('Mestrado em Desenvolvimento Regional.'),'Desenvolvimento Regional')

    def test_parser_e_normalizacao_preservam_nome_completo(self):
        html='''<div><a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
          <div><div class="layout-cell-pad-5">1986 - 1987</div></div>
          <div><div class="layout-cell-pad-5">Graduação em Lic.Plena em Área Fictícia.<br>
          Universidade Fictícia, UFIC, Brasil.</div></div></div></div>'''
        registro=normalizar_formacao(extrair_formacao(html)[0])
        self.assertEqual(registro['curso'],'Lic.Plena em Área Fictícia')
        self.assertEqual(registro['ano_fim'],1987)


if __name__ == '__main__':
    unittest.main()
