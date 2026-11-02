"""Critério de inclusão da pesquisa, independente da seleção na busca."""
import unicodedata
import re
from parsers.mencoes_mestrado import extrair_mencoes_mestrado


def normalizar(texto):
    if not isinstance(texto, str):
        return ""
    texto = unicodedata.normalize("NFD", texto.casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


INSTITUICOES = {"fundacao universidade regional de blumenau", "universidade regional de blumenau", "furb",
                "fundacao universidade regional de blumenau - furb", "universidade regional de blumenau - furb",
                "furb - universidade regional de blumenau", "furb - fundacao universidade regional de blumenau"}


def instituicao_e_furb(texto):
    """Tolera pontuação final da frase sem modificar a instituição observada."""
    instituicao = re.sub(r'\s*[-–—]\s*', ' - ', normalizar(texto).rstrip('. '))
    return instituicao in INSTITUICOES


class ForaDaPopulacaoError(RuntimeError):
    """Sem evidência suficiente para incluir o currículo no lote."""


def curso_e_desenvolvimento_regional(texto, nivel="Mestrado"):
    """Compara o curso sem alterar a grafia coletada.

    Tolera uma repetição explícita do mesmo nível, como no campo originado
    de 'Mestrado em Mestrado Em Desenvolvimento Regional'.
    """
    nivel = normalizar(nivel)
    if nivel not in {"mestrado", "doutorado"}:
        return False
    curso = normalizar(texto)
    prefixo = nivel + " em "
    if curso.startswith(prefixo):
        curso = curso[len(prefixo):]
    # Complemento de avaliação observado no nome do curso. Só a comparação
    # desconsidera esse sufixo; o registro extraído mantém a grafia integral.
    return re.fullmatch(
        # Ponto final opcional após "regional": observado em doutorado real ("Desenvolvimento
        # Regional. (Conceito CAPES 5)").
        r"desenvolvimento regional\.?(?:\s*-\s*(?:conceito\s+)?capes\s+[1-7]|\s*\((?:conceito\s+)?capes\s+[1-7]\))?", curso
    ) is not None


def nivel_do_curriculo(curriculo):
    """Nível da fila de origem do currículo; sem origem registrada vale Mestrado."""
    origem = curriculo.get("origem_fila") if isinstance(curriculo, dict) else None
    nivel = origem.get("nivel_formacao") if isinstance(origem, dict) else None
    return nivel if nivel in ("Mestrado", "Doutorado") else "Mestrado"


def validar_populacao(curriculo, nivel="Mestrado"):
    """Inclui a formação do nível (concluída ou em andamento) em DR na FURB.

    Para o mestrado: o resumo pode confirmar o curso omitido na formação quando
    há um único mestrado na FURB sem curso declarado. Não altera situação, anos
    ou atualização. Resumo isolado ou curso explicitamente divergente não bastam.
    Para o doutorado só vale a formação declarada: o resumo não é usado como
    evidência (regra do mestrado, ainda sem caso real de doutorado que a justifique).
    """
    tipo = normalizar(nivel)
    if tipo not in {"mestrado", "doutorado"}:
        raise ValueError(f"Nível sem critério de inclusão definido: {nivel!r}.")
    rotulo = "Mestrado" if tipo == "mestrado" else "Doutorado"
    formacoes = curriculo.get("formacao") if isinstance(curriculo, dict) else None
    def evidencia(numero, formacao, **complementos):
        andamento = normalizar(formacao.get('situacao')) == 'em andamento'
        resultado = {"formacao_numero": numero, "criterio":
            f"{rotulo} em andamento em Desenvolvimento Regional na FURB, conforme Lattes"
            if andamento else f"{rotulo} concluído em Desenvolvimento Regional na FURB"}
        if andamento:
            resultado.update(situacao_lattes='Em andamento', conclusao_confirmada_no_lattes=False,
                             ultima_atualizacao_lattes=curriculo.get('ultima_atualizacao_lattes'))
            if tipo == "mestrado":
                # Coluna específica do mestrado; o equivalente do doutorado ainda
                # não foi decidido (pendência registrada).
                resultado.update(conclusao_mestrado_nao_atualizada=True)
        return {**resultado, **complementos}
    if isinstance(formacoes, list):
        # Prefere a formação concluída quando ambas as situações estão declaradas.
        for situacao in ('concluida', 'em andamento'):
            for numero, f in enumerate(formacoes, 1):
                if not isinstance(f, dict):
                    continue
                if (normalizar(f.get("tipo_formacao")) == tipo
                        and curso_e_desenvolvimento_regional(f.get("curso"), nivel)
                        and instituicao_e_furb(f.get("instituicao"))
                        and normalizar(f.get("situacao")) == situacao):
                    return evidencia(numero, f)
    if isinstance(formacoes, list) and tipo == "mestrado":
        sem_curso = [(n, f) for n, f in enumerate(formacoes, 1)
                     if isinstance(f, dict) and normalizar(f.get("tipo_formacao")) == "mestrado"
                     and (f.get("curso") is None or isinstance(f.get("curso"), str) and not f["curso"].strip())
                     and instituicao_e_furb(f.get("instituicao"))
                     and normalizar(f.get("situacao")) in {'concluida', 'em andamento'}]
        mencoes = extrair_mencoes_mestrado(curriculo.get("resumo_curriculo"), INSTITUICOES)
        if len(sem_curso) == 1 and mencoes:
            numero, f = sem_curso[0]
            return evidencia(numero, f, fonte_curso="resumo_curriculo", mencoes_resumo=mencoes)
    raise ForaDaPopulacaoError(
        f"Não foi confirmado {tipo} concluído ou em andamento em Desenvolvimento Regional na FURB. "
        "Currículo não incluído no lote; a ausência dessa evidência não comprova inexistência da formação."
    )


def metadados_mestrado(curriculo):
    """Sinalização metodológica sem alterar a situação declarada na formação."""
    try:
        evidencia = validar_populacao(curriculo)
    except ForaDaPopulacaoError:
        situacao = None
    else:
        situacao = curriculo['formacao'][evidencia['formacao_numero'] - 1]['situacao']
    return {'situacao_mestrado_lattes': situacao,
            'conclusao_mestrado_nao_atualizada': None if situacao is None else int(normalizar(situacao) == 'em andamento')}
