from copy import deepcopy
import unittest
from unittest.mock import Mock, call, patch

from coleta import previa_candidato as previa
from coleta import busca_lattes as navegador
from coleta import paginacao_busca as paginas
from coleta.procurar_candidato import procurar_candidato
from coleta.estado_pagina import EstadoColetaError
from coleta import busca_assistida as fluxo
from coleta.populacao import ForaDaPopulacaoError
from coleta.verificacao_candidatos import SelecaoPendenteError
from testes.populacao_ficticia import formacao_elegivel


class TestFormacaoPrevia(unittest.TestCase):
    def test_reconhece_declaracoes_de_titulacao_e_aliases_furb(self):
        textos = [
            'Mestre em Desenvolvimento Regional pela Universidade Regional de Blumenau.',
            'É mestra em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau (FURB).',
            'Possui mestrado em Desenvolvimento Regional pela FURB, em 2005.',
            'É Mestre (2005) em Desenvolvimento Regional pela Universidade Regional de Blumenau.',
            ' MESTRE em   Desenvolvimento Regional pela Universidade Regional de Blumenau ',
        ]
        for texto in textos:
            with self.subTest(texto=texto):
                self.assertTrue(previa.resumo_compativel(texto))

    def test_nao_cruza_titulacao_e_instituicao_de_trechos_diferentes(self):
        textos = [
            'Mestre em Desenvolvimento Regional pela Universidade Fictícia. Professor da FURB.',
            'Mestre em Administração pela FURB. Pesquisa Desenvolvimento Regional.',
            'Doutor em Desenvolvimento Regional pela Universidade Regional de Blumenau.',
            'Professor no Mestrado em Desenvolvimento Regional pela FURB.',
            'Não possui mestrado em Desenvolvimento Regional pela FURB.',
            'Pretende realizar mestrado em Desenvolvimento Regional pela FURB.',
            'Mestre em Desenvolvimento Regional e Meio Ambiente pela FURB.',
            'Mestre em Desenvolvimento Regional pela Universidade Regional de Blumenau Fictícia.',
            '',
        ]
        for texto in textos:
            with self.subTest(texto=texto):
                self.assertFalse(previa.resumo_compativel(texto))


def pagina(n=1, *, singular=False):
    qtd = 1 if singular else 2
    resultados = [{'nome': 'Pessoa Fictícia', 'descricao': 'Doutorado em Outra Área pela Universidade Fictícia, Brasil(2016)',
                   'acao_detalhe': f"javascript:abreDetalhe('A{n}_{i}','Pessoa',1,)"} for i in range(qtd)]
    resumo = ('Resultado de 1 - 1 de 1 encontrado para: Pessoa Fictícia' if singular else
              f'Resultados de {(n-1)*2+1} - {n*2} dos 4 encontrados para: Pessoa Fictícia')
    controles = '' if singular else '<div class="paginacao">' + ''.join(
        f'<a data-role="paginacao" onclick="submeterPaginacao({(i-1)*2}, 2)">{i}</a>' for i in (1, 2)) + '</div>'
    html = (f'<input name="parametrosBusca" value="Pessoa Fictícia"><input name="intCPaginaAtual" value="1">'
            f'<div class="tit_form">{resumo}</div>{controles}<div class="resultado"><ol>' +
            '<li>Fictício</li>' * qtd + '</ol></div>')
    return {'resultados': resultados, 'html': html, 'aba': {'id': 'BUSCA_FICTICIA'}}


