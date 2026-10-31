import csv
import io
import re
from pathlib import Path
from datetime import date
from tratamento.gravacao import escrever_atomico

PASTA_ANALISE = Path("dados/analise")

ARQUIVO_FORMACAO = PASTA_ANALISE / "formacao.csv"

ARQUIVO_ATUACAO = PASTA_ANALISE / "atuacao_profissional.csv"

ARQUIVO_METADADOS = PASTA_ANALISE / "metadados_curriculos.csv"

ARQUIVO_ATIVIDADES = PASTA_ANALISE / "atividades_profissionais.csv"

ARQUIVO_PRODUCOES = PASTA_ANALISE / "producoes_academicas.csv"

ARQUIVO_CITACOES = PASTA_ANALISE / "citacoes.csv"

ARQUIVO_ORIENTACOES = PASTA_ANALISE / "orientacoes.csv"

ARQUIVO_PREMIOS_TITULOS = PASTA_ANALISE / "premios_titulos.csv"

ARQUIVO_RESUMOS = PASTA_ANALISE / "resumos_curriculos.csv"

CAMPOS_ATIVIDADES = [
    "id_pesquisa", "periodo_original", "mes_inicio", "ano_inicio", "mes_fim",
    "ano_fim", "instituicao", "sigla_instituicao", "pais", "tipo_atividade",
    "contexto_atividade", "cargo_funcao",
]

CAMPOS_FORMACAO = [
    "id_pesquisa",
    "periodo_original",
    "ano_inicio",
    "ano_fim",
    "ano_obtencao",
    "tipo_formacao",
    "situacao",
    "curso",
    "instituicao",
    "sigla_instituicao",
    "pais",
]

CAMPOS_ATUACAO = [
    "id_pesquisa",
    "periodo_original",
    "ano_inicio",
    "ano_fim",
    "instituicao",
    "sigla_instituicao",
    "pais",
    "vinculo",
    "enquadramento_funcional",
    "regime",
]

CAMPOS_PRODUCOES = [
    "id_pesquisa",
    "tipo_producao",
    "ano",
    "doi",
    "texto_original"
]

CAMPOS_METADADOS = [
    "id_pesquisa",
    "ultima_atualizacao_lattes",
    "situacao_mestrado_lattes",
    "conclusao_mestrado_nao_atualizada",
]

CAMPOS_CITACOES = [
    "id_pesquisa",
    "fonte",
    "total_trabalhos",
    "total_citacoes",
    "data_referencia_fonte",
    "data_coleta"
]

CAMPOS_ORIENTACOES = [
    "id_pesquisa",
    "situacao",
    "tipo_orientacao",
    "ano",
    "curso",
    "instituicao",
    "papel"
]

CAMPOS_PREMIOS_TITULOS = [
    "id_pesquisa",
    "ano",
    "premio_titulo",
    "instituicao_concedente",
]

CAMPOS_RESUMOS = [
    "id_pesquisa",
    "resumo_curriculo",
]

def validar_id_pesquisa(id_pesquisa: str) -> None:
    """
    Garante que o identificador siga o padrão EGR_0001.
    """

    if not isinstance(id_pesquisa, str) or not re.fullmatch(r"EGR_[0-9]{4,}", id_pesquisa):
        raise ValueError(
            "ID inválido. Use o formato EGR_0001."
        )

def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []

    with caminho.open("r", encoding = "utf-8-sig", newline = "") as arquivo:
        return list(csv.DictReader(arquivo))

def _salvar_csv(caminho: Path, campos: list[str], registros: list[dict]) -> None:
    # Serializa por inteiro antes de substituir o arquivo anterior.
    arquivo = io.StringIO(newline="")
    escritor = csv.DictWriter(arquivo, fieldnames=campos)
    escritor.writeheader()
    escritor.writerows(registros)
    escrever_atomico(caminho, arquivo.getvalue().encode("utf-8-sig"))

