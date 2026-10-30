from copy import deepcopy
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from parsers.orientacoes import extrair_orientacoes
from coleta.navegador_lattes import processar_html_curriculo
from coleta.conferencia import conferir_anomalias_fonte, conferir_campos, conferir_conteudo, conferir_evidencia
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.auditar_pacote import auditar_pacote
from coleta.validacao import calcular_hash, verificar_liberacao, ValidacaoPendenteError
from tratamento import persistencia


def html_ficticio(ano=2803, curso='Desenvolvimento Regional (sequencial)', *, andamento=False):
    situacao = 'em andamento' if andamento else 'concluídas'
    data = 'Início: 2024.' if andamento else '2024.'
    return f'''<h2 class="nome">Pessoa Fictícia</h2><p>ID Lattes: 1234567890123456</p>
    <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
    <div class="layout-cell-3"><div class="layout-cell-pad-5">2002 - 2005</div></div>
    <div class="layout-cell-9"><div class="layout-cell-pad-5">Mestrado em Desenvolvimento Regional.<br>
    Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>
    Título: Trabalho fictício, Ano de Obtenção: {ano}.</div></div></div>
    <a name="Orientacoes"></a><div class="data-cell">
    <div class="inst_back">Orientações {situacao}</div>
    <div class="cita-artigos">Orientações de outra natureza</div>
    <span class="transform">Pessoa Exemplo. Trabalho fictício (Graduação em Curso do título).
    {data} Orientação de outra natureza. ({curso}) - Universidade Fictícia.
    Orientador: Docente Fictício.</span></div>'''


def curriculo_ficticio(ano=2803):
    html = html_ficticio(ano)
    return {'id_lattes': '1234567890123456', **processar_html_curriculo(html, ''), 'html_validacao': html,
            'origem_fila': {'id_fila': 'MES_FICTICIO', 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2003}}


