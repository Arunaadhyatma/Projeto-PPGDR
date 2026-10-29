import unittest

from parsers.orientacoes import extrair_orientacoes


class TestCursosOutrasOrientacoes(unittest.TestCase):
    def extrair(self, curso, *, titulo="Pesquisa fictícia.", andamento=False):
        situacao = "em andamento" if andamento else "concluídas"
        data = "Início: 2024." if andamento else "2024."
        formacao = f"({curso})" if curso is not None else ""
        html = f'''<div><a name="Orientacoes"></a><div class="data-cell">
        <div class="inst_back">Orientações {situacao}</div>
        <div class="cita-artigos">Orientações de outra natureza</div>
        <span class="transform">Pessoa Fictícia. {titulo} {data}
        Orientação de outra natureza. {formacao} - Universidade Fictícia.
        Orientador: Pessoa Exemplo.</span></div></div>'''
        return extrair_orientacoes(html)[0]

    def test_curso_sem_nivel_declarado(self):
        self.assertEqual(self.extrair("Curso Fictício")["curso"], "Curso Fictício")

    def test_preserva_licenciatura_tecnico_e_tecnologia(self):
        for curso in ["Licenciatura em Área Fictícia", "Técnico em Área Fictícia",
                      "Técnico Fictício", "Superior de Tecnologia em Área Fictícia"]:
            with self.subTest(curso=curso):
                self.assertEqual(self.extrair(curso)["curso"], curso)

    def test_preserva_grafia_abreviacoes_e_programa_declarado(self):
        for curso in ["Programa de Extensão Fictício", "Adm. de Serviços Fictícios", "Area Ficticia"]:
            with self.subTest(curso=curso):
                self.assertEqual(self.extrair(curso)["curso"], curso)

    def test_parenteses_do_titulo_nao_substituem_curso(self):
        registro = self.extrair("Curso Fictício", titulo="Pesquisa p(lanos)- contexto fictício.")
        self.assertEqual(registro["curso"], "Curso Fictício")

    def test_formacao_mencionada_no_titulo_nao_substitui_curso(self):
        registro = self.extrair("Curso Fictício", titulo="Pesquisa sobre (Graduação em Outra Área).")
        self.assertEqual(registro["curso"], "Curso Fictício")

    def test_sem_curso_nao_captura_parenteses_do_titulo(self):
        self.assertIsNone(self.extrair(None, titulo="Pesquisa (detalhe) - contexto.")["curso"])

    def test_curso_vazio_permanece_ausente(self):
        self.assertIsNone(self.extrair(" ")["curso"])

    def test_sem_curso_nao_captura_formacao_mencionada_no_titulo(self):
        self.assertIsNone(self.extrair(None, titulo="Pesquisa sobre (Graduação em Outra Área).")["curso"])

    def test_formato_padronizado_continua_sem_prefixo(self):
        self.assertEqual(self.extrair("Graduação em Curso Fictício")["curso"], "Curso Fictício")

    def test_andamento_preserva_ano_e_situacao(self):
        registro = self.extrair("Curso Fictício", andamento=True)
        self.assertEqual(registro["curso"], "Curso Fictício")
        self.assertEqual(registro["ano"], 2024)
        self.assertEqual(registro["situacao"], "Em andamento")


if __name__ == "__main__":
    unittest.main()
