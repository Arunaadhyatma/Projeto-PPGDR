import unittest

from parsers.resultados_busca import extrair_resultados_busca


class TestResultadosBusca(unittest.TestCase):

    def test_extrai_nome_descricao_e_acao(self):
        html = """
        <div class="resultado">
            <ol>
                <li>
                    <b>
                        <a href="javascript:abreDetalhe('FICTICIO_A')">
                            Pessoa Exemplo
                        </a>
                    </b>
                    <img alt="Brasil">
                    <br>
                    Doutorado em Desenvolvimento Regional.
                    <br>
                    Universidade Fictícia, Brasil (2018).
                </li>
            </ol>
        </div>
        """

        self.assertEqual(extrair_resultados_busca(html), [{
            "posicao": 1,
            "nome": "Pessoa Exemplo",
            "descricao": (
                "Doutorado em Desenvolvimento Regional. "
                "Universidade Fictícia, Brasil (2018)."
            ),
            "acao_detalhe": (
                "javascript:abreDetalhe('FICTICIO_A')"
            ),
        }])

    def test_preserva_homonimos_com_acoes_distintas(self):
        html = """
        <div class="resultado">
            <ol>
                <li>
                    <a href="javascript:abreDetalhe('FICTICIO_A')">
                        Pessoa Exemplo
                    </a>
                    <br>Mestrado em Educação.
                </li>
                <li>
                    <a href="javascript:abreDetalhe('FICTICIO_B')">
                        Pessoa Exemplo
                    </a>
                    <br>Doutorado em Administração.
                </li>
            </ol>
        </div>
        """

        resultados = extrair_resultados_busca(html)

        self.assertEqual(len(resultados), 2)
        self.assertEqual(
            [r["posicao"] for r in resultados],
            [1, 2],
        )
        self.assertEqual(
            resultados[0]["nome"],
            resultados[1]["nome"],
        )
        self.assertNotEqual(
            resultados[0]["acao_detalhe"],
            resultados[1]["acao_detalhe"],
        )
        self.assertEqual(
            resultados[1]["descricao"],
            "Doutorado em Administração.",
        )

    def test_pagina_sem_resultados_retorna_lista_vazia(self):
        html = "<div>Nenhum currículo encontrado.</div>"

        self.assertEqual(extrair_resultados_busca(html), [])

    def test_ignora_links_que_nao_abrem_detalhes(self):
        html = """
        <div class="resultado">
            <ol>
                <li><a href="/ajuda">Ajuda</a></li>
            </ol>
        </div>
        <a href="javascript:abreDetalhe('FORA_DA_LISTA')">
            Link fora da lista
        </a>
        """

        self.assertEqual(extrair_resultados_busca(html), [])

    def test_ignora_candidato_sem_nome(self):
        html = """
        <div class="resultado">
            <ol>
                <li>
                    <a href="javascript:abreDetalhe('FICTICIO_A')">
                    </a>
                </li>
            </ol>
        </div>
        """

        self.assertEqual(extrair_resultados_busca(html), [])

    def test_remove_elementos_auxiliares_da_descricao(self):
        html = """
        <div class="resultado">
            <ol>
                <li>
                    <a href="javascript:abreDetalhe('FICTICIO_A')">
                        Pessoa Exemplo
                    </a>
                    <script>conteudo_auxiliar()</script>
                    <style>.exemplo { color: red; }</style>
                    <br>Pesquisa em educação.
                </li>
            </ol>
        </div>
        """

        resultados = extrair_resultados_busca(html)

        self.assertEqual(
            resultados[0]["descricao"],
            "Pesquisa em educação.",
        )


if __name__ == "__main__":
    unittest.main()