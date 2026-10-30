"""Auditoria local de um pacote, sem aprovar, salvar CSVs ou alterar a fila."""

import argparse
import json
from pathlib import Path

from coleta.conferencia import conferir_conteudo, conferir_anomalias_fonte
from coleta.validacao import calcular_hash


def auditar_pacote(caminho):
    pacote = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
    conteudo = pacote.get("conteudo")
    if not isinstance(conteudo, dict) or pacote.get("hash_conteudo") != calcular_hash(conteudo):
        raise ValueError("O hash não corresponde ao conteúdo do pacote.")
    erros_locais = conteudo.get("erros_locais")
    erros = list(erros_locais) if isinstance(erros_locais, list) else ["Lista de erros locais inválida."]
    erros.extend(conferir_conteudo(conteudo))
    avisos = [aviso for item in conteudo["curriculos"] if isinstance(item, dict)
              for aviso in conferir_anomalias_fonte(item.get("dados"), item.get("referencia", "curriculo"))]
    return {"avisos": avisos, "lote_id": conteudo.get("lote_id"), "hash_conteudo": pacote["hash_conteudo"],
            "erros": list(dict.fromkeys(erros)), "total_curriculos": len(conteudo["curriculos"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pacote", type=Path)
    args = parser.parse_args(argv)
    try:
        resultado = auditar_pacote(args.pacote)
    except Exception as erro:
        print(f"Não foi possível auditar o pacote ({type(erro).__name__}). Confira o formato e a integridade.")
        return 1
    print(f"Currículos conferidos: {resultado['total_curriculos']}")
    print(f"Hash: {resultado['hash_conteudo']}")
    for aviso in resultado["avisos"]:
        print(f"AVISO DA FONTE: {aviso}")
    for erro in resultado["erros"]:
        print(erro)
    if resultado["erros"]:
        print("REVISAR: a conferência local encontrou divergências.")
        return 1
    print("Conferência local sem divergências. O pacote continua sujeito à revisão e confirmação de salvamento.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
