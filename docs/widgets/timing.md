# Widget: Timing

## Objetivo

Mostrar delta contra a melhor volta, volta atual, volta anterior, melhor volta e setores.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.current_lap_time`.
- `TelemetryData.previous_lap_time`.
- `TelemetryData.best_lap_time`.
- `TelemetryData.delta_to_ideal`.
- `TelemetryData.current_sector_times`.
- `TelemetryData.completed_sectors`.
- `TelemetryData.personal_best_sector_times`.
- `TelemetryData.session_best_sector_times`.

## Regras De Negocio

- Delta verde indica ganho; vermelho indica perda.
- Setor incompleto usa cor padrao.
- Setor completo fica vermelho se pior que o melhor pessoal, verde se melhor pessoal e roxo se melhor da sessao.
- Ao fechar a volta, manter os setores por cerca de 10 segundos antes de iniciar exibicao da nova volta.
- O widget deve ser redimensionavel mesmo quando o circulo do delta extrapola o retangulo principal.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cores de delta positivo/negativo.

## Arquivos Relacionados

- `widgets/timing_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`