def _substituir_registros(caminho: Path, campos: list[str], id_pesquisa: str, novos_registros: list[dict]) -> None:
    """
    Remove registros antigos do mesmo egresso e grava a coleta atual.

    Isso evita duplicação caso o currículo seja coletado novamente.
    """

    registros_existentes = _ler_csv(caminho)

    registros_existentes = [
        registro
        for registro in registros_existentes
        if registro.get("id_pesquisa")
        != id_pesquisa
    ]

    preparados = []

    for registro in novos_registros:
        novo = {**registro, "id_pesquisa": id_pesquisa}

        preparados.append(novo)

    todos = (registros_existentes + preparados)

    _salvar_csv(caminho, campos, todos)

def salvar_metadados(id_pesquisa: str, ultima_atualizacao_lattes: str | None,
                     *, situacao_mestrado_lattes: str | None = None) -> None:
    """
    Salva os metadados gerais do currículo, mantendo apenas um registro por egresso.
    """

    registro = {"ultima_atualizacao_lattes": ultima_atualizacao_lattes or "",
                "situacao_mestrado_lattes": situacao_mestrado_lattes,
                "conclusao_mestrado_nao_atualizada": (
                    1 if situacao_mestrado_lattes == 'Em andamento' else
                    0 if situacao_mestrado_lattes == 'Concluída' else None)}

    _substituir_registros(ARQUIVO_METADADOS, CAMPOS_METADADOS, id_pesquisa, [registro])

def salvar_coleta(id_pesquisa: str, resultado: dict) -> None:
    """
    Persiste somente os dados pseudonimizados.
    """

    validar_id_pesquisa(id_pesquisa)

    _substituir_registros(ARQUIVO_FORMACAO, CAMPOS_FORMACAO, id_pesquisa, resultado["formacao"])
    _substituir_registros(ARQUIVO_ATUACAO, CAMPOS_ATUACAO, id_pesquisa, resultado["atuacao_profissional"])
    if "atividades_profissionais" in resultado:
        _substituir_registros(ARQUIVO_ATIVIDADES, CAMPOS_ATIVIDADES, id_pesquisa, resultado["atividades_profissionais"])
    if "producoes_academicas" in resultado:
        _substituir_registros(ARQUIVO_PRODUCOES, CAMPOS_PRODUCOES, id_pesquisa, resultado["producoes_academicas"])
    salvar_metadados(id_pesquisa, resultado.get("ultima_atualizacao_lattes"),
                     situacao_mestrado_lattes=resultado.get('situacao_mestrado_lattes'))
    if "citacoes" in resultado:
        _adicionar_registros_historicos(ARQUIVO_CITACOES, CAMPOS_CITACOES, id_pesquisa, resultado["citacoes"])
    if "orientacoes" in resultado:
        _substituir_registros(ARQUIVO_ORIENTACOES, CAMPOS_ORIENTACOES, id_pesquisa, resultado["orientacoes"])
    if "premios_titulos" in resultado:
        _substituir_registros(ARQUIVO_PREMIOS_TITULOS, CAMPOS_PREMIOS_TITULOS, id_pesquisa, resultado["premios_titulos"])
    if "resumo_curriculo" in resultado:
        registro = {"resumo_curriculo": resultado["resumo_curriculo"] or ""}
        _substituir_registros(ARQUIVO_RESUMOS, CAMPOS_RESUMOS, id_pesquisa, [registro])

def _adicionar_registros_historicos(caminho: Path, campos: list[str], id_pesquisa: str, novos: list[dict]) -> None:
    """
    Adiciona novos registros históricos sem apagar
    observações anteriores e sem duplicar snapshots iguais.
    """

    existentes = _ler_csv(caminho)

    for registro in novos:
        novo = {
            **registro,
            "id_pesquisa": id_pesquisa,
            "data_coleta": date.today().isoformat()
        }

        duplicado = any(
            str(existente.get("id_pesquisa", "")) == str(novo["id_pesquisa"])
            and str(existente.get("fonte", "")) == str(novo["fonte"])
            and str(existente.get("total_trabalhos", "")) == ("" if novo["total_trabalhos"] is None else str(novo["total_trabalhos"]))
            and str(existente.get("total_citacoes", "")) == ("" if novo["total_citacoes"] is None else str(novo["total_citacoes"]))
            and str(existente.get("data_referencia_fonte", "")) == str(novo["data_referencia_fonte"] or "")
            for existente in existentes
        )

        if not duplicado:
            existentes.append(novo)

    _salvar_csv(
        caminho,
        campos,
        existentes
    )
