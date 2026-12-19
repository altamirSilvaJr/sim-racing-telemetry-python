# Widget: Standings

## Objetivo

Mostrar a classificacao da sessao com piloto, equipe/carro, pneu, gap, voltas, pits, penalidades e comparacao de voltas contra o jogador.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.standings`.
- `StandingsData.session_name`, `category`, `car_count`, voltas ou tempo restante.
- `StandingEntry.position`, `driver_name`, `team_name`, `gap_to_ahead`.
- `StandingEntry.fastest_lap_time`, `last_lap_time`.
- `StandingEntry.tyre_compound`.
- `StandingEntry.lap_deltas_to_player`.
- Campos de pit stop e penalidade quando disponiveis.

## Regras De Negocio

- Em `RACE`, ordenar pela classificacao/posicao da corrida.
- Em `PRACTICE` e `QUALIFY`, ordenar por melhor volta; pilotos sem volta valida ficam no fim.
- Em multiclass, separar a visualizacao em uma tabela por classe.
- A classe do jogador usa as regras normais de linhas abaixo do lider e ao
  redor do jogador.
- As outras classes mostram apenas os primeiros colocados de cada classe,
  conforme quantidade configurada pelo usuario.
- Melhor volta da sessao deve ser destacada em roxo.
- Ultima volta que tambem e melhor pessoal deve ser destacada em verde.
- Colunas L-1/L-2/L-3 mostram diferenca entre a volta do piloto e a volta do jogador na mesma volta completada; verde quando o jogador foi mais rapido, vermelho quando foi mais lento.
- Corridas por tempo devem mostrar tempo restante e estimativa de voltas.
- Posicao e piloto/carro sao colunas obrigatorias.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Colunas visiveis.
- Numero de linhas.
- Linhas acima/abaixo do jogador.
- Numero de primeiros colocados exibidos nas outras classes.
- Largura de linhas, colunas e tamanho dos itens por coluna.

## Notas Por Simulador

### Le Mans Ultimate

- Deve incluir carros de todas as classes no standings, mas separados por
  classe.
- Pode ter corrida por tempo com estimativa de voltas restantes.

### iRacing

- Em practice/qualify, posicao fisica nao deve guiar a tabela.
- Pneus podem nao existir em todas as categorias.

## Arquivos Relacionados

- `widgets/standings_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`
