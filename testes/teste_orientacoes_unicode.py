import unittest

from parsers.orientacoes import extrair_orientacoes


class TestOrientacoesUnicode(unittest.TestCase):
    def html_ficticio(self, extenso):
        preenchimento = "<p>Conteúdo fictício sem dados pessoais.</p>" * (16000 if extenso else 1)
        return (
            '<html><head><meta charset="ISO-8859-1"></head><body>'
            + preenchimento + '''
            <div class="title-wrapper">
              <a name="Orientacoes"><h1>Orientações</h1></a>
              <div class="data-cell">
                <div class="inst_back">Orientações em andamento</div>
                <div class="cita-artigos">Dissertação de mestrado</div>
                <span class="transform">Pessoa Fictícia A. Pesquisa fictícia.
                  Início: 2026. Dissertação (Mestrado em Políticas Públicas)
                  - Universidade Fictícia de São Tomé. (Orientador).
                </span>
                <div class="inst_back">Orientações concluídas</div>
                <div class="cita-artigos">Dissertação de mestrado</div>
                <span class="transform">Pessoa Fictícia B. Pesquisa fictícia.
                  2024. Dissertação (Mestrado em Políticas Públicas)
                  - Universidade Fictícia de São Tomé. Orientador: Pessoa Fictícia C.
                </span>
              </div>
            </div></body></html>'''
        )

    def conferir(self, extenso):
        registros = extrair_orientacoes(self.html_ficticio(extenso))
        self.assertEqual(len(registros), 2)
        self.assertEqual([r["ano"] for r in registros], [2026, 2024])
        self.assertEqual([r["situacao"] for r in registros], ["Em andamento", "Concluída"])
        for registro in registros:
            self.assertEqual(registro["tipo_orientacao"], "Dissertação de mestrado")
            self.assertEqual(registro["curso"], "Políticas Públicas")
            self.assertEqual(registro["instituicao"], "Universidade Fictícia de São Tomé")
            self.assertEqual(registro["papel"], "Orientador")

    def test_documento_extenso_com_declaracao_antiga_preserva_unicode_e_anos(self):
        self.conferir(extenso=True)

    def test_documento_curto_preserva_unicode_e_anos(self):
        self.conferir(extenso=False)


if __name__ == "__main__":
    unittest.main()
