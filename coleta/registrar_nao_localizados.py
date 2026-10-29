"""Registra candidatos cujo currículo não foi localizado em busca manual."""
import argparse
from datetime import date
import json
from pathlib import Path

from coleta.persistencia_fila import gravar_atualizacao_filas
from coleta.progresso_fila import marcar_nao_localizados


def registrar_nao_localizados(
    nivel, ids_fila, *, data_busca, observacao, pasta=Path("dados/restritos"),
) -> bool:
    arquivos = {"Mestrado": "fila_candidatos_mestrado.json",
                "Doutorado": "fila_candidatos_doutorado.json"}
    if nivel not in arquivos:
        raise ValueError("Escolha Mestrado ou Doutorado.")
    caminho = Path(pasta) / arquivos[nivel]
    if caminho.is_symlink():
        raise ValueError("A fila não pode ser um link simbólico.")
    original = caminho.read_bytes()
    fila = json.loads(original.decode("utf-8-sig"))
    atualizada = marcar_nao_localizados(
        fila, ids_fila, data_busca=data_busca, observacao=observacao,
    )
    selecionados = [c for c in atualizada["candidatos"] if c["id_fila"] in ids_fila]
    if any(c.get("nivel_formacao") != nivel for c in selecionados):
        raise ValueError("O nível dos candidatos não corresponde à fila escolhida.")
    print("Candidatos que ficarão como CURRÍCULO NÃO LOCALIZADO:")
    for candidato in selecionados:
        print(f"{candidato['id_fila']} — {candidato['nome_busca']} — {candidato['ano_defesa_informado']}")
    print(f"Data da busca: {data_busca}")
    print(f"Observação: {observacao.strip()}")
    print("Eles sairão dos lotes de pendentes e não serão marcados como coletados.")
    while True:
        resposta = input("Confirmar atualização da fila? [S/N]: ").strip().casefold()
        if resposta == "n":
            print("Cancelado. Nenhum arquivo foi alterado.")
            return False
        if resposta == "s":
            break
        print("Digite S ou N.")
    texto = json.dumps(atualizada, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    gravar_atualizacao_filas([(caminho, original, texto)])
    print(f"Fila atualizada: {len(selecionados)} candidatos não localizados. Nenhum CSV foi alterado.")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nivel", required=True, choices=("Mestrado", "Doutorado"))
    parser.add_argument("--ids", nargs="+", required=True)
    parser.add_argument("--data", default=date.today().isoformat(), help="Data da busca: AAAA-MM-DD; padrão: hoje")
    parser.add_argument("--observacao", required=True)
    args = parser.parse_args()
    try:
        registrar_nao_localizados(args.nivel, args.ids, data_busca=args.data,
                                  observacao=args.observacao)
    except (KeyboardInterrupt, EOFError):
        print("\nOperação interrompida. Confira a fila antes de repetir.")
        raise SystemExit(1) from None
    except Exception as erro:
        print(f"Atualização interrompida ({type(erro).__name__}). Confira os argumentos e a fila antes de repetir.")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
