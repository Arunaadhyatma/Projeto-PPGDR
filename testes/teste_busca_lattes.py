import unittest
import json
from unittest.mock import MagicMock, patch

from coleta import busca_lattes


HTML_BUSCA = """
<div id="busca_simples">
    <input id="buscaNome" type="checkbox">
    <input id="textoBusca" type="text">
    <input id="buscarDoutores" type="checkbox">
    <input id="buscarDemais" type="checkbox">
</div>
"""


class TestLocalizarAbaBusca(unittest.TestCase):

    def setUp(self):
        self.busca = {
            "id": "busca_ficticia",
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

        self.curriculo = {
            "id": "curriculo_ficticio",
            "type": "page",
            "url": (
                "https://buscatextual.cnpq.br"
                "/buscatextual/visualizacv.do"
            ),
        }

        self.outra = {
            "id": "outra_aba",
            "type": "page",
            "url": "https://example.org/",
        }

    def executar(self, abas, html=HTML_BUSCA):
        resposta = MagicMock()
        resposta.__enter__.return_value = resposta
        opener = MagicMock()
        opener.open.return_value = resposta

        with patch.object(
            busca_lattes,
            "build_opener",
            return_value=opener,
        ), patch.object(
            busca_lattes.json,
            "load",
            return_value=abas,
        ), patch.object(
            busca_lattes,
            "ler_html_aba",
            return_value=html,
        ) as ler:
            resultado = busca_lattes.localizar_aba_busca()

        return resultado, ler

    def test_localiza_formulario_e_ignora_abas_nao_candidatas(self):
        resultado, ler = self.executar([
            self.outra,
            self.curriculo,
            self.busca,
        ])

        self.assertEqual(resultado, self.busca)
        ler.assert_called_once_with(self.busca)

    def test_rejeita_ausencia_de_abas(self):
        with self.assertRaises(RuntimeError):
            self.executar([])

    def test_rejeita_pagina_sem_formulario(self):
        with self.assertRaises(RuntimeError):
            self.executar(
                [self.busca],
                html="<html><body>Outra página.</body></html>",
            )

    def test_rejeita_formulario_incompleto(self):
        html = """
        <div id="busca_simples">
            <input id="textoBusca">
        </div>
        """

        with self.assertRaises(RuntimeError):
            self.executar([self.busca], html=html)

    def test_rejeita_duas_abas_de_busca(self):
        segunda = {**self.busca, "id": "segunda_busca"}

        with self.assertRaises(RuntimeError):
            self.executar([self.busca, segunda])

    def test_rejeita_resposta_que_nao_seja_lista(self):
        with self.assertRaises(ValueError):
            self.executar({"abas": []})

    def test_ignora_item_que_nao_seja_dicionario(self):
        resultado, ler = self.executar([None, self.busca])

        self.assertEqual(resultado, self.busca)
        ler.assert_called_once_with(self.busca)

class TestPreencherNomeBusca(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

    def resposta(self, nome):
        return {
            "preenchido": True,
            "nome": nome,
            "doutores": True,
            "demais": True,
            "busca_disparada": False,
        }

    def test_preenche_nome_normalizado_e_confirma_as_duas_bases(self):
        nome = "Pessoa Fictícia"

        with patch.object(
            busca_lattes,
            "executar_script_busca",
            return_value=self.resposta(nome),
        ) as executar:
            resultado = busca_lattes.preencher_nome_busca(
                self.aba,
                "  Pessoa   Fictícia  ",
            )

        executar.assert_called_once()

        aba, script = executar.call_args.args

        self.assertEqual(aba, self.aba)
        self.assertIn(
            json.dumps(nome, ensure_ascii=True),
            script,
        )
        self.assertEqual(resultado, self.resposta(nome))

    def test_serializa_aspas_e_caracteres_especiais_no_nome(self):
        nome = 'Pessoa "Exemplo" D’Ávila \\ Teste'

        with patch.object(
            busca_lattes,
            "executar_script_busca",
            return_value=self.resposta(nome),
        ) as executar:
            busca_lattes.preencher_nome_busca(self.aba, nome)

        script = executar.call_args.args[1]

        self.assertIn(
            "const nomePesquisado = "
            + json.dumps(nome, ensure_ascii=True)
            + ";",
            script,
        )

    def test_nome_invalido_nao_acessa_navegador(self):
        for nome in (None, "", "   ", 123):
            with self.subTest(nome=nome):
                with patch.object(
                    busca_lattes,
                    "executar_script_busca",
                ) as executar:
                    with self.assertRaises(ValueError):
                        busca_lattes.preencher_nome_busca(
                            self.aba,
                            nome,
                        )

                executar.assert_not_called()

    def test_rejeita_confirmacao_incompleta_ou_divergente(self):
        correta = self.resposta("Pessoa Fictícia")

        respostas = [
            None,
            {},
            {**correta, "preenchido": False},
            {**correta, "nome": "Outra Pessoa"},
            {**correta, "doutores": False},
            {**correta, "demais": False},
            {**correta, "busca_disparada": True},
        ]

        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with patch.object(
                    busca_lattes,
                    "executar_script_busca",
                    return_value=resposta,
                ):
                    with self.assertRaises(RuntimeError):
                        busca_lattes.preencher_nome_busca(
                            self.aba,
                            "Pessoa Fictícia",
                        )

    def test_propaga_falha_da_acao_na_pagina(self):
        with patch.object(
            busca_lattes,
            "executar_script_busca",
            side_effect=RuntimeError("Falha fictícia."),
        ):
            with self.assertRaises(RuntimeError):
                busca_lattes.preencher_nome_busca(
                    self.aba,
                    "Pessoa Fictícia",
                )

class TestAcionarBusca(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

    def test_aciona_uma_unica_operacao(self):
        with patch.object(
            busca_lattes,
            "executar_script_busca",
            return_value={"abertura_acionada": True},
        ) as executar:
            resultado = busca_lattes.acionar_busca(
                self.aba,
                "  Pessoa   Fictícia  ",
            )

        executar.assert_called_once()
        self.assertEqual(executar.call_args.kwargs, {"clique_nativo": True})
        aba, script = executar.call_args.args

        self.assertEqual(aba, self.aba)
        self.assertIn(
            json.dumps("Pessoa Fictícia", ensure_ascii=True),
            script,
        )
        self.assertEqual(resultado, {"acionado": True})

    def test_nome_invalido_nao_acessa_navegador(self):
        for nome in (None, "", "   ", 123):
            with self.subTest(nome=nome):
                with patch.object(
                    busca_lattes,
                    "executar_script_busca",
                ) as executar:
                    with self.assertRaises(ValueError):
                        busca_lattes.acionar_busca(self.aba, nome)

                executar.assert_not_called()

    def test_rejeita_resultado_sem_confirmacao(self):
        for resposta in (None, {}, {"acionado": False}):
            with self.subTest(resposta=resposta):
                with patch.object(
                    busca_lattes,
                    "executar_script_busca",
                    return_value=resposta,
                ):
                    with self.assertRaises(RuntimeError):
                        busca_lattes.acionar_busca(
                            self.aba,
                            "Pessoa Fictícia",
                        )

    def test_falha_na_operacao_nao_provoca_nova_tentativa(self):
        with patch.object(
            busca_lattes,
            "executar_script_busca",
            side_effect=TimeoutError("Falha fictícia."),
        ) as executar:
            with self.assertRaises(TimeoutError):
                busca_lattes.acionar_busca(
                    self.aba,
                    "Pessoa Fictícia",
                )

        executar.assert_called_once()

if __name__ == "__main__":
    unittest.main()
