# Widget: Track Map

## Objetivo

Desenhar o mapa da pista a partir da telemetria e mostrar posicao dos carros.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.track_map`.
- `TrackMapData.game`.
- `TrackMapData.track_name`.
- `TrackMapData.session_id`.
- `TrackMapData.lap_number`.
- `TrackMapData.lap_valid`.
- `TrackMapData.track_length`.
- `TrackMapData.vehicles`.
- `TrackMapVehicle.lap_distance`.
- `TrackMapVehicle.world_x` e `world_y` quando disponiveis.

## Regras De Negocio

- Quando nao houver mapa salvo, pode exibir modo circular temporario ate completar uma volta valida.
- Salvar mapa apenas ao completar volta valida.
- Uma pista pode ter multiplos tracados; chave de armazenamento deve considerar jogo, pista e variante/sessao quando necessario.
- Se ja houver mapa salvo, carregar o desenho completo ao entrar na pista.
- Reescrita opcional deve ocorrer apenas ao completar uma volta valida e, se configurado, apenas quando for volta mais rapida que a anterior usada para gravar o mapa.
- Carros podem ser coloridos por categoria em simuladores multiclass.
- Contorno pode indicar carros voltas a frente ou atras.
- O nome da pista nao deve se sobrepor ao desenho.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Mostrar/ocultar nome da pista.
- Cor do tracado.
- Cor do jogador.
- Cores de contorno para voltas a frente/atras.
- Tamanho dos circulos dos carros.
- Continuar desenhando ou travar apos volta valida.

## Arquivos Relacionados

- `widgets/track_map_widget.py`
- `telemetry/models.py`
- `config/track_maps/`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`

