import re

from bs4 import BeautifulSoup

def extrair_premios_titulos(html: str) -> list[dict]:
    """Extrai ano, prêmio/título e instituição concedente."""

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs = {"name": "PremiosTitulos"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_= "data-cell")

    if container is None:
        return []

    blocos = container.find_all("div", recursive= False)
    registros = []

    for i in range(0, len(blocos) - 1, 2):
        ano_texto = blocos[i].get_text(" ", strip= True)
        descricao = " ".join(
            blocos[i + 1].get_text(" ", strip= True).split()
        )

        if not descricao:
            continue

        ano = (
            int(ano_texto)
            if re.fullmatch(r"\d{4}", ano_texto)
            else None
        )

        if "," in descricao:
            premio_titulo, instituicao = descricao.rsplit(",", 1)
            premio_titulo = premio_titulo.strip()
            instituicao = instituicao.strip().removesuffix(".").strip()
        else:
            premio_titulo = descricao
            instituicao = None

        registros.append({
            "ano": ano,
            "premio_titulo": premio_titulo,
            "instituicao_concedente": instituicao or None,
        })

    return registros