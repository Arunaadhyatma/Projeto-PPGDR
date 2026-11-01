# Coleta de currículos Lattes

Scraper em Python para coletar informações de currículos já carregados no Brave. O CAPTCHA é resolvido manualmente. A extração gera um pacote de validação; cadastros e CSVs analíticos só são gravados após revisão aprovada, verificações locais e confirmação explícita no terminal.

## Preparação

Os lotes de um único ano de egresso são organizados em `dados/validacao/ANO`,
com as respectivas revisões na mesma pasta. A organização usa a classificação
da fila, sem inferir o ano pelo período ou pela obtenção do Lattes. Novos lotes
com um único ano usam essa estrutura automaticamente. Lotes sem ano de origem
ou com vários anos permanecem íntegros na pasta principal. Os comandos
`analisar-lote`, `listar-lotes` e a recuperação de rascunhos procuram também nas
subpastas; a revisão e o reprocessamento usam o endereço atual do arquivo.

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

### Fluxo do dia a dia

1. `coletar-lote -Nivel Mestrado -Anos 2015`: coleta um lote por ano, sem perguntas (o CAPTCHA continua
   manual). Sem parâmetros, abre o menu interativo.
2. `triar-lotes`: lista os pacotes pendentes e indica quais pedem atenção.
3. Conferência do pacote (dados × HTML) por quem valida, que devolve o veredito e o hash.
4. `revisar-lote <pacote> <hash>`: registra o parecer e pede a confirmação de salvamento.
5. `testar-scraper`: sempre que o código for alterado.

Quando o extrator muda, `reprocessar-lote` refaz um pacote a partir do HTML preservado.

### Todos os atalhos

| Comando | Função | Uso |
|---|---|---|
| `coletar-lote` | Escolher nivel, ano e quantidade e iniciar a busca assistida (ou, com `-Nivel -Anos`, coletar sem perguntas) | dia a dia |
| `triar-lotes [-Pasta <caminho>]` | Classificar todos os pacotes pendentes (REVISAR, ATENÇÃO, SEM PENDÊNCIAS LOCAIS ou SUBSTITUÍDO), sem aprovar nada | dia a dia |
| `revisar-lote` | Registrar o parecer de uma revisão já realizada e confirmar o salvamento | dia a dia |
| `testar-scraper` | Executar a suíte completa | dia a dia |
| `reprocessar-lote -Pacote <caminho>` | Gerar novo pacote pendente a partir do HTML preservado | quando o extrator muda |
| `auditar-lote -Pacote <caminho>` | Conferir integridade, campos, contagens e correspondência com o HTML (a triagem já o usa) | ocasional |
| `listar-lotes` | Listar os pacotes originais disponíveis, com seus caminhos | ocasional (a `triar-lotes` mostra os pendentes) |
| `analisar-lote` | Escolher um pacote e mostrar o caminho para revisão manual no ChatGPT | antigo |
| `coletar-egressos` | Extrair as abas abertas e gerar um pacote pendente | antigo: primeiro comando do scraper, substituído na prática pelo `coletar-lote` |

### Comandos sem atalho

Executados com `python -m` na pasta do repositório.

- `python -m coleta.retomar_lote "<pacote>"`: continua um pacote parcial já reprocessado, sem refazer
  as extrações concluídas.
- `python -m coleta.registrar_nao_localizados --nivel Mestrado --ids MES_0000 --observacao "texto"`:
  registra candidatos como **currículo não localizado** após busca manual, com a data e a observação.
  Eles saem dos próximos lotes de pendentes e não são marcados como coletados. Pede confirmação S/N e
  não altera nenhum CSV. Quem foi pulado por busca sem resultados continua pendente e reaparece nos
  lotes até ser registrado assim.
- `python -m coleta.reconciliar_fila "<pacote>" [--aplicar]`: ferramenta de conserto. Se um salvamento
  foi interrompido depois de gravar os CSVs e antes de atualizar a fila, confere se o pacote aprovado
  corresponde aos CSVs. Sem `--aplicar`, só confere e não altera nada; com `--aplicar` e confirmação,
  atualiza somente a fila. Não é necessária em operação normal.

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

