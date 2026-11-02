import re
import json
import warnings
import time
from uuid import uuid4

from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

from bs4 import BeautifulSoup

from coleta.cdp_lattes import ENDPOINT, ler_html_aba, executar_script_busca
from coleta.cdp_lattes import AcionamentoIncertoError

from parsers.resultados_busca import extrair_resultados_busca
from parsers.detalhes_busca import extrair_detalhes_busca

class ResultadosIndisponiveisError(RuntimeError):
    """Nenhuma lista foi reconhecida; permite aguardar o carregamento."""


class PainelNaoCarregadoError(RuntimeError):
    """Painel ainda ausente; permite aguardar sem repetir o clique."""

def localizar_aba_busca() -> dict:
    """Localiza uma única aba com o formulário de busca simples."""

    with build_opener(ProxyHandler({})).open(
        ENDPOINT + "/json/list",
        timeout=5,
    ) as resposta:
        abas = json.load(resposta)

    if not isinstance(abas, list):
        raise ValueError("Resposta inválida do navegador.")

    encontradas = []

    for numero, aba in enumerate(abas, start=1):
        if not isinstance(aba, dict):
            continue

        url = urlsplit(aba.get("url", ""))

        if (
            aba.get("type") != "page"
            or url.scheme not in ("http", "https")
            or url.hostname != "buscatextual.cnpq.br"
        ):
            continue

        if url.path == "/buscatextual/visualizacv.do":
            continue

        try:
            html = ler_html_aba(aba)
            soup = BeautifulSoup(html, "lxml")

            formulario = soup.select_one("#busca_simples")

            if formulario is None:
                continue

            campos = (
                "#buscaNome",
                "#textoBusca",
                "#buscarDoutores",
                "#buscarDemais",
            )

            if all(
                formulario.select_one(campo) is not None
                for campo in campos
            ):
                encontradas.append(aba)

        except Exception as erro:
            warnings.warn(
                f"Aba candidata {numero}: não foi possível conferir "
                f"o formulário ({type(erro).__name__}).",
                stacklevel=2,
            )

    if not encontradas:
        raise RuntimeError(
            "Nenhuma aba com o formulário de busca do Lattes "
            "foi encontrada. Abra a busca simples no Brave."
        )

    if len(encontradas) > 1:
        raise RuntimeError(
            "Há mais de uma aba com o formulário de busca. "
            "Mantenha apenas uma para esta operação."
        )

    return encontradas[0]

def preencher_nome_busca(aba: dict, nome: str) -> dict:
    """Preenche a busca simples, sem executar a pesquisa."""

    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Informe um nome para pesquisar.")

    nome = " ".join(nome.split())

    # Serialização protege aspas e outros caracteres no nome.
    nome_json = json.dumps(nome, ensure_ascii=True)

    script = """
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }

        const formulario = document.querySelector("#busca_simples");

        if (
            !formulario ||
            formulario.getClientRects().length === 0
        ) {
            throw new Error("A busca simples não está visível.");
        }

        const obter = (seletor, tipo) => {
            const elementos = formulario.querySelectorAll(seletor);

            if (
                elementos.length !== 1 ||
                !(elementos[0] instanceof HTMLInputElement) ||
                elementos[0].type !== tipo ||
                elementos[0].disabled
            ) {
                throw new Error("Controle de busca indisponível.");
            }

            return elementos[0];
        };

        const porNome = obter("#buscaNome", "checkbox");
        const porAssunto = obter("#buscaAssunto", "checkbox");
        const campo = obter("#textoBusca", "text");
        const doutores = obter("#buscarDoutores", "checkbox");
        const demais = obter("#buscarDemais", "checkbox");

        if (!porNome.checked) {
            porNome.click();
        }

        if (!porNome.checked || porAssunto.checked) {
            throw new Error("Não foi possível ativar a busca por nome.");
        }

        for (const base of [doutores, demais]) {
            if (!base.checked) {
                base.click();
            }
        }

        const nomePesquisado = __NOME_JSON__;

        campo.value = nomePesquisado;
        campo.dispatchEvent(new Event("input", {bubbles: true}));
        campo.dispatchEvent(new Event("change", {bubbles: true}));

        if (
            campo.value !== nomePesquisado ||
            !doutores.checked ||
            !demais.checked
        ) {
            throw new Error("O preenchimento não foi confirmado.");
        }

        return {
            preenchido: true,
            nome: campo.value,
            doutores: doutores.checked,
            demais: demais.checked,
            busca_disparada: false
        };
    })()
    """.replace("__NOME_JSON__", nome_json)

    resultado = executar_script_busca(aba, script)

    if (
        not isinstance(resultado, dict)
        or resultado.get("preenchido") is not True
        or resultado.get("nome") != nome
        or resultado.get("doutores") is not True
        or resultado.get("demais") is not True
        or resultado.get("busca_disparada") is not False
    ):
        raise RuntimeError("O formulário não confirmou o preenchimento.")

    return resultado

