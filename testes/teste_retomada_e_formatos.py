from copy import deepcopy
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch

from coleta.curriculo_lote import extrair_curriculo_confirmado
from coleta.populacao import curso_e_desenvolvimento_regional,validar_populacao
from coleta.reprocessar_pacote import _completar_diagnostico
from coleta.procurar_candidato import procurar_candidato
from coleta.verificacao_candidatos import registrar_candidato,conferir_verificacao
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.conferencia import conferir_conteudo
from coleta import coleta_lote_assistida as lote
from testes import teste_selecao_por_curriculo as f
from testes.teste_bolsas_homonimos_recuperacao import html_com_bolsa


class TestFormatos2014(unittest.TestCase):
    def test_conceito_capes_tolera_apenas_sufixo_sem_alterar_curso(self):
        for curso in ('Desenvolvimento Regional (Conceito CAPES 5)',
                      'Desenvolvimento Regional - Conceito Capes 5'):
            self.assertTrue(curso_e_desenvolvimento_regional(curso))
            c=f.curriculo(1);c['formacao'][0]['curso']=curso;antes=deepcopy(c)
            validar_populacao(c);self.assertEqual(c,antes)
        for curso in ('Desenvolvimento Regional e Meio Ambiente (Conceito CAPES 5)',
                      'Administração (Conceito CAPES 5)','Desenvolvimento Regional (Conceito CAPES 8)',
                      'Desenvolvimento Regional (Conceito CAPES 5) Outro Curso'):
            self.assertFalse(curso_e_desenvolvimento_regional(curso))

    def test_bolsista_iniciacao_sem_nivel_nao_e_segundo_nome(self):
        html=html_com_bolsa(bolsa='Iniciação Científica').replace(' - Nível A','')
        d=extrair_curriculo_confirmado({'type':'page','url':'https://lattes.cnpq.br/0000000000000004'},f.candidato(4),html=html)
        self.assertEqual(d['id_lattes'],'0000000000000004')

    def test_marcador_sem_nivel_nao_dispensa_identidade_ou_permite_texto_extra(self):
        html=html_com_bolsa(bolsa='Iniciação Científica').replace(' - Nível A','')
        for candidato,texto in ((f.candidato(1),html),(f.candidato(4),html.replace('do CNPq','do CNPq Outra Pessoa'))):
            with self.assertRaises(RuntimeError):
                extrair_curriculo_confirmado({'type':'page','url':'https://lattes.cnpq.br/0000000000000004'},candidato,html=texto)

    def test_diagnostico_recuperado_no_meio_da_busca_nao_confirma_unicidade(self):
        r={'versao':1,'consulta':'Pessoa Exemplo','total_resultados':8,'nivel_formacao':'Mestrado',
           'busca_completa':False,'estado':'incompleto','candidatos':[
               registrar_candidato(f.candidato(i),1,f.curriculo(i,elegivel=i==1)) for i in (1,2,3)]}
        s={'diagnostico_interrupcao':{'candidato':f.candidato(4),'pagina':2,'estado_documento':'complete',
              'html':html_com_bolsa(bolsa='Iniciação Científica').replace(' - Nível A','')}}
        antes=deepcopy(r);novo=_completar_diagnostico(s,r)
        self.assertEqual(len(novo['candidatos']),4)
        self.assertFalse(novo['busca_completa']);self.assertEqual(novo['estado'],'incompleto')
        self.assertEqual(r,antes)


