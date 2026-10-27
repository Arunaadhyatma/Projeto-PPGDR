import argparse
import json
from pathlib import Path
from uuid import uuid4

from coleta.coletar_egressos import (preparar_curriculos, mostrar_resumo, salvar_curriculos)
from coleta.validacao import (registrar_parecer, verificar_liberacao)
from coleta.limpeza_validacao import descartar_lote
from coleta.persistencia_fila import preparar_atualizacao_filas, gravar_atualizacao_filas


def revisar_lote(caminho: Path, hash_revisado: str) -> None:
    caminho = Path(caminho)

    with caminho.open(encoding="utf-8") as arquivo:
        pacote = json.load(arquivo)

    conteudo = pacote["conteudo"]
    lote_id = conteudo.get("lote_id")

    if not isinstance(lote_id, str) or not lote_id.strip():
        raise ValueError("Pacote sem identificação do lote.")

    print(f"Lote: {lote_id}")
    print("Registre o resultado da revisão realizada no ChatGPT.")
    print()

    escolha = input(
        "Parecer: [A]provado ou [R]evisar? "
    ).strip().lower()

    if escolha not in ("a", "r"):
        print("Opção inválida. Nenhum dado foi persistido.")
        return

    observacoes = input("Observações da revisão: ").strip()

    atualizado = registrar_parecer(
        pacote,
        estado="aprovado" if escolha == "a" else "revisar",
        hash_revisado=hash_revisado,
        observacoes=observacoes,
    )

    # Preserva o pacote original e registra a revisão em outro arquivo.
    destino = caminho.with_name(
        f"{caminho.stem}_revisao_{uuid4().hex}.json"
    )

    with destino.open("x", encoding="utf-8") as arquivo:
        json.dump(
            atualizado,
            arquivo,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

    print()
    print(f"Revisão registrada em: {destino.resolve()}")

    if escolha == "r":
        print("Lote marcado para revisão. Salvamento bloqueado.")
        return

    conteudo = atualizado["conteudo"]

    verificar_liberacao(
        conteudo,
        conteudo["erros_locais"],
        atualizado["parecer"],
    )

    itens = conteudo["curriculos"]

    if not isinstance(itens, list) or not itens:
        raise ValueError("O pacote não contém um lote válido.")

    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("dados"), dict)
        for item in itens
    ):
        raise ValueError("O pacote contém currículos inválidos.")

    print(f"Currículos aprovados: {len(itens)}")

    confirmacao = input(
        "Deseja salvar esta coleta? [S/N]: "
    ).strip().lower()

    if confirmacao != "s":
        print("Salvamento cancelado.")
        print("Nenhum cadastro ou CSV analítico foi gravado.")

        manter = input(
            "Manter o pacote para retomar depois? [S/N]: "
        ).strip().lower()

        if manter == "n":
            removidos = descartar_lote(caminho)
            print(f"Lote descartado: {removidos} arquivos removidos.")
        else:
            print("Pacote e revisão mantidos para retomada.")

        return

    # A identificação e a persistência começam somente após o S.
    verificar_liberacao(
        conteudo,
        conteudo["erros_locais"],
        atualizado["parecer"],
    )

    curriculos = [item["dados"] for item in itens]
    preparados = preparar_curriculos(curriculos)
    plano_filas = preparar_atualizacao_filas(curriculos, preparados)

    mostrar_resumo(preparados)
    salvar_curriculos(preparados)

    try:
        gravar_atualizacao_filas(plano_filas)
    except Exception:
        print("Os CSVs foram salvos, mas a atualização da fila falhou.")
        print("Não repita o salvamento: será necessário reconciliar o progresso da fila.")
        raise

    print("Coleta salva com sucesso.")


def main():
    parser = argparse.ArgumentParser(
        description="Registra a revisão e confirma o salvamento de um lote."
    )
    parser.add_argument("pacote", type=Path)
    parser.add_argument("--hash-revisado", required=True)

    argumentos = parser.parse_args()

    try:
        revisar_lote(argumentos.pacote, argumentos.hash_revisado)
    except Exception as erro:
        print(f"Operação interrompida: {type(erro).__name__}")
        print(
            "Se houve início de gravação, confira os arquivos "
            "antes de repetir."
        )


if __name__ == "__main__":
    main()
