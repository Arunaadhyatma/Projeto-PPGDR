import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coleta import coleta_lote_assistida as fluxo
from coleta.validacoes_locais import CAMPOS_LISTAS


def candidato(numero, ano, status="pendente", nivel="Mestrado"):
    return {"id_fila": f"FILA_{numero:04d}", "nivel_formacao": nivel,
            "ano_defesa_informado": ano, "nome_busca": f"Pessoa Fictícia {numero}",
            "status_coleta": status}


def curriculo(numero):
    return {**{campo: [] for campo in CAMPOS_LISTAS},
            "id_lattes": f"{numero:016d}", "resumo_curriculo": None,
            "ultima_atualizacao_lattes": None, "html_validacao": "<p>Conteúdo fictício</p>"}


def sem_pergunta(*args, **kwargs):
    raise AssertionError("O modo sem perguntas não deve pedir resposta ao operador.")


class TestLeituraDeArgumentos(unittest.TestCase):
    def test_sem_argumentos_mantem_o_menu_interativo(self):
        argumentos = fluxo._ler_argumentos([])
        self.assertIsNone(argumentos.nivel)
        with patch("builtins.input", side_effect=["0"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fluxo.main(), 0)

    def test_aceita_nivel_anos_e_quantidade(self):
        argumentos = fluxo._ler_argumentos(["--nivel", "mestrado", "--anos", "2015", "2016", "--quantidade", "2"])
        self.assertEqual((argumentos.nivel, argumentos.anos, argumentos.quantidade),
                         ("mestrado", [2015, 2016], 2))
        self.assertFalse(argumentos.simular)

    def test_opcoes_sem_nivel_sao_recusadas(self):
        for opcoes in (["--anos", "2015"], ["--quantidade", "2"], ["--simular"]):
            with self.subTest(opcoes=opcoes), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as erro:
                    fluxo._ler_argumentos(opcoes)
                self.assertEqual(erro.exception.code, 2)

    def test_nivel_desconhecido_e_recusado(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            fluxo._ler_argumentos(["--nivel", "livre-docencia"])


class TestSequenciaDeAnos(unittest.TestCase):
    def setUp(self):
        self.diretorio = tempfile.TemporaryDirectory()
        self.addCleanup(self.diretorio.cleanup)
        self.fila = Path(self.diretorio.name) / "restritos"
        self.fila.mkdir()
        self.pasta = Path(self.diretorio.name) / "validacao"
        candidatos = [candidato(1, 2015), candidato(2, 2015), candidato(3, 2016),
                      candidato(4, 2014), candidato(5, 2015, status="coletado"),
                      candidato(6, 2015, nivel="Doutorado")]
        (self.fila / "fila_candidatos_mestrado.json").write_text(
            json.dumps({"candidatos": [c for c in candidatos if c["nivel_formacao"] == "Mestrado"]}),
            encoding="utf-8")
        self.chamadas = []

    def executar(self, opcoes, resultados=None):
        """Roda a sequência com executar_lote simulado; devolve (código, chamadas, saída)."""
        fila_de_resultados = list(resultados or [])

        def falso(lote, *, pasta, interativo, resultado, **resto):
            self.chamadas.append({"ids": [x["id_fila"] for x in lote], "interativo": interativo})
            resultado.update(fila_de_resultados.pop(0) if fila_de_resultados
                             else {"motivo_interrupcao": None, "completo": True})
            return Path(pasta) / "pacote_ficticio.json"

        argumentos = fluxo._ler_argumentos(opcoes)
        saida = io.StringIO()
        with patch.object(fluxo, "executar_lote", side_effect=falso), \
             patch("builtins.input", side_effect=sem_pergunta), contextlib.redirect_stdout(saida):
            codigo = fluxo._coletar_sem_perguntas(argumentos, pasta=self.pasta, pasta_fila=self.fila)
        return codigo, self.chamadas, saida.getvalue()

    def test_coleta_um_lote_por_ano_na_ordem_pedida_sem_perguntas(self):
        codigo, chamadas, _ = self.executar(["--nivel", "mestrado", "--anos", "2016", "2015"])
        self.assertEqual(codigo, 0)
        self.assertEqual([c["ids"] for c in chamadas], [["FILA_0003"], ["FILA_0001", "FILA_0002"]])
        self.assertTrue(all(c["interativo"] is False for c in chamadas))

    def test_sem_anos_faz_um_unico_lote_com_todos_os_pendentes_do_nivel(self):
        _, chamadas, _ = self.executar(["--nivel", "mestrado"])
        self.assertEqual([c["ids"] for c in chamadas], [["FILA_0001", "FILA_0002", "FILA_0003", "FILA_0004"]])

    def test_quantidade_vale_por_ano(self):
        _, chamadas, _ = self.executar(["--nivel", "mestrado", "--anos", "2015", "2016", "--quantidade", "1"])
        self.assertEqual([c["ids"] for c in chamadas], [["FILA_0001"], ["FILA_0003"]])

    def test_ano_repetido_conta_uma_vez(self):
        _, chamadas, _ = self.executar(["--nivel", "mestrado", "--anos", "2016", "2016"])
        self.assertEqual(len(chamadas), 1)

    def test_ano_sem_pendentes_e_pulado_e_a_sequencia_segue(self):
        codigo, chamadas, saida = self.executar(["--nivel", "mestrado", "--anos", "1999", "2016"])
        self.assertEqual(codigo, 0)
        self.assertEqual([c["ids"] for c in chamadas], [["FILA_0003"]])
        self.assertIn("Nenhum candidato pendente nesta etapa", saida)

    def test_lote_parcial_sem_interrupcao_nao_para_a_sequencia(self):
        codigo, chamadas, _ = self.executar(
            ["--nivel", "mestrado", "--anos", "2015", "2016"],
            resultados=[{"motivo_interrupcao": None, "completo": False}])
        self.assertEqual(codigo, 0)
        self.assertEqual(len(chamadas), 2)

    def test_interrupcao_para_a_sequencia_e_nao_inicia_o_proximo_ano(self):
        codigo, chamadas, saida = self.executar(
            ["--nivel", "mestrado", "--anos", "2015", "2016"],
            resultados=[{"motivo_interrupcao": "erro_EstadoColetaError", "completo": False}])
        self.assertEqual(codigo, 1)
        self.assertEqual(len(chamadas), 1)
        self.assertIn("Sequência encerrada na etapa 1/2", saida)

    def test_simular_lista_sem_coletar(self):
        codigo, chamadas, saida = self.executar(["--nivel", "mestrado", "--anos", "2015", "--simular"])
        self.assertEqual(codigo, 0)
        self.assertEqual(chamadas, [])
        self.assertIn("Pessoa Fictícia 1", saida)
        self.assertIn("Simulação: nenhuma busca foi iniciada", saida)

    def test_opcao_invalida_e_recusada_antes_de_qualquer_coleta(self):
        with self.assertRaises(ValueError):
            self.executar(["--nivel", "mestrado", "--anos", "2015", "2016", "--quantidade", "0"])
        self.assertEqual(self.chamadas, [])

    def test_fila_inexistente_e_informada_sem_traceback_pelo_modo_completo(self):
        argumentos = fluxo._ler_argumentos(["--nivel", "doutorado", "--anos", "2015"])
        saida = io.StringIO()
        with patch.object(fluxo, "_coletar_sem_perguntas",
                          side_effect=FileNotFoundError("fila ausente")), contextlib.redirect_stdout(saida):
            codigo = fluxo._executar_modo_sem_perguntas(argumentos)
        self.assertEqual(codigo, 1)
        self.assertIn("FileNotFoundError", saida.getvalue())

    def test_ctrl_c_na_sequencia_cancela_com_codigo_130(self):
        argumentos = fluxo._ler_argumentos(["--nivel", "mestrado"])
        with patch.object(fluxo, "_coletar_sem_perguntas", side_effect=KeyboardInterrupt), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fluxo._executar_modo_sem_perguntas(argumentos), 130)


class TestExecutarLoteSemPerguntas(unittest.TestCase):
    def setUp(self):
        self.lote = [candidato(i, 2015) for i in (1, 2, 3)]

    def executar(self, resultados, **opcoes):
        resultado = {}
        with tempfile.TemporaryDirectory() as pasta, \
             patch.object(fluxo, "executar_busca_assistida", side_effect=resultados), \
             patch.object(fluxo, "preparar_nova_consulta"), \
             patch("builtins.input", side_effect=sem_pergunta), contextlib.redirect_stdout(io.StringIO()):
            caminho = fluxo.executar_lote(self.lote, pasta=Path(pasta), resultado=resultado, **opcoes)
            pacote = json.loads(caminho.read_text(encoding="utf-8")) if caminho else None
        return pacote, resultado

    def test_pessoa_sem_curriculo_encerra_o_lote_preservando_o_que_ja_foi_coletado(self):
        pacote, resultado = self.executar([curriculo(1), None, curriculo(3)], interativo=False)
        contexto = pacote["conteudo"]["contexto_lote"]
        self.assertEqual(len(pacote["conteudo"]["curriculos"]), 1)
        self.assertEqual([x["estado"] for x in contexto["selecionados"]],
                         ["extraido", "nao_concluido", "pendente"])
        self.assertEqual(contexto["motivo_interrupcao"], "busca_sem_extracao")
        self.assertEqual(resultado, {"motivo_interrupcao": "busca_sem_extracao", "completo": False})
        self.assertEqual(pacote["parecer"]["estado"], "pendente")

    def test_lote_completo_informa_resultado_sem_interrupcao(self):
        pacote, resultado = self.executar([curriculo(i) for i in (1, 2, 3)], interativo=False)
        self.assertEqual(resultado, {"motivo_interrupcao": None, "completo": True})
        self.assertEqual(len(pacote["conteudo"]["curriculos"]), 3)

    def test_falha_tecnica_informa_o_motivo_ao_chamador(self):
        _, resultado = self.executar([curriculo(1), RuntimeError("falha fictícia")], interativo=False)
        self.assertEqual(resultado["motivo_interrupcao"], "erro_RuntimeError")
        self.assertFalse(resultado["completo"])

    def test_falha_tecnica_registra_o_texto_do_erro_no_pacote(self):
        pacote, _ = self.executar([curriculo(1), RuntimeError("falha fictícia")], interativo=False)
        self.assertEqual(pacote["conteudo"]["contexto_lote"]["detalhe_interrupcao"], "falha fictícia")

    def test_busca_filtrada_sem_resultados_registra_o_motivo_proprio(self):
        from coleta.busca_assistida import SemResultadosFiltradosError
        pacote, _ = self.executar([curriculo(1), SemResultadosFiltradosError("0"), curriculo(3)],
                                  interativo=False)
        estados = {x["id_fila"]: x for x in pacote["conteudo"]["contexto_lote"]["selecionados"]}
        self.assertEqual(estados["FILA_0002"]["estado"], "pulado_sem_extracao")
        self.assertEqual(estados["FILA_0002"]["motivo"], "busca_filtrada_sem_resultados")
        self.assertEqual(estados["FILA_0003"]["estado"], "extraido")

    def test_busca_sem_resultados_comum_mantem_o_motivo_antigo(self):
        from coleta.espera_resultados import SemResultadosError
        pacote, _ = self.executar([curriculo(1), SemResultadosError("0"), curriculo(3)], interativo=False)
        estados = {x["id_fila"]: x for x in pacote["conteudo"]["contexto_lote"]["selecionados"]}
        self.assertEqual(estados["FILA_0002"]["motivo"], "busca_concluida_sem_resultados")

    def test_modo_interativo_continua_perguntando_p_ou_e(self):
        resultado = {}
        with tempfile.TemporaryDirectory() as pasta, \
             patch.object(fluxo, "executar_busca_assistida", side_effect=[curriculo(1), None]), \
             patch.object(fluxo, "preparar_nova_consulta"), \
             patch("builtins.input", side_effect=["e"]) as pergunta, contextlib.redirect_stdout(io.StringIO()):
            fluxo.executar_lote(self.lote, pasta=Path(pasta), resultado=resultado)
        pergunta.assert_called_once()
        self.assertEqual(resultado["motivo_interrupcao"], "busca_sem_extracao")


if __name__ == "__main__":
    unittest.main()
