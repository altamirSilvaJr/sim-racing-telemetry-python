# Widget: Nome Do Widget

## Objetivo

Descreva o que o widget mostra e qual problema resolve para o piloto.

## Simuladores Suportados

- F1 25: sim/nao/parcial
- Le Mans Ultimate: sim/nao/parcial
- iRacing: sim/nao/parcial

## Dados Necessarios

- Campo do `TelemetryData` ou submodelo usado.
- Unidade esperada.
- Valor padrao quando indisponivel.

## Regras De Negocio

- Regras de ordenacao, calculo, cor, destaque e fallback.
- Regras diferentes por tipo de sessao.
- Como lidar com dados ausentes.

## Personalizacao

- Opcoes comuns: fundo, opacidade, texto, contorno.
- Opcoes especificas do widget.

## Notas Por Simulador

### F1 25

- Observacoes do parser UDP.

### Le Mans Ultimate

- Observacoes de shared memory/API local.

### iRacing

- Observacoes do `pyirsdk`.

## Arquivos Relacionados

- `widgets/...`
- `telemetry/models.py`
- `telemetry/adapters/...`
- `tests/...`

