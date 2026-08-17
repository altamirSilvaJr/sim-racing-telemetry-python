# Widget: Laps Comparison

## Objetivo

Comparar voltas completadas do jogador para analise de consistencia e volta ideal.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.previous_lap_time`.
- `TelemetryData.previous_lap_number`.
- `TelemetryData.current_sector_times`.
- `TelemetryData.completed_sectors`.
- `TelemetryData.standings.session_name`.
- `TelemetryData.track_map.game`, `track_name`, `session_id`.

## Regras De Negocio

- Registrar apenas voltas completadas com os tres setores validos.
- Nao duplicar volta mantida na tela por alguns segundos.
- Melhor setor de cada coluna deve ser roxo.
- Melhor volta deve ser roxa.
- Rodape mostra volta ideal: soma dos melhores setores do jogador.
- No iRacing, alguns circuitos podem expor splits extras; o tempo oficial da volta deve ser a fonte de verdade e os tres setores exibidos devem ser reconciliados com ele.
- A primeira volta valida apos a volta de saida deve ser contabilizada quando o simulador fornecer o numero da volta anterior.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cor dos melhores valores.
- Quantidade de voltas visiveis, minimo 3 e maximo 10.

## Arquivos Relacionados

- `widgets/laps_comparison_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`

