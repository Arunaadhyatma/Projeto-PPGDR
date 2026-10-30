from testes.populacao_ficticia import formacao_elegivel
import csv
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coleta.conferencia import conferir_campos, conferir_conteudo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.validacoes_locais import CAMPOS_LISTAS
from coleta.navegador_lattes import processar_html_curriculo, extrair_id_lattes_html
from coleta.fila_coleta import selecionar_lote
from parsers.citacoes import _extrair_numero
from parsers.orientacoes import extrair_orientacoes
from tratamento.normalizacao import extrair_curso, extrair_dados_vinculo
from tratamento import persistencia, identificadores, gravacao
from coleta import coletar_egressos, persistencia_fila
from coleta import revisar_lote
from coleta.auditar_pacote import auditar_pacote


def orientacao(trecho, *, andamento=False, titulo="Pesquisa fictícia."):
    data = "Início: 2025." if andamento else "2024."
    situacao = "em andamento" if andamento else "concluídas"
    return f'''<a name="Orientacoes"></a><div class="data-cell">
    <div class="inst_back">Orientações {situacao}</div>
    <div class="cita-artigos">Orientações de outra natureza</div>
    <span class="transform">Pessoa Fictícia. {titulo} {data} {trecho} Orientador: Docente Fictício.</span></div>'''


