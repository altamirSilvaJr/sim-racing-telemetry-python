# Widget: Relatives

## Objetivo

Mostrar carros proximos ao jogador por proximidade na pista, nao pela classificacao.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.relatives`.
- `RelativeEntry.position`.
- `RelativeEntry.driver_name`.
- `RelativeEntry.time_to_player`.
- `RelativeEntry.lap_difference`.
- `RelativeEntry.is_player`.

## Regras De Negocio

- Ordenar por proximidade ao jogador.
- Mostrar pilotos a frente e atras conforme configuracao do usuario.
- Gap deve ser exibido em tempo, nao em metros.
- Em corrida, usar cores para indicar carros voltas a frente ou atras.
- Fora de corrida, nao destacar volta a frente/atras, pois a informacao tende a nao ter valor pratico.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Quantidade de linhas a frente e atras.
- Casas decimais do gap.
- Cores para voltas a frente/atras.
- Tamanho e cores dos itens.

## Arquivos Relacionados

- `widgets/relatives_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`

