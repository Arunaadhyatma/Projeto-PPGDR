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
