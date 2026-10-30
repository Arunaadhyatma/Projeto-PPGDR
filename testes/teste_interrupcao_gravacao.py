from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tratamento import gravacao as g


class TestInterrupcaoGravacao(unittest.TestCase):
    def test_interrupcao_apos_substituicao_restabelece_original(self):
        with tempfile.TemporaryDirectory() as pasta:
            p=Path(pasta)/'ficticio.csv';p.write_bytes(b'original')
            substituir=g._substituir
            def falhar(caminho,conteudo):
                substituir(caminho,conteudo)
                if conteudo==b'novo':raise KeyboardInterrupt
            with patch.object(g,'_substituir',side_effect=falhar),self.assertRaises(KeyboardInterrupt):
                with g.transacao_gravacao():g.escrever_atomico(p,b'novo')
            self.assertEqual(p.read_bytes(),b'original')

    def test_interrupcao_apos_criar_arquivo_remove_novo(self):
        with tempfile.TemporaryDirectory() as pasta:
            p=Path(pasta)/'ficticio.csv';substituir=g._substituir
            def falhar(caminho,conteudo):
                substituir(caminho,conteudo);raise KeyboardInterrupt
            with patch.object(g,'_substituir',side_effect=falhar),self.assertRaises(KeyboardInterrupt):
                with g.transacao_gravacao():g.escrever_atomico(p,b'novo')
            self.assertFalse(p.exists())

    def test_segunda_tentativa_falha_antes_de_escrever_reverte_primeira(self):
        with tempfile.TemporaryDirectory() as pasta:
            p=Path(pasta)/'ficticio.csv';p.write_bytes(b'original');substituir=g._substituir
            def falhar(caminho,conteudo):
                if conteudo==b'segundo':raise OSError('Falha fictícia')
                substituir(caminho,conteudo)
            with patch.object(g,'_substituir',side_effect=falhar),self.assertRaises(OSError):
                with g.transacao_gravacao():
                    g.escrever_atomico(p,b'primeiro');g.escrever_atomico(p,b'segundo')
            self.assertEqual(p.read_bytes(),b'original')

    def test_alteracao_externa_nao_e_sobrescrita_na_reversao(self):
        with tempfile.TemporaryDirectory() as pasta:
            p=Path(pasta)/'ficticio.csv';p.write_bytes(b'original')
            def externo(caminho,conteudo):
                Path(caminho).write_bytes(b'externo');raise KeyboardInterrupt
            with patch.object(g,'_substituir',side_effect=externo),self.assertRaisesRegex(RuntimeError,'Reversão incompleta'):
                with g.transacao_gravacao():g.escrever_atomico(p,b'novo')
            self.assertEqual(p.read_bytes(),b'externo')


if __name__=='__main__':unittest.main()