# Filtro "Formação Acadêmica/Titulação" da busca simples do Lattes. Restringe a
# busca a currículos com mestrado na instituição informada; o curso
# (Desenvolvimento Regional) continua sendo confirmado no currículo completo.
# País, região e UF ficam em "Todos": com eles o site devolveu zero resultado
# para quem tem o cadastro sem esses campos (teste real de 01/11/2026).
FILTRO_FORMACAO = {"nivel": "Mestrado", "pais": "0", "regiao": "0", "uf": "0"}

# O campo Instituição compara com o nome por extenso gravado no currículo: a
# sigla "FURB" não encontra os mesmos currículos. Ordem: da mais abrangente à menos.
INSTITUICOES_FILTRO = ("Universidade Regional de Blumenau", "FURB")

# Níveis aceitos no filtro. O valor é o do campo "Nível" da busca do Lattes
# (observado no HTML real de 02/11/2026: "Mestrado" e "Doutorado").
NIVEIS_FILTRO = ("Mestrado", "Doutorado")


def filtro_formacao_do_nivel(nivel: str = "Mestrado") -> dict:
    """Filtro de formação para o nível informado (padrão: Mestrado, como sempre foi)."""

    if nivel not in NIVEIS_FILTRO:
        raise ValueError(f"Nível de formação sem filtro definido: {nivel!r}.")
    return {**FILTRO_FORMACAO, "nivel": nivel}


