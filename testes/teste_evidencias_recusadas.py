"""Evidências recusadas ficam auditáveis sem entrar nos dados aprováveis."""
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from coleta import busca_assistida as busca
from coleta import coleta_lote_assistida as lote
from coleta import conferencia, reprocessar_pacote as reprocessamento, revisar_lote
from coleta import rascunho_lote as rascunhos
from coleta.navegador_lattes import processar_html_curriculo
from coleta.pacote_validacao import gerar_pacote_validacao, preparar_pacote_validacao
from coleta.populacao import ForaDaPopulacaoError
from coleta.validacao import calcular_hash, ValidacaoPendenteError
from tratamento import identificadores, persistencia
from coleta import persistencia_fila


RAIZ_TESTES = Path(__file__).resolve().parents[1]


def candidato(numero=1):
    return {"id_fila": f"FICT_{numero}", "nome_busca": f"Pessoa Fictícia {numero}",
            "nivel_formacao": "Mestrado", "ano_defesa_informado": 2007,
            "status_coleta": "pendente"}


def origem(item):
    return {chave: item[chave] for chave in
            ("id_fila", "nivel_formacao", "ano_defesa_informado")}


def html_curriculo(numero=1, *, elegivel=True):
    curso = "Desenvolvimento Regional" if elegivel else "Curso Fictício Diferente"
    return f'''<h2 class="nome">Pessoa Fictícia {numero}</h2>
    <p>ID Lattes: {numero:016d}</p><a name="FormacaoAcademicaTitulacao"></a>
    <div class="data-cell"><div class="layout-cell layout-cell-3">2000 - 2003</div>
    <div class="layout-cell layout-cell-9"><div class="layout-cell-pad-5">
    Mestrado em {curso}.<br>Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>
    Título: Pesquisa fictícia, Ano de Obtenção: 2005.</div></div></div>'''


def curriculo(numero=1, *, elegivel=True):
    html = html_curriculo(numero, elegivel=elegivel)
    return {"id_lattes": f"{numero:016d}", **processar_html_curriculo(html, html),
            "html_validacao": html, "origem_fila": origem(candidato(numero))}


def evidencia(numero=1, *, elegivel=False, extracao_antiga=False):
    registro = curriculo(numero, elegivel=elegivel)
    html = registro.pop("html_validacao")
    if extracao_antiga:
        registro["formacao"][0]["curso"] = "Extração antiga incompleta"
    return {"dados": registro, "html": html, "motivo": "Formação não confirmada na extração anterior."}


def selecionado(numero=1, *, estado="formacao_nao_confirmada", evid=None, referencia=None):
    registro = {**candidato(numero), "estado": estado}
    if evid is not None:
        registro["evidencia_revisao"] = evid
    if referencia:
        registro["referencia"] = referencia
    return registro


def contexto(selecionados):
    extraidos = sum(item["estado"] == "extraido" for item in selecionados)
    return {"selecionados": selecionados, "total_planejado": len(selecionados),
            "total_extraido": extraidos, "completo": extraidos == len(selecionados),
            "motivo_interrupcao": None}