class TestVarreduraComPrevia(unittest.TestCase):
    def setUp(self):
        self.paginas = {n: pagina(n) for n in (1, 2)}
        self.egresso = {'nome_busca': 'Pessoa Fictícia', 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2003}

    def procurar(self, conferir, selecionar=None):
        with patch('builtins.print'):
            return procurar_candidato(self.paginas[1], 'Pessoa Fictícia',
                navegar=lambda _, n: self.paginas[n], selecionar=selecionar or Mock(side_effect=AssertionError),
                egresso=self.egresso, conferir_previa=conferir)

    def test_encontra_mestrado_na_previa_da_segunda_pagina(self):
        conferir = Mock(side_effect=lambda l, c: c['acao_detalhe'] == self.paginas[2]['resultados'][0]['acao_detalhe'])
        leitura, escolhido = self.procurar(conferir)
        self.assertEqual(conferir.call_count, 4)
        self.assertEqual(escolhido, self.paginas[2]['resultados'][0])
        self.assertEqual(leitura['selecao_automatica']['criterios']['ano_conclusao'], 2003)

    def test_homonimo_confirmado_na_previa_impede_selecao_unica_da_descricao(self):
        self.paginas[1]['resultados'][0]['descricao'] = 'Mestrado em Desenvolvimento Regional pela FURB, Brasil(2005)'
        conferir = Mock(side_effect=lambda l, c: c['acao_detalhe'] == self.paginas[2]['resultados'][0]['acao_detalhe'])
        manual = Mock(side_effect=lambda l, n: l['resultados'][1])
        leitura, escolhido = self.procurar(conferir, manual)
        self.assertEqual(conferir.call_count, 3)
        self.assertEqual(len(manual.call_args.args[0]['resultados']), 2)
        self.assertNotIn('selecao_automatica', leitura)
        self.assertEqual(escolhido, self.paginas[2]['resultados'][0])

    def test_nome_parcial_tambem_consulta_previa_em_todas_as_paginas(self):
        for p in self.paginas.values():
            p['resultados'][1]['nome'] += ' Silva'
        conferir = Mock(side_effect=[False, False, False, True])
        leitura, escolhido = self.procurar(conferir)
        self.assertEqual(conferir.call_count, 4)
        self.assertEqual(escolhido, self.paginas[2]['resultados'][1])
        self.assertNotIn('selecao_automatica', leitura)

    def test_falha_de_leitura_nao_e_interpretada_como_ausencia_de_mestrado(self):
        conferir = Mock(side_effect=RuntimeError('Pré-resumo indisponível'))
        with self.assertRaises(RuntimeError):
            self.procurar(conferir)
        conferir.assert_called_once()

    def test_sem_mencao_nas_previas_preserva_escolha_manual(self):
        manual = Mock(return_value=None)
        _, escolhido = self.procurar(Mock(return_value=False), manual)
        manual.assert_called_once()
        self.assertIsNone(escolhido)

    def test_unico_resultado_singular_tambem_consulta_previa(self):
        leitura = pagina(singular=True)
        conferir = Mock(return_value=True)
        with patch('builtins.print'), patch.object(paginas, 'navegar_pagina', side_effect=AssertionError):
            atual, escolhido = paginas.selecionar_com_paginacao(leitura, 'Pessoa Fictícia',
                selecionar=Mock(side_effect=AssertionError), egresso=self.egresso, conferir_previa=conferir)
        conferir.assert_called_once_with(leitura, leitura['resultados'][0])
        self.assertEqual(escolhido, leitura['resultados'][0])
        self.assertIn('selecao_automatica', atual)

    def test_previa_sem_mestrado_nao_descarta_nome_exato_unico(self):
        leitura = pagina(singular=True)
        with patch('builtins.print'):
            atual, escolhido = paginas.selecionar_com_paginacao(leitura, 'Pessoa Fictícia',
                selecionar=Mock(side_effect=AssertionError), egresso=self.egresso, conferir_previa=Mock(return_value=False))
        self.assertEqual(escolhido, leitura['resultados'][0])
        self.assertNotIn('selecao_automatica', atual)


