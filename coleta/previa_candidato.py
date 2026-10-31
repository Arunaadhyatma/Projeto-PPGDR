"""Confere o pré-resumo vinculado ao candidato, sem abrir o currículo completo."""

import json
import time

from coleta.busca_lattes import (
    abrir_detalhes_candidato, aguardar_detalhes_candidato,
    conferir_detalhes_candidato, ler_resumo_previa, ler_resultados_busca,
)
from coleta.cdp_lattes import executar_script_busca
from coleta.estado_pagina import EstadoColetaError
from coleta.selecao_resultado import INSTITUICOES_FURB
from parsers.mencoes_mestrado import extrair_mencoes_mestrado, menciona_mestrado_em_andamento


def resumo_compativel(texto):
    """Reconhece pistas de mestrado, inclusive em andamento; não aprova a conclusão."""
    return (bool(extrair_mencoes_mestrado(texto, INSTITUICOES_FURB))
            or menciona_mestrado_em_andamento(texto, INSTITUICOES_FURB))


def fechar_previa(leitura, candidato, *, timeout=15):
    """Fecha o painel conferido uma vez e observa o retorno à lista."""
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError('Informe um prazo positivo.')
    conferencia = conferir_detalhes_candidato(leitura, candidato)
    identificador = json.dumps(conferencia['detalhes']['identificador_previa'], ensure_ascii=True)
    script = r'''(() => {
        if (location.hostname !== 'buscatextual.cnpq.br') return {erro:true};
        const visivel = x => x.getClientRects().length > 0 && getComputedStyle(x).visibility === 'visible';
        const paineis = Array.from(document.querySelectorAll('.moldal')).filter(visivel);
        if (paineis.length !== 1) return {erro:true};
        const painel = paineis[0];
        const frames = painel.querySelectorAll('iframe.iframe-modal[src]');
        if (frames.length !== 1) return {erro:true};
        const url = new URL(frames[0].getAttribute('src'), location.href);
        if (!['http:','https:'].includes(url.protocol) || url.hostname !== location.hostname ||
            url.pathname !== '/buscatextual/preview.do' ||
            url.searchParams.getAll('id').length !== 1 || url.searchParams.get('id') !== __ID__ ||
            url.searchParams.getAll('metodo').length !== 1 || url.searchParams.get('metodo') !== 'apresentar') return {erro:true};
        const botoes = Array.from(painel.querySelectorAll('a[id="idbtnfechar"]')).filter(visivel);
        if (botoes.length !== 1 || botoes[0].getAttribute('href') !== 'javascript:fecharModal()') return {erro:true};
        botoes[0].click();
        return {fechamento_solicitado:true};
    })()'''.replace('__ID__', identificador)
    try:
        retorno = executar_script_busca(leitura['aba'], script)
    except RuntimeError:
        retorno = None  # Observa: uma resposta perdida não autoriza outro clique.
    if retorno is not None and (not isinstance(retorno, dict) or retorno.get('fechamento_solicitado') is not True):
        raise EstadoColetaError('O painel mudou; fechamento do pré-resumo não acionado.')
    observar = r'''(() => {
        if (location.hostname !== 'buscatextual.cnpq.br') return {erro:true};
        const aberto = Array.from(document.querySelectorAll('.moldal')).some(
            x => x.getClientRects().length > 0 && getComputedStyle(x).visibility === 'visible');
        return {fechado:!aberto};
    })()'''
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        estado = executar_script_busca(leitura['aba'], observar)
        if not isinstance(estado, dict) or type(estado.get('fechado')) is not bool:
            raise EstadoColetaError('Não foi possível conferir o fechamento do pré-resumo.')
        if estado['fechado']:
            atual = ler_resultados_busca(leitura['aba'])
            if atual['resultados'] != leitura['resultados']:
                raise EstadoColetaError('Os resultados mudaram durante a conferência do pré-resumo.')
            return
        time.sleep(0.2)
    raise EstadoColetaError('O pré-resumo não fechou no prazo. Confira o Brave; o clique não foi repetido.')


def inspecionar_previa(leitura, candidato):
    """Inspeciona e fecha o painel; só retorna uma indicação, nunca uma aprovação."""
    abrir_detalhes_candidato(leitura, candidato)
    conferencia = aguardar_detalhes_candidato(leitura, candidato)
    try:
        return resumo_compativel(ler_resumo_previa(conferencia))
    finally:
        fechar_previa(leitura, candidato)
