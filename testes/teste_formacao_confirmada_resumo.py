from copy import deepcopy
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from parsers.mencoes_mestrado import extrair_mencoes_mestrado
from coleta.populacao import validar_populacao, ForaDaPopulacaoError, INSTITUICOES
from coleta.previa_candidato import resumo_compativel
from coleta.navegador_lattes import processar_html_curriculo
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.reprocessar_pacote import reprocessar_pacote
from coleta.conferencia import conferir_conteudo
from coleta.validacao import calcular_hash, verificar_liberacao, ValidacaoPendenteError
from coleta import busca_assistida as fluxo
from tratamento import persistencia


RESUMO = 'Formação anterior fictícia. Mestrado em Desenvolvimento Regional, FURB (2005).'


def curriculo_ficticio():
    html = f'''<h2 class="nome">Pessoa Fictícia</h2><p>ID Lattes: 1234567890123456</p>
    <p class="resumo">{RESUMO}<span class="texto"> (Texto informado pelo autor)</span></p>
    <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">
    <div class="layout-cell-3"><div class="layout-cell-pad-5">2002 - 2005</div></div>
    <div class="layout-cell-9"><div class="layout-cell-pad-5">Mestrado.<br>
    Fundação Universidade Regional de Blumenau - FURB, FURB, Brasil.<br>
    Título: Pesquisa fictícia, Ano de Obtenção: 2007.</div></div></div>'''
    return {'id_lattes': '1234567890123456', **processar_html_curriculo(html, ''), 'html_validacao': html}


class TestMencoesMestrado(unittest.TestCase):
    def test_formato_com_virgula_reconhecido_e_ano_preservado_sem_rotulo_de_defesa(self):
        mencoes = extrair_mencoes_mestrado(RESUMO, INSTITUICOES)
        self.assertEqual(mencoes, [{'curso': 'Desenvolvimento Regional', 'instituicao': 'FURB', 'anos_mencionados': [2005]}])
        self.assertTrue(resumo_compativel(RESUMO))

    def test_nome_completo_furb_e_alias_entre_parenteses(self):
        for texto in ('Mestre em Desenvolvimento Regional pela Universidade Regional de Blumenau (FURB).',
                      'É mestra em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau - FURB.',
                      'Mestre (2003) em Desenvolvimento Regional, FURB (2005).'):
            with self.subTest(texto=texto):
                self.assertTrue(extrair_mencoes_mestrado(texto, INSTITUICOES))
        self.assertEqual(extrair_mencoes_mestrado('Mestre (2003) em Desenvolvimento Regional, FURB (2005).', INSTITUICOES)[0]['anos_mencionados'], [2003, 2005])

    def test_docencia_negacao_e_outra_instituicao_nao_sao_titulacao(self):
        for texto in ('Docente do Mestrado em Desenvolvimento Regional, FURB (2005).',
                      'Não possui Mestrado em Desenvolvimento Regional, FURB (2005).',
                      'Mestrado em Desenvolvimento Regional pela Universidade Fictícia. Atua na FURB.',
                      'Mestrado em Administração, FURB (2005).'):
            with self.subTest(texto=texto):
                self.assertFalse(extrair_mencoes_mestrado(texto, INSTITUICOES))


