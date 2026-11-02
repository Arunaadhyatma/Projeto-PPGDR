import json
import unittest
from unittest.mock import Mock, patch

from coleta import busca_assistida as fluxo
from coleta import busca_lattes
from coleta.espera_resultados import SemResultadosError

ABA = {"type": "page", "url": "https://buscatextual.cnpq.br/buscatextual/busca.do"}
V1 = "Universidade Regional de Blumenau"


def aplicado(nivel, instituicao):
    estado = {"nivel": nivel, "pais": "0", "regiao": "0", "uf": "0", "instituicao": instituicao}
    return {"filtro": estado, "marcado": True, "estado": dict(estado)}


class TestFiltroDoNivel(unittest.TestCase):

    def test_padrao_continua_mestrado(self):
        self.assertEqual(busca_lattes.filtro_formacao_do_nivel()["nivel"], "Mestrado")
        self.assertEqual(busca_lattes.filtro_formacao_do_nivel(), busca_lattes.FILTRO_FORMACAO)

    def test_doutorado_muda_so_o_nivel(self):
        esperado = {**busca_lattes.FILTRO_FORMACAO, "nivel": "Doutorado"}
        self.assertEqual(busca_lattes.filtro_formacao_do_nivel("Doutorado"), esperado)

    def test_nivel_sem_filtro_definido_e_recusado(self):
        for nivel in ("Graduação", "", None, "doutorado"):
            with self.subTest(nivel=nivel):
                with self.assertRaises(ValueError):
                    busca_lattes.filtro_formacao_do_nivel(nivel)


class TestDefinirEConferirComDoutorado(unittest.TestCase):

    def test_definir_envia_doutorado_e_confirma(self):
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value=aplicado("Doutorado", V1)) as executar:
            resultado = busca_lattes.definir_filtro_formacao(ABA, V1, nivel="Doutorado")
        self.assertIn('"nivel": "Doutorado"', executar.call_args.args[1])
        self.assertNotIn('"nivel": "Mestrado"', executar.call_args.args[1])
        self.assertEqual(resultado["estado"]["nivel"], "Doutorado")

    def test_definir_rejeita_pagina_que_ficou_em_mestrado(self):
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value=aplicado("Mestrado", V1)):
            with self.assertRaises(RuntimeError):
                busca_lattes.definir_filtro_formacao(ABA, V1, nivel="Doutorado")

    def test_definir_sem_nivel_continua_mestrado(self):
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value=aplicado("Mestrado", V1)) as executar:
            busca_lattes.definir_filtro_formacao(ABA, V1)
        self.assertIn('"nivel": "Mestrado"', executar.call_args.args[1])

    def test_nivel_invalido_nao_acessa_o_navegador(self):
        with patch.object(busca_lattes, "executar_script_busca") as executar:
            with self.assertRaises(ValueError):
                busca_lattes.definir_filtro_formacao(ABA, V1, nivel="Graduação")
            with self.assertRaises(ValueError):
                busca_lattes.conferir_filtro_formacao(ABA, V1, nivel="Graduação")
        executar.assert_not_called()

    def test_conferir_aceita_doutorado_e_recusa_mestrado_residual(self):
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value={"marcado": True, "estado": aplicado("Doutorado", V1)["estado"]}):
            busca_lattes.conferir_filtro_formacao(ABA, V1, nivel="Doutorado")
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value={"marcado": True, "estado": aplicado("Mestrado", V1)["estado"]}):
            with self.assertRaises(RuntimeError):
                busca_lattes.conferir_filtro_formacao(ABA, V1, nivel="Doutorado")
            busca_lattes.conferir_filtro_formacao(ABA, V1)

    def test_sem_filtro_independe_do_nivel(self):
        vazio = {"marcado": False,
                 "estado": {"nivel": "0", "pais": "0", "regiao": "0", "uf": "0", "instituicao": ""}}
        with patch.object(busca_lattes, "executar_script_busca", return_value=vazio):
            busca_lattes.conferir_filtro_formacao(ABA, None, nivel="Doutorado")


class TestFluxoPassaONivelDoCandidato(unittest.TestCase):

    def preparar(self, egresso):
        nomes = ("localizar_aba_busca", "preencher_nome_busca", "definir_filtro_formacao",
                 "conferir_filtro_formacao", "acionar_busca")
        mocks = {nome: Mock() for nome in nomes}
        mocks["aguardar_resultados"] = Mock(side_effect=SemResultadosError("0"))
        with patch.multiple(fluxo, **mocks), patch("builtins.print"):
            with self.assertRaises(SemResultadosError):
                fluxo._buscar_e_extrair("Pessoa Fictícia", egresso=egresso, aba_busca=None,
                                        verificacao_anterior=None, filtrar=True,
                                        instituicao=V1, tentadas=[V1])
        return mocks

    def test_candidato_de_doutorado_usa_filtro_de_doutorado(self):
        mocks = self.preparar({"nome_busca": "Pessoa Fictícia", "nivel_formacao": "Doutorado"})
        self.assertEqual(mocks["definir_filtro_formacao"].call_args.kwargs["nivel"], "Doutorado")
        self.assertEqual(mocks["conferir_filtro_formacao"].call_args.kwargs["nivel"], "Doutorado")

    def test_candidato_de_mestrado_continua_com_mestrado(self):
        mocks = self.preparar({"nome_busca": "Pessoa Fictícia", "nivel_formacao": "Mestrado"})
        self.assertEqual(mocks["definir_filtro_formacao"].call_args.kwargs["nivel"], "Mestrado")

    def test_candidato_sem_nivel_registrado_cai_em_mestrado(self):
        mocks = self.preparar({"nome_busca": "Pessoa Fictícia"})
        self.assertEqual(mocks["definir_filtro_formacao"].call_args.kwargs["nivel"], "Mestrado")


if __name__ == "__main__":
    unittest.main()
