from copy import deepcopy
import re
import unicodedata
from coleta.populacao import (curso_e_desenvolvimento_regional, INSTITUICOES as INSTITUICOES_FURB,
                              validar_populacao, ForaDaPopulacaoError, instituicao_e_furb)

def _normalizar_correspondencia(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def avaliar_correspondencias(resultados: list[dict], egresso: dict, *, busca_completa: bool) -> dict:
    """Avalia a descrição da busca sem abrir páginas, selecionar ou salvar.

    A descrição pode omitir o mestrado de quem já tem doutorado. Nome exato
    único na busca completa permite abrir para verificar, nunca aprovar a formação.
    Homônimos ou busca incompleta mantêm a escolha manual.
    """
    def manual(motivo):
        return {"estado": "manual", "motivo": motivo, "candidato": None}

    if busca_completa is not True:
        return manual("Nem todas as páginas foram conferidas.")
    if not isinstance(egresso, dict) or not isinstance(resultados, list):
        raise ValueError("Informe a fila e uma lista de resultados válidas.")
    nome = egresso.get("nome_busca")
    nivel = egresso.get("nivel_formacao")
    ano = egresso.get("ano_defesa_informado")
    if (not isinstance(nome, str) or not nome.strip() or nivel not in ("Mestrado", "Doutorado")
            or isinstance(ano, bool) or not isinstance(ano, int) or not 1900 <= ano <= 2099):
        return manual("A fila não contém nome, nível e ano suficientes para o cruzamento.")
    padrao = (
        r"^" + nivel.casefold() + r" em desenvolvimento regional pel[ao]\s+"
        r"(?P<instituicao>[^,]+),\s*[^()]+\(\s*(?P<ano>[0-9]{4})\s*\)"
    )
    compativeis = []
    nomes_incompletos = False
    for candidato in resultados:
        if (not isinstance(candidato, dict) or not isinstance(candidato.get("nome"), str)
                or not isinstance(candidato.get("descricao"), str)):
            return manual("Há resultados incompletos; é necessária conferência manual.")
        if _normalizar_correspondencia(candidato["nome"]) != _normalizar_correspondencia(nome):
            continue
        descricao = _normalizar_correspondencia(candidato["descricao"])
        evidencia = re.match(padrao, descricao)
        if evidencia is None:
            nomes_incompletos = True
            continue
        if instituicao_e_furb(evidencia["instituicao"]) and int(evidencia["ano"]) == ano:
            compativeis.append(candidato)
    if len(compativeis) != 1:
        nomes_exatos = [c for c in resultados if _normalizar_correspondencia(c["nome"]) == _normalizar_correspondencia(nome)]
        if len(nomes_exatos) == 1 and not compativeis:
            return {"estado": "automatico", "motivo": "Nome exato único na busca completa; formação será verificada no currículo.",
                    "candidato": deepcopy(nomes_exatos[0]),
                    "criterios": {"nome": nome, "nivel_formacao": nivel, "curso": "Desenvolvimento Regional",
                                  "instituicao": "FURB", "ano_conclusao": ano}}
        return manual("Não há uma única correspondência completa com a fila.")
    if nomes_incompletos:
        return manual("Há homônimo cuja descrição não permite conferir a formação esperada.")
    return {
        "estado": "automatico",
        "motivo": "Correspondência única de nome, nível, curso, FURB e ano na busca completa.",
        "candidato": deepcopy(compativeis[0]),
        "criterios": {"nome": nome, "nivel_formacao": nivel, "curso": "Desenvolvimento Regional",
                      "instituicao": "FURB", "ano_conclusao": ano},
    }


class DivergenciaFormacaoError(RuntimeError):
    """Divergência controlada, sem nomes ou identificadores na mensagem."""


def validar_formacao_automatica(curriculo: dict, criterios: dict) -> dict:
    """Confere a formação e registra o fim do período, sem redefinir a coorte.

    Ano de egresso, fim do período e obtenção são distintos. O ano da lista é uma
    referência de origem: divergência com o término é registrada, não rejeitada.
    """
    evidencia_resumo = None
    if criterios["nivel_formacao"] in ("Mestrado", "Doutorado"):
        try:
            evidencia = validar_populacao(curriculo, criterios["nivel_formacao"])
            if evidencia.get('situacao_lattes') == 'Em andamento':
                formacao = curriculo['formacao'][evidencia['formacao_numero'] - 1]
                # Não usa início ou obtenção como término de uma formação em andamento.
                return {'campo_ano_utilizado': None, 'ano_utilizado': None,
                        'ano_fim_periodo': formacao.get('ano_fim'),
                        'ano_fila_informado': criterios['ano_conclusao'],
                        'divergencia_ano_fila': False,
                        'situacao_lattes': 'Em andamento', 'conclusao_confirmada_no_lattes': False,
                        'ultima_atualizacao_lattes': curriculo.get('ultima_atualizacao_lattes')}
            if evidencia.get("fonte_curso") == "resumo_curriculo":
                evidencia_resumo = evidencia["formacao_numero"]
        except ForaDaPopulacaoError:
            pass
    anos_comparados = []
    for numero, formacao in enumerate(curriculo.get("formacao", []), 1):
        if (
            _normalizar_correspondencia(formacao.get("tipo_formacao") or "")
                == _normalizar_correspondencia(criterios["nivel_formacao"])
            and (curso_e_desenvolvimento_regional(formacao.get("curso"), criterios["nivel_formacao"])
                 or numero == evidencia_resumo)
            and instituicao_e_furb(formacao.get("instituicao"))
            and _normalizar_correspondencia(formacao.get("situacao") or "") == "concluida"
        ):
            campo = "ano_fim"
            ano = formacao.get(campo)
            if isinstance(ano, int) and not isinstance(ano, bool) and 1800 <= ano <= 2199:
                anos_comparados.append(f"{ano} ({campo})")
                return {"campo_ano_utilizado": campo, "ano_utilizado": ano,
                        "ano_fim_periodo": formacao.get("ano_fim"),
                        "ano_fila_informado": criterios["ano_conclusao"],
                        "divergencia_ano_fila": ano != criterios["ano_conclusao"]}
            else:
                anos_comparados.append(f"ausente ou inválido ({campo})")
    detalhe = (
        f"Ano esperado na fila: {criterios['ano_conclusao']}. Valores conferidos: {', '.join(anos_comparados)}."
        if anos_comparados else
        "Nenhuma formação concluída corresponde ao nível, ao curso e à FURB esperados."
    )
    raise DivergenciaFormacaoError(
        "A formação do currículo não confirmou o cruzamento automático. " + detalhe
        + " Confira a aba aberta; salvamento bloqueado para este candidato."
    )


def confirmar_candidato(
    leitura: dict,
    nome_pesquisado: str,
) -> dict | None:
    """
    Apresenta candidatos e devolve uma cópia do escolhido.

    Não abre páginas nem modifica a leitura ou a fila. Com paginação,
    pode devolver uma solicitação com a chave pagina_destino.
    """

    resultados = leitura.get("resultados")

    if not isinstance(resultados, list):
        raise ValueError("A leitura não contém uma lista de resultados.")

    print()
    print(f"Nome pesquisado: {nome_pesquisado}")
    paginacao = leitura.get("paginacao", {})
    atual = paginacao.get("pagina_atual")
    disponiveis = {p["numero"] for p in paginacao.get("paginas", [])}
    destinos = {}
    if atual is not None:
        print(f"Página atual: {atual}")
        for comando, deslocamento in (("p", 1), ("a", -1)):
            if atual + deslocamento in disponiveis:
                destinos[comando] = atual + deslocamento

    if not resultados:
        print("Nenhum candidato disponível nesta leitura.")
        return None

    for numero, candidato in enumerate(resultados, start=1):
        print()
        print(f"{numero}. {candidato['nome']}")
        if "pagina_resultado" in candidato:
            print(f"Página de origem: {candidato['pagina_resultado']}")
        print(candidato["descricao"])

    print()
    print("Escolha qual resumo deseja abrir. A confirmação será feita depois.")
    print("0 - Não selecionar nenhum candidato")
    if "p" in destinos:
        print("P - Próxima página")
    if "a" in destinos:
        print("A - Página anterior")

    while True:
        resposta = input("Número do candidato: ").strip()
        if resposta.lower() in destinos:
            return {"pagina_destino": destinos[resposta.lower()]}

        try:
            numero = int(resposta)
        except ValueError:
            print("Informe um número da lista ou 0 para cancelar.")
            continue

        if numero == 0:
            print("Nenhum candidato selecionado.")
            return None

        if not 1 <= numero <= len(resultados):
            print("Número fora da lista.")
            continue

        escolhido = resultados[numero - 1]

        print()
        print(f"Abrindo resumo de: {escolhido['nome']}")
        print(escolhido["descricao"])

        return deepcopy(escolhido)


def confirmar_resumo_candidato(conferencia: dict) -> bool:
    print(f"Resumo de {conferencia['candidato']['nome']} carregado no Brave.")
    print("Confira o resumo, a formação e as instituições antes de continuar.")
    while True:
        resposta = input("Este é o currículo procurado? [S/N]: ").strip().lower()
        if resposta == 's':
            return True
        if resposta == 'n':
            print("Candidato recusado. O currículo completo não será aberto.")
            return False
        print("Digite S para confirmar ou N para recusar.")
