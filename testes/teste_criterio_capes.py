from copy import deepcopy
import csv
from pathlib import Path
import tempfile
import unittest

from coleta.navegador_lattes import processar_html_curriculo
from coleta.populacao import validar_populacao, curso_e_desenvolvimento_regional, ForaDaPopulacaoError
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.procurar_candidato import descricao_compativel
from tratamento import persistencia


class TestCriterioCapes(unittest.TestCase):
    def curriculo(self, *, curso='DESENVOLVIMENTO REGIONAL - Capes 5', instituicao='Fundação Universidade Regional de Blumenau'):
        descricao = f'Mestrado em {curso}.' if curso is not None else 'Mestrado.'
        html = f'''<a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
        <div class="layout-cell-3"><div class="layout-cell-pad-5">2002 - 2005</div></div>
        <div class="layout-cell-9"><div class="layout-cell-pad-5">{descricao}<br>
        {instituicao}, FURB, Brasil.<br>
        Título: Pesquisa fictícia, Ano de Obtenção: 2007.</div></div></div>'''
        return processar_html_curriculo(html, '')

    def test_capes_nao_impede_inclusao_nem_altera_grafia(self):
        c = self.curriculo()
        antes = deepcopy(c)
        validar_populacao(c)
        r = validar_formacao_automatica(c, {'nivel_formacao': 'Mestrado', 'ano_conclusao': 2003})
        self.assertEqual(c, antes)
        self.assertEqual(c['formacao'][0]['curso'], 'DESENVOLVIMENTO REGIONAL - Capes 5')
        self.assertEqual(c['formacao'][0]['ano_obtencao'], 2007)
        self.assertEqual(r['ano_fila_informado'], 2003)
        self.assertEqual(r['ano_fim_periodo'], 2005)

    def test_tolera_anotacao_final_sem_aceitar_outros_cursos(self):
        for curso in ('Desenvolvimento Regional (Capes 5)', 'Mestrado em Desenvolvimento Regional - CAPES 5'):
            with self.subTest(curso=curso):
                self.assertTrue(curso_e_desenvolvimento_regional(curso))
        for curso in ('Desenvolvimento Regional e Meio Ambiente - Capes 5',
                      'Desenvolvimento Regional - Administração', 'Administração - Capes 5',
                      'Doutorado em Desenvolvimento Regional - Capes 5',
                      'Desenvolvimento Regional - Capes 5 - Outro Curso'):
            with self.subTest(curso=curso):
                self.assertFalse(curso_e_desenvolvimento_regional(curso))

    def test_variante_institucional_compartilhada_na_inclusao_e_cruzamento(self):
        c = self.curriculo(instituicao='Fundação Universidade Regional de Blumenau - FURB')
        validar_populacao(c)
        validar_formacao_automatica(c, {'nivel_formacao': 'Mestrado', 'ano_conclusao': 2005})
        self.assertTrue(descricao_compativel({'nome': 'Pessoa Fictícia', 'descricao':
            'Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau - FURB, Brasil(2005)'},
            'Pessoa Fictícia'))

    def test_sigla_furb_nao_compensa_instituicao_diferente(self):
        c = self.curriculo(instituicao='Universidade Fictícia - FURB')
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao(c)

    def test_curso_ausente_preservado_com_confirmacao_separada_no_resumo(self):
        c = self.curriculo(curso=None, instituicao='Fundação Universidade Regional de Blumenau - FURB')
        c['resumo_curriculo'] = 'Mestre em Desenvolvimento Regional pela FURB.'
        evidencia = validar_populacao(c)
        self.assertEqual(evidencia['fonte_curso'], 'resumo_curriculo')
        self.assertIsNone(c['formacao'][0]['curso'])

    def test_csv_preserva_curso_complementado_e_instituicao_original(self):
        c = self.curriculo(instituicao='Fundação Universidade Regional de Blumenau - FURB')
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / 'formacao.csv'
            persistencia._substituir_registros(caminho, persistencia.CAMPOS_FORMACAO, 'EGR_0001', c['formacao'])
            with caminho.open(encoding='utf-8-sig', newline='') as arquivo:
                registro = next(csv.DictReader(arquivo))
            self.assertEqual(registro['curso'], 'DESENVOLVIMENTO REGIONAL - Capes 5')
            self.assertEqual(registro['instituicao'], 'Fundação Universidade Regional de Blumenau - FURB')


if __name__ == '__main__':
    unittest.main()
