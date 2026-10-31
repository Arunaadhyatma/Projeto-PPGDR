import unittest
from parsers.premios_titulos import separar_descricao,extrair_premios_titulos

class TestPremios2013(unittest.TestCase):
    def test_ecta_separa_associacao_de_titulo(self):
        self.assertEqual(separar_descricao('Prêmio Fictício - Categoria Profissional, European Communities Trade Mark Association.'),
                         ('Prêmio Fictício - Categoria Profissional','European Communities Trade Mark Association'))
    def test_auxilio_preserva_evento_no_titulo_e_concedentes_juntos(self):
        texto='Travel Grant, Encontro Fictício de Pesquisa, British Council e Fundação de Amparo à Pesquisa de Santa Catarina.'
        self.assertEqual(separar_descricao(texto),('Travel Grant, Encontro Fictício de Pesquisa',
                         'British Council e Fundação de Amparo à Pesquisa de Santa Catarina'))
    def test_camaramal_grafada_nao_e_reescrita(self):
        self.assertEqual(separar_descricao('Moção de Louvor, Cãmara Municipal Fictícia (SC).'),
                         ('Moção de Louvor','Cãmara Municipal Fictícia (SC)'))
    def test_variacoes_acentuacao_da_camara_preservadas(self):
        for nome in ('Câmara','Cãmara','Camara','CÃMARA'):
            entidade=nome+' Municipal Fictícia'
            self.assertEqual(separar_descricao('Homenagem, '+entidade+'.'),('Homenagem',entidade))
    def test_british_council_isolado(self):
        self.assertEqual(separar_descricao('Auxílio, British Council.'),('Auxílio','British Council'))
    def test_conjuncao_com_descricao_generica_nao_vira_concedente(self):
        texto='Auxílio, British Council e pesquisa sem entidade declarada.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_nome_do_evento_sem_concedentes_permanece_integral(self):
        texto='Travel Grant, Encontro Fictício de Pesquisa.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_extracao_preserva_ano_e_caixa_do_registro(self):
        html='<a name="PremiosTitulos"></a><div class="data-cell"><div>2006</div><div>Moção de Louvor, Cãmara Municipal Fictícia (SC).</div></div>'
        self.assertEqual(extrair_premios_titulos(html),[{'ano':2006,'premio_titulo':'Moção de Louvor','instituicao_concedente':'Cãmara Municipal Fictícia (SC)'}])

if __name__=='__main__':unittest.main()
