import re

from bs4 import BeautifulSoup


def _extrair_numero(texto: str) -> int | None:
    """
    Extrai um valor inteiro de um campo de citações.
    """

    if not texto:
        return None

    # O Lattes pode exibir 1.234, 1,234 ou 1 234; zero é um valor válido.
    match = re.search(r"\d{1,3}(?:[.,\s\u00a0]\d{3})+\b|\d+", texto)

    return int(re.sub(r"\D", "", match.group())) if match else None


def _extrair_data(texto: str) -> str | None:
    """
    Extrai a data informada para a fonte de citações.
    """

    match = re.search(
        r"Data:\s*(\d{2}/\d{2}/\d{4})",
        texto,
        flags=re.IGNORECASE
    )

    return match.group(1) if match else None


def extrair_citacoes(html: str) -> list[dict]:
    """
    Extrai os indicadores de citações informados
    no Currículo Lattes.
    """

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs={"name": "Citacoes"})

    if ancora is None:
        return []

    container = ancora.find_parent("div", class_="data-cell")

    if container is None:
        container = soup

    registros = []

    for elemento in container.select(".science_cont"):
        fonte_elemento = elemento.select_one(".web_s")

        if fonte_elemento is None:
            continue

        fonte = fonte_elemento.get_text(" ", strip=True)

        trabalhos_elemento = elemento.select_one(".trab")
        citacoes_elemento = elemento.select_one(".cita")

        texto = elemento.get_text(" ", strip=True)

        registros.append({
            "fonte": fonte,
            "total_trabalhos": _extrair_numero(
                trabalhos_elemento.get_text(" ", strip=True)
                if trabalhos_elemento else ""
            ),
            "total_citacoes": _extrair_numero(
                citacoes_elemento.get_text(" ", strip=True)
                if citacoes_elemento else ""
            ),
            "data_referencia_fonte": _extrair_data(texto)
        })

    return registros
