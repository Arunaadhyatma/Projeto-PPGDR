import unittest

from parsers.formacao import extrair_formacao
from tratamento.normalizacao import (
    extrair_curso, identificar_tipo_formacao, normalizar_formacao,
)


class TestFormacaoComplementar(unittest.TestCase):
    def registro(self, descricao, periodo="2000 - 2001"):
        # Instituição, curso e conteúdo inteiramente fictícios.
        html = f'''<div class="title-wrapper">
        <a name="FormacaoAcademicaTitulacao"></a>
        <div class="data-cell">
          <div><div class="layout-cell-pad-5">{periodo}</div></div>
          <div><div class="layout-cell-pad-5">{descricao}<br>
          Universidade Fictícia, UFIC, Brasil.<br>
          Título: Trabalho fictício. Ano de finalização: 2001.<br>
          Orientador: Pessoa Fictícia.</div></div>
        </div></div>'''
        return normalizar_formacao(extrair_formacao(html)[0])

    def test_tecnico_concluido_preserva_curso(self):
        registro = self.registro("Curso técnico/profissionalizante em Técnico em Área Fictícia.")
        self.assertEqual(registro["tipo_formacao"], "Curso Técnico/profissionalizante")
        self.assertEqual(registro["curso"], "Técnico em Área Fictícia")
        self.assertEqual(registro["situacao"], "Concluída")
        self.assertEqual((registro["ano_inicio"], registro["ano_fim"]), (2000, 2001))

    def test_tecnico_sem_nome_nao_inventa_curso(self):
        self.assertIsNone(self.registro("Curso técnico/profissionalizante.")["curso"])

    def test_tecnico_em_andamento_permanece_correto(self):
        registro = self.registro("Curso técnico/profissionalizante em andamento em Técnico em Área Fictícia.", "2020")
        self.assertEqual(registro["curso"], "Técnico em Área Fictícia")
        self.assertEqual(registro["situacao"], "Em andamento")
        self.assertIsNone(registro["ano_fim"])

    def test_aperfeicoamento_preserva_tipo_curso_e_instituicao(self):
        registro = self.registro("Aperfeiçoamento em Planejamento Fictício: Métodos e Gestão.")
        self.assertEqual(registro["tipo_formacao"], "Aperfeiçoamento")
        self.assertEqual(registro["curso"], "Planejamento Fictício: Métodos e Gestão")
        self.assertEqual(registro["instituicao"], "Universidade Fictícia")
        self.assertIsNone(registro["ano_obtencao"])

    def test_carga_horaria_e_abreviacoes(self):
        self.assertEqual(extrair_curso("Aperfeiçoamento em Adm. de Serviços Fictícios. (Carga Horária: 80h)."),
                         "Adm. de Serviços Fictícios")
        self.assertEqual(extrair_curso("Curso técnico/profissionalizante em Adm. Fictícia."), "Adm. Fictícia")

    def test_ensino_fundamental_identifica_nivel_sem_inventar_curso(self):
        registro = self.registro("Ensino Fundamental (1º grau).")
        self.assertEqual(registro["tipo_formacao"], "Ensino Fundamental")
        self.assertIsNone(registro["curso"])

    def test_nome_do_curso_nao_muda_tipo_existente(self):
        self.assertEqual(identificar_tipo_formacao("Graduação em Métodos de Aperfeiçoamento."), "Graduação")
        self.assertEqual(identificar_tipo_formacao("Especialização em Ensino Fundamental."), "Especialização")


if __name__ == "__main__":
    unittest.main()
