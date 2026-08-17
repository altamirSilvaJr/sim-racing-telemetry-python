# Main Window

Este documento descreve a tela inicial do Racing Game Telemetry HUB.

O objetivo e registrar o contrato visual e funcional da janela principal para facilitar manutencao, contribuicoes open source e alteracoes futuras feitas por LLMs.

## Objetivo

A tela inicial permite:

- escolher o simulador ativo;
- ver apenas os widgets suportados pelo simulador escolhido;
- ativar/desativar widgets;
- abrir a edicao de cada widget;
- bloquear/desbloquear movimentacao dos widgets no overlay;
- iniciar preview;
- iniciar overlay com telemetria real;
- salvar configuracoes/layout.

## Estrutura Visual

A tela e dividida em tres areas:

```text
Main content
  Left column: simulator icons
  Right column: widget cards

Footer
  Preview / Enable / Save layout
```

## Coluna Esquerda: Simuladores

Substitui o seletor visual em formato de combo box.

Regras:

- Mostrar icones dos simuladores em ordem alfabetica pelo nome exibido.
- Usar espacamento minimo de 10 px entre icones.
- A largura da coluna deve seguir a largura dos icones.
- O simulador selecionado deve ficar destacado.
- Simuladores nao selecionados devem receber opacidade reduzida.

Simuladores atuais:

- F1 25
- iRacing
- Le Mans Ultimate

Assets:

- `images/games-icon/f1_25.png`
- `images/games-icon/iracing.png`
- `images/games-icon/le_mans_ultimate.png`

Observacao de implementacao:

- O `QComboBox` antigo pode continuar existindo internamente como estado oculto para preservar compatibilidade com selecao, testes e persistencia.
- A interacao visual principal deve ser feita pelos botoes com icone.

## Coluna Direita: Widgets

Mostra os widgets disponiveis para o simulador ativo.

Regras:

- Usar grid de 3 colunas.
- Cada card representa um widget.
- Cada card deve conter:
  - nome/ativacao do widget no topo;
  - botao de edicao;
  - botao de lock.
- Cards devem usar fundo padrao/transparente e apenas contorno.
- O grid deve refluir quando widgets indisponiveis forem ocultados.
- A altura da janela deve comportar todos os widgets visiveis sem sobreposicao.

Disponibilidade:

- A lista de widgets por simulador fica em `AVAILABLE_WIDGETS_BY_GAME`.
- Widgets indisponiveis para o jogo selecionado devem ficar ocultos na tela principal e no overlay.

## Rodape

Fica abaixo das colunas principais.

Botoes:

- `Enable Preview`: mostra widgets ativos com dados simulados.
- `Enable Live Overlay`: mostra widgets com dados reais do simulador selecionado.
- `Save Layout`: persiste posicao, tamanho, visibilidade, lock e customizacao dos widgets.

Regras:

- Preview e live overlay sao mutuamente exclusivos.
- Ao trocar de simulador, a tela deve reaplicar disponibilidade dos widgets e layout salvo daquele simulador.
- Layout deve ser salvo por simulador.

## Dados Persistidos

O layout usa:

- `layout.LayoutFile`
- `layout.SimulatorLayout`
- `layout.WidgetLayout`

Cada simulador pode ter:

- geometria de widgets;
- visibilidade;
- lock;
- customizacao;
- configuracao de UDP quando aplicavel.

## Arquivos Relacionados

- `ui/main_window.py`
- `ui/overlay_window.py`
- `ui/widget_customization_dialog.py`
- `layout/`
- `images/games-icon/`
- `docs/widgets/`
- `tests/test_simulator_selection.py`
- `tests/test_direct_overlay.py`

## Representação visual da janela

```
|--------------------------------------------------------------------------------------------------
|  ---------------     |   ---------------------   ---------------------   ---------------------   |
|  |F1 icon      |     |   |      Widget 1     |   |      Widget 2     |   |      Widget 3     |   |
|  ---------------     |   |    Edit | lock    |   |    Edit | lock    |   |    Edit | lock    |   |
|  ---------------     |   ---------------------   ---------------------   ---------------------   |
|  |IRacing icon |     |                                                                           |
|  ---------------     |   ---------------------   ---------------------   ---------------------   |
|  ---------------     |   |      Widget 4     |   |      Widget 5     |   |      Widget 6     |   |
|  |LMU icon     |     |   |    Edit | lock    |   |    Edit | lock    |   |    Edit | lock    |   |
|  ---------------     |   ---------------------   ---------------------   ---------------------   |
|                      |                                                                           |
|                      |              ---------------------   ---------------------                |
|                      |              |      Widget 4     |   |      Widget 5     |                |
|                      |              |    Edit | lock    |   |    Edit | lock    |                |
|                      |              ---------------------   ---------------------                |
|--------------------------------------------------------------------------------------------------|
|                                 ----------  ---------- ---------------                           |
|                                 |Preview |  | Enable | | Save layout |                           |
|                                 ----------  ---------- ---------------                           |
----------------------------------------------------------------------------------------------------
```