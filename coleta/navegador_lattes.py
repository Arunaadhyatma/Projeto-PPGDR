import re

from playwright.sync_api import sync_playwright

from parsers.formacao import extrair_formacao
from parsers.atuacao_profissional import extrair_atuacao_profissional

from tratamento.normalizacao import (
    normalizar_formacao,
    normalizar_atuacao_profissional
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
    um Currículo Lattes e retorna apenas os dados
    normalizados de interesse da pesquisa.
    """

    html = pagina.content()

    formacoes_brutas = extrair_formacao(html)

    atuacoes_brutas = extrair_atuacao_profissional(html)

    formacoes = [normalizar_formacao(registro) for registro in formacoes_brutas]

    atuacoes = [normalizar_atuacao_profissional(registro) for registro in atuacoes_brutas]

    return {"formacao": formacoes, "atuacao_profissional": atuacoes}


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
    """
    Coleta apenas um Currículo Lattes aberto.

    Esta função mantém o comportamento que já
    utilizávamos anteriormente.
    """

    with sync_playwright() as p:
        navegador = p.chromium.connect_over_cdp("http://localhost:9222", timeout=5000)

        paginas = obter_paginas_abertas(navegador)

        if not paginas:
            raise RuntimeError("Nenhuma página aberta encontrada.")

        pagina_lattes = localizar_pagina_curriculo(paginas)

        return processar_pagina_curriculo(pagina_lattes)


def coletar_curriculos_abertos() -> list[dict]:
    """
    Localiza e processa todos os Currículos Lattes carregados nas abas abertas do Brave.

    Outros sites são ignorados automaticamente.
    """

    with sync_playwright() as p:
        navegador = p.chromium.connect_over_cdp("http://localhost:9222", timeout=5000)

        paginas = obter_paginas_abertas(navegador)

        if not paginas:
            raise RuntimeError("Nenhuma página aberta encontrada.")

        curriculos = []

        ids_processados = set()

        for pagina in paginas:

            if not pagina_e_curriculo(pagina):
                continue

            id_lattes = extrair_id_lattes_pagina(pagina)

            if id_lattes in ids_processados:
                continue

            ids_processados.add(id_lattes)

            resultado = processar_pagina_curriculo(pagina)

            curriculos.append({"id_lattes": id_lattes, "formacao": resultado["formacao"], "atuacao_profissional": resultado["atuacao_profissional"]})

        if not curriculos:
            raise RuntimeError("Nenhum Currículo Lattes carregado foi encontrado.")

        return curriculos

def extrair_id_lattes_pagina(pagina) -> str:
    """
    Obtém o ID Lattes da página de currículo carregada.

    Esse identificador é utilizado apenas na camada restrita da pesquisa.
    """

    texto_pagina = pagina.locator("body").inner_text()

    match = re.search(
        r"ID\s+Lattes\s*:\s*(\d{16})",
        texto_pagina, flags = re.IGNORECASE
    )

    if match:
        return match.group(1)

    html = pagina.content()

    match = re.search(
        r"lattes\.cnpq\.br/(\d{16})",
        html, flags = re.IGNORECASE
    )

    if match:
        return match.group(1)

    raise RuntimeError("Não foi possível identificar o ID Lattes do currículo aberto.")