import unittest
from copy import deepcopy

from coleta.validacao import (
    ValidacaoPendenteError,
    calcular_hash,
    criar_parecer_pendente,
    registrar_parecer,
    verificar_liberacao,
)


class TestRegistroParecer(unittest.TestCase):

    def setUp(self):
        conteudo = {
            "versao": 1,
            "lote_id": "lote_ficticio",
            "curriculos": [{"referencia": "curriculo_001"}],
            "erros_locais": [],
        }

        self.pacote = {
            "conteudo": conteudo,
            "hash_conteudo": calcular_hash(conteudo),
            "parecer": criar_parecer_pendente(),
        }

    def registrar(self, estado="aprovado"):
        return registrar_parecer(
            self.pacote,
            estado=estado,
            hash_revisado=self.pacote["hash_conteudo"],
            observacoes="Conferência com dados fictícios.",
        )

    def test_registra_aprovacao_sem_modificar_original(self):
        original = deepcopy(self.pacote)

        atualizado = self.registrar()

        self.assertEqual(self.pacote, original)
        self.assertEqual(
            atualizado["parecer"]["estado"],
            "aprovado",
        )
        self.assertEqual(
            atualizado["parecer"]["hash_revisado"],
            original["hash_conteudo"],
        )
        self.assertIn("registrado_em", atualizado["parecer"])

        verificar_liberacao(
            atualizado["conteudo"],
            atualizado["conteudo"]["erros_locais"],
            atualizado["parecer"],
        )

    def test_registra_revisar_mas_mantem_salvamento_bloqueado(self):
        atualizado = self.registrar(estado="revisar")

        self.assertEqual(
            atualizado["parecer"]["estado"],
            "revisar",
        )

        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(
                atualizado["conteudo"],
                atualizado["conteudo"]["erros_locais"],
                atualizado["parecer"],
            )

    def test_rejeita_pacote_alterado(self):
        self.pacote["conteudo"]["curriculos"].append({
            "referencia": "curriculo_002",
        })

        with self.assertRaises(ValidacaoPendenteError):
            self.registrar()

    def test_rejeita_hash_de_outra_revisao(self):
        with self.assertRaises(ValidacaoPendenteError):
            registrar_parecer(
                self.pacote,
                estado="aprovado",
                hash_revisado="hash_de_outro_pacote",
                observacoes="Conferência fictícia.",
            )

    def test_rejeita_aprovacao_com_erros_locais(self):
        self.pacote["conteudo"]["erros_locais"].append(
            "Erro fictício."
        )
        self.pacote["hash_conteudo"] = calcular_hash(
            self.pacote["conteudo"]
        )

        with self.assertRaises(ValidacaoPendenteError):
            self.registrar()

    def test_rejeita_estado_desconhecido(self):
        with self.assertRaises(ValueError):
            self.registrar(estado="liberado")

    def test_rejeita_observacoes_vazias(self):
        with self.assertRaises(ValueError):
            registrar_parecer(
                self.pacote,
                estado="aprovado",
                hash_revisado=self.pacote["hash_conteudo"],
                observacoes="   ",
            )


if __name__ == "__main__":
    unittest.main()