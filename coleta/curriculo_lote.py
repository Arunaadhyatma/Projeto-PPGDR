import unicodedata
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from coleta.cdp_lattes import ler_html_aba
from coleta.navegador_lattes import (
    extrair_id_lattes_html,
    processar_html_curriculo,
)


def _normalizar_nome(nome: str) -> str:
    texto = unicodedata.normalize("NFD", nome.casefold())

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    return " ".join(texto.split())


def extrair_curriculo_confirmado(
    aba: dict,
    candidato: dict,
) -> dict:
    """
    Confere o nome e extrai uma única aba.

    Usa o mesmo HTML para identidade, extração e evidência.
    Não cadastra identificadores nem persiste dados.
    """

    nome_esperado = candidato.get("nome")

    if not isinstance(nome_esperado, str) or not nome_esperado.strip():
        raise ValueError("O candidato não contém um nome válido.")

    url = urlsplit(aba.get("url", ""))

    if (
        aba.get("type") != "page"
        or url.scheme not in ("http", "https")
        or url.hostname not in (
            "buscatextual.cnpq.br",
            "lattes.cnpq.br",
        )
    ):
        raise ValueError("A aba não pertence ao Lattes.")

    html = ler_html_aba(aba)
    soup = BeautifulSoup(html, "lxml")

    secoes = soup.select(
        'a[name="FormacaoAcademicaTitulacao"], '
        'a[name="FormacaoAcademicaPosDoutorado"], '
        'a[name="AtuacaoProfissional"]'
    )

    nomes = soup.select("h2.nome")

    if not secoes or len(nomes) != 1:
        raise RuntimeError(
            "O currículo carregado ainda não foi reconhecido. "
            "Confira a página e resolva o CAPTCHA manualmente, "
            "se houver."
        )

    nome_encontrado = nomes[0].get_text(" ", strip=True)

    if (
        _normalizar_nome(nome_encontrado)
        != _normalizar_nome(nome_esperado)
    ):
        raise RuntimeError(
            "O nome do currículo difere do candidato confirmado. "
            "Confira a identidade antes de continuar."
        )

    texto = soup.get_text(" ", strip=True)
    id_lattes = extrair_id_lattes_html(html, texto)
    resultado = processar_html_curriculo(html, texto)

    return {
        "id_lattes": id_lattes,
        **resultado,
        "html_validacao": html,
    }