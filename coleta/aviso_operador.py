"""Chama a atenção do operador quando a coleta precisa de uma ação humana.

Só avisa: não clica, não lê o desafio e não tenta resolvê-lo. Qualquer falha de
som é ignorada, pois o aviso nunca pode interromper a coleta.
"""
import sys


def _tocar_som():
    try:
        import winsound
    except ImportError:
        sys.stdout.write("\a")
        sys.stdout.flush()
        return
    try:
        winsound.Beep(1000, 300)
        winsound.Beep(1400, 300)
    except Exception:
        pass  # sem placa de som ou sem permissão: o texto no terminal basta


def avisar(mensagem):
    if not isinstance(mensagem, str) or not mensagem.strip():
        raise ValueError("Informe a mensagem do aviso.")
    print()
    print("!" * 72)
    print(f"ATENÇÃO: {mensagem}")
    print("!" * 72)
    try:
        _tocar_som()
    except Exception:
        pass