def definir_filtro_formacao(aba: dict, instituicao: str | None, *,
                            nivel: str = "Mestrado", tentativas: int = 10) -> dict:
    """Aplica (ou remove, com None) o filtro de formação, sem executar a pesquisa."""

    filtro = filtro_formacao_do_nivel(nivel)

    if instituicao is not None and (not isinstance(instituicao, str) or not instituicao.strip()):
        raise ValueError("Informe a instituição do filtro ou None para removê-lo.")

    instituicao = None if instituicao is None else " ".join(instituicao.split())

    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }

        const instituicao = __INSTITUICAO_JSON__;
        const desejado = __FILTRO_JSON__;

        const unico = (raiz, seletor) => {
            const encontrados = raiz.querySelectorAll(seletor);
            if (encontrados.length !== 1) {
                throw new Error("Controle do filtro de formação indisponível.");
            }
            return encontrados[0];
        };

        const marca = unico(document, "#filtro2");
        const modal = unico(document, "#modal_formacao");
        const campos = {
            nivel: unico(modal, "#nivelFormacao"),
            pais: unico(modal, "#paisFormacao"),
            regiao: unico(modal, "#regiaoFormacao"),
            uf: unico(modal, "#ufFormacao")
        };
        const campoInstituicao = unico(modal, "#nomeInstFormacao");
        const aplicar = unico(modal, "#preencheCategoriaNivelBolsa");
        const limpar = unico(modal, "#limparCategoriaNivelBolsa");

        const lerEstado = () => ({
            nivel: campos.nivel.value, pais: campos.pais.value,
            regiao: campos.regiao.value, uf: campos.uf.value,
            instituicao: campoInstituicao.value
        });

        const avisar = (elemento, evento) =>
            elemento.dispatchEvent(new Event(evento, {bubbles: true}));

        if (instituicao === null) {
            const vazio = lerEstado();
            const ativo = marca.checked || Object.values(vazio).some(
                valor => valor !== "" && valor !== "0");
            if (ativo) {
                limpar.click();
            }
            return {filtro: null, marcado: marca.checked, estado: lerEstado()};
        }

        if (!marca.checked) {
            marca.click();
        } else if (modal.getClientRects().length === 0) {
            // Já aplicado antes: desmarcar e marcar de novo reabre a janela.
            marca.click();
            marca.click();
        }

        if (!marca.checked || modal.getClientRects().length === 0) {
            return {modal_fechado: true};
        }

        // Mudar o país pode recarregar as listas de região e UF: repete até estabilizar.
        for (let volta = 0; volta < 3; volta++) {
            for (const [nome, campo] of Object.entries(campos)) {
                if (campo.value === desejado[nome]) continue;
                if (!Array.from(campo.options).some(o => o.value === desejado[nome])) {
                    throw new Error("Opção do filtro de formação indisponível: " + nome);
                }
                campo.value = desejado[nome];
                avisar(campo, "change");
            }
        }
        campoInstituicao.value = instituicao;
        avisar(campoInstituicao, "input");
        avisar(campoInstituicao, "change");

        const antes = lerEstado();
        aplicar.click();

        return {filtro: antes, marcado: marca.checked, estado: lerEstado()};
    })()
    """.replace("__INSTITUICAO_JSON__", json.dumps(instituicao, ensure_ascii=True)) \
       .replace("__FILTRO_JSON__", json.dumps(filtro, ensure_ascii=True))

    for tentativa in range(tentativas):
        try:
            resultado = executar_script_busca(aba, script)
        except RuntimeError as erro:
            # Formulário recém-aberto: os controles do filtro podem ainda não ter sido montados.
            if "Controle do filtro de formação indisponível" in str(erro) and tentativa < tentativas - 1:
                time.sleep(0.5)
                continue
            raise

        if isinstance(resultado, dict) and resultado.get("modal_fechado") is True:
            time.sleep(0.3)
            continue

        if instituicao is None:
            sem_filtro = (
                isinstance(resultado, dict)
                and resultado.get("filtro") is None
                and resultado.get("marcado") is False
                and all(v in ("", "0") for v in (resultado.get("estado") or {}).values())
                and isinstance(resultado.get("estado"), dict)
            )
            if not sem_filtro:
                raise RuntimeError("A remoção do filtro de formação não foi confirmada.")
            return resultado

        esperado = {**filtro, "instituicao": instituicao}

        if (
            not isinstance(resultado, dict)
            or resultado.get("filtro") != esperado
            or resultado.get("estado") != esperado
            or resultado.get("marcado") is not True
        ):
            raise RuntimeError("O filtro de formação não foi confirmado.")

        return resultado

    raise RuntimeError("A janela do filtro de formação não abriu no prazo.")


def conferir_filtro_formacao(aba: dict, instituicao: str | None, *, nivel: str = "Mestrado") -> dict:
    """Confere, sem alterar a página, que o filtro está como o esperado.

    Usado logo antes de acionar a busca: um filtro perdido faria a pesquisa
    rodar sem restrição e abrir milhares de currículos.
    """

    filtro = filtro_formacao_do_nivel(nivel)

    if instituicao is not None and (not isinstance(instituicao, str) or not instituicao.strip()):
        raise ValueError("Informe a instituição do filtro ou None para sem filtro.")

    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }
        const unico = (raiz, seletor) => {
            const encontrados = raiz.querySelectorAll(seletor);
            if (encontrados.length !== 1) {
                throw new Error("Controle do filtro de formação indisponível.");
            }
            return encontrados[0];
        };
        const marca = unico(document, "#filtro2");
        const modal = unico(document, "#modal_formacao");
        return {
            marcado: marca.checked,
            estado: {
                nivel: unico(modal, "#nivelFormacao").value,
                pais: unico(modal, "#paisFormacao").value,
                regiao: unico(modal, "#regiaoFormacao").value,
                uf: unico(modal, "#ufFormacao").value,
                instituicao: unico(modal, "#nomeInstFormacao").value
            }
        };
    })()
    """

    resultado = executar_script_busca(aba, script)

    if instituicao is None:
        esperado = {"nivel": "0", "pais": "0", "regiao": "0", "uf": "0", "instituicao": ""}
        marcado = False
    else:
        esperado = {**filtro, "instituicao": " ".join(instituicao.split())}
        marcado = True

    if (
        not isinstance(resultado, dict)
        or resultado.get("marcado") is not marcado
        or resultado.get("estado") != esperado
    ):
        raise RuntimeError("O filtro de formação mudou antes da pesquisa.")

    return resultado


