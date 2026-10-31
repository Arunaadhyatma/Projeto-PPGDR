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

    matches = list(re.finditer(
        r"\b((?:19|20)\d{2})\.\s*"
        r"(?:\d+\s*f\.\s*)?"
        r"(?=Dissertação|Tese|Trabalho|Iniciação|Monografia|Supervisão|Orientação)",
        texto,
        flags=re.IGNORECASE
    ))

    return int(matches[-1].group(1)) if matches else None


def _extrair_curso(texto: str) -> str | None:
    """
    Extrai o curso vinculado à orientação.
    """

    # Só lê o trecho estruturado após a data, nunca parênteses do título.
    texto = _trecho_academico(texto)
    # Neste formato o Lattes declara o curso sem um nível padronizado.
    # Exige o cabeçalho após o ano e o separador da instituição, evitando
    # interpretar parênteses do título como curso. Usa a última ocorrência.
    cabecalho_outras = r"^Orientação de outra natureza\.?"
    outras = list(re.finditer(
        cabecalho_outras + r"\s*\(((?:[^()]|\([^()]*\))+)\)\s*-\s*\S",
        texto,
        flags=re.IGNORECASE,
    ))
    if outras:
        curso = outras[-1].group(1).strip()
        curso = re.sub(
            r"^(?:Mestrado(?: Profissional)?|Doutorado|Graduação|Graduando|"
            r"Aperfeiçoamento/Especialização|Especialização)\s+em\s+",
            "", curso, flags=re.IGNORECASE,
        ).strip()
        return curso or None

    if re.search(cabecalho_outras, texto, flags=re.IGNORECASE):
        return None

    match = re.search(
        r"\((?:Mestrado(?: Profissional)?|Doutorado|Graduação|Graduando|"
        r"Aperfeiçoamento/Especialização|Especialização)"
        r"\s+em\s+",
        texto,
        flags=re.IGNORECASE
    )

    if match:
        profundidade = 1
        for posicao in range(match.end(), len(texto)):
            if texto[posicao] == "(":
                profundidade += 1
            elif texto[posicao] == ")":
                profundidade -= 1
                if profundidade == 0:
                    return texto[match.end():posicao].strip() or None
    return None


def _trecho_academico(texto: str) -> str:
    """Isola o cabeçalho após a data de conclusão ou de início."""
    marcadores = list(re.finditer(
        r"\b(?:19|20)\d{2}\.\s*(?:\d+\s*f\.\s*)?"
        r"(?=Dissertação\b|Tese\b|Trabalho\b|Iniciação\b|Monografia\b|Supervisão\b|Orientação\b)",
        texto, flags=re.IGNORECASE,
    ))
    return texto[marcadores[-1].end():] if marcadores else ""


def _extrair_instituicao(texto: str, tipo_orientacao: str | None = None) -> str | None:
    """
    Extrai a instituição onde ocorreu a orientação.
    """

    # O título pode conter ")-". A instituição só é procurada na parte
    # estruturada que começa após ano, folhas opcionais e tipo da orientação.
    trecho = _trecho_academico(texto)
    if not trecho and tipo_orientacao:
        # Há registros que omitem tipo e curso na linha, mas o cabeçalho
        # da seção declara o tipo. Só lê o separador imediatamente após Início.
        inicio = re.search(r"\bInício:\s*(?:19|20)\d{2}\s*-\s*(.+)$", texto, re.I)
        if inicio:
            trecho = tipo_orientacao + " - " + inicio.group(1)
    if not trecho:
        return None
    separador = re.search(r"\)\s*-\s*", trecho)
    if separador:
        instituicao = trecho[separador.end():]
    else:
        # Formatos observados sem curso entre parênteses.
        direto = re.match(r"(?:(?:Monografia|Iniciação Científica|Orientação de outra natureza|"
                          r"Dissertação|Tese|Trabalho de Conclusão de Curso)\.?\s*-\s*|"
                          r"Orientação de outra natureza\.\s+(?!(?:Orientador|Coorientador|Supervisor)\b))", trecho,
                          flags=re.IGNORECASE)
        if direto is None:
            return None
        instituicao = trecho[direto.end():]

    match = re.match(
        # Esta vírgula integra o nome do Instituto Federal; uma vírgula
        # posterior continua delimitando o financiador, quando informado.
        r"(Instituto Federal de Educação,\s*Ciência e Tecnologia[^,.]*|[^,.]+)",
        instituicao,
        flags=re.IGNORECASE,
    )

    return (match.group(1).strip() or None) if match else None


def _extrair_papel(texto: str) -> str | None:
    """
    Identifica o papel exercido na orientação.
    """

    # Exige uma marcação de papel, para não interpretar palavras do título.
    papeis = list(re.finditer(r"(?:\(\s*(Coorientador|Orientador|Supervisor)\s*\)|"
                             r"\b(Coorientador|Orientador|Supervisor)\s*:)", texto, re.I))
    if not papeis:
        return None
    papel = (papeis[-1][1] or papeis[-1][2]).casefold()
    return {"coorientador": "Coorientador", "orientador": "Orientador", "supervisor": "Supervisor"}[papel]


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
        instituicao = _extrair_instituicao(texto, tipo_orientacao)

        # Formato observado: Pessoa. 2020. Universidade Exemplo, Financiador.
        # O financiador também pode estar vazio: Universidade Exemplo, .
        # O cabeçalho identifica a supervisão; não se infere o papel do nome.
        if (
            situacao == "Concluída"
            and tipo_orientacao.casefold() == "supervisão de pós-doutorado"
        ):
            supervisao = re.search(
                r"(?:^|\.\s+)((?:19|20)\d{2})\.\s+([^,.]+),\s*[^.]*\.",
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