class TestOrientacoesRevisao(unittest.TestCase):
    def test_outra_natureza_sem_curso(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza - Universidade Fictícia."))[0]
        self.assertEqual(r["instituicao"], "Universidade Fictícia")
        self.assertIsNone(r["curso"])

    def test_outra_natureza_andamento_sem_curso(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza. Universidade Fictícia. Fundação Fictícia.", andamento=True))[0]
        self.assertEqual(r["instituicao"], "Universidade Fictícia")
        self.assertEqual(r["ano"], 2025)

    def test_instituto_com_virgula(self):
        nome = "Instituto Federal de Educação, Ciência e Tecnologia de Região Fictícia"
        r = extrair_orientacoes(orientacao("Orientação de outra natureza - " + nome + ", Financiador."))[0]
        self.assertEqual(r["instituicao"], nome)

    def test_sem_instituicao_nao_usa_orientador(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza."))[0]
        self.assertIsNone(r["instituicao"])

    def test_nao_extrai_curso_do_titulo(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza - Universidade Fictícia.",
                                titulo="Estudo (Graduação em Curso do título)."))[0]
        self.assertIsNone(r["curso"])

    def test_curso_declarado_sem_nivel(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza. (Curso Fictício) - Universidade Fictícia."))[0]
        self.assertEqual(r["curso"], "Curso Fictício")

    def test_titulo_com_falso_ano_nao_substitui_cabecalho(self):
        r = extrair_orientacoes(orientacao("Orientação de outra natureza - Universidade Fictícia.",
                    titulo="História de 1999. Monografia e formação (Graduação em Tema)."))[0]
        self.assertEqual(r["instituicao"], "Universidade Fictícia")
        self.assertIsNone(r["curso"])
        self.assertEqual(r["ano"], 2024)

    def test_papel_no_titulo_nao_e_marcacao(self):
        html = orientacao("Orientação de outra natureza - Universidade Fictícia.", titulo="O trabalho do Coorientador.")
        self.assertEqual(extrair_orientacoes(html)[0]["papel"], "Orientador")

    def test_supervisor_explicito(self):
        html = orientacao("Orientação de outra natureza - Universidade Fictícia.").replace(
            "Orientador: Docente Fictício.", "(Supervisor).")
        self.assertEqual(extrair_orientacoes(html)[0]["papel"], "Supervisor")


class TestCitacoesRevisao(unittest.TestCase):
    def test_separadores_milhares(self):
        for valor in ("1.234", "1,234", "1 234", "1\u00a0234", "1.234.567"):
            with self.subTest(valor=valor):
                self.assertEqual(_extrair_numero("Total de citações: " + valor),
                                 1234567 if valor == "1.234.567" else 1234)

    def test_zero_preservado(self):
        self.assertEqual(_extrair_numero("Total de trabalhos: 0"), 0)

    def test_ausencia_preservada(self):
        self.assertIsNone(_extrair_numero("Não informado"))

    def test_snapshot_zero_nao_duplicado(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "citacoes.csv"
            registro = {"fonte": "Fonte Fictícia", "total_trabalhos": 0, "total_citacoes": 0,
                        "data_referencia_fonte": None}
            for _ in range(2):
                persistencia._adicionar_registros_historicos(caminho, persistencia.CAMPOS_CITACOES, "EGR_0001", [registro])
            with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
                linhas = list(csv.DictReader(arquivo))
            self.assertEqual(len(linhas), 1)
            self.assertEqual(linhas[0]["total_citacoes"], "0")

    def test_zero_difere_de_ausente(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "citacoes.csv"
            for valor in (None, 0):
                persistencia._adicionar_registros_historicos(caminho, persistencia.CAMPOS_CITACOES, "EGR_0001", [{
                    "fonte": "Fonte Fictícia", "total_trabalhos": valor, "total_citacoes": valor,
                    "data_referencia_fonte": None}])
            with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
                self.assertEqual(len(list(csv.DictReader(arquivo))), 2)


class TestNormalizacaoRevisao(unittest.TestCase):
    def test_doutorado_andamento(self):
        self.assertEqual(extrair_curso("Doutorado em andamento em Curso Fictício."), "Curso Fictício")

    def test_pos_graduacao_interrompida(self):
        for nivel in ("Mestrado", "Doutorado"):
            self.assertEqual(extrair_curso(nivel + " interrompido em 2023 em Curso Fictício."), "Curso Fictício")

    def test_campos_vazios_uniformes(self):
        self.assertEqual(extrair_dados_vinculo("Vínculo: , Enquadramento Funcional: "),
                         {"vinculo": None, "enquadramento_funcional": None, "regime": None})

    def test_id_com_cinco_digitos(self):
        persistencia.validar_id_pesquisa("EGR_10000")

    def test_id_invalido(self):
        for valor in (None, "EGR_1", "EGR_١٢٣٤", "ERR_0001"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                persistencia.validar_id_pesquisa(valor)

    def test_id_lattes_mais_longo_nao_e_truncado(self):
        with self.assertRaises(RuntimeError):
            extrair_id_lattes_html("", "ID Lattes: 12345678901234567")

    def test_id_de_coautor_nao_e_escolhido_quando_ambiguo(self):
        with self.assertRaises(RuntimeError):
            extrair_id_lattes_html('<a href="http://lattes.cnpq.br/1234567890123456">A</a>'
                                  '<a href="http://lattes.cnpq.br/9876543210987654">B</a>', "")

    def test_id_principal_prevalece_sobre_coautor(self):
        self.assertEqual(extrair_id_lattes_html('<a href="http://lattes.cnpq.br/9876543210987654">B</a>',
                         "ID Lattes: 1234567890123456"), "1234567890123456")

    def test_rotulos_identidade_conflitantes(self):
        with self.assertRaises(RuntimeError):
            extrair_id_lattes_html("", "ID Lattes: 1234567890123456 ID Lattes: 9876543210987654")

    def test_fila_com_ano_em_texto_bloqueia(self):
        with self.assertRaises(ValueError):
            selecionar_lote([{"id_fila": "MES_0001", "nome_busca": "Pessoa Fictícia", "nivel_formacao": "Mestrado",
                             "ano_defesa_informado": "2002", "status_coleta": "pendente"}], nivel="Mestrado")


class TestConferenciaRevisao(unittest.TestCase):
    def setUp(self):
        self.curriculo = {campo: [] for campo in CAMPOS_LISTAS}
        self.curriculo.update(id_lattes="1234567890123456", resumo_curriculo=None,
                             ultima_atualizacao_lattes=None, html_validacao="<p>Fictício</p>")

        self.curriculo["formacao"] = [formacao_elegivel()]

    def pacote(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo], pasta=Path(pasta))
            return json.loads(caminho.read_text(encoding="utf-8"))

    def test_esquema_incompleto(self):
        self.curriculo["orientacoes"] = [{"curso": None}]
        self.assertTrue(any("instituicao ausente" in e for e in conferir_campos(self.curriculo, "ref")))

    def test_tipo_numerico_invalido(self):
        self.curriculo["citacoes"] = [{"fonte": "Fictícia", "total_trabalhos": True,
                                      "total_citacoes": -1, "data_referencia_fonte": "31/02/2024"}]
        erros = conferir_campos(self.curriculo, "ref")
        self.assertEqual(len(erros), 3)

    def test_contagem_adulterada(self):
        conteudo = self.pacote()["conteudo"]
        conteudo["curriculos"][0]["contagens"]["orientacoes"] = 10
        self.assertTrue(any("contagem inválida" in e for e in conferir_conteudo(conteudo)))

    def test_contagem_booleana(self):
        conteudo = self.pacote()["conteudo"]
        conteudo["curriculos"][0]["contagens"]["orientacoes"] = False
        self.assertTrue(conferir_conteudo(conteudo))

    def test_duplicados(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo, self.curriculo], pasta=Path(pasta))
            conteudo = json.loads(caminho.read_text(encoding="utf-8"))["conteudo"]
        self.assertTrue(any("repetido" in e for e in conteudo["erros_locais"]))
        self.assertTrue(any("repetido" in e for e in conferir_conteudo(conteudo)))

    def test_html_detecta_omissao_original(self):
        html = '<p>ID Lattes: 1234567890123456</p>' + orientacao("Orientação de outra natureza - Universidade Fictícia.")
        self.curriculo.update(processar_html_curriculo(html, ""), html_validacao=html)
        self.curriculo["orientacoes"][0]["instituicao"] = None
        conteudo = self.pacote()["conteudo"]
        self.assertTrue(any("instituição explícita" in e for e in conteudo["erros_locais"]))

    def test_periodo_invertido(self):
        registro = {campo: None for campo in persistencia.CAMPOS_ATIVIDADES if campo != "id_pesquisa"}
        registro.update(ano_inicio=2024, ano_fim=2024, mes_inicio=10, mes_fim=2)
        self.curriculo["atividades_profissionais"] = [registro]
        self.assertTrue(any("anterior" in e for e in conferir_campos(self.curriculo, "ref")))

    def test_categoria_nao_coletada(self):
        self.curriculo["producoes_academicas"] = [{"tipo_producao": "Trabalho em evento", "ano": 2024,
                                                  "doi": None, "texto_original": "Fictício"}]
        self.assertTrue(any("categoria" in e for e in conferir_campos(self.curriculo, "ref")))

    def test_origem_incompativel(self):
        conteudo = self.pacote()["conteudo"]
        conteudo["contexto_lote"] = {"completo": True, "total_extraido": 1, "total_planejado": 1,
             "selecionados": [{"referencia": "curriculo_001", "estado": "extraido", "id_fila": "MES_0001"}]}
        self.assertTrue(any("Origem" in e for e in conferir_conteudo(conteudo)))

    def test_auditoria_nao_altera_pacote(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo], pasta=Path(pasta))
            original = caminho.read_bytes()
            self.assertEqual(auditar_pacote(caminho)["erros"], [])
            self.assertEqual(caminho.read_bytes(), original)
            self.assertEqual(json.loads(original)["parecer"]["estado"], "pendente")

    def test_auditoria_rejeita_hash_adulterado(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo], pasta=Path(pasta))
            pacote = json.loads(caminho.read_text(encoding="utf-8"))
            pacote["conteudo"]["curriculos"][0]["dados"]["resumo_curriculo"] = "Alteração"
            caminho.write_text(json.dumps(pacote), encoding="utf-8")
            with self.assertRaises(ValueError):
                auditar_pacote(caminho)

    def test_aprovacao_nao_ignora_dados_invalidos_em_pacote_antigo(self):
        from coleta.validacao import calcular_hash, ValidacaoPendenteError
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo], pasta=Path(pasta))
            pacote = json.loads(caminho.read_text(encoding="utf-8"))
            pacote["conteudo"]["curriculos"][0]["dados"]["citacoes"] = [{"fonte": "Fonte"}]
            pacote["conteudo"]["curriculos"][0]["contagens"]["citacoes"] = 1
            pacote["conteudo"]["erros_locais"] = []
            pacote["hash_conteudo"] = calcular_hash(pacote["conteudo"])
            caminho.write_text(json.dumps(pacote), encoding="utf-8")
            with patch("builtins.input", side_effect=["a", "Conferido"]), patch("builtins.print"), \
                    patch.object(revisar_lote, "salvar_curriculos") as salvar, self.assertRaises(ValidacaoPendenteError):
                revisar_lote.revisar_lote(caminho, pacote["hash_conteudo"])
            salvar.assert_not_called()
            self.assertEqual(list(Path(pasta).glob("*_revisao_*.json")), [])


