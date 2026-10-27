"""Regra de progresso da fila; este módulo não grava arquivos."""

import re
from copy import deepcopy


def marcar_coletados(fila: dict, confirmacoes: list[dict]) -> dict:
    """Devolve uma cópia atualizada para vínculos com salvamento confirmado.

    A chamada não comprova persistência. O fluxo de salvamento deve fornecer
    confirmações somente depois que os CSVs forem gravados com sucesso.
    Não associa pessoas por nome nem infere ausência de currículo.
    """
    if not isinstance(fila, dict) or not isinstance(fila.get("candidatos"), list):
        raise ValueError("A fila deve conter uma lista de candidatos.")
    if not isinstance(confirmacoes, list):
        raise ValueError("As confirmações devem ser uma lista.")

    atualizada = deepcopy(fila)
    indice = {}
    for candidato in atualizada["candidatos"]:
        if not isinstance(candidato, dict):
            raise ValueError("Candidato inválido na fila.")
        identificador = candidato.get("id_fila")
        if not isinstance(identificador, str) or not identificador.strip():
            raise ValueError("Candidato sem identificação válida.")
        if identificador in indice:
            raise ValueError("Identificador repetido na fila.")
        indice[identificador] = candidato

    vistos = set()
    for confirmacao in confirmacoes:
        if not isinstance(confirmacao, dict):
            raise ValueError("Confirmação inválida.")
        identificador = confirmacao.get("id_fila")
        if not isinstance(identificador, str) or identificador not in indice:
            raise ValueError("Confirmação sem candidato correspondente na fila.")
        if identificador in vistos:
            raise ValueError("Candidato repetido nas confirmações.")
        vistos.add(identificador)
        candidato = indice[identificador]

        nivel = confirmacao.get("nivel_formacao")
        ano = confirmacao.get("ano_defesa_informado")
        if nivel not in ("Mestrado", "Doutorado") or nivel != candidato.get("nivel_formacao"):
            raise ValueError("Nível da confirmação não corresponde à fila.")
        if isinstance(ano, bool) or not isinstance(ano, int) or ano != candidato.get("ano_defesa_informado"):
            raise ValueError("Ano da confirmação não corresponde à fila.")
        id_pesquisa = confirmacao.get("id_pesquisa")
        if not isinstance(id_pesquisa, str) or not re.fullmatch(r"EGR_\d{4,}", id_pesquisa):
            raise ValueError("Identificador de pesquisa inválido.")
        anterior = candidato.get("id_pesquisa")
        if anterior is not None and anterior != id_pesquisa:
            raise ValueError("Candidato já associado a outro identificador de pesquisa.")
        if candidato.get("status_coleta") not in ("pendente", "coletado"):
            raise ValueError("O estado atual exige conferência antes de marcar a coleta.")
        candidato["status_coleta"] = "coletado"
        candidato["id_pesquisa"] = id_pesquisa

    return atualizada
