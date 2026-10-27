import csv
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from coleta.navegador_lattes import processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta import coletar_egressos as fluxo
from coleta import reconciliar_fila as reconciliacao
from tratamento import persistencia
from tratamento.normalizacao import normalizar_formacao


class TestFluxoAnoObtencao(unittest.TestCase):
    def curriculo(self):
        html='''<div><a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
          <div><div class="layout-cell-pad-5">2000 - 2002</div></div>
          <div><div class="layout-cell-pad-5">Mestrado em Curso Fictício.<br>
            Universidade Fictícia, UFIC, Brasil.<br>
            Título: Pesquisa fictícia, Ano de Obtenção: 2003.
          </div></div></div></div>'''
        return {'id_lattes':'1234567890123456', 'html_validacao':html,
                **processar_html_curriculo(html,'')}

    def test_atravessa_navegador_pacote_fluxo_e_csv(self):
        curriculo=self.curriculo()
        with tempfile.TemporaryDirectory() as pasta, ExitStack() as pilha:
            pasta=Path(pasta)
            for nome,valor in vars(persistencia).copy().items():
                if nome.startswith('ARQUIVO_') and isinstance(valor,Path):
                    pilha.enter_context(patch.object(persistencia,nome,pasta/valor.name))
            pilha.enter_context(patch.object(fluxo,'buscar_por_id_lattes',return_value={'id_pesquisa':'EGR_0001'}))
            caminho=preparar_pacote_validacao([curriculo],pasta=pasta/'validacao')
            pacote=json.loads(caminho.read_text(encoding='utf-8'))
            self.assertEqual(pacote['conteudo']['curriculos'][0]['dados']['formacao'][0]['ano_obtencao'],2003)
            preparados=fluxo.preparar_curriculos([curriculo])
            fluxo.salvar_curriculos(preparados)
            fluxo.salvar_curriculos(preparados)  # Recoleta não duplica formação.
            with (pasta/'formacao.csv').open(encoding='utf-8-sig',newline='') as arq:
                linhas=list(csv.DictReader(arq))
            self.assertEqual(len(linhas),1)
            self.assertEqual(linhas[0]['ano_fim'],'2002')
            self.assertEqual(linhas[0]['ano_obtencao'],'2003')
            self.assertNotIn('id_lattes',linhas[0])

    def test_normalizacao_antiga_nao_inventa_obtencao_pelo_periodo(self):
        registro={'periodo_original':'2000 - 2002','descricao_formacao':'Mestrado em Curso Fictício.',
                  'instituicao_original':'Universidade Fictícia, UFIC, Brasil.'}
        normalizado=normalizar_formacao(registro)
        self.assertIsNone(normalizado['ano_obtencao'])
        self.assertEqual(normalizado['ano_fim'],2002)

    def test_salvamento_preserva_registro_antigo_de_outro_egresso(self):
        novo=self.curriculo()['formacao'][0]
        with tempfile.TemporaryDirectory() as pasta:
            caminho=Path(pasta)/'formacao.csv'
            campos_antigos=[c for c in persistencia.CAMPOS_FORMACAO if c!='ano_obtencao']
            antigo={'id_pesquisa':'EGR_0009',**{c:v for c,v in novo.items() if c!='ano_obtencao'}}
            with caminho.open('w',encoding='utf-8-sig',newline='') as arq:
                escritor=csv.DictWriter(arq,fieldnames=campos_antigos);escritor.writeheader();escritor.writerow(antigo)
            persistencia._substituir_registros(caminho,persistencia.CAMPOS_FORMACAO,'EGR_0001',[novo])
            with caminho.open(encoding='utf-8-sig',newline='') as arq:linhas=list(csv.DictReader(arq))
            self.assertEqual(len(linhas),2)
            self.assertEqual(linhas[0]['id_pesquisa'],'EGR_0009')
            self.assertEqual(linhas[0]['ano_obtencao'],'')
            self.assertEqual(linhas[1]['ano_obtencao'],'2003')

    def test_reconciliacao_le_csv_antigo_sem_regrava_lo(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho=Path(pasta)/'formacao.csv'
            campos=[c for c in persistencia.CAMPOS_FORMACAO if c!='ano_obtencao']
            with caminho.open('w',encoding='utf-8-sig',newline='') as arq:
                escritor=csv.DictWriter(arq,fieldnames=campos);escritor.writeheader()
                escritor.writerow({c:'' for c in campos})
            antes=caminho.read_bytes()
            linhas=reconciliacao.ler_csv(caminho,persistencia.CAMPOS_FORMACAO)
            self.assertEqual(linhas[0]['ano_obtencao'],'')
            self.assertEqual(caminho.read_bytes(),antes)


if __name__ == '__main__':
    unittest.main()