def acionar_busca(aba: dict, nome_esperado: str) -> dict:
    """Aciona uma pesquisa, sem escolher resultados ou resolver CAPTCHA."""

    if not isinstance(nome_esperado, str) or not nome_esperado.strip():
        raise ValueError("Informe o nome esperado para a pesquisa.")

    nome_esperado = " ".join(nome_esperado.split())
    nome_json = json.dumps(nome_esperado, ensure_ascii=True)
    operacao = uuid4().hex

    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }

        if (document.readyState !== "complete" || typeof buscar !== "function") {
            return {pagina_preparando: true};
        }
        const formulario = document.querySelector("#busca_simples");

        if (
            !formulario ||
            formulario.getClientRects().length === 0
        ) {
            throw new Error("A busca simples não está visível.");
        }

        const campo = formulario.querySelector("#textoBusca");
        const porNome = formulario.querySelector("#buscaNome");
        const porAssunto = formulario.querySelector("#buscaAssunto");
        const doutores = formulario.querySelector("#buscarDoutores");
        const demais = formulario.querySelector("#buscarDemais");

        if (
            !campo || !porNome || !porAssunto ||
            !doutores || !demais ||
            campo.disabled ||
            campo.value !== __NOME_JSON__ ||
            !porNome.checked ||
            porAssunto.checked ||
            !doutores.checked ||
            !demais.checked
        ) {
            throw new Error("O formulário mudou antes da pesquisa.");
        }

        const botoes = Array.from(
            document.querySelectorAll(
                'a.button[id="botaoBuscaFiltros"]'
            )
        ).filter(botao => {
            const estilo = getComputedStyle(botao);

            return (
                botao.getClientRects().length > 0 &&
                estilo.visibility === "visible" &&
                botao.getAttribute("aria-disabled") !== "true"
            );
        });

        if (botoes.length !== 1) {
            throw new Error("Não há um botão principal inequívoco.");
        }

        const botao = botoes[0];
        if (botao.textContent.replace(/\s+/g, " ").trim() !== "Buscar") {
            throw new Error("O botão principal não corresponde à busca.");
        }
        botao.scrollIntoView({behavior: "instant", block: "center", inline: "nearest"});
        const retangulo = botao.getBoundingClientRect();
        const x = retangulo.left + retangulo.width / 2;
        const y = retangulo.top + retangulo.height / 2;
        const atingido = document.elementFromPoint(x, y);
        if (!atingido || !(atingido === botao || botao.contains(atingido))) {
            return {botao_encoberto: true};
        }
        const anterior = window.__ppgdr_busca;
        if (__REPETICAO__ && (!anterior || anterior.operacao !== __OPERACAO__ || anterior.botao !== botao)) {
            return {estado_incerto: true};
        }
        if (anterior && anterior.operacao === __OPERACAO__ && anterior.recebido) {
            return {clique_ja_recebido: true};
        }
        if (!anterior || anterior.operacao !== __OPERACAO__) {
            const registro = {operacao: __OPERACAO__, recebido: false, botao};
            window.__ppgdr_busca = registro;
            botao.addEventListener('click', evento => {
                if (evento.isTrusted) registro.recebido = true;
            }, {capture: true});
        }
        return {pronto_para_clique: true, x, y, rastrear_clique: true};
    })()
    """.replace("__NOME_JSON__", nome_json).replace("__OPERACAO__", json.dumps(operacao))

    from coleta.estado_pagina import conferir_recebimento, EstadoColetaError
    limite = time.monotonic() + 30
    tentativas = 0
    aviso = False
    while time.monotonic() < limite:
        try:
            resultado = executar_script_busca(aba, script.replace("__REPETICAO__", "true" if tentativas else "false"), clique_nativo=True)
        except AcionamentoIncertoError:
            print("A resposta do clique em Buscar não foi confirmada. Aguardando os resultados, sem repetir o clique.")
            return {"acionamento_incerto": True}
        if isinstance(resultado, dict) and resultado.get("pagina_preparando") is True:
            if not aviso:
                print("Aguardando a página e a função Buscar ficarem prontas; nenhum clique enviado.")
                aviso = True
            time.sleep(0.25)
            continue
        if isinstance(resultado, dict) and (resultado.get("estado_incerto") or resultado.get("clique_ja_recebido")):
            return {"acionamento_incerto": True}
        if isinstance(resultado, dict) and resultado.get("botao_encoberto") is True:
            raise EstadoColetaError("O botão Buscar está encoberto; nenhum clique efetuado. Confira o Brave e eventual CAPTCHA.")
        if not isinstance(resultado, dict) or resultado.get("abertura_acionada") is not True:
            raise RuntimeError("O acionamento da busca não foi confirmado.")
        tentativas += 1
        if resultado.get("rastrear_clique") is True:
            try:
                recebido = conferir_recebimento(aba, operacao)
                if recebido is False:
                    time.sleep(0.15)
                    recebido = conferir_recebimento(aba, operacao)
            except Exception:
                recebido = None
            if recebido is False:
                if tentativas < 2:
                    print("O botão não recebeu o clique. Reposicionando e conferindo antes de uma única recuperação.")
                    continue
                raise EstadoColetaError("O botão Buscar não recebeu o clique após a recuperação. Lote interrompido para conferência.")
        print("Clique em Buscar enviado. Conferindo a página de resultados.")
        return {"acionado": True}
    raise EstadoColetaError("A página ou a função Buscar não ficou pronta no prazo. Nenhuma pesquisa foi repetida às cegas.")


def ler_resultados_busca(aba: dict) -> dict:
    """
    Lê uma fotografia dos resultados da aba informada.

    Não pesquisa novamente, não abre resultados e não grava arquivos.
    """

    url = urlsplit(aba.get("url", ""))

    if (
        aba.get("type") != "page"
        or url.scheme not in ("http", "https")
        or url.hostname != "buscatextual.cnpq.br"
        or url.path == "/buscatextual/visualizacv.do"
    ):
        raise ValueError("A aba informada não é uma candidata de busca.")

    html = ler_html_aba(aba)
    soup = BeautifulSoup(html, "lxml")

    if soup.select_one(".resultado > ol") is None:
        raise RuntimeError(
            "A lista de resultados ainda não foi reconhecida. "
            "Confira a página e resolva o CAPTCHA manualmente, "
            "se houver."
        )

    return {
        "aba": aba.copy(),
        "html": html,
        "resultados": extrair_resultados_busca(html),
    }

def localizar_resultados_busca() -> dict:
    """Localiza uma única página de resultados nas abas atuais."""

    with build_opener(ProxyHandler({})).open(
        ENDPOINT + "/json/list",
        timeout=5,
    ) as resposta:
        abas = json.load(resposta)

    if not isinstance(abas, list):
        raise ValueError("Resposta inválida do navegador.")

    encontradas = []

    for aba in abas:
        if not isinstance(aba, dict):
            continue

        url = urlsplit(aba.get("url", ""))

        if (
            aba.get("type") != "page"
            or url.scheme not in ("http", "https")
            or url.hostname != "buscatextual.cnpq.br"
            or url.path == "/buscatextual/visualizacv.do"
        ):
            continue

        try:
            leitura = ler_resultados_busca(aba)
        except RuntimeError:
            # A página pode ser o formulário ou não estar pronta.
            continue

        encontradas.append(leitura)

    if not encontradas:
        raise ResultadosIndisponiveisError(
            "Nenhuma lista de resultados foi reconhecida. "
            "Confira o carregamento da página e o CAPTCHA."
        )

    if len(encontradas) > 1:
        raise RuntimeError(
            "Há mais de uma página de resultados. "
            "Mantenha apenas a página da pesquisa desejada."
        )

    return encontradas[0]

class ResultadosMudaramError(RuntimeError):
    """A página diferia da leitura confirmada; nenhum resultado foi acionado."""


def abrir_detalhes_candidato(
    leitura: dict,
    escolhido: dict,
) -> dict:
    """Aciona os detalhes somente se os resultados não mudaram."""

    resultados = leitura.get("resultados")

    if (
        not isinstance(resultados, list)
        or not isinstance(escolhido, dict)
        or escolhido not in resultados
    ):
        raise ValueError("O candidato não pertence à leitura confirmada.")

    campos = ("nome", "descricao", "acao_detalhe")

    esperados = [
        {campo: candidato[campo] for campo in campos}
        for candidato in resultados
    ]

    selecionado = {
        campo: escolhido[campo]
        for campo in campos
    }

    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }

        const normalizar = texto =>
            texto.replace(/\s+/g, " ").trim();

        const extrairTexto = elemento => {
            const leitor = document.createTreeWalker(
                elemento,
                NodeFilter.SHOW_TEXT
            );

            const partes = [];

            while (leitor.nextNode()) {
                const texto = leitor.currentNode.nodeValue.trim();

                if (texto) {
                    partes.push(texto);
                }
            }

            return normalizar(partes.join(" "));
        };

        const encontrados = [];

        for (const item of document.querySelectorAll(
            ".resultado > ol > li"
        )) {
            const link = item.querySelector(
                'a[href^="javascript:abreDetalhe("]'
            );

            if (!link) {
                continue;
            }

            const nome = extrairTexto(link);

            if (!nome) {
                continue;
            }

            const copia = item.cloneNode(true);

            copia.querySelectorAll("script, style").forEach(
                elemento => elemento.remove()
            );

            copia.querySelector(
                'a[href^="javascript:abreDetalhe("]'
            ).remove();

            encontrados.push({
                link,
                copia,
                dados: {
                    nome,
                    descricao: extrairTexto(copia),
                    acao_detalhe: link.getAttribute("href")
                }
            });
        }

        const esperados = __ESPERADOS__;
        const selecionado = __SELECIONADO__;

        // Estrutura do item (apenas tags e tamanhos): mostra onde está o texto
        // que a leitura anterior não viu, sem expor o conteúdo.
        const estruturaDoItem = copia => {
            const filhos = Array.from(copia.children).slice(0, 10)
                .map(elemento => elemento.tagName).join(">");
            const leitor = document.createTreeWalker(copia, NodeFilter.SHOW_TEXT);
            const textos = [];
            while (leitor.nextNode() && textos.length < 8) {
                const texto = leitor.currentNode.nodeValue.trim();
                if (texto) {
                    textos.push(leitor.currentNode.parentNode.tagName + ":" + texto.length);
                }
            }
            return " {filhos " + filhos + "; textos " + textos.join(",") + "}";
        };

        // Só localiza a divergência (item, campo, código do caractere e estrutura);
        // não devolve o texto da pessoa.
        const detalharDivergencia = (atuais, lidos, copiasAtuais) => {
            if (atuais.length !== lidos.length) {
                return " [itens: " + atuais.length + " agora, " +
                    lidos.length + " na leitura]";
            }
            for (let i = 0; i < atuais.length; i++) {
                for (const campo of ["nome", "descricao", "acao_detalhe"]) {
                    const a = String(atuais[i][campo]);
                    const b = String(lidos[i][campo]);
                    if (a === b) continue;
                    let j = 0;
                    while (j < a.length && j < b.length && a[j] === b[j]) j++;
                    const cp = (t, k) => k < t.length
                        ? "U+" + t.charCodeAt(k).toString(16).toUpperCase().padStart(4, "0")
                        : "fim";
                    return " [item " + (i + 1) + ", campo " + campo + ", posição " + j +
                        ": agora " + cp(a, j) + ", leitura " + cp(b, j) + "]" +
                        estruturaDoItem(copiasAtuais[i]);
                }
            }
            return " [conteúdo igual; ordem dos campos diferente]";
        };

        if (
            JSON.stringify(encontrados.map(item => item.dados)) !==
            JSON.stringify(esperados)
        ) {
            throw new Error(
                "Os resultados mudaram. Leia e confirme novamente." +
                detalharDivergencia(encontrados.map(item => item.dados), esperados,
                    encontrados.map(item => item.copia))
            );
        }

        const correspondentes = encontrados.filter(
            item =>
                JSON.stringify(item.dados) ===
                JSON.stringify(selecionado)
        );

        if (correspondentes.length !== 1) {
            throw new Error("O candidato não é inequívoco.");
        }

        const link = correspondentes[0].link;

        if (
            link.getClientRects().length === 0 ||
            getComputedStyle(link).visibility !== "visible"
        ) {
            throw new Error("O resultado escolhido não está visível.");
        }

        link.click();

        return {detalhes_acionados: true};
    })()
    """

    script = script.replace(
        "__ESPERADOS__",
        json.dumps(esperados, ensure_ascii=True),
    ).replace(
        "__SELECIONADO__",
        json.dumps(selecionado, ensure_ascii=True),
    )

    try:
        resultado = executar_script_busca(leitura["aba"], script)
    except RuntimeError as erro:
        # Nada foi clicado: a página diferia da leitura. Quem chama pode reler.
        if "Os resultados mudaram" in str(erro):
            raise ResultadosMudaramError(str(erro)) from erro
        raise

    if (
        not isinstance(resultado, dict)
        or resultado.get("detalhes_acionados") is not True
    ):
        raise RuntimeError(
            "O acionamento dos detalhes não foi confirmado."
        )

    return resultado

