import re

import warnings
from coleta.populacao import validar_populacao, ForaDaPopulacaoError

from bs4 import BeautifulSoup

from coleta.cdp_lattes import listar_abas_curriculos, ler_html_aba

from parsers.formacao import extrair_formacao
from parsers.atuacao_profissional import extrair_atuacao_profissional
from parsers.atividades_profissionais import extrair_atividades_profissionais
from parsers.producoes_academicas import extrair_producoes_academicas
from parsers.citacoes import extrair_citacoes
from parsers.orientacoes import extrair_orientacoes
from parsers.premios_titulos import extrair_premios_titulos
from parsers.resumo import extrair_resumo

from tratamento.normalizacao import (
    normalizar_formacao,
    normalizar_atuacao_profissional,
    normalizar_atividade_profissional
)


def pagina_e_curriculo(pagina) -> bool:
    """
    Verifica se uma página aberta contém efetivamente
    um Currículo Lattes carregado.

    Não depende apenas da URL.
    """

    try:
        tem_formacao = (pagina.locator('a[name="FormacaoAcademicaTitulacao"]').count() > 0)

        tem_atuacao = (pagina.locator('a[name="AtuacaoProfissional"]').count() > 0)

        return tem_formacao or tem_atuacao

    except Exception:
        return False

def processar_pagina_curriculo(pagina) -> dict:
    """
    Recebe uma página do navegador que já contém
    um Currículo Lattes e retorna os dados
    normalizados de interesse da pesquisa.
    """

    return processar_html_curriculo(
        pagina.content(), pagina.locator("body").inner_text()
    )


def processar_html_curriculo(html: str, texto: str) -> dict:
    """Processa uma única fotografia do currículo já carregado."""
    formacoes_brutas = extrair_formacao(html)
    atuacoes_brutas = extrair_atuacao_profissional(html)
    atividades_brutas = extrair_atividades_profissionais(html)

    formacoes = [normalizar_formacao(registro) for registro in formacoes_brutas]

    atuacoes = [normalizar_atuacao_profissional(registro) for registro in atuacoes_brutas]

    atividades = [normalizar_atividade_profissional(registro) for registro in atividades_brutas]

    producoes = extrair_producoes_academicas(html)

    citacoes = extrair_citacoes(html)

    orientacoes = extrair_orientacoes(html)

    premios_titulos = extrair_premios_titulos(html)

    resumo_curriculo = extrair_resumo(html)

    ultima_atualizacao = extrair_ultima_atualizacao_texto(texto)

    return {
        "formacao": formacoes, 
        "atuacao_profissional": atuacoes, 
        "atividades_profissionais": atividades, 
        "producoes_academicas": producoes, 
        "citacoes": citacoes,
        "orientacoes": orientacoes,
        "premios_titulos": premios_titulos,
        "resumo_curriculo": resumo_curriculo,
        "ultima_atualizacao_lattes": ultima_atualizacao}

def obter_paginas_abertas(navegador) -> list:
    """
    Reúne todas as páginas abertas em todos os
    contextos disponíveis no navegador.
    """

    paginas = []

    for contexto in navegador.contexts:
        paginas.extend(contexto.pages)

    return paginas

def localizar_pagina_curriculo(paginas):
    """
    Localiza um único Currículo Lattes entre as
    páginas abertas.

    Mantém compatibilidade com o fluxo atual.
    """

    for pagina in reversed(paginas):
        if pagina_e_curriculo(pagina):
            return pagina

    raise RuntimeError(
        "Nenhum Currículo Lattes carregado foi encontrado "
        "nas abas abertas do navegador."
    )

def coletar_curriculo_aberto() -> dict:
    """Mantém o formato do retorno da coleta individual."""
    resultado = coletar_curriculos_abertos()[-1].copy()
    resultado.pop("id_lattes")
    return resultado


def coletar_curriculos_abertos(*, incluir_html: bool = False) -> list[dict]:
    """Lê apenas as abas Lattes existentes, com conexão isolada por aba.

    Não navega, não resolve CAPTCHA e não fecha abas. Uma falha em uma
    aba é informada e não impede a leitura das demais.
    """
    curriculos = []
    ids_processados = set()
    for numero, aba in enumerate(listar_abas_curriculos(), start=1):
        try:
            html = ler_html_aba(aba)
            soup = BeautifulSoup(html, "html.parser")
            if not soup.select('a[name="FormacaoAcademicaTitulacao"], a[name="AtuacaoProfissional"]'):
                warnings.warn(
                    f"Aba Lattes {numero}: currículo ainda não carregado. "
                    "Confira o CAPTCHA manualmente no Brave.", stacklevel=2
                )
                continue
            texto = soup.get_text(" ", strip=True)
            id_lattes = extrair_id_lattes_html(html, texto)
            if id_lattes in ids_processados:
                continue
            resultado = processar_html_curriculo(html, texto)
            validar_populacao(resultado)
            curriculo = {"id_lattes": id_lattes, **resultado}
            if incluir_html: curriculo["html_validacao"] = html
            curriculos.append(curriculo)
            ids_processados.add(id_lattes)
        except ForaDaPopulacaoError:
            warnings.warn(f"Aba Lattes {numero}: mestrado concluído em Desenvolvimento Regional na FURB não confirmado; currículo não incluído.", stacklevel=2)
        except Exception as erro:
            # URLs, tokens de CAPTCHA e identificadores não vão para o terminal.
            warnings.warn(
                f"Aba Lattes {numero}: leitura falhou ({type(erro).__name__}). "
                "Confira a aba no Brave e repita a coleta; as demais serão processadas.",
                stacklevel=2,
            )

    if not curriculos:
        raise RuntimeError(
            "Nenhum Currículo Lattes carregado pôde ser lido. "
            "Confira as abas e resolva o CAPTCHA manualmente no Brave."
        )
    return curriculos


def extrair_id_lattes_pagina(pagina) -> str:
    """
    Obtém o ID Lattes da página de currículo carregada.

    Esse identificador é utilizado apenas na camada restrita da pesquisa.
    """

    return extrair_id_lattes_html(pagina.content(), pagina.locator("body").inner_text())


def extrair_id_lattes_html(html: str, texto_pagina: str) -> str:
    matches = re.findall(
        r"ID\s+Lattes\s*:\s*([0-9]{16})(?![0-9])",
        texto_pagina, flags = re.IGNORECASE
    )

    if len(set(matches)) == 1:
        return matches[0]
    if matches:
        raise RuntimeError("O documento contém identidades Lattes conflitantes.")

    matches = re.findall(
        r"lattes\.cnpq\.br/([0-9]{16})(?![0-9])",
        html, flags = re.IGNORECASE
    )

    if len(set(matches)) == 1:
        return matches[0]

    raise RuntimeError("Não foi possível identificar o ID Lattes do currículo aberto.")

def extrair_ultima_atualizacao_pagina(pagina) -> str | None:
    """
    Extrai a data da última atualização informada
    no Currículo Lattes.
    """

    return extrair_ultima_atualizacao_texto(pagina.locator("body").inner_text())


def extrair_ultima_atualizacao_texto(texto_pagina: str) -> str | None:
    match = re.search(
        r"Última\s+atualização\s+do\s+currículo\s+em\s+"
        r"(\d{2}/\d{2}/\d{4})",
        texto_pagina, flags=re.IGNORECASE
    )

    if match:
        return match.group(1)

    return None
