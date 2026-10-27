import unittest

from coleta.validacao import (
    ValidacaoPendenteError,
    calcular_hash,
    criar_parecer_pendente,
    verificar_liberacao,
)


class TestValidacao(unittest.TestCase):

    def setUp(self):
        self.conteudo = {
            "curriculos": [
                {
                    "referencia": "curriculo_001",
                    "formacao": [],
                }
            ]
        }

    def parecer_aprovado(self):
        return {
            "estado": "aprovado",
            "hash_revisado": calcular_hash(self.conteudo),
            "observacoes": "Conferido com dados fictícios.",
        }

    def test_parecer_comeca_pendente(self):
        parecer = criar_parecer_pendente()

        self.assertEqual(parecer["estado"], "pendente")
        self.assertIsNone(parecer["hash_revisado"])

    def test_bloqueia_coleta_pendente(self):
        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(
                self.conteudo,
                [],
                criar_parecer_pendente(),
            )

    def test_bloqueia_parecer_revisar(self):
        parecer = {
            **self.parecer_aprovado(),
            "estado": "revisar",
        }

        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(self.conteudo, [], parecer)

    def test_bloqueia_erros_locais_mesmo_com_aprovacao(self):
        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(
                self.conteudo,
                ["Campo obrigatório ausente."],
                self.parecer_aprovado(),
            )

    def test_libera_conteudo_aprovado_sem_erros(self):
        verificar_liberacao(
            self.conteudo,
            [],
            self.parecer_aprovado(),
        )

    def test_bloqueia_conteudo_alterado_apos_aprovacao(self):
        parecer = self.parecer_aprovado()

        self.conteudo["curriculos"][0]["formacao"].append({
            "tipo_formacao": "Mestrado",
        })

        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(self.conteudo, [], parecer)

    def test_bloqueia_aprovacao_sem_hash(self):
        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(
                self.conteudo,
                [],
                {"estado": "aprovado"},
            )

    def test_bloqueia_aprovacao_de_outro_pacote(self):
        parecer = {
            "estado": "aprovado",
            "hash_revisado": calcular_hash({
                "curriculos": [{"referencia": "outro_curriculo"}],
            }),
        }

        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(self.conteudo, [], parecer)

    def test_ordem_das_chaves_nao_altera_hash(self):
        self.assertEqual(
            calcular_hash({"ano": 2025, "curso": "Curso fictício"}),
            calcular_hash({"curso": "Curso fictício", "ano": 2025}),
        )


if __name__ == "__main__":
    unittest.main()