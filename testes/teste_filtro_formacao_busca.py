import unittest
from unittest.mock import Mock, patch

from coleta import busca_assistida as fluxo
from coleta.espera_resultados import SemResultadosError
from coleta.verificacao_candidatos import SelecaoPendenteError

V1, V2 = "Universidade Regional de Blumenau", "FURB"
EGRESSO = {"nome_busca": "Pessoa Fictícia", "nivel_formacao": "Mestrado", "ano_defesa_informado": 2018}


def pendente(estado):
    return SelecaoPendenteError({"estado": estado, "candidatos": []})


class TestVariacoesDoFiltro(unittest.TestCase):

    def executar(self, efeitos, **opcoes):
        with patch.object(fluxo, "_buscar_e_extrair", side_effect=efeitos) as interna, \
             patch("builtins.print"):
            try:
                resultado = fluxo.executar_busca_assistida("Pessoa Fictícia", egresso=EGRESSO, **opcoes)
                erro = None
            except Exception as falha:
                resultado, erro = None, falha
        return resultado, erro, interna

    def test_primeira_variacao_que_funciona_encerra_a_busca(self):
        resultado, erro, interna = self.executar([{"id": 1}])
        self.assertEqual(resultado, {"id": 1})
        self.assertIsNone(erro)
        interna.assert_called_once()
        self.assertEqual(interna.call_args.kwargs["instituicao"], V1)
        self.assertTrue(interna.call_args.kwargs["filtrar"])
        self.assertEqual(interna.call_args.kwargs["tentadas"], [V1])

    def test_sem_resultados_passa_para_a_variacao_seguinte(self):
        resultado, erro, interna = self.executar([SemResultadosError("0"), {"id": 2}])
        self.assertEqual(resultado, {"id": 2})
        self.assertEqual([c.kwargs["instituicao"] for c in interna.call_args_list], [V1, V2])
        self.assertEqual(interna.call_args_list[1].kwargs["tentadas"], [V1, V2])

    def test_todas_sem_resultados_informa_que_a_busca_foi_filtrada(self):
        _, erro, interna = self.executar([SemResultadosError("0"), SemResultadosError("0")])
        self.assertIsInstance(erro, fluxo.SemResultadosFiltradosError)
        self.assertEqual(erro.motivo, "busca_filtrada_sem_resultados")
        self.assertEqual(interna.call_count, 2)

    def test_formacao_nao_confirmada_tenta_a_proxima_e_mantem_a_evidencia(self):
        primeira = pendente("sem_formacao")
        _, erro, _ = self.executar([primeira, SemResultadosError("0")])
        self.assertIs(erro, primeira)

    def test_formacao_nao_confirmada_em_todas_relanca_a_ultima(self):
        primeira, segunda = pendente("sem_formacao"), pendente("sem_formacao")
        _, erro, interna = self.executar([primeira, segunda])
        self.assertIs(erro, segunda)
        self.assertEqual(interna.call_count, 2)

    def test_mais_de_um_confirmado_nao_tenta_outras_variacoes(self):
        ambiguo = pendente("ambiguo")
        _, erro, interna = self.executar([ambiguo, {"id": 3}])
        self.assertIs(erro, ambiguo)
        interna.assert_called_once()

    def test_busca_completa_so_quando_pedida(self):
        resultado, _, interna = self.executar([{"id": 4}], instituicoes=(None,))
        self.assertEqual(resultado, {"id": 4})
        self.assertIsNone(interna.call_args.kwargs["instituicao"])

    def test_sem_resultados_na_busca_completa_mantem_o_erro_original(self):
        _, erro, _ = self.executar([SemResultadosError("0")], instituicoes=(None,))
        self.assertIs(type(erro), SemResultadosError)

    def test_uso_manual_sem_egresso_nao_usa_filtro(self):
        with patch.object(fluxo, "_buscar_e_extrair", return_value={"id": 5}) as interna:
            fluxo.executar_busca_assistida("Pessoa Fictícia")
        self.assertFalse(interna.call_args.kwargs["filtrar"])
        self.assertEqual(interna.call_args.kwargs["tentadas"], [])

    def test_exige_ao_menos_uma_variacao(self):
        with self.assertRaises(ValueError):
            fluxo.executar_busca_assistida("Pessoa Fictícia", egresso=EGRESSO, instituicoes=())


class TestPreparoDoFiltro(unittest.TestCase):

    def preparar(self, **falhas):
        ordem = []

        def marca(nome):
            def chamada(*args, **kwargs):
                ordem.append(nome)
                if nome in falhas:
                    raise falhas[nome]
            return chamada

        nomes = ("localizar_aba_busca", "preencher_nome_busca", "definir_filtro_formacao",
                 "conferir_filtro_formacao", "acionar_busca")
        mocks = {nome: Mock(side_effect=marca(nome)) for nome in nomes}
        mocks["aguardar_resultados"] = Mock(side_effect=SemResultadosError("0"))
        with patch.multiple(fluxo, **mocks), patch("builtins.print"):
            try:
                fluxo._buscar_e_extrair("Pessoa Fictícia", egresso=EGRESSO, aba_busca=None,
                                        verificacao_anterior=None, filtrar=True,
                                        instituicao=V1, tentadas=[V1])
                erro = None
            except Exception as falha:
                erro = falha
        return ordem, erro, mocks

    def test_filtro_e_aplicado_e_conferido_antes_de_acionar_a_busca(self):
        ordem, erro, mocks = self.preparar()
        self.assertEqual(ordem, ["localizar_aba_busca", "preencher_nome_busca", "definir_filtro_formacao",
                                 "conferir_filtro_formacao", "acionar_busca"])
        self.assertIsInstance(erro, SemResultadosError)
        mocks["definir_filtro_formacao"].assert_called_once()
        self.assertEqual(mocks["definir_filtro_formacao"].call_args.args[1], V1)
        self.assertEqual(mocks["conferir_filtro_formacao"].call_args.args[1], V1)

    def test_falha_no_filtro_impede_a_pesquisa(self):
        for etapa in ("definir_filtro_formacao", "conferir_filtro_formacao"):
            with self.subTest(etapa=etapa):
                ordem, erro, _ = self.preparar(**{etapa: RuntimeError("falha fictícia")})
                self.assertIsInstance(erro, fluxo.PreparacaoBuscaError)
                self.assertNotIn("acionar_busca", ordem)

    def test_filtro_fica_registrado_na_evidencia_da_selecao(self):
        relatorio = {"estado": "sem_formacao", "candidatos": []}
        falha = SelecaoPendenteError(relatorio)
        nomes = ("localizar_aba_busca", "preencher_nome_busca", "definir_filtro_formacao",
                 "conferir_filtro_formacao", "acionar_busca", "aguardar_resultados")
        mocks = {nome: Mock() for nome in nomes}
        mocks["aguardar_resultados"].return_value = {"estado_resultados": {"quantidade": 2}, "resultados": [1, 2]}
        mocks["selecionar_com_paginacao"] = Mock(side_effect=falha)
        with patch.multiple(fluxo, **mocks), patch("builtins.print"):
            with self.assertRaises(SelecaoPendenteError) as capturado:
                fluxo._buscar_e_extrair("Pessoa Fictícia", egresso=EGRESSO, aba_busca=None,
                                        verificacao_anterior=None, filtrar=True,
                                        instituicao=V2, tentadas=[V1, V2])
        self.assertEqual(capturado.exception.verificacao_selecao["filtro_formacao"],
                         {"nivel_formacao": "Mestrado", "instituicao": V2, "tentativas": [V1, V2]})


if __name__ == "__main__":
    unittest.main()
