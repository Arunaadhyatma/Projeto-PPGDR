from copy import deepcopy
import unittest

from coleta.progresso_fila import marcar_nao_localizados
from coleta.fila_coleta import selecionar_lote


class TestNaoLocalizados(unittest.TestCase):
    def setUp(self):
        self.fila = {"candidatos": [
            {"id_fila": f"FICT_{n}", "nome_busca": f"Pessoa Fictícia {n}",
             "nivel_formacao": "Mestrado", "ano_defesa_informado": 2003,
             "status_coleta": "pendente", "observacoes": "Observação anterior"}
            for n in range(3)
        ]}

    def marcar(self, ids=None, **kwargs):
        return marcar_nao_localizados(self.fila, ["FICT_0"] if ids is None else ids,
            data_busca=kwargs.get("data_busca", "2026-01-01"),
            observacao=kwargs.get("observacao", "Busca manual por nome, sem currículo correspondente."))

    def test_registra_data_e_decisao_sem_modificar_original(self):
        original = deepcopy(self.fila)
        nova = self.marcar()
        self.assertEqual(self.fila, original)
        item = nova["candidatos"][0]
        self.assertEqual(item["status_coleta"], "nao_localizado")
        self.assertEqual(item["busca_sem_curriculo"]["data_busca"], "2026-01-01")
        self.assertEqual(item["observacoes"], "Observação anterior")
        self.assertNotIn("id_pesquisa", item)

    def test_exclui_apenas_confirmados_do_proximo_lote(self):
        nova = self.marcar(["FICT_0", "FICT_2"])
        lote = selecionar_lote(nova["candidatos"], nivel="Mestrado", ano=2003)
        self.assertEqual([x["id_fila"] for x in lote], ["FICT_1"])

    def test_bloqueia_coletado_e_associacao_existente(self):
        for campo, valor in [("status_coleta", "coletado"), ("id_pesquisa", "EGR_0001")]:
            with self.subTest(campo=campo):
                item = self.fila["candidatos"][0]
                item[campo] = valor
                with self.assertRaises(ValueError):
                    self.marcar()
                item.pop(campo)
                item["status_coleta"] = "pendente"

    def test_ids_invalidos_rejeitados_sem_mudar_fila(self):
        original = deepcopy(self.fila)
        for ids in [[], ["FICT_0", "FICT_0"], ["FICT_0", "AUSENTE"], [None]]:
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.marcar(ids)
        self.assertEqual(self.fila, original)

    def test_data_invalida_futura_e_observacao_vazia(self):
        for data in ["2026-02-30", "20260101", "2999-01-01", None]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.marcar(data_busca=data)
        with self.assertRaises(ValueError):
            self.marcar(observacao=" ")

    def test_identificador_duplicado_na_fila_bloqueia(self):
        self.fila["candidatos"].append(deepcopy(self.fila["candidatos"][0]))
        with self.assertRaises(ValueError):
            self.marcar()


if __name__ == "__main__":
    unittest.main()
