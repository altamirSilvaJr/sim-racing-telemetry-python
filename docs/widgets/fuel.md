# Widget: Fuel

## Objetivo

Mostrar combustivel restante, consumo medio e estimativa de voltas restantes.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.fuel_remaining`.
- `TelemetryData.fuel_capacity`.
- `TelemetryData.fuel_unit`.
- `TelemetryData.fuel_per_lap`.
- `TelemetryData.fuel_remaining_laps` ou `estimated_laps`.

## Regras De Negocio

- A barra usa a proporcao entre combustivel restante e capacidade.
- Quando o simulador nao fornece voltas restantes diretamente, calcular com consumo medio recente.
- Se nao houver consumo confiavel, exibir valor vazio ou zero seguro.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cor da barra de combustivel.

## Arquivos Relacionados

- `widgets/fuel_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/strategy.py`
- `telemetry/adapters/iracing/adapter.py`

