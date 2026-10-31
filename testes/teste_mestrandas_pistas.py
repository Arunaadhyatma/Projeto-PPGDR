import unittest
from copy import deepcopy
from parsers.mencoes_mestrado import prioridade_formacao, extrair_mencoes_mestrado, menciona_mestrado_em_andamento
from coleta.populacao import INSTITUICOES, validar_populacao, ForaDaPopulacaoError
from coleta.previa_candidato import resumo_compativel
from coleta.procurar_candidato import descricao_compativel
from coleta.verificacao_candidatos import descrever_resultado_formacao, SelecaoPendenteError, reprocessar_verificacao

class TestMestrandas2009(unittest.TestCase):
    FRASES = ('Mestranda em "Desenvolvimento Regional - Políticas Públicas" pela FURB.',
              'Mestranda em Desenvolvimento Regional, na Universidade Regional de Blumenau - FURB')
    def test_grafias_das_duas_candidatas_reconhecidas_como_pistas(self):
        for frase in self.FRASES:
            with self.subTest(frase=frase):
                self.assertTrue(resumo_compativel(frase))
                self.assertTrue(descricao_compativel({'descricao':frase},'Referência da fila'))
                self.assertEqual(prioridade_formacao(frase),5)
                self.assertFalse(extrair_mencoes_mestrado(frase,INSTITUICOES))
    def test_variacoes_masculino_aspas_travessao_e_nome_por_extenso(self):
        for frase in ('Mestrando em “Desenvolvimento Regional — Políticas Públicas” pela FURB.',
                      'Mestrando em Desenvolvimento Regional na Fundação Universidade Regional de Blumenau.',
                      'Mestrado em andamento em Desenvolvimento Regional, FURB.'):
            self.assertTrue(menciona_mestrado_em_andamento(frase,INSTITUICOES),frase)
    def test_curso_ou_instituicao_diferente_nao_e_pista_compativel(self):
        for frase in ('Mestranda em Administração na FURB. Desenvolvimento Regional.',
                      'Mestranda em Desenvolvimento Regional na Universidade Fictícia.',
                      'Não é mestranda em Desenvolvimento Regional na FURB.',
                      'Pretende ser mestranda em Desenvolvimento Regional na FURB.'):
            self.assertFalse(menciona_mestrado_em_andamento(frase,INSTITUICOES),frase)
    def dados(self):
        return {'formacao':[{'tipo_formacao':'Mestrado','curso':'Desenvolvimento Regional',
                'instituicao':'Fundação Universidade Regional de Blumenau','situacao':'Em andamento'}],
                'ultima_atualizacao_lattes':'04/12/2007'}
    def test_em_andamento_nao_comprova_conclusao(self):
        dados=self.dados();dados['resumo_curriculo']=self.FRASES[0]
        e=validar_populacao(dados)
        self.assertEqual(e['situacao_lattes'],'Em andamento')
        self.assertFalse(e['conclusao_confirmada_no_lattes'])
    def test_explicacao_preserva_evidencia_e_informa_data(self):
        registro={'elegivel':False,'dados':self.dados()};antes=deepcopy(registro)
        mensagem=descrever_resultado_formacao(registro)
        self.assertIn('declarado em andamento',mensagem)
        self.assertIn('04/12/2007',mensagem)
        self.assertEqual(registro,antes)
    def test_excecao_pendente_explica_situacao_sem_mudar_relatorio(self):
        relatorio={'estado':'sem_formacao','candidatos':[{'elegivel':False,'dados':self.dados()}]}
        antes=deepcopy(relatorio);erro=SelecaoPendenteError(relatorio)
        self.assertIn('declarado em andamento',str(erro))
        self.assertEqual(erro.verificacao_selecao,antes);self.assertEqual(relatorio,antes)
    def test_ambiguidade_entre_concluidos_continua_com_mensagem_propria(self):
        erro=SelecaoPendenteError({'estado':'ambiguo','candidatos':[]})
        self.assertIn('Mais de um currículo',str(erro))
    def test_conclusao_confirmada_mantem_mensagem(self):
        self.assertEqual(descrever_resultado_formacao({'elegivel':True}),
                         'Mestrado em Desenvolvimento Regional na FURB confirmado.')
    def test_mestrado_em_andamento_e_elegivel_sem_alterar_situacao(self):
        from coleta.verificacao_candidatos import registrar_candidato
        dados={**self.dados(),'html_validacao':'HTML fictício preservado'}
        antes=deepcopy(dados)
        r=registrar_candidato({'nome':'Pessoa Fictícia','descricao':''},1,dados)
        self.assertTrue(r['elegivel'])
        self.assertEqual(r['dados']['formacao'][0]['situacao'],'Em andamento')
        self.assertIn('04/12/2007',descrever_resultado_formacao(r))
        self.assertEqual(dados,antes)

if __name__=='__main__':unittest.main()