class TestGravacaoRevisao(unittest.TestCase):
    def test_bloqueio_impede_segundo_salvamento(self):
        with tempfile.TemporaryDirectory() as pasta:
            with gravacao.bloquear_coleta(Path(pasta)):
                with self.assertRaisesRegex(RuntimeError, "outro salvamento"):
                    with gravacao.bloquear_coleta(Path(pasta)):
                        self.fail("Não deve entrar em um segundo salvamento")
            with gravacao.bloquear_coleta(Path(pasta)):
                pass

    def test_serializacao_invalida_preserva_csv(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.csv"
            caminho.write_bytes(b"original")
            with self.assertRaises(ValueError):
                persistencia._salvar_csv(caminho, ["a"], [{"campo_invalido": 1}])
            self.assertEqual(caminho.read_bytes(), b"original")

    def test_falha_substituicao_preserva_csv(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.csv"
            caminho.write_bytes(b"original")
            with patch.object(gravacao.os, "replace", side_effect=OSError), self.assertRaises(OSError):
                gravacao.escrever_atomico(caminho, b"novo")
            self.assertEqual(caminho.read_bytes(), b"original")
            self.assertEqual(list(Path(pasta).glob("*.tmp")), [])

    def test_reversao_arquivos_existentes_e_novos(self):
        with tempfile.TemporaryDirectory() as pasta:
            antigo, novo = Path(pasta) / "antigo.csv", Path(pasta) / "novo.csv"
            antigo.write_bytes(b"anterior")
            with self.assertRaises(RuntimeError), gravacao.transacao_gravacao():
                gravacao.escrever_atomico(antigo, b"atualizado")
                gravacao.escrever_atomico(novo, b"criado")
                raise RuntimeError("Falha simulada após gravar dois arquivos")
            self.assertEqual(antigo.read_bytes(), b"anterior")
            self.assertFalse(novo.exists())

    def test_interrupcao_reverte(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "arquivo.csv"
            caminho.write_bytes(b"anterior")
            with self.assertRaises(KeyboardInterrupt), gravacao.transacao_gravacao():
                gravacao.escrever_atomico(caminho, b"atualizado")
                raise KeyboardInterrupt
            self.assertEqual(caminho.read_bytes(), b"anterior")

    def test_nao_sobrescreve_alteracao_concorrente_na_reversao(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "arquivo.csv"
            caminho.write_bytes(b"anterior")
            with self.assertRaisesRegex(RuntimeError, "Reversão incompleta"), gravacao.transacao_gravacao():
                gravacao.escrever_atomico(caminho, b"atualizado")
                caminho.write_bytes(b"alteracao_externa")
                raise OSError
            self.assertEqual(caminho.read_bytes(), b"alteracao_externa")

    def test_falha_segunda_fila_reverte_primeira(self):
        with tempfile.TemporaryDirectory() as pasta:
            a, b = Path(pasta) / "a.json", Path(pasta) / "b.json"
            a.write_bytes(b"A"); b.write_bytes(b"B")
            original = gravacao.os.replace
            def substituir(origem, destino):
                if Path(destino) == b.absolute():
                    raise OSError("Falha simulada na segunda fila")
                return original(origem, destino)
            with patch.object(gravacao.os, "replace", side_effect=substituir), self.assertRaises(OSError):
                persistencia_fila.gravar_atualizacao_filas([(a, b"A", "novo A"), (b, b"B", "novo B")])
            self.assertEqual(a.read_bytes(), b"A")
            self.assertEqual(b.read_bytes(), b"B")

    def test_cadastro_invalido_nao_cria_arquivo(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "ids.csv"
            with patch.object(identificadores, "ARQUIVO_IDENTIFICADORES", caminho), self.assertRaises(ValueError):
                identificadores.cadastrar_identificador("EGR_0001", "invalido")
            self.assertFalse(caminho.exists())

    def test_id_injetado_no_registro_nao_substitui_destino(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "registros.csv"
            persistencia._substituir_registros(caminho, ["id_pesquisa", "curso"], "EGR_0001",
                                              [{"id_pesquisa": "EGR_9999", "curso": "Fictício"}])
            self.assertEqual(persistencia._ler_csv(caminho)[0]["id_pesquisa"], "EGR_0001")

    def test_lote_falha_no_segundo_curriculo_reverte_cadastro_e_csv(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            paths = {k: raiz / (k + ".csv") for k in vars(persistencia) if k.startswith("ARQUIVO_")}
            cad = raiz / "ids.csv"
            real = persistencia.salvar_coleta
            preparado = {"id_pesquisa": "EGR_0001", "id_lattes": "1234567890123456", "novo_cadastro": True,
                         **{k: [] for k in CAMPOS_LISTAS}, "resumo_curriculo": None,
                         "ultima_atualizacao_lattes": None}
            segundo = {**preparado, "id_pesquisa": "EGR_0002", "id_lattes": "9876543210987654"}
            def salvar(identificador, dados):
                real(identificador, dados)
                if identificador == "EGR_0002":
                    raise OSError("Falha simulada ao terminar o segundo currículo")
            with patch.multiple(persistencia, **paths), patch.object(identificadores, "ARQUIVO_IDENTIFICADORES", cad), \
                    patch.object(coletar_egressos, "salvar_coleta", side_effect=salvar), self.assertRaises(OSError):
                coletar_egressos.salvar_curriculos([preparado, segundo])
            self.assertEqual(list(raiz.glob("*.csv")), [])


if __name__ == "__main__":
    unittest.main()
