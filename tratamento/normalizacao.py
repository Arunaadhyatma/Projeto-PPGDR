import re

def normalizar_periodo(periodo_original: str, texto_original: str = "") -> dict:
    """
    Extrai informações temporais básicas da formação.
    """

    periodo = periodo_original.strip().lower()

    anos = [
        int(ano)
        for ano in re.findall(r"\b\d{4}\b", periodo)
    ]

    ano_inicio = anos[0] if anos else None
    ano_fim = None

    if "interrompida" in periodo:
        match_interrupcao = re.search(
            r"Ano de interrupção:\s*(\d{4})",
            texto_original,
            flags=re.IGNORECASE
        )

        if match_interrupcao:
            ano_fim = int(match_interrupcao.group(1))

    elif len(anos) >= 2:
        ano_fim = anos[1]

    return {
        "ano_inicio": ano_inicio,
        "ano_fim": ano_fim
    }

def identificar_tipo_formacao(texto: str) -> str | None:
    """
    Identifica o tipo de formação a partir do texto original.
    """

    texto_lower = texto.lower()

    if "doutorado" in texto_lower:
        return "Doutorado"

    if "mestrado" in texto_lower:
        return "Mestrado"

    if "especialização" in texto_lower or "especializacao" in texto_lower:
        return "Especialização"

    if "graduação" in texto_lower or "graduacao" in texto_lower:
        return "Graduação"

    if "curso técnico" in texto_lower or "curso tecnico" in texto_lower:
        return "Curso Técnico/profissionalizante"

    if "ensino médio" in texto_lower or "ensino medio" in texto_lower:
        return "Ensino Médio"

    return None

def identificar_situacao(texto: str, periodo_original: str) -> str | None:
    """
    Identifica a situação da formação.
    """

    combinado = f"{periodo_original} {texto}".lower()

    if "interrompid" in combinado:
        return "Interrompida"

    if "em andamento" in combinado:
        return "Em andamento"

    if "conclu" in combinado:
        return "Concluída"

    anos = re.findall(
        r"\b\d{4}\b",
        periodo_original
    )

    if len(anos) >= 2:
        return "Concluída"

    return None

def extrair_instituicao(texto: str) -> str | None:
    """
    Extrai instituição, sigla e país do registro de formação.
    Remove previamente informações complementares que aparecem
    depois dos dados instituicionais.
    """

    if not texto:
        return {"instituicao": None, "sigla_instituicao": None, "pais": None}

    partes = [
        parte.strip().strip(".")
        for parte in texto.split(",")
    ]

    if len(partes) < 3:
        return {"instituicao": texto, "sigla_instituicao": None, "pais": None}

    pais = partes[-1]
    sigla = partes[-2]

    instituicao = ", ".join(partes[:-2])

    return {"instituicao": instituicao, "sigla_instituicao": sigla, "pais": pais}

def extrair_curso(texto: str) -> str | None:
    """
    Faz uma primeira tentativa de extrair o nome do curso.
    """

    padroes = [
        r"Graduação em andamento em (.+?)\.",
        r"Graduação interrompida em \d{4} em (.+?)\.",
        r"Graduação em (.+?)\.",
        r"Curso técnico/profissionalizante em andamento em (.+?)\.",
        r"Mestrado em (.+?)\.",
        r"Doutorado em (.+?)\.",
        r"Especialização em (.+?)\.",
    ]

    for padrao in padroes:
        match = re.search(padrao, texto, flags=re.IGNORECASE)

        if match:
            return match.group(1).strip()

    return None

def normalizar_formacao(registro: dict) -> dict:
    """
    Converte um registro bruto extraído do HTML
    em um registro estruturado.
    """

    periodo_original = registro["periodo_original"]

    descricao = registro["descricao_formacao"]

    instituicao_original = registro["instituicao_original"]

    informacao_interrupcao = registro.get("informacao_interrupcao")

    periodo = normalizar_periodo(periodo_original, informacao_interrupcao or "")

    instituicao = extrair_instituicao(instituicao_original)

    return {
        "periodo_original": periodo_original,
        "ano_inicio": periodo["ano_inicio"],
        "ano_fim": periodo["ano_fim"],

        "tipo_formacao": identificar_tipo_formacao(descricao),
        "situacao": identificar_situacao(descricao, periodo_original),
        "curso": extrair_curso(descricao),
        "instituicao": instituicao["instituicao"],
        "sigla_instituicao": instituicao["sigla_instituicao"],
        "pais": instituicao["pais"]
    }

def extrair_dados_vinculo(texto: str) -> dict:
    """
    Extrai somente os campos necessários do vínculo.

    Campos adicionais do Lattes, como carga horária,
    são utilizados apenas como delimitadores e não
    são incorporados à base analítica.
    """

    texto = " ".join(texto.split())

    resultado = {"vinculo": None, "enquadramento_funcional": None, "regime": None}

    match_vinculo = re.search(
        r"Vínculo:\s*(.*?)"
        r"(?=,\s*(?:Enquadramento Funcional|"
        r"Carga horária|Regime):|$)",
        texto, flags=re.IGNORECASE)

    if match_vinculo:
        resultado["vinculo"] = (match_vinculo.group(1).strip().rstrip(".,"))

    match_enquadramento = re.search(
        r"Enquadramento Funcional:\s*(.*?)"
        r"(?=,\s*(?:Carga horária|Regime):|$)",
        texto, flags=re.IGNORECASE)

    if match_enquadramento:
        resultado["enquadramento_funcional"] = (match_enquadramento.group(1).strip().rstrip(".,"))

    match_regime = re.search(
        r"Regime:\s*(.*?)"
        r"(?=,\s*Carga horária:|$)",
        texto, flags=re.IGNORECASE)

    if match_regime:
        resultado["regime"] = (match_regime.group(1).strip().rstrip("."))

    return resultado

def normalizar_atuacao_profissional(registro: dict) -> dict:
    """
    Converte um registro bruto de Atuação Profissional
    em dados estruturados para análise.
    """

    periodo_original = registro["periodo_original"]
    instituicao_original = registro["instituicao"]
    texto_vinculo = registro["texto_vinculo"]

    periodo = normalizar_periodo(periodo_original)

    instituicao = extrair_instituicao(instituicao_original)

    vinculo = extrair_dados_vinculo(texto_vinculo)

    return {
        "periodo_original": periodo_original,
        "ano_inicio": periodo["ano_inicio"],
        "ano_fim": periodo["ano_fim"],
        "instituicao": instituicao["instituicao"],
        "sigla_instituicao": instituicao["sigla_instituicao"],
        "pais": instituicao["pais"],
        "vinculo": vinculo["vinculo"],
        "enquadramento_funcional": vinculo["enquadramento_funcional"],
        "regime": vinculo["regime"]
    }