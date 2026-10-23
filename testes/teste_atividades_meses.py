import unittest

from parsers.atividades_profissionais import (
    extrair_atividades_profissionais,
)
from tratamento.normalizacao import normalizar_atividade_profissional


class TestAtividadesMeses(unittest.TestCase):

    def test_extrai_e_normaliza_meses_com_um_ou_dois_digitos(self):
        casos = [
            ("3/2004 - Atual", 3, 2004, None, None),
            ("03/2004 - Atual", 3, 2004, None, None),
            ("2/2002 - 12/2003", 2, 2002, 12, 2003),
            ("02/2002 - 12/2003", 2, 2002, 12, 2003),
            ("2/2002 - 3/2003", 2, 2002, 3, 2003),
        ]

        for periodo, mes_inicio, ano_inicio, mes_fim, ano_fim in casos:
            with self.subTest(periodo=periodo):
                html = f"""
                <div class="title-wrapper">
                    <a name="AtuacaoProfissional"></a>
                    <div class="data-cell">
                        <div class="inst_back">
                            Instituto Fictício, IFIC, Brasil.
                        </div>

                        <div class="subtit-1">Atividades</div>
                        <div></div>

                        <div>{periodo}</div>
                        <div>Ensino, Educação.</div>
                    </div>
                </div>
                """

                atividades = extrair_atividades_profissionais(html)

                self.assertEqual(len(atividades), 1)

                registro = normalizar_atividade_profissional(
                    atividades[0]
                )

                self.assertEqual(registro["periodo_original"], periodo)
                self.assertEqual(registro["mes_inicio"], mes_inicio)
                self.assertEqual(registro["ano_inicio"], ano_inicio)
                self.assertEqual(registro["mes_fim"], mes_fim)
                self.assertEqual(registro["ano_fim"], ano_fim)
                self.assertEqual(registro["tipo_atividade"], "Ensino")
                self.assertEqual(
                    registro["instituicao"],
                    "Instituto Fictício",
                )


if __name__ == "__main__":
    unittest.main()