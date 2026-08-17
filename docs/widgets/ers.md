# Widget: ERS

## Objetivo

Mostrar carga do ERS e modo atual.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: nao
- iRacing: nao

## Dados Necessarios

- `TelemetryData.ers_charge_percent`.
- `TelemetryData.ers_mode`.

## Regras De Negocio

- Desenhar bateria vertical com tres barras.
- Tres barras: verde.
- Duas barras: amarelo.
- Uma barra: vermelho.
- Zero porcento: icone pisca ate recuperar carga minima.
- Contorno da bateria deve usar a mesma cor das barras internas.

## Personalizacao

- Fundo, opacidade, texto e contorno.

## Arquivos Relacionados

- `widgets/ers_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`

