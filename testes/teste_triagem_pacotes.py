import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coleta import triagem_pacotes as triagem
from coleta.conferencia import conferir_anomalias_fonte
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.validacao import calcular_hash
from testes import teste_anomalias_obtencao_e_curso as base


def contexto(c, *, completo=True):
    selecionados = [{**c["origem_fila"], "estado": "extraido", "referencia": "curriculo_001"}]
    if not completo:
        selecionados.append({"id_fila": "MES_FICTICIO_2", "nivel_formacao": "Mestrado",
                             "ano_defesa_informado": 2003, "estado": "pulado_sem_extracao"})
    return {"total_planejado": len(selecionados), "total_extraido": 1,
            "completo": completo, "selecionados": selecionados}


class BaseTriagem(unittest.TestCase):
    def setUp(self):
        self.diretorio = tempfile.TemporaryDirectory()
        self.addCleanup(self.diretorio.cleanup)
        self.raiz = Path(self.diretorio.name)

    def gerar(self, subpasta, *, ano=2007, completo=True, com_contexto=True):
        c = base.curriculo_ficticio(ano)
        pasta = self.raiz / subpasta
        return preparar_pacote_validacao(
            [c], pasta=pasta, contexto_lote=contexto(c, completo=completo) if com_contexto else None)

    def alterar(self, caminho, mudanca, *, refazer_hash):
        pacote = json.loads(caminho.read_text(encoding="utf-8"))
        mudanca(pacote)
        if refazer_hash:
            pacote["hash_conteudo"] = calcular_hash(pacote["conteudo"])
        caminho.write_text(json.dumps(pacote), encoding="utf-8")


class TestClassificacao(BaseTriagem):
    def test_pacote_completo_e_sem_avisos_nao_tem_pendencias_locais(self):
        resultado = triagem.triar_pacote(self.gerar("a"))
        self.assertEqual(resultado["classificacao"], triagem.SEM_PENDENCIAS)
        self.assertEqual(resultado["avisos"], {})
        self.assertEqual(resultado["estado_parecer"], "pendente")

    def test_aviso_da_fonte_pede_atencao_e_indica_o_curriculo(self):
        resultado = triagem.triar_pacote(self.gerar("a", ano=2803))
        self.assertEqual(resultado["classificacao"], triagem.ATENCAO)
        self.assertEqual(resultado["avisos"], {"ano de obtenção fora do intervalo": ["curriculo_001"]})

    def test_lote_parcial_pede_atencao(self):
        resultado = triagem.triar_pacote(self.gerar("a", completo=False))
        self.assertEqual(resultado["classificacao"], triagem.ATENCAO)
        self.assertIn("Lote parcial: 1 de 2", resultado["motivos"][0])

    def test_pacote_sem_contexto_de_lote_nao_e_dado_como_completo(self):
        resultado = triagem.triar_pacote(self.gerar("a", com_contexto=False))
        self.assertEqual(resultado["classificacao"], triagem.ATENCAO)
        self.assertIn("sem contexto de lote", resultado["motivos"][0])

    def test_divergencia_entre_dados_e_evidencia_manda_revisar(self):
        caminho = self.gerar("a")
        self.alterar(caminho, lambda p: p["conteudo"]["curriculos"][0]["contagens"].update(formacao=9),
                     refazer_hash=True)
        resultado = triagem.triar_pacote(caminho)
        self.assertEqual(resultado["classificacao"], triagem.REVISAR)
        self.assertTrue(any("contagem inválida" in m for m in resultado["motivos"]))

    def test_hash_que_nao_confere_manda_revisar(self):
        caminho = self.gerar("a")
        self.alterar(caminho, lambda p: p["conteudo"].update(lote_id="outro"), refazer_hash=False)
        resultado = triagem.triar_pacote(caminho)
        self.assertEqual(resultado["classificacao"], triagem.REVISAR)
        self.assertIn("hash inválido", resultado["motivos"][0])

    def test_arquivo_ilegivel_manda_revisar_sem_levantar_excecao(self):
        caminho = self.raiz / ("lote_" + "a" * 32 + ".json")
        caminho.write_text("isto não é json", encoding="utf-8")
        self.assertEqual(triagem.triar_pacote(caminho)["classificacao"], triagem.REVISAR)

    def test_aviso_desconhecido_nunca_vira_sem_pendencias(self):
        auditoria = {"avisos": ["curriculo_001: situação nova que o código ainda não conhece"],
                     "erros": [], "hash_conteudo": "f" * 64, "total_curriculos": 1}
        with patch.object(triagem, "auditar_pacote", return_value=auditoria):
            resultado = triagem.triar_pacote(self.gerar("a"))
        self.assertEqual(resultado["classificacao"], triagem.ATENCAO)
        self.assertIn("outro aviso", resultado["avisos"])


