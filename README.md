# Racing Game Telemetry HUB

Overlay de telemetria para F1 25 desenvolvido com Python, PySide6 e
PyQtGraph.

## Requisitos

- Windows
- Python 3.13+
- F1 25 com telemetria UDP habilitada

## Instalacao

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Execucao

```powershell
.venv\Scripts\python main.py
```

## Configuracao do F1 25

```text
UDP Telemetry: On
UDP IP Address: 127.0.0.1
UDP Port: 20777
UDP Format: 2025
Your Telemetry: Public
```

Host e porta podem ser alterados na aplicacao. `Save Layout` salva o
layout e reaplica a configuracao do listener UDP.

## Fluxo

1. `Enable Preview` abre os widgets ativos com dados simulados para edicao.
2. `Enable Live Overlay` aguarda a telemetria do jogo e mostra os widgets
   apenas enquanto dados reais estiverem chegando.
3. Apos dez segundos sem novos dados, o overlay ao vivo e ocultado e o
   estado muda para `WAITING_FOR_DATA`.
4. Um novo pacote restaura automaticamente o estado ao vivo e os widgets.

Os ultimos valores sao preservados durante uma interrupcao, mas os widgets
ficam ocultos ate o fluxo de dados retornar.
O modo de preview simulado atualiza a 20 Hz para facilitar a leitura e o
ajuste visual dos widgets.

## Widgets

- Brake / Throttle com historico em tempo real.
- Fuel com quantidade restante, consumo medio e voltas estimadas.
- Timing com volta atual, volta anterior, melhor volta e comparacao.
- Gear / RPM / Speed com marcha, velocidade, RPM, arco progressivo e LEDs
  de troca sincronizados com o warning do jogo.
- Timing horizontal com delta versus melhor volta, volta atual, volta
  anterior e melhor volta.
- Standings com classificacao, composto dos pneus, logos das equipes, gaps,
  melhores voltas, comparativo das tres ultimas voltas e ultima parada nos
  boxes, alem de recortes configuraveis do lider e da posicao do jogador.
- Relatives com os carros fisicamente mais proximos a frente e atras do
  jogador, independentemente da classificacao, e destaque para diferencas
  de volta.
- Tyres / Damage com temperatura interna e desgaste individual dos pneus,
  unidade Celsius ou Fahrenheit e danos independentes das asas dianteiras
  e traseira.
- Race Flags com bandeiras verde, azul, amarela, vermelha e quadriculada,
  alem dos estados de Safety Car e Virtual Safety Car. No modo live, o
  widget aparece apenas enquanto houver um estado de bandeira ativo.
- System Clock com a hora local atualizada a cada segundo em um painel
  compacto com formato de capsula.
- ERS com carga em tres niveis, porcentagem, modo de entrega ou recuperacao
  e alerta piscante quando a bateria esta vazia.

Com o overlay habilitado, arraste os widgets destravados diretamente pela
tela. O canto inferior direito permite redimensiona-los diagonalmente,
mantendo a proporcao entre largura e altura. O botao `Lock` de cada item
impede movimentos acidentais e deixa aquele widget transparente ao mouse.
Posicao, tamanho, visibilidade, lock e resolucao sao persistidos em
`config/layout.json`.

O botao `Edit` abre a personalizacao visual do widget. Todos permitem
alterar fundo, opacidade e texto. Brake / Throttle tambem permite configurar
cores e espessura das linhas; Fuel permite alterar a cor da barra; Timing
permite definir as cores dos deltas positivo e negativo. As alteracoes sao
visualizadas imediatamente e persistidas por `Save Layout`.
Gear / RPM / Speed permite configurar as cores das faixas baixa, media e
de warning do RPM.
Standings permite escolher as colunas opcionais, incluindo comparativos e
parada nos boxes, as cores de destaque e quantas linhas aparecem abaixo do
lider e ao redor do jogador. Posicao e carro permanecem sempre visiveis.
Relatives permite escolher entre um e cinco carros a frente e atras, alem
das cores usadas para carros uma ou mais voltas atras ou a frente.
Tyres / Damage permite alternar a exibicao de temperatura entre Celsius e
Fahrenheit.
Todos os widgets permitem ocultar o contorno pela janela de edicao.

## Diagnostico

Logs rotativos sao gravados em:

```text
logs/racing_game_hub.log
```

Se o combustivel chegar zerado repetidamente, confira se `Your Telemetry`
esta configurado como `Public`.

## Testes

```powershell
.venv\Scripts\python -B -m unittest discover -s tests -v
```
