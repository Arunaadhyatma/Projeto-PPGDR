from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from coleta import rascunho_lote as r, coleta_lote_assistida as fluxo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.navegador_lattes import processar_html_curriculo
from coleta.conferencia import conferir_conteudo
from coleta.validacao import calcular_hash, verificar_liberacao, ValidacaoPendenteError
from testes.populacao_ficticia import HTML_FORMACAO


class TestRascunhoLote(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.pasta=Path(tmp.name)
        self.selecionados=[{'id_fila':f'FICT_{n}','nome_busca':f'Pessoa Fictícia {n}',
            'nivel_formacao':'Mestrado','ano_defesa_informado':2003,'status_coleta':'pendente'} for n in (1,2,3)]

    def curriculo(self,n,versao='anterior'):
        html=(f'<h2 class="nome">Pessoa Fictícia {n}</h2><p>ID Lattes: {n:016d}</p>'
              f'<p class="resumo">Pesquisa fictícia {versao}.</p>'
              '<div class="title-wrapper"><a name="FormacaoAcademicaTitulacao"></a>'
              '<div class="data-cell">'+HTML_FORMACAO+'</div></div>')
        texto=BeautifulSoup(html,'html.parser').get_text(' ',strip=True)
        return {'id_lattes':f'{n:016d}',**processar_html_curriculo(html,texto),'html_validacao':html,
            'origem_fila':{k:self.selecionados[n-1][k] for k in ('id_fila','nivel_formacao','ano_defesa_informado')}}

    def contexto(self,extraidos):
        linhas=[]
        for s in self.selecionados:
            item={**s,'estado':'nao_concluido'}
            if s['id_fila'] in extraidos:
                item.update(estado='extraido',referencia=f"curriculo_{extraidos.index(s['id_fila'])+1:03d}")
            linhas.append(item)
        return {'completo':len(extraidos)==3,'selecionados':linhas,'total_extraido':len(extraidos),
                'total_planejado':3,'motivo_interrupcao':None}

    def inicial(self):
        return preparar_pacote_validacao([self.curriculo(1),self.curriculo(2)],pasta=self.pasta,
                                        contexto_lote=self.contexto(['FICT_1','FICT_2']))

    def test_atualiza_mesmo_arquivo_preserva_demais_html_e_origem(self):
        p=self.inicial();antes=json.loads(p.read_text(encoding='utf-8'))
        rascunho=r.localizar_rascunho(self.selecionados,self.pasta)
        self.assertEqual(r.atualizar_rascunho(rascunho,[self.curriculo(2,'nova')],self.contexto(['FICT_2'])),p)
        depois=json.loads(p.read_text(encoding='utf-8'));c=depois['conteudo']
        self.assertEqual(len(list(self.pasta.glob('lote_*.json'))),1)
        self.assertEqual(c['lote_id'],antes['conteudo']['lote_id'])
        self.assertEqual(c['criado_em'],antes['conteudo']['criado_em'])
        self.assertEqual(c['curriculos'][0]['html'],antes['conteudo']['curriculos'][0]['html'])
        self.assertEqual(c['curriculos'][0]['dados'],antes['conteudo']['curriculos'][0]['dados'])
        self.assertIn('nova',c['curriculos'][1]['html'])
        self.assertEqual(c['contexto_lote']['preservados_da_coleta_anterior'],1)
        self.assertEqual(c['contexto_lote']['total_extraido'],2)
        self.assertTrue(c['contexto_lote']['selecionados'][0]['preservado_da_coleta_anterior'])
        self.assertEqual(c['curriculos'][0]['incluido_no_pacote_em'],antes['conteudo']['criado_em'])
        self.assertEqual(conferir_conteudo(c),[])
        self.assertNotEqual(depois['hash_conteudo'],antes['hash_conteudo'])
        self.assertEqual(depois['hash_conteudo'],calcular_hash(c))
        self.assertEqual(depois['parecer']['estado'],'pendente')
        with self.assertRaises(ValidacaoPendenteError):verificar_liberacao(c,[],depois['parecer'])
        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(c,[],{'estado':'aprovado','hash_revisado':antes['hash_conteudo']})

    def test_inclui_novo_curriculo_sem_perder_antigos(self):
        p=self.inicial();s=r.localizar_rascunho(self.selecionados,self.pasta)
        r.atualizar_rascunho(s,[self.curriculo(3)],self.contexto(['FICT_3']))
        c=json.loads(p.read_text(encoding='utf-8'))['conteudo']
        self.assertEqual(len(c['curriculos']),3);self.assertTrue(c['contexto_lote']['completo'])
        self.assertEqual(c['contexto_lote']['preservados_da_coleta_anterior'],2)
        self.assertEqual(conferir_conteudo(c),[])

    def test_selecao_diferente_nao_reutiliza(self):
        self.inicial();self.assertIsNone(r.localizar_rascunho(self.selecionados[:2],self.pasta))

    def test_aprovacao_ou_revisao_registrada_impede_sobrescrita(self):
        p=self.inicial();antes=p.read_bytes()
        p.with_name(p.stem+'_revisao_'+('a'*32)+'.json').write_text('{}',encoding='utf-8')
        self.assertIsNone(r.localizar_rascunho(self.selecionados,self.pasta));self.assertEqual(p.read_bytes(),antes)

    def test_mudanca_durante_coleta_bloqueia(self):
        p=self.inicial();s=r.localizar_rascunho(self.selecionados,self.pasta)
        alterado=p.read_bytes()+b' ';p.write_bytes(alterado)
        with self.assertRaises(r.RascunhoError):r.atualizar_rascunho(s,[self.curriculo(2)],self.contexto(['FICT_2']))
        self.assertEqual(p.read_bytes(),alterado)

    def test_hash_adulterado_bloqueia_antes_da_busca(self):
        p=self.inicial();b=json.loads(p.read_text(encoding='utf-8'));b['hash_conteudo']='invalido'
        p.write_text(json.dumps(b),encoding='utf-8')
        with patch.object(fluxo,'preparar_nova_consulta') as buscar,self.assertRaises(r.RascunhoError):
            fluxo.executar_lote(self.selecionados,pasta=self.pasta)
        buscar.assert_not_called()

    def test_mais_de_um_rascunho_exige_escolha_antes_da_busca(self):
        self.inicial();self.inicial()
        with self.assertRaisesRegex(r.RascunhoError,'mais de um'):
            r.localizar_rascunho(self.selecionados,self.pasta)

    def test_falha_de_gravacao_preserva_original(self):
        p=self.inicial();antes=p.read_bytes();s=r.localizar_rascunho(self.selecionados,self.pasta)
        with patch.object(r,'escrever_atomico',side_effect=OSError),self.assertRaises(OSError):
            r.atualizar_rascunho(s,[self.curriculo(2)],self.contexto(['FICT_2']))
        self.assertEqual(p.read_bytes(),antes)

    def test_bloqueio_da_revisao_impede_atualizacao_concorrente(self):
        self.inicial()
        with r.bloquear_pacotes(self.pasta),self.assertRaisesRegex(RuntimeError,'outro salvamento'):
            r.localizar_rascunho(self.selecionados,self.pasta)

    def test_comando_de_revisao_usa_mesmo_bloqueio_do_rascunho(self):
        from coleta import revisar_lote as revisar
        p=self.inicial()
        with patch.object(revisar,'_revisar_lote_bloqueado',
                          side_effect=lambda *_:r.localizar_rascunho(self.selecionados,self.pasta)), \
             self.assertRaisesRegex(RuntimeError,'outro salvamento'):
            revisar.revisar_lote(p,'hash ficticio')

    def test_zero_novas_extracoes_mantem_pacote_sem_alterar(self):
        p=self.inicial();antes=p.read_bytes()
        with patch.object(fluxo,'preparar_nova_consulta'), \
             patch.object(fluxo,'executar_busca_assistida',return_value=None), \
             patch('builtins.input',return_value='e'),patch('builtins.print'):
            self.assertEqual(fluxo.executar_lote(self.selecionados,pasta=self.pasta),p)
        self.assertEqual(p.read_bytes(),antes)

    def test_fluxo_atualiza_mesmo_rascunho_apos_interrupcao(self):
        p=self.inicial()
        with patch.object(fluxo,'preparar_nova_consulta'), \
             patch.object(fluxo,'executar_busca_assistida',side_effect=[self.curriculo(1,'nova'),KeyboardInterrupt]), \
             patch('builtins.print'):
            self.assertEqual(fluxo.executar_lote(self.selecionados,pasta=self.pasta),p)
        c=json.loads(p.read_text(encoding='utf-8'))['conteudo']
        self.assertEqual(len(c['curriculos']),2);self.assertIn('nova',c['curriculos'][0]['html'])
        self.assertTrue(c['contexto_lote']['selecionados'][1]['preservado_da_coleta_anterior'])

    def test_revisao_criada_durante_coleta_preserva_anterior_e_novas_extracoes(self):
        p=self.inicial();antes=p.read_bytes()
        def extrair(*args,**kwargs):
            p.with_name(p.stem+'_revisao_'+('b'*32)+'.json').write_text('{}',encoding='utf-8')
            return self.curriculo(1,'nova')
        with patch.object(fluxo,'preparar_nova_consulta',side_effect=[{},KeyboardInterrupt]), \
             patch.object(fluxo,'executar_busca_assistida',side_effect=extrair),patch('builtins.print'):
            novo=fluxo.executar_lote(self.selecionados,pasta=self.pasta)
        self.assertNotEqual(novo,p);self.assertEqual(p.read_bytes(),antes)
        dados=json.loads(novo.read_text(encoding='utf-8'))['conteudo']['curriculos']
        self.assertEqual(len(dados),1);self.assertIn('nova',dados[0]['html'])


if __name__=='__main__':unittest.main()
