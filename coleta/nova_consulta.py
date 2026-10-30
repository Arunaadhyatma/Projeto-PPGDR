"""Retorna ao formulário pelo botão normal do Lattes, sem tratar CAPTCHA."""

import json
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

from bs4 import BeautifulSoup

from coleta.cdp_lattes import ENDPOINT, executar_script_busca, ler_html_aba


class NovaConsultaError(RuntimeError):
    """Mensagem controlada para diagnóstico no terminal."""


class PaginaEmTransicaoError(NovaConsultaError):
    pass


def localizar_pagina_busca() -> tuple[dict, str]:
    with build_opener(ProxyHandler({})).open(ENDPOINT + "/json/list", timeout=5) as resposta:
        abas = json.load(resposta)
    if not isinstance(abas, list):
        raise ValueError("Resposta inválida do navegador.")
    encontradas = []
    for aba in abas:
        if not isinstance(aba, dict):
            continue
        url = urlsplit(aba.get("url", ""))
        if (aba.get("type") != "page" or url.scheme not in ("http", "https")
                or url.hostname != "buscatextual.cnpq.br"
                or url.path in ("/buscatextual/visualizacv.do", "/buscatextual/preview.do")):
            continue
        try:
            html = ler_html_aba(aba)
        except Exception as erro:
            # Não escolhe outra página quando uma candidata não pôde ser lida.
            raise PaginaEmTransicaoError("A aba de busca ainda não pôde ser lida.") from erro
        soup = BeautifulSoup(html, "lxml")
        formulario = soup.select_one("#busca_simples")
        if formulario and all(formulario.select_one(s) for s in (
            "#textoBusca", "#buscaNome", "#buscarDoutores", "#buscarDemais"
        )):
            encontradas.append((aba, "formulario"))
        elif soup.select_one(".resultado > ol") is not None:
            encontradas.append((aba, "resultados"))
    if not encontradas:
        raise PaginaEmTransicaoError("Nenhuma página de busca foi reconhecida durante o carregamento.")
    if len(encontradas) > 1:
        raise NovaConsultaError("Há mais de uma página de busca. Mantenha apenas uma aberta.")
    return encontradas[0]


def preparar_nova_consulta(*, timeout=10) -> dict:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("Informe um limite positivo.")
    try:
        aba, estado = localizar_pagina_busca()
    except PaginaEmTransicaoError:
        print("Aguardando estabilizar a aba de busca antes de iniciar a próxima pessoa...")
        limite_inicial = time.monotonic() + timeout
        while time.monotonic() < limite_inicial:
            time.sleep(0.2)
            try:
                aba, estado = localizar_pagina_busca()
                break
            except PaginaEmTransicaoError:
                continue
        else:
            raise NovaConsultaError("A aba de busca não estabilizou no prazo; nenhum clique enviado.") from None
    if estado == "formulario":
        return aba
    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br" ||
            !document.querySelector(".resultado > ol")) {
            return {erro: "pagina_mudou"};
        }
        const botoes = Array.from(document.querySelectorAll(
            'a.button[id="botaoBuscaFiltros"]'
        )).filter(b => b.textContent.replace(/\s+/g, " ").trim() === "Nova consulta" &&
            (b.getAttribute("onclick") || "").trim() === "javascript:novaBusca()" &&
            b.getClientRects().length > 0 &&
            getComputedStyle(b).visibility === "visible" &&
            b.getAttribute("aria-disabled") !== "true");
        if (botoes.length !== 1) {
            return {erro: "botao_indisponivel"};
        }
        botoes[0].click();
        return {nova_consulta_acionada: true};
    })()
    """
    try:
        resultado = executar_script_busca(aba, script)
    except RuntimeError:
        # A navegação pode destruir o contexto antes da resposta do clique.
        # Não clica novamente: exige observar o formulário no DOM atual.
        resultado = None
    if isinstance(resultado, dict) and resultado.get("erro"):
        mensagens = {
            "pagina_mudou": "A página mudou antes do retorno à busca.",
            "botao_indisponivel": "O botão Nova consulta não está disponível de forma inequívoca.",
        }
        raise NovaConsultaError(mensagens.get(resultado["erro"], "O site recusou o retorno à busca."))
    print("Aguardando o formulário de busca carregar...")
    # Só repete leituras; nunca repete o clique. Redescobre a aba após navegação.
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        try:
            atual, estado = localizar_pagina_busca()
        except PaginaEmTransicaoError:
            time.sleep(0.2)
            continue
        if estado == "formulario":
            return atual
        time.sleep(0.2)
    raise NovaConsultaError("O formulário não ficou pronto no prazo. Confira o Brave e eventual CAPTCHA. O clique não foi repetido.")
