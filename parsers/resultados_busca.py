from bs4 import BeautifulSoup


def extrair_resultados_busca(html: str) -> list[dict]:
    """Extrai candidatos da página de resultados, sem abrir currículos."""

    soup = BeautifulSoup(html, "lxml")
    resultados = []

    for item in soup.select(".resultado > ol > li"):
        link = item.select_one(
            'a[href^="javascript:abreDetalhe("]'
        )

        if link is None:
            continue

        nome = " ".join(link.get_text(" ", strip=True).split())

        if not nome:
            continue

        acao_detalhe = link["href"]

        # Trabalha em uma cópia para separar nome e descrição.
        copia = BeautifulSoup(str(item), "lxml")

        for auxiliar in copia.select("script, style"):
            auxiliar.decompose()

        link_copia = copia.select_one(
            'a[href^="javascript:abreDetalhe("]'
        )

        if link_copia is not None:
            link_copia.decompose()

        descricao = " ".join(
            copia.get_text(" ", strip=True).split()
        )

        resultados.append({
            "posicao": len(resultados) + 1,
            "nome": nome,
            "descricao": descricao,
            "acao_detalhe": acao_detalhe,
        })

    return resultados