import unittest

from coleta.organizacao_pacotes import desatualizado
from coleta.populacao import (ForaDaPopulacaoError, curso_e_desenvolvimento_regional,
                              nivel_do_curriculo, validar_populacao)
from coleta.selecao_resultado import DivergenciaFormacaoError, validar_formacao_automatica
from coleta.verificacao_candidatos import descrever_resultado_formacao

FURB = "Universidade Regional de Blumenau"


def formacao(tipo, situacao="concluida", curso="Desenvolvimento Regional", instituicao=FURB):
    return {"tipo_formacao": tipo, "curso": curso, "instituicao": instituicao, "situacao": situacao}


def curriculo(*formacoes, resumo=None):
    return {"formacao": list(formacoes), "resumo_curriculo": resumo,
            "ultima_atualizacao_lattes": "01/01/2026"}


class TestDoutorado(unittest.TestCase):

    def test_doutorado_concluido_e_incluido(self):
        evidencia = validar_populacao(curriculo(formacao("Doutorado")), "Doutorado")
        self.assertEqual(evidencia["formacao_numero"], 1)
        self.assertEqual(evidencia["criterio"], "Doutorado concluído em Desenvolvimento Regional na FURB")
        self.assertNotIn("situacao_lattes", evidencia)

    def test_doutorado_em_andamento_e_incluido_e_sinalizado(self):
        evidencia = validar_populacao(
            curriculo(formacao("Doutorado", situacao="em andamento")), "Doutorado")
        self.assertEqual(evidencia["criterio"],
                         "Doutorado em andamento em Desenvolvimento Regional na FURB, conforme Lattes")
        self.assertEqual(evidencia["situacao_lattes"], "Em andamento")
        self.assertIs(evidencia["conclusao_confirmada_no_lattes"], False)
        self.assertEqual(evidencia["ultima_atualizacao_lattes"], "01/01/2026")
        # Coluna do mestrado não é aplicada ao doutorado (decisão pendente).
        self.assertNotIn("conclusao_mestrado_nao_atualizada", evidencia)

    def test_prefere_concluido_e_acha_a_formacao_certa(self):
        evidencia = validar_populacao(curriculo(
            formacao("Mestrado"),
            formacao("Doutorado", situacao="em andamento"),
            formacao("Doutorado")), "Doutorado")
        self.assertEqual(evidencia["formacao_numero"], 3)

    def test_so_mestrado_nao_vale_para_doutorado(self):
        with self.assertRaises(ForaDaPopulacaoError) as contexto:
            validar_populacao(curriculo(formacao("Mestrado")), "Doutorado")
        self.assertIn("doutorado", str(contexto.exception))

    def test_doutorado_em_outro_curso_ou_outra_instituicao_nao_vale(self):
        for f in (formacao("Doutorado", curso="Administração"),
                  formacao("Doutorado", instituicao="Universidade Fictícia")):
            with self.subTest(f=f):
                with self.assertRaises(ForaDaPopulacaoError):
                    validar_populacao(curriculo(f), "Doutorado")

    def test_doutorado_sem_curso_nao_e_completado_pelo_resumo(self):
        sem_curso = formacao("Doutorado", curso=None)
        resumo = "Doutor em Desenvolvimento Regional pela Universidade Regional de Blumenau."
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao(curriculo(sem_curso, resumo=resumo), "Doutorado")

    def test_nivel_sem_criterio_e_recusado(self):
        with self.assertRaises(ValueError):
            validar_populacao(curriculo(formacao("Doutorado")), "Graduação")


class TestConferenciaAutomaticaDoDoutorado(unittest.TestCase):
    CRITERIOS = {"nome": "Pessoa Fictícia", "nivel_formacao": "Doutorado",
                 "curso": "Desenvolvimento Regional", "instituicao": "FURB", "ano_conclusao": 2023}

    def test_doutorado_em_andamento_e_aceito_e_sinalizado(self):
        dados = curriculo(formacao("Doutorado", situacao="Em andamento"))
        dados["formacao"][0].update(ano_inicio=2018, ano_fim=None)
        resultado = validar_formacao_automatica(dados, self.CRITERIOS)
        self.assertEqual(resultado["situacao_lattes"], "Em andamento")
        self.assertIs(resultado["conclusao_confirmada_no_lattes"], False)
        self.assertIsNone(resultado["ano_utilizado"])
        self.assertIs(resultado["divergencia_ano_fila"], False)
        self.assertEqual(resultado["ultima_atualizacao_lattes"], "01/01/2026")

    def test_doutorado_concluido_continua_comparando_o_ano_de_fim(self):
        dados = curriculo(formacao("Doutorado"))
        dados["formacao"][0].update(ano_fim=2023)
        resultado = validar_formacao_automatica(dados, self.CRITERIOS)
        self.assertEqual(resultado["ano_utilizado"], 2023)
        self.assertIs(resultado["divergencia_ano_fila"], False)

    def test_sem_doutorado_em_dr_na_furb_continua_recusado(self):
        with self.assertRaises(DivergenciaFormacaoError):
            validar_formacao_automatica(curriculo(formacao("Mestrado")), self.CRITERIOS)