Deixe uma única página de busca do Lattes aberta no Brave iniciado com depuração. O retorno por **Nova consulta** é automático. Na coleta da fila, descrições, pré-resumos e currículos são conferidos sem pedir confirmação de identidade ao operador. Resolva eventual CAPTCHA manualmente. Uma única formação compatível permite a associação; nenhum ou vários compatíveis ficam pendentes, com evidências, e o lote segue. A fila só é atualizada após aprovação e salvamento. O programa fecha apenas as abas que abriu e cuja extração preservou; fechamento incerto interrompe a sequência.

O resultado é um pacote pendente. Se algum nome for pulado ou o lote for interrompido, o pacote é marcado como parcial e registra os nomes extraídos e não concluídos. Sem extrações, nenhum pacote é gerado. Cadastros e CSVs não são gravados por esse comando.

Para escolher o pacote e abrir sua pasta:

```powershell
analisar-lote -AbrirPasta
```

O comando lista os pacotes originais por data e solicita um número; não seleciona o mais recente automaticamente. Anexe o arquivo escolhido ao ChatGPT. Esse atalho apenas facilita localizar o arquivo: a análise continua manual e o salvamento mantém a aprovação vinculada ao hash e a confirmação S/N de `revisar-lote`. Não é um comando de análise estatística ou de dashboard.

Sem os atalhos, a coleta assistida também pode ser iniciada com `python -m coleta.coleta_lote_assistida`.

### Coleta sem perguntas e em sequência de anos

Com `-Nivel`, o comando não faz nenhuma pergunta e coleta um lote por ano, na ordem informada:

```powershell
coletar-lote -Nivel Mestrado -Anos 2015,2016 -Quantidade 5
coletar-lote -Nivel Mestrado -Anos 2015 -Simular
```

Sem `-Anos`, é feito um único lote com todos os anos pendentes do nível. `-Quantidade` vale por lote
(por ano). `-Simular` apenas lista o que seria coletado: nenhuma busca é iniciada. Sem parâmetros, o
menu interativo funciona como antes. Sem os atalhos:
`python -m coleta.coleta_lote_assistida --nivel mestrado --anos 2015 2016 --quantidade 5 [--simular]`.

Regras do modo sem perguntas:

- O CAPTCHA continua manual: o programa espera pela resolução. As esperas e os prazos existentes não mudam.
- A sequência segue para o ano seguinte quando o lote termina normalmente, inclusive com pessoas
  puladas (sem resultados) ou seleções pendentes, que são casos controlados e ficam registrados.
- A sequência **para** na primeira interrupção: erro, estado incerto do navegador, fechamento de aba
  não confirmado ou Ctrl+C. O pacote parcial é gerado e o motivo é informado.
- Onde o menu perguntaria P/E (pessoa sem currículo extraído por causa não reconhecida), o modo sem
  perguntas **encerra o lote** em vez de pular: decisão de 01/11/2026 para não descartar ninguém sem
  um operador. O motivo registrado é `busca_sem_extracao`; as extrações já feitas ficam no pacote.
- Todas as etapas são selecionadas antes da primeira busca: opção inválida não deixa a sequência
  pela metade.
- A fila só é atualizada após aprovação e salvamento. Repetir um ano antes de salvar refaz as buscas
  daquela seleção (o rascunho pendente é reutilizado e as extrações novas o substituem).
- Cada ano gera seus próprios pacotes pendentes de revisão; nada é salvo nem aprovado automaticamente.

### Aviso de CAPTCHA durante a espera da busca

Durante o fluxo de busca do Lattes pode ocorrer um desafio Google reCAPTCHA. O sistema detecta frames
`recaptcha/api2` e `recaptcha/enterprise`, mas não tenta resolvê-los ou contorná-los: a resolução
permanece manual. A ausência do detector não deve ser interpretada como garantia de que o serviço está
disponível. O aviso vale para a espera dos resultados da busca (`coleta/espera_resultados.py`):

- Quando o desafio fica visível, o programa toca um aviso sonoro e escreve uma linha destacada no
  terminal. O aviso se repete a cada 60 segundos enquanto o desafio continuar visível.
