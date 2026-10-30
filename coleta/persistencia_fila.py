"""Prepara o progresso antes dos CSVs e grava a fila após o sucesso."""

import json
import os
import tempfile
from pathlib import Path

from coleta.progresso_fila import marcar_coletados


def preparar_atualizacao_filas(curriculos, preparados, *, pasta=Path("dados/restritos")):
    origens = [c for c in curriculos if "origem_fila" in c]
    if not origens:
        return []  # Coletas de abas abertas continuam sem vínculo com fila.
    ids = {}
    for preparado in preparados:
        chave = preparado["id_lattes"]
        if chave in ids:
            raise ValueError("Currículo repetido entre os preparados.")
        ids[chave] = preparado["id_pesquisa"]
    grupos = {}
    arquivos = {"Mestrado": "fila_candidatos_mestrado.json",
                "Doutorado": "fila_candidatos_doutorado.json"}
    for curriculo in origens:
        origem = curriculo["origem_fila"]
        if not isinstance(origem, dict) or origem.get("nivel_formacao") not in arquivos:
            raise ValueError("Origem da fila inválida.")
        grupos.setdefault(origem["nivel_formacao"], []).append({
            **origem, "id_pesquisa": ids[curriculo["id_lattes"]]
        })
    plano = []
    for nivel, confirmacoes in grupos.items():
        caminho = Path(pasta) / arquivos[nivel]
        if caminho.is_symlink():
            raise ValueError("A fila não pode ser um link simbólico.")
        original = caminho.read_bytes()
        fila = json.loads(original.decode("utf-8-sig"))
        atualizada = marcar_coletados(fila, confirmacoes)
        if atualizada != fila:
            texto = json.dumps(atualizada, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            plano.append((caminho, original, texto))
    return plano


def gravar_atualizacao_filas(plano):
    """Confere versões anteriores e reverte falhas entre arquivos de fila."""
    from tratamento.gravacao import escrever_atomico, transacao_gravacao
    with transacao_gravacao():
        for caminho, original, texto in plano:
            if caminho.is_symlink() or caminho.read_bytes() != original:
                raise RuntimeError("A fila mudou durante o salvamento; progresso não atualizado.")
        for caminho, original, texto in plano:
            if caminho.is_symlink() or caminho.read_bytes() != original:
                raise RuntimeError("A fila mudou durante o salvamento; confira o progresso.")
            escrever_atomico(caminho, texto.encode("utf-8"))