class TestCategoriasDeAviso(unittest.TestCase):
    def test_avisos_reais_do_codigo_tem_categoria_conhecida(self):
        c = base.curriculo_ficticio(2803)
        c["premios_titulos"] = [{"premio_titulo": "Prêmio Fictício, Entidade Fictícia, 2020",
                                 "instituicao_concedente": None}]
        avisos = conferir_anomalias_fonte(c, "curriculo_001")
        categorias = {triagem.categoria_aviso(a) for a in avisos}
        self.assertEqual(categorias, {"ano de obtenção fora do intervalo", "prêmio sem instituição concedente"})

    def test_demais_mensagens_conhecidas(self):
        casos = {
            "curriculo_002: formacao, registro 1: pós-doutorado com ano isolado (2020), sem situação": "pós-doutorado sem situação explícita",
            "curriculo_002: formacao, registro 1: mestrado declarado em andamento no Lattes": "mestrado em andamento",
            "curriculo_002: curso confirmado no resumo para a formação 1": "curso confirmado pelo resumo",
        }
        for texto, categoria in casos.items():
            with self.subTest(categoria=categoria):
                self.assertEqual(triagem.categoria_aviso(texto), categoria)

    def test_mensagem_desconhecida(self):
        self.assertEqual(triagem.categoria_aviso("qualquer coisa nova"), "outro aviso")


