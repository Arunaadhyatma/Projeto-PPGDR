"""Observa estado da página sem clicar, ler tokens ou resolver CAPTCHA."""
import json

from coleta.cdp_lattes import executar_script_busca


class EstadoColetaError(RuntimeError):
    """Diagnóstico controlado, sem URLs ou identificadores pessoais."""


class StaleFileHandleError(EstadoColetaError):
    """Falha explícita do servidor; autoriza repetir a mesma busca após espera."""


def classificar_estado(fatos):
    if not isinstance(fatos, dict):
        raise ValueError("Estado da página inválido.")
    if fatos.get("documento") != "complete":
        return "carregando"
    for campo in ("captcha", "curriculo", "resumo", "resultados", "formulario"):
        if fatos.get(campo) is True:
            return campo
    return "desconhecido"


def observar_pagina(aba):
    script = r'''(() => {
      const visivel = el => {
        if (!el || !el.getClientRects().length) return false;
        for (let p = el; p; p = p.parentElement) {
          const s = getComputedStyle(p);
          if (s.display === 'none' || s.visibility === 'hidden') return false;
        }
        return true;
      };
      const algum = seletor => Array.from(document.querySelectorAll(seletor)).some(visivel);
      return {
        documento: document.readyState,
        formulario: algum('#busca_simples'),
        resultados: algum('.resultado > ol'),
        resumo: algum('.moldal a[id="idbtnabrircurriculo"]'),
        curriculo: algum('h2.nome') && !!document.querySelector('a[name="FormacaoAcademicaTitulacao"],a[name="AtuacaoProfissional"]'),
        captcha: algum('iframe[src*="/recaptcha/api2/bframe"],iframe[src*="/recaptcha/enterprise/bframe"]')
      };
    })()'''
    return classificar_estado(executar_script_busca(aba, script, timeout=2))


def conferir_recebimento(aba, operacao):
    # O marcador é criado no documento antes do clique, sem guardar dados pessoais.
    script = r'''(() => {
      const r = window.__ppgdr_busca;
      return {rastreado: !!r && r.operacao === __OPERACAO__,
              recebido: !!r && r.operacao === __OPERACAO__ && r.recebido === true};
    })()'''.replace('__OPERACAO__', json.dumps(operacao))
    valor = executar_script_busca(aba, script, timeout=2)
    if not isinstance(valor, dict) or valor.get('rastreado') is not True:
        return None  # Navegou/trocou de contexto: nunca autoriza novo clique.
    if type(valor.get('recebido')) is not bool:
        return None
    return valor.get('recebido') is True
