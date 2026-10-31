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
        r"desenvolvimento regional(?:\s*-\s*(?:conceito\s+)?capes\s+[1-7]|\s*\((?:conceito\s+)?capes\s+[1-7]\))?", curso
    ) is not None


def validar_populacao(curriculo):
    """Inclui mestrado concluído ou declarado em andamento na FURB.

    O resumo pode confirmar o curso omitido na formação quando há um único
    mestrado na FURB sem curso declarado. Não altera situação, anos ou atualização.
    Resumo isolado ou curso explicitamente divergente não bastam.
    """
    formacoes = curriculo.get("formacao") if isinstance(curriculo, dict) else None
    def evidencia(numero, formacao, **complementos):
        andamento = normalizar(formacao.get('situacao')) == 'em andamento'
        resultado = {"formacao_numero": numero, "criterio":
            "Mestrado em andamento em Desenvolvimento Regional na FURB, conforme Lattes"
            if andamento else "Mestrado concluído em Desenvolvimento Regional na FURB"}
        if andamento:
            resultado.update(situacao_lattes='Em andamento', conclusao_confirmada_no_lattes=False,
                             conclusao_mestrado_nao_atualizada=True,
                             ultima_atualizacao_lattes=curriculo.get('ultima_atualizacao_lattes'))
        return {**resultado, **complementos}
    if isinstance(formacoes, list):
        # Prefere a formação concluída quando ambas as situações estão declaradas.
        for situacao in ('concluida', 'em andamento'):
            for numero, f in enumerate(formacoes, 1):
                if not isinstance(f, dict):
                    continue
                if (normalizar(f.get("tipo_formacao")) == "mestrado"
                        and curso_e_desenvolvimento_regional(f.get("curso"))
                        and instituicao_e_furb(f.get("instituicao"))
                        and normalizar(f.get("situacao")) == situacao):
                    return evidencia(numero, f)
    if isinstance(formacoes, list):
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
        "Não foi confirmado mestrado concluído ou em andamento em Desenvolvimento Regional na FURB. "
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
