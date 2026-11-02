import unittest
from unittest.mock import Mock, patch

from coleta import paginacao_busca as fluxo
from coleta.selecao_resultado import confirmar_candidato


class TestNavegacaoPaginas(unittest.TestCase):
    def leitura(self, numero):
        links = ''.join(f'<a data-role="paginacao" onclick="submeterPaginacao({(n-1)*10}, 10)" '
                        + ('aria-current="page"' if n == numero else 'href="javascript:void(0)"')
                        + f'>{n}</a>' for n in (1,2))
        return {'aba': {'id':f'aba_{numero}'}, 'html': (
            f'<input name="parametrosBusca" value="Pessoa Fictícia">'
            f'<input name="intCPaginaAtual" value="{numero}">'
            f'<div class="paginacao">{links}</div>'), 'resultados':[
                {'nome':f'Pessoa Fictícia {numero}', 'descricao':'Descrição fictícia',
                 'acao_detalhe':f"javascript:abreDetalhe('K{numero}','Pessoa',1,)"}]}

    def test_navega_uma_vez_e_devolve_snapshot_da_pagina_destino(self):
        primeira,segunda = self.leitura(1),self.leitura(2)
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}) as clicar, \
             patch.object(fluxo,'localizar_resultados_busca',side_effect=[primeira,segunda,segunda]), \
             patch.object(fluxo.time,'sleep'):
            self.assertEqual(fluxo.navegar_pagina(primeira,2),segunda)
            clicar.assert_called_once()

    def test_aguarda_descricao_preenchida_depois_da_lista(self):
        primeira,segunda=self.leitura(1),self.leitura(2)
        incompleta=self.leitura(2)
        incompleta['resultados'][0]['descricao']=''
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}) as clicar, \
             patch.object(fluxo,'localizar_resultados_busca',side_effect=[incompleta,segunda,segunda]), \
             patch.object(fluxo.time,'sleep'):
            entregue=fluxo.navegar_pagina(primeira,2)
        self.assertEqual(entregue['resultados'][0]['descricao'],'Descrição fictícia')
        clicar.assert_called_once()

    def test_pagina_que_nao_estabiliza_devolve_ultima_leitura_sem_novo_clique(self):
        primeira=self.leitura(1)
        def variando():
            variando.n+=1
            leitura=self.leitura(2)
            leitura['resultados'][0]['descricao']=f'Variação {variando.n}'
            return leitura
        variando.n=0
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}) as clicar, \
             patch.object(fluxo,'localizar_resultados_busca',side_effect=variando), \
             patch.object(fluxo.time,'sleep'), \
             patch.object(fluxo.time,'monotonic',side_effect=[0,0,1,2,3,100,100,100]):
            entregue=fluxo.navegar_pagina(primeira,2)
        self.assertTrue(entregue['resultados'][0]['descricao'].startswith('Variação'))
        clicar.assert_called_once()

    def test_nao_navega_se_resultados_mudaram(self):
        with patch.object(fluxo,'ler_resultados_busca',return_value=self.leitura(2)), \
             patch.object(fluxo,'executar_script_busca') as clicar:
            with self.assertRaises(RuntimeError):fluxo.navegar_pagina(self.leitura(1),2)
            clicar.assert_not_called()

    def test_rejeita_destino_ausente(self):
        with self.assertRaises(ValueError):fluxo.navegar_pagina(self.leitura(1),3)

    def test_timeout_nao_repete_clique(self):
        primeira=self.leitura(1)
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}) as clicar, \
             patch.object(fluxo.time,'monotonic',side_effect=[0,11]):
            with self.assertRaises(RuntimeError):fluxo.navegar_pagina(primeira,2)
            clicar.assert_called_once()

    def test_perda_da_resposta_do_clique_exige_confirmacao_da_pagina_destino(self):
        primeira,segunda=self.leitura(1),self.leitura(2)
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',side_effect=RuntimeError('contexto destruído')) as clicar, \
             patch.object(fluxo,'localizar_resultados_busca',return_value=segunda):
            self.assertEqual(fluxo.navegar_pagina(primeira,2),segunda)
            clicar.assert_called_once()

    def test_terminal_avanca_e_confirma_candidato_da_segunda_pagina(self):
        primeira,segunda=self.leitura(1),self.leitura(2)
        with patch('builtins.input',side_effect=['p','1','s']),patch('builtins.print'), \
             patch.object(fluxo,'navegar_pagina',return_value=segunda) as navegar:
            leitura,candidato=fluxo.selecionar_com_paginacao(primeira,'Pessoa Fictícia',selecionar=confirmar_candidato)
            self.assertEqual(leitura['aba'],segunda['aba'])
            self.assertEqual(candidato,segunda['resultados'][0])
            navegar.assert_called_once()

    def test_terminal_volta_a_pagina_anterior(self):
        primeira,segunda=self.leitura(1),self.leitura(2)
        with patch('builtins.input',side_effect=['a','0']),patch('builtins.print'), \
             patch.object(fluxo,'navegar_pagina',return_value=primeira) as navegar:
            leitura,candidato=fluxo.selecionar_com_paginacao(segunda,'Pessoa Fictícia',selecionar=confirmar_candidato)
            self.assertIsNone(candidato)
            self.assertEqual(leitura['aba'],primeira['aba'])
            self.assertEqual(navegar.call_args.args[1],1)

    def test_consulta_diferente_apos_clique_interrompe(self):
        primeira,segunda=self.leitura(1),self.leitura(2)
        segunda['html']=segunda['html'].replace('value="Pessoa Fictícia"','value="Outra Pessoa"')
        with patch.object(fluxo,'ler_resultados_busca',return_value=primeira), \
             patch.object(fluxo,'executar_script_busca',return_value={'acionado':True}), \
             patch.object(fluxo,'localizar_resultados_busca',return_value=segunda):
            with self.assertRaisesRegex(RuntimeError,'consulta mudou'):fluxo.navegar_pagina(primeira,2)


if __name__ == '__main__':
    unittest.main()
