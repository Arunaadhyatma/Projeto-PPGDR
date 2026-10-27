import unittest
from unittest.mock import MagicMock, patch

from coleta import fechar_curriculo as fluxo


class TestFecharCurriculo(unittest.TestCase):
    def setUp(self):
        self.aba = {'id':'NOVA_FICTICIA', 'type':'page', 'url':'http://lattes.cnpq.br/1234567890123456'}
        self.curriculo = {'id_lattes':'1234567890123456', 'html_validacao':'<p>HTML fictício</p>'}

    def test_fecha_somente_id_novo_e_confirma_desaparecimento(self):
        outra = {**self.aba, 'id':'ANTIGA'}
        with patch.object(fluxo,'listar_abas',side_effect=[[outra,self.aba],[outra]]), \
             patch.object(fluxo,'build_opener') as abrir:
            fluxo.fechar_aba_extraida(self.aba, {'ANTIGA'}, self.curriculo)
            self.assertEqual(abrir.return_value.open.call_args.args[0],
                             fluxo.ENDPOINT+'/json/close/NOVA_FICTICIA')
            abrir.return_value.open.assert_called_once()

    def test_bloqueia_aba_preexistente(self):
        with patch.object(fluxo,'build_opener') as abrir:
            with self.assertRaises(ValueError):fluxo.fechar_aba_extraida(self.aba, {'NOVA_FICTICIA'}, self.curriculo)
            abrir.assert_not_called()

    def test_bloqueia_sem_html_preservado(self):
        with self.assertRaises(ValueError):fluxo.fechar_aba_extraida(self.aba, set(), {})

    def test_bloqueia_aba_que_virou_pagina_de_busca(self):
        alterada={**self.aba, 'url':'http://buscatextual.cnpq.br/buscatextual/busca.do'}
        with patch.object(fluxo,'listar_abas',return_value=[alterada]),patch.object(fluxo,'build_opener') as abrir:
            with self.assertRaises(RuntimeError):fluxo.fechar_aba_extraida(self.aba,set(),self.curriculo)
            abrir.assert_not_called()

    def test_aba_ja_fechada_nao_repete_acao(self):
        with patch.object(fluxo,'listar_abas',return_value=[]),patch.object(fluxo,'build_opener') as abrir:
            fluxo.fechar_aba_extraida(self.aba,set(),self.curriculo)
            abrir.assert_not_called()

    def test_timeout_nao_repete_fechamento(self):
        with patch.object(fluxo,'listar_abas',return_value=[self.aba]), \
             patch.object(fluxo,'build_opener') as abrir, \
             patch.object(fluxo.time,'monotonic',side_effect=[0,6]):
            with self.assertRaises(RuntimeError):fluxo.fechar_aba_extraida(self.aba,set(),self.curriculo)
            abrir.return_value.open.assert_called_once()


if __name__ == '__main__':
    unittest.main()
