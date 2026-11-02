from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from coleta import busca_assistida as fluxo
from coleta import coleta_lote_assistida as lotes
from coleta.busca_lattes import ResultadosMudaramError
from coleta.procurar_candidato import procurar_candidato
from coleta.verificacao_candidatos import (SelecaoPendenteError, registrar_candidato,
    concluir_relatorio, conferir_verificacao)
from coleta.navegador_lattes import processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.conferencia import conferir_conteudo
from coleta.rascunho_lote import localizar_rascunho, atualizar_rascunho
from parsers.mencoes_mestrado import extrair_mencoes_mestrado, prioridade_formacao
from coleta.populacao import INSTITUICOES, validar_populacao, ForaDaPopulacaoError


FILA = {'id_fila':'MES_FICT_001', 'nome_busca':'Pessoa Exemplo',
        'nivel_formacao':'Mestrado', 'ano_defesa_informado':2009, 'status_coleta':'pendente'}


def candidato(i, nome=None, descricao=''):
    return {'nome': nome or f'Pessoa Exemplo {i}', 'descricao':descricao,
            'acao_detalhe':f"javascript:abreDetalhe('FICT{i}','Pessoa',1,)"}


def curriculo(i, *, nome=None, elegivel=True):
    nome=nome or f'Pessoa Exemplo {i}'
    curso='Desenvolvimento Regional' if elegivel else 'Administração'
    html=f'''<h2 class="nome">{nome}</h2><p>ID Lattes: {i:016d}</p>
    <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
    <div class="layout-cell-3">2000 - 2003</div>
    <div class="layout-cell-9"><div class="layout-cell-pad-5">Mestrado em {curso}.<br>
    Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>
    Título: Pesquisa, Ano de Obtenção: 2005.</div></div></div>'''
    return {'id_lattes':f'{i:016d}', **processar_html_curriculo(html, html), 'html_validacao':html}


