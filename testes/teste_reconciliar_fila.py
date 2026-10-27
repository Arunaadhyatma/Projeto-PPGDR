import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coleta import reconciliar_fila as fluxo
from coleta.validacao import calcular_hash


class TestReconciliarFila(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.raiz = Path(temporaria.name)
        self.curriculo = {k: [] for k in fluxo.DIMENSOES}
        self.curriculo.update(id_lattes='1234567890123456', resumo_curriculo='Resumo fictício.',
                              ultima_atualizacao_lattes='01/01/2026', origem_fila={
            'id_fila': 'MES_0002', 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2002})
        self.curriculo['formacao'] = [{c: None for c in fluxo.persistencia.CAMPOS_FORMACAO if c != 'id_pesquisa'}]
        self.curriculo['formacao'][0]['curso'] = 'Curso Fictício'
        conteudo = {'lote_id': 'ficticio', 'erros_locais': [], 'curriculos': [{'dados': self.curriculo}]}
        self.pacote = {'conteudo': conteudo, 'hash_conteudo': calcular_hash(conteudo), 'parecer': {
            'estado': 'aprovado', 'hash_revisado': calcular_hash(conteudo)}}
        self.caminho = self.raiz / 'lote_ficticio.json'
        self.caminho.write_text(json.dumps(self.pacote), encoding='utf-8')
        self.gravar('dados/restritos/identificadores.csv', ['id_pesquisa','id_lattes'],
                    [{'id_pesquisa': 'EGR_0001', 'id_lattes': self.curriculo['id_lattes']}])
        for k,(nome,campos) in fluxo.DIMENSOES.items():
            registros = ([{k:self.curriculo[k]}] if k in ('resumo_curriculo','ultima_atualizacao_lattes') else self.curriculo[k])
            self.gravar('dados/analise/'+nome, campos, [{'id_pesquisa':'EGR_0001', **r} for r in registros])
        self.fila = self.raiz / 'dados/restritos/fila_candidatos_mestrado.json'
        self.fila.write_text(json.dumps({'candidatos': [
            {'id_fila':f'MES_{n:04d}','nivel_formacao':'Mestrado','ano_defesa_informado':2002,
             'nome_busca':'Pessoa Fictícia','status_coleta':'pendente'} for n in (1,2)
        ]}), encoding='utf-8')

    def gravar(self, relativo, campos, registros):
        caminho = self.raiz / relativo
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open('w',encoding='utf-8-sig',newline='') as arq:
            escritor=csv.DictWriter(arq,fieldnames=campos)
            escritor.writeheader();escritor.writerows(registros)

    def conferir(self):
        return fluxo.conferir_salvamento(self.caminho, raiz=self.raiz)

    def test_confere_todas_dimensoes_sem_gravar(self):
        antes = {p:p.read_bytes() for p in self.raiz.rglob('*') if p.is_file()}
        plano,total = self.conferir()
        self.assertEqual(total,1)
        self.assertEqual(len(plano),1)
        self.assertEqual(antes,{p:p.read_bytes() for p in antes})

    def test_somente_fila_e_atualizada(self):
        antes = {p:p.read_bytes() for p in self.raiz.rglob('*') if p.is_file() and p != self.fila}
        plano,_=self.conferir();fluxo.gravar_atualizacao_filas(plano)
        candidatos=json.loads(self.fila.read_text(encoding='utf-8'))['candidatos']
        self.assertEqual([c['status_coleta'] for c in candidatos],['pendente','coletado'])
        self.assertEqual(antes,{p:p.read_bytes() for p in antes})

    def test_revisao_aprovada_sem_csv_compativel_nao_basta(self):
        self.gravar('dados/analise/formacao.csv', fluxo.persistencia.CAMPOS_FORMACAO, [])
        with self.assertRaisesRegex(ValueError,'formacao.csv'):self.conferir()

    def test_cadastro_isolado_nao_comprova_salvamento(self):
        (self.raiz/'dados/analise/resumos_curriculos.csv').unlink()
        with self.assertRaises(FileNotFoundError):self.conferir()

    def test_pacote_pendente_nao_reconcilia(self):
        self.pacote['parecer']['estado']='pendente'
        self.caminho.write_text(json.dumps(self.pacote),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'revisão aprovada'):self.conferir()

    def test_hash_alterado_nao_reconcilia(self):
        self.pacote['conteudo']['curriculos'][0]['dados']['resumo_curriculo']='Alteração fictícia'
        self.caminho.write_text(json.dumps(self.pacote),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'hash'):self.conferir()

    def test_original_pendente_aceita_revisao_separada_do_mesmo_conteudo(self):
        revisao=self.caminho.with_name('lote_ficticio_revisao_abc.json')
        revisao.write_text(json.dumps(self.pacote),encoding='utf-8')
        self.pacote['parecer']={'estado':'pendente'}
        self.caminho.write_text(json.dumps(self.pacote),encoding='utf-8')
        self.assertEqual(self.conferir()[1],1)

    def test_citacoes_adicionais_no_historico_nao_bloqueiam(self):
        self.gravar('dados/analise/citacoes.csv',fluxo.persistencia.CAMPOS_CITACOES,[{
            'id_pesquisa':'EGR_0001','fonte':'Fonte Fictícia','total_trabalhos':1,
            'total_citacoes':2,'data_referencia_fonte':'01/01/2026','data_coleta':'2026-01-02'}])
        self.assertEqual(self.conferir()[1],1)


if __name__ == '__main__':
    unittest.main()
