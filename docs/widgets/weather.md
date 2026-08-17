# Widget: Weather

## Objetivo

Mostrar condicao climatica, temperaturas de ar e pista, chuva, pista molhada, vento e previsao curta.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.weather`.
- `WeatherData.condition`.
- `WeatherData.air_temp_c`.
- `WeatherData.track_temp_c`.
- `WeatherData.rain_intensity_percent`.
- `WeatherData.precipitation_percent`.
- `WeatherData.track_wetness_percent`.
- `WeatherData.wind_speed_mps`.
- `WeatherData.wind_direction_degrees`.
- `WeatherData.forecast`.

## Regras De Negocio

- Usar `precipitation_percent` quando disponivel; caso contrario usar `rain_intensity_percent`.
- Vento deve mostrar direcao em graus e velocidade em km/h.
- `WeatherDeclaredWet` do iRacing nao significa pista molhada; e apenas permissao/regra de pneus de chuva.
- Valores ausentes devem renderizar como `--` ou ficar ocultos sem quebrar o layout.
- A linha de vento deve ter espaco proprio para evitar sobreposicao com o rotulo.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cor de destaque.
- Exibir/ocultar previsao.

## Arquivos Relacionados

- `widgets/weather_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/source.py`
- `telemetry/adapters/iracing/adapter.py`

