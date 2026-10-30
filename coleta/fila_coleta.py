from copy import deepcopy


def selecionar_lote(
    candidatos: list[dict],
    *,
    nivel: str,
    ano: int | None = None,
    limite: int | None = None,
) -> list[dict]:
    """
    Seleciona candidatos pendentes na ordem da fila.

    Não modifica os registros originais nem inicia a coleta.
    """

    if nivel not in ("Mestrado", "Doutorado"):
        raise ValueError("Escolha Mestrado ou Doutorado.")

    if ano is not None:
        if isinstance(ano, bool) or not isinstance(ano, int):
            raise ValueError("O ano deve ser um número inteiro.")

    if limite is not None:
        if (
            isinstance(limite, bool)
            or not isinstance(limite, int)
            or limite <= 0
        ):
            raise ValueError("O limite deve ser um inteiro positivo.")

    if not isinstance(candidatos, list):
        raise ValueError("A fila deve ser uma lista de candidatos.")

    selecionados = []
    ids_encontrados = set()

    campos = (
        "id_fila",
        "nome_busca",
        "nivel_formacao",
        "ano_defesa_informado",
        "status_coleta",
    )

    for candidato in candidatos:
        if not isinstance(candidato, dict):
            raise ValueError("Cada candidato deve ser um dicionário.")

        if any(campo not in candidato for campo in campos):
            raise ValueError("Há candidato com campos obrigatórios ausentes.")

        id_fila = candidato["id_fila"]

        if not isinstance(id_fila, str) or not id_fila.strip():
            raise ValueError("Há candidato sem identificação válida.")

        if id_fila in ids_encontrados:
            raise ValueError("Há identificadores repetidos na fila.")

        ids_encontrados.add(id_fila)

        if not isinstance(candidato["nome_busca"], str) or not candidato["nome_busca"].strip():
            raise ValueError("Há candidato sem nome válido na fila.")
        if candidato["nivel_formacao"] not in ("Mestrado", "Doutorado"):
            raise ValueError("Há candidato com nível de formação inválido.")
        defesa = candidato["ano_defesa_informado"]
        if type(defesa) is not int or not 1900 <= defesa <= 2199:
            raise ValueError("Há candidato com ano de defesa inválido.")
        if not isinstance(candidato["status_coleta"], str) or not candidato["status_coleta"].strip():
            raise ValueError("Há candidato sem estado de coleta válido.")

        if candidato["status_coleta"] != "pendente":
            continue

        if candidato["nivel_formacao"] != nivel:
            continue

        if (
            ano is not None
            and candidato["ano_defesa_informado"] != ano
        ):
            continue

        selecionados.append(candidato)

    if limite is not None:
        selecionados = selecionados[:limite]

    return deepcopy(selecionados)
