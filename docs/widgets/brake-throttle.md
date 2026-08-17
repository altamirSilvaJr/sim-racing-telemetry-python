# Widget: Brake / Throttle

## Objetivo

Mostrar o uso de acelerador e freio em tempo real, com grafico historico e barras verticais. Opcionalmente exibe LEDs de RPM, marcha com aro de RPM, sugestao de marcha, volante e velocidade para aproximar o visual de HUDs como o do iRacing.

## Simuladores Suportados

- F1 25: sim
- Le Mans Ultimate: sim
- iRacing: sim

## Dados Necessarios

- `TelemetryData.throttle`: valor normalizado `0..1`.
- `TelemetryData.brake`: valor normalizado `0..1`.
- `TelemetryData.gear`: marcha atual.
- `TelemetryData.suggested_gear`: sugestao de marcha quando disponivel.
- `TelemetryData.rpm_warning_percent`: porcentagem de alerta de RPM.
- `TelemetryData.steering` ou `steering_angle_degrees`: rotacao do volante.
- `TelemetryData.speed_kph`: velocidade.

## Regras De Negocio

- Acelerador e freio devem ser clampados para `0..1`.
- O preview deve usar ondas suaves, com acelerador alto quando freio esta baixo e vice-versa.
- O volante deve respeitar o sentido correto por simulador.
- LEDs de RPM devem usar a mesma regra visual do widget Gear / RPM / Speed: acendem das extremidades para o centro e piscam na faixa de troca.
- A marcha deve usar aro de RPM e badge de sugestao quando houver diferenca entre marcha atual e sugerida.
- Componentes opcionais nao devem comprimir o grafico de forma ilegivel; o widget pode ter largura dinamica.

## Personalizacao

- Fundo, opacidade, texto e contorno.
- Cores e espessura das linhas.
- Exibir/ocultar acelerador, freio, grafico, LEDs de RPM, marcha, volante e velocidade.
- Tamanho do componente e largura da coluna de cada parte.
- Cores das faixas de RPM.
- Tamanho dos LEDs, espacamento entre LEDs, altura da linha e margem interna da faixa.

## Arquivos Relacionados

- `widgets/brake_widget.py`
- `telemetry/models.py`
- `telemetry/adapters/f1_25/parser.py`
- `telemetry/adapters/lmu/adapter.py`
- `telemetry/adapters/iracing/adapter.py`
