import unittest

from parsers.orientacoes import extrair_orientacoes


class TestOrientacoes(unittest.TestCase):

    def test_extrai_orientacoes_em_andamento_e_concluidas(self):

        html = """
        <div class="title-wrapper">

            <a name="Orientacoes">
                <h1>Orientações</h1>
            </a>

            <div class="layout-cell layout-cell-12 data-cell">

                <div class="inst_back">
                    <b>Orientações e supervisões em andamento</b>
                </div>

                <div class="cita-artigos">
                    <b>Dissertação de mestrado</b>
                </div>

                <span class="transform">
                    Pessoa A. Título da pesquisa.
                    Início: 2025.
                    Dissertação
                    (Mestrado em Desenvolvimento Regional)
                    - Universidade Exemplo.
                    (Orientador).
                </span>


                <div class="cita-artigos">
                    <b>Tese de doutorado</b>
                </div>

                <span class="transform">
                    Pessoa B. Outra pesquisa.
                    Início: 2024.
                    Tese
                    (Doutorado em Desenvolvimento Regional)
                    - Universidade Exemplo.
                    (Orientador).
                </span>


                <div class="inst_back">
                    <b>Orientações e supervisões concluídas</b>
                </div>

                <div class="cita-artigos">
                    <b>Trabalho de conclusão de curso de graduação</b>
                </div>

                <span class="transform">
                    Pessoa C.
                    Trabalho de exemplo.
                    2026.
                    Trabalho de Conclusão de Curso.
                    (Graduação em Ciência da Computação)
                    - Universidade Exemplo.
                    Orientador: Professor Exemplo.
                </span>


                <div class="cita-artigos">
                    <b>Iniciação científica</b>
                </div>

                <span class="transform">
                    Pessoa D.
                    Projeto de iniciação científica.
                    2025.
                    Iniciação Científica.
                    (Graduando em Sistemas de Informação)
                    - Universidade Exemplo.
                    Orientador: Professor Exemplo.
                </span>

            </div>
        </div>
        """

        orientacoes = extrair_orientacoes(html)

        self.assertEqual(
            len(orientacoes),
            4
        )

        self.assertEqual(
            orientacoes[0]["situacao"],
            "Em andamento"
        )

        self.assertEqual(
            orientacoes[0]["tipo_orientacao"],
            "Dissertação de mestrado"
        )

        self.assertEqual(
            orientacoes[0]["ano"],
            2025
        )

        self.assertEqual(
            orientacoes[0]["curso"],
            "Desenvolvimento Regional"
        )

        self.assertEqual(
            orientacoes[0]["papel"],
            "Orientador"
        )

        self.assertEqual(
            orientacoes[1]["tipo_orientacao"],
            "Tese de doutorado"
        )

        self.assertEqual(
            orientacoes[1]["ano"],
            2024
        )

        self.assertEqual(
            orientacoes[2]["situacao"],
            "Concluída"
        )

        self.assertEqual(
            orientacoes[2]["tipo_orientacao"],
            "Trabalho de conclusão de curso de graduação"
        )

        self.assertEqual(
            orientacoes[2]["ano"],
            2026
        )

        self.assertEqual(
            orientacoes[2]["curso"],
            "Ciência da Computação"
        )

        self.assertEqual(
            orientacoes[3]["tipo_orientacao"],
            "Iniciação científica"
        )

        self.assertEqual(
            orientacoes[3]["ano"],
            2025
        )

        self.assertEqual(
            orientacoes[3]["curso"],
            "Sistemas de Informação"
        )


if __name__ == "__main__":
    unittest.main()