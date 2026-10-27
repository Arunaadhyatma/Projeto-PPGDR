from coleta.cdp_lattes import listar_abas_curriculos


def capturar_ids_curriculos() -> set[str]:
    """Registra as abas existentes antes de abrir outro currículo."""

    identificadores = set()

    for aba in listar_abas_curriculos():
        identificador = aba.get("id")

        if not isinstance(identificador, str) or not identificador:
            raise ValueError("Há uma aba sem identificação válida.")

        identificadores.add(identificador)

    return identificadores


def localizar_nova_aba_curriculo(
    ids_anteriores: set[str],
) -> dict | None:
    """
    Localiza uma única aba de currículo que surgiu depois.

    Ainda não verifica carregamento ou identidade da pessoa.
    """

    if (
        not isinstance(ids_anteriores, set)
        or any(
            not isinstance(item, str) or not item
            for item in ids_anteriores
        )
    ):
        raise ValueError("Informe o conjunto de abas anteriores.")

    novas = []

    for aba in listar_abas_curriculos():
        identificador = aba.get("id")

        if not isinstance(identificador, str) or not identificador:
            raise ValueError("Há uma aba sem identificação válida.")

        if identificador not in ids_anteriores:
            novas.append(aba)

    if not novas:
        return None

    if len(novas) > 1:
        raise RuntimeError(
            "Mais de uma nova aba de currículo foi encontrada. "
            "Confira o navegador antes de continuar."
        )

    return novas[0].copy()