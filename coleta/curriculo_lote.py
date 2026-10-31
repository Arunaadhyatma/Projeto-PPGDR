import unicodedata
import time
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from websocket import WebSocketTimeoutException

from coleta.cdp_lattes import ler_html_aba
from coleta.abas_lote import localizar_nova_aba_curriculo
from coleta.estado_pagina import EstadoColetaError
from coleta.navegador_lattes import (
    extrair_id_lattes_html,
    processar_html_curriculo,
)


class CurriculoNaoCarregadoError(RuntimeError):
    """O documento ainda não tem os elementos mínimos de um currículo."""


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
    *, html: str | None = None,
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

    if html is None:
        html = ler_html_aba(aba)
    soup = BeautifulSoup(html, "lxml")

    secoes = soup.select(
        'a[name="FormacaoAcademicaTitulacao"], '
        'a[name="FormacaoAcademicaPosDoutorado"], '
        'a[name="AtuacaoProfissional"]'
    )

    nomes = soup.select("h2.nome")

    # O Lattes também usa h2.nome para a bolsa, logo após o nome da pessoa.
    # Reconhece somente esse marcador explícito no mesmo bloco de identidade.
    if len(nomes) == 2 and nomes[0].parent is nomes[1].parent:
        bloco = nomes[0].parent
        bolsa = nomes[1].find("span", class_="texto", recursive=False)
        texto_bolsa = nomes[1].get_text(" ", strip=True)
        if ("infpessoa" in bloco.get("class", []) and bolsa is not None
                and texto_bolsa == bolsa.get_text(" ", strip=True)
                and re.fullmatch(
                    r"Bolsista de [^.\n<>]+ do CNPq(?:\s*[-–—]\s*Nível\s+[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?)?",
                    texto_bolsa, flags=re.IGNORECASE)):
            nomes = nomes[:1]

    if len(nomes) > 1:
        raise RuntimeError("Há mais de um nome no currículo; confira a página.")
    # Um currículo legítimo pode conter somente a identificação. Não exige
    # formação/atuação para concluir a leitura: ausência de formação será
    # tratada pelo critério da pesquisa, preservando o HTML do homônimo.
    identificacao_completa = (
        soup.select_one('a[name="Identificacao"]') is not None
        and soup.select_one('.infpessoa h2.nome') is not None
        and soup.select_one('.infpessoa .informacoes-autor') is not None
        and (url.hostname == 'buscatextual.cnpq.br' and url.path == '/buscatextual/visualizacv.do'
             or url.hostname == 'lattes.cnpq.br' and re.fullmatch(r'/[0-9]{16}/?', url.path))
    )
    if not nomes or (not secoes and not identificacao_completa):
        raise CurriculoNaoCarregadoError(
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


def aguardar_curriculo_confirmado(ids_anteriores: set[str], candidato: dict, *, timeout=120):
    if isinstance(timeout, bool) or not isinstance(timeout, (int,float)) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")
    print("Aguardando identificar uma nova aba de currículo...")
    inicio = time.monotonic()
    limite = inicio + timeout
    aviso_abertura = False
    aba_anunciada = False
    ultimo_documento = None
    while time.monotonic() < limite:
        aba = localizar_nova_aba_curriculo(ids_anteriores)
        if aba is None:
            if not aviso_abertura and time.monotonic() - inicio >= 5:
                print("Nenhuma nova aba de currículo identificada ainda.")
                print("Confira no Brave o botão Abrir Currículo, eventual bloqueio de pop-up ou CAPTCHA.")
                print("O programa continuará conferindo a abertura. Não repita o clique enquanto ele aguarda.")
                aviso_abertura = True
            time.sleep(0.3)
            continue
        if not aba_anunciada:
            print("Nova aba de currículo identificada. Aguardando carregamento e conferência do nome...")
            print("Resolva eventual CAPTCHA manualmente no Brave.")
            aba_anunciada = True
        try:
            documento = ler_html_aba(aba, incluir_estado=True)
        except (TimeoutError, WebSocketTimeoutException):
            # Repete somente a leitura dentro do prazo. Não reabre o currículo.
            print("Leitura temporariamente indisponível; conferindo novamente a mesma etapa, sem reabrir o currículo.")
            time.sleep(0.3)
            continue
        ultimo_documento = documento
        if documento["estado"] != "complete":
            time.sleep(0.3)
            continue
        # Valida também o endereço atual do documento: pode ter navegado desde
        # a listagem das abas. A extração usa o HTML desta mesma fotografia.
        aba = {**aba, "url": documento["url"]}
        try:
            curriculo = extrair_curriculo_confirmado(aba, candidato, html=documento["html"])
        except CurriculoNaoCarregadoError:
            time.sleep(0.3)
            continue
        except RuntimeError as falha:
            erro = EstadoColetaError(str(falha))
            erro.diagnostico_interrupcao = {
                'candidato': candidato.copy(), 'html': documento['html'], 'estado_documento': documento['estado']}
            raise erro from falha
        print("Currículo carregado, nome conferido e extração concluída.")
        if not curriculo.get('formacao'):
            print('Sem registros de formação neste currículo. A evidência será preservada para conferir os demais resultados.')
        return aba, curriculo
    erro = EstadoColetaError("O currículo não ficou pronto no prazo. Confira o Brave e eventual CAPTCHA. A aba não foi fechada.")
    if ultimo_documento is not None:
        erro.diagnostico_interrupcao = {
            'candidato': candidato.copy(), 'html': ultimo_documento['html'],
            'estado_documento': ultimo_documento['estado']}
    raise erro
