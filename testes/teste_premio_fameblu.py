import unittest
from parsers.premios_titulos import separar_descricao,extrair_premios_titulos

class TestFamebluPremios(unittest.TestCase):
    def test_premio_ficticio_preserva_curso_no_titulo(self):
        self.assertEqual(separar_descricao('Paraninfo, formandos do Curso Fictício - 2020.2, Fameblu.'),
                         ('Paraninfo, formandos do Curso Fictício - 2020.2','Fameblu'))
    def test_caixa_da_fonte_preservada(self):
        for nome in ('Fameblu','FAMEBLU','fameblu'):
            self.assertEqual(separar_descricao('Homenagem, '+nome+'.'),('Homenagem',nome))
    def test_entidade_nao_declarada_nao_e_inventada(self):
        texto='Paraninfo, formandos do Curso Fictício - 2020.2.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_ano_do_premio_nao_se_confunde_com_semestre_no_titulo(self):
        html='<a name="PremiosTitulos"></a><div class="data-cell"><div>2012</div><div>Paraninfo, formandos do Curso Fictício - 2020.2, Fameblu.</div></div>'
        self.assertEqual(extrair_premios_titulos(html),[{'ano':2012,'premio_titulo':'Paraninfo, formandos do Curso Fictício - 2020.2','instituicao_concedente':'Fameblu'}])

if __name__=='__main__':unittest.main()
