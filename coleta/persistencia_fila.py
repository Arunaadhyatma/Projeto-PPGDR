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
    """Substituição atômica por arquivo, sem sobrescrever mudanças concorrentes."""
    temporarios = []
    try:
        for caminho, original, texto in plano:
            if caminho.is_symlink() or caminho.read_bytes() != original:
                raise RuntimeError("A fila mudou durante o salvamento; progresso não atualizado.")
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=caminho.parent,
                                             prefix=".fila_", suffix=".tmp", delete=False) as arquivo:
                temporario = Path(arquivo.name)
                temporarios.append((temporario, caminho, original))
                arquivo.write(texto)
        for temporario, caminho, original in temporarios:
            if caminho.is_symlink() or caminho.read_bytes() != original:
                raise RuntimeError("A fila mudou durante o salvamento; confira o progresso.")
            os.replace(temporario, caminho)
    finally:
        for temporario, _, _ in temporarios:
            temporario.unlink(missing_ok=True)
