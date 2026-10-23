import re

from bs4 import BeautifulSoup

def _parece_periodo_atividade(texto: str) -> bool:
    """
    Reconhece períodos encontrados nas atividades do Lattes.
    """

    padrao = (
        r"^(?:\d{1,2}/)?\d{4}\s*-\s*"
        r"(?:Atual|(?:\d{1,2}/)?\d{4})$"
    )

    return bool(
        re.match(padrao, texto.strip(), flags=re.IGNORECASE)
    )

def _extrair_cargo_funcao(texto: str) -> str | None:
    """
    Extrai apenas informações explicitamente marcadas pelo Lattes como 'Cargo ou função'.
    """

    linhas = [
        linha.strip() for linha in texto.splitlines() if linha.strip()
    ]

    if not linhas:
        return None

    if linhas[0].lower() != "cargo ou função":
        return None

    if len(linhas) < 2:
        return None

    return " ".join(linhas[1:])

def extrair_atividades_profissionais(html: str) -> list[dict]:
    """
    Extrai as atividades declaradas dentro da seção 'Atuação Profissional' do Currículo Lattes.
    """

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs = {"name": "AtuacaoProfissional"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_ = "data-cell")

    if container is None:
        return []

    elementos = container.find_all("div", recursive = False)

    atividades = []

    instituicao_atual = None
    secao_atual = None
    atividade_atual = None

    i = 0

    while i < len(elementos):
        elemento = elementos[i]
        classes = elemento.get("class", [])

        if "inst_back" in classes:
            instituicao_atual = elemento.get_text(" ", strip = True)
            secao_atual = None
            atividade_atual = None

            i += 1
            continue

        texto_esquerda = elemento.get_text(" ", strip = True)

        if "subtit-1" in classes:
            secao_atual = texto_esquerda
            atividade_atual = None

            i += 2
            continue

        if i + 1 >= len(elementos):
            break

        elemento_direita = elementos[i + 1]

        texto_direita = elemento_direita.get_text("\n", strip = True)

        if secao_atual != "Atividades":
            i += 2
            continue

        if _parece_periodo_atividade(texto_esquerda):
            atividade_atual = {"instituicao_original": instituicao_atual, "periodo_original": texto_esquerda, "texto_atividade": " ".join(texto_direita.split()), "cargo_funcao": None}
            atividades.append(atividade_atual)

        elif atividade_atual is not None:
            cargo_funcao = (_extrair_cargo_funcao(texto_direita))

            if cargo_funcao:
                atividade_atual["cargo_funcao"] = cargo_funcao

        i += 2

    return atividades