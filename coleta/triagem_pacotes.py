"""Triagem local de pacotes pendentes: organiza a leitura, mas não aprova nada.

Reaproveita a auditoria existente (hash, divergências entre dados e HTML e avisos da
fonte). Não aprova, não salva CSVs, não altera a fila e não grava arquivos. "Sem
pendências locais" significa apenas que a checagem automática nada encontrou; só
cobre o que o código sabe conferir e não substitui a leitura do HTML.
"""

import argparse
import json
import re
from pathlib import Path

from coleta.auditar_pacote import auditar_pacote

REVISAR = "REVISAR"
ATENCAO = "ATENÇÃO"
SEM_PENDENCIAS = "SEM PENDÊNCIAS LOCAIS"
SUBSTITUIDO = "SUBSTITUÍDO"

_PADRAO_PACOTE = re.compile(r"lote_[0-9a-f]{32}\.json")
_PASTAS_IGNORADAS = ("historico", ".rascunho_", ".separacao_", ".organizacao_")
_MAXIMO_DETALHES = 5

# Trechos das mensagens de conferir_anomalias_fonte. Um aviso desconhecido cai em
# "outro aviso" e continua exigindo atenção: na dúvida, escala.
_CATEGORIAS_AVISO = (
    ("pós-doutorado com ano isolado", "pós-doutorado sem situação explícita"),
    ("fora do intervalo 1800–2199", "ano de obtenção fora do intervalo"),
    ("mestrado declarado em andamento", "mestrado em andamento"),
    ("curso confirmado no resumo", "curso confirmado pelo resumo"),
    ("instituição concedente não identificada", "prêmio sem instituição concedente"),
)


def categoria_aviso(texto):
    for trecho, categoria in _CATEGORIAS_AVISO:
        if trecho in texto:
            return categoria
    return "outro aviso"


def listar_pacotes(pasta):
    """Pacotes originais, sem histórico nem pastas de trabalho."""
    pasta = Path(pasta)
    if pasta.is_file():
        return [pasta]
    achados = []
    for caminho in pasta.rglob("*.json"):
        partes = caminho.relative_to(pasta).parts
        if _PADRAO_PACOTE.fullmatch(caminho.name) and not any(
                parte.startswith(_PASTAS_IGNORADAS) for parte in partes):
            achados.append(caminho)
    return sorted(achados)


def _referencia(texto):
    achado = re.match(r"(curriculo_\d{3})\b", texto)
    return achado.group(1) if achado else None


def _agrupar_avisos(avisos):
    grupos = {}
    for aviso in avisos:
        grupos.setdefault(categoria_aviso(aviso), []).append(_referencia(aviso))
    return grupos


def triar_pacote(caminho):
    """Classifica um pacote. Nunca levanta exceção por causa do conteúdo."""
    caminho = Path(caminho)
    resultado = {"caminho": caminho, "classificacao": None, "estado_parecer": None,
                 "total_curriculos": None, "hash": None, "motivos": [], "avisos": {}}
    try:
        pacote = json.loads(caminho.read_text(encoding="utf-8-sig"))
        parecer = pacote.get("parecer")
        resultado["estado_parecer"] = parecer.get("estado") if isinstance(parecer, dict) else None
        auditoria = auditar_pacote(caminho)
    except Exception as erro:
        resultado.update(classificacao=REVISAR, motivos=[
            f"Pacote ilegível ou com hash inválido ({type(erro).__name__}). Não use este arquivo."])
        return resultado
    resultado.update(hash=auditoria["hash_conteudo"], total_curriculos=auditoria["total_curriculos"],
                     avisos=_agrupar_avisos(auditoria["avisos"]))
    if auditoria["erros"]:
        resultado.update(classificacao=REVISAR, motivos=list(auditoria["erros"]))
        return resultado
    contexto = pacote["conteudo"].get("contexto_lote")
    motivos = []
    if isinstance(contexto, dict) and contexto.get("completo") is not True:
        motivo = contexto.get("motivo_interrupcao")
        motivos.append(
            f"Lote parcial: {contexto.get('total_extraido')} de {contexto.get('total_planejado')} "
            f"extraídos" + (f" (motivo: {motivo})." if motivo else "."))
    elif not isinstance(contexto, dict):
        motivos.append("Pacote sem contexto de lote: não é possível confirmar que está completo.")
    if resultado["avisos"] or motivos:
        resultado.update(classificacao=ATENCAO, motivos=motivos)
    else:
        resultado["classificacao"] = SEM_PENDENCIAS
    return resultado


def _estado_parecer(caminho):
    """Estado do parecer gravado no arquivo, ou None se não der para ler."""
    try:
        parecer = json.loads(Path(caminho).read_text(encoding="utf-8-sig")).get("parecer")
        return parecer.get("estado") if isinstance(parecer, dict) else None
    except Exception:
        return None


def _estado_da_revisao(caminho):
    """O revisar-lote não altera o original: grava <nome>_revisao_<id>.json ao lado dele.
    Devolve o estado da revisão mais recente, ou None se não houver nenhuma."""
    caminho = Path(caminho)
    revisoes = sorted(caminho.parent.glob(f"{caminho.stem}_revisao_*.json"),
                      key=lambda p: p.stat().st_mtime)
    if not revisoes:
        return None
    return _estado_parecer(revisoes[-1]) or "revisão ilegível"


def _assinatura(caminho):
    """(criado_em, candidatos planejados, candidatos extraídos) ou None se não der para saber."""
    try:
        conteudo = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))["conteudo"]
        selecionados = conteudo["contexto_lote"]["selecionados"]
        planejados = frozenset(item["id_fila"] for item in selecionados)
        extraidos = frozenset(item["id_fila"] for item in selecionados if item.get("estado") == "extraido")
        criado = conteudo["criado_em"]
        if not planejados or not isinstance(criado, str):
            return None
        return criado, planejados, extraidos
    except Exception:
        return None


