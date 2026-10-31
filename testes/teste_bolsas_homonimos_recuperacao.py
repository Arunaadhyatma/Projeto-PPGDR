from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from coleta.curriculo_lote import extrair_curriculo_confirmado
from coleta.reprocessar_pacote import _completar_diagnostico, reprocessar_pacote
from coleta.pacote_validacao import gerar_pacote_validacao
from coleta.conferencia import conferir_conteudo
from coleta.verificacao_candidatos import registrar_candidato
from testes import teste_selecao_por_curriculo as fixtures


def html_com_bolsa(i=4, *, elegivel=False, bolsa='Fixação de Recursos Humanos'):
    d=fixtures.curriculo(i,elegivel=elegivel)
    nome=f'Pessoa Exemplo {i}'
    return d['html_validacao'].replace(f'<h2 class="nome">{nome}</h2>',
        f'<div class="infpessoa"><h2 class="nome">{nome}</h2>'
        f'<h2 class="nome"><span class="texto">Bolsista de {bolsa} do CNPq - Nível A</span></h2></div>')


class TestBolsasHomonimosRecuperacao(unittest.TestCase):
    def setUp(self):
        self.aba={'type':'page','url':'https://lattes.cnpq.br/0000000000000004'}
        self.cs=[{**fixtures.candidato(i),'posicao':i} for i in range(1,5)]
        self.r={'versao':1,'consulta':'Pessoa Exemplo','total_resultados':4,'nivel_formacao':'Mestrado',
                'busca_completa':False,'estado':'incompleto','candidatos':[
                    registrar_candidato(self.cs[i-1],1,fixtures.curriculo(i,elegivel=i==1)) for i in range(1,4)]}
        self.s={**fixtures.FILA,'estado':'nao_concluido','verificacao_selecao':self.r,
                'diagnostico_interrupcao':{'candidato':self.cs[3],'estado_documento':'complete','html':html_com_bolsa()}}

    def test_variantes_de_bolsa_nao_sao_confundidas_com_pessoas(self):
        for bolsa in ('Fixação de Recursos Humanos','Produtividade em Pesquisa',
                      'Produtividade em Desenvolvimento Tecnológico e Extensão Inovadora'):
            with self.subTest(bolsa=bolsa):
                d=extrair_curriculo_confirmado(self.aba,self.cs[3],html=html_com_bolsa(bolsa=bolsa))
                self.assertEqual(d['id_lattes'],'0000000000000004')

    def test_bolsa_nao_dispensa_identidade_exata(self):
        with self.assertRaisesRegex(RuntimeError,'nome do currículo difere'):
            extrair_curriculo_confirmado(self.aba,{'nome':'Pessoa Exemplo 1'},html=html_com_bolsa())

    def test_nao_ignora_outro_nome_ou_complemento_no_span(self):
        for html in (html_com_bolsa().replace('Bolsista de Fixação de Recursos Humanos do CNPq - Nível A','Outra Pessoa'),
                     html_com_bolsa().replace('</span>','</span> Outra Pessoa')):
            with self.subTest(html=html),self.assertRaisesRegex(RuntimeError,'mais de um nome'):
                extrair_curriculo_confirmado(self.aba,self.cs[3],html=html)

    def test_diagnostico_conclui_quatro_inspecoes_sem_trocar_pessoa_ou_fonte(self):
        antes=deepcopy(self.s)
        r=_completar_diagnostico(self.s,self.r)
        self.assertTrue(r['busca_completa']);self.assertEqual(r['estado'],'unico')
        self.assertEqual(len(r['candidatos']),4)
        self.assertEqual(next(z['dados']['id_lattes'] for z in r['candidatos'] if z['elegivel']),'0000000000000001')
        self.assertEqual(r['candidatos'][-1]['html'],self.s['diagnostico_interrupcao']['html'])
        self.assertEqual(self.s,antes)

    def test_novo_compativel_no_diagnostico_mantem_ambiguidade(self):
        self.s['diagnostico_interrupcao']['html']=html_com_bolsa(elegivel=True)
        self.assertEqual(_completar_diagnostico(self.s,self.r)['estado'],'ambiguo')

    def test_documento_incompleto_identidade_divergente_ou_pagina_incerta_nao_promovem(self):
        casos=[]
        s=deepcopy(self.s);s['diagnostico_interrupcao']['estado_documento']='loading';casos.append(s)
        s=deepcopy(self.s);s['diagnostico_interrupcao']['candidato']['nome']='Outra Pessoa';casos.append(s)
        s=deepcopy(self.s);s['diagnostico_interrupcao']['candidato']['posicao']=1;casos.append(s)
        for s in casos:
            with self.subTest(s=s):self.assertEqual(_completar_diagnostico(s,self.r),self.r)

    def test_relatorio_ja_completo_nao_adiciona_diagnostico_repetido(self):
        r=_completar_diagnostico(self.s,self.r)
        self.assertEqual(_completar_diagnostico(self.s,r),r)

    def test_reprocessamento_recupera_unico_curriculo_e_preserva_original(self):
        ctx={'selecionados':[self.s],'total_planejado':1,'total_extraido':0,'completo':False,'motivo_interrupcao':'erro_EstadoColetaError'}
        with tempfile.TemporaryDirectory() as tmp:
            p=gerar_pacote_validacao([],['Nenhum aprovável na tentativa.'],pasta=Path(tmp),contexto_lote=ctx)
            raw=p.read_bytes();novo=reprocessar_pacote(p)
            c=json.loads(novo.read_text(encoding='utf-8'))['conteudo']
            self.assertEqual(len(c['curriculos']),1)
            self.assertEqual(c['curriculos'][0]['dados']['id_lattes'],'0000000000000001')
            self.assertEqual(conferir_conteudo(c),[])
            self.assertEqual(p.read_bytes(),raw)