def conferir_detalhes_candidato(        
    leitura: dict,
    escolhido: dict,
) -> dict:
    """Confere a associação do painel sem abrir o currículo."""

    resultados = leitura.get("resultados")

    if (
        not isinstance(resultados, list)
        or not isinstance(escolhido, dict)
        or escolhido not in resultados
    ):
        raise ValueError("O candidato não pertence à leitura confirmada.")

    acao = escolhido.get("acao_detalhe")

    if not isinstance(acao, str):
        raise ValueError("O candidato não contém uma ação válida.")

    identificacao = re.match(
        r"""^javascript:abreDetalhe\(\s*(['"])([A-Za-z0-9_-]+)\1\s*(?:,|\))""",
        acao,
    )

    if identificacao is None:
        raise ValueError("Não foi possível identificar o candidato.")

    identificador_esperado = identificacao.group(2)

    atual = ler_resultados_busca(leitura["aba"])

    if atual["resultados"] != resultados:
        raise RuntimeError(
            "Os resultados mudaram. Leia e confirme novamente."
        )

    detalhes = extrair_detalhes_busca(atual["html"])

    if detalhes is None:
        raise PainelNaoCarregadoError(
            "O painel de detalhes ainda não foi reconhecido."
        )

    if detalhes["identificador_previa"] != identificador_esperado:
        raise RuntimeError(
            "O painel aberto não corresponde ao candidato confirmado."
        )

    return {
        "aba": atual["aba"].copy(),
        "html": atual["html"],
        "candidato": escolhido.copy(),
        "detalhes": detalhes,
    }

