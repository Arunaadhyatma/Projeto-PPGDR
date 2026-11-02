"""Navegação entre resultados por clique normal nos controles renderizados."""

import json
import time
from copy import deepcopy

from bs4 import BeautifulSoup

from coleta.busca_lattes import ler_resultados_busca, localizar_resultados_busca
from coleta.cdp_lattes import executar_script_busca
from parsers.paginacao_busca import extrair_paginacao_busca
from coleta.selecao_resultado import avaliar_correspondencias
from coleta.espera_resultados import conferir_resultados_carregados, normalizar_nome


def consulta_html(html):
    campos = BeautifulSoup(html, "html.parser").select('input[name="parametrosBusca"]')
    if len(campos) != 1 or not campos[0].get("value", "").strip():
        raise RuntimeError("Não foi possível conferir a consulta atual.")
    return campos[0]["value"]


def navegar_pagina(leitura, destino, *, timeout=10):
    if isinstance(destino, bool) or not isinstance(destino, int):
        raise ValueError("Página de destino inválida.")
    if not isinstance(timeout, (int,float)) or isinstance(timeout,bool) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")
    paginacao = extrair_paginacao_busca(leitura["html"])
    controles = [p for p in paginacao["paginas"] if p["numero"] == destino and not p["atual"]]
    if len(controles) != 1:
        raise ValueError("O destino não está disponível nesta leitura.")
    consulta = consulta_html(leitura["html"])
    atual = ler_resultados_busca(leitura["aba"])
    if (atual["resultados"] != leitura["resultados"]
            or extrair_paginacao_busca(atual["html"]) != paginacao
            or consulta_html(atual["html"]) != consulta):
        raise RuntimeError("A página mudou. Leia os resultados novamente.")
    soup = BeautifulSoup(leitura["html"], "html.parser")
    resumo = soup.select_one(".tit_form")
    campo_pagina = soup.select_one('input[name="intCPaginaAtual"]')
    esperado = {"consulta": consulta, "pagina": paginacao["pagina_atual"],
                "pagina_oculta": campo_pagina.get("value") if campo_pagina else None,
                "resumo": " ".join(resumo.get_text(" ", strip=True).split()) if resumo else "",
                "destino": destino, "acao": controles[0]["acao"],
                "links": [r["acao_detalhe"] for r in leitura["resultados"]]}
    script = r"""
    (() => {
      const e = __ESPERADO__;
      if (location.hostname !== "buscatextual.cnpq.br") return {erro: true};
      const consulta = document.querySelectorAll('input[name="parametrosBusca"]');
      const pagina = document.querySelectorAll('input[name="intCPaginaAtual"]');
      const resumo = document.querySelector('.tit_form');
      const textoResumo = resumo ? resumo.textContent.replace(/\s+/g, ' ').trim() : '';
      const links = Array.from(document.querySelectorAll('.resultado > ol > li a[href^="javascript:abreDetalhe("]'))
        .map(a => a.getAttribute('href'));
      if (consulta.length !== 1 || pagina.length !== 1 || consulta[0].value !== e.consulta ||
          pagina[0].value !== e.pagina_oculta || textoResumo !== e.resumo ||
          JSON.stringify(links) !== JSON.stringify(e.links))
        return {erro: true};
      const botoes = Array.from(document.querySelectorAll('.paginacao a[data-role="paginacao"]'))
        .filter(a => (a.textContent.trim() === String(e.destino) ||
          ['próximo','proximo','próxima','anterior'].includes(a.textContent.trim().toLowerCase())) &&
          a.getAttribute('onclick') === e.acao && e.destino !== e.pagina &&
          a.getClientRects().length > 0 && getComputedStyle(a).visibility === 'visible');
      if (!botoes.length) return {erro: true};
      // O destino foi conferido pelo intervalo, não pelo destaque desatualizado.
      // A página 1 mantém onclick mesmo quando o site remove seu href.
      const botao = botoes[0];
      if (document.readyState !== 'complete' || typeof submeterPaginacao !== 'function') return {erro: true};
      botao.scrollIntoView({behavior:'instant',block:'center',inline:'nearest'});
      const r=botao.getBoundingClientRect(), x=r.left+r.width/2, y=r.top+r.height/2;
      const atingido=document.elementFromPoint(x,y);
      if (!atingido || !(atingido===botao || botao.contains(atingido))) return {erro:true};
      return {pronto_para_clique:true,x,y};
    })()
    """.replace("__ESPERADO__", json.dumps(esperado, ensure_ascii=True))
    try:
        retorno = executar_script_busca(leitura["aba"], script, clique_nativo=True)
    except RuntimeError:
        retorno = None  # A navegação pode destruir o contexto. Não repete clique.
    if isinstance(retorno, dict) and retorno.get("erro"):
        raise RuntimeError("A paginação mudou ou o controle está indisponível.")
    limite = time.monotonic() + timeout
    print(f"Aguardando a página {destino}. Resolva eventual CAPTCHA manualmente.")
    while time.monotonic() < limite:
        try:
            nova = localizar_resultados_busca()
        except RuntimeError:
            time.sleep(0.2)
            continue
        if consulta_html(nova["html"]) != consulta:
            raise RuntimeError("A consulta mudou durante a paginação.")
        if extrair_paginacao_busca(nova["html"])["pagina_atual"] == destino:
            if BeautifulSoup(nova["html"], "html.parser").select_one('.tit_form') is not None:
                if conferir_resultados_carregados(nova, consulta.strip().strip("'\"").strip()) is None:
                    time.sleep(0.2)
                    continue
            return _aguardar_leitura_estavel(nova)
        time.sleep(0.2)
    raise RuntimeError("A página solicitada não ficou pronta. Confira o Brave; o clique não foi repetido.")


