from testes.populacao_ficticia import HTML_FORMACAO
import json
import tempfile
import unittest
import warnings

from pathlib import Path
from unittest.mock import MagicMock, patch

from coleta import cdp_lattes as cdp
from coleta import navegador_lattes as nav
from coleta import coletar_egressos as fluxo

from tratamento import persistencia

from parsers.atividades_profissionais import (
    _parece_periodo_atividade
)


def html(identificador="1234567890123456"):
    return f"""
    <html>
        <body>
            <a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">{HTML_FORMACAO}</div>

            ID Lattes: {identificador}

            Última atualização do currículo em 17/09/2026
        </body>
    </html>
    """


class TesteColetaCDP(unittest.TestCase):

    def test_periodos_atividades(self):
        periodos_validos = [
            "05/2026 - Atual",
            "02/2025 - 01/2026",
            "2015 - 2019"
        ]

        for periodo in periodos_validos:
            self.assertTrue(
                _parece_periodo_atividade(periodo)
            )

        self.assertFalse(
            _parece_periodo_atividade(
                "Outras informações"
            )
        )

    def test_persistencia_atividades_pseudonimizadas_sem_duplicar(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivos = {
                nome: Path(pasta) / (nome + ".csv")
                for nome in [
                    "ARQUIVO_FORMACAO",
                    "ARQUIVO_ATUACAO",
                    "ARQUIVO_ATIVIDADES",
                    "ARQUIVO_PRODUCOES",
                    "ARQUIVO_ORIENTACOES",
                    "ARQUIVO_METADADOS"
                ]
            }

            with patch.multiple(
                persistencia,
                **arquivos
            ):
                dados = {
                    "formacao": [],
                    "atuacao_profissional": [],

                    "atividades_profissionais": [
                        {
                            "tipo_atividade": "Ensino"
                        }
                    ],

                    "producoes_academicas": [
                        {
                            "tipo_producao": "Artigo",
                            "ano": 2025,
                            "doi": "10.1234/teste",
                            "texto_original":
                                "Artigo acadêmico de teste."
                        }
                    ],

                    "orientacoes": [
                        {
                            "situacao": "Em andamento",
                            "tipo_orientacao": "Tese de doutorado",
                            "ano": 2026,
                            "curso": "Desenvolvimento Regional",
                            "instituicao": "Universidade Exemplo",
                            "papel": "Orientador"
                        }
                    ],

                    "ultima_atualizacao_lattes":
                        "17/09/2026"
                }

                persistencia.salvar_coleta(
                    "EGR_0001",
                    dados
                )

                persistencia.salvar_coleta(
                    "EGR_0001",
                    dados
                )

                atividades = persistencia._ler_csv(
                    arquivos["ARQUIVO_ATIVIDADES"]
                )

                producoes = persistencia._ler_csv(
                    arquivos["ARQUIVO_PRODUCOES"]
                )

                orientacoes = persistencia._ler_csv(
                    arquivos["ARQUIVO_ORIENTACOES"]
                )

                self.assertEqual(
                    len(atividades),
                    1
                )

                self.assertEqual(
                    len(orientacoes),
                    1
                )

                self.assertEqual(
                    atividades[0]["id_pesquisa"],
                    "EGR_0001"
                )

                self.assertEqual(
                    orientacoes[0]["id_pesquisa"],
                    "EGR_0001"
                )

                self.assertEqual(
                    atividades[0]["tipo_atividade"],
                    "Ensino"
                )

                self.assertEqual(
                    orientacoes[0]["tipo_orientacao"],
                    "Tese de doutorado"
                )

                self.assertNotIn(
                    "id_lattes",
                    atividades[0]
                )

                self.assertNotIn(
                    "id_lattes",
                    orientacoes[0]
                )

                self.assertEqual(
                    len(producoes),
                    1
                )

                self.assertEqual(
                    producoes[0]["id_pesquisa"],
                    "EGR_0001"
                )

                self.assertEqual(
                    producoes[0]["tipo_producao"],
                    "Artigo"
                )

                self.assertNotIn(
                    "id_lattes",
                    producoes[0]
                )

    def test_lista_ignora_busca_e_outros_sites(self):
        abas = [
            {
                "type": "page",
                "url":
                    "https://buscatextual.cnpq.br/"
                    "buscatextual/visualizacv.do"
            },
            {
                "type": "page",
                "url":
                    "https://buscatextual.cnpq.br/"
                    "buscatextual/busca.do"
            },
            {
                "type": "page",
                "url":
                    "https://example.com/"
                    "buscatextual/visualizacv.do"
            }
        ]

        with patch.object(
            cdp,
            "build_opener"
        ) as abrir:

            resposta = (
                abrir.return_value
                .open.return_value
                .__enter__.return_value
            )

            resposta.read.return_value = (
                json.dumps(abas)
            )

            self.assertEqual(
                cdp.listar_abas_curriculos(),
                abas[:1]
            )

    def test_lote_deduplica_e_preserva_campos_com_aba_travada(self):
        with patch.object(
            nav,
            "listar_abas_curriculos",
            return_value=[{}, {}, {}, {}]
        ), patch.object(
            nav,
            "ler_html_aba",
            side_effect=[
                TimeoutError(),
                html(),
                html(),
                html("6543210987654321")
            ]
        ), patch.object(
            nav,
            "extrair_atividades_profissionais",
            return_value=[
                {
                    "atividade": "teste"
                }
            ]
        ), patch.object(
            nav,
            "normalizar_atividade_profissional",
            side_effect=lambda x: x
        ), warnings.catch_warnings(
            record=True
        ) as avisos:

            resultado = (
                nav.coletar_curriculos_abertos()
            )

        self.assertEqual(
            len(resultado),
            2
        )

        self.assertEqual(
            len(avisos),
            1
        )

        self.assertNotIn(
            "1234567890123456",
            str(avisos[0].message)
        )

        self.assertEqual(
            resultado[0][
                "ultima_atualizacao_lattes"
            ],
            "17/09/2026"
        )

        self.assertEqual(
            resultado[0][
                "atividades_profissionais"
            ],
            [
                {
                    "atividade": "teste"
                }
            ]
        )

    def test_captcha_nao_e_curriculo(self):
        with patch.object(
            nav,
            "listar_abas_curriculos",
            return_value=[{}]
        ), patch.object(
            nav,
            "ler_html_aba",
            return_value="<body>CAPTCHA</body>"
        ), warnings.catch_warnings(
            record=True
        ):

            with self.assertRaisesRegex(
                RuntimeError,
                "manualmente"
            ):
                nav.coletar_curriculos_abertos()

    def test_socket_le_documento_ignora_eventos_e_fecha(self):
        ws = MagicMock()

        ws.recv.side_effect = [
            json.dumps({
                "method":
                    "DOM.event"
            }),
            json.dumps({
                "id": 1,
                "result": {
                    "root": {
                        "nodeId": 7
                    }
                }
            }),
            json.dumps({
                "id": 2,
                "result": {
                    "outerHTML": html()
                }
            })
        ]

        with patch.object(
            cdp,
            "create_connection",
            return_value=ws
        ):
            resultado = cdp.ler_html_aba({
                "webSocketDebuggerUrl":
                    "ws://127.0.0.1:9222/"
                    "devtools/page/teste"
            })

        self.assertEqual(
            resultado,
            html()
        )

        metodos = [
            json.loads(
                chamada.args[0]
            )["method"]
            for chamada
            in ws.send.call_args_list
        ]

        self.assertEqual(
            metodos,
            [
                "DOM.getDocument",
                "DOM.getOuterHTML"
            ]
        )

        ws.close.assert_called_once_with(
            timeout=0
        )

    def test_timeout_fecha_socket(self):
        ws = MagicMock()

        ws.recv.side_effect = TimeoutError()

        with patch.object(
            cdp,
            "create_connection",
            return_value=ws
        ):
            with self.assertRaises(
                TimeoutError
            ):
                cdp.ler_html_aba({
                    "webSocketDebuggerUrl":
                        "ws://127.0.0.1:9222/"
                        "devtools/page/teste"
                })

        ws.close.assert_called_once()

    def test_eventos_nao_prorrogam_limite(self):
        ws = MagicMock()

        ws.recv.return_value = json.dumps({
            "method":
                "DOM.event"
        })

        with patch.object(
            cdp,
            "create_connection",
            return_value=ws
        ), patch.object(
            cdp.time,
            "monotonic",
            side_effect=[
                0,
                1,
                2,
                11
            ]
        ):
            with self.assertRaises(
                TimeoutError
            ):
                cdp.ler_html_aba({
                    "webSocketDebuggerUrl":
                        "ws://127.0.0.1:9222/"
                        "devtools/page/teste"
                })

        ws.close.assert_called_once()

    def test_rejeita_socket_externo(self):
        with patch.object(
            cdp,
            "create_connection"
        ) as conectar:

            with self.assertRaises(
                RuntimeError
            ):
                cdp.ler_html_aba({
                    "webSocketDebuggerUrl":
                        "ws://example.com:9222/teste"
                })

        conectar.assert_not_called()

    def test_pseudonimizacao_e_dados_chegam_a_persistencia(self):
        curriculo = {
            "id_lattes":
                "1234567890123456",

            "formacao": [],

            "atuacao_profissional": [],

            "atividades_profissionais": [
                {
                    "teste": 1
                }
            ],

            "producoes_academicas": [
                {
                    "tipo_producao":
                        "Artigo",

                    "ano":
                        2025,

                    "doi":
                        "10.1234/teste",

                    "texto_original":
                        "Artigo acadêmico de teste."
                }
            ],

            "citacoes": [
                {
                    "fonte": "Google Scholar",
                    "total_trabalhos": 10,
                    "total_citacoes": 25,
                    "data_referencia_fonte": "01/09/2026"
                }
            ],

            "orientacoes": [
                {
                    "situacao": "Concluída",
                    "tipo_orientacao": "Dissertação de mestrado",
                    "ano": 2025,
                    "curso": "Desenvolvimento Regional",
                    "instituicao": "Universidade Exemplo",
                    "papel": "Orientador"
                }
            ],

            "premios_titulos": [
                {
                    "ano": 2025,
                    "premio_titulo": "Prêmio de Pesquisa",
                    "instituicao_concedente": "Universidade Exemplo",
                }
            ],

            "resumo_curriculo": None,

            "ultima_atualizacao_lattes":
                "17/09/2026"
        }

        with patch.object(
            fluxo,
            "buscar_por_id_lattes",
            return_value={
                "id_pesquisa":
                    "EGR_0001"
            }
        ), patch.object(
            fluxo,
            "salvar_coleta"
        ) as salvar, patch.object(
            fluxo,
            "cadastrar_identificador"
        ) as cadastrar:

            preparados = (
                fluxo.preparar_curriculos(
                    [curriculo]
                )
            )

            fluxo.salvar_curriculos(
                preparados
            )

        cadastrar.assert_not_called()

        identificador, dados = (
            salvar.call_args.args
        )

        self.assertEqual(
            identificador,
            "EGR_0001"
        )

        self.assertNotIn(
            "id_lattes",
            dados
        )

        self.assertEqual(
            dados[
                "atividades_profissionais"
            ],
            [
                {
                    "teste": 1
                }
            ]
        )

        self.assertEqual(
            dados[
                "producoes_academicas"
            ],
            [
                {
                    "tipo_producao":
                        "Artigo",

                    "ano":
                        2025,

                    "doi":
                        "10.1234/teste",

                    "texto_original":
                        "Artigo acadêmico de teste."
                }
            ]
        )

        self.assertEqual(
            dados["orientacoes"],
            [
                {
                    "situacao": "Concluída",
                    "tipo_orientacao": "Dissertação de mestrado",
                    "ano": 2025,
                    "curso": "Desenvolvimento Regional",
                    "instituicao": "Universidade Exemplo",
                    "papel": "Orientador"
                }
            ]
        )

        self.assertEqual(
            dados["premios_titulos"],
            curriculo["premios_titulos"],
        )

        self.assertEqual(
            dados[
                "ultima_atualizacao_lattes"
            ],
            "17/09/2026"
        )


if __name__ == "__main__":
    unittest.main()