- Enquanto o desafio está visível, o prazo de 60 segundos fica suspenso, por no máximo 30 minutos
  (`ESPERA_CAPTCHA_MAXIMA`). Se o desafio sumir, o prazo volta a correr de onde parou.
- Passados os 30 minutos sem resolução, a coleta para como já parava no prazo, preservando o que foi
  extraído (pacote parcial), e avisa de novo.
- Se a busca não avançar por causa não reconhecida, o aviso diz apenas que a busca não avançou e pede
  para conferir o Brave: não afirma que é CAPTCHA.
- Outras esperas (paginação, abertura de currículo) não mudam. Decisão de 01/11/2026: a espera de
  30 minutos é uma regra operacional, e não um limite do Lattes.

### Triagem local de pacotes

```powershell
triar-lotes
triar-lotes -Pasta "dados/validacao/2015"
```

Varre os pacotes pendentes e usa a mesma auditoria do `auditar-lote` (hash, divergências entre dados
e HTML, avisos da fonte). Cada pacote recebe uma classificação, do mais grave ao mais tranquilo:

- **REVISAR:** hash inválido, arquivo ilegível ou qualquer divergência entre dados e HTML.
- **ATENÇÃO:** sem divergências, mas com avisos da fonte (agrupados por tipo e por currículo) ou lote
  parcial. Um aviso que o código não reconhece também cai aqui: na dúvida, escala.
- **SEM PENDÊNCIAS LOCAIS:** zero divergências, zero avisos e lote completo.
- **SUBSTITUÍDO:** pacote antigo, ainda sem revisão, que foi refeito. Só vale quando existe, na mesma
  pasta, outro pacote criado depois, com os mesmos candidatos planejados, com todas as extrações do
  antigo e com revisão **aprovada**. Falhando qualquer condição, segue a triagem normal. O pacote
  substituído **não é auditado**; o relatório indica qual pacote o substituiu, para você conferir.
  O arquivo antigo é mantido para auditoria.

Regras: a triagem **não aprova, não salva CSVs, não altera a fila e não grava arquivos**. "Sem pendências
locais" não é aprovação: a checagem só cobre o que o código sabe conferir, e cada pacote ainda passa
pela leitura do HTML e pelo `revisar-lote`. Pacotes que já têm revisão registrada (o `revisar-lote`
grava uma cópia `lote_<id>_revisao_<id>.json` ao lado do original) são pulados sem serem auditados e
contados. Como a auditoria lê todos os HTMLs, o comando mostra o andamento (`Conferindo 2/5...`) e pode
levar alguns minutos em pacotes grandes. O relatório usa só `curriculo_NNN`, nunca nomes nem ID Lattes. Decisão de
01/11/2026 (opção A): a triagem só informa e não imprime o comando de aprovação.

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

O segundo `h2.nome` pode ser uma anotação de bolsa do CNPq, como Fixação de
Recursos Humanos. Ela é reconhecida como anotação apenas quando está no mesmo
bloco de identidade, integralmente em `span.texto`, e segue o formato de bolsa,
instituição CNPq e nível. O nome real continua exigindo correspondência com o
candidato; dois nomes pessoais, marcadores fora desse bloco e texto adicional
continuam bloqueados. O reprocessamento pode concluir a última inspeção a partir
do diagnóstico preservado quando todos os resultados e a página estão
comprovados, sem abrir o navegador nem alterar o pacote original.

Currículos sem formação e atuação também são reconhecidos quando o documento
terminou de carregar, a página de currículo tem o bloco de identidade e a seção
Identificação, o nome corresponde ao resultado aberto e o ID Lattes é válido.
As listas vazias permanecem vazias; não comprovam o mestrado e não impedem
conferir os demais resultados. O HTML é preservado antes de fechar somente a
aba criada pelo programa. Página parcial, identidade divergente e falhas de
carregamento continuam bloqueando a seleção. Em falhas reconhecidas de leitura,
o último HTML observado acompanha o diagnóstico do lote, sem ser promovido a
currículo aprovado.

Após selecionar um candidato para inspeção, o programa confere a prévia e a função
interna de abertura, verifica se o botão está visível e desobstruído e envia um
clique de mouse pelo navegador. Em seguida, observa a nova aba e confere a identidade
antes de extrair. Uma resposta perdida do clique não provoca outro clique automático.
CAPTCHA, mudança de candidato e abertura ambígua interrompem a confirmação da coleta.
A correção de 29/10/2026 foi exercitada no Brave com abertura, identificação,
extração, validação e fechamento somente da nova aba, sem salvar dados.


