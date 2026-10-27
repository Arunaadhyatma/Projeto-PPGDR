import re

from bs4 import BeautifulSoup


def _identificar_situacao(texto: str) -> str | None:
    """
    Identifica se a orientação está em andamento ou concluída.
    """

    texto = texto.lower()

    if "andamento" in texto:
        return "Em andamento"

    if "conclu" in texto:
        return "Concluída"

    return None


def _extrair_ano(texto: str, situacao: str) -> int | None:
    """
    Extrai o ano de início ou conclusão da orientação.
    """

    if situacao == "Em andamento":
        match = re.search(
            r"Início:\s*(\d{4})",
            texto,
            flags=re.IGNORECASE
        )

        return int(match.group(1)) if match else None

    match = re.search(
        r"\b((?:19|20)\d{2})\.\s*"
        r"(?:\d+\s*f\.\s*)?"
        r"(?=Dissertação|Tese|Trabalho|Iniciação|Monografia|Supervisão|Orientação)",
        texto,
        flags=re.IGNORECASE
    )

    return int(match.group(1)) if match else None


def _extrair_curso(texto: str) -> str | None:
    """
    Extrai o curso vinculado à orientação.
    """

    match = re.search(
        r"\((?:Mestrado(?: Profissional)?|Doutorado|Graduação|Graduando|"
        r"Aperfeiçoamento/Especialização|Especialização)"
        r"\s+em\s+([^)]+)\)",
        texto,
        flags=re.IGNORECASE
    )

    return match.group(1).strip() if match else None


def _extrair_instituicao(texto: str) -> str | None:
    """
    Extrai a instituição onde ocorreu a orientação.
    """

    match = re.search(
        # Esta vírgula integra o nome do Instituto Federal; uma vírgula
        # posterior continua delimitando o financiador, quando informado.
        r"\)\s*-\s*(Instituto Federal de Educação,\s*Ciência e Tecnologia[^,.]*|[^,.]+)",
        texto,
        flags=re.IGNORECASE,
    )

    return match.group(1).strip() if match else None


def _extrair_papel(texto: str) -> str | None:
    """
    Identifica o papel exercido na orientação.
    """

    if re.search(r"\bCoorientador\b", texto, flags=re.IGNORECASE):
        return "Coorientador"

    if re.search(r"\bOrientador\b", texto, flags=re.IGNORECASE):
        return "Orientador"

    if re.search(r"\bSupervisor\b", texto, flags=re.IGNORECASE):
        return "Supervisor"

    return None


def extrair_orientacoes(html: str) -> list[dict]:
    """
    Extrai orientações e supervisões em andamento e concluídas.
    """

    # O CDP já entrega Unicode. Preserva os acentos mesmo em documentos
    # extensos que ainda declaram uma codificação antiga no cabeçalho.
    soup = BeautifulSoup(html, "html.parser")

    ancora = soup.find("a", attrs={"name": "Orientacoes"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_="data-cell")

    if container is None:
        return []

    orientacoes = []

    for elemento in container.select("span.transform"):
        situacao_elemento = elemento.find_previous("div", class_="inst_back")
        tipo_elemento = elemento.find_previous("div", class_="cita-artigos")

        if situacao_elemento is None or tipo_elemento is None:
            continue

        situacao = _identificar_situacao(
            situacao_elemento.get_text(" ", strip=True)
        )

        if situacao is None:
            continue

        tipo_orientacao = tipo_elemento.get_text(" ", strip=True)

        texto = " ".join(
            elemento.get_text(" ", strip=True).split()
        )

        ano = _extrair_ano(texto, situacao)
        instituicao = _extrair_instituicao(texto)

        # Formato observado: Pessoa. 2020. Universidade Exemplo, . Professor.
        # O cabeçalho identifica a supervisão; não se infere o papel do nome.
        if (
            situacao == "Concluída"
            and tipo_orientacao.casefold() == "supervisão de pós-doutorado"
        ):
            supervisao = re.search(
                r"(?:^|\.\s+)((?:19|20)\d{2})\.\s+([^,.]+),\s*\.",
                texto,
            )
            if supervisao:
                if ano is None:
                    ano = int(supervisao.group(1))
                if instituicao is None:
                    instituicao = supervisao.group(2).strip() or None

        orientacoes.append({
            "situacao": situacao,
            "tipo_orientacao": tipo_orientacao,
            "ano": ano,
            "curso": _extrair_curso(texto),
            "instituicao": instituicao,
            "papel": _extrair_papel(texto)
        })

    return orientacoes
