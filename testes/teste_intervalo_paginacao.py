import unittest
from unittest.mock import patch

from coleta import paginacao_busca as fluxo


class TestIntervaloPaginacao(unittest.TestCase):
    def leitura(self, pagina):
        # Reproduz a inconsistência observada, somente com dados fictícios.
        html = f'''<input name="parametrosBusca" value="Pessoa Fictícia">
        <input name="intCPaginaAtual" value="1">
        <div class="tit_form">Resultados de {(pagina-1)*10+1} - {pagina*10} dos 20 encontrados para: Pessoa Fictícia</div>
        <div class="paginacao">
          <a data-role="paginacao" onclick="submeterPaginacao(0, 10)" aria-current="page" class="is-disabled is-current">1</a>
          <a data-role="paginacao" onclick="submeterPaginacao(10, 10)" href="javascript:void(0)">2</a>
        </div>'''
        resultados = [{'acao_detalhe': f"javascript:abreDetalhe('K{pagina}_{n}','Pessoa',1,)",
                       'nome': f'Pessoa Fictícia {pagina} {n}', 'descricao': 'Descrição fictícia'}
                      for n in range(10)]
        html += '<div class="resultado"><ol>' + '<li>Fictício</li>' * 10 + '</ol></div>'
        return {'aba': {'id': 'ABA_FICTICIA'}, 'html': html, 'resultados': resultados}

    def navegar(self, origem, destino):
        antiga,nova=self.leitura(origem),self.leitura(destino)
        with patch.object(fluxo,'ler_resultados_busca',return_value=antiga), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}) as clicar, \
             patch.object(fluxo,'localizar_resultados_busca',return_value=nova):
            self.assertEqual(fluxo.navegar_pagina(antiga,destino),nova)
            clicar.assert_called_once()
            self.assertTrue(clicar.call_args.kwargs['clique_nativo'])

    def test_confirma_segunda_pagina_pelo_intervalo(self):
        self.navegar(1,2)

    def test_volta_a_primeira_mesmo_com_destaque_desatualizado(self):
        self.navegar(2,1)


if __name__ == '__main__':
    unittest.main()
