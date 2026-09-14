import re

from bs4 import BeautifulSoup

def _parece_periodo(texto: str) -> bool:
    """
    Verifica se o texto possui o formato esperado
    para um período de vínculo institucional.
    """

    padrao = (
        r"^(?:\d{2}/)?\d{4}\s*-\s*"
        r"(?:Atual|(?:\d{2}/)?\d{4})$"
    )

    return bool(
        re.match(padrao, texto.strip(), flags=re.IGNORECASE)
    )

def extrair_atuacao_profissional(html: str) -> list[dict]:
    """
    Extrai os registros da seção 'Atuação profissional' de um Currículo Lattes.
    """

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs={"name": "AtuacaoProfissional"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_= "data-cell")

    if container is None:
        return []

    elementos = container.find_all("div", recursive = False)

    registros = []

    instituicao_atual = None
    secao_atual = None
    registro_atual = None

    i = 0

    while i < len(elementos):
        elemento = elementos[i]

        classes = elemento.get("class", [])

        if "inst_back" in classes:
            instituicao_atual = elemento.get_text(" ", strip = True)
            secao_atual = None
            registro_atual = None

            i += 1
            continue

        texto_esquerda = elemento.get_text(" ", strip = True)

        if "subtit-1" in classes:
            secao_atual = texto_esquerda

            print("SUBSEÇÃO:", repr(secao_atual))

            if secao_atual != "Vínculo institucional":
                registro_atual = None

            i += 2
            continue

        if i + 1 >= len(elementos):
            break

        elemento_direita = elementos[i + 1]

        texto_direita = elemento_direita.get_text(" ", strip = True)

        if secao_atual != "Vínculo institucional":
            i += 2
            continue

        print(
            "TESTANDO:",
            repr(texto_esquerda),
            "| seção:",
            repr(secao_atual),
            "| período:",
            _parece_periodo(texto_esquerda)
        )

        if _parece_periodo(texto_esquerda):
            registro_atual = {
                "instituicao": instituicao_atual,
                "periodo_original": texto_esquerda,
                "texto_vinculo": texto_direita,
                "outras_informacoes": None
            }

            registros.append(registro_atual)

        elif texto_esquerda == "Outras informações":
            if registro_atual is not None:
                registro_atual["outras_informacoes"] = (texto_direita)

        i += 2

    return registros