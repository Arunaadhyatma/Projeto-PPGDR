from tratamento.gravacao import transacao_gravacao, bloquear_coleta
import argparse
import json
from pathlib import Path
from uuid import uuid4

from coleta.coletar_egressos import (preparar_curriculos, mostrar_resumo, salvar_curriculos)
from coleta.validacao import (registrar_parecer, verificar_liberacao)
from coleta.limpeza_validacao import descartar_lote
from coleta.persistencia_fila import preparar_atualizacao_filas, gravar_atualizacao_filas
from coleta.conferencia import conferir_conteudo, conferir_anomalias_fonte
from coleta.validacao import ValidacaoPendenteError
from coleta.rascunho_lote import bloquear_pacotes


def revisar_lote(caminho: Path, hash_revisado: str) -> None:
    # Impede atualizar a evidência enquanto a revisão/salvamento está aberto.
    with bloquear_pacotes(Path(caminho).parent):
        _revisar_lote_bloqueado(caminho, hash_revisado)


def _revisar_lote_bloqueado(caminho: Path, hash_revisado: str) -> None:
    caminho = Path(caminho)

    with caminho.open(encoding="utf-8") as arquivo:
        pacote = json.load(arquivo)

    conteudo = pacote["conteudo"]
    lote_id = conteudo.get("lote_id")

    if not isinstance(lote_id, str) or not lote_id.strip():
        raise ValueError("Pacote sem identificação do lote.")

    print(f"Lote: {lote_id}")
    for item in conteudo.get("curriculos", []):
        if isinstance(item, dict):
            for aviso in conferir_anomalias_fonte(item.get("dados"), item.get("referencia", "curriculo")):
                print(f"AVISO DA FONTE: {aviso}")
    print("Registre o resultado da revisão realizada no ChatGPT.")
    print()

    escolha = input(
        "Parecer: [A]provado ou [R]evisar? "
    ).strip().lower()

    if escolha not in ("a", "r"):
        print("Opção inválida. Nenhum dado foi persistido.")
        return

    observacoes = input("Observações da revisão: ").strip()

    if escolha == "a":
        erros_atuais = conferir_conteudo(conteudo)
        if erros_atuais:
            for erro in erros_atuais:
                print(erro)
            raise ValidacaoPendenteError(
                "A conferência local atual encontrou divergências. Reprocesse o pacote antes da aprovação."
            )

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

    with bloquear_coleta():
        curriculos = [item["dados"] for item in itens]
        preparados = preparar_curriculos(curriculos)
        plano_filas = preparar_atualizacao_filas(curriculos, preparados)

        mostrar_resumo(preparados)
        with transacao_gravacao():
            salvar_curriculos(preparados)
            gravar_atualizacao_filas(plano_filas)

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
        if isinstance(erro, (ValidacaoPendenteError, ValueError)):
            print(str(erro))
        print(
            "Se houve início de gravação, confira os arquivos "
            "antes de repetir."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
