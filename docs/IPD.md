# IPD — Implementation Plan Document

# Projeto

Racing Game Telemetry HUB

# Objetivo

Definir a estratégia de implementação do MVP.

---

# Estratégia

O desenvolvimento seguirá uma abordagem incremental:

1. Interface
2. Sistema de Widgets
3. Overlay
4. Persistência
5. Dados simulados
6. Integração UDP
7. Refinamentos

Cada milestone deve resultar em uma aplicação executável.

---

# Milestone 1 — Fundação do Projeto

## Objetivo

Criar a estrutura base da aplicação.

## Entregáveis

- Estrutura de diretórios.
- Ambiente Python.
- Configuração PySide6.
- Janela principal.

## Arquivos

```text
main.py

ui/
 └── main_window.py
```

## Critério de Pronto

Ao executar:

```bash
python main.py
```

uma janela principal deve ser exibida.

---

# Milestone 2 — Modelo de Dados

## Objetivo

Criar contratos internos.

## Arquivos

```text
telemetry/
 └── models.py

events/
 └── event_bus.py
```

## Implementações

TelemetryData

```python
@dataclass
class TelemetryData
```

EventBus

```python
subscribe()
unsubscribe()
publish()
```

## Critério de Pronto

Evento publicado é recebido por um subscriber.

---

# Milestone 3 — Framework de Widgets

## Objetivo

Criar sistema modular.

## Arquivos

```text
widgets/
 ├── base_widget.py
 └── widget_manager.py
```

## Implementações

BaseWidget

```python
update_data()
serialize()
deserialize()
```

WidgetManager

```python
register()
create()
remove()
```

## Critério de Pronto

Widget aparece na tela.

---

# Milestone 4 — Editor Visual

## Objetivo

Permitir manipulação visual.

## Funcionalidades

- Drag and Drop
- Resize
- Seleção

## Arquivos

```text
ui/
 └── overlay_editor.py
```

## Critério de Pronto

Usuário consegue:

- mover widget
- redimensionar widget

---

# Milestone 5 — Persistência

## Objetivo

Salvar layouts.

## Arquivos

```text
layout/
 ├── models.py
 └── layout_manager.py
```

## Funcionalidades

Salvar:

```json
layout.json
```

Carregar:

```json
layout.json
```

## Critério de Pronto

Posições persistem após reiniciar.

---

# Milestone 6 — Overlay Engine

## Objetivo

Criar overlay transparente.

## Arquivos

```text
ui/
 └── overlay_window.py
```

## Funcionalidades

- Always on Top
- Frameless
- Transparent

## Critério de Pronto

Overlay aparece sobre outras aplicações.

---

# Milestone 7 — Preview Provider

## Objetivo

Simular telemetria.

## Arquivos

```text
telemetry/
 └── preview_provider.py
```

## Funcionalidades

Gerar:

```python
throttle
brake
fuel
lap_times
```

aleatórios.

## Critério de Pronto

Widgets atualizam sem jogo.

---

# Milestone 8 — Widget Brake/Throttle

## Objetivo

Primeiro widget funcional.

## Arquivos

```text
widgets/
 └── brake_widget.py
```

## Componentes

- gráfico histórico
- barra throttle
- barra brake

## Dependências

PyQtGraph

## Critério de Pronto

Atualização em 60 Hz sem travamentos.

---

# Milestone 9 — Widget Fuel

## Arquivos

```text
widgets/
 └── fuel_widget.py
```

## Componentes

- barra combustível
- combustível restante
- consumo médio
- voltas restantes

## Critério de Pronto

Dados simulados atualizam corretamente.

---

# Milestone 10 — Widget Timing

## Arquivos

```text
widgets/
 └── timing_widget.py
```

## Componentes

- current lap
- best lap
- ideal lap
- delta

## Critério de Pronto

Tempos renderizados corretamente.

---

# Milestone 11 — Integração UDP

## Objetivo

Receber telemetria real.

## Arquivos

```text
telemetry/
 ├── udp_listener.py
 ├── packet_parser.py
 └── adapters/
      └── f1_25/
```

## Funcionalidades

- socket UDP
- parser
- publicação de eventos

## Critério de Pronto

Receber pacotes do F1 25.

---

# Milestone 12 — Binding Real

## Objetivo

Conectar widgets à telemetria real.

## Critério de Pronto

Corrida completa utilizando dados reais.

---

# Milestone 13 — Hardening

## Objetivo

Preparar MVP para distribuição.

## Checklist

- tratamento de erros
- logs
- validações
- mensagens de diagnóstico
- timeout de telemetria

---

# Milestone 14 - Integracao Final

## Objetivo

Conectar e validar o fluxo completo do MVP.

## Funcionalidades

- Inicializacao integrada da interface, preview, overlay e listener UDP.
- Transicao automatica entre preview e telemetria real.
- Reconfiguracao do listener ao salvar host e porta.
- Recuperacao automatica apos timeout de telemetria.
- Diagnosticos e logs integrados.
- Documentacao de instalacao, execucao e configuracao do F1 25.

## Criterio de Pronto

- A aplicacao inicia com `python main.py`.
- Os tres widgets funcionam com preview e telemetria UDP.
- O overlay utiliza o layout persistido.
- Alteracoes de host e porta sao aplicadas sem reiniciar a aplicacao.
- Testes automatizados passam.

---

# Backlog Técnico Pós-MVP

## Prioridade Alta

- múltiplos layouts
- sistema de temas
- exportação/importação

## Prioridade Média

- suporte Automobilista 2
- suporte ACC

## Prioridade Baixa

- plugins
- marketplace
- cloud sync

---

# Ordem Recomendada de Implementação

1. Main Window
2. Event Bus
3. BaseWidget
4. WidgetManager
5. Overlay Editor
6. Persistência
7. Overlay Window
8. Preview Provider
9. Brake Widget
10. Fuel Widget
11. Timing Widget
12. UDP Listener
13. F1 Parser
14. Integração Final

---

# Definição de MVP Concluído

O MVP será considerado concluído quando:

- O usuário conseguir configurar widgets visualmente.
- O layout for salvo localmente.
- O overlay aparecer sobre o F1 25.
- Os três widgets forem alimentados por telemetria real.
- Uma corrida completa puder ser realizada sem falhas críticas.
