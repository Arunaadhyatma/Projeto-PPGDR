# Regras permanentes do projeto PPGDR

## Ano de egresso e ano de obtenção — instrução expressa de 30/10/2026

- São conceitos distintos. O ano de obtenção declarado no Lattes NÃO substitui,
  invalida nem determina automaticamente o ano de egresso usado na tabela/fila.
- Exemplo autorizado: egresso de 2003 com obtenção declarada em 2005. Essa diferença,
  sozinha, NÃO é erro, NÃO exige conciliação e NÃO justifica parecer REVISAR.
- Preserve separadamente ano de egresso da organização do projeto, período do
  Lattes (`ano_inicio`/`ano_fim`) e `ano_obtencao`. Não imponha igualdade entre eles.
- Também não reclassifique a coorte automaticamente pelo fim do período do Lattes.
  Mudança na classificação de egresso requer instrução explícita, não inferência.
- `ano_defesa_informado` e `ano_conclusao` são nomes legados do programa: não
  comprovam que seus valores equivalem ao campo Ano de Obtenção do Lattes.
- O usuário forneceu tabelas de candidatos a mestrado/doutorado. Não atribua ao
  usuário certificação da classificação ou das associações feitas pelo agente.
- Valide a fidelidade de cada campo ao seu próprio significado e fonte. Continue
  apontando omissões de extração e valores anômalos na fonte (por exemplo, 2803),
  sem confundir esses problemas com diferenças legítimas entre os anos.

O parecer de 2003 emitido anteriormente como REVISAR apenas pela diferença entre
egresso e obtenção foi retirado. O parecer corrigido é APROVADO para o conteúdo de
hash d9ba41d26a5a70891512e8cd5402401e2001d941a7368d523ee1bef04f26f091.


## Responsabilidade pela validação técnica — instrução de 30/10/2026

O usuário é o único operador da coleta e não realizará revisão técnica dos
candidatos/lotes. O agente deve corrigir falhas comprovadas do extrator, testar,
reprocessar o HTML preservado e entregar o pacote validado e o comando para salvar.
Não devolver ao usuário a tarefa de diagnosticar campos ou refazer a coleta quando
o HTML já permite recuperar os dados. Ambiguidades da fonte devem conservar a
descrição integral e gerar aviso, sem inferir valores. Não preencher lacunas por
suposição nem confundir instituição concedente com cursos de uma homenagem.
A confirmação de salvamento continua com o usuário, salvo autorização explícita
anterior para concluir o salvamento daquele pacote.

## Nome como referência da busca — instrução de 30/10/2026

- O nome da fila é uma base de busca, não uma identidade exata certificada.
- Não descarte resultados por diferenças de grafia ou componentes do nome.
  Confira descrições e, quando necessário, os pré-resumos de todos os candidatos
  retornados, em todas as páginas da consulta.
- Priorize o mestrado em Desenvolvimento Regional na FURB. Ordene candidatos
  compatíveis pela proximidade do nome; essa ordem não comprova identidade.
- Múltiplos candidatos compatíveis exigem escolha. Nome diferente da fila exige
  confirmação do resumo, sem associação automática por pontuação de semelhança.
- Confira o nome do currículo completo contra o candidato realmente selecionado,
  preservando o nome original da fila e a revisão antes do salvamento.

## Seleção por formação sem confirmação do operador — instrução de 30/10/2026

- A instrução atual substitui a confirmação manual prevista acima para nomes
  diferentes e múltiplos resultados: o operador não deve escolher resumos nem
  responder se é a pessoa certa durante a coleta em lote.
- Leia descrições e pré-resumos em todas as páginas e confira a formação no
  currículo completo. Ausência de menção nessas descrições não exclui o candidato.
- Desenvolvimento Regional, FURB, Fundação Universidade Regional de Blumenau,
  Universidade Regional de Blumenau, mestre/mestra, mestrado e pós-graduado são
  pistas de busca. Pós-graduação genérica, vínculo, docência ou doutorado isolado
  não comprovam o mestrado exigido.
- Associe automaticamente apenas o único currículo compatível após verificar
  todos os resultados. A proximidade do nome só ordena a inspeção.
- Se nenhum ou mais de um currículo confirmar a formação, preserve dados e HTML,
  mantenha a associação pendente e siga o lote sem pedir escolha ao operador.
- Falhas de navegação, identidade ou fechamento não equivalem à ausência de
  formação; preserve as evidências já obtidas e interrompa com diagnóstico.
- Ano de egresso, período e obtenção continuam separados. A revisão do pacote
  pelo agente e a confirmação do salvamento pelo usuário continuam obrigatórias.

## Falha temporária Stale file handle — instrução de 30/10/2026

