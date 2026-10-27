import json
from pathlib import Path

from coleta.fila_coleta import selecionar_lote


def escolher_lote(candidatos: list[dict], nivel: str) -> list[dict]:
    """Mostra os anos disponíveis e solicita os filtros do lote."""

    pendentes = selecionar_lote(candidatos, nivel=nivel)

    if not pendentes:
        print("Nenhum candidato pendente neste nível.")
        return []

    contagens = {}

    for candidato in pendentes:
        ano = candidato["ano_defesa_informado"]

        if isinstance(ano, bool) or not isinstance(ano, int):
            raise ValueError("Há candidato com ano de defesa inválido.")

        contagens[ano] = contagens.get(ano, 0) + 1

    print()
    print(f"Nível selecionado: {nivel}")
    print("Anos disponíveis:")

    for ano, quantidade in sorted(contagens.items()):
        print(f"  {ano}: {quantidade} pendentes")

    print()
    ano_texto = input(
        "Ano de defesa [Enter = todos]: "
    ).strip()

    ano = int(ano_texto) if ano_texto else None

    if ano is not None and ano not in contagens:
        raise ValueError("Não há candidatos pendentes nesse ano.")

    limite_texto = input(
        "Quantidade máxima [Enter = todos do filtro]: "
    ).strip()

    limite = int(limite_texto) if limite_texto else None

    return selecionar_lote(
        candidatos,
        nivel=nivel,
        ano=ano,
        limite=limite,
    )


def main():
    print("=" * 60)
    print("SELEÇÃO DO LOTE")
    print("=" * 60)
    print("1 - Mestrado")
    print("2 - Doutorado")
    print("0 - Cancelar")

    escolha = input("Escolha o nível: ").strip()

    if escolha == "0":
        print("Seleção cancelada.")
        return

    opcoes = {
        "1": (
            "Mestrado",
            Path("dados/restritos/fila_candidatos_mestrado.json"),
        ),
        "2": (
            "Doutorado",
            Path("dados/restritos/fila_candidatos_doutorado.json"),
        ),
    }

    if escolha not in opcoes:
        print("Opção inválida.")
        return

    nivel, caminho = opcoes[escolha]

    try:
        with caminho.open(encoding="utf-8") as arquivo:
            fila = json.load(arquivo)

        if not isinstance(fila, dict):
            raise ValueError("Formato da fila inválido.")

        candidatos = fila.get("candidatos")

        if not isinstance(candidatos, list):
            raise ValueError("A fila não contém uma lista de candidatos.")

        lote = escolher_lote(candidatos, nivel)

    except FileNotFoundError:
        print(f"Arquivo de fila não encontrado: {caminho}")
        return
    except (ValueError, TypeError):
        print("Não foi possível selecionar o lote.")
        print("Confira o formato da fila e informe números inteiros.")
        return

    print()
    print(f"PRÉVIA DO LOTE: {len(lote)} candidatos")

    for numero, candidato in enumerate(lote, start=1):
        print(
            f"{numero}. {candidato['nome_busca']} "
            f"— {candidato['ano_defesa_informado']}"
        )

    print()
    print("Nenhuma busca foi iniciada e a fila não foi modificada.")


if __name__ == "__main__":
    main()