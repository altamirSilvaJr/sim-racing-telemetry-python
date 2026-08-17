# Widget: DRS

## Objetivo

Mostrar estado do DRS em carros de formula.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: nao
- iRacing: parcial, apenas carros/sessoes com DRS

## Dados Necessarios

- `TelemetryData.drs`.
- `DrsData.state`: `unavailable`, `available` ou `active`.
- `DrsData.supported`.

## Regras De Negocio

- Cinza quando DRS nao esta disponivel.
- Verde quando pode ser ativado.
- Amarelo quando esta ativo.
- Se `supported` for falso, o widget deve ficar invisivel/sem destaque.
- Visual deve ser apenas circulo sem preenchimento com letras `DRS`; contorno e texto usam a mesma cor.

## Personalizacao

- Fundo, opacidade, texto e contorno comuns podem existir, mas o visual principal nao usa caixa de fundo.

## Arquivos Relacionados

- `widgets/drs_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/iracing/adapter.py`

