# Coleta de currículos Lattes

Scraper em Python para coletar informações de currículos já carregados no Brave. O CAPTCHA é resolvido manualmente. A extração gera um pacote de validação; cadastros e CSVs analíticos só são gravados após revisão aprovada, verificações locais e confirmação explícita no terminal.

## Preparação

Execute na pasta do repositório. Na primeira utilização:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Nas próximas sessões, ative o ambiente e carregue os atalhos:

```powershell
.\.venv\Scripts\Activate.ps1
Import-Module .\scripts\Lattes.psm1 -Force -DisableNameChecking
```

Os atalhos são carregados por sessão. Não exigem alteração do perfil pessoal do PowerShell. O módulo utiliza o Python da `.venv` do projeto quando disponível e executa os comandos na raiz do repositório.

| Comando | Função |
|---|---|
| `coletar-egressos` | Extrair as abas abertas e gerar um pacote pendente |
| `coletar-lote` | Escolher nivel, ano e quantidade e iniciar a busca assistida |
| `analisar-lote` | Escolher um pacote e mostrar o caminho para revisao manual no ChatGPT |
| `listar-lotes` | Listar os pacotes originais disponíveis, com seus caminhos |
| `revisar-lote` | Registrar o parecer de uma revisão já realizada e confirmar o salvamento |
| `testar-scraper` | Executar a suíte completa |
| `auditar-lote -Pacote <caminho>` | Conferir integridade, campos, contagens e correspondência com o HTML |
| `reprocessar-lote -Pacote <caminho>` | Gerar novo pacote pendente a partir do HTML preservado |

## 1. Abrir os currículos

Inicie o Brave com a porta de depuração habilitada. Exemplo no Windows:

```powershell
& "C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe" `
    --remote-debugging-port=9222 `
    --user-data-dir="$env:LOCALAPPDATA\BraveLattesColeta"
```

Ajuste o caminho do executável se necessário. Use a janela desse perfil, abra os currículos e resolva os CAPTCHAs manualmente. Confira se cada currículo está efetivamente carregado.

No modo de abas abertas, o programa apenas lê os currículos carregados. No modo assistido por fila, pesquisa nomes, solicita a escolha do candidato e abre o currículo confirmado. O CAPTCHA permanece manual.

### Coleta assistida por ano ou quantidade

Com os atalhos carregados, execute:

```powershell
coletar-lote
```

Escolha Mestrado ou Doutorado, o ano (Enter para todos) e a quantidade máxima (Enter para todos do filtro). As filas devem existir em `dados/restritos/fila_candidatos_mestrado.json` e `dados/restritos/fila_candidatos_doutorado.json`.

Deixe uma única página de busca do Lattes aberta no Brave iniciado com depuração. O retorno por **Nova consulta** é automático. Siga as pausas do terminal, confirme o candidato e resolva qualquer CAPTCHA manualmente. Quando não houver extração, **P** pula a pessoa e **E** encerra o lote. A fila não é atualizada nesta etapa. Observe também a instrução do terminal para fechar a aba de currículo da sequência anterior, evitando sua reutilização pelo navegador.

O resultado é um pacote pendente. Se algum nome for pulado ou o lote for interrompido, o pacote é marcado como parcial e registra os nomes extraídos e não concluídos. Sem extrações, nenhum pacote é gerado. Cadastros e CSVs não são gravados por esse comando.

Para escolher o pacote e abrir sua pasta:

```powershell
analisar-lote -AbrirPasta
```

O comando lista os pacotes originais por data e solicita um número; não seleciona o mais recente automaticamente. Anexe o arquivo escolhido ao ChatGPT. Esse atalho apenas facilita localizar o arquivo: a análise continua manual e o salvamento mantém a aprovação vinculada ao hash e a confirmação S/N de `revisar-lote`. Não é um comando de análise estatística ou de dashboard.

Sem os atalhos, a coleta assistida também pode ser iniciada com `python -m coleta.coleta_lote_assistida`.

## 2. Extrair e gerar o pacote

```powershell
coletar-egressos
```

Sem os atalhos:

```powershell
python -m coleta.coletar_egressos
```

O comando lê as abas Lattes, executa as validações locais e gera `dados/validacao/lote_<identificador>.json`. O terminal apresenta a quantidade de currículos e o caminho do pacote.

O pacote contém dados extraídos, contagens, o HTML utilizado na mesma leitura, erros locais, hash SHA-256 e parecer inicialmente `pendente`. Ele é gerado também quando há erros locais, para permitir sua conferência. Lotes vazios são rejeitados.

