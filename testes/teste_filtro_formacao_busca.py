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
        self.nova = Mock(return_value={"id": "FORMULARIO_NOVO"})
        with patch.object(fluxo, "_buscar_e_extrair", side_effect=efeitos) as interna, \
             patch.object(fluxo, "preparar_nova_consulta", self.nova), \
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
        self.nova.assert_not_called()
        self.assertEqual(interna.call_args.kwargs["instituicao"], V1)
        self.assertTrue(interna.call_args.kwargs["filtrar"])
        self.assertEqual(interna.call_args.kwargs["tentadas"], [V1])

    def test_sem_resultados_passa_para_a_variacao_seguinte(self):
        resultado, erro, interna = self.executar([SemResultadosError("0"), {"id": 2}])
        self.assertEqual(resultado, {"id": 2})
        self.assertEqual([c.kwargs["instituicao"] for c in interna.call_args_list], [V1, V2])
        self.assertEqual(interna.call_args_list[1].kwargs["tentadas"], [V1, V2])
        # Antes da segunda variação volta ao formulário e usa a aba nova.
        self.nova.assert_called_once_with()
        self.assertEqual(interna.call_args_list[1].kwargs["aba_busca"], {"id": "FORMULARIO_NOVO"})
        self.assertNotEqual(interna.call_args_list[0].kwargs["aba_busca"], {"id": "FORMULARIO_NOVO"})

    def test_variacoes_sem_resultado_terminam_na_busca_sem_filtro(self):
        resultado, erro, interna = self.executar(
            [SemResultadosError("0"), SemResultadosError("0"), {"id": 5}])
        self.assertEqual(resultado, {"id": 5})
        self.assertEqual([c.kwargs["instituicao"] for c in interna.call_args_list], [V1, V2, None])
        self.assertEqual(interna.call_args_list[2].kwargs["tentadas"], [V1, V2, None])
        self.assertEqual(self.nova.call_count, 2)

    def test_sem_resultado_tambem_sem_filtro_e_busca_completa_sem_resultados(self):
        _, erro, interna = self.executar([SemResultadosError("0")] * 3)
        self.assertIs(type(erro), SemResultadosError)
        self.assertEqual(interna.call_count, 3)

    def test_sem_filtro_nao_e_tentado_quando_so_as_variacoes_sao_pedidas(self):
        _, erro, interna = self.executar([SemResultadosError("0"), SemResultadosError("0")],
                                         instituicoes=(V1, V2))
        self.assertIsInstance(erro, fluxo.SemResultadosFiltradosError)
        self.assertEqual(erro.motivo, "busca_filtrada_sem_resultados")
        self.assertEqual(interna.call_count, 2)

    def test_formacao_nao_confirmada_tenta_a_proxima_e_mantem_a_evidencia(self):
        primeira = pendente("sem_formacao")
        _, erro, _ = self.executar([primeira, SemResultadosError("0")], instituicoes=(V1, V2))
        self.assertIs(erro, primeira)

    def test_formacao_nao_confirmada_em_todas_relanca_a_ultima(self):
        primeira, segunda = pendente("sem_formacao"), pendente("sem_formacao")
        _, erro, interna = self.executar([primeira, segunda], instituicoes=(V1, V2))
        self.assertIs(erro, segunda)
        self.assertEqual(interna.call_count, 2)

    def test_filtro_com_resultados_sem_confirmacao_tambem_chega_a_busca_sem_filtro(self):
        resultado, erro, interna = self.executar(
            [pendente("sem_formacao"), pendente("sem_formacao"), {"id": 6}])
        self.assertEqual(resultado, {"id": 6})
        self.assertIsNone(erro)
        self.assertEqual([c.kwargs["instituicao"] for c in interna.call_args_list], [V1, V2, None])

    def test_sem_confirmacao_nem_sem_filtro_mantem_a_evidencia_da_busca_completa(self):
        ultima = pendente("sem_formacao")
        _, erro, interna = self.executar([pendente("sem_formacao"), pendente("sem_formacao"), ultima])
        self.assertIs(erro, ultima)
        self.assertEqual(interna.call_count, 3)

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


class TestFalhaDePreparacao(unittest.TestCase):
    def test_mensagem_informa_a_etapa_e_o_motivo(self):
        with patch.object(fluxo, "preencher_nome_busca"), \
             patch.object(fluxo, "definir_filtro_formacao",
                          side_effect=RuntimeError("Controle do filtro de formação indisponível.")), \
             patch("builtins.print"):
            with self.assertRaises(fluxo.PreparacaoBuscaError) as contexto:
                fluxo._buscar_e_extrair("Pessoa Fictícia", egresso=EGRESSO, aba_busca={"id": "A"},
                                        verificacao_anterior=None, filtrar=True, instituicao="FURB",
                                        tentadas=["FURB"])
        mensagem = str(contexto.exception)
        self.assertIn("Etapa: aplicar o filtro de formação", mensagem)
        self.assertIn("Controle do filtro de formação indisponível", mensagem)
        self.assertNotIn("Pessoa Fictícia", mensagem)


