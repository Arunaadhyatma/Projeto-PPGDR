import re

from bs4 import BeautifulSoup


def _extrair_linhas_registro(bloco) -> list[str]:
    """
    Separa as linhas lógicas de um registro do Lattes,
    utilizando as tags <br> como delimitadores.

    Elementos auxiliares da interface, como tooltips,
    são removidos antes da leitura.
    """

    bloco_soup = BeautifulSoup(str(bloco), "lxml")

    conteudo = bloco_soup.find("div", class_="layout-cell-pad-5")

    if conteudo is None:
        return []

    for tooltip in conteudo.select(".tooltip-oasis"):
        tooltip.decompose()

    for br in conteudo.find_all("br"):
        br.replace_with("\n")

    texto = conteudo.get_text("", strip=False)

    linhas = [
        " ".join(linha.split())
        for linha in texto.splitlines()
        if linha.strip()
    ]

    return linhas


def extrair_formacao(html: str) -> list[dict]:
    """
    Extrai formação acadêmica/titulação e pós-doutorado.

    Não coleta títulos de trabalhos, orientadores,
    bolsas, palavras-chave ou áreas de atuação.
    """

    soup = BeautifulSoup(html, "lxml")

    registros = []

    secoes = [
        "FormacaoAcademicaTitulacao",
        "FormacaoAcademicaPosDoutorado",
    ]

    for nome_secao in secoes:
        ancora = soup.find("a", attrs={"name": nome_secao})

        if ancora is None:
            continue

        container = ancora.find_next("div", class_="data-cell")

        if container is None:
            continue

        blocos = container.find_all("div", recursive=False)

        for i in range(0, len(blocos) - 1, 2):
            periodo = blocos[i].get_text(" ", strip=True)

            linhas = _extrair_linhas_registro(blocos[i + 1])

            if not linhas:
                continue

            descricao_formacao = linhas[0]

            instituicao_original = (
                linhas[1] if len(linhas) >= 2 else None
            )

            informacao_interrupcao = next(
                (
                    linha
                    for linha in linhas[2:]
                    if linha.lower().startswith(
                        "ano de interrupção:"
                    )
                ),
                None,
            )

            # Preserva o inteiro declarado, inclusive anômalo; a conferência
            # sinaliza a fonte sem substituir pelo período ou pelo ano da fila.
            anos_obtencao = set()
            for linha in linhas[2:]:
                obtencao = re.search(
                    r"(?:^|,\s*)Ano de Obtenção:\s*([0-9]+)\.?\s*$",
                    linha,
                    flags=re.IGNORECASE,
                )
                if obtencao:
                    anos_obtencao.add(int(obtencao.group(1)))
            if len(anos_obtencao) > 1:
                raise ValueError("O registro contém anos de obtenção conflitantes.")

            registros.append({
                "periodo_original": periodo,
                "descricao_formacao": descricao_formacao,
                "instituicao_original": instituicao_original,
                "informacao_interrupcao": informacao_interrupcao,
                "ano_obtencao": next(iter(anos_obtencao), None),
            })

    return registros
