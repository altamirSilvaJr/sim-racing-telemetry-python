# HLD — Racing Game Telemetry HUB

## Objetivo

Definir a arquitetura técnica de alto nível do Racing Game Telemetry HUB.

---

# Visão Arquitetural

```text
+------------------------------------------------------+
|                    Racing Game HUB                   |
+------------------------------------------------------+

             +------------------------+
             |     Main Application    |
             +------------------------+
                        |
                        |
        +---------------+---------------+
        |                               |
        v                               v

+-------------------+      +------------------------+
| Configuration UI  |      |    Overlay Engine      |
+-------------------+      +------------------------+
        |                               |
        |                               |
        v                               v

+-------------------+      +------------------------+
| Layout Manager    |      |    Widget Manager      |
+-------------------+      +------------------------+
                                        |
                                        |
                   +--------------------+--------------------+
                   |                    |                    |
                   v                    v                    v

            +-----------+       +-----------+       +-----------+
            | Brake HUD |       | Fuel HUD  |       | Time HUD  |
            +-----------+       +-----------+       +-----------+

                                        ^
                                        |
                                        |

                         +---------------------------+
                         |   Telemetry Service       |
                         +---------------------------+
                                        |
                                        |
                                        v

                           +----------------------+
                           | F1 25 UDP Adapter    |
                           +----------------------+
```

---

# Stack Tecnológica

## Linguagem

Python 3.13+

## Interface

PySide6

Motivos:

* Excelente integração com Windows.
* Overlay transparente.
* Drag-and-drop.
* Redimensionamento de widgets.
* Boa manutenção.

## Gráficos

PyQtGraph

Motivos:

* Excelente performance em atualização contínua.
* Suporte nativo a gráficos em tempo real.
* Integração direta com Qt.

## Persistência

JSON

Exemplo:

layout.json

```json
{
  "game": "f1_25",
  "widgets": [
    {
      "id": "fuel",
      "x": 150,
      "y": 200,
      "width": 300,
      "height": 150
    }
  ]
}
```

---

# Estrutura de Diretórios

```text
racing-game-hub/

├── app/
│
├── ui/
│   ├── main_window.py
│   ├── overlay_window.py
│   └── widgets/
│
├── telemetry/
│   ├── service.py
│   ├── packet_parser.py
│   └── adapters/
│       └── f1_25/
│
├── widgets/
│   ├── base_widget.py
│   ├── brake_widget.py
│   ├── fuel_widget.py
│   └── time_widget.py
│
├── layout/
│   ├── layout_manager.py
│   └── models.py
│
├── config/
│   ├── settings.py
│   └── storage.py
│
├── assets/
│
├── docs/
│   └── F1_25_UDP_Specification.pdf
│
└── main.py
```

---

# Componentes

## Telemetry Service

Responsável por:

* Receber pacotes UDP.
* Encaminhar para parser.
* Publicar eventos para widgets.

Interface:

```python
telemetry_service.subscribe(widget)
```

---

## F1 25 Adapter

Responsável por:

* Conhecer o protocolo UDP do F1 25.
* Converter pacotes em objetos internos.

Exemplo:

```python
TelemetryData(
    throttle=0.75,
    brake=0.10,
    fuel=12.4,
    lap_time="1:23.456"
)
```

---

## Widget Manager

Responsável por:

* Registrar widgets.
* Criar widgets ativos.
* Atualizar widgets.

Interface:

```python
widget_manager.register()
widget_manager.update()
```

---

## Layout Manager

Responsável por:

* Salvar layout.
* Carregar layout.
* Restaurar posições.

Formato:

JSON local.

---

# Modelo de Widgets

Todos os widgets deverão herdar de uma classe base.

```python
class BaseWidget(QWidget):

    def update_data(self, telemetry):
        pass

    def save_state(self):
        pass

    def load_state(self):
        pass
```

---

# Widget de Aceleração/Freio

## Dados consumidos

```python
throttle
brake
```

## Componentes

* Gráfico de linha histórico.
* Barra de aceleração.
* Barra de frenagem.

## Taxa

30 Hz ou 60 Hz.

---

# Widget de Combustível

## Dados consumidos

```python
fuel_remaining
fuel_per_lap
estimated_laps
```

## Componentes

* Barra de combustível.
* Texto combustível restante.
* Consumo médio.
* Estimativa de voltas.

---

# Widget de Tempos

## Dados consumidos

```python
current_lap
best_lap
ideal_lap
delta
```

## Componentes

* Volta atual.
* Melhor volta.
* Volta ideal.
* Delta.

---

# Overlay Engine

## Características

Janela:

* Sem bordas.
* Transparente.
* Sempre no topo.
* Click-through durante a corrida.

Configuração Qt:

```python
Qt.WindowStaysOnTopHint

Qt.FramelessWindowHint

Qt.WA_TranslucentBackground
```

---

# Fluxo de Execução

1. Aplicação inicia.
2. Layout salvo é carregado.
3. Usuário configura widgets.
4. Telemetry Service inicia.
5. UDP Listener aguarda dados.
6. Jogo inicia.
7. Pacotes UDP chegam.
8. Adapter converte dados.
9. Widget Manager distribui atualização.
10. Overlay renderiza widgets.

---

# Estratégia de Expansão

## Novo jogo

Criar:

```text
telemetry/adapters/

└── automobilista2/
└── iracing/
└── acc/
```

Sem necessidade de alterar widgets.

---

# Decisões Arquiteturais

## Decisão 1

Widgets não conhecem o jogo.

Motivo:

Separação entre visualização e telemetria.

## Decisão 2

Utilizar eventos internos.

Motivo:

Baixo acoplamento.

## Decisão 3

Persistência em JSON.

Motivo:

Simplicidade para MVP.

## Decisão 4

Overlay e configuração compartilhando o mesmo processo.

Motivo:

Redução da complexidade inicial.

---

# Riscos Técnicos

* Overlay transparente em diferentes modos de tela cheia.
* Variações na implementação UDP do F1 25.
* Atualizações muito frequentes consumindo CPU.
* Necessidade futura de múltiplos monitores.

---

# Roadmap Pós-MVP

v1.1

* Múltiplos layouts
* Temas

v1.2

* Suporte a Automobilista 2

v1.3

* Suporte a Assetto Corsa Competizione

v2.0

* Sistema de plugins
* Marketplace de widgets
* Compartilhamento de layouts
