# Widget: Tyres / Damage

## Objetivo

Mostrar temperatura e desgaste dos pneus, alem de danos visuais no carro.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: nao

## Dados Necessarios

- `TelemetryData.car_condition`.
- `CarConditionData.tyres`.
- `TyreCondition.temperature_c`.
- `TyreCondition.wear_percent`.
- `TyreCondition.is_flat`.
- `TyreCondition.is_detached`.
- `CarConditionData.vehicle_style`.
- `CarConditionData.body_damage_zones`.
- Campos de asa quando o simulador expuser carro formula.

## Regras De Negocio

- Pneus frios, ideais e quentes devem usar degradacao de cor por temperatura.
- A disposicao numerica deve acompanhar a orientacao visual do carro.
- Textos devem escalar proporcionalmente ao redimensionamento do widget.
- Para LMU, `mDentSeverity` representa lataria ao redor do carro; nao usar esses oito valores como suspensao.
- Para carros turismo/prototipo, desenhar uma silhueta simples com segmentos que correspondem aos danos de lataria.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Unidade de temperatura: Celsius ou Fahrenheit.

## Arquivos Relacionados

- `widgets/tyres_damage_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/reader.py`
- `telemetry/adapters/lmu/adapter.py`

