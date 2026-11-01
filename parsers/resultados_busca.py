import re

from bs4 import BeautifulSoup

# O navegador confere a página depois da leitura com \s e trim() do JavaScript.
# O conjunto abaixo é o dele: inclui U+FEFF e não inclui U+0085 nem U+001C a U+001F,
# que o split() do Python trata como espaço. Sem isso, um desses caracteres numa
# descrição faz a conferência acusar "os resultados mudaram" sempre na mesma página.
_ESPACOS = ("\t\n\v\f\r \u00a0\u1680" + "".join(chr(c) for c in range(0x2000, 0x200B))
            + "\u2028\u2029\u202f\u205f\u3000\ufeff")
_SEQUENCIA_ESPACOS = re.compile("[" + re.escape(_ESPACOS) + "]+")


def _texto_como_o_navegador(textos) -> str:
    partes = [texto.strip(_ESPACOS) for texto in textos]
    return _SEQUENCIA_ESPACOS.sub(" ", " ".join(x for x in partes if x)).strip(_ESPACOS)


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

        nome = _texto_como_o_navegador(link.strings)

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

        descricao = _texto_como_o_navegador(copia.strings)

        resultados.append({
            "posicao": len(resultados) + 1,
            "nome": nome,
            "descricao": descricao,
            "acao_detalhe": acao_detalhe,
        })

    return resultados