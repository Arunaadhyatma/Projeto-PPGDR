from copy import deepcopy
from contextlib import ExitStack, redirect_stdout
import csv, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch

from coleta.populacao import validar_populacao, metadados_mestrado, ForaDaPopulacaoError
from coleta.navegador_lattes import processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.verificacao_candidatos import registrar_candidato, concluir_relatorio
from coleta.conferencia import conferir_conteudo
from coleta.validacao import calcular_hash
from coleta import coletar_egressos as fluxo
from coleta import reconciliar_fila as reconciliar
from tratamento import persistencia


def curriculo(i=1, *, andamento=True, data='04/12/2007', obtencao=2007):
    periodo='2005' if andamento else '2005 - 2008'
    curso='Mestrado em andamento em Desenvolvimento Regional.' if andamento else 'Mestrado em Desenvolvimento Regional.'
    obt=f'Ano de Obtenção: {obtencao}.' if obtencao is not None else ''
    atualizacao=f'<p>Última atualização do currículo em {data}</p>' if data else ''
    html=f'''<h2 class="nome">Pessoa Fictícia {i}</h2><p>ID Lattes: {i:016d}</p>{atualizacao}
    <p class="resumo">Mestre em Desenvolvimento Regional pela FURB.</p>
    <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
    <div class="layout-cell-3">{periodo}</div><div class="layout-cell-9"><div class="layout-cell-pad-5">
    {curso}<br>Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>{obt}</div></div></div>'''
    return {'id_lattes':f'{i:016d}',**processar_html_curriculo(html,html),'html_validacao':html}


def origem(i=1):
    return {'id_fila':f'MES_FICT_{i}', 'nivel_formacao':'Mestrado','ano_defesa_informado':2008}


