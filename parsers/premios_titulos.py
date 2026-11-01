import re

from bs4 import BeautifulSoup

UF_BRASIL = set('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split())

def _instituicao_explicita(texto: str) -> bool:
    """Identifica entidades declaradas, sem usar cursos ou prêmios anteriores."""
    if texto in UF_BRASIL:
        return False  # Localização ao fim do título não é entidade concedente.
    # Grafias observadas no campo concedente; preserva a caixa da fonte.
    if texto.casefold() in {"apdesign", "fapergs", "univille", "fameblu", "cumulus association",
                            "vitru educação", "junior achievement santa catarina",
                            "ibes - instituto blumenauense de ensino superior",
                            "european communities trade mark association", "british council",
                            "uniasselvi", "open knowledge brasil", "esso",
                            "santander/universidad de la rioja"}:
        return True
    prefixo_conjunto = 'british council e '
    if texto.casefold().startswith(prefixo_conjunto):
        return _instituicao_explicita(texto[len(prefixo_conjunto):])
    if re.match(r"^(?:Cursos?|TCCs?|Engenharias?|Pedagogia|Administração|Ciências|Turma|"
                r"Primeir[oa]|Paraninfa|Professor[ae]?|Homenagead[oa])\b", texto, re.I):
        return False
    return bool(re.match(
        r"^(?:(?:Pontifícia|Pontificia)\s+Universidade|University|Universidade|Universidad|Facultad|Faculdade|Fundação|Federação|Instituto|Instituição|"
        r"Centro|Escola|Associação|Sociedade|Prefeitura|Ministério|Secretaria|"
        r"Governo|Conselho|Academia|Serviço|Sindicato|C[âãa]mara|Assembleia|Senado|Ordem|Polícia|Tribunal|Liga)\b",
        texto, re.I,
    ) or re.match(r"^(?:[A-Z][A-Z0-9]{1,}|UnC|CNPq)(?=\b|[-/])", texto))


def separar_descricao(descricao: str) -> tuple[str, str | None]:
    # Nomes de instituições podem conter vírgulas. Uma lista de cursos não
    # comprova instituição: nesse caso conserva-se a descrição completa.
    for virgula in reversed(list(re.finditer(",", descricao))):
        titulo = descricao[:virgula.start()].strip()
        entidade = descricao[virgula.end():].strip().removesuffix(".").strip()
        if titulo and _instituicao_explicita(entidade):
            if re.match(r'^(?:Universidad|Universidade)\b', entidade, re.I) and ',' in titulo:
                prefixo, unidade = titulo.rsplit(',', 1)
                if prefixo.strip() and re.match(r'^(?:Facultad|Faculdade)\s+de\s+\S', unidade.strip(), re.I):
                    titulo, entidade = prefixo.strip(), unidade.strip() + ', ' + entidade
            # Uma sequência final de siglas institucionais pertence ao mesmo
            # campo concedente. Preserva a lista sem mover siglas para o prêmio.
            if re.fullmatch(r"[A-Z][A-Z0-9]{1,}(?:[-/][A-Z0-9]+)*", entidade):
                while "," in titulo:
                    prefixo, sigla = titulo.rsplit(",", 1)
                    sigla = sigla.strip()
                    if (not prefixo.strip()
                            or not re.fullmatch(r"[A-Z][A-Z0-9]{1,}(?:[-/][A-Z0-9]+)*", sigla)
                            or not _instituicao_explicita(sigla)):
                        break
                    titulo, entidade = prefixo.strip(), sigla + ", " + entidade
            return titulo, entidade
    return descricao, None

def extrair_premios_titulos(html: str) -> list[dict]:
    """Extrai ano, prêmio/título e instituição concedente."""

    soup = BeautifulSoup(html, "lxml")

    ancora = soup.find("a", attrs = {"name": "PremiosTitulos"})

    if ancora is None:
        return []

    container = ancora.find_next("div", class_= "data-cell")

    if container is None:
        return []

    blocos = container.find_all("div", recursive= False)
    registros = []

    for i in range(0, len(blocos) - 1, 2):
        ano_texto = blocos[i].get_text(" ", strip= True)
        descricao = " ".join(
            blocos[i + 1].get_text(" ", strip= True).split()
        )

        if not descricao:
            continue

        ano = (
            int(ano_texto)
            if re.fullmatch(r"\d{4}", ano_texto)
            else None
        )

        premio_titulo, instituicao = separar_descricao(descricao)

        registros.append({
            "ano": ano,
            "premio_titulo": premio_titulo,
            "instituicao_concedente": instituicao or None,
        })

    return registros
