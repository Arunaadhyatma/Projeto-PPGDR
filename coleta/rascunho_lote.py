"""Atualiza evidências de uma mesma seleção, mantendo rascunhos pendentes."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile

from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.validacao import calcular_hash, criar_parecer_pendente
from tratamento.gravacao import bloquear_coleta, escrever_atomico


class RascunhoError(ValueError):
    pass


@dataclass(frozen=True)
class Rascunho:
    caminho: Path
    original: bytes


def bloquear_pacotes(pasta):
    return bloquear_coleta(Path(pasta), nome=".pacotes_lattes.lock")


def _chave(selecionados):
    if not isinstance(selecionados, list) or not selecionados:
        raise RascunhoError("Seleção do rascunho inválida.")
    valores = []
    for item in selecionados:
        if not isinstance(item, dict):
            raise RascunhoError("Seleção do rascunho inválida.")
        chave = (item.get("id_fila"), item.get("nivel_formacao"), item.get("ano_defesa_informado"))
        if (not isinstance(chave[0], str) or not chave[0].strip()
                or chave[1] not in ("Mestrado", "Doutorado") or type(chave[2]) is not int):
            raise RascunhoError("Identificação da seleção inválida.")
        valores.append(chave)
    if len({x[0] for x in valores}) != len(valores):
        raise RascunhoError("Há candidatos repetidos na seleção.")
    return frozenset(valores)


def _ler(caminho, original):
    pacote = json.loads(original.decode("utf-8-sig"))
    c = pacote.get("conteudo")
    if (not isinstance(c, dict) or c.get("versao") != 1
            or not isinstance(c.get("curriculos"), list)
            or pacote.get("hash_conteudo") != calcular_hash(c)
            or caminho.name != f"lote_{c.get('lote_id')}.json"):
        raise RascunhoError("Há pacote com integridade inválida; confira antes de recoletar.")
    if not c["curriculos"]:
        from coleta.conferencia import conferir_evidencias_revisao
        contexto = c.get("contexto_lote")
        selecionados = contexto.get("selecionados") if isinstance(contexto, dict) else None
        # Pacote vazio arbitrário continua inválido. Só admite o formato de
        # diagnóstico com seleção íntegra, HTML, identidade e origem conferidos.
        tem_evidencias = isinstance(selecionados, list) and any(
            isinstance(x, dict) and ("evidencia_revisao" in x or
                isinstance(x.get('verificacao_selecao'), dict) and bool(x['verificacao_selecao'].get('candidatos')))
            for x in selecionados)
        if not tem_evidencias:
            raise RascunhoError("Pacote sem currículos ou evidências válidas de revisão.")
        _chave(selecionados)
        if (type(contexto.get("total_extraido")) is not int or contexto["total_extraido"] != 0
                or type(contexto.get("total_planejado")) is not int
                or contexto["total_planejado"] != len(selecionados)
                or contexto.get("completo") is not False
                or any(x.get("estado") == "extraido" or "referencia" in x for x in selecionados)
                or conferir_evidencias_revisao(c, conferir_elegibilidade=False)):
            raise RascunhoError("Pacote de evidências com contexto ou identidade inconsistentes.")
        from coleta.verificacao_candidatos import conferir_verificacao
        if any(conferir_verificacao(x['verificacao_selecao']) for x in selecionados
               if 'verificacao_selecao' in x):
            raise RascunhoError('Evidências da seleção inconsistentes no rascunho.')
    return pacote


def _sem_revisao(caminho, pacote):
    return (pacote.get("parecer", {}).get("estado") == "pendente"
            and not any(caminho.parent.glob(caminho.stem + "_revisao_*.json")))


def localizar_rascunho(selecionados, pasta):
    pasta = Path(pasta)
    chave = _chave(selecionados)
    if not pasta.exists():
        return None
    caminhos = [x for x in pasta.rglob("lote_*.json")
                if re.fullmatch(r"lote_[0-9a-f]{32}\.json", x.name)
                and 'historico' not in x.relative_to(pasta).parts
                and not any(parte.startswith(('.rascunho_', '.separacao_', '.organizacao_')) for parte in x.relative_to(pasta).parts)
                and x.resolve().is_relative_to(pasta.resolve())]
    if not caminhos:
        return None
    encontrados = []
    with bloquear_pacotes(pasta):
        for caminho in caminhos:
            if not re.fullmatch(r"lote_[0-9a-f]{32}\.json", caminho.name) or caminho.is_symlink():
                continue
            original = caminho.read_bytes()
            pacote = _ler(caminho, original)
            contexto = pacote["conteudo"].get("contexto_lote")
            if not isinstance(contexto, dict) or not _sem_revisao(caminho, pacote):
                continue
            if _chave(contexto.get("selecionados")) == chave:
                _registros_anteriores(pacote["conteudo"], chave)
                encontrados.append(Rascunho(caminho, original))
    if len(encontrados) > 1:
        raise RascunhoError("Há mais de um rascunho da mesma seleção. Escolha qual manter antes de iniciar a coleta.")
    return encontrados[0] if encontrados else None


def _registros_anteriores(conteudo, chave):
    registros = {}
    for item in conteudo.get("curriculos", []):
        if not isinstance(item, dict) or not isinstance(item.get("dados"), dict):
            raise RascunhoError("Rascunho anterior com registros inválidos.")
        origem = item["dados"].get("origem_fila")
        if not isinstance(origem, dict) or not _chave([origem]).issubset(chave):
            raise RascunhoError("Origem do currículo não corresponde ao rascunho.")
        identificador = origem["id_fila"]
        if identificador in registros or not isinstance(item.get("html"), str) or not item["html"].strip():
            raise RascunhoError("Rascunho anterior repetido ou sem evidência HTML.")
        registros[identificador] = item
    return registros


def _mesclar_rascunho(anterior, curriculos, contexto):
    novo_contexto = deepcopy(contexto)
    chave = _chave(novo_contexto["selecionados"])
    if chave != _chave(anterior["contexto_lote"]["selecionados"]):
        raise RascunhoError("A nova seleção não corresponde ao rascunho.")
    antigos = _registros_anteriores(anterior, chave)
    evidencias_anteriores = {
        x["id_fila"]: deepcopy(x) for x in anterior["contexto_lote"]["selecionados"]
        if "evidencia_revisao" in x
    }
    verificacoes_anteriores = {x['id_fila']: deepcopy(x['verificacao_selecao'])
        for x in anterior['contexto_lote']['selecionados'] if 'verificacao_selecao' in x}
    novos = {}
    for curriculo in curriculos:
        origem = curriculo.get("origem_fila")
        if not isinstance(origem, dict) or not _chave([origem]).issubset(chave) or origem["id_fila"] in novos:
            raise RascunhoError("Há origem inválida ou repetida na recoleta.")
        novos[origem["id_fila"]] = curriculo
    agora = datetime.now(timezone.utc).isoformat()
    mesclados, datas, preservados = [], [], 0
    for selecionado in novo_contexto["selecionados"]:
        identificador = selecionado["id_fila"]
        if identificador in novos:
            registro = deepcopy(novos[identificador])
            selecionado.pop("evidencia_revisao", None)
            incluido_em = agora
            selecionado["preservado_da_coleta_anterior"] = False
        elif identificador in antigos:
            if "evidencia_revisao" in selecionado:
                raise RascunhoError("Nova evidência recusada conflita com currículo anterior; preserve os dois pacotes para revisão.")
            item = antigos[identificador]
            registro = {**deepcopy(item["dados"]), "html_validacao": item["html"]}
            incluido_em = item.get("incluido_no_pacote_em", anterior["criado_em"])
            selecionado["estado_ultima_tentativa"] = selecionado.get("estado")
            selecionado["preservado_da_coleta_anterior"] = True
            preservados += 1
        else:
            if identificador in verificacoes_anteriores and 'verificacao_selecao' not in selecionado:
                selecionado['verificacao_selecao'] = verificacoes_anteriores[identificador]
            if identificador in evidencias_anteriores and "evidencia_revisao" not in selecionado:
                anterior_selecionado = evidencias_anteriores[identificador]
                selecionado["estado_ultima_tentativa"] = selecionado.get("estado")
                selecionado["estado"] = "formacao_nao_confirmada"
                selecionado["evidencia_revisao"] = anterior_selecionado["evidencia_revisao"]
            continue
        mesclados.append(registro)
        datas.append(incluido_em)
        selecionado["estado"] = "extraido"
        selecionado["referencia"] = f"curriculo_{len(mesclados):03d}"
    identidades = [x.get("id_lattes") for x in mesclados]
    if len(set(identidades)) != len(identidades):
        raise RascunhoError("A mesclagem associaria o mesmo currículo a pessoas diferentes.")
    novo_contexto.update(total_planejado=len(novo_contexto["selecionados"]),
                        total_extraido=len(mesclados),
                        completo=len(mesclados) == len(novo_contexto["selecionados"]),
                        extraidos_nesta_execucao=len(novos), preservados_da_coleta_anterior=preservados)
    return mesclados, novo_contexto, datas, preservados


def atualizar_rascunho(rascunho, curriculos, contexto):
    """Preserva os não recoletados; só substitui após serializar o pacote completo."""
    from coleta.organizacao_pacotes import desatualizado, organizar_coleta
    anterior = _ler(rascunho.caminho, rascunho.original)
    if (any(desatualizado(c) for c in curriculos)
            or any(desatualizado(x.get('dados')) for x in anterior['conteudo']['curriculos'])
            or anterior['conteudo'].get('contexto_lote', {}).get('grupo_armazenamento')):
        pasta = rascunho.caminho.parent
        if pasta.name == 'desatualizados': pasta = pasta.parent
        return organizar_coleta(curriculos, pasta, contexto, rascunhos=[rascunho])
    caminho = rascunho.caminho
    with bloquear_pacotes(caminho.parent):
        if caminho.is_symlink() or caminho.read_bytes() != rascunho.original:
            raise RascunhoError("O rascunho mudou durante a coleta. Atualização bloqueada.")
        pacote = _ler(caminho, rascunho.original)
        if not _sem_revisao(caminho, pacote):
            raise RascunhoError("O rascunho recebeu uma revisão durante a coleta. Atualização bloqueada.")
        anterior = pacote["conteudo"]
        mesclados, novo_contexto, datas, preservados = _mesclar_rascunho(anterior, curriculos, contexto)
        agora = datetime.now(timezone.utc).isoformat()
        # Revalida todos, inclusive os preservados. Staging não é pacote ativo.
        with tempfile.TemporaryDirectory(prefix=".rascunho_", dir=caminho.parent) as temporaria:
            if mesclados:
                gerado = preparar_pacote_validacao(mesclados, pasta=Path(temporaria), contexto_lote=novo_contexto)
            else:
                gerado = gerar_pacote_validacao([], [
                    "Nenhum currículo aprovável; evidências excluídas preservadas para revisão e reprocessamento."
                ], pasta=Path(temporaria), contexto_lote=novo_contexto)
            atualizado = json.loads(gerado.read_text(encoding="utf-8"))
        c = atualizado["conteudo"]
        from coleta.conferencia import conferir_evidencias_revisao
        if conferir_evidencias_revisao(c, conferir_elegibilidade=False):
            raise RascunhoError("Evidências de revisão inconsistentes na mesclagem; rascunho anterior preservado.")
        c.update(lote_id=anterior["lote_id"], criado_em=anterior["criado_em"], atualizado_em=agora)
        for item, incluido_em in zip(c["curriculos"], datas):
            item["incluido_no_pacote_em"] = incluido_em
        atualizado["hash_conteudo"] = calcular_hash(c)
        atualizado["parecer"] = criar_parecer_pendente()
        texto = json.dumps(atualizado, ensure_ascii=False, indent=2, allow_nan=False)
        if caminho.is_symlink() or caminho.read_bytes() != rascunho.original or not _sem_revisao(caminho, pacote):
            raise RascunhoError("O rascunho mudou antes da substituição. Atualização bloqueada.")
        escrever_atomico(caminho, texto.encode("utf-8"))
    print(f"Rascunho atualizado: {len(curriculos)} recoletados; {preservados} preservados. Nova revisão obrigatória.")
    return caminho
