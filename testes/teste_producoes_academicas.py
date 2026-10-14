from parsers.producoes_academicas import extrair_producoes_academicas


with open(
    "dados/restritos/curriculo_teste_producoes.html",
    "r",
    encoding="utf-8"
) as arquivo:
    html = arquivo.read()


producoes = extrair_producoes_academicas(html)

print(f"Produções encontradas: {len(producoes)}")
print()

tipos = {}

for producao in producoes:
    tipo = producao["tipo_producao"]

    tipos[tipo] = tipos.get(tipo, 0) + 1


for tipo, quantidade in tipos.items():
    print(f"{tipo}: {quantidade}")

print()

for numero, producao in enumerate(producoes, start=1):
    print(f"Produção {numero}")

    for campo, valor in producao.items():
        print(f"{campo}: {valor}")

    print("-" * 80)