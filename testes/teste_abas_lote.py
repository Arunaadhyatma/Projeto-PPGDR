import unittest
from unittest.mock import patch

from coleta import abas_lote


class TestAbasLote(unittest.TestCase):

    def setUp(self):
        self.antiga = {"id": "aba_antiga"}
        self.nova = {"id": "aba_nova"}

    def test_captura_ids_das_abas_existentes(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[self.antiga, self.nova],
        ):
            ids = abas_lote.capturar_ids_curriculos()

        self.assertEqual(ids, {"aba_antiga", "aba_nova"})

    def test_localiza_nova_aba_independentemente_da_ordem(self):
        for abas in (
            [self.antiga, self.nova],
            [self.nova, self.antiga],
        ):
            with self.subTest(abas=abas):
                with patch.object(
                    abas_lote,
                    "listar_abas_curriculos",
                    return_value=abas,
                ):
                    encontrada = (
                        abas_lote.localizar_nova_aba_curriculo(
                            {"aba_antiga"}
                        )
                    )

                self.assertEqual(encontrada, self.nova)

    def test_retorna_none_quando_nao_ha_aba_nova(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[self.antiga],
        ):
            encontrada = abas_lote.localizar_nova_aba_curriculo(
                {"aba_antiga"}
            )

        self.assertIsNone(encontrada)

    def test_rejeita_multiplas_abas_novas(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[
                self.antiga,
                self.nova,
                {"id": "outra_aba_nova"},
            ],
        ):
            with self.assertRaises(RuntimeError):
                abas_lote.localizar_nova_aba_curriculo(
                    {"aba_antiga"}
                )

    def test_aceita_primeiro_curriculo_sem_abas_anteriores(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[self.nova],
        ):
            encontrada = abas_lote.localizar_nova_aba_curriculo(
                set()
            )

        self.assertEqual(encontrada, self.nova)

    def test_devolve_copia_da_aba_encontrada(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[self.nova],
        ):
            encontrada = abas_lote.localizar_nova_aba_curriculo(
                set()
            )

        encontrada["id"] = "alterado_no_teste"

        self.assertEqual(self.nova["id"], "aba_nova")

    def test_rejeita_conjunto_anterior_invalido(self):
        for ids in (None, [], {"aba_antiga", None}, {""}):
            with self.subTest(ids=ids):
                with patch.object(
                    abas_lote,
                    "listar_abas_curriculos",
                ) as listar:
                    with self.assertRaises(ValueError):
                        abas_lote.localizar_nova_aba_curriculo(ids)

                listar.assert_not_called()

    def test_rejeita_aba_sem_id_na_captura(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[{}],
        ):
            with self.assertRaises(ValueError):
                abas_lote.capturar_ids_curriculos()

    def test_rejeita_aba_sem_id_na_localizacao(self):
        with patch.object(
            abas_lote,
            "listar_abas_curriculos",
            return_value=[{}],
        ):
            with self.assertRaises(ValueError):
                abas_lote.localizar_nova_aba_curriculo(set())


if __name__ == "__main__":
    unittest.main()