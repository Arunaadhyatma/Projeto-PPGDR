"""Lê declarações explícitas de mestrado no resumo, sem completar a formação."""

import re
import unicodedata


def _normalizar(texto):
    if not isinstance(texto, str):
        return ''
    texto = unicodedata.normalize('NFD', texto.casefold())
    return ' '.join(''.join(c for c in texto if not unicodedata.combining(c)).split())


def prioridade_formacao(texto):
    """Pistas de busca; pós-graduação genérica não comprova mestrado."""
    texto = _normalizar(texto)
    regional = bool(re.search(r'\bdesenvolvimento regional\b', texto))
    instituicao = bool(re.search(r'\bfurb\b|\b(?:fundacao )?universidade regional de blumenau\b', texto))
    titulacao = bool(re.search(r'\b(?:mestr[ea]|mestrado|mestrand[oa]|pos[- ]graduad[oa])\b', texto))
    return 2 * regional + 2 * instituicao + titulacao


def menciona_mestrado_em_andamento(texto, instituicoes):
    """Pista para inspeção, sem comprovar conclusão ou alterar a formação."""
    texto = _normalizar(texto)
    texto = re.sub(r'["“”‘’\u0027]', '', texto).replace('–', '-').replace('—', '-')
    aliases = '|'.join(re.escape(x) for x in sorted(instituicoes, key=len, reverse=True))
    padrao = (r'\b(?:mestrand[oa]\s+em|mestrado\s+em\s+andamento\s+em)\s+'
              r'desenvolvimento regional(?:\s*-\s*politicas publicas)?'
              r'(?:\s*,?\s*(?:pela|pelo|na|no|da|do)\s+|\s*[,;/]\s*|\s*\(\s*)'
              r'(?:' + aliases + r')(?=\s*(?:[(),.;:]|$))')
    for match in re.finditer(padrao, texto):
        prefixo = re.split(r'[.;:!?]', texto[:match.start()])[-1]
        if not re.search(r'\b(?:nao|sem|nunca|pretende|interesse|candidato|candidata)\b', prefixo):
            return True
    return False


def extrair_mencoes_mestrado(texto, instituicoes):
    if not isinstance(texto, str):
        return []
    texto = _normalizar(texto)
    aliases = '|'.join(re.escape(x) for x in sorted(instituicoes, key=len, reverse=True))
    padrao = (
        r'\b(?:mestre|mestra|mestrado)(?:\s*\((?P<ano_nivel>[0-9]{4})\))?\s+'
        r'(?:em\s+|pel[oa]\s+(?:programa|curso)\s+de\s+(?:pos[- ]graduacao\s+em\s+)?)'
        r'desenvolvimento regional(?:\s*\(\s*ppgdr\s*\))?'
        r'(?:\s+(?:pela|pelo|na|no|da|do)\s+|\s*[,;/–-]\s*|\s*\(\s*)(?:' + aliases + r')'
        r'(?=\s*(?:[(),.;:]|$|em\s+[0-9]{4}\b))'
        r'(?:\s*\(\s*furb\s*\))?'
        r'(?:\s*\((?P<ano_instituicao>[0-9]{4})\))?'
    )
    mencoes = []
    for match in re.finditer(padrao, texto):
        prefixo = re.split(r'[.;:!?]', texto[:match.start()])[-1]
        if re.search(r'\b(?:nao|sem|nunca|pretende|interesse|candidato|candidata)\b', prefixo):
            continue
        if re.search(r'\b(?:professor|professora|docente|orientador|orientadora|coordenador|coordenadora|curso|programa)'
                     r'\s+(?:(?:titular|adjunto)\s+)?(?:no|do|de|junto ao)\s*$', prefixo):
            continue
        anos = sorted({int(a) for a in (match['ano_nivel'], match['ano_instituicao']) if a})
        mencoes.append({'curso': 'Desenvolvimento Regional', 'instituicao': 'FURB', 'anos_mencionados': anos})
    return mencoes