def pagina(candidatos, n=1, total=None, quantidade=None):
    total=total if total is not None else len(candidatos)
    quantidade=quantidade or len(candidatos)
    links=''
    if total>quantidade:
        links='<div class="paginacao">'+''.join(
            f'<a data-role="paginacao" onclick="submeterPaginacao({(k-1)*quantidade}, {quantidade})">{k}</a>'
            for k in range(1,(total+quantidade-1)//quantidade+1))+'</div>'
    return {'aba':{'id':'BUSCA'},'resultados':candidatos,'html':
        '<input name="parametrosBusca" value="Pessoa Exemplo"><input name="intCPaginaAtual" value="1">'
        f'<div class="tit_form">Resultados de {(n-1)*quantidade+1} - {min(n*quantidade,total)} dos {total} encontrados para: Pessoa Exemplo</div>'
        +links+'<div class="resultado"><ol>'+'<li>Fictício</li>'*len(candidatos)+'</ol></div>'}


def relatorio(registros):
    r={'versao':1, 'consulta':'Pessoa Exemplo', 'total_resultados':len(registros),
       'busca_completa':False,'estado':'incompleto','candidatos':registros}
    concluir_relatorio(r)
    return r


class TestSelecaoPorCurriculo(unittest.TestCase):
    def procurar(self, p, conferir, navegar=None):
        with patch('builtins.input', side_effect=AssertionError('Não deve pedir confirmação')), patch('builtins.print'):
            return procurar_candidato(p, 'Pessoa Exemplo', navegar=navegar or Mock(side_effect=AssertionError),
                selecionar=Mock(side_effect=AssertionError('Não deve escolher candidato manualmente')),
                egresso=FILA, conferir_previa=Mock(return_value=False), conferir_curriculo=conferir)

    def test_variante_elegivel_sem_termos_no_resumo_e_nome_exato_incompativel(self):
        cs=[candidato(1, 'Pessoa Exemplo'), candidato(2, 'Pessoa Outra Exemplo')]
        dados={c['nome']:curriculo(i, nome=c['nome'], elegivel=i==2) for i,c in enumerate(cs,1)}
        conferir=Mock(side_effect=lambda _,c:deepcopy(dados[c['nome']]))
        leitura, escolhido=self.procurar(pagina(cs),conferir)
        self.assertEqual(conferir.call_count,2)
        self.assertEqual(escolhido,cs[1])
        self.assertEqual(leitura['_curriculo_verificado']['id_lattes'],'0000000000000002')
        r=leitura['_curriculo_verificado']['verificacao_selecao']
        self.assertEqual(conferir_verificacao(r,id_selecionado='0000000000000002'),[])
        self.assertEqual([z['elegivel'] for z in r['candidatos']],[False,True])

    def test_pagina_que_ainda_se_completava_e_relida_antes_de_abrir_o_curriculo(self):
        cs=[candidato(1),candidato(2)]
        dados={c['nome']:curriculo(i, nome=c['nome'], elegivel=i==2) for i,c in enumerate(cs,1)}
        completa=deepcopy(cs); completa[0]['descricao']='Descrição fictícia completada'
        p=pagina(cs)
        recebidos=[]
        def conferir(_, c):
            recebidos.append(deepcopy(c))
            if c['nome']==cs[0]['nome'] and len(recebidos)==1:
                raise ResultadosMudaramError('Os resultados mudaram. Leia e confirme novamente.')
            return deepcopy(dados[c['nome']])
        releitura={'aba':{'id':'BUSCA'},'html':p['html'],'resultados':completa}
        with patch('coleta.procurar_candidato.ler_resultados_busca',return_value=releitura), \
             patch('coleta.procurar_candidato.time.sleep'):
            leitura,escolhido=self.procurar(p,Mock(side_effect=conferir))
        self.assertEqual(escolhido,cs[1])
        primeiro=[c for c in recebidos if c['nome']==cs[0]['nome']]
        self.assertEqual([c['descricao'] for c in primeiro],['','Descrição fictícia completada'])

    def test_releitura_tem_limite_e_nao_segue_adiante_sem_conferir(self):
        cs=[candidato(1),candidato(2)]
        p=pagina(cs)
        conferir=Mock(side_effect=ResultadosMudaramError('Os resultados mudaram. Leia e confirme novamente.'))
        releitura={'aba':{'id':'BUSCA'},'html':p['html'],'resultados':deepcopy(cs)}
        with patch('coleta.procurar_candidato.ler_resultados_busca',return_value=releitura), \
             patch('coleta.procurar_candidato.time.sleep'):
            with self.assertRaises(ResultadosMudaramError):
                self.procurar(p,conferir)
        self.assertEqual(conferir.call_count,3)

    def test_releitura_que_perde_o_candidato_interrompe(self):
        from coleta.estado_pagina import EstadoColetaError
        cs=[candidato(1),candidato(2)]
        p=pagina(cs)
        conferir=Mock(side_effect=ResultadosMudaramError('Os resultados mudaram. Leia e confirme novamente.'))
        outra=pagina([candidato(8),candidato(9)])
        releitura={'aba':{'id':'BUSCA'},'html':outra['html'],'resultados':outra['resultados']}
        with patch('coleta.procurar_candidato.ler_resultados_busca',return_value=releitura), \
             patch('coleta.procurar_candidato.time.sleep'):
            with self.assertRaises(EstadoColetaError):
                self.procurar(p,conferir)
        self.assertEqual(conferir.call_count,1)

    def test_mencao_positiva_nao_oculta_outro_mestrado_omitido_no_resumo(self):
        cs=[candidato(1,descricao='Mestrado em Desenvolvimento Regional pela FURB, Brasil(2003)'),candidato(2)]
        dados={c['nome']:curriculo(i) for i,c in enumerate(cs,1)}
        with self.assertRaises(SelecaoPendenteError) as capt:
            self.procurar(pagina(cs),lambda _,c:dados[c['nome']])
        self.assertEqual(capt.exception.verificacao_selecao['estado'],'ambiguo')
        self.assertEqual(len(capt.exception.verificacao_selecao['candidatos']),2)

    def test_sem_formacao_preserva_todos_os_html_e_nao_confirma_por_doutorado(self):
        cs=[candidato(1,descricao='Doutorado em Desenvolvimento Regional na FURB'),candidato(2)]
        with self.assertRaises(SelecaoPendenteError) as capt:
            self.procurar(pagina(cs),lambda _,c:curriculo(int(c['nome'][-1]),elegivel=False))
        r=capt.exception.verificacao_selecao
        self.assertEqual(r['estado'],'sem_formacao')
        self.assertTrue(all(z['html'] for z in r['candidatos']))
        self.assertEqual(conferir_verificacao(r),[])

    def test_percorre_todas_paginas_antes_da_associacao(self):
        ps={1:pagina([candidato(1),candidato(2)],1,4,2),2:pagina([candidato(3),candidato(4)],2,4,2)}
        navegar=Mock(side_effect=lambda _,n:ps[n])
        conferir=Mock(side_effect=lambda l,c:curriculo(int(c['nome'][-1]),elegivel=c['nome'].endswith('4')))
        l,c=self.procurar(ps[1],conferir,navegar)
        self.assertEqual(conferir.call_count,4)
        self.assertEqual(c,ps[2]['resultados'][1])
        self.assertEqual(l['_curriculo_verificado']['verificacao_selecao']['total_resultados'],4)

    def test_falha_de_abertura_nao_equivale_a_formacao_ausente(self):
        cs=[candidato(1),candidato(2)]
        conferir=Mock(side_effect=[curriculo(1),RuntimeError('Página não ficou pronta')])
        with self.assertRaises(RuntimeError) as capt:
            self.procurar(pagina(cs),conferir)
        r=capt.exception.verificacao_selecao
        self.assertFalse(r['busca_completa'])
        self.assertEqual(r['estado'],'incompleto')
        self.assertEqual(len(r['candidatos']),1)

    def test_dados_adulterados_da_selecao_impedem_aprovacao(self):
        r=relatorio([registrar_candidato(candidato(1),1,curriculo(1))])
        r['candidatos'][0]['dados']['formacao'][0]['curso']='Curso adulterado'
        self.assertTrue(conferir_verificacao(r,id_selecionado='0000000000000001'))

    def test_relatorio_nao_pode_ser_associado_a_outra_fila_ou_outro_id(self):
        r=relatorio([registrar_candidato(candidato(1),1,curriculo(1))])
        self.assertTrue(conferir_verificacao(r,consulta='Outra Consulta'))
        self.assertTrue(conferir_verificacao(r,id_selecionado='0000000000000002'))

    def test_fechamento_incerto_preserva_curriculo_sem_aprovar_consulta(self):
        erro=RuntimeError('Fechamento não confirmado')
        erro.curriculo_extraido=curriculo(1)
        with self.assertRaises(RuntimeError) as capt:
            self.procurar(pagina([candidato(1)]),Mock(side_effect=erro))
        r=capt.exception.verificacao_selecao
        self.assertEqual(r['estado'],'incompleto')
        self.assertEqual(len(r['candidatos']),1)
        self.assertTrue(conferir_verificacao(r,id_selecionado='0000000000000001'))

    def test_interrupcao_preserva_curriculos_ja_inspecionados(self):
        with self.assertRaises(KeyboardInterrupt) as capt:
            self.procurar(pagina([candidato(1),candidato(2)]),Mock(side_effect=[curriculo(1),KeyboardInterrupt()]))
        self.assertEqual(len(capt.exception.verificacao_selecao['candidatos']),1)
        self.assertFalse(capt.exception.verificacao_selecao['busca_completa'])

    def test_dois_resultados_com_mesmo_id_nao_comprovam_unicidade(self):
        cs=[candidato(1),candidato(2)]
        with self.assertRaises(ValueError):self.procurar(pagina(cs),lambda _,c:curriculo(1))


class TestTermosFormacao(unittest.TestCase):
    def test_fila_doutorado_exige_so_o_doutorado_correspondente(self):
        # Decisão de 02/11/2026: o doutorado não exige mestrado em DR na FURB.
        dados=curriculo(1)
        self.assertFalse(registrar_candidato(candidato(1),1,dados,nivel='Doutorado')['elegivel'])
        doutorado={**dados['formacao'][0],'tipo_formacao':'Doutorado'}
        dados['formacao'].append(doutorado)
        self.assertTrue(registrar_candidato(candidato(1),1,dados,nivel='Doutorado')['elegivel'])
        dados['formacao']=dados['formacao'][1:]
        registro=registrar_candidato(candidato(1),1,dados,nivel='Doutorado')
        self.assertTrue(registro['elegivel'])
        self.assertEqual(registro['motivo'],'Doutorado concluído em Desenvolvimento Regional na FURB confirmado no currículo.')
        self.assertFalse(registrar_candidato(candidato(1),1,curriculo(1))['motivo'].startswith('Doutorado'))

    def test_variacoes_explicitas_de_mestrado(self):
        for texto in ('Mestre em Desenvolvimento Regional - FURB.',
                      'Mestrado em Desenvolvimento Regional (FURB).',
                      'Mestre pelo Programa de Pós-Graduação em Desenvolvimento Regional da Universidade Regional de Blumenau.',
                      'Mestra em Desenvolvimento Regional na Fundação Universidade Regional de Blumenau.',
                      'Mestrado em Desenvolvimento Regional; FURB.'):
            with self.subTest(texto=texto):self.assertTrue(extrair_mencoes_mestrado(texto,INSTITUICOES))

    def test_pos_graduado_e_termos_soltos_sao_pistas_sem_comprovar_mestrado(self):
        for texto in ('Pós graduado em Desenvolvimento Regional na FURB.',
                      'Pós-graduada em Desenvolvimento Regional pela Universidade Regional de Blumenau.',
                      'Pesquisa em Desenvolvimento Regional. Atua na FURB.'):
            with self.subTest(texto=texto):
                self.assertGreater(prioridade_formacao(texto),0)
                self.assertFalse(extrair_mencoes_mestrado(texto,INSTITUICOES))

    def test_pos_graduacao_generica_nao_preenche_curso_omitido(self):
        dados=curriculo(1)
        dados['formacao'][0]['curso']=None
        dados['resumo_curriculo']='Pós-graduada em Desenvolvimento Regional na FURB.'
        with self.assertRaises(ForaDaPopulacaoError):validar_populacao(dados)

    def test_nao_mistura_curso_instituicao_docencia_ou_negacao(self):
        for texto in ('Mestre em Desenvolvimento Regional da Universidade Fictícia. Atua na FURB.',
                      'Professor do Mestrado em Desenvolvimento Regional na FURB.',
                      'Não possui mestrado em Desenvolvimento Regional - FURB.',
                      'Mestre em Administração na FURB. Desenvolvimento Regional.',
                      'Mestre em Desenvolvimento Regional e Meio Ambiente na FURB.'):
            with self.subTest(texto=texto):self.assertFalse(extrair_mencoes_mestrado(texto,INSTITUICOES))


class TestFluxoAutomatico(unittest.TestCase):
    def test_nenhum_compativel_nao_impede_coleta_da_pessoa_seguinte(self):
        r=relatorio([registrar_candidato(candidato(1),1,curriculo(1,elegivel=False))])
        segunda={**FILA,'id_fila':'MES_FICT_002','nome_busca':'Pessoa Exemplo 2'}
        dados=curriculo(2)
        with tempfile.TemporaryDirectory() as temp,patch.object(lotes,'preparar_nova_consulta',return_value={}), \
             patch.object(lotes,'executar_busca_assistida',side_effect=[SelecaoPendenteError(r),dados]) as executar, \
             patch('builtins.input',side_effect=AssertionError),patch('builtins.print'):
            p=lotes.executar_lote([FILA,segunda],pasta=Path(temp))
            c=json.loads(p.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(executar.call_count,2)
            self.assertEqual(len(c['curriculos']),1)
            self.assertEqual(conferir_conteudo(c),[])

    def test_falha_apos_extracao_preserva_relatorio_parcial_no_lote(self):
        r={'versao':1,'consulta':'Pessoa Exemplo','total_resultados':2,
           'busca_completa':False,'estado':'incompleto',
           'candidatos':[registrar_candidato(candidato(1),1,curriculo(1))]}
        erro=RuntimeError('Falha de carregamento');erro.verificacao_selecao=r
        with tempfile.TemporaryDirectory() as temp,patch.object(lotes,'preparar_nova_consulta',return_value={}), \
             patch.object(lotes,'executar_busca_assistida',side_effect=erro),patch('builtins.print'):
            p=lotes.executar_lote([FILA],pasta=Path(temp))
            c=json.loads(p.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(c['contexto_lote']['selecionados'][0]['verificacao_selecao'],r)
            self.assertIsNotNone(localizar_rascunho([FILA],Path(temp)))

    def test_abre_extrai_fecha_sem_confirmacao_e_sem_reabrir_escolhido(self):
        c=candidato(1);p=pagina([c]);dados=curriculo(1)
        nomes=('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados',
               'inspecionar_previa','abrir_detalhes_candidato','aguardar_detalhes_candidato',
               'aguardar_previa_candidato','capturar_ids_curriculos','acionar_abertura_curriculo',
               'aguardar_curriculo_confirmado','fechar_aba_extraida','fechar_previa')
        mocks={n:Mock() for n in nomes}
        mocks['aguardar_resultados'].return_value=p
        mocks['inspecionar_previa'].return_value=False
        mocks['capturar_ids_curriculos'].return_value={'ANTIGA'}
        mocks['aguardar_curriculo_confirmado'].return_value=({'id':'NOVA'},dados)
        with patch.multiple(fluxo,**mocks),patch.object(fluxo,'confirmar_resumo_candidato',side_effect=AssertionError), \
             patch('builtins.input',side_effect=AssertionError),patch('builtins.print'):
            resultado=fluxo.executar_busca_assistida('Pessoa Exemplo',egresso=FILA)
        self.assertTrue(resultado['selecao_automatica']['formacao_confirmada_no_curriculo'])
        self.assertEqual(resultado['formacao'][0]['ano_fim'],2003)
        self.assertEqual(resultado['formacao'][0]['ano_obtencao'],2005)
        self.assertEqual(resultado['selecao_automatica']['ano_fila_informado'],2009)
        mocks['acionar_abertura_curriculo'].assert_called_once()
        mocks['fechar_aba_extraida'].assert_called_once_with({'id':'NOVA'},{'ANTIGA'},dados)
        mocks['fechar_previa'].assert_called_once_with(p,c)

    def test_lote_pula_ambiguidade_sem_perguntar_e_preserva_pacote_diagnostico(self):
        r=relatorio([registrar_candidato(candidato(1),1,curriculo(1)),
                     registrar_candidato(candidato(2),1,curriculo(2))])
        with tempfile.TemporaryDirectory() as temp,patch.object(lotes,'preparar_nova_consulta',return_value={}), \
             patch.object(lotes,'executar_busca_assistida',side_effect=SelecaoPendenteError(r)), \
             patch('builtins.input',side_effect=AssertionError),patch('builtins.print'):
            caminho=lotes.executar_lote([FILA],pasta=Path(temp))
            x=json.loads(caminho.read_text(encoding='utf-8'))
            self.assertEqual(x['conteudo']['curriculos'],[])
            self.assertEqual(x['conteudo']['contexto_lote']['selecionados'][0]['estado'],'selecao_pendente')
            self.assertEqual(x['conteudo']['contexto_lote']['selecionados'][0]['verificacao_selecao'],r)
            self.assertIsNotNone(localizar_rascunho([FILA],Path(temp)))
            novo=reprocessar_pacote(caminho)
            self.assertEqual(json.loads(novo.read_text(encoding='utf-8'))['conteudo']['curriculos'],[])

    def test_reprocessamento_promove_apenas_correspondencia_unica_recuperada(self):
        c=candidato(1)
        r=relatorio([registrar_candidato(c,1,curriculo(1,elegivel=False))])
        r['candidatos'][0]['html']=curriculo(1)['html_validacao']
        ctx={'selecionados':[{**FILA,'estado':'selecao_pendente','verificacao_selecao':r}],
             'total_planejado':1,'total_extraido':0,'completo':False,'motivo_interrupcao':None}
        with tempfile.TemporaryDirectory() as temp:
            p=gerar_pacote_validacao([],['Pendente.'],pasta=Path(temp),contexto_lote=ctx)
            antes=p.read_bytes()
            novo=reprocessar_pacote(p)
            dados=json.loads(novo.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(len(dados['curriculos']),1)
            self.assertEqual(conferir_conteudo(dados),[])
            self.assertEqual(p.read_bytes(),antes)

    def test_pacote_coletado_confere_relatorio_e_reprocessa_sem_perder_evidencia(self):
        dados=curriculo(1)
        dados['origem_fila']={k:FILA[k] for k in ('id_fila','nivel_formacao','ano_defesa_informado')}
        dados['verificacao_selecao']=relatorio([registrar_candidato(candidato(1),1,dados)])
        ctx={'selecionados':[{**FILA,'estado':'extraido','referencia':'curriculo_001'}],
             'total_planejado':1,'total_extraido':1,'completo':True,'motivo_interrupcao':None}
        with tempfile.TemporaryDirectory() as temp:
            p=preparar_pacote_validacao([dados],pasta=Path(temp),contexto_lote=ctx)
            novo=reprocessar_pacote(p)
            x=json.loads(novo.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(conferir_conteudo(x),[])
            self.assertEqual(x['curriculos'][0]['dados']['verificacao_selecao'],dados['verificacao_selecao'])


if __name__=='__main__':unittest.main()
