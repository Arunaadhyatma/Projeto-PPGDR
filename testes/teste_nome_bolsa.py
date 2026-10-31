import unittest
from unittest.mock import patch

from coleta import curriculo_lote as fluxo


class TestNomeBolsa(unittest.TestCase):
    def setUp(self):
        self.aba = {'type':'page', 'url':'https://lattes.cnpq.br/1234567890123456'}
        self.nome = '<h2 class="nome">Pessoa Fictícia</h2>'
        self.bolsa = ('<h2 class="nome"><span class="texto">'
                      'Bolsista de Produtividade em Pesquisa do CNPq - Nível C'
                      '</span></h2>')

    def extrair(self, cabecalho, nome='Pessoa Fictícia'):
        html = ('<html><body>' + cabecalho +
                '<p>ID Lattes: 1234567890123456</p>'
                '<a name="FormacaoAcademicaTitulacao"></a>'
                '<div class="data-cell"></div></body></html>')
        return fluxo.extrair_curriculo_confirmado(self.aba, {'nome':nome}, html=html)

    def test_nome_e_bolsa_no_mesmo_bloco_sao_aceitos(self):
        resultado = self.extrair('<div class="infpessoa">'+self.nome+self.bolsa+'</div>')
        self.assertEqual(resultado['id_lattes'], '1234567890123456')
        self.assertIn(self.bolsa, resultado['html_validacao'])

    def test_bolsa_nao_permite_nome_divergente(self):
        with patch.object(fluxo, 'processar_html_curriculo') as processar:
            with self.assertRaisesRegex(RuntimeError, 'nome do currículo difere'):
                self.extrair('<div class="infpessoa">'+self.nome+self.bolsa+'</div>', 'Outra Pessoa')
            processar.assert_not_called()

    def test_dois_nomes_no_bloco_continuam_bloqueados(self):
        outra = '<h2 class="nome"><span class="texto">Outra Pessoa</span></h2>'
        with self.assertRaisesRegex(RuntimeError, 'mais de um nome'):
            self.extrair('<div class="infpessoa">'+self.nome+outra+'</div>')

    def test_bolsa_fora_do_bloco_nao_e_ignorada(self):
        with self.assertRaisesRegex(RuntimeError, 'mais de um nome'):
            self.extrair('<div class="infpessoa">'+self.nome+'</div>'+self.bolsa)

    def test_marcador_sem_bloco_de_identidade_nao_e_ignorado(self):
        with self.assertRaisesRegex(RuntimeError, 'mais de um nome'):
            self.extrair('<div>'+self.nome+self.bolsa+'</div>')

    def test_texto_adicional_no_marcador_bloqueia(self):
        bolsa = self.bolsa.replace('</span>', '</span> Outra Pessoa')
        with self.assertRaisesRegex(RuntimeError, 'mais de um nome'):
            self.extrair('<div class="infpessoa">'+self.nome+bolsa+'</div>')

    def test_bolsa_sozinha_nao_e_identidade(self):
        with self.assertRaisesRegex(RuntimeError, 'nome do currículo difere'):
            self.extrair('<div class="infpessoa">'+self.bolsa+'</div>')

    def test_dois_nomes_e_bolsa_continuam_bloqueados(self):
        outro = '<h2 class="nome">Outra Pessoa</h2>'
        with self.assertRaisesRegex(RuntimeError, 'mais de um nome'):
            self.extrair('<div class="infpessoa">'+self.nome+outro+self.bolsa+'</div>')
