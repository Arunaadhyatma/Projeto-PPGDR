# Achados

> Descobertas feitas durante a coleta e a validação que podem afetar análise,
> metodologia ou relatório. Cada achado traz o impacto nas outras frentes. Casos
> são citados pelo pacote e pela referência interna (`curriculo_NNN`), sem nomes.

## Sobre os dados

**A. Ano da fila, período do Lattes e ano de obtenção podem diferir.**
Observado em 2015 (período até 2017, obtenção 2017), em 2016 (período 2014–2016,
obtenção 2017) e em 2017 (período 2015–2018, obtenção 2019). Pela decisão de
30/10/2026 isso não é erro: os três campos são preservados separadamente.
Impacta: Metodologia (qual ano define a coorte em cada análise), Análise, Relatório.

**B. Há currículos sem seção de atuação profissional.**
Casos em 2016 e 2017. É ausência do dado no Lattes, não falha de coleta. Esses
egressos ficam fora de análises de trajetória profissional.
Impacta: Análise e Relatório (viés de cobertura).

**C. Algumas categorias de produção não são coletadas, por desenho.**
Trabalhos em anais, resumos, apresentações, textos em jornais e outras. Vários
currículos têm dezenas desses itens.
Impacta: Metodologia e Relatório (a produção medida é artigo, livro e capítulo).

**D. Prêmios sem instituição concedente identificável.**
O extrator preserva a descrição integral e emite aviso, sem inferir. Aparece em
quase todos os lotes.
Impacta: Análise (o campo de instituição concedente tem lacunas) e Relatório.

**E. Pessoa pulada por "busca sem resultados" não é "não localizada".**
Duas pessoas de 2015 seguem pendentes e reaparecem em todo lote do ano. A busca
não retornar resultado não prova ausência de currículo.
Impacta: Metodologia (decidir com o professor o uso de `registrar_nao_localizados`),
Análise, Relatório.

**F. A seleção automática confirma a formação, não a identidade.**
Em 2017 um nome comum teve 148 resultados e só um currículo confirmou o mestrado em
DR/FURB. Se dois homônimos tivessem a mesma formação, a pessoa ficaria pendente.
Conferir os 148 custou cerca de 150 aberturas de currículo e várias horas.
Impacta: Metodologia, Relatório (limitação) e Scraper (custo em nomes comuns).

**G. Pacotes antigos de 2002–2008 foram aprovados com um extrator mais velho.**
A reextração atual de prêmios difere do que foi aprovado. Não está verificado se
esses pacotes já foram salvos nos CSVs.
Impacta: Análise (decidir se reprocessa antes da análise final), Relatório.

## Sobre a operação

**H. O botão Buscar não recebe o clique se a janela do Brave estiver minimizada ou a
aba não estiver visível.** O programa interrompe o lote de propósito.
Impacta: Scraper (procedimento do operador).

**I. `coletar-lote` não reaproveita inspeções; `retomar_lote` reaproveita.**
Repetir `coletar-lote` depois de uma parada refaz tudo e parece loop. O pacote
parcial guarda as extrações e os candidatos já inspecionados.
Impacta: Scraper (procedimento), Reuniões (tempo de coleta).

**J. Falhas transitórias já observadas.**
Prévia que não termina de carregar por causa da foto (uma vez, passou na repetição);
`WebSocketTimeoutException` na troca de página (uma vez, passou na retomada). A
hipótese da foto não foi confirmada. Se repetirem, ajustar a espera.
Impacta: Scraper.

**K. Caracteres invisíveis em descrições derrubavam a conferência de segurança.**
U+FEFF, U+0085 e U+001C são tratados de forma diferente pelo Python e pelo
JavaScript do navegador; a conferência acusava "resultados mudaram" sempre na mesma
página. Corrigido em 01/11/2026 (ver `decisoes.md`).
Impacta: Scraper; lotes antigos continuam válidos (a descrição guardada só muda
nos casos com esses caracteres).

## Sobre a busca com filtro de formação

**L. O filtro de formação do Lattes reduz muito os resultados, mas pode deixar currículos de fora.**
Na busca por um nome muito comum ("Diego dos Santos"), a pesquisa sem filtro
retornou 1672 resultados (168 páginas) e com o filtro Mestrado + instituição,
158 (16 páginas). O filtro torna a varredura cerca de dez vezes menor. Mas dois
egressos de 2018 (`MES_0209` e `MES_0213`), com Mestrado em DR/FURB declarado como
"Em andamento", não foram retornados pelo filtro e só apareceram na busca sem filtro,
mesmo com a instituição do currículo contendo uma das variações usadas. Por isso a
busca sem filtro é a última tentativa (ver `decisoes.md`).
Hipótese ainda não confirmada: o filtro de formação do Lattes só retorna mestrados
concluídos. Os dois currículos tinham última atualização em 2017.
Impacta: Metodologia (a varredura completa continua necessária), Análise (quem está
"em andamento" depende da busca sem filtro), Relatório (limitação e justificativa do
custo da coleta).

**M. A instituição pode ser escrita de várias formas nos currículos.**
"Fundação Universidade Regional de Blumenau", "Universidade Regional de Blumenau",
"FURB" e outras grafias. O filtro compara por trecho do nome gravado no currículo:
"Universidade Regional de Blumenau" casa com "Fundação Universidade Regional de
Blumenau", mas "FURB" sozinho casa com outros currículos. Grafias desconhecidas não
confirmam a formação e são listadas em `instituicoes_nao_reconhecidas`.
Impacta: Metodologia, Scraper (repertório de variantes).

**N. A conferência de segurança da busca parou o lote por uma divergência momentânea.**
Foi na busca por "Diego dos Santos" sem filtro, perto da página 75 de 168. Ao abrir o
currículo completo de um candidato, o programa comparou a página aberta no navegador
com a leitura que ele mesmo tinha feito instantes antes. No décimo resultado dessa
página, a descrição estava vazia na leitura do programa e já tinha texto na página
(o texto começava pela letra "G"). Isso interrompeu o lote com "Os resultados mudaram".
Um diagnóstico feito logo depois, na mesma página, não encontrou divergência: a
página ainda estava terminando de carregar quando foi lida. Correção: o programa
espera a leitura estabilizar ao trocar de página e, se a divergência persistir ao
abrir um currículo, relê a página até 3 vezes antes de interromper (ver `decisoes.md`).
A causa exata do carregamento tardio não foi demonstrada.
Impacta: Scraper. Para o Relatório, vale como registro de que a coleta tem salvaguardas
contra associar um currículo à posição errada.
