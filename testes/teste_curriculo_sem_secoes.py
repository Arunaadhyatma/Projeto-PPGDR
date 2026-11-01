import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from coleta import curriculo_lote as leitura
from coleta import busca_assistida as busca
from coleta import coleta_lote_assistida as lote
from coleta.verificacao_candidatos import conferir_verificacao
from coleta.populacao import validar_populacao, ForaDaPopulacaoError
from testes import teste_selecao_por_curriculo as fixtures


def html_vazio(nome='Pessoa Exemplo 2', identificador='0000000000000002'):
    return f'''<html><head><title>Currículo do Sistema de Currículos Lattes ({nome})</title></head><body>
    <div class="infpessoa"><h2 class="nome">{nome}</h2>
    <ul class="informacoes-autor"><li>ID Lattes: {identificador}</li>
    <li>Última atualização do currículo em 01/01/2025</li></ul></div>
    <div class="title-wrapper"><a name="Identificacao"><h1>Identificação</h1></a>
    <div class="data-cell"><div>Nome</div><div>{nome}</div></div></div></body></html>'''


ABA={'id':'NOVA', 'type':'page', 'url':'https://buscatextual.cnpq.br/buscatextual/visualizacv.do?id=FICTICIO'}


class TestCurriculoSemSecoes(unittest.TestCase):
    def test_identificacao_completa_sem_formacao_nao_e_timeout_nem_mestrado(self):
        html=html_vazio()
        d=leitura.extrair_curriculo_confirmado(ABA,{'nome':'Pessoa Exemplo 2'},html=html)
        self.assertEqual(d['id_lattes'],'0000000000000002')
        self.assertEqual(d['formacao'],[])
        self.assertEqual(d['atuacao_profissional'],[])
        self.assertEqual(d['html_validacao'],html)
        with self.assertRaises(ForaDaPopulacaoError):validar_populacao(d)

    def test_documento_completo_sem_secoes_e_extraido_na_primeira_leitura(self):
        doc={'estado':'complete','url':ABA['url'],'html':html_vazio()}
        with patch.object(leitura,'localizar_nova_aba_curriculo',return_value=ABA), \
             patch.object(leitura,'ler_html_aba',return_value=doc) as ler, \
             patch.object(leitura.time,'sleep') as esperar,patch('builtins.print'):
            _,d=leitura.aguardar_curriculo_confirmado(set(),{'nome':'Pessoa Exemplo 2'})
        self.assertEqual(d['formacao'],[])
        ler.assert_called_once();esperar.assert_not_called()

    def test_nome_id_ou_bloco_de_identificacao_invalidos_nao_viram_curriculo_vazio(self):
        casos=[html_vazio(nome='Outra Pessoa'),
               html_vazio().replace('ID Lattes: 0000000000000002','Identificador ausente'),
               html_vazio().replace('name="Identificacao"','name="OutroBloco"'),
               '<h2 class="nome">Pessoa Exemplo 2</h2><p>ID Lattes: 0000000000000002</p>',
               '<html><body>Confirme que você é humano. CAPTCHA.</body></html>']
        for html in casos:
            with self.subTest(html=html),self.assertRaises(RuntimeError):
                leitura.extrair_curriculo_confirmado(ABA,{'nome':'Pessoa Exemplo 2'},html=html)

    def test_pagina_de_resumo_nao_e_aceita_como_curriculo_vazio(self):
        with self.assertRaises(leitura.CurriculoNaoCarregadoError):
            leitura.extrair_curriculo_confirmado({**ABA,'url':'https://buscatextual.cnpq.br/buscatextual/preview.do'},
                {'nome':'Pessoa Exemplo 2'},html=html_vazio())

    def test_id_conflitante_e_nome_duplicado_bloqueiam(self):
        for extra in ('<p>ID Lattes: 9999999999999999</p>', '<h2 class="nome">Outra Pessoa</h2>'):
            with self.subTest(extra=extra),self.assertRaises(RuntimeError):
                leitura.extrair_curriculo_confirmado(ABA,{'nome':'Pessoa Exemplo 2'},html=html_vazio().replace('</body>',extra+'</body>'))

    def test_documento_em_loading_nao_e_aceito_pela_identificacao(self):
        doc={'estado':'complete','url':ABA['url'],'html':html_vazio()}
        with patch.object(leitura,'localizar_nova_aba_curriculo',return_value=ABA), \
             patch.object(leitura,'ler_html_aba',side_effect=[{**doc,'estado':'loading'},doc]) as ler, \
             patch.object(leitura.time,'sleep'),patch('builtins.print'):
            _,d=leitura.aguardar_curriculo_confirmado(set(),{'nome':'Pessoa Exemplo 2'})
        self.assertEqual(ler.call_count,2);self.assertEqual(d['formacao'],[])

    def test_timeout_preserva_ultimo_html_como_diagnostico_sem_aprovar(self):
        doc={'estado':'complete','url':ABA['url'],'html':'<html><body>Página parcial</body></html>'}
        with patch.object(leitura,'localizar_nova_aba_curriculo',return_value=ABA), \
             patch.object(leitura,'ler_html_aba',return_value=doc), \
             patch.object(leitura.time,'monotonic',side_effect=[0,0,121]), \
             patch.object(leitura.time,'sleep'),patch('builtins.print'),self.assertRaises(RuntimeError) as capt:
            leitura.aguardar_curriculo_confirmado(set(),{'nome':'Pessoa Exemplo 2'})
        self.assertEqual(capt.exception.diagnostico_interrupcao['html'],doc['html'])
        self.assertNotIn('curriculo_extraido',vars(capt.exception))

    def test_lote_preserva_diagnostico_quando_outras_extracoes_foram_concluidas(self):
        erro=RuntimeError('Falha de leitura');erro.diagnostico_interrupcao={'html':'<html>Parcial</html>','estado_documento':'complete'}
        segunda={**fixtures.FILA,'id_fila':'MES_FICT_002','nome_busca':'Pessoa Exemplo 2'}
        with tempfile.TemporaryDirectory() as tmp,patch.object(lote,'preparar_nova_consulta',return_value={}), \
             patch.object(lote,'executar_busca_assistida',side_effect=[fixtures.curriculo(1),erro]),patch('builtins.print'):
            p=lote.executar_lote([fixtures.FILA,segunda],pasta=Path(tmp))
            c=json.loads(p.read_text(encoding='utf-8'))['conteudo']
        self.assertEqual(len(c['curriculos']),1)
        self.assertEqual(c['contexto_lote']['selecionados'][1]['diagnostico_interrupcao'],erro.diagnostico_interrupcao)


