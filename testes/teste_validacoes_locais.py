import unittest

from coleta.validacoes_locais import validar_curriculo


def curriculo_ficticio():
    return {
        "id_lattes": "1234567890123456",
        "formacao": [],
        "atuacao_profissional": [],
        "atividades_profissionais": [],
        "producoes_academicas": [],
        "citacoes": [],
        "orientacoes": [],
        "premios_titulos": [],
        "resumo_curriculo": None,
        "ultima_atualizacao_lattes": None,
        "html_validacao": "<html><body>Conteúdo fictício.</body></html>",
    }


class TestValidacoesLocais(unittest.TestCase):

    def test_aceita_estrutura_valida_com_listas_vazias(self):
        self.assertEqual(
            validar_curriculo(curriculo_ficticio(), "curriculo_001"),
            [],
        )

    def test_identifica_campo_ausente(self):
        curriculo = curriculo_ficticio()
        del curriculo["citacoes"]

        self.assertIn(
            "curriculo_001: campo citacoes ausente.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_rejeita_campo_que_deveria_ser_lista(self):
        curriculo = curriculo_ficticio()
        curriculo["formacao"] = {}

        self.assertIn(
            "curriculo_001: formacao deve ser uma lista.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_rejeita_registro_que_nao_seja_dicionario(self):
        curriculo = curriculo_ficticio()
        curriculo["formacao"] = ["registro inválido"]

        self.assertIn(
            "curriculo_001: formacao, registro 1, "
            "deve ser um dicionário.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_rejeita_id_invalido_sem_expor_valor(self):
        curriculo = curriculo_ficticio()
        curriculo["id_lattes"] = "identificador_invalido"

        erros = validar_curriculo(curriculo, "curriculo_001")

        self.assertIn(
            "curriculo_001: ID Lattes ausente ou inválido.",
            erros,
        )
        self.assertNotIn("identificador_invalido", " ".join(erros))

    def test_rejeita_resumo_com_tipo_incorreto(self):
        curriculo = curriculo_ficticio()
        curriculo["resumo_curriculo"] = []

        self.assertIn(
            "curriculo_001: resumo_curriculo deve ser texto ou None.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_aceita_data_valida(self):
        curriculo = curriculo_ficticio()
        curriculo["ultima_atualizacao_lattes"] = "29/02/2024"

        self.assertEqual(
            validar_curriculo(curriculo, "curriculo_001"),
            [],
        )

    def test_rejeita_data_impossivel(self):
        curriculo = curriculo_ficticio()
        curriculo["ultima_atualizacao_lattes"] = "31/02/2026"

        self.assertIn(
            "curriculo_001: data de atualização inválida.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_rejeita_formato_de_data_incorreto(self):
        curriculo = curriculo_ficticio()
        curriculo["ultima_atualizacao_lattes"] = "2026-10-26"

        self.assertIn(
            "curriculo_001: atualização deve usar DD/MM/AAAA.",
            validar_curriculo(curriculo, "curriculo_001"),
        )

    def test_rejeita_html_ausente_ou_vazio(self):
        for valor in (None, "", "   "):
            with self.subTest(html=valor):
                curriculo = curriculo_ficticio()
                curriculo["html_validacao"] = valor

                self.assertIn(
                    "curriculo_001: HTML da extração ausente ou vazio.",
                    validar_curriculo(curriculo, "curriculo_001"),
                )

    def test_rejeita_curriculo_que_nao_seja_dicionario(self):
        self.assertEqual(
            validar_curriculo([], "curriculo_001"),
            ["curriculo_001: currículo deve ser um dicionário."],
        )


if __name__ == "__main__":
    unittest.main()