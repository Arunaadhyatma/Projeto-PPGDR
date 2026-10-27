import json
import re
from pathlib import Path


def descartar_lote(caminho_pacote: Path) -> int:
    """
    Remove o pacote original e as revisões do mesmo lote.

    Confere todos os candidatos antes de iniciar a exclusão.
    Não remove pastas, CSVs ou arquivos de outros lotes.
    """

    caminho = Path(caminho_pacote)

    if caminho.is_symlink():
        raise ValueError("O pacote não pode ser um link simbólico.")

    caminho = caminho.resolve(strict=True)
    pasta = caminho.parent

    nome = re.fullmatch(r"lote_([0-9a-f]{32})\.json", caminho.name)

    if nome is None:
        raise ValueError("Selecione o pacote original do lote.")

    lote_id = nome.group(1)

    padrao = re.compile(
        rf"lote_{lote_id}"
        rf"(?:_revisao_[0-9a-f]{{32}})?\.json"
    )

    candidatos = [
        arquivo
        for arquivo in pasta.iterdir()
        if padrao.fullmatch(arquivo.name)
    ]

    for arquivo in candidatos:
        if arquivo.is_symlink() or not arquivo.is_file():
            raise ValueError("Arquivo de validação inválido.")

        if arquivo.resolve().parent != pasta:
            raise ValueError("Arquivo fora da pasta do lote.")

        with arquivo.open(encoding="utf-8") as entrada:
            pacote = json.load(entrada)

        conteudo = pacote["conteudo"]

        identificador = conteudo.get("lote_id")

        if identificador != lote_id:
            raise ValueError(
                "O identificador interno não corresponde ao lote."
            )

    # Remove revisões primeiro e o original por último.
    revisoes = [
        arquivo
        for arquivo in candidatos
        if arquivo != caminho
    ]

    for arquivo in revisoes:
        arquivo.unlink()

    caminho.unlink()

    return len(candidatos)