## População da pesquisa e seleção automática

Para retomar um lote parcial já reprocessado, execute
`python -m coleta.retomar_lote "caminho/do/pacote.json"`. O comando preserva as
extrações concluídas e pesquisa os nomes ainda pendentes. Durante uma busca
interrompida de homônimos, a evidência anterior é reextraída e comparada com a
consulta atual. Somente resultados que continuam iguais são reaproveitados; se
o total mudar, as inspeções são refeitas. A associação continua dependendo da
conferência de todos os resultados, sem confirmar unicidade em uma busca parcial.
O CAPTCHA e o salvamento após revisão continuam manuais. Não retome um pacote
com divergências de extração: reprocesse o HTML preservado primeiro.

São incluídos currículos com **mestrado em Desenvolvimento Regional na FURB**,
declarado na formação acadêmica como **Concluída** ou **Em andamento**.
A situação original é preservada: o programa não transforma andamento em conclusão.
Doutorado, vínculo com a
FURB ou menção no resumo não substituem esse requisito. Um doutor pode ser
incluído se também tiver o mestrado exigido. As demais dimensões de seu currículo
continuam sendo coletadas normalmente.

Conforme orientação do professor em 31/10/2026, os registros em andamento recebem
a sinalização **conclusão do mestrado não atualizada no Lattes**, combinada com a
última atualização do currículo. Em `metadados_curriculos.csv`,
`situacao_mestrado_lattes` preserva a situação, e
`conclusao_mestrado_nao_atualizada` vale `1` para andamento, `0` para conclusão
declarada e vazio quando não há classificação. Esse sinalizador não fornece uma
data de conclusão nem altera a coorte da fila. A última atualização ausente na
fonte permanece vazia. Registros antigos de outros egressos continuam preservados;
as novas colunas ficam vazias até a atualização desses registros.

Os pacotes desses currículos são armazenados em
`dados/validacao/<ano_de_egresso>/desatualizados`. Os demais continuam na pasta
do ano. Uma data antiga, isoladamente, não determina essa classificação: a
separação usa a sinalização de conclusão do mestrado não atualizada no Lattes.
Lotes mistos geram pacotes separados; o terminal informa todos os caminhos.
Cada pacote tem referências, contagens, contexto, hash e revisão independentes.
O ano continua sendo o de egresso da fila, sem inferência pela obtenção.

Na recoleta parcial, registros anteriores de ambos os grupos são preservados.
Rascunhos ainda sem revisão são reutilizados. Se a composição ou a classificação
mudar, as versões substituídas ficam em `historico`, sem participar da localização
dos rascunhos ativos. Pacotes que já receberam revisão não são sobrescritos.

O pacote identifica a formação usada na inclusão, a situação e a data da fonte.
HTMLs anteriormente excluídos por andamento podem ser reprocessados, mantendo o
original e gerando novo pacote pendente de revisão. Não é necessário repetir a
busca quando a evidência preservada já permite recuperar os dados.

Na busca por pessoa da fila, o nome é uma referência, sem exigir igualdade dos
nomes retornados. Descrições e pré-resumos são conferidos em todas as páginas.
As menções à formação e a proximidade do nome ordenam a inspeção; todos os
currículos completos são conferidos para estabelecer a unicidade. O único
compatível é associado automaticamente, inclusive com variação de nome.
Nenhum ou mais de um compatível ficam pendentes e o lote segue sem pedir escolha.
A descrição da lista pode mostrar apenas o doutorado; isso não exclui a pessoa
nem comprova seu mestrado. O critério de inclusão é aplicado também à escolha manual,
à leitura de abas abertas e antes da aprovação/salvamento dos pacotes.

O ano de egresso na organização da tabela/fila, o fim do período no Lattes e o
ano de obtenção são campos distintos. Um egresso de 2003 pode declarar obtenção em
2005 sem que isso seja erro. A diferença, isoladamente, não bloqueia a coleta,
não reprova o lote e não exige conciliação. Não se reclassifica automaticamente
a coorte pelo ano de obtenção nem pelo ano final do período do Lattes.

