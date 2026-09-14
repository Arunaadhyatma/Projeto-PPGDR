from pathlib import Path

from parsers.formacao import extrair_formacao
from parsers.atuacao_profissional import extrair_atuacao_profissional

from tratamento.normalizacao import (
    normalizar_formacao,
    normalizar_atuacao_profissional
)


# ============================================================
# FORMAÇÃO ACADÊMICA
# ============================================================

caminho_formacao = Path(
    "dados/restritos/curriculo_02_formacao.html"
)

html_formacao = caminho_formacao.read_text(
    encoding="utf-8"
)

registros_formacao = extrair_formacao(
    html_formacao
)

formacoes_normalizadas = [
    normalizar_formacao(registro)
    for registro in registros_formacao
]

print("=" * 80)
print("FORMAÇÃO ACADÊMICA")
print("=" * 80)

print(
    f"Registros encontrados: "
    f"{len(formacoes_normalizadas)}"
)

print()

for numero, registro in enumerate(
    formacoes_normalizadas,
    start=1
):
    print(f"Registro {numero}")

    for campo, valor in registro.items():
        print(f"{campo}: {valor}")

    print("-" * 80)


# ============================================================
# ATUAÇÃO PROFISSIONAL
# ============================================================

caminho_atuacao = Path(
    "dados/restritos/curriculo_02_atuacao.html"
)

html_atuacao = caminho_atuacao.read_text(
    encoding="utf-8"
)

registros_atuacao = extrair_atuacao_profissional(
    html_atuacao
)

atuacoes_normalizadas = [
    normalizar_atuacao_profissional(registro)
    for registro in registros_atuacao
]

print()
print("=" * 80)
print("ATUAÇÃO PROFISSIONAL")
print("=" * 80)

print(
    f"Vínculos encontrados: "
    f"{len(atuacoes_normalizadas)}"
)

print()

for numero, registro in enumerate(
    atuacoes_normalizadas,
    start=1
):
    print(f"Vínculo {numero}")

    for campo, valor in registro.items():
        print(f"{campo}: {valor}")

    print("-" * 80)