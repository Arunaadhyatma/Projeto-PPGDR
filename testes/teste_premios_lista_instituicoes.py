import unittest
from parsers.premios_titulos import separar_descricao, extrair_premios_titulos
from coleta.navegador_lattes import processar_html_curriculo


class TestPremiosListaInstituicoes(unittest.TestCase):
    def test_lista_de_siglas_inteira_fica_no_campo_concedente(self):
        self.assertEqual(separar_descricao('Menção honrosa, Pesquisa fictícia sobre desenvolvimento, UFIC, IFIC, UEX.'),
            ('Menção honrosa, Pesquisa fictícia sobre desenvolvimento', 'UFIC, IFIC, UEX'))

    def test_uma_instituicao_continua_sem_alteracao(self):
        self.assertEqual(separar_descricao('Menção honrosa, Pesquisa fictícia, UFIC.'),
            ('Menção honrosa, Pesquisa fictícia', 'UFIC'))

    def test_lista_de_cursos_nao_vira_instituicao(self):
        self.assertEqual(separar_descricao('Prêmio fictício, ENGENHARIAS, TCC, UFIC.'),
            ('Prêmio fictício, ENGENHARIAS, TCC', 'UFIC'))

    def test_entidade_com_virgula_e_titulo_com_virgula_preservados(self):
        self.assertEqual(separar_descricao('Prêmio, categoria fictícia, Instituto Federal de Educação, Ciência e Tecnologia Fictício.'),
            ('Prêmio, categoria fictícia', 'Instituto Federal de Educação, Ciência e Tecnologia Fictício'))

    def test_mais_de_um_registro_nao_mistura_instituicoes_entre_premios(self):
        html = '''<a name="PremiosTitulos"></a><div class="data-cell">
            <div>2007</div><div>Menção honrosa, Pesquisa fictícia, UFIC, IFIC, UEX.</div>
            <div>2008</div><div>Certificado fictício, Fundação Fictícia.</div></div>'''
        registros = extrair_premios_titulos(html)
        self.assertEqual(len(registros), 2)
        self.assertEqual(registros[0], {'ano': 2007, 'premio_titulo': 'Menção honrosa, Pesquisa fictícia',
                                      'instituicao_concedente': 'UFIC, IFIC, UEX'})
        self.assertEqual(registros[1]['instituicao_concedente'], 'Fundação Fictícia')
        self.assertEqual(processar_html_curriculo(html, '')['premios_titulos'], registros)


if __name__ == '__main__':
    unittest.main()