class TestMestradoAndamento(unittest.TestCase):
    def test_situacao_data_periodo_e_obtencao_preservados_sem_mutacao(self):
        c=curriculo();antes=deepcopy(c);e=validar_populacao(c)
        self.assertEqual(e['situacao_lattes'],'Em andamento')
        self.assertFalse(e['conclusao_confirmada_no_lattes'])
        self.assertTrue(e['conclusao_mestrado_nao_atualizada'])
        self.assertEqual(e['ultima_atualizacao_lattes'],'04/12/2007')
        self.assertEqual(c,antes)
        self.assertEqual(c['formacao'][0]['ano_obtencao'],2007)
        self.assertIsNone(c['formacao'][0]['ano_fim'])

    def test_cruzamento_nao_usa_obtencao_ou_inicio_como_termino(self):
        c=curriculo()
        d=validar_formacao_automatica(c,{'nivel_formacao':'Mestrado','ano_conclusao':2008})
        self.assertIsNone(d['ano_utilizado']);self.assertIsNone(d['campo_ano_utilizado'])
        self.assertEqual(d['ano_fila_informado'],2008)
        self.assertIsNone(d['ano_fim_periodo'])
        self.assertFalse(d['conclusao_confirmada_no_lattes'])

    def test_sem_data_na_fonte_nao_inventa_ultima_atualizacao(self):
        c=curriculo(data=None)
        self.assertIsNone(validar_populacao(c)['ultima_atualizacao_lattes'])
        self.assertIsNone(c['ultima_atualizacao_lattes'])

    def test_sem_obtencao_nao_inventa_conclusao(self):
        c=curriculo(obtencao=None)
        validar_populacao(c)
        self.assertIsNone(c['formacao'][0]['ano_obtencao'])
        self.assertEqual(c['formacao'][0]['situacao'],'Em andamento')

    def test_resumo_de_mestre_nao_sobrescreve_situacao_da_formacao(self):
        c=curriculo();validar_populacao(c)
        self.assertEqual(c['formacao'][0]['situacao'],'Em andamento')

    def test_concluido_mantem_classificacao_distinta(self):
        c=curriculo(andamento=False)
        self.assertEqual(metadados_mestrado(c),{'situacao_mestrado_lattes':'Concluída','conclusao_mestrado_nao_atualizada':0})
        self.assertNotIn('situacao_lattes',validar_populacao(c))

    def test_prefere_concluido_quando_ambos_constam_sem_apagar_andamento(self):
        c=curriculo();c['formacao'].append(curriculo(andamento=False)['formacao'][0])
        self.assertEqual(validar_populacao(c)['formacao_numero'],2)
        self.assertEqual(c['formacao'][0]['situacao'],'Em andamento')

    def test_interrompido_instituicao_e_curso_divergentes_continuam_fora(self):
        for campo,valor in (('situacao','Interrompida'),('situacao',None),('curso','Administração'),('instituicao','Universidade Fictícia')):
            c=curriculo();c['formacao'][0][campo]=valor
            with self.subTest(campo=campo),self.assertRaises(ForaDaPopulacaoError):validar_populacao(c)

    def test_pacote_inclui_sinalizacao_data_aviso_e_revisao_pendente(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=preparar_pacote_validacao([curriculo()],pasta=Path(tmp))
            r=json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(r['parecer']['estado'],'pendente')
            self.assertEqual(r['hash_conteudo'],calcular_hash(r['conteudo']))
            self.assertEqual(conferir_conteudo(r['conteudo']),[])
            d=r['conteudo']['curriculos'][0]['dados']
            self.assertTrue(d['evidencia_populacao']['conclusao_mestrado_nao_atualizada'])
            self.assertTrue(any('04/12/2007' in a for a in r['conteudo']['avisos_locais']))

    def test_sinalizacao_adulterada_bloqueia_aprovacao(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=preparar_pacote_validacao([curriculo()],pasta=Path(tmp))
            r=json.loads(p.read_text(encoding='utf-8'))
            r['conteudo']['curriculos'][0]['dados']['evidencia_populacao']['ultima_atualizacao_lattes']='01/01/2026'
            self.assertTrue(conferir_conteudo(r['conteudo']))

    def test_reprocessa_exclusao_antiga_preservando_html_original_e_origem(self):
        c=curriculo();c['origem_fila']=origem()
        s={**origem(),'nome_busca':'Pessoa Fictícia 1','estado':'formacao_nao_confirmada',
           'evidencia_revisao':{'dados':{k:v for k,v in c.items() if k!='html_validacao'},
                                'html':c['html_validacao'],'motivo':'Excluído pela regra anterior de conclusão.'}}
        with tempfile.TemporaryDirectory() as tmp:
            p=gerar_pacote_validacao([],['Regra antiga.'],pasta=Path(tmp),contexto_lote={
                'selecionados':[s],'total_planejado':1,'total_extraido':0,'completo':False})
            antes=p.read_bytes();novo=reprocessar_pacote(p)
            r=json.loads(novo.read_text(encoding='utf-8'))
            self.assertEqual(p.read_bytes(),antes)
            self.assertEqual(r['parecer']['estado'],'pendente')
            self.assertEqual(conferir_conteudo(r['conteudo']),[])
            self.assertEqual(r['conteudo']['curriculos'][0]['html'],c['html_validacao'])
            self.assertEqual(r['conteudo']['curriculos'][0]['dados']['origem_fila'],origem())

    def test_dois_curriculos_compativeis_inclusive_andamento_mantem_ambiguidade(self):
        registros=[registrar_candidato({'nome':f'Pessoa Fictícia {i}','descricao':''},1,curriculo(i,andamento=i==1)) for i in (1,2)]
        r={'total_resultados':2,'candidatos':registros}
        self.assertEqual(len(concluir_relatorio(r)),2)
        self.assertEqual(r['estado'],'ambiguo')

    def test_busca_em_lote_inclui_andamento_sem_pedir_confirmacao_ao_operador(self):
        from coleta import busca_assistida as busca
        from testes.teste_selecao_por_curriculo import pagina, candidato, FILA
        c=curriculo();l=pagina([candidato(1,nome='Pessoa Fictícia 1')])
        with patch.object(busca,'preencher_nome_busca'),patch.object(busca,'definir_filtro_formacao'),patch.object(busca,'conferir_filtro_formacao'),patch.object(busca,'acionar_busca'), \
             patch.object(busca,'aguardar_resultados',return_value=l), \
             patch.object(busca,'inspecionar_previa',return_value=False), \
             patch.object(busca,'conferir_curriculo_candidato',return_value=c), \
             patch.object(busca,'confirmar_resumo_candidato',side_effect=AssertionError('Sem confirmação')), \
             patch('builtins.input',side_effect=AssertionError('Sem escolha')),patch('builtins.print'):
            resultado=busca.executar_busca_assistida('Pessoa Exemplo',egresso=FILA,aba_busca={})
        self.assertEqual(resultado['formacao'][0]['situacao'],'Em andamento')
        self.assertEqual(resultado['ultima_atualizacao_lattes'],'04/12/2007')
        self.assertFalse(resultado['selecao_automatica']['conclusao_confirmada_no_lattes'])
        self.assertTrue(resultado['evidencia_populacao']['conclusao_mestrado_nao_atualizada'])

    def test_reprocessa_relatorio_antigo_sem_buscar_novamente(self):
        c=curriculo();reg=registrar_candidato({'nome':'Pessoa Fictícia 1','descricao':''},1,c)
        reg.update(elegivel=False,motivo='Exclusão pela regra anterior.')
        s={**origem(),'nome_busca':'Pessoa Fictícia 1','estado':'formacao_nao_confirmada',
           'verificacao_selecao':{'versao':1,'consulta':'Pessoa Fictícia 1','nivel_formacao':'Mestrado',
               'total_resultados':1,'busca_completa':True,'estado':'sem_formacao','candidatos':[reg]}}
        with tempfile.TemporaryDirectory() as tmp:
            p=gerar_pacote_validacao([],['Regra antiga.'],pasta=Path(tmp),contexto_lote={
                'selecionados':[s],'total_planejado':1,'total_extraido':0,'completo':False})
            novo=reprocessar_pacote(p)
            r=json.loads(novo.read_text(encoding='utf-8'))
            self.assertEqual(len(r['conteudo']['curriculos']),1)
            self.assertEqual(conferir_conteudo(r['conteudo']),[])


class TestPersistenciaAndamento(unittest.TestCase):
    def test_fluxo_csv_migracao_recoleta_e_data_sem_id_restrito(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as pilha:
            pasta=Path(tmp)
            for nome,valor in vars(persistencia).copy().items():
                if nome.startswith('ARQUIVO_') and isinstance(valor,Path):
                    pilha.enter_context(patch.object(persistencia,nome,pasta/valor.name))
            pilha.enter_context(patch.object(fluxo,'buscar_por_id_lattes',return_value={'id_pesquisa':'EGR_0001'}))
            meta=pasta/'metadados_curriculos.csv'
            meta.write_text('id_pesquisa,ultima_atualizacao_lattes\nEGR_0009,01/02/2006\n',encoding='utf-8-sig')
            preparados=fluxo.preparar_curriculos([curriculo()])
            saida=io.StringIO()
            with redirect_stdout(saida):fluxo.mostrar_resumo(preparados)
            self.assertIn('conclusão do mestrado não atualizada',saida.getvalue())
            fluxo.salvar_curriculos(preparados);fluxo.salvar_curriculos(preparados)
            def ler(p):
                with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
            linhas=ler(meta);atual=next(r for r in linhas if r['id_pesquisa']=='EGR_0001')
            antigo=next(r for r in linhas if r['id_pesquisa']=='EGR_0009')
            self.assertEqual(len(linhas),2)
            self.assertEqual(atual['conclusao_mestrado_nao_atualizada'],'1')
            self.assertEqual(atual['situacao_mestrado_lattes'],'Em andamento')
            self.assertEqual(atual['ultima_atualizacao_lattes'],'04/12/2007')
            self.assertEqual(antigo['ultima_atualizacao_lattes'],'01/02/2006')
            self.assertEqual(antigo['conclusao_mestrado_nao_atualizada'],'')
            formacao=ler(pasta/'formacao.csv')
            self.assertEqual(formacao[0]['situacao'],'Em andamento')
            self.assertEqual(formacao[0]['ano_fim'],'')
            self.assertEqual(formacao[0]['ano_obtencao'],'2007')
            self.assertNotIn('id_lattes',atual);self.assertNotIn('id_lattes',formacao[0])
            fluxo.salvar_curriculos(fluxo.preparar_curriculos([curriculo(andamento=False,data='31/10/2026')]))
            atual=next(r for r in ler(meta) if r['id_pesquisa']=='EGR_0001')
            self.assertEqual(atual['conclusao_mestrado_nao_atualizada'],'0')
            self.assertEqual(atual['situacao_mestrado_lattes'],'Concluída')
            self.assertEqual(atual['ultima_atualizacao_lattes'],'31/10/2026')

    def test_metadados_antigos_sao_lidos_sem_modificar_o_arquivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'metadados_curriculos.csv'
            p.write_text('id_pesquisa,ultima_atualizacao_lattes\nEGR_0001,04/12/2007\n',encoding='utf-8-sig')
            antes=p.read_bytes();r=reconciliar.ler_csv(p,persistencia.CAMPOS_METADADOS)
            self.assertEqual(r[0]['conclusao_mestrado_nao_atualizada'],'')
            self.assertEqual(p.read_bytes(),antes)
