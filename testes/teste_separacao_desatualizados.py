from copy import deepcopy
import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.organizacao_pacotes import organizar_coleta, localizar_componentes, caminhos_pacotes
from coleta.rascunho_lote import atualizar_rascunho, localizar_rascunho, Rascunho, RascunhoError
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.conferencia import conferir_conteudo
from coleta.validacao import calcular_hash, criar_parecer_pendente
from testes.teste_mestrado_andamento_coleta import curriculo


def dados(i, andamento, ano=2008):
    c=curriculo(i,andamento=andamento)
    c['origem_fila']={'id_fila':f'FICT_{i}','nivel_formacao':'Mestrado','ano_defesa_informado':ano}
    return c


def contexto(cs):
    return {'selecionados':[{**c['origem_fila'],'nome_busca':f'Pessoa Fictícia {i}',
        'estado':'extraido','referencia':f'curriculo_{i:03d}'} for i,c in enumerate(cs,1)],
        'total_planejado':len(cs),'total_extraido':len(cs),'completo':True,'motivo_interrupcao':None}


def ler(p):
    return json.loads(p.read_text(encoding='utf-8'))


class TestSeparacaoDesatualizados(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.raiz=Path(self.tmp.name);cwd=Path.cwd();os.chdir(self.raiz);self.addCleanup(os.chdir,cwd)
        self.base=Path('dados/validacao')

    def conferir(self, ps):
        for p in caminhos_pacotes(ps):
            r=ler(p)
            self.assertEqual(r['parecer']['estado'],'pendente')
            self.assertEqual(r['hash_conteudo'],calcular_hash(r['conteudo']))
            self.assertEqual(conferir_conteudo(r['conteudo']),[])

    def test_em_andamento_fica_no_ano_de_egresso_desatualizados(self):
        c=dados(1,True,2008);c['formacao'][0]['ano_obtencao']=2007
        # Usa a evidência sem adulterar um campo extraído; o ano de obtenção já é 2007.
        p=preparar_pacote_validacao([c],contexto_lote=contexto([c]))
        self.assertEqual(p.parent,self.base/'2008/desatualizados')
        self.conferir(p)

    def test_destino_explicito_e_reprocessamento_nao_aninham_desatualizados(self):
        c=dados(1,True)
        p=preparar_pacote_validacao([c],pasta=self.base/'2008',contexto_lote=contexto([c]))
        novo=reprocessar_pacote(p)
        self.assertEqual(novo.parent,p.parent)
        self.assertNotIn('desatualizados/desatualizados',novo.as_posix())
        self.conferir(novo)

    def test_data_antiga_sozinha_nao_classifica_curriculo_como_desatualizado(self):
        c=dados(1,False)
        p=preparar_pacote_validacao([c],contexto_lote=contexto([c]))
        self.assertEqual(p.parent,self.base/'2008')

    def test_sem_ano_da_fila_nao_inventa_coorte_pelo_periodo(self):
        c=curriculo()
        p=preparar_pacote_validacao([c])
        self.assertEqual(p.parent,self.base/'desatualizados')

    def test_lote_misto_separa_html_contextos_e_referencias(self):
        cs=[dados(1,False),dados(2,True)];antes=deepcopy(cs);ctx=contexto(cs)
        ctx['selecionados'].append({'id_fila':'FICT_3','nome_busca':'Pessoa Fictícia 3',
            'nivel_formacao':'Mestrado','ano_defesa_informado':2008,'estado':'pulado_sem_extracao'})
        ctx.update(total_planejado=3,completo=False)
        ps=preparar_pacote_validacao(cs,contexto_lote=ctx)
        self.assertEqual(len(ps),2);self.conferir(ps);self.assertEqual(cs,antes)
        reg=ler(next(p for p in ps if p.parent.name!='desatualizados'))['conteudo']
        des=ler(next(p for p in ps if p.parent.name=='desatualizados'))['conteudo']
        self.assertEqual(len(reg['contexto_lote']['selecionados']),2)
        self.assertEqual(len(des['contexto_lote']['selecionados']),1)
        self.assertEqual(des['curriculos'][0]['referencia'],'curriculo_001')
        self.assertEqual(des['contexto_lote']['selecionados'][0]['referencia'],'curriculo_001')
        self.assertEqual(des['curriculos'][0]['html'],cs[1]['html_validacao'])
        self.assertNotIn(cs[1]['html_validacao'],json.dumps(reg,ensure_ascii=False))

    def test_desatualizados_de_anos_diferentes_ficam_em_seus_anos(self):
        cs=[dados(1,True,2008),dados(2,True,2009)]
        ps=preparar_pacote_validacao(cs,contexto_lote=contexto(cs))
        self.assertEqual({p.parent for p in ps},{self.base/'2008/desatualizados',self.base/'2009/desatualizados'})
        self.conferir(ps)

    def test_referencia_de_erro_e_recalculada_por_pacote(self):
        cs=[dados(1,False),dados(2,True)]
        itens=[{'referencia':f'curriculo_{i:03d}','dados':{k:v for k,v in c.items() if k!='html_validacao'},
                'html':c['html_validacao'],'contagens':{k:len(v) for k,v in c.items() if isinstance(v,list)}} for i,c in enumerate(cs,1)]
        ps=gerar_pacote_validacao(itens,['curriculo_002: erro fictício.'],contexto_lote=contexto(cs))
        for p in ps:
            erros=ler(p)['conteudo']['erros_locais']
            self.assertEqual(erros,['curriculo_001: erro fictício.'] if p.parent.name=='desatualizados' else [])

    def test_id_repetido_entre_grupos_bloqueia_antes_de_gravar(self):
        cs=[dados(1,False),dados(2,True)];cs[1]['id_lattes']=cs[0]['id_lattes']
        with self.assertRaisesRegex(ValueError,'repetido'):preparar_pacote_validacao(cs,contexto_lote=contexto(cs))
        self.assertFalse(list(self.base.rglob('lote_*.json')))

    def test_reprocessamento_de_lote_antigo_misto_preserva_original(self):
        cs=[dados(1,False),dados(2,True)];ctx=contexto(cs)
        # Reconstrói o formato anterior sem passar pelo novo separador.
        itens=[]
        for c in cs:
            p=preparar_pacote_validacao([c],pasta=self.raiz/'fontes')
            itens.append(ler(p)['conteudo']['curriculos'][0])
        for i,item in enumerate(itens,1):item['referencia']=f'curriculo_{i:03d}'
        c={'versao':1,'curriculos':itens,'contexto_lote':ctx,'erros_locais':[]}
        p=self.raiz/'2008/original.json';p.parent.mkdir();p.write_text(json.dumps({
            'conteudo':c,'hash_conteudo':calcular_hash(c),'parecer':criar_parecer_pendente()}),encoding='utf-8')
        antes=p.read_bytes();ps=reprocessar_pacote(p)
        self.assertEqual(len(ps),2);self.assertEqual(p.read_bytes(),antes);self.conferir(ps)

    def test_recoleta_parcial_preserva_pacote_e_html_desatualizado(self):
        cs=[dados(1,False),dados(2,True)];ctx=contexto(cs)
        with patch('builtins.print'):ps=organizar_coleta(cs,self.base,ctx)
        anterior=next(p for p in ps if p.parent.name=='desatualizados');conteudo=ler(anterior)['conteudo']
        componentes=localizar_componentes(ctx['selecionados'],self.base)
        self.assertEqual(len(componentes),2)
        parcial=deepcopy(ctx);parcial['selecionados'][1].pop('referencia');parcial['selecionados'][1]['estado']='nao_concluido'
        with patch('builtins.print'):novos=organizar_coleta([cs[0]],self.base,parcial,rascunhos=componentes)
        self.assertEqual(set(novos),set(ps));self.conferir(novos)
        novo=ler(anterior)['conteudo']
        self.assertEqual(novo['curriculos'][0]['html'],conteudo['curriculos'][0]['html'])
        self.assertEqual(novo['curriculos'][0]['incluido_no_pacote_em'],conteudo['curriculos'][0]['incluido_no_pacote_em'])

    def test_recoleta_com_conclusao_move_rascunho_e_preserva_historico(self):
        cs=[dados(1,True)];ctx=contexto(cs)
        p=preparar_pacote_validacao(cs,contexto_lote=ctx);antes=p.read_bytes()
        r=localizar_rascunho(ctx['selecionados'],self.base)
        with patch('builtins.print'):novo=atualizar_rascunho(r,[dados(1,False)],ctx)
        self.assertEqual(novo.parent,self.base/'2008')
        self.assertFalse(p.exists());self.conferir(novo)
        historico=list((self.base/'2008/historico').rglob(p.name))
        self.assertEqual(len(historico),1);self.assertEqual(historico[0].read_bytes(),antes)
        self.assertEqual(localizar_rascunho(ctx['selecionados'],self.base).caminho,novo)

    def test_revisao_existente_impede_sobrescrever_rascunho(self):
        cs=[dados(1,True)];ctx=contexto(cs)
        p=preparar_pacote_validacao(cs,contexto_lote=ctx);antes=p.read_bytes()
        revisao=p.with_name(p.stem+'_revisao_'+('a'*32)+'.json');revisao.write_text('{}',encoding='utf-8')
        with self.assertRaises(RascunhoError):
            organizar_coleta(cs,self.base,ctx,rascunhos=[Rascunho(p,antes)])
        self.assertEqual(p.read_bytes(),antes)

    def test_falha_na_gravacao_reverte_pacotes_anteriores(self):
        from tratamento import gravacao
        cs=[dados(1,False),dados(2,True)];ctx=contexto(cs)
        with patch('builtins.print'):ps=organizar_coleta(cs,self.base,ctx)
        antes={p:p.read_bytes() for p in ps};original=gravacao.escrever_atomico;reais=[]
        def gravar(p,conteudo):
            if not any(parte.startswith(('.organizacao_','.separacao_')) for parte in Path(p).parts):
                reais.append(p)
                if len(reais)==2:raise OSError('Falha fictícia na segunda gravação')
            return original(p,conteudo)
        componentes=localizar_componentes(ctx['selecionados'],self.base)
        with patch.object(gravacao,'escrever_atomico',side_effect=gravar),self.assertRaises(OSError):
            organizar_coleta(cs,self.base,ctx,rascunhos=componentes)
        self.assertEqual({p:p.read_bytes() for p in ps},antes)

    def test_coletor_separa_lote_misto_sem_pedir_escolha(self):
        from coleta import coleta_lote_assistida as lote
        cs=[dados(1,False),dados(2,True)]
        fila=[{**c['origem_fila'],'nome_busca':f'Pessoa Fictícia {i}','status_coleta':'pendente'} for i,c in enumerate(cs,1)]
        with patch.object(lote,'_coletar_com_repeticao',side_effect=deepcopy(cs)), \
             patch('builtins.input',side_effect=AssertionError('Não pedir escolha')),patch('builtins.print'):
            ps=lote.executar_lote(fila,pasta=self.base)
        self.assertEqual(len(ps),2);self.conferir(ps)
        self.assertEqual({p.parent for p in ps},{self.base/'2008',self.base/'2008/desatualizados'})

    def test_coletor_recoleta_parcial_reutiliza_os_dois_rascunhos(self):
        from coleta import coleta_lote_assistida as lote
        cs=[dados(1,False),dados(2,True)]
        fila=[{**c['origem_fila'],'nome_busca':f'Pessoa Fictícia {i}','status_coleta':'pendente'} for i,c in enumerate(cs,1)]
        with patch.object(lote,'_coletar_com_repeticao',side_effect=deepcopy(cs)),patch('builtins.print'):
            anteriores=lote.executar_lote(fila,pasta=self.base)
        with patch.object(lote,'_coletar_com_repeticao',side_effect=[cs[0],RuntimeError('Falha fictícia')]),patch('builtins.print'):
            novos=lote.executar_lote(fila,pasta=self.base)
        self.assertEqual(set(novos),set(anteriores));self.conferir(novos)
        self.assertEqual(sum(len(ler(p)['conteudo']['curriculos']) for p in novos),2)
