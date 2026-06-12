# PRD — Racing Game Telemetry HUB

## Informações Gerais

**Produto:** Racing Game Telemetry HUB

**Objetivo:**
Desenvolver uma aplicação em Python capaz de exibir overlays de telemetria padronizados para simuladores de corrida, permitindo que usuários mantenham uma experiência visual consistente entre diferentes jogos.

**Público-alvo:**

* Jogadores casuais de simuladores de corrida.
* Criadores de conteúdo.

---

# Visão Geral

O Racing Game Telemetry HUB é uma aplicação desenvolvida em Python que fornece um sistema de overlay de telemetria unificado para simuladores de corrida.

O principal problema que a solução busca resolver é a inconsistência da experiência visual entre diferentes jogos. Atualmente, cada simulador possui sua própria implementação de HUD, telemetria e overlays, exigindo que os jogadores se adaptem a interfaces distintas sempre que trocam de jogo.

A proposta do produto é criar uma camada de apresentação padronizada, moderna e altamente configurável, permitindo que os usuários mantenham a mesma experiência visual independentemente do simulador utilizado.

A primeira versão terá suporte ao F1 25, sendo projetada desde o início para possibilitar expansão futura para outros simuladores.

O overlay será exibido em tempo real sobre o jogo, consumindo os dados de telemetria disponibilizados pelo simulador e apresentando-os através de widgets independentes e configuráveis.

## Diferenciais

* Interface moderna e consistente.
* Código aberto.
* Arquitetura preparada para múltiplos jogos.
* Sistema modular de widgets.
* Configuração visual através de interface gráfica.
* Personalização do posicionamento dos componentes na tela.
* Experiência uniforme entre diferentes simuladores suportados.

---

# Escopo

## In Scope (MVP)

* Integração com F1 25.
* Overlay exibido sobre o jogo em tempo real.
* Interface gráfica para configuração do layout.
* Posicionamento livre dos widgets via drag-and-drop.
* Redimensionamento de widgets.
* Persistência local do layout.
* Sistema modular de widgets.
* Widget de aceleração/freio.
* Widget de combustível.
* Widget de tempos.
* Atualização em tempo real.
* Preview visual dos widgets.

## Out of Scope (MVP)

* Suporte a outros simuladores.
* Sincronização em nuvem.
* Marketplace de widgets.
* Aplicativo mobile.
* Compartilhamento de layouts.
* Sistema de plugins de terceiros.
* Integração com plataformas de streaming.
* Biblioteca pública de layouts.

---

# Personas

## Piloto Casual

### Objetivos

* Melhorar a visualização das informações durante a corrida.
* Utilizar um layout moderno e organizado.
* Configurar o overlay de forma simples.

### Dores

* Interfaces inconsistentes entre simuladores.
* HUDs pouco personalizáveis.
* Ferramentas complexas.

---

## Criador de Conteúdo

### Objetivos

* Melhorar a aparência visual de transmissões e vídeos.
* Organizar melhor as informações exibidas.
* Manter identidade visual consistente.

### Dores

* Overlays nativos pouco atrativos.
* Necessidade de adaptar layouts para diferentes jogos.

---

# Requisitos Funcionais

## RF-01 — Integração com Telemetria

Consumir dados de telemetria do F1 25 em tempo real.

## RF-02 — Overlay em Tempo Real

Exibir widgets sobre o jogo durante a sessão.

## RF-03 — Editor Visual

Permitir:

* Adicionar widgets.
* Remover widgets.
* Mover widgets.
* Redimensionar widgets.
* Visualizar alterações em tempo real.

## RF-04 — Persistência

Salvar automaticamente o layout localmente.

## RF-05 — Sistema Modular

Implementar widgets de forma independente.

## RF-06 — Widget de Aceleração/Freio

Exibir:

* Gráfico de linha com histórico recente.
* Barra de aceleração.
* Barra de frenagem.

## RF-07 — Widget de Combustível

Exibir:

* Combustível restante.
* Consumo médio por volta.
* Estimativa de voltas restantes.
* Indicador visual em gráfico de barras.

## RF-08 — Widget de Tempos

Exibir:

* Tempo da volta atual.
* Melhor volta.
* Volta ideal.
* Delta para a volta ideal.

## RF-09 — Atualização em Tempo Real

Atualizar todos os widgets continuamente.

## RF-10 — Sistema de Preview

Permitir configuração dos widgets utilizando dados simulados sem necessidade do jogo estar em execução.

---

# Requisitos Não Funcionais

## RNF-01 — Plataforma

Compatibilidade inicial com Windows.

## RNF-02 — Tecnologias

* Python
* PySide6
* PyQtGraph

## RNF-03 — Taxa de Atualização

Configuração pelo usuário:

* 30 Hz
* 60 Hz

## RNF-04 — Responsividade

Captura, processamento e renderização devem operar de forma desacoplada.

## RNF-05 — Impacto no Jogo

O overlay não deverá causar degradação perceptível da experiência de jogo.

## RNF-06 — Persistência

Restaurar automaticamente a configuração salva.

## RNF-07 — Usabilidade

Não exigir edição manual de arquivos.

## RNF-08 — Extensibilidade

Permitir suporte futuro a novos widgets e simuladores.

---

# Fluxo de Usuário

1. Abrir o Racing Game Telemetry HUB.
2. Selecionar o jogo.
3. Selecionar widgets através de checkboxes.
4. Visualizar previews.
5. Arrastar e redimensionar widgets.
6. Configurar parâmetros de conexão.
7. Ativar/desativar preview.
8. Iniciar o jogo.
9. Aplicação detecta telemetria.
10. Overlay aparece automaticamente.
11. Widgets são atualizados em tempo real.

---

# Métricas de Sucesso

## MS-01 — Estabilidade

Operar durante uma corrida completa sem falhas.

## MS-02 — Aceitação da Comunidade

Receber feedback positivo dos usuários.

## MS-03 — Validação da Proposta

Usuários demonstrarem preferência pela experiência oferecida pelo overlay.

---

# Anexos e Observações

## Dependências

* Python
* PySide6
* PyQtGraph

## Documentação de Telemetria

Será fornecido um PDF contendo a especificação dos pacotes UDP do jogo.

O documento servirá como referência para:

* Estrutura dos pacotes.
* Tipos de mensagens.
* Campos disponíveis.
* Frequência de atualização.
* Regras de interpretação dos dados.

O PDF será considerado a principal fonte de verdade para implementação da camada de telemetria.

## Riscos

* Mudanças futuras no protocolo do jogo.
* Diferenças entre versões do simulador.
* Impactos de desempenho em hardware limitado.
* Complexidade crescente com suporte a múltiplos simuladores.

## Evoluções Futuras

* Suporte a novos simuladores.
* Múltiplos layouts.
* Compartilhamento de layouts.
* Temas visuais.
* Sistema de plugins.
* SDK para widgets.
* Integrações com streaming.
* Aplicativo mobile.
* Biblioteca pública de layouts.
