# Widget: System Clock

## Objetivo

Mostrar a hora do sistema para jogadores em tela cheia.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- Hora local do sistema.
- Nao depende de telemetria do jogo.

## Regras De Negocio

- Renderizar em formato de capsula com laterais totalmente arredondadas.
- Deve seguir cores e estilo geral dos overlays.
- Deve continuar funcionando mesmo sem fluxo de telemetria.

## Personalizacao

- Fundo, opacidade, texto e contorno.

## Arquivos Relacionados

- `widgets/system_clock_widget.py`