Os nomes `ano_defesa_informado` (fila) e `ano_conclusao` (critérios) são legados do
programa. Não equivalem automaticamente ao campo `ano_obtencao`. Os metadados que
comparam o fim do período com a fila são apenas diagnóstico; não redefinem o ano
de egresso e não constituem motivo independente de reprovação. O critério de
mestrado também vale se a fila selecionada for a de doutorado.

O programa fecha apenas a nova aba e preserva o HTML antes de examinar outro
resultado. Uma consulta sem associação única fica como `selecao_pendente`, com
motivo `sem_formacao` ou `ambiguo`, no contexto do lote. A fila não é marcada como
coletada ou não localizada. Falha no fechamento impede avançar com estado incerto.
Aprovação por hash e confirmação de salvamento permanecem obrigatórias.


## Monitoramento da coleta contínua

O acionamento de Buscar aguarda documento e função de busca prontos e confere
visibilidade e obstrução. A rolagem é imediata. Um marcador temporário no documento
observa se o botão recebeu o clique confiável do navegador, sem ler tokens de CAPTCHA.
Somente a ausência confirmada de recebimento permite uma recuperação, limitada a uma
repetição. Se o contexto mudou, a resposta é incerta ou o botão recebeu o clique,
a operação apenas observa os resultados e não repete a pesquisa.

O terminal informa estados de carregamento, formulário, resultados e possível
CAPTCHA visível. O reconhecimento de CAPTCHA é indicativo: sua ausência não garante
que o serviço esteja disponível. O CAPTCHA continua manual. O currículo só é aberto
pelo fluxo existente, após conferir resultados e candidato. Uma página desconhecida
não autoriza escolher ou abrir alguém arbitrariamente.

Transições temporárias antes da próxima busca e timeouts de leitura do currículo
são observados dentro de seus prazos, sem reabrir abas. Falhas controladas informam
a etapa e preservam as extrações anteriores em pacote parcial. A confirmação do
clique não comprova que o servidor aceitou a consulta. Se o formulário persistir,
o programa encerra com diagnóstico ao atingir o prazo, sem insistência cega.

A reversão de gravação registra também a tentativa antes de substituir um arquivo,
para cobrir interrupções entre a substituição e sua confirmação. Não sobrescreve
alterações externas detectadas. As limitações de queda de energia e encerramento
forçado entre arquivos permanecem.


## Recoleta no mesmo rascunho pendente

Na coleta assistida em lote, uma mesma seleção (mesmos identificadores da fila,
níveis e anos da lista, independentemente da ordem) reutiliza seu arquivo pendente
`lote_<identificador>.json`, desde que ainda não exista revisão registrada.
Mudar ano, quantidade ou candidatos constitui outra seleção e pode gerar outro
pacote. Coletas de abas abertas e reprocessamentos continuam gerando novos pacotes.

Os currículos extraídos novamente substituem seus dados e seu HTML. Os não
recoletados são preservados e identificados no contexto como
`preservado_da_coleta_anterior`, com o estado da última tentativa. A evidência
preservada não é apresentada como nova coleta: cada item mantém a data de inclusão
no pacote (`incluido_no_pacote_em`). O pacote conserva sua data de criação e
recebe `atualizado_em`. O contexto separa os extraídos nesta execução dos preservados.
Assim, um pacote pode conter fotografias de datas diferentes; isso deve ser
considerado na revisão, principalmente em indicadores temporais.

Toda atualização recalcula contagens, valida todos os registros e gera novo hash,
sempre com parecer pendente. Hash ou aprovação de conteúdo anterior não libera o
novo conteúdo. CSVs, identificadores e fila continuam sujeitos à revisão e ao S
final do salvamento. O contexto `completo` indica cobertura do pacote acumulado,
não que todos os registros foram extraídos na última execução.

Pacotes com revisão registrada não são sobrescritos. Se houver mais de um rascunho
pendente da mesma seleção, a coleta para antes de pesquisar e pede resolver qual
arquivo manter; não escolhe nem apaga evidências arbitrariamente. Se o arquivo
mudar ou receber revisão durante a execução, ele é preservado e um novo pacote
é gerado apenas para não perder as novas extrações. Sem nenhuma extração nova,
o rascunho anterior permanece intacto.

