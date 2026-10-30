from testes.populacao_ficticia import formacao_elegivel
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from coleta import revisar_lote as revisao
from coleta.validacao import (ValidacaoPendenteError, calcular_hash, criar_parecer_pendente)
from coleta.validacoes_locais import CAMPOS_LISTAS


class TestRevisarLote(unittest.TestCase):

    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)

        self.pasta = Path(temporaria.name)
        self.caminho = self.pasta / "lote_ficticio.json"

        self.dados = {campo: [] for campo in CAMPOS_LISTAS}
        self.dados.update(id_lattes="1234567890123456", resumo_curriculo=None,
                          ultima_atualizacao_lattes=None)

        self.dados["formacao"] = [formacao_elegivel()]
        self.conteudo = {
            "versao": 1,
            "lote_id": "lote_ficticio",
            "curriculos": [{
                "referencia": "curriculo_001",
                "dados": self.dados,
                "html": "<p>Conteúdo fictício.</p>",
                "contagens": {campo: len(self.dados[campo]) for campo in CAMPOS_LISTAS},
            }],
            "erros_locais": [],
        }

        self.gravar_pacote()

        self.preparar = self.substituir("preparar_curriculos")
        self.preparar.return_value = [{"id_pesquisa": "EGR_0001"}]

        self.mostrar = self.substituir("mostrar_resumo")
        self.salvar = self.substituir("salvar_curriculos")

        impressao = patch("builtins.print")
        impressao.start()
        self.addCleanup(impressao.stop)

    def substituir(self, nome):
        substituicao = patch.object(revisao, nome)
        resultado = substituicao.start()
        self.addCleanup(substituicao.stop)
        return resultado

    def gravar_pacote(self):
        self.hash = calcular_hash(self.conteudo)

        pacote = {
            "conteudo": self.conteudo,
            "hash_conteudo": self.hash,
            "parecer": criar_parecer_pendente(),
        }

        self.caminho.write_text(
            json.dumps(pacote, ensure_ascii=False),
            encoding="utf-8",
        )

    def verificar_sem_persistencia(self):
        self.preparar.assert_not_called()
        self.mostrar.assert_not_called()
        self.salvar.assert_not_called()

    def test_resposta_n_registra_parecer_sem_persistir(self):
        original = self.caminho.read_bytes()

        with patch(
            "builtins.input",
            side_effect=["a", "Conferido no teste.", "n", "s"],
        ) as perguntar:
            revisao.revisar_lote(self.caminho, self.hash)

        self.verificar_sem_persistencia()
        self.assertEqual(perguntar.call_count, 4)
        self.assertEqual(self.caminho.read_bytes(), original)

        arquivos = list(self.pasta.glob("*_revisao_*.json"))
        self.assertEqual(len(arquivos), 1)

        registrado = json.loads(
            arquivos[0].read_text(encoding="utf-8")
        )

        self.assertEqual(
            registrado["parecer"]["estado"],
            "aprovado",
        )
        self.assertEqual(
            registrado["parecer"]["hash_revisado"],
            self.hash,
        )

    def test_parecer_revisar_nao_pergunta_sobre_salvamento(self):
        with patch(
            "builtins.input",
            side_effect=["r", "Precisa de correção."],
        ) as perguntar:
            revisao.revisar_lote(self.caminho, self.hash)

        self.verificar_sem_persistencia()
        self.assertEqual(perguntar.call_count, 2)

        arquivos = list(self.pasta.glob("*_revisao_*.json"))
        self.assertEqual(len(arquivos), 1)

        registrado = json.loads(
            arquivos[0].read_text(encoding="utf-8")
        )
        self.assertEqual(
            registrado["parecer"]["estado"],
            "revisar",
        )

    def test_hash_incorreto_bloqueia_registro_e_persistencia(self):
        with patch(
            "builtins.input",
            side_effect=["a", "Conferência fictícia."],
        ) as perguntar:
            with self.assertRaises(ValidacaoPendenteError):
                revisao.revisar_lote(
                    self.caminho,
                    "hash_de_outro_pacote",
                )

        self.verificar_sem_persistencia()
        self.assertEqual(perguntar.call_count, 2)
        self.assertEqual(
            list(self.pasta.glob("*_revisao_*.json")),
            [],
        )

    def test_erros_locais_impedem_aprovacao(self):
        self.conteudo["erros_locais"] = ["Erro fictício."]
        self.gravar_pacote()

        with patch(
            "builtins.input",
            side_effect=["a", "Tentativa de aprovação."],
        ):
            with self.assertRaises(ValidacaoPendenteError):
                revisao.revisar_lote(self.caminho, self.hash)

        self.verificar_sem_persistencia()
        self.assertEqual(
            list(self.pasta.glob("*_revisao_*.json")),
            [],
        )

    def test_s_persiste_somente_apos_confirmacao(self):
        ordem = Mock()
        ordem.attach_mock(self.preparar, "preparar")
        ordem.attach_mock(self.mostrar, "mostrar")
        ordem.attach_mock(self.salvar, "salvar")

        def responder(pergunta):
            self.verificar_sem_persistencia()

            if pergunta.startswith("Parecer:"):
                return "a"
            if pergunta.startswith("Observações"):
                return "Conferência fictícia."
            return "s"

        with patch("builtins.input", side_effect=responder):
            revisao.revisar_lote(self.caminho, self.hash)

        preparados = self.preparar.return_value

        self.assertEqual(ordem.mock_calls, [
            call.preparar([self.dados]),
            call.mostrar(preparados),
            call.salvar(preparados),
        ])

    def test_cancelar_e_descartar_remove_lote_sem_persistir(self):
        # A limpeza exige o nome real de pacote gerado pelo programa.
        caminho_antigo = self.caminho

        self.conteudo["lote_id"] = "a" * 32
        self.caminho = self.pasta / f"lote_{'a' * 32}.json"
        self.gravar_pacote()

        caminho_antigo.unlink()

        outro = self.pasta / f"lote_{'b' * 32}.json"
        outro.write_text(
            json.dumps({
                "conteudo": {"lote_id": "b" * 32},
            }),
            encoding="utf-8",
        )

        csv = self.pasta / "formacao.csv"
        csv.write_text(
            "id_pesquisa,curso\nEGR_0001,Curso fictício\n",
            encoding="utf-8",
        )

        outro_original = outro.read_bytes()
        csv_original = csv.read_bytes()

        with patch(
            "builtins.input",
            side_effect=["a", "Conferido no teste.", "n", "n"],
        ) as perguntar:
            revisao.revisar_lote(self.caminho, self.hash)

        self.verificar_sem_persistencia()
        self.assertEqual(perguntar.call_count, 4)

        self.assertFalse(self.caminho.exists())
        self.assertEqual(
            list(self.pasta.glob(f"lote_{'a' * 32}_revisao_*.json")),
            [],
        )

        self.assertEqual(outro.read_bytes(), outro_original)
        self.assertEqual(csv.read_bytes(), csv_original)

if __name__ == "__main__":
    unittest.main()
