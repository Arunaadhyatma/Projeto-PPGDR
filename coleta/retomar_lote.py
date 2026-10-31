"""Retoma um pacote parcial já reprocessado, sem refazer extrações concluídas."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from coleta.coleta_lote_assistida import executar_lote


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pacote',type=Path)
    args=parser.parse_args(argv)
    pacote=json.loads(args.pacote.read_text(encoding='utf-8'))
    selecionados=deepcopy(pacote['conteudo']['contexto_lote']['selecionados'])
    for item in selecionados:item['status_coleta']='pendente'
    print('RETOMADA DE LOTE — CAPTCHA MANUAL')
    print('Extrações concluídas serão preservadas. Inspeções anteriores serão conferidas com os resultados atuais.')
    try:
        executar_lote(selecionados,pasta=args.pacote.parent,pacote_anterior=args.pacote)
    except (ValueError,RuntimeError) as erro:
        print(f'Retomada interrompida: {erro}')
        return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
