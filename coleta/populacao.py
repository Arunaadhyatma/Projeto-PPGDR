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
                "fundacao universidade regional de blumenau - furb", "universidade regional de blumenau - furb"}


def instituicao_e_furb(texto):
    """Tolera pontuação final da frase sem modificar a instituição observada."""
    return normalizar(texto).rstrip(". ") in INSTITUICOES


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
        r"desenvolvimento regional(?:\s*-\s*capes\s+[1-7]|\s*\(capes\s+[1-7]\))?", curso
    ) is not None


def validar_populacao(curriculo):
    """Requer mestrado concluído em Desenvolvimento Regional na FURB.

    O resumo pode confirmar o curso omitido na formação quando há um único
    mestrado concluído na FURB sem curso declarado. Não altera o registro original.
    Resumo isolado ou curso explicitamente divergente não bastam.
    """
    formacoes = curriculo.get("formacao") if isinstance(curriculo, dict) else None
    if isinstance(formacoes, list):
        for numero, f in enumerate(formacoes, 1):
            if not isinstance(f, dict):
                continue
            if (normalizar(f.get("tipo_formacao")) == "mestrado"
                    and curso_e_desenvolvimento_regional(f.get("curso"))
                    and instituicao_e_furb(f.get("instituicao"))
                    and normalizar(f.get("situacao")) == "concluida"):
                return {"formacao_numero": numero, "criterio": "Mestrado concluído em Desenvolvimento Regional na FURB"}
    if isinstance(formacoes, list):
        sem_curso = [(n, f) for n, f in enumerate(formacoes, 1)
                     if isinstance(f, dict) and normalizar(f.get("tipo_formacao")) == "mestrado"
                     and (f.get("curso") is None or isinstance(f.get("curso"), str) and not f["curso"].strip())
                     and instituicao_e_furb(f.get("instituicao"))
                     and normalizar(f.get("situacao")) == "concluida"]
        mencoes = extrair_mencoes_mestrado(curriculo.get("resumo_curriculo"), INSTITUICOES)
        if len(sem_curso) == 1 and mencoes:
            return {"formacao_numero": sem_curso[0][0],
                    "criterio": "Mestrado concluído em Desenvolvimento Regional na FURB",
                    "fonte_curso": "resumo_curriculo", "mencoes_resumo": mencoes}
    raise ForaDaPopulacaoError(
        "Não foi confirmado mestrado concluído em Desenvolvimento Regional na FURB. "
        "Currículo não incluído no lote; a ausência dessa evidência não comprova inexistência da formação."
    )
