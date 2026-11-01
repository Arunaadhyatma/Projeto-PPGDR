import unittest
from unittest.mock import patch

from coleta import estado_pagina as estado, busca_lattes as busca
from coleta import espera_resultados as espera
from testes import teste_espera_resultados as fixtures
from coleta import nova_consulta, curriculo_lote
from testes import teste_espera_curriculo as fixtures_curriculo


class TestEstadoPagina(unittest.TestCase):
    def test_carregamento_precede_conteudo_antigo(self):
        self.assertEqual(estado.classificar_estado({'documento':'loading','resultados':True}), 'carregando')

    def test_reconhece_cada_estado(self):
        for campo in ('formulario','resultados','resumo','curriculo','captcha'):
            with self.subTest(campo=campo):
                self.assertEqual(estado.classificar_estado({'documento':'complete',campo:True}), campo)

    def test_captcha_visivel_precede_formulario_e_resultados(self):
        self.assertEqual(estado.classificar_estado({'documento':'complete','captcha':True,'resultados':True}), 'captcha')

    def test_documento_desconhecido_nao_autoriza_acao(self):
        self.assertEqual(estado.classificar_estado({'documento':'complete'}), 'desconhecido')

    def test_resumo_visivel_precede_lista_ao_fundo(self):
        self.assertEqual(estado.classificar_estado({'documento':'complete','resumo':True,'resultados':True}), 'resumo')

    def test_leitura_somente_observa(self):
        with patch.object(estado,'executar_script_busca',return_value={'documento':'complete','formulario':True}) as ler:
            self.assertEqual(estado.observar_pagina({}), 'formulario')
        self.assertNotIn('clique_nativo', ler.call_args.kwargs)

    def test_contexto_trocado_nao_significa_clique_perdido(self):
        for valor in ({}, {'rastreado':False}, None):
            with patch.object(estado,'executar_script_busca',return_value=valor):
                self.assertIsNone(estado.conferir_recebimento({}, 'ficticio'))

    def test_recebimento_exige_marcador_da_operacao(self):
        for recebido in (True,False):
            with patch.object(estado,'executar_script_busca',return_value={'rastreado':True,'recebido':recebido}):
                self.assertIs(estado.conferir_recebimento({},'ficticio'), recebido)


class TestRecuperacaoBuscar(unittest.TestCase):
    def executar(self, respostas, recebido=True):
        with patch.object(busca,'executar_script_busca',side_effect=respostas) as acionar, \
             patch.object(estado,'conferir_recebimento',return_value=recebido) as ler, \
             patch.object(busca.time,'sleep'), patch('builtins.print'):
            resultado=busca.acionar_busca({},'Pessoa Fictícia')
        return resultado, acionar, ler

    def test_espera_prontidao_sem_emitir_clique_antes(self):
        r,a,_=self.executar([{'pagina_preparando':True},{'abertura_acionada':True,'rastrear_clique':True}])
        self.assertTrue(r['acionado']); self.assertEqual(a.call_count,2)

    def test_clique_recebido_nao_e_repetido(self):
        _,a,l=self.executar([{'abertura_acionada':True,'rastrear_clique':True}])
        a.assert_called_once(); l.assert_called_once()

    def test_sem_recebimento_documentado_permite_uma_recuperacao(self):
        r,a,l=self.executar([{'abertura_acionada':True,'rastrear_clique':True},
                            {'abertura_acionada':True}], recebido=False)
        self.assertTrue(r['acionado']);self.assertEqual(a.call_count,2);self.assertEqual(l.call_count,2)

    def test_segunda_falha_interrompe_sem_terceiro_clique(self):
        with patch.object(busca,'executar_script_busca',return_value={'abertura_acionada':True,'rastrear_clique':True}) as clicar, \
             patch.object(estado,'conferir_recebimento',return_value=False), \
             patch.object(busca.time,'sleep'),patch('builtins.print'),self.assertRaises(estado.EstadoColetaError):
            busca.acionar_busca({},'Pessoa Fictícia')
        self.assertEqual(clicar.call_count,2)

    def test_navegacao_apos_clique_nao_provoca_repeticao(self):
        _,a,_=self.executar([{'abertura_acionada':True,'rastrear_clique':True}], recebido=None)
        a.assert_called_once()

    def test_erro_na_observacao_nao_provoca_repeticao(self):
        with patch.object(busca,'executar_script_busca',return_value={'abertura_acionada':True,'rastrear_clique':True}) as clicar, \
             patch.object(estado,'conferir_recebimento',side_effect=TimeoutError),patch('builtins.print'):
            self.assertTrue(busca.acionar_busca({},'Pessoa Fictícia')['acionado'])
        clicar.assert_called_once()

    def test_clique_tardio_recebido_cancela_recuperacao(self):
        r,a,_=self.executar([{'abertura_acionada':True,'rastrear_clique':True},{'clique_ja_recebido':True}], recebido=False)
        self.assertTrue(r['acionamento_incerto']);self.assertEqual(a.call_count,2)

    def test_contexto_mudou_antes_da_recuperacao_nao_clica(self):
        r,_,_=self.executar([{'abertura_acionada':True,'rastrear_clique':True},{'estado_incerto':True}], recebido=False)
        self.assertTrue(r['acionamento_incerto'])

    def test_timeout_de_prontidao_e_controlado(self):
        with patch.object(busca.time,'monotonic',side_effect=[0,31]),patch.object(busca,'executar_script_busca') as acionar:
            with self.assertRaisesRegex(estado.EstadoColetaError,'pronta'):
                busca.acionar_busca({},'Pessoa Fictícia')
        acionar.assert_not_called()