class TestCacheInspecoes(unittest.TestCase):
    def setUp(self):
        self.ps={1:f.pagina([f.candidato(1),f.candidato(2)],1,4,2),
                 2:f.pagina([f.candidato(3),f.candidato(4)],2,4,2)}
        self.r={'versao':1,'consulta':'Pessoa Exemplo','total_resultados':4,'nivel_formacao':'Mestrado',
                'busca_completa':False,'estado':'incompleto','candidatos':[
                    registrar_candidato(f.candidato(i),1,f.curriculo(i,elegivel=i==1)) for i in (1,2)]}

    def procurar(self,conferir,r=None):
        with patch('builtins.print'):
            return procurar_candidato(self.ps[1],'Pessoa Exemplo',navegar=lambda _,n:self.ps[n],
                selecionar=Mock(side_effect=AssertionError('Sem escolha')),egresso=f.FILA,
                conferir_previa=Mock(return_value=False),conferir_curriculo=conferir,
                verificacao_anterior=self.r if r is None else r)

    def test_reutiliza_so_inspecoes_que_correspondem_aos_resultados_atuais(self):
        antes=deepcopy(self.r)
        conferir=Mock(side_effect=lambda _,c:f.curriculo(int(c['nome'][-1]),elegivel=False))
        leitura,c=self.procurar(conferir)
        self.assertEqual(conferir.call_count,2)
        self.assertEqual(c,f.candidato(1));self.assertEqual(self.r,antes)
        novo=leitura['_curriculo_verificado']['verificacao_selecao']
        self.assertTrue(novo['busca_completa']);self.assertEqual(len(novo['candidatos']),4)
        self.assertEqual(conferir_verificacao(novo),[])

    def test_resultado_alterado_e_lido_novamente(self):
        self.ps[1]['resultados'][0]['descricao']='Descrição atualizada na consulta'
        conferir=Mock(side_effect=lambda _,c:f.curriculo(int(c['nome'][-1]),elegivel=c['nome'].endswith('1')))
        self.procurar(conferir)
        self.assertEqual(conferir.call_count,3)

    def test_total_alterado_invalida_reaproveitamento(self):
        self.r['total_resultados']=3
        conferir=Mock(side_effect=lambda _,c:f.curriculo(int(c['nome'][-1]),elegivel=c['nome'].endswith('1')))
        self.procurar(conferir)
        self.assertEqual(conferir.call_count,4)

    def test_identidade_adulterada_no_cache_bloqueia(self):
        self.r['candidatos'][0]['dados']['id_lattes']='9999999999999999'
        conferir=Mock(side_effect=AssertionError)
        with self.assertRaises(ValueError):self.procurar(conferir)
        conferir.assert_not_called()

    def test_falha_restante_preserva_cache_sem_promover_candidato(self):
        with self.assertRaises(RuntimeError) as capt:
            self.procurar(Mock(side_effect=RuntimeError('Falha fictícia')))
        r=capt.exception.verificacao_selecao
        self.assertFalse(r['busca_completa'])
        self.assertGreaterEqual(len(r['candidatos']),1)
        self.assertEqual(r['estado'],'incompleto')


class TestRetomarLote(unittest.TestCase):
    def test_lote_preserva_extraido_e_pesquisa_apenas_pendente(self):
        cs=[f.curriculo(1),f.curriculo(2)]
        fila=[{**f.FILA,'id_fila':f'FICT_{i}','nome_busca':f'Pessoa Exemplo {i}'} for i in (1,2)]
        cs[0]['origem_fila']={k:fila[0][k] for k in ('id_fila','nivel_formacao','ano_defesa_informado')}
        ctx={'selecionados':[{**fila[0],'estado':'extraido','referencia':'curriculo_001'},
                             {**fila[1],'estado':'pendente'}],
             'total_planejado':2,'total_extraido':1,'completo':False,'motivo_interrupcao':'Falha fictícia'}
        with tempfile.TemporaryDirectory() as tmp:
            p=preparar_pacote_validacao([cs[0]],pasta=Path(tmp),contexto_lote=ctx)
            with patch.object(lote,'_coletar_com_repeticao',return_value=cs[1]) as buscar,patch('builtins.print'):
                novo=lote.executar_lote(fila,pasta=Path(tmp),pacote_anterior=p)
            buscar.assert_called_once()
            self.assertEqual(buscar.call_args.args[0]['id_fila'],'FICT_2')
            c=json.loads(novo.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(len(c['curriculos']),2);self.assertEqual(conferir_conteudo(c),[])
            self.assertEqual(c['curriculos'][0]['html'],cs[0]['html_validacao'])

    def test_pacote_adulterado_nao_inicia_busca(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'invalido.json';p.write_text('{"conteudo": {}, "hash_conteudo":"invalido"}',encoding='utf-8')
            with patch.object(lote,'_coletar_com_repeticao') as buscar,self.assertRaises(ValueError):
                lote.executar_lote([f.FILA],pasta=Path(tmp),pacote_anterior=p)
            buscar.assert_not_called()
