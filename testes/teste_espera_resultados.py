import unittest
from unittest.mock import patch

from coleta import espera_resultados as fluxo


class TestEsperaResultados(unittest.TestCase):
    def leitura(self, nome='Pessoa Fictícia', quantidade=1, resumo=None):
        itens = ''.join('<li>Pessoa fictícia</li>' for _ in range(quantidade))
        resumo = resumo or f'Resultados de 1 - {quantidade} dos {quantidade} encontrados para: {nome}'
        return {'html':f'''<input name="parametrosBusca" value=" '{nome}'">
            <input name="intCPaginaAtual" value="1">
            <div class="tit_form">{resumo}</div><div class="resultado"><ol>{itens}</ol></div>''',
            'resultados':[{'nome':'Pessoa fictícia'} for _ in range(quantidade)]}

    def test_resultados_de_nome_anterior_nao_sao_aceitos(self):
        self.assertIsNone(fluxo.conferir_resultados_carregados(self.leitura('Outra Pessoa'),'Pessoa Fictícia'))

    def test_acentos_e_espacos_na_consulta(self):
        self.assertIsNotNone(fluxo.conferir_resultados_carregados(self.leitura('  Pessoa   Ficticia '),'Pessoa Fictícia'))

    def test_lista_ainda_incompleta_nao_fica_pronta(self):
        leitura=self.leitura(quantidade=2)
        leitura['resultados'].pop()
        self.assertIsNone(fluxo.conferir_resultados_carregados(leitura,'Pessoa Fictícia'))

    def test_sem_resultado_exige_mensagem_explicita(self):
        leitura=self.leitura(quantidade=0,resumo='Nenhum resultado foi encontrado para: Pessoa Fictícia')
        self.assertEqual(fluxo.conferir_resultados_carregados(leitura,'Pessoa Fictícia')['quantidade'],0)
        leitura['html']=leitura['html'].replace('Nenhum resultado foi encontrado para:', 'Carregando:')
        self.assertIsNone(fluxo.conferir_resultados_carregados(leitura,'Pessoa Fictícia'))

    def test_erro_do_site_nao_significa_ausencia(self):
        leitura=self.leitura();leitura['html']=leitura['html'].replace('<li>Pessoa fictícia</li>','<li>Stale file handle</li>')
        with self.assertRaisesRegex(RuntimeError,'Stale file handle'):
            fluxo.conferir_resultados_carregados(leitura,'Pessoa Fictícia')

    def test_suporta_resumo_singular(self):
        leitura=self.leitura(resumo='Resultado de 1 - 1 de 1 encontrado para: Pessoa Fictícia')
        self.assertEqual(fluxo.conferir_resultados_carregados(leitura,'Pessoa Fictícia')['quantidade'],1)

    def test_espera_sem_acionar_pesquisa_novamente(self):
        nova=self.leitura()
        with patch.object(fluxo,'localizar_resultados_busca',side_effect=[
            fluxo.ResultadosIndisponiveisError(),self.leitura('Outra Pessoa'),nova]), \
             patch.object(fluxo.time,'sleep'),patch('builtins.input',side_effect=AssertionError('Não pedir Enter')), \
             patch('builtins.print'):
            self.assertIs(fluxo.aguardar_resultados('Pessoa Fictícia'),nova)

    def test_ambiguidade_de_abas_interrompe_imediatamente(self):
        with patch.object(fluxo,'localizar_resultados_busca',side_effect=RuntimeError('Mais de uma página')) as ler, \
             patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'Mais de uma'):fluxo.aguardar_resultados('Pessoa Fictícia')
            ler.assert_called_once()

    def test_timeout_nao_pede_enter(self):
        with patch.object(fluxo.time,'monotonic',side_effect=[0,61]),patch('builtins.print'),patch.object(fluxo.aviso_operador,'avisar'), \
             patch('builtins.input',side_effect=AssertionError('Não pedir Enter')):
            with self.assertRaisesRegex(RuntimeError,'prazo'):fluxo.aguardar_resultados('Pessoa Fictícia')


if __name__ == '__main__':
    unittest.main()
