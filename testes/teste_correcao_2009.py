import unittest
from copy import deepcopy
from parsers.premios_titulos import separar_descricao
from coleta.conferencia import conferir_campos, conferir_anomalias_fonte

class TestCorrecao2009(unittest.TestCase):
    def test_uf_localizacao_nao_e_concedente(self):
        self.assertEqual(separar_descricao('Projeto - Lages, SC, UNIVALI.'), ('Projeto - Lages, SC', 'UNIVALI'))
    def test_preserva_lista_siglas_institucionais(self):
        self.assertEqual(separar_descricao('Prêmio, UFSC, UNIVALI.'), ('Prêmio', 'UFSC, UNIVALI'))
    def test_uf_sozinha_fica_na_descricao(self):
        self.assertEqual(separar_descricao('Prêmio - Lages, SC.'), ('Prêmio - Lages, SC.', None))
    def test_universidade_pontificia(self):
        self.assertEqual(separar_descricao('3º Lugar, Pontifícia Universidade do Rio Grande do Sul - PUCRS.'),
                         ('3º Lugar', 'Pontifícia Universidade do Rio Grande do Sul - PUCRS'))
    def test_universidad_espanhol(self):
        self.assertEqual(separar_descricao('Merito Acción Social, Universidad Austral de Chile.'),
                         ('Merito Acción Social', 'Universidad Austral de Chile'))
    def test_faculdade_e_universidade_juntas(self):
        self.assertEqual(separar_descricao('Acción Social, Facultad de Ciencias Ecómicas y Administrativas, Universidad Austral de Chile.'),
                         ('Acción Social', 'Facultad de Ciencias Ecómicas y Administrativas, Universidad Austral de Chile'))
    def test_nome_de_pessoa_nao_vira_instituicao(self):
        self.assertEqual(separar_descricao('Prêmio Fictício - Mérito Cultural, Pessoa Fictícia.'),
                         ('Prêmio Fictício - Mérito Cultural, Pessoa Fictícia.', None))
    def formacao(self):
        return {'periodo_original':'2024','ano_inicio':2024,'ano_fim':None,'ano_obtencao':None,
                'tipo_formacao':'Pós-doutorado','situacao':None,'curso':None,
                'instituicao':'Fundação Universidade Regional de Blumenau','sigla_instituicao':'FURB','pais':'Brasil'}
    def test_pos_doutorado_ano_isolado_preserva_nulo_com_aviso(self):
        curriculo={'formacao':[self.formacao()]}
        original=deepcopy(curriculo)
        self.assertEqual(conferir_campos(curriculo,'cv'),[])
        avisos=conferir_anomalias_fonte(curriculo,'cv')
        self.assertEqual(len(avisos),1)
        self.assertIn('sem inferir conclusão ou andamento',avisos[0])
        self.assertEqual(curriculo,original)
    def test_mestrado_sem_situacao_continua_erro(self):
        f=self.formacao(); f['tipo_formacao']='Mestrado'
        self.assertTrue(any('situacao obrigatório' in e for e in conferir_campos({'formacao':[f]},'cv')))
    def test_periodo_completo_sem_situacao_continua_erro(self):
        f=self.formacao(); f['periodo_original']='2024 - 2025';f['ano_fim']=2025
        self.assertTrue(any('situacao obrigatório' in e for e in conferir_campos({'formacao':[f]},'cv')))
    def test_ano_inconsistente_continua_erro(self):
        f=self.formacao(); f['ano_inicio']=2023
        self.assertTrue(any('situacao obrigatório' in e for e in conferir_campos({'formacao':[f]},'cv')))

if __name__=='__main__': unittest.main()
