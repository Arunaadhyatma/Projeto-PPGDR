import unittest

from parsers.premios_titulos import separar_descricao


class TestPremiosGrafiasInstitucionais(unittest.TestCase):
    def test_reconhece_entidades_explicitas_preservando_grafia(self):
        for entidade in ('APDesign', 'Apdesign', 'Fapergs', 'Univille', 'Cumulus Association'):
            with self.subTest(entidade=entidade):
                self.assertEqual(separar_descricao('Prêmio fictício, '+entidade+'.'),
                                 ('Prêmio fictício', entidade))

    def test_nao_reconhece_palavra_institucional_dentro_do_titulo(self):
        descricao = 'Prêmio Fapergs, Curso de Design.'
        self.assertEqual(separar_descricao(descricao), (descricao, None))

    def test_nao_deduz_concedente_de_parenteses_do_evento(self):
        descricao = 'Menção honrosa, Evento fictício (Escola fictícia).'
        self.assertEqual(separar_descricao(descricao), (descricao, None))
