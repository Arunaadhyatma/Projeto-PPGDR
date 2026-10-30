"""Leitura da paginação renderizada; não executa scripts nem navega."""

import re

from bs4 import BeautifulSoup


def extrair_paginacao_busca(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    paginas = {}
    atuais = set()
    campos = soup.select('input[name="intCPaginaAtual"]')
    for campo in campos:
        valor = campo.get("value", "").strip()
        if not valor.isdecimal() or int(valor) < 1:
            raise ValueError("Página atual inválida no formulário.")
        atuais.add(int(valor))

    controles = sorted(soup.select('.paginacao a[data-role="paginacao"]'),
                       key=lambda x: not x.get_text(" ", strip=True).isdigit())
    for link in controles:
        rotulo = link.get_text(" ", strip=True)
        numerico = bool(re.fullmatch(r"[0-9]+", rotulo))
        if not numerico and rotulo.casefold() not in {"próximo", "proximo", "próxima", "anterior"}:
            continue
        acao = link.get("onclick", "").strip()
        correspondencia = re.fullmatch(
            r"submeterPaginacao\(\s*([0-9]+)\s*,\s*([0-9]+)\s*\)", acao
        )
        if correspondencia is None:
            raise ValueError("Controle de página não reconhecido.")
        inicio, quantidade = map(int, correspondencia.groups())
        numero = int(rotulo) if numerico else (inicio // quantidade + 1 if quantidade else 0)
        if numero < 1:
            raise ValueError("Controle de página não reconhecido.")
        if quantidade < 1 or inicio != (numero - 1) * quantidade:
            raise ValueError("Número e intervalo da página são incompatíveis.")
        atual = numerico and (link.get("aria-current") == "page" or "is-current" in link.get("class", []))
        if atual:
            atuais.add(numero)
        registro = {"numero": numero, "inicio": inicio, "quantidade": quantidade,
                    "acao": acao, "atual": atual}
        if numero in paginas:
            # Espaços no atributo não mudam o destino. Estados conflitantes sim.
            anterior = paginas[numero]
            comparar = ("inicio", "quantidade", "atual") if numerico else ("inicio", "quantidade")
            if any(anterior[k] != registro[k] for k in comparar):
                raise ValueError("Os controles duplicados da página são incompatíveis.")
        else:
            paginas[numero] = registro

    if len({p["quantidade"] for p in paginas.values()}) > 1:
        raise ValueError("Os controles divergem sobre o tamanho da página.")

    total = None
    intervalo = None
    resumo = soup.select_one(".tit_form")
    if resumo:
        texto = " ".join(resumo.get_text(" ", strip=True).split())
        match = re.search(r"Resultados? de\s+([0-9]+)\s*-\s*([0-9]+)\s+dos?\s+([0-9]+)\s+encontrados", texto, re.I)
        if match:
            inicio, fim, total = map(int, match.groups())
            if not 1 <= inicio <= fim <= total:
                raise ValueError("Intervalo de resultados inválido.")
            intervalo = (inicio, fim)
    if intervalo and paginas:
        quantidade = next(iter(paginas.values()))["quantidade"]
        inicio, fim = intervalo
        if (inicio - 1) % quantidade or fim != min(inicio + quantidade - 1, total):
            raise ValueError("Intervalo de resultados incompatível com o tamanho da página.")
        # O Lattes pode manter campo oculto e destaque na página 1 mesmo após
        # carregar 11–20. O intervalo visível identifica os resultados reais.
        pagina_atual = (inicio - 1) // quantidade + 1
    else:
        if len(atuais) > 1:
            raise ValueError("Há informações conflitantes sobre a página atual.")
        pagina_atual = next(iter(atuais), None)
    if paginas and (pagina_atual is None or pagina_atual not in paginas):
        raise ValueError("Não foi possível associar a página atual à paginação.")
    for pagina in paginas.values():
        pagina["atual"] = pagina["numero"] == pagina_atual
    return {"pagina_atual": pagina_atual, "total_resultados": total,
            "paginas": [paginas[n] for n in sorted(paginas)]}
