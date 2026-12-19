# Widget: Phantom Lap

## Objetivo

Comparar a volta atual do jogador com uma volta de referencia gravada e
compartilhavel.

## Simuladores Suportados

- F1 25: nao
- Le Mans Ultimate: sim
- iRacing: nao

## Dados Necessarios

- `TelemetryData.throttle`.
- `TelemetryData.brake`.
- `TelemetryData.speed_kph`.
- `TelemetryData.steering_angle_degrees`.
- `TelemetryData.gear`.
- `TelemetryData.track_map`.
- `TrackMapData.game`.
- `TrackMapData.track_name`.
- `TrackMapData.session_id`.
- `TrackMapData.lap_number`.
- `TrackMapData.lap_valid`.
- `TrackMapData.track_length`.
- `TrackMapVehicle.lap_distance` do jogador.

## Regras De Negocio

- A volta fantasma e uma lista de amostras indexadas por progresso e tempo da
  volta.
- Cada amostra contem tempo, acelerador, freio, velocidade, angulo do volante e
  marcha.
- No LMU, a primeira volta valida com amostras suficientes pode ser salva
  automaticamente como referencia.
- Voltas invalidas nao devem sobrescrever a referencia.
- Dados de preview podem alimentar o widget visualmente, mas nao devem ser
  salvos.
- O arquivo salvo deve ser JSON para facilitar compartilhamento entre usuarios.
- A chave inicial de armazenamento e composta por jogo e nome da pista.
- Neutro transitorio durante trocas de marcha deve ser ignorado quando a marcha
  anterior for maior que primeira, evitando quedas visuais artificiais no
  grafico.

## Visual

- O widget possui dois graficos.
- Os titulos dos graficos ficam acima da area de desenho.
- Grafico superior: acelerador e freio.
- Grafico inferior: velocidade e marcha.
- A referencia e desenhada na volta completa, com cores mais claras.
- A volta atual e desenhada da linha de chegada ate o progresso atual do
  jogador.
- No grafico superior, o eixo Y representa 0% a 100% de pedal.
- No grafico inferior, a velocidade usa escala fixa de 0 a 350 km/h.
- As marchas sao desenhadas como linha em degraus: neutro na linha inferior,
  primeira marcha na linha acima, e assim por diante.
- Um cursor vertical acompanha o progresso atual na volta.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cores de acelerador, freio, velocidade, marcha e cursor.
- Largura dos graficos, aplicada igualmente aos dois graficos.
- Habilitar/desabilitar salvamento automatico da volta de referencia.

## Arquivos Relacionados

- `widgets/phantom_lap_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/lmu/adapter.py`
- `config/phantom_laps/`
