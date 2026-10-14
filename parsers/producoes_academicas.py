import re

from bs4 import BeautifulSoup


SUBCATEGORIAS = {
    "Artigos completos publicados em periódicos": "Artigo",
    "Livros publicados/organizados ou edições": "Livro",
    "Capítulos de livros publicados": "Capítulo de livro"
}


def _extrair_texto_producao(elemento) -> str:
    """
    Extrai o texto bibliográfico da produção,
    removendo elementos auxiliares do Lattes.
    """

    copia = BeautifulSoup(str(elemento), "lxml")

    for auxiliar in copia.select(".informacao-artigo, .citado"):
        auxiliar.decompose()

    return copia.get_text(" ", strip=True)


def _extrair_ano(elemento, texto: str) -> int | None:
    """
    Extrai o ano da produção.
    """

    ano_elemento = elemento.select_one(
        'span.informacao-artigo[data-tipo-ordenacao="ano"]'
    )

    if ano_elemento:
        ano = ano_elemento.get_text(" ", strip=True)

        if ano.isdigit():
            return int(ano)

    anos = re.findall(r"\b(?:19|20)\d{2}\b", texto)

    return int(anos[-1]) if anos else None


def _extrair_doi(elemento) -> str | None:
    """
    Extrai e normaliza o DOI, quando disponível.
    """

    doi_elemento = elemento.select_one("a.icone-doi[href]")

    if doi_elemento is None:
        return None

    doi = doi_elemento.get("href", "")

    doi = re.sub(
        r"^https?://(?:dx\.)?doi\.org/",
        "",
        doi,
        flags=re.IGNORECASE
    )

    return doi or None


def extrair_producoes_academicas(html: str) -> list[dict]:
    """
    Extrai artigos, livros e capítulos de livros da seção Produções do Currículo Lattes.
    """

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs={"name": "ProducoesCientificas"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_="data-cell")

    if container is None:
        return []

    producoes = []

    for elemento in container.select("span.transform"):
        subcategoria_elemento = elemento.find_previous("div", class_="cita-artigos")

        if subcategoria_elemento is None:
            continue

        subcategoria = subcategoria_elemento.get_text(" ", strip=True)

        tipo_producao = SUBCATEGORIAS.get(subcategoria)

        if tipo_producao is None:
            continue

        texto = _extrair_texto_producao(elemento)

        producoes.append({
            "tipo_producao": tipo_producao, "ano": _extrair_ano(elemento, texto),
            "doi": _extrair_doi(elemento), "texto_original": texto
        })

    return producoes