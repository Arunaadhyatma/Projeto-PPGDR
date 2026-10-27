import json
import unittest
from unittest.mock import Mock, patch

from coleta import curriculo_lote as fluxo
from coleta import cdp_lattes as cdp


class TestEsperaCurriculo(unittest.TestCase):
    def setUp(self):
        self.aba = {'id':'ABA_NOVA','type':'page','url':'https://lattes.cnpq.br/1234567890123456'}
        self.candidato = {'nome':'Pessoa Fictícia'}
        self.html = '''<html><body><h2 class="nome">Pessoa Fictícia</h2>
          <p>ID Lattes: 1234567890123456</p>
          <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell"></div>
          </body></html>'''
        self.documento = {'estado':'complete','url':self.aba['url'],'html':self.html}

    def test_espera_nova_aba_e_documento_completo_sem_enter(self):
        with patch.object(fluxo,'localizar_nova_aba_curriculo',side_effect=[None,self.aba,self.aba]), \
             patch.object(fluxo,'ler_html_aba',side_effect=[{**self.documento,'estado':'loading'},self.documento]) as ler, \
             patch.object(fluxo.time,'sleep'),patch('builtins.print'), \
             patch('builtins.input',side_effect=AssertionError('Não pedir Enter')):
            aba,curriculo=fluxo.aguardar_curriculo_confirmado({'ANTIGA'},self.candidato)
            self.assertEqual(aba['id'],'ABA_NOVA')
            self.assertEqual(curriculo['html_validacao'],self.html)
            self.assertEqual(ler.call_count,2)  # Não relê ao extrair o snapshot completo.

    def test_captcha_aguarda_sem_tentar_resolver(self):
        with patch.object(fluxo,'localizar_nova_aba_curriculo',return_value=self.aba), \
             patch.object(fluxo,'ler_html_aba',side_effect=[{**self.documento,'html':'<p>CAPTCHA manual</p>'},self.documento]), \
             patch.object(fluxo.time,'sleep'),patch('builtins.print'):
            _,curriculo=fluxo.aguardar_curriculo_confirmado(set(),self.candidato)
            self.assertEqual(curriculo['id_lattes'],'1234567890123456')

    def test_nome_divergente_interrompe_sem_repetir_extracao(self):
        with patch.object(fluxo,'localizar_nova_aba_curriculo',return_value=self.aba), \
             patch.object(fluxo,'ler_html_aba',return_value=self.documento) as ler,patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'nome do currículo difere'):
                fluxo.aguardar_curriculo_confirmado(set(),{'nome':'Outra Pessoa'})
            ler.assert_called_once()

    def test_multiplas_abas_novas_nao_sao_escolhidas_automaticamente(self):
        with patch.object(fluxo,'localizar_nova_aba_curriculo',side_effect=RuntimeError('Mais de uma aba')), \
             patch.object(fluxo,'ler_html_aba') as ler,patch('builtins.print'):
            with self.assertRaises(RuntimeError):fluxo.aguardar_curriculo_confirmado(set(),self.candidato)
            ler.assert_not_called()

    def test_timeout_nao_fecha_aba(self):
        with patch.object(fluxo.time,'monotonic',side_effect=[0,121]),patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'não foi fechada'):
                fluxo.aguardar_curriculo_confirmado(set(),self.candidato)


class TestSnapshotDocumento(unittest.TestCase):
    def test_le_estado_url_e_html_em_um_comando_e_fecha_socket(self):
        snapshot={'estado':'complete','url':'https://lattes.cnpq.br/1234567890123456','html':'<html>Fictício</html>'}
        conexao=Mock()
        conexao.recv.return_value=json.dumps({'id':1,'result':{'result':{'value':snapshot}}})
        aba={'webSocketDebuggerUrl':'ws://127.0.0.1:9222/devtools/page/FICTICIA'}
        with patch.object(cdp,'create_connection',return_value=conexao):
            self.assertEqual(cdp.ler_html_aba(aba,incluir_estado=True),snapshot)
        comando=json.loads(conexao.send.call_args.args[0])
        self.assertEqual(comando['method'],'Runtime.evaluate')
        self.assertTrue(comando['params']['returnByValue'])
        self.assertIn('document.readyState',comando['params']['expression'])
        conexao.close.assert_called_once()

    def test_estado_invalido_fecha_socket_e_interrompe(self):
        conexao=Mock()
        conexao.recv.return_value=json.dumps({'id':1,'result':{'result':{'value':{}}}})
        with patch.object(cdp,'create_connection',return_value=conexao):
            with self.assertRaises(RuntimeError):
                cdp.ler_html_aba({'webSocketDebuggerUrl':'ws://127.0.0.1:9222/devtools/page/FICTICIA'},incluir_estado=True)
        conexao.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
