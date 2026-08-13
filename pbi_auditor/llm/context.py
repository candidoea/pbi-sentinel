"""
Contexto de domínio por regra — RAG determinístico.
Cada entrada mapeia um rule_id para o trecho de documentação relevante,
impacto em produção e caminho de correção no Power BI Desktop.
"""

DOMAIN_CONTEXT = """
CONTEXTO DA EMPRESA:
A Acme é uma empresa global de contact center que atende múltiplos clientes
corporativos. O time de BI desenvolve relatórios Power BI em nuvem (cloud) que são
auditados antes do deploy para garantir performance, governança e segurança dos dados.
As regras de auditoria visam exclusivamente otimizar o uso da capacidade compartilhada
no ambiente cloud e garantir a correta governança de acesso aos dados via RLS.
"""

RULE_CONTEXT: dict[str, str] = {
    "P01": """
Regra P01 — Parâmetro Server deve apontar para 'CorporateSqlServer'.
Contexto: O servidor CorporateSqlServer é o servidor SQL corporativo da Acme no ambiente cloud.
Todos os relatórios devem apontar para este servidor para garantir roteamento correto
dentro do grupo de disponibilidade AlwaysOn.
Impacto em produção: Relatório conectado ao servidor errado não carrega dados em produção.
Correção: No Power BI Desktop, acesse Transformar Dados > Gerenciar Parâmetros >
edite o parâmetro 'Server' e defina o valor como 'CorporateSqlServer'.
""",
    "P02": """
Regra P02 — Parâmetro Database deve apontar para 'CorporateDatabase'.
Contexto: CorporateDatabase é o banco de dados corporativo padrão da Acme no ambiente cloud.
Impacto em produção: Relatório apontando para banco incorreto não encontra as tabelas.
Correção: No Power BI Desktop, acesse Transformar Dados > Gerenciar Parâmetros >
edite o parâmetro 'Database' e defina o valor como 'CorporateDatabase'.
""",
    "P03": """
Regra P03 — Parâmetro PeriodMonths ou PeriodYears deve existir com valor numérico.
Contexto: Este parâmetro limita o volume de dados carregados, essencial para performance
no ambiente cloud compartilhado com outras subsidiárias da Acme.
Impacto em produção: Sem limitação de período, o relatório carrega dados históricos
completos, sobrecarregando a capacidade cloud compartilhada.
Correção: No Power BI Desktop, acesse Transformar Dados > Gerenciar Parâmetros >
crie o parâmetro 'PeriodMonths' com tipo Número Decimal e valor numérico (ex: 6).
""",
    "P04": """
Regra P04 — RangeStart e RangeEnd obrigatórios em relatórios com tabelas fato.
Contexto: Esses parâmetros são usados pela atualização incremental para carregar
apenas o período necessário, reduzindo o tempo de refresh e o consumo de capacidade.
Impacto em produção: Sem RangeStart/RangeEnd, a atualização incremental não funciona
e o relatório recarrega todos os dados históricos a cada refresh.
Correção: No Power BI Desktop, acesse Transformar Dados > Gerenciar Parâmetros >
crie os parâmetros 'RangeStart' e 'RangeEnd' do tipo Data/Hora.
""",
    "R01": """
Regra R01 — Dataflow DF - RlsUserRoles deve ser importado.
Contexto: O DF - RlsUserRoles é o dataflow corporativo da Acme que contém as regras
de acesso por usuário, cliente e hierarquia. É a fonte única de verdade para RLS.
Impacto em produção: Sem essa tabela, não é possível implementar controle de acesso
por usuário — todos os usuários veriam todos os dados.
Correção: No Power BI Desktop, acesse Transformar Dados > Nova Fonte >
Power Platform Dataflows > selecione o workspace de BI e importe RlsUserRoles.
""",
    "R02": """
Regra R02 — Pelo menos uma role RLS deve estar definida.
Contexto: O RLS (Row Level Security) garante que cada usuário veja apenas os dados
de sua hierarquia e clientes autorizados, conforme configurado no WorkflowHub.
Impacto em produção: Sem RLS, qualquer usuário com acesso ao relatório vê todos os dados
de todos os clientes — violação de contrato e LGPD.
Correção: No Power BI Desktop, acesse Modelagem > Gerenciar Funções >
crie uma função chamada 'RLS' com as regras de filtro adequadas.
""",
    "R03": """
Regra R03 — FilterExpression deve filtrar pelo usuário autenticado.
Contexto: O padrão Acme usa [login_id] = USERNAME() ou [login_id] = [RLS_usr]
para garantir que cada usuário veja apenas seus dados autorizados.
Impacto em produção: Filtro estático não respeita o usuário logado — todos os usuários
com a role veriam os mesmos dados.
Correção: No Power BI Desktop, edite a role RLS e configure o filtro da tabela
RlsUserRoles como: [login_id] = USERNAME()
""",
    "D01": """
Regra D01 — Dimensões corporativas devem vir de Dataflows, não de SQL direto.
Contexto: As dimensões corporativas (dimCompanyDate, dimCompanyFpwIdHierarchy, etc.) são
mantidas pelo time de BI no dataflow corporativo. Carregar via SQL direto significa
não aproveitar a camada de governança e pode resultar em dados desatualizados.
Impacto em produção: Dimensões carregadas via SQL direto podem divergir das dimensões
corporativas, causando inconsistências entre relatórios.
Correção: Substitua a consulta SQL da dimensão por uma conexão ao dataflow corporativo
em Transformar Dados > Nova Fonte > Power Platform Dataflows.
""",
    "D02": """
Regra D02 — Sem mescla de Dataflow e SQL na mesma partition.
Contexto: O Gateway do ambiente cloud não suporta mescla direta entre fontes Dataflow
(cloud) e SQL Server (on-premises) na mesma consulta PowerQuery.
Impacto em produção: O relatório falha no refresh com erro de Gateway.
Correção: Separe as consultas em steps distintos — carregue o Dataflow em uma consulta
e o SQL em outra, e faça a mescla como passo separado no PowerQuery.
""",
    "D03": """
Regra D03 — Dimensão de data deve ser dimCompanyDate do dataflow corporativo.
Contexto: A dimCompanyDate é a dimensão de data padronizada da Acme com todas as colunas
necessárias (semana, quinzena, período, etc.). Dimensões de data customizadas
causam inconsistência entre relatórios.
Impacto em produção: Relatórios com dimensões de data diferentes não podem ser
comparados entre si — quebra a governança analítica corporativa.
Correção: Substitua a dimensão de data atual pela dimCompanyDate do dataflow corporativo
DF - Corp - Dimensions no workspace de BI.
""",
    "D04": """
Regra D04 — Dimensão de data deve estar marcada como tabela de datas.
Contexto: A marcação como tabela de datas habilita a inteligência de tempo do Power BI
(YTD, MTD, etc.) e garante filtros de data corretos.
Impacto em produção: Sem essa marcação, cálculos de inteligência de tempo podem
retornar valores incorretos.
Correção: No Power BI Desktop, clique com o botão direito na tabela dimCompanyDate >
Marcar como tabela de datas > selecione a coluna Data.
""",
    "S01": """
Regra S01 — SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED obrigatório.
Contexto: O servidor CorporateSqlServer é compartilhado entre múltiplos processos de produção.
READ UNCOMMITTED evita que as consultas do relatório bloqueiem ou sejam bloqueadas
por transações de escrita em andamento, garantindo que o refresh não cause locks
no banco de dados compartilhado.
Impacto em produção: Sem essa instrução, o refresh do relatório pode gerar locks
no servidor SQL, bloqueando processos de ETL e outros relatórios em produção.
Isso causa atrasos em cascata e pode derrubar outros relatórios no ambiente cloud.
Correção: Adicione 'SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED' como primeira
linha de cada consulta SQL nativa no PowerQuery, antes do SELECT.
""",
    "S02": """
Regra S02 — MultiSubnetFailover=true obrigatório nas conexões SQL.
Contexto: O CorporateSqlServer opera em grupo de disponibilidade AlwaysOn com múltiplos nós.
MultiSubnetFailover=true garante roteamento correto para o nó primário ativo.
Impacto em produção: Sem essa opção, o relatório pode falhar no refresh após um
failover do banco de dados.
Correção: Na função Sql.Database do PowerQuery, adicione o parâmetro:
[MultiSubnetFailover=true] nas opções da conexão.
""",
    "S03": """
Regra S03 — CreateNavigationProperties=false obrigatório.
Contexto: Navigation Properties geram consultas adicionais desnecessárias ao banco,
aumentando o tempo de refresh e o consumo de recursos no servidor compartilhado.
Impacto em produção: Relatórios sem essa configuração consomem mais recursos do servidor
e aumentam o tempo de atualização dos dados.
Correção: Na função Sql.Database do PowerQuery, adicione:
[CreateNavigationProperties=false] nas opções da conexão.
""",
    "S04": """
Regra S04 — Sem CTEs, tabelas temporárias ou procedures no SQL.
Contexto: O ambiente cloud utiliza tabelas e views já processadas. CTEs e tabelas
temporárias executam processamento no servidor compartilhado, impactando outros clientes.
Impacto em produção: CTEs e tabelas temporárias sobrecarregam o servidor SQL compartilhado
e podem causar degradação de performance para outros relatórios em produção.
Correção: Substitua CTEs por views criadas previamente no banco de dados.
Consulte o time de DBA para criação das views necessárias.
""",
    "S05": """
Regra S05 — DirectQuery não autorizado no ambiente cloud.
Contexto: DirectQuery executa consultas ao banco a cada interação do usuário.
No ambiente cloud compartilhado, isso cria carga contínua no servidor SQL.
Impacto em produção: Alto consumo de recursos do servidor compartilhado,
degradando a performance de todos os relatórios em produção.
Correção: Mude o modo de armazenamento de DirectQuery para Import em
Modelagem > Propriedades da tabela > Modo de armazenamento.
""",
    "S06": """
Regra S06 — RangeStart e RangeEnd devem usar >= e < nas consultas.
Contexto: O padrão >= RangeStart AND < RangeEnd garante particionamento correto
sem sobreposição de dados entre períodos na atualização incremental.
Impacto em produção: Uso de > ou <= causa duplicação ou lacunas nos dados
durante a atualização incremental.
Correção: Revise a cláusula WHERE das consultas SQL e garanta:
WHERE [Data] >= RangeStart AND [Data] < RangeEnd
""",
    "I01": """
Regra I01 — Atualização incremental obrigatória em tabelas fato e históricas.
Contexto: No ambiente cloud compartilhado da Acme, o refresh completo de tabelas fato
grandes consome capacidade excessiva e pode exceder o timeout de 2 horas.
Impacto em produção: Sem atualização incremental, cada refresh recarrega todos os dados
históricos, aumentando o tempo de atualização e o consumo de capacidade cloud.
Correção: No Power BI Desktop, clique com o botão direito na tabela fato >
Atualização incremental > configure o período de armazenamento e incremento.
Os parâmetros RangeStart e RangeEnd são obrigatórios para isso funcionar.
""",
    "M01": """
Regra M01 — Medidas devem estar em tabelas dedicadas (blank query).
Contexto: Medidas em tabelas de dados violam o padrão de governança do time de BI
e dificultam auditorias, manutenção e reuso entre relatórios.
Tabelas de dados devem conter apenas colunas carregadas da fonte.
Medidas devem estar em objetos separados criados como blank query.
Impacto em produção: Misturar medidas e dados na mesma tabela aumenta a complexidade
do modelo, dificulta a identificação de problemas em auditorias futuras e impede
o reuso das medidas em outros relatórios.
Correção: Crie uma tabela blank query chamada '_Medidas' via
Inserir > Inserir dados > tabela vazia (sem dados) e mova todas as medidas
para ela via arrastar-e-soltar no painel de campos do Power BI Desktop.
""",
    "M02": """
Regra M02 — Tabelas de medidas devem ser blank query sem fonte de dados.
Contexto: Uma tabela de medidas com fonte de dados carrega dados desnecessários
aumentando o tamanho do modelo sem benefício.
Impacto em produção: Aumenta o tamanho do dataset em memória e o tempo de refresh,
consumindo capacidade cloud desnecessariamente.
Correção: Certifique-se de que a tabela de medidas foi criada via
Inserir > Inserir dados > tabela vazia, sem conexão a nenhuma fonte.
""",
    "M03": """
Regra M03 — Sem colunas calculadas em DAX.
Contexto: Colunas calculadas em DAX são computadas e armazenadas em memória para cada
linha da tabela, aumentando significativamente o consumo de RAM no engine VertiPaq.
Impacto em produção: Colunas calculadas em tabelas grandes podem triplicar o tamanho
do modelo em memória, degradando performance e excedendo limites do ambiente cloud.
Correção: Mova o cálculo para o PowerQuery (linguagem M) como coluna adicionada
na etapa de transformação, antes do carregamento.
""",
    "M04": """
Regra M04 — Sem tabelas calculadas em DAX.
Contexto: Tabelas calculadas em DAX são recomputadas a cada refresh completo
e armazenadas em memória, aumentando o consumo de recursos.
Impacto em produção: Mesmo impacto das colunas calculadas, porém em escala maior —
pode comprometer o refresh do modelo inteiro.
Correção: Substitua a tabela calculada por uma consulta PowerQuery carregando
os dados diretamente da fonte ou do dataflow corporativo.
""",
    "M05": """
Regra M05 — DISTINCTCOUNT em relação 1:N deve usar COUNTROWS na dimensão.
Contexto: DISTINCTCOUNT sobre coluna de tabela fato percorre todas as linhas da fato
para encontrar valores únicos. COUNTROWS na dimensão relacionada (que já é única)
é significativamente mais eficiente no engine VertiPaq.
Impacto em produção: Medidas com DISTINCTCOUNT em tabelas fato grandes causam
lentidão nas visualizações, especialmente em relatórios com muitos filtros simultâneos.
Correção: Substitua DISTINCTCOUNT(factTabela[coluna]) por
COUNTROWS(dimTabela) com o relacionamento ativo — o resultado é idêntico
e o desempenho pode melhorar 10x ou mais em tabelas grandes.
""",
    "C01": """
Regra C01 — Q&A (P&R) deve estar desabilitado.
Contexto: O recurso Q&A do Power BI permite que usuários façam perguntas em linguagem
natural, mas gera consultas não otimizadas ao modelo de dados e consome capacidade
do engine de forma imprevisível no ambiente cloud.
Impacto em produção: Q&A habilitado pode gerar consultas que degradam a performance
do relatório para todos os usuários simultâneos no ambiente cloud compartilhado.
Correção: No Power BI Desktop, acesse Arquivo > Opções e Configurações > Opções >
Arquivo Atual > Q&A > desmarque 'Ativar Q&A para fazer perguntas sobre seus dados'.
Após publicar, confirme no portal Power BI em Configurações do Dataset.
""",
    "C02": """
Regra C02 — Detecção automática de relacionamentos deve estar desabilitada.
Contexto: A detecção automática pode criar relacionamentos incorretos após cada refresh,
corrompendo o modelo de dados silenciosamente.
Impacto em produção: Relacionamentos incorretos causam resultados errados nas
visualizações sem exibir nenhum erro visível ao usuário.
Correção: No Power BI Desktop, acesse Arquivo > Opções e Configurações > Opções >
Arquivo Atual > Carregamento de Dados > desmarque 'Detectar novos relacionamentos
após o carregamento dos dados'.
""",
    "C03": """
Regra C03 — Auto date/time deve estar desabilitado.
Contexto: O auto date/time cria tabelas de data ocultas para cada coluna de data
no modelo, duplicando o consumo de memória e criando ambiguidade com a dimCompanyDate.
Impacto em produção: Cada coluna de data adiciona uma tabela oculta em memória,
aumentando o tamanho do modelo e o tempo de refresh.
Correção: No Power BI Desktop, acesse Arquivo > Opções e Configurações > Opções >
Arquivo Atual > Carregamento de Dados > desmarque 'Inteligência de dados temporais automática'.
""",
    "C04": """
Regra C04 — Exportação de dados pelo usuário final deve estar desabilitada.
Contexto: A exportação de dados no Power BI Cloud consome recursos de processamento
do engine e impacta a performance da capacidade cloud compartilhada da Acme.
A governança de dados corporativos da Acme determina que a exportação deve estar desabilitada.
Impacto em produção: Viola a política de governança de dados corporativos da Acme.
Correção: No Power BI Desktop, acesse Arquivo > Opções e Configurações > Opções >
Arquivo Atual > Configurações do Relatório > Exportar dados >
selecione 'Não permitir'. Após publicar, confirme no portal Power BI em
Configurações do Dataset > Exportar dados > desabilite.
""",
    "V01": """
Regra V01 — Painel de filtros deve estar oculto (não removido, apenas oculto).
Contexto: O painel de filtros oculto (ícone do olho desativado) mantém os filtros
funcionando internamente sem expor a interface ao usuário final, seguindo o padrão
visual corporativo da Acme.
Impacto em produção: Painel de filtros visível expõe a estrutura interna do relatório
e permite que usuários apliquem filtros não previstos pelo desenvolvedor.
Correção: No Power BI Desktop, acesse Exibição > Painel de filtros >
clique no ícone do olho para ocultar o painel (não remover).
""",
    "V02": """
Regra V02 — Páginas devem estar em modo 'Ajustar à largura' (Fit to Width).
Contexto: O modo Fit to Width garante que o relatório se adapte corretamente
a diferentes resoluções de tela no portal Power BI Cloud.
Impacto em produção: Páginas em outros modos podem apresentar barras de rolagem
ou conteúdo cortado em monitores com resoluções diferentes.
Correção: No Power BI Desktop, para cada página acesse
Exibição > Ajustar à página > Ajustar à largura.
""",
    "V03": """
Regra V03 — Máximo 10 visuais por página.
Contexto: Cada visual no Power BI Cloud gera uma consulta DAX independente ao engine.
Páginas com muitos visuais causam múltiplas consultas simultâneas que degradam
a performance de renderização no ambiente cloud compartilhado.
Impacto em produção: Páginas com mais de 10 visuais aumentam o tempo de carregamento
e podem causar timeouts no ambiente cloud, especialmente com múltiplos usuários simultâneos.
Correção: Consolide visuais usando tooltips, drillthrough ou páginas adicionais.
Use páginas de detalhamento para detalhar informações em vez de exibir tudo na mesma página.
""",
    "V04": """
Regra V04 — Slicers devem ter o header (opção de limpar filtros) desativado.
Contexto: O header do slicer exibe o botão 'Limpar filtros' que, quando acionado,
pode remover filtros críticos para a correta visualização dos dados.
Impacto em produção: Usuários podem inadvertidamente limpar filtros de segurança
ou contexto, visualizando dados incorretos ou em volume excessivo.
Correção: Para cada slicer, no painel de formatação acesse
Visual > Header do slicer > desative. Use Geral > Título como alternativa
para exibir o nome do filtro.
""",
    "V05": """
Regra V05 — Label de data de atualização obrigatório.
Contexto: O portal Power BI Cloud exibe o timestamp do último refresh do modelo,
mas esse timestamp reflete quando o modelo foi atualizado, não necessariamente
a data dos dados mais recentes na fonte. Um label explícito informa o usuário
sobre a data real dos dados.
Impacto em produção: Sem label de atualização, o usuário não sabe até qual data
os dados estão disponíveis, podendo tomar decisões com base em dados desatualizados.
Correção: Crie uma medida DAX chamada 'Atualizado em' com a expressão:
"Atualizado em: " & FORMAT(MAX(tabelaDeData[DataAtualizacao]), "DD/MM/YYYY HH:MM")
e adicione um visual Card exibindo essa medida em todas as páginas do relatório.
""",
    "V06": """
Regra V06 — Glossário obrigatório como página do relatório.
Contexto: Relatórios corporativos da Acme devem ter uma página de glossário explicando
os KPIs, métricas e termos utilizados, facilitando a interpretação correta pelos usuários.
Impacto em produção: Sem glossário, usuários interpretam métricas de forma incorreta,
gerando decisões equivocadas baseadas em dados mal compreendidos.
Correção: Adicione uma página chamada 'Glossário' ao relatório com uma tabela
ou texto explicando cada KPI e métrica utilizada.
""",
    "G01": """
Regra G01 — .gitignore deve conter as linhas obrigatórias do Power BI.
Contexto: Os arquivos localSettings.json e cache.abf contêm configurações locais
e cache de dados que não devem ser versionados — são específicos de cada máquina
e podem conter credenciais ou dados em cache.
Impacto em produção: Versionar esses arquivos causa conflitos entre desenvolvedores
e pode expor configurações sensíveis no repositório GitLab corporativo.
Correção: Verifique se o arquivo .gitignore na raiz do repositório contém:
**/.pbi/localSettings.json
**/.pbi/cache.abf
""",
    "G02": """
Regra G02 — Nome do projeto deve seguir o padrão 'Nome Cliente - Nome Relatório'.
Contexto: A convenção de nomenclatura facilita a identificação do relatório
no portal Power BI Cloud e no processo de deploy pelo time de BI.
Impacto em produção: Nomes fora do padrão dificultam a gestão do portfólio
de relatórios e o processo de aprovação de deploy.
Correção: Renomeie o arquivo .pbip e a pasta do projeto seguindo o padrão:
'Nome Cliente - Nome Relatório' (ex: 'Cliente - Indicadores').
""",
}


def get_rule_context(rule_id: str) -> str:
    """Retorna o contexto específico de uma regra."""
    return RULE_CONTEXT.get(rule_id, "")


def get_domain_context() -> str:
    """Retorna o contexto geral do domínio Acme."""
    return DOMAIN_CONTEXT