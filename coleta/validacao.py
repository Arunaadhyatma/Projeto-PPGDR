import hashlib
import json

from copy import deepcopy
from datetime import datetime, timezone

class ValidacaoPendenteError(ValueError):
    """A coleta ainda não reúne as condições para ser salva."""

def calcular_hash(conteudo: dict) -> str:
    """Identifica o conteúdo exato submetido à revisão."""

    serializado = json.dumps(conteudo, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                             allow_nan=False)

    return hashlib.sha256(serializado.encode("utf-8")).hexdigest()

def criar_parecer_pendente() -> dict:
    """Toda coleta começa sem autorização para persistência."""

    return {
        "estado": "pendente",
        "hash_revisado": None,
        "observacoes": ""
    }

def verificar_liberacao(conteudo: dict, erros_locais: list[str], parecer: dict) -> None:
    """
    Bloqueia o salvamento quando faltar aprovação, houver erros locais ou o conteúdo tiver mudado.
    Não modifica dados nem grava arquivos.
    """

    if erros_locais:
        raise ValidacaoPendenteError("Salvamento bloqueado: corrija os erros da validação local.")

    if parecer.get("estado") != "aprovado":
        raise ValidacaoPendenteError("Salvamento bloqueado: a coleta precisa ser aprovada na revisão.")

    hash_atual = calcular_hash(conteudo)

    if parecer.get("hash_revisado") != hash_atual:
        raise ValidacaoPendenteError(
            "Salvamento bloqueado: o conteúdo mudou ou a aprovação "
            "pertence a outro pacote. Faça uma nova revisão."
        )

def registrar_parecer(pacote: dict, estado: str, hash_revisado: str, observacoes: str,) -> dict:
    """
    Retorna uma cópia do pacote com o parecer registrado.

    Não modifica o original nem grava arquivos.
    """

    if estado not in ("aprovado", "revisar"):
        raise ValueError("O parecer deve ser aprovado ou revisar.")

    if not isinstance(observacoes, str) or not observacoes.strip():
        raise ValueError("Informe as observações da revisão.")

    atualizado = deepcopy(pacote)
    conteudo = atualizado["conteudo"]
    hash_atual = calcular_hash(conteudo)

    if atualizado.get("hash_conteudo") != hash_atual:
        raise ValidacaoPendenteError(
            "O pacote foi alterado após sua geração. "
            "Gere um novo pacote para revisão."
        )

    if hash_revisado != hash_atual:
        raise ValidacaoPendenteError(
            "O parecer pertence a outro conteúdo. "
            "Confira o pacote utilizado na revisão."
        )

    erros = conteudo.get("erros_locais")

    if not isinstance(erros, list):
        raise ValidacaoPendenteError(
            "O pacote não contém uma lista válida de erros locais."
        )

    if estado == "aprovado" and erros:
        raise ValidacaoPendenteError(
            "Não é possível aprovar um pacote com erros locais."
        )

    atualizado["parecer"] = {
        "estado": estado,
        "hash_revisado": hash_revisado,
        "observacoes": observacoes.strip(),
        "registrado_em": datetime.now(timezone.utc).isoformat(),
    }

    return atualizado