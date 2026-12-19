# Widgets

Esta pasta documenta o contrato funcional dos widgets do Racing Game Telemetry HUB.

O objetivo e facilitar manutencao, contribuicoes open source e futuras alteracoes feitas por LLMs. Cada widget deve depender apenas do modelo normalizado em `telemetry/models.py`, nunca diretamente de um simulador especifico.

## Fluxo De Dados

```text
Simulador -> Source/Reader -> Adapter/Parser -> TelemetryData -> Widget
```

- `Source/Reader`: captura dados brutos do jogo.
- `Adapter/Parser`: converte dados brutos para os modelos canonicos.
- `TelemetryData`: contrato central consumido pelos widgets.
- `Widget`: renderiza e permite customizacao, sem conhecer detalhes de SDK, UDP ou shared memory.

## Simuladores

- `f1_25`: F1 25 via UDP.
- `lmu`: Le Mans Ultimate via shared memory e APIs auxiliares locais.
- `iracing`: iRacing via `pyirsdk`.

## Widgets Disponiveis

| Widget | Arquivo |
| --- | --- |
| Brake / Throttle | [brake-throttle.md](brake-throttle.md) |
| DRS | [drs.md](drs.md) |
| ERS | [ers.md](ers.md) |
| Fuel | [fuel.md](fuel.md) |
| Gear / RPM / Speed | [gear-rpm-speed.md](gear-rpm-speed.md) |
| Laps Comparison | [laps-comparison.md](laps-comparison.md) |
| Phantom Lap | [phantom-lap.md](phantom-lap.md) |
| Race Flag | [race-flag.md](race-flag.md) |
| Relatives | [relatives.md](relatives.md) |
| Standings | [standings.md](standings.md) |
| System Clock | [system-clock.md](system-clock.md) |
| Timing | [timing.md](timing.md) |
| Track Map | [track-map.md](track-map.md) |
| Tyres / Damage | [tyres-damage.md](tyres-damage.md) |
| Weather | [weather.md](weather.md) |

## Como Adicionar Suporte A Um Simulador

1. Identifique quais campos do simulador existem para o widget desejado.
2. Converta esses campos para `TelemetryData` ou para um dos submodelos canonicos.
3. Registre o widget como disponivel para o simulador em `ui/main_window.py`.
4. Adicione testes no adapter/parser e, quando necessario, no widget.
5. Atualize o arquivo Markdown do widget com notas do novo simulador.

## Convencoes

- Use segundos para tempos.
- Use quilometros por hora para velocidade exibida.
- Use litros ou unidade informada pelo simulador para combustivel.
- Use porcentagem em escala `0..100`.
- Use `math.nan` quando um dado numerico nao estiver disponivel.
- Widgets devem continuar renderizando com dados ausentes.