class TestAnomaliasObtencaoECurso(unittest.TestCase):
    def test_parenteses_internos_preservados_sem_titulo_ou_orientando(self):
        for andamento in (False, True):
            with self.subTest(andamento=andamento):
                r = extrair_orientacoes(html_ficticio(andamento=andamento))[0]
                self.assertEqual(r['curso'], 'Desenvolvimento Regional (sequencial)')
                self.assertEqual(r['instituicao'], 'Universidade Fictícia')
                self.assertEqual(r['ano'], 2024)
                self.assertNotIn('Curso do título', str(r))
                self.assertNotIn('Docente Fictício', str(r))

    def test_parenteses_vazios_ou_sem_fechamento_nao_inventam_curso(self):
        for curso in (' ', 'Curso Fictício (sequencial'):
            with self.subTest(curso=curso):
                self.assertIsNone(extrair_orientacoes(html_ficticio(curso=curso))[0]['curso'])

    def test_ano_anomalo_preservado_e_sinalizado_sem_reclassificar_egresso(self):
        c = curriculo_ficticio()
        f = c['formacao'][0]
        self.assertEqual(f['ano_obtencao'], 2803)
        self.assertEqual(f['periodo_original'], '2002 - 2005')
        self.assertEqual((f['ano_inicio'], f['ano_fim']), (2002, 2005))
        self.assertEqual(c['origem_fila']['ano_defesa_informado'], 2003)
        self.assertFalse(conferir_campos(c, 'curriculo_001'))
        avisos = conferir_anomalias_fonte(c, 'curriculo_001')
        self.assertEqual(len(avisos), 1)
        self.assertIn('2803', avisos[0])

    def test_obtencao_valida_diferente_do_periodo_nao_e_anomalia(self):
        c = curriculo_ficticio(2007)
        self.assertEqual(c['formacao'][0]['ano_fim'], 2005)
        self.assertFalse(conferir_anomalias_fonte(c, 'curriculo_001'))
        self.assertFalse(conferir_campos(c, 'curriculo_001'))

    def test_tipo_incorreto_no_ano_continua_erro(self):
        c = curriculo_ficticio()
        for valor in ('2803', True, -2803):
            with self.subTest(valor=valor):
                c['formacao'][0]['ano_obtencao'] = valor
                self.assertTrue(conferir_campos(c, 'curriculo_001'))

    def test_curso_explicito_omitido_e_detectado_pela_conferencia(self):
        c = curriculo_ficticio()
        c['orientacoes'][0]['curso'] = None
        erros = conferir_evidencia(c, 'curriculo_001')
        self.assertTrue(any('curso explícito não coletado' in erro for erro in erros))

    def test_csv_preserva_ano_declarado_e_curso_corrigido(self):
        c = curriculo_ficticio()
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            for secao, campos in (('formacao', persistencia.CAMPOS_FORMACAO), ('orientacoes', persistencia.CAMPOS_ORIENTACOES)):
                caminho = pasta / f'{secao}.csv'
                persistencia._substituir_registros(caminho, campos, 'EGR_0001', c[secao])
                with caminho.open(encoding='utf-8-sig', newline='') as arquivo:
                    linha = next(csv.DictReader(arquivo))
                self.assertNotIn('id_lattes', linha)
                if secao == 'formacao':
                    self.assertEqual(linha['ano_obtencao'], '2803')
                    self.assertEqual(linha['ano_fim'], '2005')
                else:
                    self.assertEqual(linha['curso'], 'Desenvolvimento Regional (sequencial)')

    def test_reprocessamento_parcial_preserva_contexto_html_e_original(self):
        c = curriculo_ficticio()
        contexto = {'total_planejado': 2, 'total_extraido': 1, 'completo': False,
            'selecionados': [{**c['origem_fila'], 'estado': 'extraido', 'referencia': 'curriculo_001'},
                            {'id_fila': 'MES_FICTICIO_2', 'nivel_formacao': 'Mestrado',
                             'ano_defesa_informado': 2003, 'estado': 'pulado_sem_extracao'}]}
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            original = preparar_pacote_validacao([c], pasta=pasta, contexto_lote=contexto)
            pacote = json.loads(original.read_text(encoding='utf-8'))
            pacote['conteudo']['curriculos'][0]['dados']['formacao'][0]['ano_obtencao'] = None
            pacote['conteudo']['curriculos'][0]['dados']['orientacoes'][0]['curso'] = None
            pacote['hash_conteudo'] = calcular_hash(pacote['conteudo'])
            original.write_text(json.dumps(pacote), encoding='utf-8')
            antes = original.read_bytes()
            novo = reprocessar_pacote(original)
            atualizado = json.loads(novo.read_text(encoding='utf-8'))
            self.assertEqual(original.read_bytes(), antes)
            self.assertEqual(atualizado['conteudo']['contexto_lote'], contexto)
            self.assertEqual(atualizado['conteudo']['curriculos'][0]['html'], c['html_validacao'])
            self.assertEqual(atualizado['conteudo']['curriculos'][0]['dados']['origem_fila'], c['origem_fila'])
            self.assertEqual(atualizado['conteudo']['curriculos'][0]['dados']['formacao'][0]['ano_obtencao'], 2803)
            self.assertEqual(atualizado['conteudo']['curriculos'][0]['dados']['orientacoes'][0]['curso'],
                             'Desenvolvimento Regional (sequencial)')
            self.assertFalse(conferir_conteudo(atualizado['conteudo']))
            self.assertTrue(atualizado['conteudo']['avisos_locais'])
            auditoria = auditar_pacote(novo)
            self.assertTrue(auditoria['avisos'])
            self.assertFalse(auditoria['erros'])
            self.assertEqual(atualizado['parecer']['estado'], 'pendente')
            with self.assertRaises(ValidacaoPendenteError):
                verificar_liberacao(atualizado['conteudo'], [], atualizado['parecer'])


if __name__ == '__main__':
    unittest.main()
