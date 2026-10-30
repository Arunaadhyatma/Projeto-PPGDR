import unittest
from parsers.premios_titulos import extrair_premios_titulos, separar_descricao
from coleta.conferencia import conferir_anomalias_fonte


class TestPremiosConservadores(unittest.TestCase):
    def test_lista_de_cursos_nao_vira_instituicao(self):
        texto = "Paraninfa, Curso de Administração, Engenharia e Pedagogia."
        self.assertEqual(separar_descricao(texto), (texto, None))

    def test_lista_de_cursos_em_maiusculas(self):
        texto = "Paraninfa, ENGENHARIA E PEDAGOGIA."
        self.assertEqual(separar_descricao(texto), (texto, None))

    def test_contexto_sem_entidade_nao_inverte_campos(self):
        texto = "Prêmio Fictício, Primeira colocada no Curso Fictício."
        self.assertEqual(separar_descricao(texto), (texto, None))

    def test_instituicao_com_virgulas_preservada(self):
        self.assertEqual(separar_descricao("Menção honrosa, Instituto Federal de Educação, Ciência e Tecnologia Fictício."),
                         ("Menção honrosa", "Instituto Federal de Educação, Ciência e Tecnologia Fictício"))

    def test_virgula_no_titulo_preservada(self):
        self.assertEqual(separar_descricao("Prêmio, categoria Educação, Universidade Fictícia."),
                         ("Prêmio, categoria Educação", "Universidade Fictícia"))

    def test_sigla_institucional_explicita(self):
        self.assertEqual(separar_descricao("Paraninfa, UnC - Campus Fictício."),
                         ("Paraninfa", "UnC - Campus Fictício"))

    def test_sem_marcador_mantem_texto_e_sinaliza(self):
        texto = "Paraninfa, Curso Fictício."
        html = '<a name="PremiosTitulos"></a><div class="data-cell"><div>2012</div><div>'+texto+'</div></div>'
        r = extrair_premios_titulos(html)
        self.assertEqual(r[0]["premio_titulo"], texto)
        self.assertIsNone(r[0]["instituicao_concedente"])
        avisos = conferir_anomalias_fonte({"formacao": [], "premios_titulos": r}, "curriculo_001")
        self.assertEqual(len(avisos), 1)
        self.assertIn("não inferida", avisos[0])

    def test_entidade_desconhecida_nao_inventa_identidade(self):
        texto = "Homenagem, Organização sem denominação padronizada."
        self.assertEqual(separar_descricao(texto), (texto, None))

    def test_descricao_inteira_nao_e_perdida(self):
        texto = "Nome de turma, curso e contexto não estruturados."
        self.assertEqual(separar_descricao(texto), (texto, None))


if __name__ == "__main__":
    unittest.main()
