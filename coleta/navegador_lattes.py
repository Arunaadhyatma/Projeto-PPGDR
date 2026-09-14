from playwright.sync_api import sync_playwright

from parsers.formacao import extrair_formacao
from parsers.atuacao_profissional import extrair_atuacao_profissional

from tratamento.normalizacao import (
    normalizar_formacao,
    normalizar_atuacao_profissional
)


def coletar_curriculo_aberto() -> dict:
    """
    Conecta a uma sessão do Brave já aberta pelo usuário.

    O usuário é responsável por acessar o Lattes e
    resolver manualmente qualquer código de segurança.
    """

    with sync_playwright() as p:
        navegador = p.chromium.connect_over_cdp(
            "http://localhost:9222"
        )

        contextos = navegador.contexts

        if not contextos:
            raise RuntimeError(
                "Nenhum contexto de navegador encontrado."
            )

        paginas = contextos[0].pages

        if not paginas:
            raise RuntimeError(
                "Nenhuma página aberta encontrada."
            )

        # Procura uma página do Lattes já aberta
        pagina_lattes = None

        for pagina in paginas:
            if "cnpq.br" in pagina.url:
                pagina_lattes = pagina
                break

        if pagina_lattes is None:
            raise RuntimeError(
                "Nenhuma página do Lattes foi encontrada no Brave."
            )

        html = pagina_lattes.content()

        formacoes_brutas = extrair_formacao(html)
        atuacoes_brutas = extrair_atuacao_profissional(html)

        formacoes = [
            normalizar_formacao(registro)
            for registro in formacoes_brutas
        ]

        atuacoes = [
            normalizar_atuacao_profissional(registro)
            for registro in atuacoes_brutas
        ]

        return {
            "formacao": formacoes,
            "atuacao_profissional": atuacoes
        }