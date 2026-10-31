import unittest

from parsers.premios_titulos import separar_descricao
from tratamento.normalizacao import normalizar_formacao
from parsers.orientacoes import _extrair_curso, _extrair_instituicao


class TestRegressoesLote2008(unittest.TestCase):
    def test_curso_com_parenteses_balanceados_nao_truncado(self):
        texto = 'Pessoa. Pesquisa. 2010. Iniciação Científica. (Graduando em Comunicação Social (Hab. Relações Públicas)) - Universidade Fictícia, Financiador. Orientador: Pessoa.'
        self.assertEqual(_extrair_curso(texto), 'Comunicação Social (Hab. Relações Públicas)')
        self.assertEqual(_extrair_instituicao(texto), 'Universidade Fictícia')
        self.assertEqual(_extrair_curso(texto.replace('Hab. Relações Públicas', 'Hab. (Relações Públicas)')), 'Comunicação Social (Hab. (Relações Públicas))')

    def test_instituicao_apos_inicio_sem_tipo_na_linha(self):
        texto = 'Pessoa. Pesquisa (curso não declarado). Início: 2026 - Universidade Fictícia. (Orientador).'
        self.assertEqual(_extrair_instituicao(texto, 'Iniciação científica'), 'Universidade Fictícia')
        self.assertIsNone(_extrair_curso(texto))
        self.assertIsNone(_extrair_instituicao(texto))
        self.assertIsNone(_extrair_instituicao('Pessoa. Título 2026 - Universidade Fictícia. (Orientador).', 'Iniciação científica'))

    def test_curso_especializacao_em_andamento_separado_da_situacao(self):
        r = normalizar_formacao({
            'periodo_original': '2026',
            'descricao_formacao': 'Especialização em andamento em MBA em Business Inteligence. (Carga Horária: 420h).',
            'instituicao_original': 'Centro Universitário Leonardo da Vinci, UNIASSELVI, Brasil.',
        })
        self.assertEqual(r['curso'], 'MBA em Business Inteligence')
        self.assertEqual(r['situacao'], 'Em andamento')
        self.assertEqual(r['ano_inicio'], 2026)
        self.assertIsNone(r['ano_fim'])
        self.assertIsNone(r['ano_obtencao'])

    def test_outros_estados_nao_integram_curso(self):
        for descricao, curso, situacao in (
            ('Especialização interrompida em 2025 em Gestão.', 'Gestão', 'Interrompida'),
            ('Aperfeiçoamento em andamento em Gestão.', 'Gestão', 'Em andamento'),
            ('Aperfeiçoamento interrompido em 2025 em Gestão.', 'Gestão', 'Interrompida'),
        ):
            with self.subTest(descricao=descricao):
                r = normalizar_formacao({'periodo_original': '2024', 'descricao_formacao': descricao,
                                         'instituicao_original': 'Universidade Fictícia, UF, Brasil.'})
                self.assertEqual(r['curso'], curso)
                self.assertEqual(r['situacao'], situacao)

    def test_entidades_literais_e_titulo_com_virgulas(self):
        for entidade in ('Polícia Militar de Santa Catarina', 'Polícia da República Oriental del Uruguay',
                         'Ibes - Instituto Blumenauense de Ensino Superior', 'Vitru Educação',
                         'Junior Achievement Santa Catarina'):
            with self.subTest(entidade=entidade):
                self.assertEqual(separar_descricao('Medalha, categoria especial, '+entidade+'.'),
                                 ('Medalha, categoria especial', entidade))

    def test_contexto_ou_curso_nao_comprovam_entidade(self):
        for texto in ('Prêmio, Curso de Polícia Judiciária.',
                      'Menção Honrosa, Comissão Organizadora do XXIX Seminário de Iniciação Científica (SEMIC), realizado pela Universidade.',
                      'Prêmio, Evento (Vitru Educação).'):
            with self.subTest(texto=texto):
                self.assertEqual(separar_descricao(texto), (texto, None))