Um bloqueio de pacotes coordena atualização e revisão. A substituição do rascunho
é atômica e mantém o identificador interno e o nome existentes. Arquivos antigos
não são removidos automaticamente. O mecanismo se aplica às próximas execuções;
não modifica os pacotes já coletados só por instalar a atualização.


## Pessoa sem resultado na busca

Quando a página conclui a consulta pelo nome correto e informa explicitamente
nenhum resultado, a coleta em lote registra `pulado_sem_extracao` com motivo
`busca_concluida_sem_resultados` e segue automaticamente para a próxima pessoa,
sem perguntar P/E. Lista vazia durante carregamento, CAPTCHA, falha do site e
resultado de outro nome não autorizam esse pulo. A busca individual também
encerra normalmente quando a consulta confirmada não encontra candidatos.

O registro vale para essa busca: não marca automaticamente a fila como
`nao_localizado` nem conclui que a pessoa não possui currículo. Interrupção por
Ctrl+C e salvamento após revisão continuam disponíveis. A regra de preservação
de currículos anteriores no rascunho também permanece válida.


## Varredura automática das descrições nas páginas de busca

Em consultas paginadas reconhecidas, o programa confere os resultados de todas
as páginas, validando nome consultado, intervalo, quantidade de itens e total
estável. O terminal informa a página e a quantidade de candidatos conferidos.
Controles próximo/anterior também são interpretados pelo destino renderizado,
inclusive quando o destino seguinte não aparece como número na janela atual.
O CAPTCHA continua manual; não se refaz a pesquisa se a navegação ficar incerta.

A descrição e o pré-resumo são pistas; não precisam declarar explicitamente o
mestrado para que o currículo seja aberto. São priorizados Desenvolvimento
Regional, FURB e suas denominações completas, mestre/mestra, mestrado e
pós-graduado. Este último termo não equivale automaticamente a mestrado.
Cada currículo completo é conferido contra o nome do resultado efetivamente
aberto. O ano da descrição não determina a coorte. Só após conferir todas as
páginas e todos os currículos se associa o único compatível.

Múltiplas formações compatíveis mantêm a associação pendente, sem pergunta ao
operador e sem escolher pela semelhança do nome. A ausência de confirmação também
fica registrada com os HTMLs, sem concluir inexistência de currículo. A busca
individual sem fila conserva a seleção assistida.
Mudança de consulta, total, página incompleta ou controles indisponíveis interrompe
a varredura, preservando as extrações anteriores. A seleção não dispensa a
validação do currículo nem a revisão obrigatória antes de persistir.

A mesma conferência se aplica quando todos os resultados cabem em uma página. O currículo escolhido é reaproveitado da extração já feita, sem reabrir a aba nem pedir confirmação do operador. O ano da descrição não determina a coorte da fila.

O `ano_obtencao` preserva o inteiro declarado no HTML, inclusive valores anômalos como `2803`. O pacote registra essas ocorrências em `avisos_locais`, também exibidos na auditoria e na revisão; não são corrigidas por suposição. O ano de egresso da fila (`origem_fila.ano_defesa_informado`), o período (`periodo_original`, `ano_inicio`, `ano_fim`) e a obtenção são informações distintas. Diferenças entre elas não reclassificam automaticamente o egresso. Reprocesse o pacote após corrigir um parser para renovar os dados, os avisos e o hash, sempre com parecer pendente.

Quando a descrição não explicita o mestrado, a coleta lê o pré-resumo vinculado ao mesmo candidato. Ausência de menção não impede abrir o currículo e conferir a formação. Os resumos toleram formas como “Mestre em Desenvolvimento Regional - FURB” e “Mestre pelo Programa de Pós-Graduação em Desenvolvimento Regional da Universidade Regional de Blumenau”. Não se juntam curso e instituição de frases independentes nem se interpreta docência como titulação. CAPTCHA continua manual.