class PastaTemporaria(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory(prefix="teste_recusados_")
        self.addCleanup(temporario.cleanup)
        self.pasta = Path(temporario.name)

    def pacote(self, selecionados, aprovaveis=()):
        ctx = contexto(selecionados)
        if aprovaveis:
            caminho = preparar_pacote_validacao(list(aprovaveis), pasta=self.pasta, contexto_lote=ctx)
        else:
            caminho = gerar_pacote_validacao([], ["Nenhum currículo aprovável."], pasta=self.pasta,
                                            contexto_lote=ctx)
        return caminho

    def ler(self, caminho):
        return json.loads(caminho.read_text(encoding="utf-8"))


class TestBuscaPreservaRecusa(PastaTemporaria):
    def executar(self, *, erro_fechamento=None):
        registro = curriculo(elegivel=False)
        original = deepcopy(registro)
        candidato_busca = {"nome": "Pessoa Fictícia 1", "descricao": "Descrição fictícia"}
        leitura = {"resultados": [candidato_busca]}
        nomes = ("preencher_nome_busca","definir_filtro_formacao","conferir_filtro_formacao", "acionar_busca", "aguardar_resultados",
                 "selecionar_com_paginacao", "abrir_detalhes_candidato", "aguardar_detalhes_candidato",
                 "aguardar_previa_candidato", "confirmar_resumo_candidato", "capturar_ids_curriculos",
                 "acionar_abertura_curriculo", "aguardar_curriculo_confirmado", "fechar_aba_extraida")
        mocks = {nome: Mock() for nome in nomes}
        mocks["aguardar_resultados"].return_value = leitura
        mocks["selecionar_com_paginacao"].return_value = (leitura, candidato_busca)
        mocks["confirmar_resumo_candidato"].return_value = True
        mocks["capturar_ids_curriculos"].return_value = {"ABA_ANTERIOR"}
        mocks["aguardar_curriculo_confirmado"].return_value = ({"id": "ABA_NOVA"}, registro)
        mocks["fechar_aba_extraida"].side_effect = erro_fechamento
        with patch.multiple(busca, **mocks), patch("builtins.print"), \
                self.assertRaises(ForaDaPopulacaoError) as captura:
            busca.executar_busca_assistida("Pessoa Fictícia 1", egresso=candidato(), aba_busca={})
        self.assertEqual(registro, original)
        mocks["fechar_aba_extraida"].assert_called_once()
        return captura.exception, original

    def test_preserva_dados_html_e_motivo_antes_de_fechar(self):
        erro, original = self.executar()
        self.assertTrue(erro.aba_encerrada)
        self.assertEqual(erro.evidencia_revisao["html"], original.pop("html_validacao"))
        self.assertEqual(erro.evidencia_revisao["dados"], original)
        self.assertTrue(erro.evidencia_revisao["motivo"])

    def test_falha_de_fechamento_nao_oculta_a_evidencia(self):
        erro, original = self.executar(erro_fechamento=RuntimeError("Falha fictícia"))
        self.assertFalse(erro.aba_encerrada)
        self.assertEqual(erro.falha_fechamento, "RuntimeError")
        self.assertEqual(erro.evidencia_revisao["html"], original["html_validacao"])


class TestLotePreservaRecusa(PastaTemporaria):
    def erro(self, *, fechou=True):
        erro = ForaDaPopulacaoError("Formação fictícia não confirmada.")
        erro.evidencia_revisao = evidencia()
        erro.aba_encerrada = fechou
        if not fechou:
            erro.falha_fechamento = "RuntimeError"
        return erro

    def executar(self, itens, respostas):
        original = deepcopy(itens)
        with patch.object(lote, "executar_busca_assistida", side_effect=respostas) as pesquisar, \
                patch.object(lote, "preparar_nova_consulta"), patch("builtins.print"), \
                patch("builtins.input", side_effect=AssertionError("Não pedir revisão técnica")), \
                patch.object(identificadores, "salvar_identificadores") as ids, \
                patch.object(persistencia, "salvar_coleta") as csvs, \
                patch.object(persistencia_fila, "gravar_atualizacao_filas") as fila:
            caminho = lote.executar_lote(itens, pasta=self.pasta)
        self.assertEqual(itens, original)
        ids.assert_not_called()
        csvs.assert_not_called()
        fila.assert_not_called()
        self.assertFalse(list(self.pasta.rglob("*.csv")))
        return self.ler(caminho), pesquisar.call_count

    def test_zero_aprovaveis_gera_pacote_pendente_bloqueado(self):
        pacote, chamadas = self.executar([candidato()], [self.erro()])
        self.assertEqual(chamadas, 1)
        self.assertEqual(pacote["parecer"]["estado"], "pendente")
        self.assertEqual(pacote["conteudo"]["curriculos"], [])
        self.assertTrue(pacote["conteudo"]["erros_locais"])
        self.assertTrue(conferencia.conferir_conteudo(pacote["conteudo"]))
        registro = pacote["conteudo"]["contexto_lote"]["selecionados"][0]
        self.assertEqual(registro["evidencia_revisao"]["dados"]["origem_fila"], origem(candidato()))
        self.assertEqual(pacote["hash_conteudo"], calcular_hash(pacote["conteudo"]))

    def test_continua_apos_recusa_sem_incluir_recusado(self):
        pacote, chamadas = self.executar([candidato(), candidato(2)], [self.erro(), curriculo(2)])
        self.assertEqual(chamadas, 2)
        conteudo = pacote["conteudo"]
        self.assertEqual([item["dados"]["id_lattes"] for item in conteudo["curriculos"]], [f"{2:016d}"])
        self.assertEqual(conteudo["contexto_lote"]["total_extraido"], 1)
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_fechamento_falho_interrompe_antes_da_proxima_pessoa(self):
        pacote, chamadas = self.executar([candidato(), candidato(2)], [self.erro(fechou=False)])
        self.assertEqual(chamadas, 1)
        ctx = pacote["conteudo"]["contexto_lote"]
        self.assertIsNotNone(ctx["motivo_interrupcao"])
        self.assertIn("evidencia_revisao", ctx["selecionados"][0])
        self.assertEqual(ctx["selecionados"][1]["estado"], "pendente")


class TestReprocessaRecusas(PastaTemporaria):
    def test_recupera_do_html_sem_navegador_e_preserva_anos_distintos(self):
        caminho = self.pacote([selecionado(evid=evidencia(elegivel=True, extracao_antiga=True))])
        original = caminho.read_bytes()
        with patch.object(busca, "executar_busca_assistida", side_effect=AssertionError("Sem navegador")):
            novo = reprocessamento.reprocessar_pacote(caminho)
        self.assertEqual(caminho.read_bytes(), original)
        pacote = self.ler(novo)
        self.assertEqual(pacote["parecer"]["estado"], "pendente")
        conteudo = pacote["conteudo"]
        self.assertEqual(len(conteudo["curriculos"]), 1)
        dados = conteudo["curriculos"][0]["dados"]
        self.assertEqual(dados["origem_fila"], origem(candidato()))
        self.assertEqual(dados["formacao"][0]["ano_fim"], 2003)
        self.assertEqual(dados["formacao"][0]["ano_obtencao"], 2005)
        ctx = conteudo["contexto_lote"]
        self.assertEqual(ctx["total_extraido"], 1)
        self.assertTrue(ctx["completo"])
        self.assertEqual(ctx["selecionados"][0]["estado"], "extraido")
        self.assertEqual(ctx["selecionados"][0]["referencia"], "curriculo_001")
        self.assertNotIn("evidencia_revisao", ctx["selecionados"][0])
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_recusado_verdadeiro_permanece_pendente_com_zero_aprovaveis(self):
        caminho = self.pacote([selecionado(evid=evidencia())])
        novo = self.ler(reprocessamento.reprocessar_pacote(caminho))
        self.assertEqual(novo["conteudo"]["curriculos"], [])
        registro = novo["conteudo"]["contexto_lote"]["selecionados"][0]
        self.assertEqual(registro["estado"], "formacao_nao_confirmada")
        self.assertIn("evidencia_revisao", registro)
        self.assertEqual(registro["evidencia_revisao"]["html"], html_curriculo(elegivel=False))
        self.assertTrue(conferencia.conferir_conteudo(novo["conteudo"]))

    def test_promocao_reconstroi_referencias_e_contagens_com_pendencias(self):
        selecionados = [selecionado(evid=evidencia(elegivel=True, extracao_antiga=True)),
                        selecionado(2, estado="extraido", referencia="curriculo_001"),
                        selecionado(3, evid=evidencia(3))]
        caminho = self.pacote(selecionados, [curriculo(2)])
        conteudo = self.ler(reprocessamento.reprocessar_pacote(caminho))["conteudo"]
        ctx = conteudo["contexto_lote"]
        self.assertEqual(ctx["total_planejado"], 3)
        self.assertEqual(ctx["total_extraido"], 2)
        self.assertFalse(ctx["completo"])
        por_ref = {item["referencia"]: item["dados"]["origem_fila"]["id_fila"]
                   for item in conteudo["curriculos"]}
        self.assertEqual(set(por_ref), {"curriculo_001", "curriculo_002"})
        for registro in ctx["selecionados"]:
            if registro["estado"] == "extraido":
                self.assertEqual(por_ref[registro["referencia"]], registro["id_fila"])
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_identidade_adulterada_bloqueia_sem_gerar_outro_pacote(self):
        ev = evidencia()
        ev["dados"]["id_lattes"] = f"{99:016d}"
        caminho = self.pacote([selecionado(evid=ev)])
        arquivos = set(self.pasta.iterdir())
        with self.assertRaises(ValueError):
            reprocessamento.reprocessar_pacote(caminho)
        self.assertEqual(set(self.pasta.iterdir()), arquivos)

    def test_origem_adulterada_bloqueia_sem_associar_a_outra_fila(self):
        ev = evidencia(elegivel=True)
        ev["dados"]["origem_fila"]["ano_defesa_informado"] = 2010
        caminho = self.pacote([selecionado(evid=ev)])
        with self.assertRaises(ValueError):
            reprocessamento.reprocessar_pacote(caminho)

    def test_identidade_repetida_em_aprovavel_e_recusado_bloqueia(self):
        ev = evidencia(elegivel=True)
        ev["dados"]["origem_fila"] = origem(candidato(2))
        caminho = self.pacote([selecionado(estado="extraido", referencia="curriculo_001"),
                               selecionado(2, evid=ev)], [curriculo()])
        with self.assertRaises(ValueError):
            reprocessamento.reprocessar_pacote(caminho)


class TestConferenciaRecusas(PastaTemporaria):
    def test_zero_aprovaveis_nao_pode_receber_aprovacao_ou_gravar_dados(self):
        caminho = self.pacote([selecionado(evid=evidencia())])
        pacote = self.ler(caminho)
        with patch("builtins.input", side_effect=["a", "Conferido"]), patch("builtins.print"), \
                patch.object(revisar_lote, "preparar_curriculos") as preparar, \
                patch.object(revisar_lote, "salvar_curriculos") as salvar, \
                patch.object(revisar_lote, "gravar_atualizacao_filas") as filas, \
                self.assertRaises(ValidacaoPendenteError):
            revisar_lote.revisar_lote(caminho, pacote["hash_conteudo"])
        preparar.assert_not_called()
        salvar.assert_not_called()
        filas.assert_not_called()

    def test_origem_ou_identidade_da_evidencia_inconsistente_bloqueia(self):
        for campo in ("origem", "identidade"):
            with self.subTest(campo=campo):
                ev = evidencia()
                if campo == "origem":
                    ev["dados"]["origem_fila"]["id_fila"] = "FICT_OUTRO"
                else:
                    ev["dados"]["id_lattes"] = f"{99:016d}"
                caminho = self.pacote([selecionado(evid=ev),
                                      selecionado(2, estado="extraido", referencia="curriculo_001")], [curriculo(2)])
                erros = conferencia.conferir_conteudo(self.ler(caminho)["conteudo"])
                self.assertTrue(erros)

    def test_aprovacao_bloqueada_se_html_excluido_agora_e_elegivel(self):
        caminho = self.pacote([selecionado(evid=evidencia(elegivel=True, extracao_antiga=True)),
                               selecionado(2, estado="extraido", referencia="curriculo_001")], [curriculo(2)])
        pacote = self.ler(caminho)
        erros = conferencia.conferir_conteudo(pacote["conteudo"])
        self.assertTrue(any("reprocess" in erro.casefold() for erro in erros), erros)
        with patch("builtins.input", side_effect=["a", "Conferido"]), patch("builtins.print"), \
                patch.object(revisar_lote, "salvar_curriculos") as salvar, \
                self.assertRaises(ValidacaoPendenteError):
            revisar_lote.revisar_lote(caminho, pacote["hash_conteudo"])
        salvar.assert_not_called()

    def test_recusado_verdadeiro_nao_chega_a_persistencia_do_lote_aprovado(self):
        caminho = self.pacote([selecionado(evid=evidencia()),
                               selecionado(2, estado="extraido", referencia="curriculo_001")], [curriculo(2)])
        pacote = self.ler(caminho)
        self.assertEqual(conferencia.conferir_conteudo(pacote["conteudo"]), [])
        with patch("builtins.input", side_effect=["a", "Conferido", "s"]), patch("builtins.print"), \
                patch.object(revisar_lote, "bloquear_coleta", return_value=nullcontext()), \
                patch.object(revisar_lote, "transacao_gravacao", return_value=nullcontext()), \
                patch.object(revisar_lote, "preparar_curriculos", side_effect=lambda registros: registros) as preparar, \
                patch.object(revisar_lote, "preparar_atualizacao_filas", return_value=[]), \
                patch.object(revisar_lote, "mostrar_resumo"), \
                patch.object(revisar_lote, "salvar_curriculos") as salvar, \
                patch.object(revisar_lote, "gravar_atualizacao_filas"):
            revisar_lote.revisar_lote(caminho, pacote["hash_conteudo"])
        self.assertEqual([registro["id_lattes"] for registro in preparar.call_args.args[0]], [f"{2:016d}"])
        self.assertEqual([registro["id_lattes"] for registro in salvar.call_args.args[0]], [f"{2:016d}"])
        self.assertFalse(list(self.pasta.rglob("*.csv")))


class TestRascunhoComRecusas(PastaTemporaria):
    def test_localizar_reconhece_zero_com_evidencia_sem_bloquear_outra_selecao(self):
        caminho = self.pacote([selecionado(evid=evidencia())])
        encontrado = rascunhos.localizar_rascunho([candidato()], self.pasta)
        self.assertIsNotNone(encontrado)
        self.assertEqual(encontrado.caminho, caminho)
        self.assertEqual(encontrado.original, caminho.read_bytes())
        self.assertIsNone(rascunhos.localizar_rascunho([candidato(2)], self.pasta))

    def test_localizar_rejeita_pacote_vazio_arbitrario(self):
        self.pacote([selecionado(estado="pendente")])
        with self.assertRaises(rascunhos.RascunhoError):
            rascunhos.localizar_rascunho([candidato()], self.pasta)

    def test_atualizacao_preserva_evidencia_quando_outro_curriculo_chega(self):
        evid = evidencia()
        caminho = self.pacote([selecionado(evid=evid), selecionado(2, estado="pendente")])
        rascunho = rascunhos.localizar_rascunho([candidato(), candidato(2)], self.pasta)
        tentativa = contexto([selecionado(estado="pulado_sem_extracao"),
                              selecionado(2, estado="extraido", referencia="curriculo_001")])
        tentativa_original = deepcopy(tentativa)
        with patch("builtins.print"):
            atualizado = rascunhos.atualizar_rascunho(rascunho, [curriculo(2)], tentativa)
        self.assertEqual(atualizado, caminho)
        self.assertEqual(tentativa, tentativa_original)
        pacote = self.ler(atualizado)
        conteudo = pacote["conteudo"]
        registro = conteudo["contexto_lote"]["selecionados"][0]
        self.assertEqual(registro["estado"], "formacao_nao_confirmada")
        self.assertEqual(registro["evidencia_revisao"], evid)
        self.assertEqual(conteudo["contexto_lote"]["total_extraido"], 1)
        self.assertEqual(pacote["hash_conteudo"], calcular_hash(conteudo))
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_recoleta_positiva_substitui_evidencia_por_curriculo_referenciado(self):
        caminho = self.pacote([selecionado(evid=evidencia())])
        rascunho = rascunhos.localizar_rascunho([candidato()], self.pasta)
        with patch("builtins.print"):
            atualizado = rascunhos.atualizar_rascunho(
                rascunho, [curriculo()], contexto([selecionado(evid=evidencia())]))
        pacote = self.ler(atualizado)
        conteudo = pacote["conteudo"]
        registro = conteudo["contexto_lote"]["selecionados"][0]
        self.assertNotIn("evidencia_revisao", registro)
        self.assertEqual(registro["estado"], "extraido")
        self.assertEqual(registro["referencia"], "curriculo_001")
        self.assertTrue(conteudo["contexto_lote"]["completo"])
        self.assertEqual(pacote["parecer"]["estado"], "pendente")
        self.assertEqual(atualizado, caminho)
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_mescla_aprovado_anterior_e_recusa_preservados_com_nova_extracao(self):
        caminho = self.pacote([selecionado(estado="extraido", referencia="curriculo_001"),
                               selecionado(2, evid=evidencia(2)),
                               selecionado(3, estado="pendente")], [curriculo()])
        rascunho = rascunhos.localizar_rascunho([candidato(n) for n in (1, 2, 3)], self.pasta)
        ctx = contexto([selecionado(n, estado="pendente") for n in (1, 2, 3)])
        with patch("builtins.print"):
            atualizado = rascunhos.atualizar_rascunho(rascunho, [curriculo(3)], ctx)
        conteudo = self.ler(atualizado)["conteudo"]
        self.assertEqual([item["dados"]["id_lattes"] for item in conteudo["curriculos"]],
                         [f"{1:016d}", f"{3:016d}"])
        self.assertEqual(conteudo["contexto_lote"]["total_extraido"], 2)
        self.assertEqual(conteudo["contexto_lote"]["preservados_da_coleta_anterior"], 1)
        self.assertEqual(conteudo["contexto_lote"]["selecionados"][1]["evidencia_revisao"], evidencia(2))
        self.assertEqual(conteudo["contexto_lote"]["selecionados"][2]["referencia"], "curriculo_002")
        self.assertEqual(conferencia.conferir_conteudo(conteudo), [])

    def test_id_repetido_entre_novo_curriculo_e_evidencia_preserva_rascunho_original(self):
        caminho = self.pacote([selecionado(evid=evidencia()), selecionado(2, estado="pendente")])
        original = caminho.read_bytes()
        rascunho = rascunhos.localizar_rascunho([candidato(), candidato(2)], self.pasta)
        outro = curriculo()
        outro["origem_fila"] = origem(candidato(2))
        novo_contexto = contexto([selecionado(estado="pendente"), selecionado(2, estado="pendente")])
        with patch("builtins.print"), self.assertRaises(rascunhos.RascunhoError):
            rascunhos.atualizar_rascunho(rascunho, [outro], novo_contexto)
        self.assertEqual(caminho.read_bytes(), original)
        self.assertEqual(list(self.pasta.glob("lote_*.json")), [caminho])


if __name__ == "__main__":
    unittest.main()
