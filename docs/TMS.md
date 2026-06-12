# TMS — Telemetry Mapping Specification

## Produto

Racing Game Telemetry HUB

## Simulador

F1 25

## Objetivo

Definir o mapeamento entre os pacotes UDP do F1 25 e o modelo interno utilizado pelo Racing Game Telemetry HUB.

---

# Modelo Canônico

```python
from dataclasses import dataclass

@dataclass
class TelemetryData:
    timestamp: float

    throttle: float
    brake: float

    fuel_remaining: float
    fuel_remaining_laps: float

    fuel_per_lap: float
    estimated_laps: float

    current_lap_time: float
    best_lap_time: float
    ideal_lap_time: float

    delta_to_ideal: float
```

---

# Pacotes Utilizados pelo MVP

| Pacote | Utilização |
|----------|----------|
| Car Telemetry | Aceleração e Freio |
| Car Status | Combustível |
| Lap Data | Tempos |
| Session | Dados auxiliares para cálculos |

---

# Widget Brake / Throttle

## Origem

Packet:

```text
Car Telemetry Packet
```

## Mapeamento

| Campo Interno | Campo UDP |
|---------------|------------|
| throttle | m_throttle |
| brake | m_brake |

## Transformação

```python
throttle = float(m_throttle)
brake = float(m_brake)
```

## Widget Consumidor

```text
BrakeThrottleWidget
```

---

# Widget Fuel

## Origem

Packet:

```text
Car Status Packet
```

## Mapeamento

| Campo Interno | Campo UDP |
|---------------|------------|
| fuel_remaining | m_fuelInTank |
| fuel_remaining_laps | m_fuelRemainingLaps |

## Transformação

```python
fuel_remaining = m_fuelInTank
fuel_remaining_laps = m_fuelRemainingLaps
```

## Consumo Médio por Volta

Não existe campo nativo utilizado pelo MVP.

Deverá ser calculado:

```python
fuel_per_lap =
    média_consumo_últimas_3_voltas
```

## Voltas Restantes

Prioridade:

```python
if fuel_remaining_laps > 0:
    estimated_laps = fuel_remaining_laps
else:
    estimated_laps = fuel_remaining / fuel_per_lap
```

## Widget Consumidor

```text
FuelWidget
```

---

# Widget Timing

## Origem

Packet:

```text
Lap Data Packet
```

## Mapeamento

| Campo Interno | Origem |
|---------------|---------|
| current_lap_time | Lap Data |
| best_lap_time | Lap Data |
| ideal_lap_time | Calculado |
| delta_to_ideal | Calculado |

## Volta Ideal

Caso não exista valor nativo:

```python
ideal_lap_time =
    best_sector_1 +
    best_sector_2 +
    best_sector_3
```

## Delta

```python
delta_to_ideal =
    current_lap_time -
    ideal_lap_time
```

## Widget Consumidor

```text
TimingWidget
```

---

# Consolidation Layer

## Objetivo

Consolidar dados recebidos de múltiplos pacotes UDP.

```python
class CurrentTelemetryState:
    pass
```

## Atualizações

### Car Telemetry Packet

Atualiza:

```python
throttle
brake
```

### Car Status Packet

Atualiza:

```python
fuel_remaining
fuel_remaining_laps
```

### Lap Data Packet

Atualiza:

```python
current_lap_time
best_lap_time
```

### Session Packet

Atualiza:

```python
dados auxiliares
```

---

# Evento Interno

## Nome

```python
telemetry.updated
```

## Payload

```python
TelemetryData
```

## Exemplo

```python
event_bus.publish(
    "telemetry.updated",
    telemetry_data
)
```

---

# Frequência de Atualização

Configurável pelo usuário:

```text
30 Hz
60 Hz
```

---

# Regras de Negócio

## Throttle

```python
0.0 <= throttle <= 1.0
```

## Brake

```python
0.0 <= brake <= 1.0
```

## Fuel Remaining

Exibição:

```python
round(fuel_remaining, 1)
```

## Fuel Per Lap

```python
fuel_per_lap =
    média das últimas 3 voltas
```

## Estimated Laps

```python
estimated_laps =
    fuel_remaining /
    fuel_per_lap
```

Proteção:

```python
if fuel_per_lap <= 0:
    estimated_laps = 0
```

## Delta

```python
delta_to_ideal =
    current_lap_time -
    ideal_lap_time
```

---

# Tratamento de Erros

## Pacote Desconhecido

```python
ignorar
```

Log:

```python
DEBUG
```

---

## Campo Ausente

```python
manter último valor válido
```

---

## Perda de Telemetria

Estado:

```python
WAITING_FOR_DATA
```

Timeout:

```python
3 segundos
```

Overlay permanece visível.

---

# Restrições do F1 25

Quando a opção:

```text
Your Telemetry = Restricted
```

estiver habilitada, alguns campos serão enviados zerados.

Impacta diretamente:

```python
m_fuelInTank
m_fuelRemainingLaps
```

O sistema deverá detectar essa condição e exibir aviso ao usuário.

---

# Configuração Padrão do MVP

```json
{
  "udp_host": "127.0.0.1",
  "udp_port": 20777,
  "refresh_rate": 60,
  "game": "f1_25"
}
```

---

# Status

Version: 1.0

State: Ready for Implementation