class TestVarreduraERelatorio(BaseTriagem):
    def monta(self):
        self.gerar("2015/limpo")
        self.gerar("2015/atencao", ano=2803)
        ruim = self.gerar("2016/ruim")
        self.alterar(ruim, lambda p: p["conteudo"]["curriculos"][0]["contagens"].update(formacao=9),
                     refazer_hash=True)
        return ruim

    def test_ordena_do_mais_grave_para_o_mais_tranquilo(self):
        self.monta()
        resultados, ignorados = triagem.triar_pasta(self.raiz)
        self.assertEqual([r["classificacao"] for r in resultados],
                         [triagem.REVISAR, triagem.ATENCAO, triagem.SEM_PENDENCIAS])
        self.assertEqual(ignorados, {})

    def test_ignora_historico_pastas_de_trabalho_e_outros_arquivos(self):
        modelo = self.gerar("2015/original")
        for parte in ("historico", ".rascunho_x", ".separacao_y", ".organizacao_z"):
            destino = self.raiz / "2015" / parte
            destino.mkdir(parents=True, exist_ok=True)
            (destino / modelo.name).write_bytes(modelo.read_bytes())
        (self.raiz / "2015" / "fila.json").write_text("{}", encoding="utf-8")
        self.assertEqual(triagem.listar_pacotes(self.raiz), [modelo])

    def test_pacote_ja_aprovado_ou_revisado_e_pulado_e_contado(self):
        aprovado = self.gerar("a")
        self.alterar(aprovado, lambda p: p["parecer"].update(estado="aprovado"), refazer_hash=False)
        pendente = self.gerar("b")
        resultados, ignorados = triagem.triar_pasta(self.raiz)
        self.assertEqual([r["caminho"] for r in resultados], [pendente])
        self.assertEqual(ignorados, {"aprovado": 1})

    def test_pacote_com_revisao_registrada_e_pulado_sem_ser_auditado(self):
        for estado in ("aprovado", "revisar"):
            with self.subTest(estado=estado):
                pasta = f"r_{estado}"
                original = self.gerar(pasta)
                copia = original.with_name(f"{original.stem}_revisao_{'b' * 32}.json")
                copia.write_bytes(original.read_bytes())
                self.alterar(copia, lambda p, e=estado: p["parecer"].update(estado=e), refazer_hash=False)
                with patch.object(triagem, "auditar_pacote", side_effect=AssertionError("não auditar")):
                    resultados, ignorados = triagem.triar_pasta(self.raiz / pasta)
                self.assertEqual((resultados, ignorados), ([], {estado: 1}))

    def test_usa_a_revisao_mais_recente(self):
        import os
        original = self.gerar("a")
        for nome, estado, instante in (("a", "revisar", 1_000_000), ("b", "aprovado", 2_000_000)):
            copia = original.with_name(f"{original.stem}_revisao_{nome * 32}.json")
            copia.write_bytes(original.read_bytes())
            self.alterar(copia, lambda p, e=estado: p["parecer"].update(estado=e), refazer_hash=False)
            os.utime(copia, (instante, instante))
        self.assertEqual(triagem._estado_da_revisao(original), "aprovado")

    def test_revisao_ilegivel_e_informada_e_nao_derruba_a_triagem(self):
        original = self.gerar("a")
        original.with_name(f"{original.stem}_revisao_{'c' * 32}.json").write_text("lixo", encoding="utf-8")
        resultados, ignorados = triagem.triar_pasta(self.raiz)
        self.assertEqual((resultados, ignorados), ([], {"revisão ilegível": 1}))

    def test_so_pacotes_auditados_geram_progresso(self):
        self.gerar("x")
        self.gerar("y")
        revisado = self.gerar("z")
        copia = revisado.with_name(f"{revisado.stem}_revisao_{'d' * 32}.json")
        copia.write_bytes(revisado.read_bytes())
        self.alterar(copia, lambda p: p["parecer"].update(estado="aprovado"), refazer_hash=False)
        chamadas = []
        triagem.triar_pasta(self.raiz, lambda n, total, caminho: chamadas.append((n, total)))
        self.assertEqual(chamadas, [(1, 2), (2, 2)])

    def test_main_mostra_o_andamento_antes_do_relatorio(self):
        self.gerar("a")
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            triagem.main([str(self.raiz)])
        texto = saida.getvalue()
        self.assertIn("Conferindo 1/1:", texto)
        self.assertLess(texto.index("Conferindo 1/1:"), texto.index("TRIAGEM LOCAL"))

    def test_relatorio_nao_expoe_identidade_e_nao_confunde_com_aprovacao(self):
        self.monta()
        resultados, ignorados = triagem.triar_pasta(self.raiz)
        texto = triagem.montar_relatorio(resultados, ignorados, self.raiz)
        self.assertNotIn("Pessoa Fictícia", texto)
        self.assertNotIn("1234567890123456", texto)
        self.assertIn("1 REVISAR, 1 ATENÇÃO, 1 SEM PENDÊNCIAS LOCAIS", texto)
        self.assertIn("não é aprovação", texto)
        self.assertFalse(any(l.lstrip().startswith("revisar-lote") for l in texto.splitlines()))
        self.assertLess(texto.index("[REVISAR]"), texto.index("[ATENÇÃO]"))
        self.assertLess(texto.index("[ATENÇÃO]"), texto.index("[SEM PENDÊNCIAS LOCAIS]"))

    def test_triagem_nao_altera_nenhum_arquivo(self):
        self.monta()
        antes = {p: p.read_bytes() for p in self.raiz.rglob("*") if p.is_file()}
        triagem.triar_pasta(self.raiz)
        with contextlib.redirect_stdout(io.StringIO()):
            triagem.main([str(self.raiz)])
        depois = {p: p.read_bytes() for p in self.raiz.rglob("*") if p.is_file()}
        self.assertEqual(antes, depois)

    def test_main_informa_pasta_inexistente_e_pasta_vazia(self):
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            self.assertEqual(triagem.main([str(self.raiz / "nao_existe")]), 1)
            self.assertEqual(triagem.main([str(self.raiz)]), 0)
        self.assertIn("Nenhum pacote pendente encontrado.", saida.getvalue())

    def test_lista_longa_de_divergencias_e_resumida(self):
        resultado = {"caminho": self.raiz / "x.json", "classificacao": triagem.REVISAR, "hash": None,
                     "total_curriculos": None, "avisos": {},
                     "motivos": [f"curriculo_001: erro {n}" for n in range(8)]}
        linhas = triagem._linhas(resultado, self.raiz)
        self.assertEqual(len(linhas), 1 + 5 + 1)
        self.assertIn("e mais 3 item", linhas[-1])


