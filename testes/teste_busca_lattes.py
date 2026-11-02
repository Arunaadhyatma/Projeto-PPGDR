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

class TestDefinirFiltroFormacao(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

    def aplicado(self, instituicao):
        estado = {**busca_lattes.FILTRO_FORMACAO, "instituicao": instituicao}
        return {"filtro": estado, "marcado": True, "estado": dict(estado)}

    def removido(self):
        return {
            "filtro": None,
            "marcado": False,
            "estado": {"nivel": "0", "pais": "0", "regiao": "0", "uf": "0", "instituicao": ""},
        }

    def executar(self, respostas, instituicao):
        with patch.object(busca_lattes, "executar_script_busca", side_effect=respostas) as executar, \
             patch.object(busca_lattes.time, "sleep"):
            resultado = busca_lattes.definir_filtro_formacao(self.aba, instituicao)
        return resultado, executar

    def test_aplica_o_filtro_com_a_instituicao_normalizada(self):
        resultado, executar = self.executar(
            [self.aplicado("Universidade Regional de Blumenau")],
            "  Universidade   Regional de Blumenau ",
        )

        script = executar.call_args.args[1]

        self.assertIn(json.dumps("Universidade Regional de Blumenau", ensure_ascii=True), script)
        self.assertIn('"nivel": "Mestrado"', script)
        self.assertEqual(resultado["estado"]["instituicao"], "Universidade Regional de Blumenau")

    def test_controles_ainda_nao_montados_sao_aguardados(self):
        indisponivel = RuntimeError(
            "Falha ao executar a ação na página: Error: Controle do filtro de formação indisponível.")
        resultado, executar = self.executar(
            [indisponivel, indisponivel, self.aplicado("FURB")], "FURB")

        self.assertEqual(executar.call_count, 3)
        self.assertEqual(resultado["estado"]["instituicao"], "FURB")

    def test_controles_que_nunca_aparecem_param_com_o_erro_original(self):
        indisponivel = RuntimeError(
            "Falha ao executar a ação na página: Error: Controle do filtro de formação indisponível.")
        with patch.object(busca_lattes, "executar_script_busca", side_effect=indisponivel) as executar, \
             patch.object(busca_lattes.time, "sleep"):
            with self.assertRaises(RuntimeError) as contexto:
                busca_lattes.definir_filtro_formacao(self.aba, "FURB", tentativas=3)

        self.assertIn("indisponível", str(contexto.exception))
        self.assertEqual(executar.call_count, 3)

    def test_remove_o_filtro_com_none(self):
        resultado, executar = self.executar([self.removido()], None)

        self.assertIn("const instituicao = null;", executar.call_args.args[1])
        self.assertIsNone(resultado["filtro"])

    def test_instituicao_invalida_nao_acessa_o_navegador(self):
        for instituicao in ("", "   ", 123):
            with self.subTest(instituicao=instituicao):
                with patch.object(busca_lattes, "executar_script_busca") as executar:
                    with self.assertRaises(ValueError):
                        busca_lattes.definir_filtro_formacao(self.aba, instituicao)

                executar.assert_not_called()

    def test_aguarda_a_janela_abrir_sem_repetir_alem_do_necessario(self):
        resultado, executar = self.executar(
            [{"modal_fechado": True}, {"modal_fechado": True}, self.aplicado("FURB")],
            "FURB",
        )

        self.assertEqual(executar.call_count, 3)
        self.assertEqual(resultado["estado"]["instituicao"], "FURB")

    def test_janela_que_nunca_abre_e_um_erro(self):
        with patch.object(busca_lattes, "executar_script_busca",
                          return_value={"modal_fechado": True}) as executar, \
             patch.object(busca_lattes.time, "sleep"):
            with self.assertRaises(RuntimeError):
                busca_lattes.definir_filtro_formacao(self.aba, "FURB", tentativas=3)

        self.assertEqual(executar.call_count, 3)

    def test_rejeita_confirmacao_divergente_ou_incompleta(self):
        correta = self.aplicado("FURB")
        respostas = [
            None,
            {},
            {**correta, "marcado": False},
            {**correta, "filtro": {**correta["filtro"], "uf": "SP"}},
            {**correta, "estado": {**correta["estado"], "instituicao": ""}},
            {**correta, "estado": {**correta["estado"], "nivel": "0"}},
            self.aplicado("Outra Instituição"),
        ]

        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with self.assertRaises(RuntimeError):
                    self.executar([resposta], "FURB")

    def test_rejeita_remocao_nao_confirmada(self):
        correta = self.removido()
        respostas = [
            None,
            {**correta, "marcado": True},
            {**correta, "estado": {**correta["estado"], "uf": "SC"}},
            {**correta, "estado": {**correta["estado"], "instituicao": "FURB"}},
            self.aplicado("FURB"),
        ]

        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with self.assertRaises(RuntimeError):
                    self.executar([resposta], None)


class TestConferirFiltroFormacao(unittest.TestCase):

    def setUp(self):
        self.aba = {
            "type": "page",
            "url": "https://buscatextual.cnpq.br/buscatextual/busca.do",
        }

    def lido(self, instituicao):
        return {
            "marcado": True,
            "estado": {**busca_lattes.FILTRO_FORMACAO, "instituicao": instituicao},
        }

    def sem_filtro(self):
        return {
            "marcado": False,
            "estado": {"nivel": "0", "pais": "0", "regiao": "0", "uf": "0", "instituicao": ""},
        }

    def conferir(self, resposta, instituicao):
        with patch.object(busca_lattes, "executar_script_busca", return_value=resposta):
            return busca_lattes.conferir_filtro_formacao(self.aba, instituicao)

    def test_aceita_o_filtro_esperado_e_a_ausencia_de_filtro(self):
        self.assertEqual(self.conferir(self.lido("FURB"), " FURB "), self.lido("FURB"))
        self.assertEqual(self.conferir(self.sem_filtro(), None), self.sem_filtro())

    def test_recusa_filtro_perdido_ou_diferente(self):
        correta = self.lido("FURB")
        respostas = [
            None,
            {},
            self.sem_filtro(),
            {**correta, "marcado": False},
            {**correta, "estado": {**correta["estado"], "instituicao": "Outra"}},
            {**correta, "estado": {**correta["estado"], "uf": "SC"}},
        ]
        for resposta in respostas:
            with self.subTest(resposta=resposta):
                with self.assertRaises(RuntimeError):
                    self.conferir(resposta, "FURB")

    def test_recusa_filtro_residual_quando_a_busca_deve_ser_sem_filtro(self):
        with self.assertRaises(RuntimeError):
            self.conferir(self.lido("FURB"), None)

    def test_instituicao_invalida_nao_acessa_o_navegador(self):
        for instituicao in ("", "  ", 5):
            with self.subTest(instituicao=instituicao):
                with patch.object(busca_lattes, "executar_script_busca") as executar:
                    with self.assertRaises(ValueError):
                        busca_lattes.conferir_filtro_formacao(self.aba, instituicao)
                executar.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class TestAbrirDetalhesResultadosMudaram(unittest.TestCase):
    def leitura(self):
        candidato = {"nome": "Pessoa Fictícia", "descricao": "", "acao_detalhe": "javascript:abreDetalhe('K1','Pessoa',1,)"}
        return {"aba": {"id": "A"}, "resultados": [candidato]}, candidato

    def test_divergencia_da_pagina_vira_erro_especifico_sem_clique(self):
        leitura, candidato = self.leitura()
        erro = RuntimeError("Falha ao executar a ação na página: Error: Os resultados mudaram. Leia e confirme novamente. [item 1]")
        with patch.object(busca_lattes, "executar_script_busca", side_effect=erro):
            with self.assertRaises(busca_lattes.ResultadosMudaramError):
                busca_lattes.abrir_detalhes_candidato(leitura, candidato)

    def test_outras_falhas_continuam_com_o_tipo_original(self):
        leitura, candidato = self.leitura()
        with patch.object(busca_lattes, "executar_script_busca", side_effect=RuntimeError("Outra falha")):
            with self.assertRaises(RuntimeError) as contexto:
                busca_lattes.abrir_detalhes_candidato(leitura, candidato)
        self.assertNotIsInstance(contexto.exception, busca_lattes.ResultadosMudaramError)
