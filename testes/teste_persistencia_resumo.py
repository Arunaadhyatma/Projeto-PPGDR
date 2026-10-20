import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tratamento import persistencia


class TestPersistenciaResumo(unittest.TestCase):

    def test_salva_atualiza_e_limpa_resumo_por_egresso(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)

            arquivos = {
                "ARQUIVO_FORMACAO": pasta / "formacao.csv",
                "ARQUIVO_ATUACAO": pasta / "atuacao.csv",
                "ARQUIVO_METADADOS": pasta / "metadados.csv",
                "ARQUIVO_RESUMOS": pasta / "resumos.csv",
            }

            resultado = {
                "formacao": [],
                "atuacao_profissional": [],
                "resumo_curriculo": (
                    'Pesquisa educação, ciência e tecnologia. '
                    'Participa do projeto "Exemplo".'
                ),
            }

            def ler_resumos():
                with arquivos["ARQUIVO_RESUMOS"].open(
                    encoding="utf-8-sig", newline=""
                ) as arquivo:
                    leitor = csv.DictReader(arquivo)

                    self.assertEqual(
                        leitor.fieldnames,
                        ["id_pesquisa", "resumo_curriculo"],
                    )

                    return {
                        registro["id_pesquisa"]: registro["resumo_curriculo"]
                        for registro in leitor
                    }

            with patch.multiple(persistencia, **arquivos):
                persistencia.salvar_coleta("EGR_0001", resultado)

                self.assertEqual(
                    ler_resumos(),
                    {"EGR_0001": resultado["resumo_curriculo"]},
                )

                persistencia.salvar_coleta("EGR_0001", resultado)

                with arquivos["ARQUIVO_RESUMOS"].open(
                    encoding="utf-8-sig", newline=""
                ) as arquivo:
                    self.assertEqual(
                        len(list(csv.DictReader(arquivo))),
                        1,
                    )

                persistencia.salvar_coleta("EGR_0002", resultado)

                persistencia.salvar_coleta(
                    "EGR_0001",
                    {
                        **resultado,
                        "resumo_curriculo": "Resumo fictício atualizado.",
                    },
                )

                self.assertEqual(
                    ler_resumos(),
                    {
                        "EGR_0001": "Resumo fictício atualizado.",
                        "EGR_0002": resultado["resumo_curriculo"],
                    },
                )

                persistencia.salvar_coleta(
                    "EGR_0001",
                    {**resultado, "resumo_curriculo": None},
                )

                self.assertEqual(
                    ler_resumos(),
                    {
                        "EGR_0001": "",
                        "EGR_0002": resultado["resumo_curriculo"],
                    },
                )


if __name__ == "__main__":
    unittest.main()