class TestFluxoComHomonimoVazio(unittest.TestCase):
    def test_confere_quatro_resultados_fecha_somente_abas_novas_e_retem_unico_mestrado(self):
        cs=[fixtures.candidato(i) for i in range(1,5)];p=fixtures.pagina(cs)
        dados={cs[0]['nome']:fixtures.curriculo(1)}
        for i in range(2,5):
            dados[cs[i-1]['nome']]=leitura.extrair_curriculo_confirmado(ABA,cs[i-1],
                html=html_vazio(cs[i-1]['nome'],f'{i:016d}'))
        nomes=('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados',
               'inspecionar_previa','abrir_detalhes_candidato','aguardar_detalhes_candidato',
               'aguardar_previa_candidato','capturar_ids_curriculos','acionar_abertura_curriculo',
               'aguardar_curriculo_confirmado','fechar_aba_extraida','fechar_previa')
        mocks={n:Mock() for n in nomes}
        mocks['aguardar_resultados'].return_value=p;mocks['inspecionar_previa'].return_value=False
        mocks['capturar_ids_curriculos'].return_value={'ANTIGA_USUARIO'}
        mocks['aguardar_curriculo_confirmado'].side_effect=lambda ids,c:({'id':'NOVA_'+c['nome'][-1]},dados[c['nome']])
        with patch.multiple(busca,**mocks),patch('builtins.input',side_effect=AssertionError('Sem confirmação manual')),patch('builtins.print'):
            resultado=busca.executar_busca_assistida('Pessoa Exemplo',egresso=fixtures.FILA)
        self.assertEqual(resultado['id_lattes'],'0000000000000001')
        r=resultado['verificacao_selecao']
        self.assertEqual(r['estado'],'unico');self.assertEqual(len(r['candidatos']),4)
        self.assertEqual(sum(z['elegivel'] for z in r['candidatos']),1)
        self.assertEqual(conferir_verificacao(r,id_selecionado=resultado['id_lattes']),[])
        self.assertEqual(mocks['fechar_aba_extraida'].call_count,4)
        self.assertTrue(all(c.args[0]['id']!='ANTIGA_USUARIO' and c.args[1]=={'ANTIGA_USUARIO'}
                            for c in mocks['fechar_aba_extraida'].call_args_list))


if __name__=='__main__':unittest.main()