class TestCursoComPontoAntesDoConceito(unittest.TestCase):

    def test_ponto_apos_regional_e_aceito(self):
        for texto in ("Desenvolvimento Regional. (Conceito CAPES 5)", "Desenvolvimento Regional.",
                      "Doutorado em Desenvolvimento Regional. (Conceito CAPES 5)"):
            with self.subTest(texto=texto):
                self.assertTrue(curso_e_desenvolvimento_regional(texto, "Doutorado"))

    def test_formas_ja_aceitas_continuam(self):
        for texto in ("Desenvolvimento Regional", "Desenvolvimento Regional (Conceito CAPES 5)",
                      "Desenvolvimento Regional - CAPES 4"):
            with self.subTest(texto=texto):
                self.assertTrue(curso_e_desenvolvimento_regional(texto, "Doutorado"))
                self.assertTrue(curso_e_desenvolvimento_regional(texto))

    def test_outros_cursos_continuam_recusados(self):
        for texto in ("Desenvolvimento Regional e Meio Ambiente", "Desenvolvimento Regional.. (Conceito CAPES 5)",
                      "Desenvolvimento Regional. Administração", "Desenvolvimento Local."):
            with self.subTest(texto=texto):
                self.assertFalse(curso_e_desenvolvimento_regional(texto, "Doutorado"))

    def test_doutorado_com_esse_curso_entra_na_populacao(self):
        evidencia = validar_populacao(
            curriculo(formacao("Doutorado", curso="Desenvolvimento Regional. (Conceito CAPES 5)")), "Doutorado")
        self.assertEqual(evidencia["criterio"], "Doutorado concluído em Desenvolvimento Regional na FURB")


class TestDescricaoPorNivel(unittest.TestCase):

    def test_doutorado_em_andamento_e_descrito_como_doutorado(self):
        dados = curriculo(formacao("Doutorado", situacao="em andamento"))
        texto = descrever_resultado_formacao({"dados": dados, "elegivel": True}, "Doutorado")
        self.assertTrue(texto.startswith("Doutorado em Desenvolvimento Regional na FURB declarado em andamento"))
        texto = descrever_resultado_formacao({"dados": dados, "elegivel": False}, "Doutorado")
        self.assertIn("Doutorado em Desenvolvimento Regional na FURB identificado, mas declarado", texto)

    def test_sem_nivel_continua_descrevendo_mestrado(self):
        dados = curriculo(formacao("Mestrado", situacao="em andamento"))
        texto = descrever_resultado_formacao({"dados": dados, "elegivel": True})
        self.assertTrue(texto.startswith("Mestrado em Desenvolvimento Regional na FURB declarado em andamento"))


class TestNivelDoCurriculo(unittest.TestCase):

    def test_usa_o_nivel_da_fila_de_origem(self):
        for nivel in ("Mestrado", "Doutorado"):
            with self.subTest(nivel=nivel):
                self.assertEqual(nivel_do_curriculo({"origem_fila": {"nivel_formacao": nivel}}), nivel)

    def test_sem_origem_ou_com_nivel_invalido_vale_mestrado(self):
        for dados in ({}, None, {"origem_fila": None}, {"origem_fila": {}},
                      {"origem_fila": {"nivel_formacao": "Graduação"}}):
            with self.subTest(dados=dados):
                self.assertEqual(nivel_do_curriculo(dados), "Mestrado")

    def test_doutorado_em_andamento_nao_vai_para_a_pasta_de_desatualizados_do_mestrado(self):
        dados = {**curriculo(formacao("Doutorado", situacao="em andamento")),
                 "origem_fila": {"nivel_formacao": "Doutorado"}}
        self.assertFalse(desatualizado(dados))

    def test_mestrado_em_andamento_continua_desatualizado(self):
        dados = {**curriculo(formacao("Mestrado", situacao="em andamento")),
                 "origem_fila": {"nivel_formacao": "Mestrado"}}
        self.assertTrue(desatualizado(dados))
        self.assertTrue(desatualizado(curriculo(formacao("Mestrado", situacao="em andamento"))))


class TestMestradoNaoMudou(unittest.TestCase):

    def test_padrao_e_mestrado(self):
        evidencia = validar_populacao(curriculo(formacao("Mestrado")))
        self.assertEqual(evidencia["criterio"], "Mestrado concluído em Desenvolvimento Regional na FURB")

    def test_mestrado_em_andamento_mantem_a_coluna_propria(self):
        evidencia = validar_populacao(curriculo(formacao("Mestrado", situacao="em andamento")))
        self.assertIs(evidencia["conclusao_mestrado_nao_atualizada"], True)
        self.assertEqual(evidencia["criterio"],
                         "Mestrado em andamento em Desenvolvimento Regional na FURB, conforme Lattes")

    def test_doutorado_nao_vale_para_mestrado(self):
        with self.assertRaises(ForaDaPopulacaoError) as contexto:
            validar_populacao(curriculo(formacao("Doutorado")))
        self.assertIn("mestrado", str(contexto.exception))


if __name__ == "__main__":
    unittest.main()
