from copy import deepcopy
import unittest
from unittest.mock import Mock, patch

from coleta import paginacao_busca as fluxo


class TestDescricaoPaginaUnica(unittest.TestCase):
    def setUp(self):
        self.nome = 'Pessoa Fictícia'
        self.primeiro = {'nome': self.nome,
            'descricao': 'Mestrado em Desenvolvimento Regional pela Fundação Universidade Regional de Blumenau, Brasil(2005)',
            'acao_detalhe': "javascript:abreDetalhe('FICTICIO_1','Pessoa',1,)"}
        self.segundo = {'nome': self.nome,
            'descricao': 'Doutorado em Outra Área pela Universidade Fictícia, Brasil(2016)',
            'acao_detalhe': "javascript:abreDetalhe('FICTICIO_2','Pessoa',1,)"}
        self.egresso = {'nome_busca': self.nome, 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2003}
        self.leitura = {'aba': {'id': 'ABA_FICTICIA'}, 'resultados': [self.primeiro, self.segundo],
            'html': '''<input name="parametrosBusca" value="Pessoa Fictícia">
                <input name="intCPaginaAtual" value="1">
                <div class="tit_form">Resultados de 1 - 2 dos 2 encontrados para: Pessoa Fictícia</div>
                <div class="resultado"><ol><li>Fictício 1</li><li>Fictício 2</li></ol></div>'''}

    def selecionar(self, *, egresso=None, manual=None):
        manual = manual or Mock(side_effect=AssertionError('Não deve pedir seleção'))
        with patch('builtins.print'), patch.object(fluxo, 'navegar_pagina', side_effect=AssertionError('Uma página')):
            return fluxo.selecionar_com_paginacao(self.leitura, self.nome, selecionar=manual, egresso=egresso)

    def test_busca_individual_escolhe_mestrado_entre_dois_homonimos(self):
        original = deepcopy(self.leitura)
        leitura, candidato = self.selecionar()
        self.assertEqual(candidato, self.primeiro)
        self.assertEqual(self.leitura, original)
        self.assertNotIn('selecao_automatica', leitura)  # Sem fila, mantém confirmação do resumo.

    def test_lote_ignora_ano_da_descricao_e_confere_periodo_no_curriculo(self):
        leitura, candidato = self.selecionar(egresso=self.egresso)
        self.assertEqual(candidato, self.primeiro)
        self.assertEqual(leitura['selecao_automatica']['criterios']['ano_conclusao'], 2003)

    def test_sem_campo_oculto_tambem_reconhece_pagina_completa(self):
        self.leitura['html'] = self.leitura['html'].replace('<input name="intCPaginaAtual" value="1">', '')
        self.assertEqual(self.selecionar()[1], self.primeiro)

    def test_dois_mestrados_compativeis_mantem_escolha_manual(self):
        self.segundo['descricao'] = self.primeiro['descricao']
        manual = Mock(side_effect=lambda leitura, nome: leitura['resultados'][1])
        leitura, candidato = self.selecionar(manual=manual, egresso=self.egresso)
        manual.assert_called_once()
        self.assertEqual(candidato, self.segundo)
        self.assertNotIn('selecao_automatica', leitura)

    def test_pagina_incompleta_nao_seleciona_automaticamente(self):
        self.leitura['html'] = self.leitura['html'].replace('dos 2 encontrados', 'dos 15 encontrados')
        manual = Mock(return_value=None)
        leitura, candidato = self.selecionar(manual=manual, egresso=self.egresso)
        manual.assert_called_once()
        self.assertIsNone(candidato)
        self.assertNotIn('selecao_automatica', leitura)

    def test_sem_evidencia_de_mestrado_mantem_conferencia_manual(self):
        self.primeiro['descricao'] = self.segundo['descricao']
        manual = Mock(return_value=None)
        self.assertIsNone(self.selecionar(manual=manual)[1])
        manual.assert_called_once()

    def test_formacao_compativel_com_nome_parcial_tem_prioridade_sobre_nome_exato(self):
        self.primeiro['nome'] += ' Silva'
        manual = Mock(side_effect=lambda leitura, nome: leitura['resultados'][0])
        leitura, candidato = self.selecionar(manual=manual, egresso=self.egresso)
        self.assertEqual(candidato, self.primeiro)
        self.assertNotIn('selecao_automatica', leitura)
        manual.assert_not_called()  # Abre direto o resumo para confirmação posterior.


if __name__ == '__main__':
    unittest.main()
