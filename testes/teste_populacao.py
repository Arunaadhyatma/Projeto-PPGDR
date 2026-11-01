from copy import deepcopy
import unittest
from unittest.mock import Mock, patch

from coleta.populacao import validar_populacao, ForaDaPopulacaoError
from coleta import busca_assistida as busca
from coleta.selecao_resultado import avaliar_correspondencias
from coleta.conferencia import conferir_conteudo
from testes.populacao_ficticia import formacao_elegivel
from coleta import coleta_lote_assistida as lote
from pathlib import Path


class TestPopulacao(unittest.TestCase):
    def setUp(self):
        self.f = formacao_elegivel()

    def test_aceita_mestrado_concluido(self):
        self.assertEqual(validar_populacao({"formacao": [self.f]})["formacao_numero"], 1)

    def test_aceita_doutor_com_mestrado_elegivel(self):
        self.assertEqual(validar_populacao({"formacao": [{**self.f, "tipo_formacao": "Doutorado"}, self.f]})["formacao_numero"], 2)

    def test_rejeita_so_doutorado(self):
        self.f["tipo_formacao"] = "Doutorado"
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao({"formacao": [self.f]})

    def test_instituicao_curso_tipo_e_situacao_exigem_correspondencia(self):
        for campo, valores in {"situacao": ["Interrompida", None],
                              "curso": ["Desenvolvimento Regional e Meio Ambiente", "Administração", None],
                              "instituicao": ["Universidade Fictícia", None],
                              "tipo_formacao": ["Graduação", "Especialização", None]}.items():
            for valor in valores:
                with self.subTest(campo=campo, valor=valor), self.assertRaises(ForaDaPopulacaoError):
                    validar_populacao({"formacao": [{**self.f, campo: valor}]})

    def test_sigla_nao_compensa_instituicao_divergente(self):
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao({"formacao": [{**self.f, "instituicao": "Outra Universidade", "sigla_instituicao": "FURB"}]})

    def test_resumo_e_vinculo_nao_comprovam_formacao(self):
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao({"resumo_curriculo": "Mestre em Desenvolvimento Regional na FURB", "formacao": []})

    def test_tolera_variantes_reconhecidas_da_furb(self):
        for instituicao in ("FURB", "Universidade Regional de Blumenau", " FUNDAÇÃO UNIVERSIDADE REGIONAL DE BLUMENAU "):
            validar_populacao({"formacao": [{**self.f, "instituicao": instituicao, "curso": " DESENVOLVIMENTO  REGIONAL "}]})

    def test_sem_ano_nao_inventa_ano_para_coorte(self):
        validar_populacao({"formacao": [{**self.f, "ano_obtencao": None, "ano_fim": None}]})
        # Elegibilidade e cruzamento com ano da fila são verificações distintas.

    def test_nao_muta_curriculo(self):
        c = {"formacao": [self.f]}; original = deepcopy(c)
        validar_populacao(c)
        self.assertEqual(c, original)

    def test_pacote_manual_fora_da_populacao_bloqueado(self):
        erros = conferir_conteudo({"curriculos": [{"referencia": "curriculo_001", "dados": {"formacao": []}}]})
        self.assertTrue(any("mestrado concluído" in e for e in erros))


