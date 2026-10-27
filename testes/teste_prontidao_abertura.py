import unittest
from unittest.mock import patch

from coleta import busca_lattes as busca
from coleta import curriculo_lote as curriculo


class TestProntidaoAbertura(unittest.TestCase):
    def conferencia(self):
        return {'aba':{'id':'ABA_FICTICIA'},'candidato':{
            'acao_detalhe':"javascript:abreDetalhe('K_FICTICIO','Pessoa',1,)"},
            'detalhes':{'identificador_previa':'K_FICTICIO'}}

    def test_aguarda_previa_e_para_apos_unico_acionamento(self):
        with patch.object(busca,'executar_script_busca',side_effect=[
            {'previa_carregando':True},{'abertura_acionada':True}]) as executar, \
             patch.object(busca.time,'sleep'),patch('builtins.print'):
            self.assertEqual(busca.acionar_abertura_curriculo(self.conferencia()),{'abertura_acionada':True})
            self.assertEqual(executar.call_count,2)

    def test_previa_nao_verificavel_nao_e_retentada(self):
        with patch.object(busca,'executar_script_busca',return_value={'previa_nao_verificavel':True}) as executar, \
             patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'conferir a prévia'):
                busca.acionar_abertura_curriculo(self.conferencia())
            executar.assert_called_once()

    def test_prazo_da_previa_nao_repete_acionamento(self):
        with patch.object(busca,'executar_script_busca',return_value={'previa_carregando':True}) as executar, \
             patch.object(busca.time,'monotonic',side_effect=[0,0,61]), \
             patch.object(busca.time,'sleep'),patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'nenhum clique'):
                busca.acionar_abertura_curriculo(self.conferencia())
            executar.assert_called_once()

    def test_informa_ausencia_de_aba_antes_do_timeout(self):
        with patch.object(curriculo,'localizar_nova_aba_curriculo',return_value=None), \
             patch.object(curriculo.time,'monotonic',side_effect=[0,1,6,121]), \
             patch.object(curriculo.time,'sleep'),patch('builtins.print') as imprimir:
            with self.assertRaises(RuntimeError):
                curriculo.aguardar_curriculo_confirmado(set(),{'nome':'Pessoa Fictícia'})
            mensagens=' '.join(str(c.args[0]) for c in imprimir.call_args_list)
            self.assertIn('Nenhuma nova aba',mensagens)
            self.assertNotIn('Currículo carregado',mensagens)


if __name__ == '__main__':
    unittest.main()
