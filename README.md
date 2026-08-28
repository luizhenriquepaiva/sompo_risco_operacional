# Sompo Seguros — Análise de Risco Operacional (Sprint 3)

**Turma:** 1TIAPZ
**Equipe CopIAndo:**
- Matheus Guerra dos Santos — RM: 572694
- Luiz Henrique de Paiva Alves Pinto — RM: 572177
- Victor Hugo Mielle Bernardes da Silva — RM: 571138
- Thomas Ribeiro de Holanda — RM: 570446
- Matheus Rodrigues de Carvalho Pedro — RM: 571106

## 1. Objetivo

Este projeto é a evolução, em Python "puro" (fora do notebook), da análise de risco
operacional construída nas Sprints 1 e 2. Nesta Sprint 3, o foco passa a ser a
**disciplina de Python estruturando o backend inicial do sistema**: um pipeline
modular que recebe dados, valida, processa, aplica o motor de risco (construído
nas sprints anteriores) e gera saídas interpretáveis — prontas para evoluir, em
sprints futuras, para uma API ou aplicação web.

## 2. Por que sair do notebook?

Na Sprint 2, todo o código vivia em um único notebook Colab. Isso é ótimo para
exploração de dados, mas não representa um "backend": não há separação de
responsabilidades, não há reuso de funções entre execuções, e não há como
simular a chegada de dados dinâmicos de forma organizada. Por isso, nesta
sprint o projeto foi reestruturado como um pacote Python convencional, com
módulos especializados e um `main.py` que orquestra o fluxo de ponta a ponta.

## 3. Arquitetura do projeto

```
sompo_risco_operacional/
├── main.py                  # ponto de entrada: orquestra o fluxo principal
├── testar_cenarios.py       # validação funcional do MVP (cenários de teste)
├── src/
│   ├── entrada.py           # ingestão de CSVs + simulação de sensores/API
│   ├── validacao.py         # validação de campos obrigatórios e faixas de valores
│   ├── processamento.py     # limpeza, integração das bases e feature engineering
│   ├── risco.py             # motor de risco: score, classificação, alertas, recomendações
│   └── saida.py              # relatórios em console, CSV e gráficos
├── relatorios/               # gerado automaticamente ao rodar o sistema
│   ├── base_risco_operacional.csv
│   ├── registros_rejeitados.csv  # só é gerado se alguma linha for rejeitada na validação
│   └── graficos/
│       ├── classificacao_risco.png
│       ├── distribuicao_score_total.png
│       └── score_medio_por_regiao.png
└── requirements.txt
```

O fluxo principal segue exatamente as três etapas pedidas no enunciado —
**entrada → processamento → saída** — com a validação e o motor de risco
posicionados explicitamente dentro desse fluxo:

```
ENTRADA (CSV + sensores simulados)
        │
        ▼
VALIDAÇÃO (campos obrigatórios, faixas de valores, duplicidade)
        │
        ▼
PROCESSAMENTO (limpeza, merge das bases, feature engineering)
        │
        ▼
MOTOR DE RISCO (score operacional/ambiental, classificação, alertas, recomendações)
        │
        ▼
SAÍDA (console, CSV, gráficos)
```

## 4. Como executar

### Pré-requisitos

```bash
pip install -r requirements.txt
```

### Execução padrão

```bash
python main.py
```

Por padrão, o sistema tenta ler as três bases históricas (operacional,
histórico de incidentes e ambiental) diretamente do GitHub, publicadas na
Sprint 2. Sobre essa base "real", ele simula uma leitura de sensores/API para
cada equipamento (vibração, temperatura do motor, chuva na última hora etc.),
representando uma integração dinâmica com o campo.

### Modo offline (sem internet)

```bash
python main.py --offline
```

Gera uma base sintética localmente com a mesma estrutura de colunas das
bases reais, para que o sistema nunca pare de funcionar por falta de rede —
útil também para testes automatizados.

### Reprodutibilidade da simulação de sensores

```bash
python main.py --seed 42
```

Sem `--seed`, cada execução simula leituras de sensores diferentes (útil para
mostrar o sistema reagindo dinamicamente). Com `--seed`, os valores simulados
são sempre os mesmos, o que ajuda a explicar um resultado específico em
apresentação.

### Validação funcional do MVP

```bash
python testar_cenarios.py
```

Executa dois testes: (1) três cenários (equipamento de baixo, médio e alto
risco) com as variáveis montadas manualmente, confirmando que o motor de
risco classifica cada um como esperado; e (2) um teste ponta a ponta real,
que roda `main.executar_pipeline()` completo (entrada → validação →
processamento → motor de risco) em modo offline e verifica que a base final
não fica vazia nem com `NaN` em `score_total`/`classificacao_risco`. O script
termina com código de saída 0 (sucesso) ou 1 (falha em algum dos testes).

## 5. Detalhamento dos módulos

### `src/entrada.py`
- `carregar_bases_historicas()`: lê as três bases CSV do GitHub; se a rede
  falhar, cai automaticamente para dados simulados localmente.
- `simular_leitura_sensores()`: gera leituras de telemetria/ambiente por
  equipamento (vibração, temperatura do motor, chuva na última hora, vento,
  status do sensor), representando a integração com sensores/API pedida no
  enunciado.

