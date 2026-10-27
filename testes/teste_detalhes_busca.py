import unittest

from parsers.detalhes_busca import extrair_detalhes_busca


def painel_ficticio(src):
    return f"""
    <div class="moldal">
        <div class="conteudo">
            <iframe class="iframe-modal" src="{src}"></iframe>
            <a id="idbtnabrircurriculo"
               href="javascript:chamarFuncaoAbreCV()">
                Abrir Currículo
            </a>
        </div>
    </div>
    """


class TestDetalhesBusca(unittest.TestCase):

    def test_extrai_identificacao_da_previa(self):
        src = (
            "/buscatextual/preview.do"
            "?metodo=apresentar&amp;id=FICTICIO_A"
        )

        detalhes = extrair_detalhes_busca(painel_ficticio(src))

        self.assertEqual(detalhes, {
            "identificador_previa": "FICTICIO_A",
            "src_previa": (
                "/buscatextual/preview.do"
                "?metodo=apresentar&id=FICTICIO_A"
            ),
            "texto_botao": "Abrir Currículo",
        })

    def test_pagina_sem_painel_retorna_none(self):
        self.assertIsNone(
            extrair_detalhes_busca("<html></html>")
        )

    def test_rejeita_dois_paineis(self):
        painel = painel_ficticio(
            "/buscatextual/preview.do"
            "?metodo=apresentar&amp;id=FICTICIO_A"
        )

        with self.assertRaises(ValueError):
            extrair_detalhes_busca(painel + painel)

    def test_rejeita_previa_ausente(self):
        html = """
        <div class="moldal">
            <a id="idbtnabrircurriculo">Abrir Currículo</a>
        </div>
        """

        with self.assertRaises(ValueError):
            extrair_detalhes_busca(html)

    def test_rejeita_previa_externa(self):
        html = painel_ficticio(
            "https://example.org/buscatextual/preview.do"
            "?metodo=apresentar&amp;id=FICTICIO_A"
        )

        with self.assertRaises(ValueError):
            extrair_detalhes_busca(html)

    def test_rejeita_identificador_ausente_ou_repetido(self):
        consultas = [
            "?metodo=apresentar",
            "?metodo=apresentar&amp;id=",
            "?metodo=apresentar&amp;id=A&amp;id=B",
        ]

        for consulta in consultas:
            with self.subTest(consulta=consulta):
                html = painel_ficticio(
                    "/buscatextual/preview.do" + consulta
                )

                with self.assertRaises(ValueError):
                    extrair_detalhes_busca(html)

    def test_rejeita_caminho_ou_metodo_diferente(self):
        enderecos = [
            "/buscatextual/outra.do?metodo=apresentar&amp;id=A",
            "/buscatextual/preview.do?metodo=outro&amp;id=A",
        ]

        for endereco in enderecos:
            with self.subTest(endereco=endereco):
                with self.assertRaises(ValueError):
                    extrair_detalhes_busca(
                        painel_ficticio(endereco)
                    )


if __name__ == "__main__":
    unittest.main()