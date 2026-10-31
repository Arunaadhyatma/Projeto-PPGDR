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

    if "pós-doutorado" in texto_lower or "pos-doutorado" in texto_lower:
        return "Pós-doutorado"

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

    if texto_lower.startswith("aperfeiçoamento em "):
        return "Aperfeiçoamento"

    if texto_lower.startswith("ensino fundamental"):
        return "Ensino Fundamental"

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
        r"Curso técnico/profissionalizante em (.+?)\.",
        r"Mestrado em andamento em (.+?)\.",
        r"Mestrado em (.+?)\.",
        r"Doutorado em andamento em (.+?)\.",
        r"(?:Doutorado|Mestrado) interrompido em \d{4} em (.+?)\.",
        r"Doutorado em (.+?)\.",
        r"Especialização em andamento em (.+?)\.",
        r"Especialização interrompida em \d{4} em (.+?)\.",
        r"Especialização em (.+?)\.",
        r"Aperfeiçoamento em andamento em (.+?)\.",
        r"Aperfeiçoamento interrompido em \d{4} em (.+?)\.",
        r"Aperfeiçoamento em (.+?)\.",
    ]

    for padrao in padroes:
        # O ponto só termina o nome ao final da descrição ou antes do
        # complemento de carga horária. Abreviações internas são preservadas.
        match = re.search(
            padrao + r"(?=\s*(?:$|\(Carga horária:))",
            texto,
            flags=re.IGNORECASE,
        )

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
        "ano_obtencao": registro.get("ano_obtencao"),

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
        resultado["vinculo"] = match_vinculo.group(1).strip().rstrip(".,") or None

    match_enquadramento = re.search(
        r"Enquadramento Funcional:\s*(.*?)"
        r"(?=,\s*(?:Carga horária|Regime):|$)",
        texto, flags=re.IGNORECASE)

    if match_enquadramento:
        resultado["enquadramento_funcional"] = match_enquadramento.group(1).strip().rstrip(".,") or None

    match_regime = re.search(
        r"Regime:\s*(.*?)"
        r"(?=,\s*Carga horária:|$)",
        texto, flags=re.IGNORECASE)

    if match_regime:
        resultado["regime"] = match_regime.group(1).strip().rstrip(".") or None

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

def normalizar_periodo_atividade(periodo_original: str) -> dict:
    """
    Extrai mês e ano de início/fim de uma atividade.
    """

    padrao = (
        r"^(?:(\d{1,2})/)?(\d{4})\s*-\s*"
        r"(?:Atual|(?:(\d{1,2})/)?(\d{4}))$"
    )

    match = re.match(
        padrao,
        periodo_original.strip(),
        flags=re.IGNORECASE
    )

    if not match:
        return {
            "mes_inicio": None,
            "ano_inicio": None,
            "mes_fim": None,
            "ano_fim": None
        }

    return {
        "mes_inicio": int(match.group(1)) if match.group(1) else None,
        "ano_inicio": int(match.group(2)),
        "mes_fim": int(match.group(3)) if match.group(3) else None,
        "ano_fim": int(match.group(4)) if match.group(4) else None
    }

def normalizar_atividade_profissional(registro: dict) -> dict:
    """
    Converte uma atividade bruta em dados estruturados para análise.
    """

    periodo = normalizar_periodo_atividade(
        registro["periodo_original"]
    )

    instituicao = extrair_instituicao(
        registro["instituicao_original"]
    )

    texto = registro["texto_atividade"]

    partes = [
        parte.strip()
        for parte in texto.split(",", 1)
    ]

    tipo_atividade = partes[0] if partes else None

    contexto_atividade = (
        partes[1].strip().rstrip(".")
        if len(partes) > 1
        else None
    )

    return {
        "periodo_original": registro["periodo_original"],
        "mes_inicio": periodo["mes_inicio"],
        "ano_inicio": periodo["ano_inicio"],
        "mes_fim": periodo["mes_fim"],
        "ano_fim": periodo["ano_fim"],
        "instituicao": instituicao["instituicao"],
        "sigla_instituicao": instituicao["sigla_instituicao"],
        "pais": instituicao["pais"],
        "tipo_atividade": tipo_atividade,
        "contexto_atividade": contexto_atividade,
        "cargo_funcao": registro["cargo_funcao"]
    }
