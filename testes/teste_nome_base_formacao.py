import unittest
from unittest.mock import Mock, patch

from coleta.procurar_candidato import procurar_candidato
from coleta import busca_assistida as fluxo
from testes.populacao_ficticia import formacao_elegivel

MESTRADO = 'Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau, Brasil(2007)'
OUTRO = 'Doutorado em Design pela Universidade Fictícia, Brasil(2010)'


def pagina(candidatos):
    resultados = [{'nome':nome, 'descricao':descricao,
                   'acao_detalhe':f"javascript:abreDetalhe('FICT_{i}','Pessoa',1,)"}
                  for i, (nome, descricao) in enumerate(candidatos)]
    return {'aba':{'id':'FICTICIA'}, 'resultados':resultados,
            'html':('<input name="parametrosBusca" value="Pessoa Exemplo Silva">'
                     '<input name="intCPaginaAtual" value="1">'
                     f'<div class="tit_form">Resultados de 1 - {len(resultados)} dos {len(resultados)} encontrados para: Pessoa Exemplo Silva</div>'
                     '<div class="resultado"><ol>'+'<li>Fictício</li>'*len(resultados)+'</ol></div>')}


class TestNomeBaseFormacao(unittest.TestCase):
    def procurar(self, leitura, previa=None, selecionar=None):
        with patch('builtins.print'):
            return procurar_candidato(leitura,'Pessoa Exemplo Silva',
                navegar=Mock(side_effect=AssertionError('Sem navegação nesta fixture')),
                selecionar=selecionar or Mock(side_effect=AssertionError('Sem escolha nesta fixture')),
                egresso={'nivel_formacao':'Mestrado','ano_defesa_informado':2003}, conferir_previa=previa)

    def test_nome_exato_sem_formacao_nao_oculta_variante_compativel(self):
        l = pagina([('Pessoa Exemplo Silva',OUTRO),('Pessoa Outra Exemplo Silva',MESTRADO)])
        previa = Mock(return_value=False)
        atual,c = self.procurar(l,previa)
        self.assertEqual(c,l['resultados'][1])
        self.assertNotIn('selecao_automatica',atual)
        previa.assert_called_once_with(l,l['resultados'][0])

    def test_confere_previa_de_variante_mesmo_havendo_nome_exato(self):
        l = pagina([('Pessoa Exemplo Silva',OUTRO),('Pessoa Outra Exemplo Silva',OUTRO)])
        previa = Mock(side_effect=lambda _,c:c['nome']=='Pessoa Outra Exemplo Silva')
        _,c = self.procurar(l,previa)
        self.assertEqual(c,l['resultados'][1])
        self.assertEqual(previa.call_count,2)

    def test_ausencia_componentes_ou_sobrenome_diferente_nao_descarta_formacao(self):
        for nome in ('Pessoa Silva','Pessoa Exemplo Souza','Pessôa Exemplo-Silva'):
            with self.subTest(nome=nome):
                l = pagina([('Pessoa Exemplo Silva',OUTRO),(nome,MESTRADO)])
                _,c = self.procurar(l,Mock(return_value=False))
                self.assertEqual(c['nome'],nome)

    def test_formacao_tem_prioridade_sobre_semelhanca_do_nome(self):
        l = pagina([('Pessoa Exemplo Silva',OUTRO),('Pessoa Diferente Silva',MESTRADO)])
        _,c = self.procurar(l,Mock(return_value=False))
        self.assertEqual(c,l['resultados'][1])

    def test_multiplas_formacoes_compativeis_sao_ordenadas_sem_associacao_automatica(self):
        l = pagina([('Outro Nome Distante',MESTRADO),('Pessoa Exemplo Silva',MESTRADO),('Pessoa Outra Exemplo Silva',MESTRADO)])
        manual = Mock(side_effect=lambda l,_:l['resultados'][0])
        atual,c = self.procurar(l,selecionar=manual)
        self.assertEqual([x['nome'] for x in manual.call_args.args[0]['resultados']],
                         ['Pessoa Exemplo Silva','Pessoa Outra Exemplo Silva','Outro Nome Distante'])
        self.assertEqual(c,l['resultados'][1])
        self.assertNotIn('selecao_automatica',atual)

    def test_empate_mantem_escolha_manual(self):
        l = pagina([('Pessoa Exemplo Silva',MESTRADO),('Pessoa Exemplo Silva',MESTRADO)])
        manual = Mock(return_value=None)
        atual,c = self.procurar(l,selecionar=manual)
        manual.assert_called_once()
        self.assertIsNone(c)
        self.assertNotIn('selecao_automatica',atual)

    def test_variante_nao_herda_decisao_automatica_anterior(self):
        l = pagina([('Pessoa Outra Exemplo Silva',MESTRADO)])
        l['selecao_automatica'] = {'estado':'automatico','candidato':{'nome':'Pessoa Exemplo Silva'}}
        atual,c = self.procurar(l)
        self.assertNotIn('selecao_automatica',atual)
        self.assertIn('selecao_automatica',l)  # Não altera a leitura recebida.
        self.assertEqual(c,l['resultados'][0])

    def test_formacao_omitida_preserva_todos_os_resultados_para_conferencia(self):
        l = pagina([('Pessoa Exemplo Silva',OUTRO),('Pessoa Outra Silva',OUTRO)])
        manual,previa = Mock(return_value=None),Mock(return_value=False)
        self.procurar(l,previa,manual)
        self.assertEqual(previa.call_count,2)
        self.assertEqual(len(manual.call_args.args[0]['resultados']),2)

    def test_falha_previa_nao_vira_nao_localizado(self):
        l = pagina([('Pessoa Outra Exemplo Silva',OUTRO)])
        with self.assertRaisesRegex(RuntimeError,'falha fictícia'):
            self.procurar(l,Mock(side_effect=RuntimeError('falha fictícia')))

    def test_fluxo_confere_todos_os_curriculos_e_variante_sem_confirmacao_manual(self):
        l = pagina([('Pessoa Exemplo Silva',OUTRO),('Pessoa Outra Exemplo Silva',MESTRADO)])
        nomes = ('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados',
                 'inspecionar_previa','abrir_detalhes_candidato','aguardar_detalhes_candidato',
                 'aguardar_previa_candidato','confirmar_resumo_candidato','capturar_ids_curriculos',
                 'acionar_abertura_curriculo','aguardar_curriculo_confirmado','fechar_aba_extraida','fechar_previa')
        mocks = {nome:Mock() for nome in nomes}
        mocks['aguardar_resultados'].return_value = l
        mocks['inspecionar_previa'].return_value = False
        mocks['confirmar_resumo_candidato'].side_effect = AssertionError('Sem confirmação manual na coleta da fila')
        mocks['capturar_ids_curriculos'].return_value = {'ANTIGA'}
        def extrair(_, candidato):
            elegivel = candidato['nome'] == 'Pessoa Outra Exemplo Silva'
            formacao = formacao_elegivel()
            if not elegivel:
                formacao['curso'] = 'Outro Curso'
            return ({'id':'NOVA'}, {'id_lattes':'1234567890123456' if elegivel else '1234567890123457',
                    'formacao':[formacao], 'html_validacao':'Fictício'})
        mocks['aguardar_curriculo_confirmado'].side_effect = extrair
        with patch.multiple(fluxo,**mocks), patch('builtins.print'):
            c = fluxo.executar_busca_assistida('Pessoa Exemplo Silva',egresso={
                'nome_busca':'Pessoa Exemplo Silva','nivel_formacao':'Mestrado','ano_defesa_informado':2003})
        mocks['confirmar_resumo_candidato'].assert_not_called()
        self.assertEqual(mocks['aguardar_curriculo_confirmado'].call_count,2)
        self.assertEqual({x.args[1]['nome'] for x in mocks['aguardar_curriculo_confirmado'].call_args_list},
                         {x['nome'] for x in l['resultados']})
        self.assertEqual(c['id_lattes'],'1234567890123456')
        self.assertTrue(c['selecao_automatica']['formacao_confirmada_no_curriculo'])