def _substituto(caminho, pacotes, estados, assinaturas):
    """Pacote que substituiu este, ou None. Exige, ao mesmo tempo: mesma pasta, criado depois,
    mesmos candidatos planejados, todas as extrações do antigo e revisão aprovada.
    Na dúvida (qualquer dado ausente), não considera substituído."""
    def assinatura(alvo):
        if alvo not in assinaturas:
            assinaturas[alvo] = _assinatura(alvo)
        return assinaturas[alvo]

    antiga = assinatura(caminho)
    if antiga is None:
        return None
    for outro in pacotes:
        if outro == caminho or outro.parent != caminho.parent or estados.get(outro) != "aprovado":
            continue
        nova = assinatura(outro)
        if nova and nova[0] > antiga[0] and nova[1] == antiga[1] and antiga[2] <= nova[2]:
            return outro
    return None


def triar_pasta(pasta, progresso=None):
    """Tria os pacotes ainda sem revisão (os substituídos por outro aprovado não são auditados); devolve (resultados, ignorados por estado).

    progresso(numero, total, caminho) é chamado antes de auditar cada pacote, pois a
    auditoria lê todos os HTMLs e pode demorar.
    """
    pacotes = listar_pacotes(pasta)
    candidatos, ignorados, estados = [], {}, {}
    for caminho in pacotes:
        estado = _estado_da_revisao(caminho) or _estado_parecer(caminho)
        estados[caminho] = estado
        if estado is not None and estado != "pendente":
            ignorados[estado] = ignorados.get(estado, 0) + 1
        else:
            candidatos.append(caminho)
    resultados, a_auditar, assinaturas = [], [], {}
    for caminho in candidatos:
        outro = _substituto(caminho, pacotes, estados, assinaturas)
        if outro is None:
            a_auditar.append(caminho)
            continue
        resultados.append({
            "caminho": caminho, "classificacao": SUBSTITUIDO, "estado_parecer": "pendente",
            "total_curriculos": None, "hash": None, "avisos": {},
            "motivos": [f"Substituído por {outro.name} (mais recente, aprovado, mesmos candidatos). "
                        "Não foi auditado; confira o pacote indicado."]})
    for numero, caminho in enumerate(a_auditar, 1):
        if progresso is not None:
            progresso(numero, len(a_auditar), caminho)
        resultados.append(triar_pacote(caminho))
    ordem = {REVISAR: 0, ATENCAO: 1, SEM_PENDENCIAS: 2, SUBSTITUIDO: 3}
    resultados.sort(key=lambda r: (ordem[r["classificacao"]], str(r["caminho"])))
    return resultados, ignorados


def _linhas(resultado, raiz):
    try:
        nome = Path(resultado["caminho"]).relative_to(raiz)
    except ValueError:
        nome = resultado["caminho"]
    total = resultado["total_curriculos"]
    sufixo = f"  ({total} currículos, hash {resultado['hash'][:12]})" if resultado["hash"] else ""
    linhas = [f"[{resultado['classificacao']}] {nome}{sufixo}"]
    motivos = resultado["motivos"]
    for motivo in motivos[:_MAXIMO_DETALHES]:
        linhas.append(f"    - {motivo}")
    if len(motivos) > _MAXIMO_DETALHES:
        linhas.append(f"    - ... e mais {len(motivos) - _MAXIMO_DETALHES} item(ns). Rode auditar-lote para a lista completa.")
    for categoria, referencias in resultado["avisos"].items():
        quem = ", ".join(r for r in dict.fromkeys(referencias) if r)
        linhas.append(f"    - {len(referencias)} × {categoria}" + (f" ({quem})" if quem else ""))
    return linhas


def montar_relatorio(resultados, ignorados, raiz):
    linhas = ["TRIAGEM LOCAL DE PACOTES — não aprova, não salva e não altera a fila", ""]
    if not resultados:
        linhas.append("Nenhum pacote pendente encontrado.")
    for resultado in resultados:
        linhas.extend(_linhas(resultado, raiz))
        linhas.append("")
    contagem = {c: sum(1 for r in resultados if r["classificacao"] == c)
                for c in (REVISAR, ATENCAO, SEM_PENDENCIAS, SUBSTITUIDO)}
    linhas.append("Resumo: " + ", ".join(f"{n} {c}" for c, n in contagem.items()))
    if ignorados:
        linhas.append("Pulados por já terem revisão registrada: " + ", ".join(
            f"{n} {estado or 'sem estado'}" for estado, n in sorted(ignorados.items(), key=str)))
    linhas.append("")
    linhas.append("Atenção: 'sem pendências locais' não é aprovação. A checagem automática só cobre o que o")
    linhas.append("código sabe conferir. Cada pacote ainda precisa de leitura e de revisar-lote.")
    return "\n".join(linhas)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", nargs="?", type=Path, default=Path("dados/validacao"))
    args = parser.parse_args(argv)
    if not args.pasta.exists():
        print("Pasta ou pacote não encontrado.")
        return 1
    raiz = args.pasta if args.pasta.is_dir() else args.pasta.parent

    def progresso(numero, total, caminho):
        try:
            nome = Path(caminho).relative_to(raiz)
        except ValueError:
            nome = caminho
        print(f"Conferindo {numero}/{total}: {nome} (pode levar alguns minutos)...", flush=True)

    resultados, ignorados = triar_pasta(args.pasta, progresso)
    print()
    print(montar_relatorio(resultados, ignorados, raiz))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