### `src/validacao.py`
- `validar_dataframe()`: verifica campos obrigatórios, faixas de valores
  plausíveis (ex.: `idade_maquina_anos` entre 0 e 60 — convertido com
  `pd.to_numeric` antes de comparar, para aceitar valores numéricos que
  cheguem como texto sem quebrar), domínio de categorias válidas (ex.:
  `tipo_operacao`, `manutencao_em_dia`) e duplicidade de `id_equipamento`.
  Linhas problemáticas são separadas com o motivo da rejeição, em vez de
  simplesmente descartadas.
- `validar_conjunto_de_bases()`: aplica a validação em todas as bases do
  pipeline de uma vez e retorna `(bases_validas, df_rejeitados)` — os
  rejeitados de todas as bases concatenados, com uma coluna `base_origem`
  para rastreabilidade.

### `src/processamento.py`
- `tratar_nulos()` / `padronizar_textos()`: reaproveitam a lógica de limpeza
  da Sprint 2 (mediana para numéricos, moda para categóricos, texto em
  minúsculas).
- `definir_regiao()`: deriva a região a partir da latitude.
- `preparar_base_ambiental_por_regiao()`: agrega a base ambiental diária por
  região e calcula o índice de risco ambiental regional normalizado.
- `consolidar_bases()`: uni operacional + histórico + ambiental + sensores em
  uma única base analítica. Regiões sem correspondência na base ambiental (ou
  equipamentos sem leitura de sensor) podem deixar colunas em `NaN` após os
  merges; por isso a função chama `tratar_nulos()` novamente ao final.
- `engenharia_de_atributos()`: cria `frequencia_incidentes`,
  `perfil_maquina`, `exposicao_agua`, `teve_incidente`.

### `src/risco.py`
- `calcular_score_operacional()` / `calcular_score_ambiental()`: reaproveitam
  os pesos definidos na Sprint 2 e somam uma componente vinda dos sensores
  (vibração, temperatura do motor, chuva na última hora, vento).
- `classificar_risco()`: classifica o `score_total` em `baixo` (< 40),
  `medio` (40–54,9) ou `alto` (≥ 55). Se `score_total` vier `NaN` (ex.:
  equipamento cuja região não teve nenhuma leitura ambiental correspondente),
  retorna `indeterminado` em vez de cair silenciosamente em `alto`.
- `gerar_alertas()`: gera alertas automáticos legíveis (ex.: "Vibração acima
  do normal — possível falha mecânica").
- `gerar_recomendacao()`: gera recomendações de mitigação por equipamento.
- `aplicar_motor_de_risco()`: aplica tudo isso de uma vez sobre o DataFrame
  consolidado.

### `src/saida.py`
- `exibir_resumo_console()`: imprime um resumo legível no terminal.
- `exportar_csv()`: exporta a base final para `relatorios/base_risco_operacional.csv`.
- `gerar_graficos()`: salva três gráficos em `relatorios/graficos/` —
  distribuição por classificação de risco, distribuição do score total e
  score médio por região.

## 6. Requisitos técnicos atendidos

| Requisito | Onde está |
|---|---|
| Uso de funções para modularizar todo o fluxo | Todo o sistema é dividido em funções modularizadas dentro de `src/`, orquestradas por `main.py` (as de `risco.py` e `processamento.py` são puras; as de `entrada.py` e `saida.py` têm efeitos colaterais propositais de leitura, impressão e gravação) |
| Uso de estruturas condicionais para validação, classificação e alertas | `validacao.py` (validação), `risco.py` (`classificar_risco`, `gerar_alertas`, `gerar_recomendacao`) |
| Uso de pandas para processamento e organização dos dados | `processamento.py` e `risco.py` (merge, groupby, apply, agregações) |
| Organização em etapas claras de entrada, processamento e saída | `main.py` segue as 5 etapas comentadas explicitamente (entrada → validação → processamento → motor de risco → saída) |
| Documentação / README detalhado | Este arquivo |

## 7. Limitações conhecidas

- A base ambiental simulada localmente (modo `--offline`) é sintética e não
  reflete padrões climáticos reais — serve apenas para manter o sistema
  funcional sem internet e para testes.
- Os pesos do score (`PESOS_SCORE` em `risco.py`) foram herdados/adaptados da
  Sprint 2 e são regras de negócio simplificadas para fins didáticos, não um
  modelo estatístico calibrado.
- A simulação de sensores é aleatória por padrão; para uma demonstração
  determinística, usar sempre `--seed`.
- Assim como observado na Sprint 2, a classe `alto` tende a ter menos
  exemplos que `baixo`/`medio`; em uma aplicação real com Machine Learning,
  valeria avaliar técnicas de balanceamento antes de treinar um modelo
  preditivo final.
- O índice de risco ambiental regional (`indice_risco_ambiental_regional`,
  em `processamento.py`) é uma simplificação consciente: todas as variáveis
  climáticas normalizadas entram com peso igual na média, sem um sistema de
  pesos configurável por variável.
- `definir_regiao()` deriva a região só a partir da latitude, como regra
  simplificada de propósito didático — não usa longitude nem geolocalização
  real.

## 8. Próximos passos sugeridos

- Expor o pipeline como uma API (ex.: FastAPI), reaproveitando os módulos de
  `src/` sem alterações.
- Persistir os resultados em um banco de dados em vez de apenas CSV.
- Trocar a simulação de sensores por uma integração real com dispositivos
  IoT ou uma API meteorológica.
