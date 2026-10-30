import json
from pathlib import Path
import tempfile
import unittest

from bs4 import BeautifulSoup

from coleta.navegador_lattes import processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.validacao import verificar_liberacao, ValidacaoPendenteError


HTML = '''<h2 class="nome">Pessoa Fictícia</h2><p>ID Lattes: 1234567890123456</p>
<div class="title-wrapper"><a name="FormacaoAcademicaTitulacao"></a>
<div class="data-cell">
<div class="layout-cell layout-cell-3"><div class="layout-cell-pad-5">2000 - 2003</div></div>
<div class="layout-cell layout-cell-9"><div class="layout-cell-pad-5">
Mestrado em Desenvolvimento Regional.<br>
Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>
Título: Pesquisa fictícia, Ano de Obtenção: 2005.</div></div></div></div>'''


class TestCoortePeriodo(unittest.TestCase):
    def curriculo(self, ano_fila=2003):
        texto = BeautifulSoup(HTML, 'html.parser').get_text(' ', strip=True)
        dados = {'id_lattes': '1234567890123456', **processar_html_curriculo(HTML, texto),
                 'html_validacao': HTML}
        criterios = {'nivel_formacao': 'Mestrado', 'ano_conclusao': ano_fila}
        dados['selecao_automatica'] = {'criterios': criterios,
            **validar_formacao_automatica(dados, criterios)}
        return dados

    def test_pacote_preserva_as_duas_datas_e_registra_periodo_usado(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([self.curriculo()], pasta=Path(pasta))
            pacote = json.loads(caminho.read_text(encoding='utf-8'))
        dados = pacote['conteudo']['curriculos'][0]['dados']
        self.assertEqual(pacote['conteudo']['erros_locais'], [])
        self.assertEqual(dados['formacao'][0]['ano_fim'], 2003)
        self.assertEqual(dados['formacao'][0]['ano_obtencao'], 2005)
        self.assertEqual(dados['selecao_automatica']['campo_ano_utilizado'], 'ano_fim')
        self.assertEqual(pacote['parecer']['estado'], 'pendente')

    def test_divergencia_preserva_origem_e_nao_aprova_pacote(self):
        dados = self.curriculo(ano_fila=2005)
        dados['origem_fila'] = {'id_fila': 'MES_FICTICIO', 'nivel_formacao': 'Mestrado',
                              'ano_defesa_informado': 2005}
        contexto = {'completo': True, 'total_planejado': 1, 'total_extraido': 1,
                    'selecionados': [{**dados['origem_fila'], 'nome_busca': 'Pessoa Fictícia',
                                     'estado': 'extraido', 'referencia': 'curriculo_001'}]}
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([dados], pasta=Path(pasta), contexto_lote=contexto)
            pacote = json.loads(caminho.read_text(encoding='utf-8'))
            self.assertEqual(len(list(Path(pasta).iterdir())), 1)
        self.assertEqual(pacote['conteudo']['erros_locais'], [])
        registro = pacote['conteudo']['curriculos'][0]['dados']
        self.assertEqual(registro['origem_fila']['ano_defesa_informado'], 2005)
        self.assertEqual(registro['formacao'][0]['ano_fim'], 2003)
        self.assertTrue(registro['selecao_automatica']['divergencia_ano_fila'])
        with self.assertRaises(ValidacaoPendenteError):
            verificar_liberacao(pacote['conteudo'], [], pacote['parecer'])

    def test_reprocessamento_mantem_as_datas_e_exige_nova_revisao(self):
        with tempfile.TemporaryDirectory() as pasta:
            original = preparar_pacote_validacao([self.curriculo()], pasta=Path(pasta))
            antes = original.read_bytes()
            novo = reprocessar_pacote(original)
            pacote = json.loads(novo.read_text(encoding='utf-8'))
            self.assertEqual(original.read_bytes(), antes)
            self.assertNotEqual(original, novo)
            self.assertEqual(len(list(Path(pasta).iterdir())), 2)
        dados = pacote['conteudo']['curriculos'][0]['dados']
        self.assertEqual(dados['formacao'][0]['ano_fim'], 2003)
        self.assertEqual(dados['formacao'][0]['ano_obtencao'], 2005)
        self.assertEqual(dados['selecao_automatica']['ano_utilizado'], 2003)
        self.assertEqual(pacote['parecer']['estado'], 'pendente')


if __name__ == '__main__':
    unittest.main()
