# Widget: Race Flag

## Objetivo

Mostrar eventos de bandeira com imagem e rotulo.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: nao
- iRacing: nao

## Dados Necessarios

- `TelemetryData.race_flag`.
- `RaceFlagData.kind`.
- Imagens em `images/flags/`.

## Regras De Negocio

- Exibir somente quando houver evento ativo.
- Mostrar imagem da bandeira e retangulo com contorno.
- Texto e contorno devem usar cor representativa da bandeira.
- Para bandeiras multicoloridas, priorizar a cor mais importante para o evento.
- Se o simulador expuser um evento sem imagem correspondente, documentar e adicionar fallback visual.

## Personalizacao

- Fundo, opacidade, texto e contorno.

## Arquivos Relacionados

- `widgets/race_flag_widget.py`
- `telemetry/models.py`
- `images/flags/`
- `telemetry/adapters/f1_25/parser.py`

