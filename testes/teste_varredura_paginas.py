from copy import deepcopy
import unittest
from unittest.mock import Mock, patch
import re
from coleta.procurar_candidato import procurar_candidato, descricao_compativel, SemCorrespondenciaError
from coleta.estado_pagina import EstadoColetaError
from parsers.paginacao_busca import extrair_paginacao_busca


class TestVarreduraPaginas(unittest.TestCase):
    def pagina(self,n,alvos=()):
        qtd=5 if n==3 else 10
        resultados=[{'nome':'Pessoa Fictícia' if j in alvos else f'Outra Pessoa {n} {j}',
            'descricao':('Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau, Brasil(2005)'
                         if j in alvos else 'Doutorado em Área Fictícia pela Universidade Fictícia, Brasil(2010)'),
            'acao_detalhe':f"javascript:abreDetalhe('K{n}_{j}','Pessoa',1,)"} for j in range(qtd)]
        links=''.join(f'<a data-role="paginacao" onclick="submeterPaginacao({(k-1)*10}, 10)">{k}</a>' for k in (1,2,3))
        html=(f'<input name="parametrosBusca" value="Pessoa Fictícia"><input name="intCPaginaAtual" value="1">'
            f'<div class="tit_form">Resultados de {(n-1)*10+1} - {min(n*10,25)} dos 25 encontrados para: Pessoa Fictícia</div>'
            f'<div class="paginacao">{links}</div><div class="resultado"><ol>'+''.join('<li>Fictício</li>' for _ in resultados)+'</ol></div>')
        return {'html':html,'aba':{'id':f'FICT_{n}'},'resultados':resultados}

    def test_percorre_ate_final_e_retorna_pagina_da_correspondencia_unica(self):
        paginas={n:self.pagina(n,(4,) if n==2 else ()) for n in (1,2,3)}
        navegar=Mock(side_effect=lambda _,n:deepcopy(paginas[n]));selecionar=Mock(side_effect=AssertionError)
        egresso={'nivel_formacao':'Mestrado','ano_defesa_informado':2003}
        with patch('builtins.print'):
            leitura,c=procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=navegar,selecionar=selecionar,egresso=egresso)
        self.assertEqual([x.args[1] for x in navegar.call_args_list],[2,3,2])
        self.assertEqual(c,paginas[2]['resultados'][4]);self.assertEqual(leitura['aba'],paginas[2]['aba'])
        self.assertIn('selecao_automatica',leitura)

    def test_sem_nome_exato_preserva_todos_para_conferencia_apos_ultima_pagina(self):
        paginas={n:self.pagina(n) for n in (1,2,3)}
        navegar=Mock(side_effect=lambda _,n:paginas[n])
        manual=Mock(return_value=None)
        with patch('builtins.print'):
            _, candidato=procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=navegar,selecionar=manual)
        self.assertIsNone(candidato)
        self.assertEqual(len(manual.call_args.args[0]['resultados']),25)
        self.assertEqual([x.args[1] for x in navegar.call_args_list],[2,3])

    def test_duas_correspondencias_exigem_escolha(self):
        paginas={n:self.pagina(n,(0,) if n in (1,3) else ()) for n in (1,2,3)}
        manual=Mock(side_effect=lambda l,n:l['resultados'][1])
        with patch('builtins.print'):
            l,c=procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=lambda _,n:paginas[n],selecionar=manual)
        manual.assert_called_once();self.assertEqual(c,paginas[3]['resultados'][0]);self.assertNotIn('selecao_automatica',l)

    def test_doutorado_sem_mestrado_na_descricao_vai_para_conferencia(self):
        paginas={n:self.pagina(n,(0,) if n==2 else ()) for n in (1,2,3)}
        paginas[2]['resultados'][0]['descricao']='Doutorado em Outra Área pela Universidade Fictícia'
        manual=Mock(side_effect=lambda l,n:l['resultados'][0])
        with patch('builtins.print'):
            l,c=procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=lambda _,n:paginas[n],selecionar=manual)
        manual.assert_called_once();self.assertEqual(c,paginas[2]['resultados'][0])

    def test_pagina_incompleta_nao_e_aceita_como_busca_completa(self):
        p=self.pagina(2);p['resultados'].pop()
        with patch('builtins.print'),self.assertRaises(EstadoColetaError):
            procurar_candidato(self.pagina(1),'Pessoa Fictícia',navegar=lambda _,n:p,selecionar=Mock())

    def test_nome_parcial_nao_exclui_formacao_mas_curso_e_instituicao_devem_corresponder(self):
        c=self.pagina(1,(0,))['resultados'][0]
        self.assertTrue(descricao_compativel(c,'Pessoa Fictícia'))
        self.assertTrue(descricao_compativel({**c,'nome':'Pessoa Fictícia Silva'},'Pessoa Fictícia'))
        self.assertFalse(descricao_compativel({**c,'descricao':c['descricao'].replace('Fundação Universidade Regional de Blumenau','Universidade Fictícia')},'Pessoa Fictícia'))
        self.assertFalse(descricao_compativel({**c,'descricao':c['descricao'].replace('Desenvolvimento Regional','Desenvolvimento Regional e Meio Ambiente')},'Pessoa Fictícia'))

    def test_controle_proximo_da_pagina_onze_revela_pagina_doze(self):
        links=''.join(f'<a data-role="paginacao" onclick="submeterPaginacao({(n-1)*10}, 10)">{n}</a>' for n in range(1,12))
        html=('<input name="intCPaginaAtual" value="1"><div class="tit_form">Resultados de 101 - 110 dos 195 encontrados</div>'
              f'<div class="paginacao">{links}<a data-role="paginacao" onclick="submeterPaginacao(110, 10)">próximo</a></div>')
        p=extrair_paginacao_busca(html);self.assertEqual(p['pagina_atual'],11)
        self.assertEqual(p['paginas'][-1]['numero'],12)

    def test_resultados_mudam_antes_de_retornar_ao_alvo(self):
        paginas={n:self.pagina(n,(0,) if n==1 else ()) for n in (1,2,3)}
        def navegar(_,n):
            return self.pagina(1) if n==1 else paginas[n]
        with patch('builtins.print'),self.assertRaises(EstadoColetaError):
            procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=navegar,selecionar=Mock())

    def pagina_grande(self,n,alvo=0):
        p=self.pagina(3 if n==20 else 1,(0,) if n==alvo else ())
        inicio=12 if n>=12 else 1
        links=''.join(f'<a data-role="paginacao" onclick="submeterPaginacao({(k-1)*10}, 10)">{k}</a>'
                      for k in range(inicio,min(inicio+10,20)+1))
        if inicio==1:links+='<a data-role="paginacao" onclick="submeterPaginacao(110, 10)">próximo</a>'
        else:links+='<a data-role="paginacao" onclick="submeterPaginacao(0, 10)">anterior</a>'
        p['html']=re.sub(r'<div class="paginacao">.*?</div>',f'<div class="paginacao">{links}</div>',p['html'])
        p['html']=re.sub(r'Resultados de .*? encontrados',f'Resultados de {(n-1)*10+1} - {min(n*10,195)} dos 195 encontrados',p['html'])
        p['aba']={'id':f'PAGINA_FICTICIA_{n}'}
        return p

    def test_195_resultados_atravessa_janela_e_retorna_ao_candidato(self):
        paginas={n:self.pagina_grande(n,alvo=8) for n in range(1,21)}
        navegar=Mock(side_effect=lambda _,n:paginas[n])
        with patch('builtins.print'):
            leitura,c=procurar_candidato(paginas[1],'Pessoa Fictícia',navegar=navegar,selecionar=Mock(side_effect=AssertionError))
        visitadas=[x.args[1] for x in navegar.call_args_list]
        self.assertEqual(visitadas[:19],list(range(2,21)))
        self.assertEqual(visitadas[19:],[12,1,8])
        self.assertEqual(leitura['aba'],paginas[8]['aba'])


if __name__=='__main__':unittest.main()
