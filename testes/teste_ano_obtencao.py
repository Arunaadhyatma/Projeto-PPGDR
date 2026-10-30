import unittest

from parsers.formacao import extrair_formacao


class TestParserAnoObtencao(unittest.TestCase):
    def extrair(self, complemento):
        html = f'''<div><a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
          <div><div class="layout-cell-pad-5">2000 - 2002</div></div>
          <div><div class="layout-cell-pad-5">Mestrado em Curso Fictício.<br>
            Universidade Fictícia, UFIC, Brasil.<br>{complemento}
          </div></div></div></div>'''
        return extrair_formacao(html)[0]

    def test_ano_obtencao_diferente_do_periodo(self):
        registro=self.extrair('Título: Pesquisa fictícia, Ano de Obtenção: 2003.<br>Orientador: Pessoa Fictícia.')
        self.assertEqual(registro['ano_obtencao'],2003)
        self.assertEqual(registro['periodo_original'],'2000 - 2002')

    def test_sem_rotulo_nao_inventa_ano_obtencao(self):
        self.assertIsNone(self.extrair('Título: Pesquisa sobre 1999 e 2003.')['ano_obtencao'])

    def test_rotulo_em_linha_propria(self):
        self.assertEqual(self.extrair('Ano de Obtenção: 2003.')['ano_obtencao'],2003)

    def test_ignora_anos_do_titulo_e_da_interrupcao(self):
        registro=self.extrair('Título: Trajetória de 1999 a 2001, Ano de Obtenção: 2003.<br>Ano de interrupção: 2002.')
        self.assertEqual(registro['ano_obtencao'],2003)

    def test_nao_inclui_titulo_ou_orientador_no_registro(self):
        registro=self.extrair('Título: TÍTULO FICTÍCIO RESERVADO, Ano de Obtenção: 2003.<br>Orientador: NOME FICTÍCIO RESERVADO.')
        self.assertNotIn('RESERVADO',str(registro))

    def test_anos_conflitantes_nao_sao_escolhidos_arbitrariamente(self):
        with self.assertRaises(ValueError):
            self.extrair('Ano de Obtenção: 2003.<br>Ano de Obtenção: 2004.')

    def test_preserva_inteiro_anomalo_com_cinco_digitos(self):
        self.assertEqual(self.extrair('Ano de Obtenção: 20030.')['ano_obtencao'], 20030)


if __name__ == '__main__':
    unittest.main()