class TestRepertorioDeInstituicoes(unittest.TestCase):
    """Registra como a instituição aparece quando a pessoa só é achada sem filtro."""

    def formacao(self, instituicao, sigla=None, tipo="Mestrado"):
        return {"tipo_formacao": tipo, "curso": "Mestrado em Desenvolvimento Regional",
                "instituicao": instituicao, "sigla_instituicao": sigla}

    def executar(self, selecionar, tentadas):
        saidas = []
        with patch.object(fluxo, "preencher_nome_busca"), \
             patch.object(fluxo, "definir_filtro_formacao"), \
             patch.object(fluxo, "conferir_filtro_formacao"), \
             patch.object(fluxo, "acionar_busca"), \
             patch.object(fluxo, "aguardar_resultados", return_value={"resultados": [{"x": 1}]}), \
             patch.object(fluxo, "selecionar_com_paginacao", side_effect=selecionar), \
             patch.object(fluxo, "validar_populacao", return_value={}), \
             patch.object(fluxo, "validar_formacao_automatica", return_value={"divergencia_ano_fila": False}), \
             patch("builtins.print", side_effect=lambda *a, **k: saidas.append(" ".join(map(str, a)))):
            try:
                resultado = fluxo._buscar_e_extrair(
                    "Pessoa Fictícia", egresso=EGRESSO, aba_busca={"id": "A"}, verificacao_anterior=None,
                    filtrar=True, instituicao=None, tentadas=tentadas)
                erro = None
            except Exception as falha:
                resultado, erro = None, falha
        return resultado, erro, "\n".join(saidas)

    def achado(self, formacoes):
        curriculo = {"formacao": formacoes, "verificacao_selecao": {"estado": "unico"}}
        leitura = {"_curriculo_verificado": curriculo,
                   "selecao_automatica": {"motivo": "m", "criterios": {}}}
        return lambda *a, **k: (leitura, {"nome": "Pessoa Fictícia"})

    def test_variacao_nova_fica_registrada_no_pacote_e_no_terminal(self):
        resultado, erro, saida = self.executar(
            self.achado([self.formacao("Univ. Reg. de Blumenau", "FURB")]), [V1, V2, None])
        self.assertIsNone(erro)
        filtro = resultado["verificacao_selecao"]["filtro_formacao"]
        self.assertTrue(filtro["variacao_fora_do_filtro"])
        self.assertEqual(filtro["instituicao_no_curriculo"],
                         [{"instituicao": "Univ. Reg. de Blumenau", "sigla": "FURB"}])
        self.assertIn("Univ. Reg. de Blumenau", saida)

    def test_instituicao_ja_coberta_pelo_filtro_pede_investigacao(self):
        resultado, erro, saida = self.executar(
            self.achado([self.formacao("Fundação Universidade Regional de Blumenau")]), [V1, V2, None])
        filtro = resultado["verificacao_selecao"]["filtro_formacao"]
        self.assertFalse(filtro["variacao_fora_do_filtro"])
        self.assertIn("investigar", saida)

    def test_so_o_nivel_da_fila_conta_e_nao_repete_instituicao(self):
        resultado, _, _ = self.executar(self.achado([
            self.formacao("Outra Instituição", tipo="Doutorado"),
            self.formacao("Instituição A"), self.formacao("Instituição A")]), [V1, None])
        registros = resultado["verificacao_selecao"]["filtro_formacao"]["instituicao_no_curriculo"]
        self.assertEqual([r["instituicao"] for r in registros], ["Instituição A"])

    def test_busca_sem_filtro_unica_nao_registra_repertorio(self):
        resultado, _, _ = self.executar(self.achado([self.formacao("Instituição A")]), [None])
        self.assertNotIn("instituicao_no_curriculo", resultado["verificacao_selecao"]["filtro_formacao"])

    def test_sem_formacao_sem_filtro_lista_instituicoes_nao_reconhecidas(self):
        relatorio = {"estado": "sem_formacao", "candidatos": [
            {"dados": {"formacao": [self.formacao("Univ. Reg. de Blumenau"),
                                    self.formacao("Fundação Universidade Regional de Blumenau")]}}]}
        def selecionar(*a, **k):
            raise SelecaoPendenteError(relatorio)
        _, erro, saida = self.executar(selecionar, [V1, V2, None])
        self.assertIsInstance(erro, SelecaoPendenteError)
        filtro = erro.verificacao_selecao["filtro_formacao"]
        self.assertEqual([x["instituicao"] for x in filtro["instituicoes_nao_reconhecidas"]],
                         ["Univ. Reg. de Blumenau"])
        self.assertIn("Univ. Reg. de Blumenau", saida)
