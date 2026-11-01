# Decisões

> Registro de decisões de código com sentido metodológico. Cada linha diz o que foi
> decidido, desde quando e quais frentes afeta. "Registrada em" é a data em que a
> decisão foi anotada aqui, quando a data original não está documentada.

## Metodologia de coleta

| Decisão | Data (ou registro) | Impacta |
|---------|------|---------|
| Ano de egresso (fila), período do Lattes e ano de obtenção são campos distintos e preservados separadamente. A diferença entre eles não é erro nem justifica parecer REVISAR, e a coorte não é reclassificada automaticamente. | 30/10/2026 | Metodologia, Análise, Relatório |
| O nome da fila é base de busca, não identidade certificada. Descrições e pré-resumos de todos os candidatos, em todas as páginas, são conferidos. | 30/10/2026 | Metodologia, Relatório |
| Seleção por formação, sem confirmação do operador: associa-se automaticamente apenas o único currículo com o mestrado em DR/FURB, depois de verificar todos os resultados. Nenhum ou mais de um confirmado: fica pendente. A decisão confirma a formação, não a identidade. | 30/10/2026 | Metodologia, Relatório |
| Stale file handle: esperar 5 minutos e repetir a mesma pessoa, sem limite de tentativas, sem pular nem marcar como não localizada. | 30/10/2026 | Scraper |
| Mestrado em andamento também é coletado e sinalizado (`conclusao_mestrado_nao_atualizada`), combinado com a última atualização do Lattes. A situação da fonte não é convertida em Concluída. | 31/10/2026 | Metodologia, Análise, Dashboard |
| Pacotes com conclusão não atualizada ficam em `dados/validacao/<ano>/desatualizados`. | 31/10/2026 | Scraper, Análise |
| Coletam-se atividades profissionais além de vínculos, porque permanência institucional não implica estabilidade funcional. | anterior | Metodologia, Análise |
| Produções coletadas: apenas artigo, livro e capítulo de livro. Artigos aceitos, trabalhos em anais e apresentações ficam de fora por desenho. | anterior | Metodologia, Análise, Relatório |
| "Concluída" em formação é derivada por regra do projeto (por exemplo, ano de obtenção presente), não texto literal do Lattes. | anterior | Metodologia, Análise |

## Operação e segurança

| Decisão | Data (ou registro) | Impacta |
|---------|------|---------|
| Dados reais e restritos (IDs Lattes, HTMLs completos, CSVs com dados reais) não são versionados. Pseudonimização obrigatória na camada analítica. | anterior | Todas |
| Coleta, validação e salvamento são etapas separadas. O agente valida; a confirmação de salvamento é do usuário. | 30/10/2026 | Scraper, Metodologia |
| CAPTCHA é sempre resolvido manualmente. O programa apenas avisa (som e mensagem) e espera até 30 minutos. | 01/11/2026 | Scraper, Relatório |
| Coleta sem perguntas e em sequência de anos: para na primeira interrupção. Pessoa sem currículo extraído por causa não reconhecida encerra o lote, em vez de ser pulada. | 01/11/2026 | Scraper |
| Triagem automática de pacotes apenas informa (REVISAR, ATENÇÃO, SEM PENDÊNCIAS LOCAIS, SUBSTITUÍDO). "Sem pendências locais" não é aprovação. | 01/11/2026 | Scraper |
| Atalhos `analisar-lote` e `coletar-egressos` removidos por falta de uso. | 01/11/2026 | Scraper |
| Parada no meio de um ano: retomar com `retomar_lote` pelo pacote parcial, e não recomeçar com `coletar-lote`. Regra também em `AGENTS.md`. | 01/11/2026 | Scraper |
| Normalização de espaços nos resultados da busca segue a regra do navegador (inclui U+FEFF; U+0085 e U+001C não são espaço), para a conferência de segurança não acusar falsas mudanças. | 01/11/2026 | Scraper |
| Erros técnicos que interrompem o lote passam a registrar o texto no pacote e na tela. | 01/11/2026 | Scraper |
