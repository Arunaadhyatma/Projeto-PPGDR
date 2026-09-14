from coleta.navegador_lattes import coletar_curriculo_aberto


resultado = coletar_curriculo_aberto()

print("\nFORMAÇÃO ACADÊMICA\n")

for registro in resultado["formacao"]:
    print(registro)

print("\nATUAÇÃO PROFISSIONAL\n")

for registro in resultado["atuacao_profissional"]:
    print(registro)