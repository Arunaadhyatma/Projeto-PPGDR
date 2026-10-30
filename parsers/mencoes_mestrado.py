"""Lê declarações explícitas de mestrado no resumo, sem completar a formação."""

import re
import unicodedata


def extrair_mencoes_mestrado(texto, instituicoes):
    if not isinstance(texto, str):
        return []
    texto = unicodedata.normalize('NFD', texto.casefold())
    texto = ' '.join(''.join(c for c in texto if not unicodedata.combining(c)).split())
    aliases = '|'.join(re.escape(x) for x in sorted(instituicoes, key=len, reverse=True))
    padrao = (
        r'\b(?:mestre|mestra|mestrado)(?:\s*\((?P<ano_nivel>[0-9]{4})\))?\s+em\s+'
        r'desenvolvimento regional(?:\s+(?:pela|na)\s+|\s*,\s*)(?:' + aliases + r')'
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