class TestPacoteSubstituido(BaseTriagem):
    ANTIGO = "2026-10-31T10:00:00+00:00"
    NOVO = "2026-10-31T11:00:00+00:00"

    def par(self, pasta="a", *, aprovado=True, criado_antigo=None, criado_novo=None,
            novo_completo=True, novo_sem_extracao=False):
        antigo = self.gerar(pasta)
        self.alterar(antigo, lambda p: p["conteudo"].update(criado_em=criado_antigo or self.ANTIGO),
                     refazer_hash=True)
        novo = self.gerar(pasta, completo=novo_completo)
        def ajustar(p):
            p["conteudo"]["criado_em"] = criado_novo or self.NOVO
            if novo_sem_extracao:
                p["conteudo"]["contexto_lote"]["selecionados"][0]["estado"] = "pulado_sem_extracao"
        self.alterar(novo, ajustar, refazer_hash=True)
        if aprovado:
            copia = novo.with_name(f"{novo.stem}_revisao_{'e' * 32}.json")
            copia.write_bytes(novo.read_bytes())
            self.alterar(copia, lambda p: p["parecer"].update(estado="aprovado"), refazer_hash=False)
        return antigo, novo

    def triar(self):
        auditados = []
        original = triagem.triar_pacote

        def espiao(caminho):
            auditados.append(caminho)
            return original(caminho)

        with patch.object(triagem, "triar_pacote", espiao):
            resultados, ignorados = triagem.triar_pasta(self.raiz)
        return resultados, ignorados, auditados

    def test_pacote_antigo_substituido_por_aprovado_nao_e_auditado(self):
        antigo, novo = self.par()
        resultados, ignorados, auditados = self.triar()
        self.assertEqual(ignorados, {"aprovado": 1})
        self.assertEqual(auditados, [])
        self.assertEqual([r["classificacao"] for r in resultados], [triagem.SUBSTITUIDO])
        self.assertEqual(resultados[0]["caminho"], antigo)
        self.assertIn(novo.name, resultados[0]["motivos"][0])

    def test_se_o_novo_nao_foi_aprovado_o_antigo_segue_a_triagem_normal(self):
        antigo, novo = self.par(aprovado=False)
        resultados, _, auditados = self.triar()
        self.assertEqual(sorted(auditados), sorted([antigo, novo]))
        self.assertNotIn(triagem.SUBSTITUIDO, [r["classificacao"] for r in resultados])

    def test_candidatos_diferentes_nao_contam_como_substituicao(self):
        antigo, _ = self.par(novo_completo=False)  # o novo planeja 2 candidatos
        _, _, auditados = self.triar()
        self.assertIn(antigo, auditados)

    def test_novo_que_nao_contem_todas_as_extracoes_do_antigo_nao_substitui(self):
        antigo, _ = self.par(novo_sem_extracao=True)
        _, _, auditados = self.triar()
        self.assertIn(antigo, auditados)

    def test_aprovado_mais_antigo_nao_substitui_o_pendente_mais_recente(self):
        antigo, novo = self.par(criado_antigo="2026-10-31T12:00:00+00:00")  # "antigo" é o mais novo
        resultados, _, auditados = self.triar()
        self.assertEqual(auditados, [antigo])
        self.assertNotIn(triagem.SUBSTITUIDO, [r["classificacao"] for r in resultados])

    def test_pacote_em_outra_pasta_nao_substitui(self):
        antigo = self.gerar("2015/a")
        self.alterar(antigo, lambda p: p["conteudo"].update(criado_em=self.ANTIGO), refazer_hash=True)
        novo = self.gerar("2016/b")
        self.alterar(novo, lambda p: p["conteudo"].update(criado_em=self.NOVO), refazer_hash=True)
        copia = novo.with_name(f"{novo.stem}_revisao_{'f' * 32}.json")
        copia.write_bytes(novo.read_bytes())
        self.alterar(copia, lambda p: p["parecer"].update(estado="aprovado"), refazer_hash=False)
        _, _, auditados = self.triar()
        self.assertIn(antigo, auditados)

    def test_sem_contexto_de_lote_nao_ha_como_afirmar_substituicao(self):
        antigo = self.gerar("a", com_contexto=False)
        _, _, auditados = self.triar()
        self.assertEqual(auditados, [antigo])
        self.assertIsNone(triagem._assinatura(antigo))

    def test_relatorio_mostra_o_substituido_por_ultimo_e_conta(self):
        self.par("a")
        self.gerar("b", ano=2803)  # um pacote com atenção, em outra pasta
        resultados, ignorados = triagem.triar_pasta(self.raiz)
        texto = triagem.montar_relatorio(resultados, ignorados, self.raiz)
        self.assertIn("1 ATENÇÃO", texto)
        self.assertIn("1 SUBSTITUÍDO", texto)
        self.assertLess(texto.index("[ATENÇÃO]"), texto.index("[SUBSTITUÍDO]"))
        self.assertIn("Substituído por lote_", texto)


if __name__ == "__main__":
    unittest.main()
