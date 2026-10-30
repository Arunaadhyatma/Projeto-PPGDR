"""Reexecuta a extração sobre evidências preservadas, sem acessar o navegador."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from bs4 import BeautifulSoup

from coleta.navegador_lattes import extrair_id_lattes_html, processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.populacao import validar_populacao, ForaDaPopulacaoError
from coleta.conferencia import conferir_evidencias_revisao
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.validacao import calcular_hash


def _reextrair(dados, html, ids, referencia):
    if not isinstance(dados, dict) or not isinstance(html, str) or not html.strip():
        raise ValueError(f"{referencia}: dados ou HTML ausentes.")
    texto = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    identidade = extrair_id_lattes_html(html, texto)
    if identidade != dados.get("id_lattes") or identidade in ids:
        raise ValueError(f"{referencia}: identidade divergente ou repetida.")
    ids.add(identidade)
    resultado = {"id_lattes": identidade, **processar_html_curriculo(html, texto),
                 "html_validacao": html}
    if "origem_fila" in dados:
        resultado["origem_fila"] = deepcopy(dados["origem_fila"])
    return resultado


def _conferir_selecao(resultado, dados):
    if "selecao_automatica" in dados:
        decisao = deepcopy(dados["selecao_automatica"])
        confirmacao = validar_formacao_automatica(resultado, decisao["criterios"])
        resultado["selecao_automatica"] = {**decisao, **confirmacao}


def reprocessar_pacote(caminho: Path, *, pasta: Path | None = None) -> Path:
    """Reextrai também excluídos; só promove os confirmados, sem navegador."""
    caminho = Path(caminho)
    pacote = json.loads(caminho.read_text(encoding="utf-8"))
    conteudo = pacote.get("conteudo")
    if not isinstance(conteudo, dict) or pacote.get("hash_conteudo") != calcular_hash(conteudo):
        raise ValueError("Integridade do pacote inválida. Reprocessamento interrompido.")
    itens = conteudo.get("curriculos")
    if conteudo.get("versao") != 1 or not isinstance(itens, list):
        raise ValueError("Formato de pacote não reconhecido.")
    contexto = deepcopy(conteudo.get("contexto_lote"))
    selecionados = contexto.get("selecionados") if isinstance(contexto, dict) else None
    tem_evidencias = isinstance(selecionados, list) and any(
        isinstance(x, dict) and "evidencia_revisao" in x for x in selecionados)
    if not itens and not tem_evidencias:
        raise ValueError("Pacote sem currículos ou evidências para reprocessar.")
    erros = conferir_evidencias_revisao(conteudo, conferir_elegibilidade=False)
    if erros:
        raise ValueError("Evidências de revisão inconsistentes: " + " ".join(erros))

    curriculos, por_ref, ids = [], {}, set()
    for numero, item in enumerate(itens, 1):
        referencia = f"curriculo_{numero:03d}"
        if not isinstance(item, dict) or item.get("referencia") != referencia:
            raise ValueError("Referências do pacote inválidas.")
        resultado = _reextrair(item.get("dados"), item.get("html"), ids, referencia)
        _conferir_selecao(resultado, item["dados"])
        curriculos.append(resultado)
        por_ref[referencia] = resultado

    if isinstance(selecionados, list):
        if any(not isinstance(x, dict) for x in selecionados):
            raise ValueError("Contexto do lote inválido.")
        ids_fila = [x.get("id_fila") for x in selecionados]
        if (any(not isinstance(x, str) or not x.strip() for x in ids_fila)
                or len(ids_fila) != len(set(ids_fila))):
            raise ValueError("Identificadores da fila ausentes ou repetidos no contexto.")
        refs = [x.get("referencia") for x in selecionados if x.get("estado") == "extraido"]
        if any(not isinstance(x, str) for x in refs) or len(refs) != len(set(refs)) or set(refs) != set(por_ref):
            raise ValueError("Referências do contexto não correspondem aos currículos.")
        curriculos = []
        for selecionado in selecionados:
            resultado = None
            if selecionado.get("estado") == "extraido":
                resultado = por_ref[selecionado["referencia"]]
                origem = resultado.get("origem_fila")
                if not isinstance(origem, dict) or any(
                        origem.get(k) != selecionado.get(k)
                        for k in ("id_fila", "nivel_formacao", "ano_defesa_informado")):
                    raise ValueError("Origem do currículo não corresponde ao contexto da fila.")
            elif "evidencia_revisao" in selecionado:
                evidencia = selecionado["evidencia_revisao"]
                resultado = _reextrair(evidencia["dados"], evidencia["html"], ids, "Evidência excluída")
                try:
                    validar_populacao(resultado)
                except ForaDaPopulacaoError as erro:
                    selecionado["evidencia_revisao"] = {
                        **evidencia,
                        "dados": {k: v for k, v in resultado.items() if k != "html_validacao"},
                        "motivo": str(erro),
                    }
                    resultado = None
                else:
                    _conferir_selecao(resultado, evidencia["dados"])
                    selecionado.pop("evidencia_revisao")
                    selecionado["estado"] = "extraido"
            if resultado is not None:
                curriculos.append(resultado)
                selecionado["referencia"] = f"curriculo_{len(curriculos):03d}"
            elif "referencia" in selecionado:
                raise ValueError("Referência presente em candidato não extraído.")
        contexto.update(total_planejado=len(selecionados), total_extraido=len(curriculos),
                        completo=len(curriculos) == len(selecionados))

    # Só grava depois de conseguir reextrair e conferir todos os itens.
    destino = caminho.parent if pasta is None else Path(pasta)
    if not curriculos:
        return gerar_pacote_validacao([], [
            "Nenhum currículo aprovável; evidências excluídas preservadas para revisão e reprocessamento."
        ], pasta=destino, contexto_lote=contexto)
    return preparar_pacote_validacao(curriculos, pasta=destino, contexto_lote=contexto)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pacote", type=Path)
    args = parser.parse_args()
    try:
        novo = reprocessar_pacote(args.pacote)
    except Exception as erro:
        # Não expõe o conteúdo restrito de mensagens de bibliotecas.
        print(f"Reprocessamento interrompido ({type(erro).__name__}). Nenhum novo pacote foi gerado.")
        raise SystemExit(1) from None
    print("Novo pacote gerado, pendente de revisão:")
    print(novo.resolve())
    print("Original preservado. Nenhum cadastro, fila ou CSV foi alterado.")


if __name__ == "__main__":
    main()
