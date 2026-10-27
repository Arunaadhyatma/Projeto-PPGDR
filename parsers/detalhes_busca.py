from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup


def extrair_detalhes_busca(html: str) -> dict | None:
    """Identifica o painel de detalhes sem abrir o currículo."""

    soup = BeautifulSoup(html, "lxml")

    botoes = soup.select(".moldal #idbtnabrircurriculo")

    if not botoes:
        return None

    if len(botoes) != 1:
        raise ValueError("Há mais de um painel de detalhes.")

    botao = botoes[0]
    painel = botao.find_parent("div", class_="moldal")

    previas = painel.select("iframe.iframe-modal[src]")

    if len(previas) != 1:
        raise ValueError("A prévia do candidato não é inequívoca.")

    src = previas[0]["src"]

    endereco = urlsplit(
        urljoin("https://buscatextual.cnpq.br", src)
    )

    if (
        endereco.scheme not in ("http", "https")
        or endereco.hostname != "buscatextual.cnpq.br"
        or endereco.path != "/buscatextual/preview.do"
    ):
        raise ValueError("Endereço da prévia não reconhecido.")

    parametros = parse_qs(endereco.query)
    identificadores = parametros.get("id", [])

    if (
        len(identificadores) != 1
        or not identificadores[0].strip()
        or parametros.get("metodo") != ["apresentar"]
    ):
        raise ValueError("Identificação da prévia inválida.")

    return {
        "identificador_previa": identificadores[0],
        "src_previa": src,
        "texto_botao": " ".join(
            botao.get_text(" ", strip=True).split()
        ),
    }