Nesta etapa, nenhum identificador de pesquisa é cadastrado e nenhum CSV analítico é gravado. Confira os avisos: falhas em abas podem produzir um pacote com apenas parte dos currículos pretendidos.

Para localizar os pacotes disponíveis:

```powershell
listar-lotes
```

A listagem mostra arquivos originais existentes, não necessariamente lotes ainda sem revisão ou sem salvamento.

## 3. Revisar no ChatGPT

Anexe o JSON escolhido e solicite a revisão seguindo o campo `instrucao_revisao`. A revisão deve comparar dados e HTML, respeitar as categorias previstas pelo scraper e concluir com **APROVADO** ou **REVISAR**, identificando o hash do conteúdo revisado.

O envio ao ChatGPT é manual. O pacote contém dados pessoais e HTML real; compartilhe-o somente no contexto autorizado da pesquisa.

As validações locais verificam estrutura externa, campos internos e tipos, categorias de produção, datas, ordem dos períodos, identidade, currículos duplicados, reextração do HTML e cobertura das sete dimensões. Antes de registrar uma aprovação, o programa refaz a validação e confere contagens, referências e origem na fila, inclusive em pacotes antigos. Ausência de registros ou de um campo não declarado no HTML não é, por si só, um erro. A concordância com o extrator não comprova sozinha a correção semântica; a revisão do HTML continua necessária.

Se houver divergência, corrija o código, execute os testes e gere um novo pacote. Não edite o conteúdo do JSON aprovado: a aprovação é vinculada ao hash daquele conteúdo.

Para conferir sem alterar o pacote ou os dados:

```powershell
auditar-lote -Pacote "dados/validacao/lote_<identificador>.json"
```

Para corrigir a extração usando o HTML que já foi coletado, sem repetir as buscas:

```powershell
reprocessar-lote -Pacote "dados/validacao/lote_<identificador>.json"
```

O comando informa o caminho de um novo pacote pendente, com novo hash. O original, os CSVs, o cadastro e as filas permanecem preservados. Envie o novo pacote para revisão. Sem os atalhos, use `python -m coleta.auditar_pacote <pacote>` e `python -m coleta.reprocessar_pacote <pacote>`. Reimporte o módulo PowerShell após atualizar o programa para carregar os novos atalhos.

## 4. Registrar o parecer e decidir sobre o salvamento

Use o caminho do pacote original e o hash informado na revisão. Substitua os exemplos abaixo pelos valores reais:

```powershell
revisar-lote -Pacote "dados/validacao/lote_<identificador>.json" -HashRevisado "<hash SHA-256 da revisao>"
```

Sem os atalhos:

```powershell
python -m coleta.revisar_lote "dados/validacao/lote_<identificador>.json" --hash-revisado "<hash SHA-256 da revisao>"
```

O comando não realiza a revisão por IA. Ele registra o parecer que o utilizador informa após a conferência manual e cria um arquivo `lote_<identificador>_revisao_<identificador>.json`, preservando o original.

- **Aprovado:** exige hash correspondente e ausência de erros locais; então apresenta a confirmação de salvamento.
- **Revisar:** registra o parecer e encerra sem persistir o lote. Os arquivos ficam disponíveis para conferência.

Após aprovação válida:

```text
Deseja salvar esta coleta? [S/N]:
```

- **S:** associa os currículos aos identificadores `EGR_XXXX` e grava os CSVs.
- **N:** cancela o salvamento e pergunta se o pacote deve ser mantido.

```text
Manter o pacote para retomar depois? [S/N]:
```

- **S:** mantém o pacote e as revisões. Para retomar, execute novamente `revisar-lote` com o pacote original e seu hash; o fluxo solicitará novamente o registro do parecer.
- **N:** remove o pacote original e todas as revisões correspondentes na mesma pasta, preservando outros lotes, cadastros e CSVs existentes.

Qualquer resposta diferente de `S` na confirmação de salvamento cancela a gravação. Na pergunta de retenção, somente `N` explícito exclui os arquivos.

Os pacotes e revisões permanecem após um salvamento bem-sucedido. Os arquivos são serializados antes da substituição e cada substituição é atômica. Uma falha tratável ou Ctrl+C durante o salvamento tenta restaurar os CSVs, cadastro e filas já modificados naquele lote. Um bloqueio impede dois salvamentos simultâneos pelo comando de revisão. Se a restauração falhar, o programa identifica os arquivos que exigem conferência. Encerramento forçado ou queda de energia entre arquivos ainda pode deixar gravação parcial: confira os arquivos e use a reconciliação da fila quando aplicável antes de repetir.

## Dados coletados e persistência

