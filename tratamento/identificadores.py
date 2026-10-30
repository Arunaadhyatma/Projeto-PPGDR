import csv
import io
import re
from pathlib import Path
from tratamento.gravacao import escrever_atomico

ARQUIVO_IDENTIFICADORES = Path("dados/restritos/identificadores.csv")

CAMPOS = ["id_pesquisa", "nome", "id_lattes"]

def carregar_identificadores() -> list[dict]:
    if not ARQUIVO_IDENTIFICADORES.exists():
        return []

    with ARQUIVO_IDENTIFICADORES.open("r", encoding = "utf-8-sig", newline = "") as arquivo:
        return list(csv.DictReader(arquivo))

def salvar_identificadores(registros: list[dict]) -> None:
    arquivo = io.StringIO(newline="")
    escritor = csv.DictWriter(arquivo, fieldnames=CAMPOS)
    escritor.writeheader()
    escritor.writerows(registros)
    escrever_atomico(ARQUIVO_IDENTIFICADORES, arquivo.getvalue().encode("utf-8-sig"))

def cadastrar_identificador(id_pesquisa: str, id_lattes: str, nome: str = "") -> None:
    if not isinstance(id_pesquisa, str) or not re.fullmatch(r"EGR_[0-9]{4,}", id_pesquisa):
        raise ValueError("Identificador de pesquisa inválido.")
    if not isinstance(id_lattes, str) or not re.fullmatch(r"[0-9]{16}", id_lattes):
        raise ValueError("Identificador Lattes inválido.")
    registros = carregar_identificadores()

    for registro in registros:
        if registro["id_pesquisa"] == id_pesquisa:
            raise ValueError(f"{id_pesquisa} já está cadastrado.")

    for registro in registros:
        if registro["id_lattes"] == id_lattes:
            raise ValueError(f"Este ID Lattes já está associado a {registro['id_pesquisa']}.")

    registros.append({"id_pesquisa": id_pesquisa, "nome": nome, "id_lattes": id_lattes})

    salvar_identificadores(registros)

def buscar_por_id_lattes(id_lattes: str) -> dict | None:
    """
    Porucra um participante já cadastrado pelo seu ID Lattes.
    """

    registros = carregar_identificadores()

    for registro in registros:
        if registro["id_lattes"] == id_lattes:
            return registro

    return None

def gerar_proximo_id(ids_reservados: set[str] | None = None) -> str:
    """
    Gera o próximo EGR_XXXX disponível.

    Considera IDs já cadastrados e também IDs reservados durante uma coleta em lote ainda não salva.
    """

    if ids_reservados is None:
        ids_reservados = set()

    registros = carregar_identificadores()

    ids_existentes = {registro["id_pesquisa"] for registro in registros}

    todos_ids = ids_existentes | ids_reservados

    numeros = []

    for id_pesquisa in todos_ids:
        try:
            numero = int(id_pesquisa.replace("EGR_", ""))
            numeros.append(numero)

        except ValueError:
            continue

    proximo = max(numeros) + 1 if numeros else 1

    return f"EGR_{proximo:04d}"
