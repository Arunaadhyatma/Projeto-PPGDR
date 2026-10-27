import unittest

from parsers.paginacao_busca import extrair_paginacao_busca


class TestPaginacaoBusca(unittest.TestCase):
    def pagina(self, atual=1, duplicar=True):
        links = ''.join(
            f'<a data-role="paginacao" onclick="submeterPaginacao({(n-1)*10}, 10)" '
            + ('aria-current="page" class="is-current is-disabled"' if n == atual else 'href="javascript:void(0)"')
            + f'>{n}</a>' for n in (1, 2, 3, 4))
        controle = f'<div class="paginacao">{links}</div>'
        return (f'<input name="intCPaginaAtual" value="{atual}">'
                f'<div class="tit_form">Resultados de {(atual-1)*10+1} - {min(atual*10,36)} dos <b>36</b> encontrados para: Pessoa Fictícia</div>'
                + controle + ('<div class="resultado"><ol></ol></div>' + controle if duplicar else ''))

    def test_consolida_topo_e_rodape_sem_duplicar_paginas(self):
        resultado = extrair_paginacao_busca(self.pagina())
        self.assertEqual(resultado['pagina_atual'], 1)
        self.assertEqual(resultado['total_resultados'], 36)
        self.assertEqual([p['numero'] for p in resultado['paginas']], [1,2,3,4])
        self.assertEqual(resultado['paginas'][1]['inicio'], 10)
        self.assertEqual(resultado['paginas'][1]['quantidade'], 10)

    def test_reconhece_pagina_atual_sem_href(self):
        resultado = extrair_paginacao_busca(self.pagina(atual=4))
        self.assertEqual(resultado['pagina_atual'], 4)
        self.assertTrue(resultado['paginas'][3]['atual'])

    def test_pagina_sem_controles_nao_inventa_paginacao(self):
        self.assertEqual(extrair_paginacao_busca('<div class="resultado"><ol></ol></div>'),
                         {'pagina_atual':None, 'total_resultados':None, 'paginas':[]})

    def test_intervalo_tem_prioridade_sobre_campo_oculto_desatualizado(self):
        html = self.pagina().replace('value="1"', 'value="2"')
        self.assertEqual(extrair_paginacao_busca(html)['pagina_atual'],1)

    def test_pagina_dois_com_campo_e_destaque_ainda_na_pagina_um(self):
        html = self.pagina().replace('Resultados de 1 - 10', 'Resultados de 11 - 20')
        resultado = extrair_paginacao_busca(html)
        self.assertEqual(resultado['pagina_atual'],2)
        self.assertFalse(resultado['paginas'][0]['atual'])
        self.assertTrue(resultado['paginas'][1]['atual'])

    def test_rejeita_intervalo_incompleto_que_nao_e_ultima_pagina(self):
        html = self.pagina().replace('Resultados de 1 - 10', 'Resultados de 11 - 19')
        with self.assertRaises(ValueError):extrair_paginacao_busca(html)

    def test_rejeita_intervalo_incompativel(self):
        html = self.pagina().replace('submeterPaginacao(10, 10)', 'submeterPaginacao(20, 10)')
        with self.assertRaises(ValueError):extrair_paginacao_busca(html)

    def test_rejeita_codigo_extra_no_onclick(self):
        html = self.pagina().replace('submeterPaginacao(10, 10)', 'submeterPaginacao(10, 10);outraAcao()')
        with self.assertRaises(ValueError):extrair_paginacao_busca(html)

    def test_rejeita_copias_com_estados_diferentes(self):
        html = self.pagina().replace('aria-current="page" class="is-current is-disabled"', '', 1)
        with self.assertRaises(ValueError):extrair_paginacao_busca(html)

    def test_ignora_script_e_rotulos_de_navegacao(self):
        html = self.pagina() + '''<div class="paginacao">
            <script>document.write("<a data-role='paginacao'>999</a>")</script>
            <a data-role="paginacao" onclick="submeterPaginacao(10, 10)">próximo</a>
            </div>'''
        self.assertEqual(len(extrair_paginacao_busca(html)['paginas']), 4)


if __name__ == '__main__':
    unittest.main()
