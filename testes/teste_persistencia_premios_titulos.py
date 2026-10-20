import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tratamento import persistencia


class TestPersistenciaPremiosTitulos(unittest.TestCase):

    def test_salva_e_substitui_premios_por_egresso(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)

            # Todos os arquivos usados por salvar_coleta ficam isolados.
            arquivos = {
                "ARQUIVO_FORMACAO": pasta / "formacao.csv",
                "ARQUIVO_ATUACAO": pasta / "atuacao.csv",
                "ARQUIVO_METADADOS": pasta / "metadados.csv",
                "ARQUIVO_PREMIOS_TITULOS": pasta / "premios.csv",
            }

            premio = {
                "ano": 2025,
                "premio_titulo": "Prêmio de Pesquisa",
                "instituicao_concedente": "Universidade Exemplo",
            }

            resultado = {
                "formacao": [],
                "atuacao_profissional": [],
                "premios_titulos": [premio],
            }

            def ler_premios():
                with arquivos["ARQUIVO_PREMIOS_TITULOS"].open(
                    encoding="utf-8-sig", newline=""
                ) as arquivo:
                    leitor = csv.DictReader(arquivo)
                    self.assertEqual(
                        leitor.fieldnames,
                        [
                            "id_pesquisa",
                            "ano",
                            "premio_titulo",
                            "instituicao_concedente",
                        ],
                    )
                    return list(leitor)

            with patch.multiple(persistencia, **arquivos):
                persistencia.salvar_coleta("EGR_0001", resultado)

                self.assertEqual(ler_premios(), [{
                    "id_pesquisa": "EGR_0001",
                    "ano": "2025",
                    "premio_titulo": "Prêmio de Pesquisa",
                    "instituicao_concedente": "Universidade Exemplo",
                }])

                # Repetir a coleta não deve duplicar o registro.
                persistencia.salvar_coleta("EGR_0001", resultado)
                self.assertEqual(len(ler_premios()), 1)

                # Outro egresso deve ser preservado nas recoletas.
                persistencia.salvar_coleta("EGR_0002", resultado)

                atualizado = {
                    **resultado,
                    "premios_titulos": [{
                        **premio,
                        "ano": 2026,
                        "premio_titulo": "Título de Mérito",
                    }],
                }
                persistencia.salvar_coleta("EGR_0001", atualizado)

                registros = {
                    registro["id_pesquisa"]: registro
                    for registro in ler_premios()
                }

                self.assertEqual(len(registros), 2)
                self.assertEqual(
                    registros["EGR_0001"]["premio_titulo"],
                    "Título de Mérito",
                )
                self.assertEqual(registros["EGR_0001"]["ano"], "2026")
                self.assertEqual(
                    registros["EGR_0002"]["premio_titulo"],
                    "Prêmio de Pesquisa",
                )

                # Lista vazia remove apenas os prêmios do egresso recoletado.
                persistencia.salvar_coleta(
                    "EGR_0001",
                    {**resultado, "premios_titulos": []},
                )

                restantes = ler_premios()
                self.assertEqual(len(restantes), 1)
                self.assertEqual(restantes[0]["id_pesquisa"], "EGR_0002")


if __name__ == "__main__":
    unittest.main()