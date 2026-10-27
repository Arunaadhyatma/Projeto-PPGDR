import unittest
from copy import deepcopy

from coleta.progresso_fila import marcar_coletados
from coleta.fila_coleta import selecionar_lote


class TestProgressoFila(unittest.TestCase):
    def setUp(self):
        self.fila = {"versao": 1, "candidatos": [
            {"id_fila": f"MES_{n:04d}", "nivel_formacao": "Mestrado",
             "ano_defesa_informado": 2002, "nome_busca": "Pessoa Fictícia",
             "status_coleta": "pendente", "observacoes": ["Observação fictícia"]}
            for n in (1, 2)
        ]}
        self.confirmacao = {"id_fila": "MES_0002", "nivel_formacao": "Mestrado",
                            "ano_defesa_informado": 2002, "id_pesquisa": "EGR_0010"}

    def test_marca_somente_confirmado_e_preserva_original(self):
        original = deepcopy(self.fila)
        nova = marcar_coletados(self.fila, [self.confirmacao])
        self.assertEqual(self.fila, original)
        self.assertEqual(nova['candidatos'][0], original['candidatos'][0])
        self.assertEqual(nova['candidatos'][1]['status_coleta'], 'coletado')
        self.assertEqual(nova['candidatos'][1]['id_pesquisa'], 'EGR_0010')
        self.assertEqual(nova['candidatos'][1]['observacoes'], ['Observação fictícia'])

    def test_proxima_selecao_exclui_coletado_e_mantem_pulado(self):
        nova = marcar_coletados(self.fila, [self.confirmacao])
        pendentes = selecionar_lote(nova['candidatos'], nivel='Mestrado', ano=2002)
        self.assertEqual([r['id_fila'] for r in pendentes], ['MES_0001'])

    def test_repetir_mesma_confirmacao_e_idempotente(self):
        nova = marcar_coletados(self.fila, [self.confirmacao])
        self.assertEqual(marcar_coletados(nova, [self.confirmacao]), nova)

    def test_sem_confirmacao_nao_marca_por_nome(self):
        self.assertEqual(marcar_coletados(self.fila, []), self.fila)

    def test_rejeita_conflito_de_id_pesquisa(self):
        nova = marcar_coletados(self.fila, [self.confirmacao])
        with self.assertRaises(ValueError):
            marcar_coletados(nova, [{**self.confirmacao, 'id_pesquisa': 'EGR_0099'}])

    def test_rejeita_origem_incompativel_sem_mutar_fila(self):
        original = deepcopy(self.fila)
        for alteracao in ({'id_fila': 'MES_9999'}, {'nivel_formacao': 'Doutorado'},
                           {'ano_defesa_informado': 2003}, {'id_pesquisa': '1234567890123456'}):
            with self.subTest(alteracao=alteracao), self.assertRaises(ValueError):
                marcar_coletados(self.fila, [{**self.confirmacao, **alteracao}])
        self.assertEqual(self.fila, original)

    def test_rejeita_ids_repetidos_na_fila(self):
        self.fila['candidatos'][0]['id_fila'] = 'MES_0002'
        with self.assertRaises(ValueError):
            marcar_coletados(self.fila, [self.confirmacao])

    def test_nao_libera_candidato_aguardando_conferencia(self):
        self.fila['candidatos'][1]['status_coleta'] = 'aguardando_conferencia'
        with self.assertRaises(ValueError):
            marcar_coletados(self.fila, [self.confirmacao])


if __name__ == '__main__':
    unittest.main()
