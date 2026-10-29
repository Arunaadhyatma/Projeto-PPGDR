"""Reexecuta a extração sobre evidências preservadas, sem acessar o navegador."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from bs4 import BeautifulSoup

from coleta.navegador_lattes import extrair_id_lattes_html, processar_html_curriculo
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.selecao_resultado import validar_formacao_automatica
from coleta.validacao import calcular_hash


def reprocessar_pacote(caminho: Path, *, pasta: Path | None = None) -> Path:
    """Cria uma nova revisão pendente; nunca altera o pacote de origem."""
    caminho = Path(caminho)
    pacote = json.loads(caminho.read_text(encoding="utf-8"))
    conteudo = pacote.get("conteudo")
    if not isinstance(conteudo, dict) or pacote.get("hash_conteudo") != calcular_hash(conteudo):
        raise ValueError("Integridade do pacote inválida. Reprocessamento interrompido.")
    itens = conteudo.get("curriculos")
    if conteudo.get("versao") != 1 or not isinstance(itens, list) or not itens:
        raise ValueError("Formato de pacote não reconhecido ou sem currículos.")

    curriculos = []
    ids = set()
    for numero, item in enumerate(itens, 1):
        referencia = f"curriculo_{numero:03d}"
        if not isinstance(item, dict) or item.get("referencia") != referencia:
            raise ValueError("Referências do pacote inválidas.")
        dados, html = item.get("dados"), item.get("html")
        if not isinstance(dados, dict) or not isinstance(html, str) or not html.strip():
            raise ValueError(f"{referencia}: dados ou HTML ausentes.")
        texto = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
        identidade = extrair_id_lattes_html(html, texto)
        if identidade != dados.get("id_lattes") or identidade in ids:
            raise ValueError(f"{referencia}: identidade divergente ou repetida.")
        ids.add(identidade)
        resultado = {
            "id_lattes": identidade,
            **processar_html_curriculo(html, texto),
            "html_validacao": html,
        }
        if "origem_fila" in dados:
            resultado["origem_fila"] = deepcopy(dados["origem_fila"])
        if "selecao_automatica" in dados:
            decisao = deepcopy(dados["selecao_automatica"])
            confirmacao = validar_formacao_automatica(resultado, decisao["criterios"])
            resultado["selecao_automatica"] = {**decisao, **confirmacao}
        curriculos.append(resultado)

    # Só grava depois de conseguir reextrair e conferir todos os itens.
    return preparar_pacote_validacao(
        curriculos,
        pasta=caminho.parent if pasta is None else Path(pasta),
        contexto_lote=deepcopy(conteudo.get("contexto_lote")),
    )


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
