from bs4 import BeautifulSoup


def extrair_resumo(html: str) -> str | None:
    """Extrai o resumo, sem a indicação de autoria da interface."""

    soup = BeautifulSoup(html, "lxml")

    resumo = soup.select_one("p.resumo")

    if resumo is None:
        return None

    for elemento in resumo.select("span.texto"):
        indicacao = " ".join(elemento.get_text(" ", strip=True).split())

        if indicacao == "(Texto informado pelo autor)":
            elemento.decompose()

    for quebra in resumo.find_all("br"):
        quebra.replace_with(" ")

    texto = " ".join(resumo.get_text(separator="", strip=False).split())

    return texto or None