- Quando o Lattes retornar explicitamente Stale file handle, aguarde cinco
  minutos e refaça a busca do mesmo candidato. Se repetir, aguarde novamente
  cinco minutos, sem limite de tentativas, até obter uma resposta válida ou
  o operador interromper. Não avance nem marque ausência de currículo por isso.
- Preserve no lote o histórico e os HTMLs já obtidos. Outros erros, CAPTCHA
  e divergências de identidade não autorizam repetição indiscriminada.
- A coleta dos 15 pendentes de 2009 foi delegada ao agente; o destino é um lote
  pendente de revisão em dados/validacao/2009. Não aprovar nem gravar CSVs.
- O usuário pediu execução no terminal integrado do VSCode e registro legível
  da sequência, para acompanhar e consultar o andamento posteriormente.

## Mestrado em andamento e conclusão não atualizada — orientação de 31/10/2026

- Colete também o mestrado em Desenvolvimento Regional na FURB declarado
  como Em andamento. A orientação do professor foi raspar e sinalizar que a
  conclusão não foi atualizada, combinando esse sinal com a última atualização.
- Preserve a situação acadêmica Em andamento, o período e o ano de obtenção
  exatamente como declarados. Não invente uma data de conclusão nem mude a coorte.
- Persista nos metadados `situacao_mestrado_lattes`,
  `conclusao_mestrado_nao_atualizada` (1 para andamento, 0 para conclusão declarada,
  vazio quando desconhecido) e `ultima_atualizacao_lattes`.
- O sinalizador é o tratamento metodológico autorizado; não converte a situação
  acadêmica da fonte em Concluída. Data ausente na fonte permanece ausente.
- Recupere os dados dos HTMLs preservados e gere pacote pendente de revisão.
  Continuam obrigatórias a conferência de unicidade e a confirmação do salvamento.

## Pasta de currículos desatualizados — instrução de 31/10/2026

- Os pacotes com conclusão do mestrado não atualizada ficam em
  `dados/validacao/<ano_de_egresso>/desatualizados`, separados dos demais.
- A sinalização metodológica define a separação; data antiga sozinha não basta.
- Divida lotes mistos em pacotes independentes, com suas próprias referências,
  contexto, hash e revisão. Preserve HTMLs, situação e última atualização.
- Na recoleta parcial, preserve os registros anteriores de ambos os grupos.
- Não sobrescreva pacotes que já receberam revisão. Versões substituídas de
  rascunhos ficam em histórico, fora da seleção automática de rascunhos ativos.

## Parada no meio de um lote — orientação de 01/11/2026

- Se a coleta de um ano parar antes de concluir (erro técnico, timeout, ajuste de
  código), não rode `coletar-lote` de novo para o mesmo ano: ele recomeça as buscas
  do zero e não reaproveita as inspeções já feitas, o que multiplica lotes e tempo.
- Retome pelo pacote parcial: `python -m coleta.retomar_lote <pacote parcial>`.
  Ele preserva as extrações concluídas e reaproveita os candidatos já inspecionados.
- Ao corrigir um problema do programa, use o pacote parcial existente como ponto de
  retomada em vez de gerar um lote novo a cada tentativa.
- O pacote parcial segue pendente de revisão; a fila e os CSVs não são alterados
  até a confirmação do salvamento pelo usuário.

## Busca com filtro de formação e busca sem filtro — acordo de 01/11/2026

- Pesquise o nome com o filtro de formação do Lattes (nível Mestrado + instituição),
  nesta ordem: "Universidade Regional de Blumenau", "FURB" e, por último, sem filtro.
- A busca sem filtro faz parte da varredura completa e vale também para nomes comuns.
  Ela deve ocorrer quando as variações com filtro não retornarem resultados e também
  quando retornarem resultados que não confirmem a formação. Só mais de um currículo
  confirmado interrompe a busca.
- Não remova nem substitua esse plano por decisão própria. Mudanças nessa regra exigem
  acordo com o usuário.
- Se o candidato for encontrado só sem filtro, registre qual grafia da instituição o
  currículo usa. Não acrescente variantes à lista do filtro sem aprovação do usuário.
- Divergência momentânea na página de resultados: reler até 3 vezes antes de interromper.
  Não afrouxe a conferência de segurança.

## Pessoas pendentes e pacotes só de evidências — orientação de 02/11/2026

- Pessoa com busca concluída sem resultados, ou com seleção pendente por `sem_formacao`,
  permanece pendente. Não a marque como não localizada e não associe currículo por
  semelhança de nome.
- Mestrado citado apenas no resumo do currículo, sem registro de formação, NÃO confirma
  a formação por decisão própria do agente. Mudar esse critério exige acordo com o
  usuário e registro em `docs/decisoes.md`.
- Pacote sem nenhum currículo aprovável (somente evidências) não passa por
  `revisar-lote` e não é salvo; a auditoria já bloqueia o salvamento.
