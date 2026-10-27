import unittest

from parsers.orientacoes import extrair_orientacoes


class TestSupervisaoPosdoc(unittest.TestCase):
    def extrair(self, texto, tipo="Supervisão de pós-doutorado", situacao="Concluídas"):
        html = f'''<div><a name="Orientacoes"></a><div class="data-cell">
          <div class="inst_back">Orientações {situacao}</div>
          <div class="cita-artigos">{tipo}</div>
          <span class="transform">{texto}</span></div></div>'''
        return extrair_orientacoes(html)[0]

    def test_extrai_formato_curto_sem_inventar_curso_ou_papel(self):
        registro = self.extrair('Pessoa Fictícia. 2020. Universidade Fictícia, . Professor Exemplo.')
        self.assertEqual(registro, {
            "situacao": "Concluída", "tipo_orientacao": "Supervisão de pós-doutorado",
            "ano": 2020, "curso": None, "instituicao": "Universidade Fictícia", "papel": None,
        })

    def test_formato_curto_nao_se_aplica_a_outra_categoria(self):
        registro = self.extrair('Pessoa Fictícia. 2020. Universidade Fictícia, . Professor Exemplo.',
                                tipo='Dissertação de mestrado')
        self.assertIsNone(registro['ano'])
        self.assertIsNone(registro['instituicao'])

    def test_preserva_papel_quando_explicito(self):
        registro = self.extrair('Pessoa Fictícia. 2020. Universidade Fictícia, . Supervisor: Professor Exemplo.')
        self.assertEqual(registro['papel'], 'Supervisor')

    def test_em_andamento_continua_usando_inicio(self):
        registro = self.extrair('Pessoa Fictícia. Início: 2026. Supervisão de pós-doutorado. (Supervisor).',
                                situacao='em andamento')
        self.assertEqual(registro['ano'], 2026)
        self.assertEqual(registro['situacao'], 'Em andamento')


if __name__ == '__main__':
    unittest.main()