class TestObservacaoEspera(unittest.TestCase):
    def test_transicao_antes_da_proxima_busca_e_observada_sem_clique(self):
        with patch.object(nova_consulta,'localizar_pagina_busca',side_effect=[
            nova_consulta.PaginaEmTransicaoError(), ({'id':'ficticio'},'formulario')]), \
             patch.object(nova_consulta,'executar_script_busca') as clicar, \
             patch.object(nova_consulta.time,'sleep'),patch('builtins.print'):
            self.assertEqual(nova_consulta.preparar_nova_consulta(), {'id':'ficticio'})
        clicar.assert_not_called()

    def test_timeout_de_leitura_do_curriculo_nao_reabre_aba(self):
        fixture=fixtures_curriculo.TestEsperaCurriculo();fixture.setUp()
        with patch.object(curriculo_lote,'localizar_nova_aba_curriculo',return_value=fixture.aba), \
             patch.object(curriculo_lote,'ler_html_aba',side_effect=[TimeoutError(),fixture.documento]) as ler, \
             patch.object(curriculo_lote.time,'sleep'),patch('builtins.print'):
            _,dados=curriculo_lote.aguardar_curriculo_confirmado(set(),fixture.candidato)
        self.assertEqual(dados['id_lattes'],'1234567890123456');self.assertEqual(ler.call_count,2)

    def test_formulario_persistente_segue_para_resultados_sem_novo_clique(self):
        leitura=fixtures.TestEsperaResultados().leitura()
        with patch.object(espera,'localizar_resultados_busca',side_effect=[espera.ResultadosIndisponiveisError(),leitura]), \
             patch.object(espera,'observar_pagina',return_value='formulario') as observar, \
             patch.object(espera.time,'sleep'),patch('builtins.print'):
            self.assertIs(espera.aguardar_resultados('Pessoa Fictícia',aba_busca={}),leitura)
        observar.assert_called_once()

    def test_captcha_e_observado_sem_resolucao_automatica(self):
        leitura=fixtures.TestEsperaResultados().leitura()
        with patch.object(espera,'localizar_resultados_busca',side_effect=[espera.ResultadosIndisponiveisError(),leitura]), \
             patch.object(espera,'observar_pagina',return_value='captcha'),patch.object(espera.time,'sleep'),patch.object(espera.aviso_operador,'avisar'),patch('builtins.print') as saida:
            espera.aguardar_resultados('Pessoa Fictícia',aba_busca={})
        self.assertTrue(any('manualmente' in str(c) for c in saida.call_args_list))


if __name__=='__main__':unittest.main()