O scraper coleta formação acadêmica, incluindo pós-doutorado; vínculos e atividades profissionais; última atualização; artigos publicados, livros e capítulos; indicadores de citações; orientações; prêmios e títulos; e resumo do currículo.

Os CSVs analíticos usam `id_pesquisa` no formato `EGR_XXXX`. A associação com o ID Lattes fica na camada restrita. Pacotes de validação também contêm o ID Lattes e o HTML; textos livres podem permitir identificação mesmo sem uma coluna de ID Lattes.

As recoletas substituem os registros das dimensões comuns por egresso. Citações preservam observações históricas sem repetir snapshots equivalentes. Listas vazias podem remover registros anteriores daquela dimensão ao salvar uma recoleta.

A pasta `dados/` é ignorada pelo Git. Não versione HTMLs reais, pacotes, revisões, cadastros ou CSVs da pesquisa. Antes de cada checkpoint:

```powershell
git ls-files dados
git status --short
git diff --check
```

`git ls-files dados` deve ficar sem saída. O `.gitignore` não remove arquivos que já estejam rastreados.

Os CSVs usam vírgula e codificação UTF-8 com BOM. Para visualizar no Excel, importe por **Dados → De Texto/CSV**, selecionando vírgula e UTF-8. Não substitua separadores manualmente.

## Conexão com o navegador

A coleta consulta `http://127.0.0.1:9222/json/list` e lê o DOM por WebSockets CDP individuais, usando `DOM.getDocument` e `DOM.getOuterHTML`.

O fluxo não usa `connect_over_cdp`: a inicialização conjunta de abas podia ficar bloqueada por páginas que não respondiam. Cada aba tem limite total de 10 segundos para conexão e leitura. Uma falha não interrompe o processamento das demais; os avisos identificam o número da aba candidata, sem expor URLs ou IDs pessoais.

Currículos duplicados são eliminados pelo ID Lattes dentro da extração do lote. Isso não equivale a um controle de lotes já persistidos.

A dependência `websocket-client` está declarada em `requirements.txt`.

## Testes e checkpoints

```powershell
testar-scraper
```

Ou:

```powershell
python -m unittest discover -s testes -p "teste_*.py"
```

Os testes usam dados fictícios e diretórios temporários para verificar parsers, normalização, conexão, pseudonimização, persistência, geração de pacotes, hashes, registro de pareceres, bloqueios de salvamento e descarte. Nenhum currículo real deve ser incluído como fixture.

Após concluir uma funcionalidade, executar a suíte e revisar as alterações, faça commit e push antes de iniciar a próxima.


## Abertura automática do currículo

Após a confirmação do resumo no terminal, o programa confere a prévia e a função
interna de abertura, verifica se o botão está visível e desobstruído e envia um
clique de mouse pelo navegador. Em seguida, observa a nova aba e confere a identidade
antes de extrair. Uma resposta perdida do clique não provoca outro clique automático.
CAPTCHA, mudança de candidato e abertura ambígua interrompem a confirmação da coleta.
A correção de 29/10/2026 foi exercitada no Brave com abertura, identificação,
extração, validação e fechamento somente da nova aba, sem salvar dados.


## População da pesquisa e seleção automática

Somente são incluídos currículos com **mestrado concluído em Desenvolvimento
Regional na FURB**, declarado na formação acadêmica. Doutorado, vínculo com a
FURB ou menção no resumo não substituem esse requisito. Um doutor pode ser
incluído se também tiver o mestrado exigido. As demais dimensões de seu currículo
continuam sendo coletadas normalmente.

Na busca por pessoa da fila, um nome exato único na busca completa é aberto
para verificação automática. Nesse caso não é pedida confirmação do resumo.
A descrição da lista pode mostrar apenas o doutorado; isso não exclui a pessoa
nem comprova seu mestrado. Homônimos, nomes divergentes ou busca incompleta
mantêm a escolha manual. O critério de inclusão é aplicado também à escolha manual,
à leitura de abas abertas e antes da aprovação/salvamento dos pacotes.

O cruzamento de nível e ano com a fila continua sendo uma conferência adicional,
usando o ano de obtenção quando declarado. Uma divergência nesse cruzamento
interrompe a operação para conferência. O critério de mestrado também vale se a
fila selecionada for a de doutorado.

Quando a identidade está confirmada mas o mestrado não é comprovado, o programa
fecha apenas a nova aba e continua o lote sem incluir esse currículo. A pessoa
fica como `formacao_nao_confirmada` no contexto do lote; a fila não é marcada como
coletada ou não localizada. Falha no fechamento impede avançar com estado incerto.
Aprovação por hash e confirmação de salvamento permanecem obrigatórias.
