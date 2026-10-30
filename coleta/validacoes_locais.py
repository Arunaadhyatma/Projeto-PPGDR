import re
from datetime import datetime


CAMPOS_LISTAS = (
    "formacao",
    "atuacao_profissional",
    "atividades_profissionais",
    "producoes_academicas",
    "citacoes",
    "orientacoes",
    "premios_titulos",
)


def validar_curriculo(
    curriculo: dict,
    referencia: str,
) -> list[str]:
    """Verifica a estrutura básica, sem modificar o currículo."""

    erros = []

    if not isinstance(curriculo, dict):
        return [f"{referencia}: currículo deve ser um dicionário."]

    id_lattes = curriculo.get("id_lattes")

    if (
        not isinstance(id_lattes, str)
        or re.fullmatch(r"[0-9]{16}", id_lattes) is None
    ):
        erros.append(f"{referencia}: ID Lattes ausente ou inválido.")

    for campo in CAMPOS_LISTAS:
        if campo not in curriculo:
            erros.append(f"{referencia}: campo {campo} ausente.")
            continue

        registros = curriculo[campo]

        if not isinstance(registros, list):
            erros.append(f"{referencia}: {campo} deve ser uma lista.")
            continue

        for numero, registro in enumerate(registros, start=1):
            if not isinstance(registro, dict):
                erros.append(
                    f"{referencia}: {campo}, registro {numero}, "
                    "deve ser um dicionário."
                )

    if "resumo_curriculo" not in curriculo:
        erros.append(f"{referencia}: campo resumo_curriculo ausente.")
    else:
        resumo = curriculo["resumo_curriculo"]

        if resumo is not None and not isinstance(resumo, str):
            erros.append(
                f"{referencia}: resumo_curriculo deve ser texto ou None."
            )

    campo_data = "ultima_atualizacao_lattes"

    if campo_data not in curriculo:
        erros.append(f"{referencia}: campo {campo_data} ausente.")
    else:
        data = curriculo[campo_data]

        if data is not None:
            if (
                not isinstance(data, str)
                or re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", data) is None
            ):
                erros.append(
                    f"{referencia}: atualização deve usar DD/MM/AAAA."
                )
            else:
                try:
                    datetime.strptime(data, "%d/%m/%Y")
                except ValueError:
                    erros.append(
                        f"{referencia}: data de atualização inválida."
                    )

    html = curriculo.get("html_validacao")

    if not isinstance(html, str) or not html.strip():
        erros.append(
            f"{referencia}: HTML da extração ausente ou vazio."
        )

    from coleta.conferencia import conferir_campos, conferir_evidencia
    erros.extend(conferir_campos(curriculo, referencia))
    erros.extend(conferir_evidencia(curriculo, referencia))
    return erros