class TestConfirmacaoComFontes(unittest.TestCase):
    def test_resumo_e_formacao_se_complementam_sem_mutacao(self):
        c = curriculo_ficticio(); antes = deepcopy(c)
        evidencia = validar_populacao(c)
        self.assertEqual(evidencia['formacao_numero'], 1)
        self.assertEqual(evidencia['fonte_curso'], 'resumo_curriculo')
        self.assertEqual(c, antes)
        self.assertIsNone(c['formacao'][0]['curso'])

    def test_resumo_sozinho_nao_comprova_mestrado_concluido(self):
        with self.assertRaises(ForaDaPopulacaoError):
            validar_populacao({'resumo_curriculo': RESUMO, 'formacao': []})

    def test_curso_explicito_diferente_nao_e_sobrescrito(self):
        c = curriculo_ficticio(); c['formacao'][0]['curso'] = 'Administração'
        with self.assertRaises(ForaDaPopulacaoError): validar_populacao(c)

    def test_outra_instituicao_interrupcao_e_doutorado_nao_sao_equivalentes(self):
        for campo, valor in (('instituicao', 'Universidade Fictícia'),
                             ('situacao', 'Interrompida'), ('tipo_formacao', 'Doutorado'), ('curso', 42)):
            c = curriculo_ficticio(); c['formacao'][0][campo] = valor
            with self.subTest(campo=campo, valor=valor), self.assertRaises(ForaDaPopulacaoError):
                validar_populacao(c)

    def test_dois_mestrados_sem_curso_na_mesma_instituicao_exigem_revisao(self):
        c = curriculo_ficticio(); c['formacao'].append(deepcopy(c['formacao'][0]))
        with self.assertRaises(ForaDaPopulacaoError): validar_populacao(c)

    def test_anos_distintos_preservados_sem_reclassificar_egresso(self):
        c = curriculo_ficticio()
        criterio = {'nivel_formacao': 'Mestrado', 'ano_conclusao': 2003}
        confirmacao = validar_formacao_automatica(c, criterio)
        self.assertEqual(confirmacao['ano_fila_informado'], 2003)
        self.assertEqual(confirmacao['ano_fim_periodo'], 2005)
        self.assertEqual(c['formacao'][0]['ano_obtencao'], 2007)
        self.assertEqual(validar_populacao(c)['mencoes_resumo'][0]['anos_mencionados'], [2005])

    def test_ausencia_de_periodo_nao_e_preenchida_pelo_resumo(self):
        c = curriculo_ficticio(); c['formacao'][0]['ano_fim'] = None
        with self.assertRaises(RuntimeError):
            validar_formacao_automatica(c, {'nivel_formacao': 'Mestrado', 'ano_conclusao': 2003})

    def test_pacote_e_reprocessamento_preservam_proveniencia_html_e_original(self):
        c = curriculo_ficticio(); antes = deepcopy(c)
        with tempfile.TemporaryDirectory() as pasta:
            original = preparar_pacote_validacao([c], pasta=Path(pasta))
            bytes_antes = original.read_bytes()
            pacote = json.loads(original.read_text(encoding='utf-8'))
            dados = pacote['conteudo']['curriculos'][0]['dados']
            self.assertEqual(dados['evidencia_populacao']['fonte_curso'], 'resumo_curriculo')
            self.assertEqual(pacote['conteudo']['erros_locais'], [])
            self.assertTrue(pacote['conteudo']['avisos_locais'])
            self.assertEqual(conferir_conteudo(pacote['conteudo']), [])
            novo = reprocessar_pacote(original)
            novo_pacote = json.loads(novo.read_text(encoding='utf-8'))
            self.assertEqual(original.read_bytes(), bytes_antes)
            self.assertEqual(novo_pacote['conteudo']['curriculos'][0]['dados']['evidencia_populacao'], dados['evidencia_populacao'])
            self.assertEqual(novo_pacote['conteudo']['curriculos'][0]['html'], c['html_validacao'])
            self.assertEqual(novo_pacote['hash_conteudo'], calcular_hash(novo_pacote['conteudo']))
            with self.assertRaises(ValidacaoPendenteError):
                verificar_liberacao(novo_pacote['conteudo'], [], novo_pacote['parecer'])
        self.assertEqual(c, antes)

    def test_proveniencia_alterada_bloqueia_aprovacao(self):
        c = curriculo_ficticio()
        with tempfile.TemporaryDirectory() as pasta:
            caminho = preparar_pacote_validacao([c], pasta=Path(pasta))
            conteudo = json.loads(caminho.read_text(encoding='utf-8'))['conteudo']
            conteudo['curriculos'][0]['dados']['evidencia_populacao']['formacao_numero'] = 99
            self.assertTrue(any('origem da confirmação' in erro for erro in conferir_conteudo(conteudo)))

    def test_csv_conserva_registro_academico_e_resumo_observados(self):
        c = curriculo_ficticio()
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            persistencia._substituir_registros(pasta/'formacao.csv', persistencia.CAMPOS_FORMACAO, 'EGR_0001', c['formacao'])
            persistencia._substituir_registros(pasta/'resumo.csv', persistencia.CAMPOS_RESUMOS, 'EGR_0001',
                                             [{'resumo_curriculo': c['resumo_curriculo']}])
            with (pasta/'formacao.csv').open(encoding='utf-8-sig', newline='') as arquivo:
                registro = next(csv.DictReader(arquivo))
            self.assertEqual(registro['curso'], '')
            self.assertEqual(registro['ano_fim'], '2005')
            self.assertEqual(registro['ano_obtencao'], '2007')
            with (pasta/'resumo.csv').open(encoding='utf-8-sig', newline='') as arquivo:
                self.assertIn('Mestrado em Desenvolvimento Regional, FURB (2005)', next(csv.DictReader(arquivo))['resumo_curriculo'])

    def test_fluxo_individual_e_lote_confirmam_identidade_e_guardam_evidencia(self):
        c = curriculo_ficticio()
        candidato = {'nome': 'Pessoa Fictícia', 'descricao': 'Mestrado pela FURB, Brasil(2005)',
                     'acao_detalhe': "javascript:abreDetalhe('FICTICIO','Pessoa',1,)"}
        leitura = {'aba': {'id': 'BUSCA'}, 'resultados': [candidato], 'html': '''
            <input name="parametrosBusca" value="Pessoa Fictícia"><input name="intCPaginaAtual" value="1">
            <div class="tit_form">Resultado de 1 - 1 de 1 encontrado para: Pessoa Fictícia</div>
            <div class="resultado"><ol><li>Fictício</li></ol></div>'''}
        nomes = ('localizar_aba_busca','preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao','acionar_busca','aguardar_resultados','inspecionar_previa',
                 'abrir_detalhes_candidato','aguardar_detalhes_candidato','aguardar_previa_candidato','confirmar_resumo_candidato',
                 'capturar_ids_curriculos','acionar_abertura_curriculo','aguardar_curriculo_confirmado','fechar_aba_extraida','fechar_previa')
        mocks = {n: Mock() for n in nomes}
        mocks['aguardar_resultados'].return_value = leitura
        mocks['inspecionar_previa'].return_value = resumo_compativel(RESUMO)
        mocks['aguardar_curriculo_confirmado'].return_value = ({'id': 'NOVA'}, c)
        mocks['capturar_ids_curriculos'].return_value = set()
        for egresso in (None, {'nome_busca': 'Pessoa Fictícia','nivel_formacao':'Mestrado','ano_defesa_informado':2003}):
            with self.subTest(egresso=egresso), patch.multiple(fluxo, **mocks), patch('builtins.print'):
                resultado = fluxo.executar_busca_assistida('Pessoa Fictícia', egresso=egresso)
                self.assertEqual(resultado['evidencia_populacao']['fonte_curso'], 'resumo_curriculo')
                self.assertIsNone(resultado['formacao'][0]['curso'])


if __name__ == '__main__':
    unittest.main()
