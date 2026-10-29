import unittest

from parsers.orientacoes import extrair_orientacoes


class TestInstituicaoEstruturaOrientacao(unittest.TestCase):
    def extrair(self, trecho, *, titulo="Pesquisa fictícia.", andamento=False):
        situacao = "em andamento" if andamento else "concluídas"
        data = "Início: 2024." if andamento else "2024."
        html = f'''<div><a name="Orientacoes"></a><div class="data-cell">
        <div class="inst_back">Orientações {situacao}</div>
        <div class="cita-artigos">Orientação acadêmica fictícia</div>
        <span class="transform">Pessoa Fictícia. {titulo} {data} {trecho}
        Orientador: Pessoa Exemplo.</span></div></div>'''
        return extrair_orientacoes(html)[0]

    def test_monografia_sem_curso_recupera_instituicao(self):
        registro = self.extrair("Monografia - Faculdade Fictícia.")
        self.assertEqual(registro["instituicao"], "Faculdade Fictícia")
        self.assertIsNone(registro["curso"])
        self.assertEqual(registro["ano"], 2024)

    def test_iniciacao_sem_curso_e_financiador(self):
        registro = self.extrair("Iniciação Científica - Universidade Fictícia - Campus Exemplo, Fundação Fictícia.")
        self.assertEqual(registro["instituicao"], "Universidade Fictícia - Campus Exemplo")

    def test_monografia_com_folhas_e_ponto(self):
        self.assertEqual(self.extrair("42 f. Monografia. - Faculdade Fictícia.")["instituicao"], "Faculdade Fictícia")

    def test_parenteses_no_titulo_nao_substituem_instituicao(self):
        registro = self.extrair("Trabalho de Conclusão de Curso. (Graduação em Curso Fictício) - UFIC.",
                               titulo="Pesquisa p(lanos)- proposta fictícia.")
        self.assertEqual(registro["instituicao"], "UFIC")
        self.assertEqual(registro["curso"], "Curso Fictício")

    def test_titulo_sozinho_nao_fornece_instituicao(self):
        registro = self.extrair("Monografia.", titulo="Pesquisa (detalhe) - Universidade no título.")
        self.assertIsNone(registro["instituicao"])

    def test_instituicao_com_parenteses_e_campus(self):
        registro = self.extrair("Trabalho de Conclusão de Curso. (Graduação em Curso Fictício) - Universidade Fictícia (UFIC) - Campus Exemplo.")
        self.assertEqual(registro["instituicao"], "Universidade Fictícia (UFIC) - Campus Exemplo")

    def test_formato_direto_em_andamento(self):
        registro = self.extrair("Iniciação Científica - Universidade Fictícia.", andamento=True)
        self.assertEqual(registro["instituicao"], "Universidade Fictícia")
        self.assertEqual(registro["situacao"], "Em andamento")

    def test_preserva_instituto_com_virgula_no_formato_direto(self):
        nome = "Instituto Federal de Educação, Ciência e Tecnologia de Região Fictícia"
        registro = self.extrair(f"Monografia - {nome}, Fundação Fictícia.")
        self.assertEqual(registro["instituicao"], nome)

    def test_sem_instituicao_declarada_nao_inventa_valor(self):
        self.assertIsNone(self.extrair("Monografia - .")["instituicao"])


if __name__ == "__main__":
    unittest.main()
