# LLD — Racing Game Telemetry HUB

# Objetivo

Definir os detalhes de implementação do MVP do Racing Game Telemetry HUB.

---

# Modelo de Dados

## TelemetryData

Modelo canônico utilizado internamente.

Todos os adaptadores de jogos deverão converter seus dados para este formato.

```python
from dataclasses import dataclass

@dataclass
class TelemetryData:
    timestamp: float

    throttle: float
    brake: float

    fuel_remaining: float
    fuel_per_lap: float
    estimated_laps: float

    current_lap_time: str
    best_lap_time: str
    ideal_lap_time: str
    delta_to_ideal: float
```

---

# Fluxo de Dados

```text
UDP Packet
    |
    v

F1PacketParser
    |
    v

TelemetryData
    |
    v

TelemetryEventBus
    |
    +--------------------+
    |                    |
    v                    v

FuelWidget      BrakeWidget
    |
    v

Overlay Render
```

---

# Event Bus

## Objetivo

Desacoplar widgets da origem dos dados.

---

## Evento Principal

```python
class TelemetryUpdated:
    telemetry: TelemetryData
```

---

## Interface

```python
event_bus.subscribe(
    event_name="telemetry.updated",
    callback=widget.update_data
)
```

---

## Publicação

```python
event_bus.publish(
    "telemetry.updated",
    telemetry
)
```

---

# Widget Base

## Classe Abstrata

```python
class BaseWidget(QWidget):

    widget_id: str

    def update_data(
        self,
        telemetry: TelemetryData
    ):
        raise NotImplementedError

    def serialize(self):
        raise NotImplementedError

    def deserialize(self):
        raise NotImplementedError
```

---

# Widget de Aceleração/Freio

## Identificador

```python
brake_throttle_widget
```

---

## Dados Consumidos

```python
telemetry.throttle
telemetry.brake
```

---

## Estrutura Visual

```text
+------------------------------------+
|                                    |
|                                    |
|     Histórico dos últimos N s      |
|                                    |
|                                    |
+----------------+-------------------+
| THROTTLE       | BRAKE             |
| 75%            | 10%               |
| ████████       | █                 |
+----------------+-------------------+
```

---

## Buffer Interno

```python
MAX_POINTS = 300

throttle_history = deque(maxlen=MAX_POINTS)

brake_history = deque(maxlen=MAX_POINTS)
```

---

# Widget de Combustível

## Identificador

```python
fuel_widget
```

---

## Dados Consumidos

```python
fuel_remaining
fuel_per_lap
estimated_laps
```

---

## Estrutura Visual

```text
+--------------------------------+
| Fuel                           |
|                                |
| ████████████████░░░░░░░░░░░░   |
|                                |
| Remaining: 12.4 kg             |
| Avg/Lap: 1.8 kg                |
| Laps Left: 6.9                 |
+--------------------------------+
```

---

# Widget de Tempos

## Identificador

```python
time_widget
```

---

## Estrutura Visual

```text
+--------------------------------+
| Current Lap  1:23.451          |
| Best Lap     1:22.800          |
| Ideal Lap    1:22.300          |
| Delta        +0.651            |
+--------------------------------+
```

---

# Layout Model

## WidgetLayout

```python
@dataclass
class WidgetLayout:
    widget_id: str

    x: int
    y: int

    width: int
    height: int

    visible: bool
```

---

## LayoutFile

```python
@dataclass
class LayoutFile:
    game: str
    widgets: list[WidgetLayout]
```

---

# Persistência

## Arquivo

```text
config/layout.json
```

---

## Exemplo

```json
{
  "game": "f1_25",
  "refresh_rate": 60,
  "udp_host": "127.0.0.1",
  "udp_port": 20777,
  "widgets": [
    {
      "widget_id": "fuel_widget",
      "x": 100,
      "y": 200,
      "width": 350,
      "height": 180,
      "visible": true
    }
  ]
}
```

---

# UDP Listener

## Responsabilidades

* Abrir socket UDP.
* Receber pacotes.
* Encaminhar para parser.

---

## Interface

```python
listener.start()

listener.stop()
```

---

# Parser do F1 25

## Responsabilidades

* Interpretar pacotes UDP.
* Extrair informações necessárias para o MVP.
* Produzir TelemetryData.

---

## Pacotes Utilizados no MVP

### Car Telemetry

Origem:

* Throttle
* Brake

---

### Car Status

Origem:

* Fuel Remaining

---

### Lap Data

Origem:

* Current Lap
* Best Lap
* Delta

---

### Session Data

Origem:

* Informações necessárias para cálculo complementar.

---

# Preview Provider

## Objetivo

Fornecer dados simulados para o editor.

---

## Interface

```python
preview_provider.start()

preview_provider.stop()
```

---

## Exemplo

```python
TelemetryData(
    timestamp=time.time(),
    throttle=random.uniform(0, 1),
    brake=random.uniform(0, 1),
    fuel_remaining=12.4,
    fuel_per_lap=1.8,
    estimated_laps=6.8,
    current_lap_time="1:23.451",
    best_lap_time="1:22.800",
    ideal_lap_time="1:22.300",
    delta_to_ideal=0.651
)
```

---

# Tela Principal

## Wireframe

```text
+------------------------------------------------------+
| Racing Game Telemetry HUB                            |
+------------------------------------------------------+

 Game:

 [ F1 25 ▼ ]

--------------------------------------------------------

 Widgets

 [x] Brake / Throttle
 [x] Fuel
 [x] Timing

--------------------------------------------------------

 UDP Configuration

 Host:

 [127.0.0.1]

 Port:

 [20777]

--------------------------------------------------------

 Overlay Preview

 +---------------------------------------------+
 |                                             |
 |    Fuel Widget                              |
 |                                             |
 +---------------------------------------------+

                 +-------------+
                 | Timing      |
                 +-------------+

--------------------------------------------------------

 [ Enable Preview ]

 [ Save Layout ]
```

---

# Overlay Window

## Wireframe

```text
+------------------------------------------------------+

      Fuel Widget

                        Timing Widget


 Brake Widget

+------------------------------------------------------+
```

---

# Critérios de Aceitação

## Widget de Combustível

* Atualiza em tempo real.
* Pode ser movido.
* Pode ser redimensionado.
* Persiste após reiniciar aplicação.

---

## Widget de Tempos

* Atualiza sem travamentos.
* Exibe valores corretos.

---

## Widget de Aceleração/Freio

* Histórico atualiza continuamente.
* Barras representam valor atual.
* Não apresenta flickering visual.

---

# Dívida Técnica Aceita para MVP

* Apenas um layout.
* Apenas Windows.
* Sem sistema de plugins.
* Sem múltiplos monitores.
* Sem compartilhamento de layouts.
* Sem temas.
* Sem suporte a outros jogos.
