# AGENTS.md

## Projeto

Racing Game Telemetry HUB

## Objetivo

Implementar um overlay de telemetria para simuladores de corrida utilizando Python, PySide6 e PyQtGraph.

Toda implementação deve seguir os documentos contidos em:

docs/PRD.md
docs/HLD.md
docs/LLD.md
docs/TMS.md
docs/IPD.md

## Regras

- Não adicionar dependências sem justificativa.
- Utilizar Python 3.13+.
- Utilizar PySide6 para toda a interface.
- Utilizar PyQtGraph para gráficos.
- Manter arquitetura desacoplada.
- Widgets não devem conhecer implementações específicas do F1.
- Seguir o plano definido no IPD.

## Ordem de Implementação

1. Main Window
2. Event Bus
3. BaseWidget
4. Overlay Window
5. Widget Manager
6. Preview Provider
7. Brake Widget
8. Overlay Editor
9. Persistência
10. Fuel Widget
11. Timing Widget
12. UDP Listener
13. F1 Parser
14. Integração Final

## Critério de Entrega

Cada milestone deve resultar em uma aplicação executável.

Antes de iniciar a próxima milestone:

- código deve compilar
- testes existentes devem passar
- documentação deve ser atualizada quando necessário