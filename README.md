# Racing Game Telemetry HUB

Overlay de telemetria para simuladores de corrida desenvolvido com Python,
PySide6 e PyQtGraph. O HUB permite selecionar o simulador, ativar widgets em
preview para editar posicao/tamanho e usar o overlay ao vivo enquanto o jogo
envia dados.

## Jogos Compativeis

| Simulador | Fonte de dados | Status |
| --- | --- | --- |
| F1 25 | UDP Telemetry 2025 | Suportado |
| Le Mans Ultimate | Shared memory oficial e API local do jogo | Suportado |
| iRacing | Shared memory via `pyirsdk` | Suportado |

## Requisitos

- Windows
- Python 3.13+
- Dependencias de `requirements.txt`
- Jogo compativel instalado e executando

## Instalacao

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Execucao

```powershell
.venv\Scripts\python main.py
```

## Como Usar

1. Abra o jogo desejado.
2. Execute o HUB.
3. Escolha o simulador pelos icones da coluna esquerda.
4. Marque os widgets que deseja usar.
5. Use `Preview` para posicionar, redimensionar e personalizar sem depender do
   jogo.
6. Use `Enable` para iniciar o overlay ao vivo.
7. Use `Save layout` para salvar posicao, tamanho, visibilidade, lock e
   personalizacao por simulador.

Com o overlay visivel, arraste os widgets destravados diretamente pela tela. O
canto inferior direito redimensiona o widget na diagonal, mantendo proporcao. O
botao `Lock` impede movimento acidental e deixa o widget transparente ao mouse.

## Configuracao por Jogo

### F1 25

No jogo, configure:

```text
UDP Telemetry: On
UDP IP Address: 127.0.0.1
UDP Port: 20777
UDP Format: 2025
Your Telemetry: Public
```

Host e porta podem ser alterados no HUB. `Save layout` salva tambem a
configuracao do listener UDP.

### Le Mans Ultimate

O HUB le a shared memory oficial do jogo. Abra uma sessao no LMU e ative o
overlay ao vivo. Alguns widgets tambem aproveitam dados da API local do jogo
quando ela esta disponivel.

### iRacing

O HUB usa `pyirsdk` para ler a shared memory do iRacing. Abra o simulador e
entre em uma sessao antes de ativar o overlay ao vivo.

Observacao: no iRacing, temperatura e desgaste dos pneus expostos pelo SDK nao
sao atualizados continuamente durante a pilotagem em todos os contextos; muitas
leituras refletem dados de box/garage.

## Fluxo do Overlay

- `Preview` mostra os widgets ativos com dados simulados para edicao.
- `Enable` aguarda dados reais do jogo e mostra os widgets apenas quando ha
  telemetria de sessao ativa.
- Apos dez segundos sem novos dados, o overlay ao vivo e ocultado.
- Quando o fluxo de dados retorna, os widgets aparecem automaticamente.

## Widgets Disponiveis

| Widget | F1 25 | LMU | iRacing |
| --- | :---: | :---: | :---: |
| Brake / Throttle | Sim | Sim | Sim |
| Fuel | Sim | Sim | Sim |
| Timing | Sim | Sim | Sim |
| Laps Comparison | Sim | Sim | Sim |
| Phantom Lap | Nao | Sim | Nao |
| Gear / RPM / Speed | Sim | Sim | Nao |
| Standings | Sim | Sim | Sim |
| Relatives | Sim | Sim | Sim |
| Tyres / Damage | Sim | Sim | Sim |
| Track Map | Sim | Sim | Sim |
| Weather | Sim | Sim | Sim |
| Race Flag | Sim | Nao | Nao |
| System Clock | Sim | Sim | Sim |
| ERS | Sim | Nao | Nao |
| DRS | Sim | Nao | Sim |

## Galeria dos Widgets

### Brake / Throttle

Historico de acelerador e freio, barras verticais, marcha, volante, velocidade
e LEDs de RPM.

![Brake / Throttle](docs/assets/widgets/brake-throttle.png)

### Fuel

Combustivel restante, consumo medio e estimativa de voltas.

![Fuel](docs/assets/widgets/fuel.png)

### Timing

Delta, volta atual, volta anterior, melhor volta e setores.

![Timing](docs/assets/widgets/timing.png)

### Laps Comparison

Tabela de voltas do jogador com setores, melhor volta e volta ideal.

![Laps Comparison](docs/assets/widgets/laps-comparison.png)

### Phantom Lap

Compara a volta atual com uma volta fantasma gravada, incluindo acelerador,
freio, velocidade, angulo do volante e marcha.

![Phantom Lap](docs/assets/widgets/phantom-lap.png)

### Gear / RPM / Speed

Marcha, velocidade, RPM, arco progressivo, LEDs e sugestao de marcha quando
disponivel.

![Gear / RPM / Speed](docs/assets/widgets/gear-rpm-speed.png)

### Standings

Classificacao com posicao, piloto, pneus, carro, gaps, voltas, comparativos,
pit stops e penalidades.

![Standings](docs/assets/widgets/standings.png)

### Relatives

Carros mais proximos fisicamente, com posicao, nome e gap temporal.

![Relatives](docs/assets/widgets/relatives.png)

### Tyres / Damage

Temperatura, condicao dos pneus e representacao visual de danos quando o jogo
fornece essas informacoes.

![Tyres / Damage](docs/assets/widgets/tyres-damage.png)

### Track Map

Mapa construido a partir da telemetria da pista, posicao dos carros e destaque
por categoria.

![Track Map](docs/assets/widgets/track-map.png)

### Weather

Condicao do clima, ar, pista, chuva, vento e previsao quando disponivel.

![Weather](docs/assets/widgets/weather.png)

### Race Flag

Bandeira ativa da corrida com texto e cor correspondente.

![Race Flag](docs/assets/widgets/race-flag.png)

### System Clock

Hora local do sistema em formato compacto.

![System Clock](docs/assets/widgets/system-clock.png)

### ERS

Carga da bateria, modo de entrega/recuperacao e alerta visual.

![ERS](docs/assets/widgets/ers.png)

### DRS

Estado do DRS: indisponivel, disponivel ou ativo.

![DRS](docs/assets/widgets/drs.png)

## Personalizacao

O botao `Edit` abre as opcoes visuais de cada widget. Todos os widgets permitem
alterar fundo, opacidade, cor do texto e visibilidade do contorno. Alguns
widgets possuem opcoes especificas, como colunas do Standings, quantidade de
linhas no Relatives, cores de RPM, unidade de temperatura e cores do Track Map.

## Diagnostico

Logs rotativos sao gravados em:

```text
logs/racing_game_hub.log
```

Se o combustivel do F1 25 chegar zerado repetidamente, confira se `Your
Telemetry` esta configurado como `Public`.

## Testes

```powershell
.venv\Scripts\python -B -m unittest discover -s tests -v
```
