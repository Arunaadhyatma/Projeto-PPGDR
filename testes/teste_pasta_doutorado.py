import os
import tempfile
import unittest
from pathlib import Path

from coleta.pacote_validacao import gerar_pacote_validacao, pasta_por_ano

BASE = Path("dados/validacao")


def selecionado(nivel, ano=2015):
    return {"id_fila": "FILA_0001", "nivel_formacao": nivel, "ano_defesa_informado": ano}


class TestPastaDoDoutorado(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        anterior = Path.cwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, anterior)

    def test_doutorado_vai_para_pasta_propria_por_ano(self):
        ctx = {"selecionados": [selecionado("Doutorado")]}
        self.assertEqual(pasta_por_ano(BASE, [], ctx), Path("dados/validacao/doutorado/2015"))

    def test_mestrado_continua_na_pasta_por_ano(self):
        ctx = {"selecionados": [selecionado("Mestrado")]}
        self.assertEqual(pasta_por_ano(BASE, [], ctx), Path("dados/validacao/2015"))

    def test_origem_fila_do_curriculo_tambem_define_a_pasta(self):
        itens = [{"dados": {"origem_fila": selecionado("Doutorado", 2016)}}]
        self.assertEqual(pasta_por_ano(BASE, itens), Path("dados/validacao/doutorado/2016"))

    def test_doutorado_sem_ano_unico_fica_na_pasta_do_doutorado_sem_ano(self):
        ctx = {"selecionados": [selecionado("Doutorado", 2015), selecionado("Doutorado", 2016)]}
        self.assertEqual(pasta_por_ano(BASE, [], ctx), Path("dados/validacao/doutorado"))

    def test_destino_explicito_nao_e_redirecionado(self):
        destino = Path(self.tmp.name) / "2015"
        ctx = {"selecionados": [selecionado("Doutorado")]}
        self.assertEqual(pasta_por_ano(destino, [], ctx), destino)

    def test_pacote_de_evidencias_de_doutorado_e_gravado_na_pasta_propria(self):
        ctx = {"selecionados": [selecionado("Doutorado")]}
        caminho = gerar_pacote_validacao([], ["Nenhum currículo aprovável; evidências preservadas."],
                                         contexto_lote=ctx)
        self.assertEqual(caminho.parent, Path("dados/validacao/doutorado/2015"))


if __name__ == "__main__":
    unittest.main()