As verificações ficam em `verificacao_selecao`, no currículo selecionado ou no registro pendente do contexto. Incluem consulta original, página, candidato, dados, HTML e resultado de cada inspeção. A auditoria reextrai os HTMLs e verifica a identidade e a unicidade. Um lote sem aprováveis ainda gera pacote de diagnóstico se houver evidências. O reprocessamento mantém ambiguidades e só promove uma correspondência única recuperada; não troca silenciosamente a identidade já selecionada.


## Prêmios e títulos com descrição ambígua

A extração só separa instituição concedente quando há marcador explícito de
entidade no trecho após a vírgula. Nomes institucionais com vírgulas são preservados.
Listas de cursos e descrições sem entidade identificável permanecem integralmente
em `premio_titulo`, com `instituicao_concedente` vazio e aviso no pacote. Isso
preserva a fonte sem inventar instituição ou exigir reconstrução manual pelo operador.

Na conferência da formação, o complemento `- Capes 5` (ou a anotação de avaliação entre parênteses) não muda a identificação do curso Desenvolvimento Regional. O texto integral do curso continua preservado nos dados. A variante institucional `Fundação Universidade Regional de Blumenau - FURB` também é reconhecida. Curso ausente continua ausente: menções ao mestrado no pré-resumo não preenchem o curso da formação por suposição.

O resumo do próprio currículo pode confirmar o curso quando a seção acadêmica declara apenas “Mestrado.”: exige-se declaração explícita de Desenvolvimento Regional e FURB no resumo e um único mestrado concluído ou em andamento na FURB sem curso informado. A situação é sempre a da formação acadêmica. O registro acadêmico original permanece intacto; `evidencia_populacao` registra a referência da formação, a fonte `resumo_curriculo` e as menções utilizadas. Isso também reconhece o formato “Mestrado em Desenvolvimento Regional, FURB (2005)” no pré-resumo. Resumo sozinho, formação interrompida, outra instituição, curso explicitamente diferente ou associação ambígua não autorizam inclusão automática. Os anos permanecem separados.

Em Prêmios e títulos, uma lista final explícita de siglas institucionais separadas por vírgula é preservada integralmente em `instituicao_concedente`. O campo continua textual; a coleta não escolhe apenas a última instituição nem interpreta siglas de cursos, como TCC, como concedentes.

# Adendo: evidências de formação não confirmada

Quando a formação extraída não confirma a população da pesquisa, a coleta preserva os dados, o mesmo HTML e o motivo em `contexto_lote.selecionados[].evidencia_revisao`. A origem da fila acompanha essa evidência. O currículo permanece fora de `curriculos`, dos CSVs e do cadastro de identificadores.

A coleta continua depois de confirmar o fechamento da aba. Se esse fechamento falhar, conserva a evidência e interrompe antes da próxima pesquisa. Mesmo um lote sem currículos aprováveis gera um pacote pendente quando contém HTML de candidatos excluídos; esse pacote continua bloqueado de aprovação e salvamento.

Depois de corrigir o extrator, reprocese o pacote preservado:

```powershell
.\.venv\Scripts\python.exe -m coleta.reprocessar_pacote "dados\validacao\lote_EXEMPLO.json"
```

O reprocessamento usa apenas o HTML preservado e gera outro pacote pendente. Confere identidade e origem, promove somente os candidatos que agora passam pelo critério de população, mantém os demais como evidências e reconstrói referências e contagens. O pacote original permanece intacto. Ano de egresso, período e Ano de Obtenção continuam separados.

A conferência anterior à aprovação também reextrai as evidências excluídas. Se alguma delas agora confirmar a formação, exige reprocessamento antes da aprovação. Evidências verdadeiramente fora da população nunca entram na lista a persistir.

Rascunhos reconhecem pacotes sem aprováveis apenas quando a seleção e as evidências são consistentes. Recoletas positivas substituem a evidência correspondente; as evidências dos não recoletados são preservadas. Conflitos de identidade ou origem mantêm o rascunho anterior.


A comparação da FURB tolera o ponto final da frase, inclusive quando o HTML não declara sigla ou país. O campo original permanece preservado. Variações de nome não são descartadas nem associadas por pontuação: a coleta da fila verifica os currículos completos e exige um único compatível. O nome original da fila e o nome do resultado inspecionado permanecem distintos nas evidências.
