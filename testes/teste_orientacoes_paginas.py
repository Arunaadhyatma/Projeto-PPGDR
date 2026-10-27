import unittest

from parsers.orientacoes import extrair_orientacoes


class TestOrientacoesPaginas(unittest.TestCase):
    def extrair(self, texto):
        html = '''<div><a name="Orientacoes"></a><div class="data-cell">
        <div class="inst_back">Orientações concluídas</div>
        <div class="cita-artigos">Trabalho acadêmico</div>
        <span class="transform">''' + texto + '</span></div></div>'
        return extrair_orientacoes(html)[0]

    def test_ano_com_folhas_antes_do_tipo(self):
        for trecho in ("2004. 67 f. Monografia.", "2005. 0 f. Trabalho de Conclusão de Curso."):
            with self.subTest(trecho=trecho):
                registro = self.extrair('Pessoa Fictícia. Pesquisa fictícia. ' + trecho)
                self.assertEqual(registro['ano'], int(trecho[:4]))

    def test_ano_sem_folhas_continua_funcionando(self):
        self.assertEqual(self.extrair('Pessoa Fictícia. Pesquisa fictícia. 2024. Dissertação.')['ano'], 2024)

    def test_nao_confunde_ano_do_titulo_com_conclusao(self):
        texto = 'Pessoa Fictícia. Contexto de 1999. Pesquisa regional. 2004. 42 f. Monografia.'
        self.assertEqual(self.extrair(texto)['ano'], 2004)


if __name__ == '__main__':
    unittest.main()
