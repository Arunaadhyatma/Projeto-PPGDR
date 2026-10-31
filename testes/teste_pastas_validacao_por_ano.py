import json
import os
from pathlib import Path
import tempfile
import unittest

from coleta.pacote_validacao import gerar_pacote_validacao, pasta_por_ano, preparar_pacote_validacao
from coleta.rascunho_lote import localizar_rascunho
from testes import teste_rascunho_lote as fixtures


class TestPastasValidacaoPorAno(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.raiz=Path(self.tmp.name);anterior=Path.cwd();os.chdir(self.raiz)
        self.addCleanup(os.chdir,anterior)

    def test_destino_padrao_usa_egresso_e_preserva_json(self):
        ctx={'selecionados':[{'ano_defesa_informado':2003}]}
        itens=[{'dados':{'formacao':[{'ano_fim':2004,'ano_obtencao':2005}]}}]
        p=gerar_pacote_validacao(itens,[],contexto_lote=ctx)
        self.assertEqual(p.parent,Path('dados/validacao/2003'))
        self.assertEqual(json.loads(p.read_text(encoding='utf-8'))['conteudo']['curriculos'],itens)

    def test_sem_contexto_usa_origem_fila_sem_inferir_obtencao(self):
        itens=[{'dados':{'origem_fila':{'ano_defesa_informado':2003},'formacao':[{'ano_obtencao':2005}]}}]
        self.assertEqual(pasta_por_ano(Path('dados/validacao'),itens),Path('dados/validacao/2003'))

    def test_destino_explicito_de_reprocessamento_nao_e_redirecionado(self):
        destino=self.raiz/'2003';ctx={'selecionados':[{'ano_defesa_informado':2003}]}
        self.assertEqual(pasta_por_ano(destino,[],ctx),destino)

    def test_anos_mistos_ou_ausentes_nao_dividem_lote_nem_inferem_ano(self):
        base=Path('dados/validacao')
        for itens in ([{'ano_defesa_informado':2003},{'ano_defesa_informado':2004}],
                      [{'ano_obtencao':2005}],[{'ano_defesa_informado':'2003'}]):
            with self.subTest(itens=itens):
                self.assertEqual(pasta_por_ano(base,[],{'selecionados':itens}),base)

    def test_rascunho_localizado_na_subpasta_e_revisao_respeitada(self):
        fixture=fixtures.TestRascunhoLote();fixture.setUp()
        try:
            dados=fixture.curriculo(1);ctx=fixture.contexto(['FICT_1'])
            p=preparar_pacote_validacao([dados],pasta=self.raiz/'dados/validacao/2003',contexto_lote=ctx)
            r=localizar_rascunho(fixture.selecionados,Path('dados/validacao'))
            self.assertEqual(r.caminho.resolve(),p.resolve())
            p.with_name(p.stem+'_revisao_'+('a'*32)+'.json').write_text('{}',encoding='utf-8')
            self.assertIsNone(localizar_rascunho(fixture.selecionados,Path('dados/validacao')))
        finally:
            fixture.doCleanups()
