from unittest.mock import Mock,patch
import unittest
from coleta.procurar_candidato import procurar_candidato,_proximidade_nome

def leitura(nomes):
    return {'aba':{'id':'FICTICIA'},'resultados':[{'nome':nome,'descricao':'Doutorado em Área Fictícia pela Universidade Fictícia, Brasil(2010)',
            'acao_detalhe':f"javascript:abreDetalhe('FICTICIO_{n}','Pessoa',1,)"} for n,nome in enumerate(nomes)],
            'html':f'''<input name="parametrosBusca" value="Pessoa Exemplo Silva"><input name="intCPaginaAtual" value="1">
                <div class="tit_form">Resultados de 1 - {len(nomes)} dos {len(nomes)} encontrados para: Pessoa Exemplo Silva</div>
                <div class="resultado"><ol>'''+''.join('<li>Fictício</li>' for _ in nomes)+'</ol></div>'}

class TestVariantesNomeManual(unittest.TestCase):
    def test_nome_completo_com_componentes_intermediarios_nao_e_descartado(self):
        l=leitura(['Pessoa Outra Exemplo Silva','Pessoa Terceira Exemplo Silva','Pessoa Quarta Exemplo Silva'])
        manual=Mock(side_effect=lambda l,n:l['resultados'][2])
        previa=Mock(return_value=False)
        with patch('builtins.print'):
            atual,escolhido=procurar_candidato(l,'Pessoa Exemplo Silva',navegar=Mock(side_effect=AssertionError),selecionar=manual,
                egresso={'nivel_formacao':'Mestrado','ano_defesa_informado':2007},conferir_previa=previa)
        manual.assert_called_once();self.assertEqual(previa.call_count,3)
        self.assertEqual(escolhido['nome'],manual.call_args.args[0]['resultados'][2]['nome']);self.assertNotIn('selecao_automatica',atual)

    def test_variante_unica_so_abre_resumo_com_confirmacao_manual_posterior(self):
        l=leitura(['Pessoa Outra Exemplo Silva'])
        with patch('builtins.print'):
            atual,escolhido=procurar_candidato(l,'Pessoa Exemplo Silva',navegar=Mock(side_effect=AssertionError),
                selecionar=Mock(side_effect=AssertionError),egresso={'nivel_formacao':'Mestrado','ano_defesa_informado':2007})
        self.assertEqual(escolhido,l['resultados'][0]);self.assertNotIn('selecao_automatica',atual)

    def test_proximidade_ordena_sem_exigir_todos_componentes(self):
        self.assertGreater(_proximidade_nome('Pessoa Outra Exemplo Silva','Pessoa Exemplo Silva'),
                           _proximidade_nome('Nome Inteiramente Diferente','Pessoa Exemplo Silva'))
        self.assertGreater(_proximidade_nome('Pessoa Silva','Pessoa Exemplo Silva'),0)

    def test_recusa_manual_nao_faz_associacao(self):
        l=leitura(['Pessoa Outra Exemplo Silva','Pessoa Terceira Exemplo Silva'])
        with patch('builtins.print'):
            atual,escolhido=procurar_candidato(l,'Pessoa Exemplo Silva',navegar=Mock(side_effect=AssertionError),selecionar=Mock(return_value=None))
        self.assertIsNone(escolhido);self.assertNotIn('selecao_automatica',atual)

if __name__=='__main__':unittest.main()
