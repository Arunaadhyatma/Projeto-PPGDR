"""Regra de progresso da fila; este módulo não grava arquivos."""

import re
from copy import deepcopy
from datetime import date


def marcar_nao_localizados(
    fila: dict, ids_fila: list[str], *, data_busca: str, observacao: str,
) -> dict:
    """Registra decisão humana de busca, sem inferir inexistência de currículo.

    Não grava arquivos. A data é a da busca informada pelo usuário.
    """
    if not isinstance(fila, dict) or not isinstance(fila.get("candidatos"), list):
        raise ValueError("A fila deve conter uma lista de candidatos.")
    if not isinstance(data_busca, str):
        raise ValueError("Informe a data da busca no formato AAAA-MM-DD.")
    try:
        data = date.fromisoformat(data_busca)
    except ValueError:
        raise ValueError("Informe uma data válida no formato AAAA-MM-DD.") from None
    if data.isoformat() != data_busca or data > date.today():
        raise ValueError("A data deve estar no formato AAAA-MM-DD e não pode ser futura.")
    if not isinstance(observacao, str) or not observacao.strip():
        raise ValueError("Descreva a busca realizada.")
    if (not isinstance(ids_fila, list) or not ids_fila
            or any(not isinstance(x, str) or not x.strip() for x in ids_fila)
            or len(set(ids_fila)) != len(ids_fila)):
        raise ValueError("Informe identificadores de fila válidos, sem repetições.")
    atualizada = deepcopy(fila)
    indice = {}
    for candidato in atualizada["candidatos"]:
        if not isinstance(candidato, dict):
            raise ValueError("Candidato inválido na fila.")
        chave = candidato.get("id_fila")
        if not isinstance(chave, str) or not chave.strip() or chave in indice:
            raise ValueError("Identificador ausente ou repetido na fila.")
        indice[chave] = candidato
    for chave in ids_fila:
        candidato = indice.get(chave)
        if candidato is None:
            raise ValueError("Identificador não encontrado na fila.")
        if candidato.get("status_coleta") != "pendente" or candidato.get("id_pesquisa") is not None:
            raise ValueError("Somente candidatos pendentes e sem coleta associada podem ser marcados.")
        candidato["status_coleta"] = "nao_localizado"
        candidato["busca_sem_curriculo"] = {
            "data_busca": data_busca,
            "observacao": observacao.strip(),
        }
    return atualizada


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