def _aguardar_leitura_estavel(leitura, *, intervalo=0.5, prazo=8):
    """Só devolve a página quando duas leituras seguidas dos resultados coincidem.

    O Lattes pode preencher a descrição de um item (em geral o último) depois de a
    lista já exibir a quantidade esperada de resultados. Uma fotografia tirada nesse
    intervalo diverge da página real e derruba a conferência seguinte. Nada é clicado
    aqui. Se a página não estabilizar no prazo, devolve a última leitura e a conferência
    posterior continua responsável por interromper com diagnóstico.
    """
    anterior = leitura
    limite = time.monotonic() + prazo
    while time.monotonic() < limite:
        time.sleep(intervalo)
        try:
            atual = localizar_resultados_busca()
        except RuntimeError:
            continue
        if (atual["resultados"] == anterior["resultados"]
                and extrair_paginacao_busca(atual["html"])["pagina_atual"]
                == extrair_paginacao_busca(anterior["html"])["pagina_atual"]):
            return atual
        anterior = atual
    return anterior


def busca_completa_em_uma_pagina(leitura, nome):
    if "html" not in leitura:
        return False
    estado = conferir_resultados_carregados(leitura, nome)
    if estado is None or not estado["quantidade"]:
        return False
    paginacao = extrair_paginacao_busca(leitura["html"])
    if paginacao["pagina_atual"] not in (None, 1):
        return False
    if any(p["numero"] != 1 for p in paginacao["paginas"]):
        return False
    if paginacao["total_resultados"] is not None:
        return paginacao["total_resultados"] == estado["quantidade"]
    resumo = BeautifulSoup(leitura["html"], "html.parser").select_one(".tit_form")
    texto = " ".join(resumo.get_text(" ", strip=True).split()) if resumo else ""
    return estado["quantidade"] == 1 and "Resultado de 1 - 1 de 1 encontrado" in texto


def selecionar_com_paginacao(leitura, nome, *, selecionar, egresso=None, conferir_previa=None,
                            conferir_curriculo=None, verificacao_anterior=None):
    if egresso is not None and normalizar_nome(egresso.get("nome_busca", "")) != normalizar_nome(nome):
        raise ValueError("A consulta não corresponde ao nome da fila.")
    if "html" in leitura:
        estado = conferir_resultados_carregados(leitura, nome)
        paginacao = extrair_paginacao_busca(leitura["html"])
        varias_paginas = (estado is not None and paginacao["paginas"]
                          and paginacao["total_resultados"]
                          and paginacao["total_resultados"] > estado["quantidade"])
        lista_completa = ((len(leitura["resultados"]) > 1 or conferir_previa is not None or conferir_curriculo is not None)
                         and busca_completa_em_uma_pagina(leitura, nome))
        if varias_paginas or lista_completa:
            from coleta.procurar_candidato import procurar_candidato
            retomada = {'verificacao_anterior': verificacao_anterior} if verificacao_anterior is not None else {}
            return procurar_candidato(leitura, nome,
                navegar=lambda atual, destino: navegar_pagina(atual, destino, timeout=60),
                selecionar=selecionar, egresso=egresso, conferir_previa=conferir_previa,
                conferir_curriculo=conferir_curriculo, **retomada)
    if conferir_curriculo is not None:
        from coleta.estado_pagina import EstadoColetaError
        raise EstadoColetaError('A consulta não ficou completa; seleção automática não iniciada.')
    while True:
        # Leituras antigas sem HTML continuam compatíveis com a seleção simples.
        if "html" in leitura:
            leitura = {**leitura, "paginacao": extrair_paginacao_busca(leitura["html"])}
        if egresso is not None:
            decisao = avaliar_correspondencias(leitura["resultados"], egresso,
                        busca_completa=busca_completa_em_uma_pagina(leitura, nome))
            if decisao["estado"] == "automatico":
                print(f"Seleção automática para conferência: {decisao['motivo']}")
                print(f"Candidato: {decisao['candidato']['nome']}. A formação será conferida no currículo.")
                return {**leitura, "selecao_automatica": decisao}, decisao["candidato"]
            print(f"Seleção manual: {decisao['motivo']}")
        if len(leitura["resultados"]) == 1 and busca_completa_em_uma_pagina(leitura, nome):
            print("Um único candidato na busca. Abrindo o resumo para sua conferência.")
            return leitura, deepcopy(leitura["resultados"][0])
        escolhido = selecionar(leitura, nome)
        if isinstance(escolhido, dict) and set(escolhido) == {"pagina_destino"}:
            leitura = navegar_pagina(leitura, escolhido["pagina_destino"])
            continue
        return leitura, escolhido
