import unittest
from parsers.premios_titulos import separar_descricao

class TestPremios2014(unittest.TestCase):
    def test_uniasselvi_preserva_curso_na_homenagem(self):
        self.assertEqual(separar_descricao('Patrono da Turma de Formandos de Tecnologia em Marketing, Uniasselvi.'),
                         ('Patrono da Turma de Formandos de Tecnologia em Marketing','Uniasselvi'))
    def test_concedentes_de_bolsa_preservados_juntos(self):
        titulo='Selecionada no "Programa de Becas Santander Universidades - Universidad de La Rioja" - 7 brasileiros foram selecionados dentre 45.707 inscritos'
        self.assertEqual(separar_descricao(titulo+', Santander/Universidad de la Rioja.'),
                         (titulo,'Santander/Universidad de la Rioja'))
    def test_liga_esportiva(self):
        self.assertEqual(separar_descricao('Prêmio Melhores do Handebol Paranaense 2012, Liga de Handebol do Paraná (LHPR).'),
                         ('Prêmio Melhores do Handebol Paranaense 2012','Liga de Handebol do Paraná (LHPR)'))
    def test_open_knowledge(self):
        self.assertEqual(separar_descricao('III Prêmio Claudio Weber Abramo de Jornalismo de Dados - Edição 2021, Open Knowledge Brasil.'),
                         ('III Prêmio Claudio Weber Abramo de Jornalismo de Dados - Edição 2021','Open Knowledge Brasil'))
    def test_tribunal(self):
        self.assertEqual(separar_descricao('Ordem do Mérito Judiciário do Trabalho, Tribunal Superior do Trabalho.'),
                         ('Ordem do Mérito Judiciário do Trabalho','Tribunal Superior do Trabalho'))
    def test_empresa_concedente(self):
        self.assertEqual(separar_descricao('Prêmio Esso de Jornalismo, Esso.'),('Prêmio Esso de Jornalismo','Esso'))
    def test_edital_nao_vira_instituicao(self):
        texto='Prêmio Catarinense de Arte e Cultura Negra e Indígena, Edital Elisabete Anderle de Apoio às Artes e à Cultura do Estado de Santa Catarina.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_homenagem_sem_instituicao_nao_inventa_concedente(self):
        texto='Patrono da Turma de Formandos de Tecnologia em Marketing.'
        self.assertEqual(separar_descricao(texto),(texto,None))
    def test_grafia_entidade_preservada(self):
        for nome in ('Uniasselvi','UNIASSELVI','uniasselvi','Open Knowledge Brasil','OPEN KNOWLEDGE BRASIL','Esso'):
            self.assertEqual(separar_descricao('Homenagem, '+nome+'.'),('Homenagem',nome))

if __name__=='__main__':unittest.main()