def aguardar_detalhes_candidato(leitura: dict, escolhido: dict, *, timeout=60) -> dict:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")
    print("Aguardando o painel do candidato confirmado...")
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        try:
            conferencia = conferir_detalhes_candidato(leitura, escolhido)
        except PainelNaoCarregadoError:
            time.sleep(0.3)
            continue
        print("Painel do candidato carregado e identidade conferida.")
        return conferencia
    raise RuntimeError("O painel não ficou pronto no prazo. Confira o Brave; o clique não foi repetido.")


def _operar_abertura_curriculo(conferencia: dict, *, timeout=60, somente_conferir=False, ler_resumo=False) -> dict:
    """Reutiliza a conferência da prévia; só clica quando solicitado."""

    candidato = conferencia["candidato"]
    detalhes = conferencia["detalhes"]
    if isinstance(timeout, bool) or not isinstance(timeout,(int,float)) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")

    identificacao = re.match(
        r"""^javascript:abreDetalhe\(\s*(['"])([A-Za-z0-9_-]+)\1\s*(?:,|\))""",
        candidato["acao_detalhe"],
    )

    if (
        identificacao is None
        or identificacao.group(2) != detalhes["identificador_previa"]
    ):
        raise ValueError("A prévia não corresponde ao candidato.")

    identificador_json = json.dumps(
        detalhes["identificador_previa"],
        ensure_ascii=True,
    )

    script = r"""
    (() => {
        if (location.hostname !== "buscatextual.cnpq.br") {
            throw new Error("A aba mudou de endereço.");
        }

        const botoes = Array.from(
            document.querySelectorAll(
                '.moldal a[id="idbtnabrircurriculo"]'
            )
        ).filter(botao =>
            botao.getClientRects().length > 0 &&
            getComputedStyle(botao).visibility === "visible"
        );

        if (botoes.length !== 1) {
            throw new Error("O botão de abertura não é inequívoco.");
        }

        const botao = botoes[0];
        const painel = botao.closest(".moldal");

        const previas = painel.querySelectorAll(
            "iframe.iframe-modal[src]"
        );

        if (previas.length !== 1) {
            throw new Error("A prévia não é inequívoca.");
        }

        const endereco = new URL(
            previas[0].getAttribute("src"),
            location.href
        );

        if (
            !["http:", "https:"].includes(endereco.protocol) ||
            endereco.hostname !== "buscatextual.cnpq.br" ||
            endereco.pathname !== "/buscatextual/preview.do" ||
            endereco.searchParams.getAll("id").length !== 1 ||
            endereco.searchParams.get("id") !== __IDENTIFICADOR__ ||
            endereco.searchParams.getAll("metodo").length !== 1 ||
            endereco.searchParams.get("metodo") !== "apresentar"
        ) {
            throw new Error("O painel mudou desde a conferência.");
        }

        if (
            botao.getAttribute("href") !==
                "javascript:chamarFuncaoAbreCV()" ||
            botao.getAttribute("aria-disabled") === "true"
        ) {
            throw new Error("O botão de abertura não está disponível.");
        }

        // O iframe pode existir no DOM antes de seu documento e scripts.
        // Só consulta prontidão; não lê tokens nem aciona controles de CAPTCHA.
        let documentoPrevia;
        try {
            documentoPrevia = previas[0].contentDocument;
        } catch (_) {
            return {previa_nao_verificavel: true};
        }
        if (!documentoPrevia || documentoPrevia.readyState !== "complete" ||
            documentoPrevia.URL === "about:blank") {
            return {previa_carregando: true};
        }
        const urlCarregada = new URL(documentoPrevia.URL);
        if (urlCarregada.hostname !== endereco.hostname ||
            urlCarregada.pathname !== endereco.pathname ||
            urlCarregada.searchParams.get("id") !== endereco.searchParams.get("id") ||
            urlCarregada.searchParams.get("metodo") !== "apresentar") {
            return {previa_carregando: true};
        }
        if (typeof chamarFuncaoAbreCV !== "function" ||
            typeof previas[0].contentWindow.abreCV !== "function") {
            return {previa_carregando: true};
        }
        if (__SOMENTE_CONFERIR__) {
            if (__LER_RESUMO__) {
                const texto = documentoPrevia.body ? documentoPrevia.body.innerText : '';
                if (!texto || !texto.trim()) return {previa_carregando: true};
                return {previa_pronta: true, texto_previa: texto.replace(/\s+/g, ' ').trim()};
            }
            return {previa_pronta: true};
        }
        botao.scrollIntoView({block: 'center', inline: 'nearest'});
        const retangulo = botao.getBoundingClientRect();
        const x = retangulo.left + retangulo.width / 2;
        const y = retangulo.top + retangulo.height / 2;
        const atingido = document.elementFromPoint(x, y);
        if (!atingido || !(atingido === botao || botao.contains(atingido))) {
            return {botao_encoberto: true};
        }
        return {pronto_para_clique: true, x, y};
    })()
    """.replace("__IDENTIFICADOR__", identificador_json).replace(
        "__SOMENTE_CONFERIR__", "true" if somente_conferir else "false"
    ).replace("__LER_RESUMO__", "true" if ler_resumo else "false")

    print("Conferindo o carregamento da prévia antes de solicitar a abertura...")
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        try:
            if somente_conferir:
                resultado = executar_script_busca(conferencia["aba"], script)
            else:
                resultado = executar_script_busca(conferencia["aba"], script, clique_nativo=True)
        except AcionamentoIncertoError:
            print("A resposta do clique não foi confirmada. Aguardando a aba, sem repetir o clique.")
            return {"abertura_incerta": True}
        if isinstance(resultado, dict) and resultado.get("botao_encoberto") is True:
            raise RuntimeError("O botão Abrir Currículo está encoberto; nenhum clique efetuado.")
        if isinstance(resultado, dict) and resultado.get("previa_carregando") is True:
            # Nenhum clique ocorreu nesta tentativa. Pode conferir novamente.
            time.sleep(0.3)
            continue
        if isinstance(resultado, dict) and resultado.get("previa_nao_verificavel") is True:
            raise RuntimeError("Não foi possível conferir a prévia. Confira o painel no Brave.")
        chave = "previa_pronta" if somente_conferir else "abertura_acionada"
        if not isinstance(resultado, dict) or resultado.get(chave) is not True:
            raise RuntimeError("O acionamento da abertura não foi confirmado.")
        if somente_conferir:
            print("Resumo inicial pronto para conferência.")
        else:
            print("Clique em Abrir Currículo solicitado. Aguardando confirmar a nova aba.")
        return resultado  # Nunca repete o clique após acionamento ou exceção.
    raise RuntimeError("A prévia não ficou pronta no prazo; nenhum clique de abertura foi efetuado.")


def aguardar_previa_candidato(conferencia: dict, *, timeout=60) -> dict:
    return _operar_abertura_curriculo(conferencia, timeout=timeout, somente_conferir=True)


def ler_resumo_previa(conferencia: dict, *, timeout=60) -> str:
    """Lê só o texto visível da prévia cuja identidade já foi conferida."""
    resultado = _operar_abertura_curriculo(conferencia, timeout=timeout,
                                         somente_conferir=True, ler_resumo=True)
    texto = resultado.get("texto_previa")
    if not isinstance(texto, str) or not texto.strip():
        raise RuntimeError("O texto do pré-resumo não ficou disponível para conferência.")
    return texto


def acionar_abertura_curriculo(conferencia: dict, *, timeout=60) -> dict:
    return _operar_abertura_curriculo(conferencia, timeout=timeout)
