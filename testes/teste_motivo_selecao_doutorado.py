import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

from coleta.navegador_lattes import processar_html_curriculo
from coleta.procurar_candidato import procurar_candidato
from testes.teste_selecao_por_curriculo import candidato, pagina

MOTIVO_MESTRADO = ("Único currículo com mestrado concluído em Desenvolvimento Regional "
                   "na FURB após conferir todos os resultados.")


def fila(nivel):
    return {"id_fila": "FILA_FICT_001", "nome_busca": "Pessoa Exemplo", "nivel_formacao": nivel,
            "ano_defesa_informado": 2016, "status_coleta": "pendente"}


def curriculo(nivel, i=1):
    html = (f'<h2 class="nome">Pessoa Exemplo {i}</h2><p>ID Lattes: {i:016d}</p>'
            '<a name="FormacaoAcademicaTitulacao"></a><div class="data-cell">'
            '<div class="layout-cell-3">2012 - 2016</div>'
            '<div class="layout-cell-9"><div class="layout-cell-pad-5">'
            f'{nivel} em Desenvolvimento Regional.<br>'
            'Fundação Universidade Regional de Blumenau, FURB, Brasil.<br>'
            'Título: Pesquisa, Ano de Obtenção: 2016.</div></div></div>')
    return {"id_lattes": f"{i:016d}", **processar_html_curriculo(html, html), "html_validacao": html}


class TestMotivoDaSelecaoPorNivel(unittest.TestCase):

    def selecionar(self, nivel):
        cs = [candidato(1, "Pessoa Exemplo 1")]
        dados = curriculo(nivel)
        with patch("builtins.input", side_effect=AssertionError), patch("builtins.print"):
            leitura, _ = procurar_candidato(
                pagina(cs), "Pessoa Exemplo", navegar=Mock(side_effect=AssertionError),
                selecionar=Mock(side_effect=AssertionError), egresso=fila(nivel),
                conferir_previa=Mock(return_value=False),
                conferir_curriculo=Mock(side_effect=lambda _, c: deepcopy(dados)))
        return leitura["selecao_automatica"]

    def test_mestrado_mantem_o_motivo_de_sempre(self):
        self.assertEqual(self.selecionar("Mestrado")["motivo"], MOTIVO_MESTRADO)

    def test_doutorado_nao_diz_mestrado(self):
        decisao = self.selecionar("Doutorado")
        self.assertEqual(decisao["motivo"],
                         "Único currículo com doutorado em Desenvolvimento Regional "
                         "na FURB após conferir todos os resultados.")
        self.assertEqual(decisao["criterios"]["nivel_formacao"], "Doutorado")


if __name__ == "__main__":
    unittest.main()