class TestOperacaoPrevia(unittest.TestCase):
    def setUp(self):
        self.leitura = pagina(singular=True)
        self.candidato = self.leitura['resultados'][0]
        self.conferencia = {'aba': self.leitura['aba'], 'candidato': self.candidato,
                            'detalhes': {'identificador_previa': 'A1_0'}}

    def test_inspeciona_fecha_painel_e_nao_abre_curriculo_completo(self):
        ordem = Mock()
        abrir, aguardar, ler, fechar = [Mock() for _ in range(4)]
        aguardar.return_value = self.conferencia
        ler.return_value = 'Mestre em Desenvolvimento Regional pela Universidade Regional de Blumenau.'
        for nome, mock in (('abrir', abrir), ('aguardar', aguardar), ('ler', ler), ('fechar', fechar)):
            ordem.attach_mock(mock, nome)
        with patch.multiple(previa, abrir_detalhes_candidato=abrir, aguardar_detalhes_candidato=aguardar,
                            ler_resumo_previa=ler, fechar_previa=fechar), \
             patch.object(navegador, 'acionar_abertura_curriculo') as abrir_cv:
            self.assertTrue(previa.inspecionar_previa(self.leitura, self.candidato))
        self.assertEqual(ordem.mock_calls, [call.abrir(self.leitura, self.candidato),
            call.aguardar(self.leitura, self.candidato), call.ler(self.conferencia), call.fechar(self.leitura, self.candidato)])
        abrir_cv.assert_not_called()

    def test_fecha_painel_mesmo_apos_falha_na_leitura(self):
        with patch.object(previa, 'abrir_detalhes_candidato'), \
             patch.object(previa, 'aguardar_detalhes_candidato', return_value=self.conferencia), \
             patch.object(previa, 'ler_resumo_previa', side_effect=RuntimeError), \
             patch.object(previa, 'fechar_previa') as fechar:
            with self.assertRaises(RuntimeError):
                previa.inspecionar_previa(self.leitura, self.candidato)
        fechar.assert_called_once()

    def test_painel_de_outro_candidato_bloqueia_leitura(self):
        with patch.object(previa, 'abrir_detalhes_candidato'), \
             patch.object(previa, 'aguardar_detalhes_candidato', side_effect=RuntimeError('Identidade divergente')), \
             patch.object(previa, 'ler_resumo_previa') as ler:
            with self.assertRaises(RuntimeError):
                previa.inspecionar_previa(self.leitura, self.candidato)
        ler.assert_not_called()

    def test_leitura_aguarda_iframe_sem_clique_de_abertura(self):
        texto = 'Mestre em Desenvolvimento Regional pela FURB.'
        with patch.object(navegador, 'executar_script_busca', side_effect=[
            {'previa_carregando': True}, {'previa_pronta': True, 'texto_previa': texto}]) as executar, \
             patch.object(navegador.time, 'sleep'), patch('builtins.print'):
            self.assertEqual(navegador.ler_resumo_previa(self.conferencia), texto)
        self.assertEqual(executar.call_count, 2)
        self.assertTrue(all('clique_nativo' not in c.kwargs for c in executar.call_args_list))

    def test_fechamento_com_resposta_perdida_apenas_observa(self):
        with patch.object(previa, 'conferir_detalhes_candidato', return_value=self.conferencia), \
             patch.object(previa, 'executar_script_busca', side_effect=[RuntimeError(), {'fechado': True}]) as executar, \
             patch.object(previa, 'ler_resultados_busca', return_value=self.leitura):
            previa.fechar_previa(self.leitura, self.candidato)
        self.assertEqual(executar.call_count, 2)
        self.assertNotEqual(executar.call_args_list[0].args[1], executar.call_args_list[1].args[1])

    def test_fechamento_nao_confirmado_interrompe_varredura(self):
        with patch.object(previa, 'conferir_detalhes_candidato', return_value=self.conferencia), \
             patch.object(previa, 'executar_script_busca', side_effect=[{'fechamento_solicitado': True}, {'fechado': False}]) as executar, \
             patch.object(previa.time, 'monotonic', side_effect=[0, 0, 16]), patch.object(previa.time, 'sleep'):
            with self.assertRaises(EstadoColetaError):
                previa.fechar_previa(self.leitura, self.candidato)
        self.assertEqual(executar.call_count, 2)


class TestFluxoFormacaoPrevia(unittest.TestCase):
    def executar(self, *, elegivel=True):
        leitura = pagina(singular=True)
        egresso = {'nome_busca': 'Pessoa Fictícia', 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2003}
        formacao = formacao_elegivel()
        if not elegivel:
            formacao['curso'] = 'Curso Fictício Fora da População'
        curriculo = {'id_lattes': '1234567890123456', 'formacao': [formacao], 'html_validacao': 'Fictício'}
        nomes = ('localizar_aba_busca', 'preencher_nome_busca','definir_filtro_formacao','conferir_filtro_formacao', 'acionar_busca', 'aguardar_resultados',
                 'inspecionar_previa', 'abrir_detalhes_candidato', 'aguardar_detalhes_candidato',
                 'aguardar_previa_candidato', 'confirmar_resumo_candidato', 'capturar_ids_curriculos',
                 'acionar_abertura_curriculo', 'aguardar_curriculo_confirmado', 'fechar_aba_extraida', 'fechar_previa')
        mocks = {nome: Mock() for nome in nomes}
        mocks['aguardar_resultados'].return_value = leitura
        mocks['inspecionar_previa'].return_value = True
        mocks['confirmar_resumo_candidato'].side_effect = AssertionError('Formação será conferida no currículo')
        mocks['capturar_ids_curriculos'].return_value = {'ANTIGA'}
        mocks['aguardar_curriculo_confirmado'].return_value = ({'id': 'NOVA'}, curriculo)
        with patch.multiple(fluxo, **mocks), patch('builtins.print'):
            if elegivel:
                resultado = fluxo.executar_busca_assistida('Pessoa Fictícia', egresso=egresso)
            else:
                # Uma só variação do filtro: este teste trata de uma única consulta.
                with self.assertRaises(SelecaoPendenteError):
                    fluxo.executar_busca_assistida('Pessoa Fictícia', egresso=egresso,
                                                   instituicoes=('Universidade Regional de Blumenau',))
                resultado = None
        mocks['inspecionar_previa'].assert_called_once_with(leitura, leitura['resultados'][0])
        mocks['fechar_aba_extraida'].assert_called_once()
        return resultado

    def test_previa_positiva_prossegue_e_confirma_formacao_no_curriculo(self):
        resultado = self.executar()
        self.assertTrue(resultado['selecao_automatica']['formacao_confirmada_no_curriculo'])

    def test_previa_positiva_nao_substitui_formacao_do_curriculo(self):
        self.assertIsNone(self.executar(elegivel=False))


if __name__ == '__main__':
    unittest.main()
