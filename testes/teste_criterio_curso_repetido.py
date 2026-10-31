from copy import deepcopy
import unittest

from parsers.formacao import extrair_formacao
from tratamento.normalizacao import normalizar_formacao
from coleta.populacao import validar_populacao, ForaDaPopulacaoError
from coleta.selecao_resultado import validar_formacao_automatica, DivergenciaFormacaoError
from testes.populacao_ficticia import formacao_elegivel


class TestCriterioCursoRepetido(unittest.TestCase):
    def setUp(self):
        self.f = formacao_elegivel()
        self.criterios = {"nivel_formacao": "Mestrado", "ano_conclusao": 2003}

    def test_html_com_nivel_repetido_passa_sem_alterar_curso(self):
        html = '''<div><a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
          <div><div class="layout-cell-pad-5">2000 - 2003</div></div>
          <div><div class="layout-cell-pad-5">Mestrado em Mestrado Em Desenvolvimento Regional.<br>
          Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>
          Título: Pesquisa fictícia, Ano de Obtenção: 2005.</div></div></div></div>'''
        registro = normalizar_formacao(extrair_formacao(html)[0])
        original = deepcopy(registro)
        validar_populacao({"formacao": [registro]})
        confirmacao = validar_formacao_automatica({"formacao": [registro]}, self.criterios)
        self.assertEqual(registro, original)
        self.assertEqual(registro["curso"], "Mestrado Em Desenvolvimento Regional")
        self.assertEqual(confirmacao["campo_ano_utilizado"], "ano_fim")
        self.assertEqual(confirmacao["ano_utilizado"], 2003)
        self.assertEqual(registro["ano_obtencao"], 2005)

    def test_ano_final_ausente_continua_bloqueado(self):
        self.f.update(curso="Mestrado em Desenvolvimento Regional", ano_fim=None)
        with self.assertRaises(DivergenciaFormacaoError):
            validar_formacao_automatica({"formacao": [self.f]}, self.criterios)

    def test_outro_curso_ou_nivel_no_nome_nao_e_aceito(self):
        for curso in ["Mestrado em Desenvolvimento Regional e Meio Ambiente",
                      "Doutorado em Desenvolvimento Regional", "Mestrado em Administração",
                      "Mestrado em Mestrado em Desenvolvimento Regional", None]:
            with self.subTest(curso=curso):
                self.f["curso"] = curso
                with self.assertRaises(ForaDaPopulacaoError):
                    validar_populacao({"formacao": [self.f]})
                with self.assertRaises(DivergenciaFormacaoError):
                    validar_formacao_automatica({"formacao": [self.f]}, self.criterios)

    def test_repeticao_nao_compensa_instituicao_divergente(self):
        self.f.update(curso="Mestrado em Desenvolvimento Regional", instituicao="Universidade Fictícia")
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao({"formacao": [self.f]})
        with self.assertRaises(DivergenciaFormacaoError):
            validar_formacao_automatica({"formacao": [self.f]}, self.criterios)

    def test_repeticao_aceita_andamento_sem_converter_em_conclusao(self):
        self.f.update(curso="Mestrado em Desenvolvimento Regional", situacao="Em andamento")
        evidencia=validar_populacao({"formacao": [self.f]})
        self.assertEqual(evidencia['situacao_lattes'],'Em andamento')
        self.assertFalse(evidencia['conclusao_confirmada_no_lattes'])

    def test_curso_sem_repeticao_e_variantes_de_caixa(self):
        for curso in ["Desenvolvimento Regional", " MESTRADO EM DESENVOLVIMENTO  REGIONAL "]:
            self.f["curso"] = curso
            validar_populacao({"formacao": [self.f]})


if __name__ == "__main__":
    unittest.main()
