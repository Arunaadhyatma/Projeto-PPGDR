from testes.populacao_ficticia import formacao_elegivel
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coleta import persistencia_fila as persistencia
from coleta import revisar_lote as revisao
from coleta.validacao import calcular_hash, criar_parecer_pendente
from coleta.validacoes_locais import CAMPOS_LISTAS


class TestPersistenciaFila(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.caminho = self.pasta / 'fila_candidatos_mestrado.json'
        self.fila = {'candidatos': [
            {'id_fila': f'MES_{n:04d}', 'nivel_formacao': 'Mestrado',
             'ano_defesa_informado': 2002, 'nome_busca': 'Pessoa Fictícia',
             'status_coleta': 'pendente'} for n in (1, 2)
        ]}
        self.caminho.write_text(json.dumps(self.fila), encoding='utf-8')
        self.curriculos = [{'id_lattes': '1234567890123456', 'origem_fila': {
            'id_fila': 'MES_0002', 'nivel_formacao': 'Mestrado', 'ano_defesa_informado': 2002}}]
        self.preparados = [{'id_lattes': '1234567890123456', 'id_pesquisa': 'EGR_0001'}]

    def planejar(self, curriculos=None, preparados=None):
        return persistencia.preparar_atualizacao_filas(
            self.curriculos if curriculos is None else curriculos,
            self.preparados if preparados is None else preparados, pasta=self.pasta)

    def test_planejar_nao_grava_e_aplicar_preserva_pulado(self):
        original = self.caminho.read_bytes()
        plano = self.planejar()
        self.assertEqual(self.caminho.read_bytes(), original)
        persistencia.gravar_atualizacao_filas(plano)
        nova = json.loads(self.caminho.read_text(encoding='utf-8'))
        self.assertEqual(nova['candidatos'][0]['status_coleta'], 'pendente')
        self.assertEqual(nova['candidatos'][1]['status_coleta'], 'coletado')
        self.assertEqual(nova['candidatos'][1]['id_pesquisa'], 'EGR_0001')
        self.assertEqual(list(self.pasta.glob('*.tmp')), [])

    def test_alteracao_concorrente_nao_e_sobrescrita(self):
        plano = self.planejar()
        self.caminho.write_text('{"alteracao": true}', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            persistencia.gravar_atualizacao_filas(plano)
        self.assertEqual(json.loads(self.caminho.read_text()), {'alteracao': True})

    def test_sem_origem_nao_exige_arquivo_de_fila(self):
        self.assertEqual(self.planejar([{'id_lattes': '1234567890123456'}], []), [])

    def test_repeticao_nao_regrava_fila(self):
        persistencia.gravar_atualizacao_filas(self.planejar())
        self.assertEqual(self.planejar(), [])

    def test_falha_na_substituicao_preserva_fila_e_remove_temporario(self):
        original = self.caminho.read_bytes()
        with patch.object(persistencia.os, 'replace', side_effect=OSError('falha fictícia')):
            with self.assertRaises(OSError):
                persistencia.gravar_atualizacao_filas(self.planejar())
        self.assertEqual(self.caminho.read_bytes(), original)
        self.assertEqual(list(self.pasta.glob('*.tmp')), [])

    def executar_revisao(self, salvar, respostas):
        dados = {campo: [] for campo in CAMPOS_LISTAS}
        dados.update(self.curriculos[0], resumo_curriculo=None, ultima_atualizacao_lattes=None)
        dados['formacao'] = [formacao_elegivel()]
        conteudo = {'lote_id': 'ficticio', 'curriculos': [{'referencia': 'curriculo_001',
                    'dados': dados, 'html': '<p>Conteúdo fictício.</p>',
                    'contagens': {campo: len(dados[campo]) for campo in CAMPOS_LISTAS}}], 'erros_locais': []}
        hash_conteudo = calcular_hash(conteudo)
        caminho = self.pasta / 'lote_ficticio.json'
        caminho.write_text(json.dumps({'conteudo': conteudo, 'hash_conteudo': hash_conteudo,
                                      'parecer': criar_parecer_pendente()}), encoding='utf-8')
        planejar_original = persistencia.preparar_atualizacao_filas
        with patch('builtins.input', side_effect=respostas), patch('builtins.print'), \
             patch.object(revisao, 'preparar_curriculos', return_value=self.preparados), \
             patch.object(revisao, 'mostrar_resumo'), patch.object(revisao, 'salvar_curriculos', side_effect=salvar), \
             patch.object(revisao, 'preparar_atualizacao_filas', side_effect=lambda c,p: planejar_original(c,p,pasta=self.pasta)):
            revisao.revisar_lote(caminho, hash_conteudo)

    def test_fluxo_s_atualiza_somente_depois_dos_csvs(self):
        def salvar(preparados):
            fila = json.loads(self.caminho.read_text())
            self.assertEqual(fila['candidatos'][1]['status_coleta'], 'pendente')
        self.executar_revisao(salvar, ['a', 'Revisão fictícia.', 's'])
        self.assertEqual(json.loads(self.caminho.read_text())['candidatos'][1]['status_coleta'], 'coletado')

    def test_fluxo_falha_csv_nao_atualiza_fila(self):
        original = self.caminho.read_bytes()
        with self.assertRaises(OSError):
            self.executar_revisao(OSError('falha fictícia'), ['a', 'Revisão fictícia.', 's'])
        self.assertEqual(self.caminho.read_bytes(), original)

    def test_fluxo_n_nao_atualiza_fila(self):
        original = self.caminho.read_bytes()
        self.executar_revisao(AssertionError('Não deve salvar'), ['a', 'Revisão fictícia.', 'n', 's'])
        self.assertEqual(self.caminho.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
