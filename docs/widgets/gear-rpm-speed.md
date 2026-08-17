# Widget: Gear / RPM / Speed

## Objetivo

Mostrar marcha atual, velocidade, RPM, LEDs de troca de marcha e sugestao de marcha.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: parcial

## Dados Necessarios

- `TelemetryData.gear`.
- `TelemetryData.speed_kph`.
- `TelemetryData.engine_rpm`.
- `TelemetryData.rpm_warning_percent`.
- `TelemetryData.suggested_gear`.

## Regras De Negocio

- O aro ao redor da marcha preenche conforme RPM aumenta.
- Cor de RPM deve evoluir de verde para amarelo e vermelho.
- Ao atingir faixa de troca, aro e LEDs piscam.
- LEDs devem acender simultaneamente das extremidades para o centro.
- Sugestao de marcha aparece no espaco inferior direito do aro: verde para subir marcha, vermelho para reduzir.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cores das faixas de RPM.

## Arquivos Relacionados

- `widgets/gear_rpm_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`