class TestAutomacaoPopulacao(unittest.TestCase):
    def setUp(self):
        self.egresso = {"nome_busca": "Pessoa Fictícia", "nivel_formacao": "Mestrado", "ano_defesa_informado": 2003}
        self.candidato = {"nome": "Pessoa Fictícia", "descricao": "Doutorado em Outra Área", "acao_detalhe": "fictícia"}

    def test_nome_unico_abre_para_validar_sem_inferir_mestrado(self):
        d = avaliar_correspondencias([self.candidato], self.egresso, busca_completa=True)
        self.assertEqual(d["estado"], "automatico")
        self.assertNotIn("formacao_confirmada_no_curriculo", d)

    def test_homonimos_continuam_manuais(self):
        d = avaliar_correspondencias([self.candidato, self.candidato], self.egresso, busca_completa=True)
        self.assertEqual(d["estado"], "manual")

    def test_busca_incompleta_nao_pula_conferencia(self):
        self.assertEqual(avaliar_correspondencias([self.candidato], self.egresso, busca_completa=False)["estado"], "manual")

    def fluxo(self, formacoes, automatico=True):
        nomes = ("preencher_nome_busca","definir_filtro_formacao","conferir_filtro_formacao", "acionar_busca", "aguardar_resultados", "selecionar_com_paginacao",
                 "abrir_detalhes_candidato", "aguardar_detalhes_candidato", "aguardar_previa_candidato",
                 "confirmar_resumo_candidato", "capturar_ids_curriculos", "acionar_abertura_curriculo",
                 "aguardar_curriculo_confirmado", "fechar_aba_extraida")
        mocks = {n: Mock() for n in nomes}
        leitura = {"resultados": [self.candidato]}
        if automatico:
            leitura["selecao_automatica"] = {"motivo": "Nome único", "criterios": {"nome": "Pessoa Fictícia",
                "nivel_formacao": "Mestrado", "curso": "Desenvolvimento Regional", "instituicao": "FURB", "ano_conclusao": 2003}}
        mocks["selecionar_com_paginacao"].return_value = leitura, self.candidato
        mocks["aguardar_curriculo_confirmado"].return_value = {"id": "nova"}, {"formacao": formacoes}
        return mocks

    def test_automatico_nao_pergunta_resumo_e_confirma_formacao_final(self):
        m = self.fluxo([formacao_elegivel()])
        m["confirmar_resumo_candidato"].side_effect = AssertionError("Não deve perguntar")
        with patch.multiple(busca, **m), patch("builtins.print"):
            r = busca.executar_busca_assistida("Pessoa Fictícia", egresso=self.egresso, aba_busca={})
        self.assertTrue(r["selecao_automatica"]["formacao_confirmada_no_curriculo"])
        m["confirmar_resumo_candidato"].assert_not_called()

    def test_fora_da_populacao_nao_retorna_dados(self):
        m = self.fluxo([{**formacao_elegivel(), "tipo_formacao": "Doutorado"}])
        with patch.multiple(busca, **m), patch("builtins.print"), self.assertRaises(ForaDaPopulacaoError) as exc:
            busca.executar_busca_assistida("Pessoa Fictícia", egresso=self.egresso, aba_busca={})
        self.assertTrue(exc.exception.aba_encerrada)
        m["fechar_aba_extraida"].assert_called_once()

    def test_escolha_manual_tambem_exige_mestrado(self):
        m = self.fluxo([], automatico=False)
        m["confirmar_resumo_candidato"].return_value = True
        with patch.multiple(busca, **m), patch("builtins.print"), self.assertRaises(ForaDaPopulacaoError):
            busca.executar_busca_assistida("Pessoa Fictícia", egresso=self.egresso, aba_busca={})

    def test_lote_pula_rejeitado_sem_incluir_dados_nem_pedir_entrada(self):
        candidatos = [{**self.egresso, "id_fila": f"MES_{n:04d}", "status_coleta": "pendente"} for n in (1, 2)]
        erro = ForaDaPopulacaoError("Mestrado não confirmado")
        erro.aba_encerrada = True
        with patch.object(lote, "localizar_rascunho", return_value=None), \
                patch.object(lote, "preparar_nova_consulta"), \
                patch.object(lote, "executar_busca_assistida", side_effect=[erro, {"id_lattes": "1234567890123456"}]), \
                patch.object(lote, "preparar_pacote_validacao", return_value=Path("ficticio.json")) as gerar, \
                patch("builtins.input", side_effect=AssertionError("Não deve pedir entrada")), patch("builtins.print"):
            lote.executar_lote(candidatos)
        self.assertEqual(len(gerar.call_args.args[0]), 1)
        contexto = gerar.call_args.kwargs["contexto_lote"]
        self.assertEqual(contexto["selecionados"][0]["estado"], "formacao_nao_confirmada")
        self.assertFalse(contexto["completo"])

    def test_falha_fechamento_de_rejeitado_nao_inicia_proxima_busca(self):
        m = self.fluxo([])
        m["fechar_aba_extraida"].side_effect = RuntimeError("Fechamento não confirmado")
        with patch.multiple(busca, **m), patch("builtins.print"), self.assertRaisesRegex(RuntimeError, "Fechamento"):
            busca.executar_busca_assistida("Pessoa Fictícia", egresso=self.egresso, aba_busca={})


if __name__ == "__main__":
    unittest.main()
