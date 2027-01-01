# OmniGuard — Inteligência Artificial 2026/27

## Relatório

O [modelo em LaTeX](relatorio/Modelo_Relatorio_OmniGuard.tex) é autónomo e inclui a avaliação pelos pares, as hipóteses e as declarações individuais de utilização de IA. Consulta a [pré-visualização em PDF](relatorio/Modelo_Relatorio_OmniGuard.pdf).

Preenche os dados do grupo no início do ficheiro e substitui os campos assinalados por `\campo` e `\guia`. Para compilar a partir da raiz do projeto, usa o seguinte comando.

```bash
latexmk -pdf -cd relatorio/Modelo_Relatorio_OmniGuard.tex
```

## Interface gráfica

Na raiz do projeto, usa Python 3 com Tkinter e um ambiente gráfico.

```bash
python3 src/main.py --gui
python3 src/main.py --gui cenarios_antigos/03_cooperacao.json cooperativa bfs
python3 src/main.py --gui cenarios_antigos/02_dinamico.json direta astar risco --semente 4
```

A janela abre em pausa no cenário 02, com estratégia cooperativa, A* de referência
e estilo Futurista 2D. Para comparar com o terminal, indica a mesma estratégia nos
dois comandos. O terminal usa a estratégia direta por predefinição.
As opções `--comparar` e `--silencioso` são exclusivas do terminal.

- **Criar cenário** pausa a missão. Escolhe o mapa Médio (6×6), Grande (10×10) ou Livre (grafo irregular de 40 nós) e indica a quantidade de drones e intrusos (mínimo de um por grupo).
- Em **Configurar drones**, escolhe o perfil e clica no nó inicial ou seleciona-o na lista. Ajusta a velocidade, o alcance, a bateria e, para Guardas e Perimetrais, o raio de patrulha. **Avançado** permite alterar consumos, taxa de recarga e custos.
- Depois do último drone, escolhe **Configurar intrusos**. Define o perfil, a posição, a velocidade, o alcance e o instante de entrada de cada intruso. O instante 0 corresponde ao início da missão. A pré-visualização mostra todos os pontos de entrada, incluindo os de intrusos que chegam mais tarde.
- Usa **Próximo drone**, **Próximo intruso** e **Voltar** para rever os agentes. **Guardar rascunho** mantém a configuração em memória até fechares a aplicação. **Cancelar** preserva o rascunho anterior.
- Após o último intruso, usa **Configurar mapa**. Seleciona **Bem**, **Saída**, **Recarga** ou **Remover** e clica num nó. Para alterar um valor, escreve o novo montante e volta a clicar no bem com **Bem** selecionado. Cada nó admite um elemento e pode também ter agentes.
- Coloca pelo menos um bem e uma saída. As recargas são opcionais. Em **Atribuições**, escolhe cada Guarda e Perimetral e indica o bem a proteger. Vários drones podem proteger o mesmo bem. Se o removeres, terás de voltar a escolher um bem para esses drones.
- Em **Rever cenário**, confirma o mapa, os agentes, as atribuições e a estratégia. **Voltar** permite corrigir a configuração. **Iniciar simulação** abre a missão em T0 e começa a reprodução automática. O limite é de 100 passos após a última entrada prevista.
- Para guardar em disco, escreve um nome em **Rever cenário** e clica em **Guardar JSON**. Por exemplo, `patrulha_norte` cria `cenarios/personalizados/patrulha_norte.json`. Se já existir, podes confirmar ou cancelar a substituição. O ficheiro fica disponível como **Meu · patrulha_norte**, mesmo depois de fechares a aplicação.
- O JSON contém o mapa completo, os elementos e os agentes na configuração inicial. Escolhe a estratégia e a procura ao executar. Deixa a semente vazia para manter as entradas definidas. No terminal, usa por exemplo `python3 src/main.py cenarios/personalizados/patrulha_norte.json cooperativa astar referencia`.
- O cenário **Personalizado** fica disponível na lista até fechares a aplicação ou iniciares outro cenário personalizado. O arranque pelo criador limpa a semente para respeitar as posições e os tempos escolhidos. Podes mudar a estratégia ou a procura e carregar em **Aplicar** para repetir a experiência.
- Escolhe a configuração e carrega em **Aplicar**. A semente é opcional.
- **Espaço** inicia ou pausa. **Enter** ou **→** avança. **←** recua. **F11** alterna o ecrã inteiro.
- Usa a roda para ampliar, arrasta para mover o mapa e clica com o botão direito para repor a vista.
- No painel **Drones**, a primeira linha mostra o perfil e a posição ou travessia atual. A segunda mostra a tarefa e, quando há uma rota de patrulha, o destino. Seleciona o drone para destacar esse nó a verde no mapa.
- Seleciona um agente para ver a sua rota e ativa **Alcance** ou **Perigo** para explorar a perceção.
- Ativa **Cobertura** para ver há quantos passos a equipa observou cada nó. A faixa interior passa de verde a amarelo, laranja e rosa à medida que a observação envelhece. Cinzento indica um nó nunca observado. A legenda conta os nós já vistos pela equipa, mesmo com um drone selecionado. Passa o rato sobre um nó para consultar o instante exato.
- Passa o rato sobre uma barreira ativa para consultar o drone responsável e o prazo.
- Em **Procuras**, seleciona uma pesquisa para ver a ordem de expansão dos nós a lilás.
  **Eventos** mostra o registo. **Resultados** apresenta as métricas da missão.
- Os gráficos foram gerados com recurso a IA. Os agentes orientam-se em oito direções.

Se a janela não abrir, verifica o suporte a Tk com `python3 -m tkinter`.
O modo de terminal e as experiências funcionam sem Tkinter.

### Cenário 01 — Tempo, energia e custo operacional

Para repetir o exemplo da secção 1.4, usa a estratégia direta e deixa a semente em branco.
Avança com Enter e compara os dois caminhos de F até A.

```bash
python3 src/main.py --gui cenarios/01_tempo_energia_custo.json direta dfs
python3 src/main.py --gui cenarios/01_tempo_energia_custo.json direta astar referencia
```

| Procura | Caminho do DR1 | Distância | Passos | Energia gasta | Bateria final | Custo |
|---|---|---:|---:|---:|---:|---:|
| DFS | F → D → C → B → A | 4 | 4 | 8 | 92/100 | 13 |
| A* de referência | F → E → A | 5 | 3 | 10 | 90/100 | 11 |

O intruso parte de G e chega ao bem em A no passo 3. Com DFS, a ordem alfabética
dos vizinhos leva o drone pelo ramo superior. O intruso recolhe o bem e é capturado
na ligação A–B no passo 4. Com A*, o drone chega a A a tempo de impedir a recolha.
O ramo inferior é mais longo, mas exige menos passos porque o tempo de cada aresta
é arredondado por excesso.

### Cenário 02 — Algoritmos de procura

O DR1 parte de A e o IN1 fica imóvel em L. Com `parametros.exercicio_procura` ativo,
a posição do intruso é fixa mesmo com semente e o drone segue o percurso calculado
no instante inicial. Cada ligação demora tantos passos quanto o seu comprimento.

```bash
python3 src/main.py --gui cenarios/02_algoritmos_procura.json direta astar referencia
python3 src/main.py cenarios/02_algoritmos_procura.json --comparar
```

No separador **Procuras**, compara a ordem de expansão com o percurso a azul.
Com a heurística de referência, a UCS e o A* chegam em 13 passos, mas expandem
11 e 4 nós, respetivamente. O Weighted A* com peso 1,5 também expande 4 nós
e demora 15 passos.

### Mapas fora da grelha

O campo opcional `mapa.coordenadas` define a posição de cada nó na janela.
Por exemplo, num mapa com três salas, podes usar

```json
"coordenadas": {
  "Entrada": [0, 1],
  "Hall": [1, 0],
  "Saida": [2, 1]
}
```

O eixo x cresce para a direita e o eixo y para baixo. Indica um par de números
distinto para cada nó. As coordenadas têm prioridade sobre nomes como A1 ou B2.
Sem este campo, a janela usa a grelha ou distribui as salas por linhas.
Só as arestas definem as ligações e os custos. O cenário 01 mostra um exemplo completo.

### Perfis dos intrusos

No criador de cenários ou no campo `perfil` de cada intruso no JSON, escolhe entre:

- `recolhedor` procura o melhor valor por passo e recolhe até dois bens.
- `cauteloso` evita drones, procura um bem e pode desistir se detetar perigo próximo.
- `ganancioso` procura o bem acessível mais valioso, até três bens. Em empate prefere o que demora menos tempo a alcançar.
- `apressado` escolhe um único bem que minimize a soma dos tempos até ao bem e daí até à saída acessível mais próxima.

O Ganancioso e o Apressado ignoram os drones e só recolhem o bem escolhido. Usam A* com a velocidade do intruso e voltam a planear após a recolha.

### Perfis dos drones

Acrescenta os campos pretendidos a cada drone da lista `drones` no JSON.
Por exemplo, para configurar um guarda no cenário 02, mantém os dados atuais
do drone e acrescenta os campos deste fragmento ao mesmo objeto.

```json
{
  "perfil": "guarda",
  "bem_atribuido": "BEM1",
  "raio_patrulha": 2
}
```

- `sentinela` é o perfil por omissão. O drone guarda a sua posição inicial.
- `guarda` exige o identificador de um bem existente. O raio é um número inteiro
  de arestas a partir do bem, por omissão 2. Zero corresponde ao próprio nó.
- `perimetral` usa os mesmos campos do guarda e procura uma volta em torno do bem.
- `explorador` precisa apenas do campo `perfil`.

O raio da patrulha é independente de `alcance_deteccao`.

Enquanto a missão decorre, o sentinela sem tarefa regressa à posição inicial
com o algoritmo selecionado. Se uma porta impedir a passagem, procura um desvio
ou aguarda até existir uma rota. A recarga e as novas tarefas de perseguição
ou interceção têm prioridade a partir do próximo nó. A missão termina quando
todos os intrusos forem resolvidos ou se esgotar o tempo, sem esperar pelos regressos.

### Patrulha do guarda

```bash
python3 src/main.py --gui cenarios_antigos/10_guarda.json cooperativa astar referencia
```

O DR1 começa em B2 e patrulha até uma ligação do BEM1. Com estas opções
e sem semente, o IN1 rouba o BEM1 em T11. O DR1 captura-o em T12 e passa
a vigiar o BEM2 em B4. A mudança aparece no registo de eventos.

O raio conta ligações de voo. Uma porta fechada limita a zona e uma barreira
pode ser sobrevoada. O guarda prefere nós nunca observados e depois os que a
equipa viu há mais tempo. Em empate, privilegia a visita pessoal mais antiga.
Mantém o destino até chegar, salvo bloqueio, mudança de bem ou tarefa prioritária.
Se o bem for roubado, escolhe outro pelo menor número de ligações acessíveis.
Se ainda houver bens mas nenhum estiver acessível, aguarda uma rota. Sem bens,
passa a usar o comportamento do explorador.

### Patrulha do perimetral

```bash
python3 src/main.py --gui cenarios_antigos/11_perimetral.json cooperativa astar referencia
```

Ativa **Rotas**. O DR1 dá a primeira volta a B2 em oito passos. A porta A3–B3
fecha em T10 e obriga a passar por A4 e B4. Reabre em T16. Em T24, após
capturar o IN1, o DR1 recebe o BEM2 e muda a ronda para a zona de B4.

O perfil `perimetral` usa `bem_atribuido` e `raio_patrulha`. O raio limita
a zona. Dentro dela, o drone escolhe o circuito com menos ligações que rodeia
o bem e percorre-o no sentido horário. O cálculo usa as coordenadas do cenário
ou as posições na grelha. Sem posições conhecidas ou sem circuito válido,
o drone patrulha como guarda. Para regressar à ronda usa custo uniforme,
evitando o centro sempre que houver outro acesso.

### Patrulha do explorador

```bash
python3 src/main.py --gui cenarios_antigos/12_explorador.json cooperativa astar referencia
```

Ativa **Alcance** e **Rotas**. O DR1 observa os nove nós da primeira ala até T3.
Em T8 abre a porta B3–B4. O drone termina a rota atual antes de escolher um ponto
na nova ala. Em T13 todos os 15 nós já foram observados pelo menos uma vez.

O explorador só considera destinos acessíveis em voo. Dá prioridade a pontos
de onde se vejam nós nunca observados e depois aos que permitem observar o nó
há mais tempo sem vigilância. Em empate, soma os tempos sem observação dos nós
visíveis, com peso duplo para nós com bens disponíveis, e divide por um mais
o tempo mínimo de voo. Um nó nunca visto conta como o tempo atual mais um.

Dijkstra estima os tempos de voo. O algoritmo escolhido na interface calcula
o percurso efetivo. A estimativa de cobertura não entra no contador de procuras
de percursos. Uma porta que bloqueie a rota, uma missão ou uma recarga podem
interromper a patrulha. Se toda a área acessível estiver sob observação, o drone
fica a vigiar a posição atual.

### Coordenação das patrulhas

```bash
python3 src/main.py --gui cenarios_antigos/13_patrulha_cooperativa.json direta astar referencia
python3 src/main.py --gui cenarios_antigos/13_patrulha_cooperativa.json cooperativa astar referencia
```

Os dois Exploradores começam juntos em B4. Ativa **Alcance** e **Rotas**.
Sem semente, na estratégia direta ambos seguem para B3. Na cooperativa,
o DR1 segue para B3 e o DR2 para B5. O primeiro intruso só entra em T15.

As duas estratégias cooperativas consideram os drones em trânsito e depois
os postos dos Sentinelas, os circuitos dos Perimetrais, as zonas dos Guardas
e a exploração livre. Os Exploradores descontam os nós que os colegas esperam
observar. Os Guardas preferem destinos distintos dentro da zona atribuída.
Dois Perimetrais que tentem iniciar a mesma ronda juntos desfasam a partida.

Os destinos são recalculados quando as tarefas mudam. A cobertura prevista
não atualiza o instante de observação. Os percursos podem cruzar-se e os
alcances podem sobrepor-se quando isso ajuda a vigiar outros nós.

### Os quatro perfis no mesmo mapa

```bash
python3 src/main.py --gui cenarios_antigos/14_quatro_perfis.json cooperativa astar referencia
```

Ativa **Cobertura** e **Rotas** e desativa **Custos**. Todas as arestas têm
comprimento 1. Avança com **→** para comparar os drones até T15.

| Drone | Perfil | O que observar |
|---|---|---|
| DR1 | Sentinela | Vigia o posto central em D5. |
| DR2 | Guarda | Regressa a B2 entre visitas aos quatro vizinhos do bem. |
| DR3 | Perimetral | Contorna o bem em B8 e completa a primeira volta em A7 no T8. |
| DR4 | Explorador | Parte de E3, atravessa a zona inferior e procura zonas menos observadas. |

O Sentinela tem quatro hélices ciano, o Guarda tem um escudo dourado,
o Perimetral tem um anel violeta e o Explorador tem asas triangulares verdes.
Em recarga ou sem energia, o símbolo de estado substitui a imagem do perfil.

Em T15 a equipa já observou os 41 nós. O IN1 entra em C5 em T16. O DR1
sai do posto, captura o IN1 em T21 e regressa a D5 em T26. Nesse instante
entra o IN2 em E8. O DR3 interrompe a ronda e captura-o em T30.
Estes tempos correspondem ao comando acima, sem semente adicional.

### Barreiras temporárias

Os drones veem e voam por cima das barreiras ativas. Para os intrusos, a
barreira bloqueia a visão e a passagem. Uma porta fechada bloqueia ambas
para todos os agentes. O alcance conta arestas, independentemente do comprimento.
Na interface, **Alcance** usa o mapa do agente selecionado e **Cobertura**
mostra as observações da equipa de drones.

O drone precisa de ter pelo menos uma extremidade da barreira ao alcance.
Cada drone controla uma barreira de cada vez. Em `parametros` do cenário,
`consumo_barreira` define o gasto de bateria (5), `duracao_barreira` o prazo
em passos (5) e `intervalo_barreira` o mínimo entre duas ativações do mesmo
drone (10). Uma tentativa recusada não tem custo.

O bloqueio impede novas travessias de intrusos. Termina quando o prazo expira,
o alvo é capturado ou foge, o drone o liberta ou é preciso preservar uma rota
de evacuação. As barreiras começam livres e são controladas exclusivamente
pelos drones. Os cenários definem a sua localização e podem agendar eventos
de portas e de recarga. As estratégias direta e cooperativa mantêm as barreiras livres.

### Reforço da perseguição no cenário 14

Na cooperativa e na cooperativa com barreiras, quando só resta um intruso ativo
e a equipa o observa, um drone cobre a saída prevista se chegar a tempo e os
restantes disponíveis perseguem o intruso. Se apenas houver um drone disponível,
este persegue. As travessias em curso e a prioridade da recarga mantêm-se.
A económica continua a atribuir um perseguidor por alvo e um intercetor por saída.

Com A* de referência e sem semente, em T8 da cooperativa com barreiras o DR2
já segue de B2 para C2. O DR3 espera em C5 e captura o IN3 em T12.

### Cooperativa com barreiras no cenário 08

```bash
python3 src/main.py --gui cenarios_antigos/08_barreiras.json barreiras astar referencia
python3 src/main.py cenarios_antigos/08_barreiras.json --comparar
```

Seleciona **Coop. + barreiras** na janela para executar a melhor proposta antes
das partidas de cada passo. A estratégia funciona mesmo sem `prever_barreiras`.
Com A* de referência e sem semente, o DR2 ativa B3–B4 em T1. O mapa seguinte
mostra o bloqueio. O DR2 também persegue o IN1 e captura-o em T4 no corredor
B3–C3. A captura liberta a barreira antes do prazo de T6.

Antes de planear os movimentos, a equipa verifica se abrir cada barreira
anteciparia a fuga do alvo observado. Basta um passo de atraso para manter
o bloqueio. Sem uma observação atual, mantém-se o prazo original. A abertura
antecipada conserva o custo pago e o intervalo entre ativações.

### Previsão sem ativação no cenário 08

```bash
python3 src/main.py --gui cenarios_antigos/08_barreiras.json cooperativa astar referencia
```

Avança duas vezes com Enter. O mapa em T2 mostra a proposta calculada no início
do passo, em T1. O círculo dourado identifica B3–B4. O DR1 persegue o IN1 e o
DR2 pode atrasar a fuga em 4 passos. A proposta aparece também em **Eventos**.
O IN1 consegue fugir porque esta previsão mantém as barreiras abertas.

O parâmetro `prever_barreiras` ativa esta demonstração na estratégia cooperativa.
A cada passo é apresentada, no máximo, uma proposta para os intrusos observados.
Exige pelo menos dois passos de atraso e exclui saídas já cobertas a tempo
por um intercetor. Entre as opções ao alcance, ganha o maior atraso e depois
a maior margem de bateria após ativação, próxima ação, regresso e reserva de segurança.

## Demonstração de avarias nas estações de recarga

```bash
python3 src/main.py cenarios_antigos/09_recargas.json cooperativa astar referencia
```

Avança sem alterar a semente. No instante 1, o DR2 perde a reserva de R2.
No instante 3, o DR1 interrompe a carga em R1 e reserva R3. No instante 4,
R3 também falha e o drone termina a travessia em curso. No instante 8,
o DR1 volta a carregar em R1. A vermelho, o símbolo de recarga indica uma avaria.

Exemplo de evento na lista `eventos` do cenário

```json
{"tempo": 3, "tipo": "recarga", "estacao": "R1", "disponivel": false}
```

Usa `true` para reativar a estação. A falha no instante 3 mantém a energia
recebida entre os instantes 2 e 3. O nó continua transitável.

## Executar e gerar resultados

Todos os comandos são executados a partir da pasta do projeto. O programa usa apenas
a biblioteca padrão de Python (não precisa de instalar pacotes).

### Ver uma simulação

```bash
python3 src/main.py cenarios_antigos/02_dinamico.json cooperativa astar referencia
```

Mostra o mapa animado no terminal, passo a passo (`Enter` para avançar), seguido do
registo e dos resultados da missão. Útil para demonstrar o sistema e perceber o que
acontece em cada instante.

Os argumentos são: `cenário`, `modo` (`direta`, `cooperativa` ou `barreiras`), `algoritmo`
(`bfs`, `dfs`, `ucs`, `gulosa`, `astar` ou `wastar`) e `heurística` (`referencia`, `obstaculos` ou `risco`).
Sem argumentos corre `cenarios_antigos/02_dinamico.json direta astar referencia`.

### Algoritmos de procura dos drones

| Comando | Escolha do próximo nó | Heurística |
|---|---|---|
| `bfs` | Menor número de arestas desde a origem | Não |
| `dfs` | Aprofunda um ramo antes de voltar atrás | Não |
| `ucs` | Menor custo acumulado em passos | Não |
| `gulosa` | Menor estimativa até ao objetivo | Sim |
| `astar` | Menor soma de custo acumulado e estimativa | Sim |
| `wastar` | Weighted A* com prioridade `g + w × h` | Sim |

No **Weighted A\***, o peso inicial é 1,5. Altera **Peso** na janela ou usa
`--peso 2` no terminal. O peso tem de ser finito e pelo menos 1. Com 1 obténs
o A* habitual. Um peso maior pode reduzir as expansões e aumentar o custo
do caminho. A duração continua a ser a soma dos tempos reais das arestas.
Por exemplo, se o caminho direto custa 6 e o desvio custa 1 + 4, o A* com
estimativa exata prefere o desvio. Com peso 1,5, a prioridade do nó intermédio
passa a 1 + 1,5 × 4 = 7 e a procura escolhe o caminho direto de custo 6.

O algoritmo escolhido calcula os percursos dos drones para perseguir e intercetar.
O custo de cada aresta é o comprimento dividido pela velocidade, arredondado
para cima. O UCS minimiza o tempo do percurso. A DFS e a gulosa podem escolher
percursos mais demorados. As previsões de fuga e os percursos dos intrusos
continuam a usar A*. O regresso à recarga minimiza o consumo de energia.

```bash
python3 src/main.py --gui cenarios_antigos/08_barreiras.json barreiras dfs
python3 src/main.py --gui cenarios_antigos/08_barreiras.json barreiras ucs
python3 src/main.py --gui cenarios_antigos/08_barreiras.json barreiras gulosa referencia
python3 src/main.py --gui cenarios_antigos/02_dinamico.json cooperativa wastar referencia --peso 1.5
```

Em **Procuras**, seleciona uma pesquisa para ver a ordem de expansão.
O comando `--comparar` executa doze configurações por estratégia, uma por
algoritmo sem heurística e três por algoritmo informado.

Opções úteis:

```bash
# Sem mapa animado nem pausas: imprime só o registo e os resultados
python3 src/main.py cenarios_antigos/02_dinamico.json cooperativa astar referencia --silencioso

# Repetir a mesma simulação (sorteio reproduzível de entrada dos intrusos)
python3 src/main.py cenarios_antigos/02_dinamico.json cooperativa astar referencia --semente 7

# Comparar todas as combinações de estratégia, algoritmo e heurística num cenário
python3 src/main.py cenarios_antigos/02_dinamico.json --comparar --semente 1
```

### Gerar experiências e resultados

```bash
# Correr as três hipóteses (30 sementes cada) e as comparações exploratórias:
# escreve relatorio/RESULTADOS.md, os CSV e os gráficos SVG em relatorio/resultados/
python3 src/experiencias.py

# Só imprimir o texto das hipóteses (para relatorio/HIPOTESES.md)
python3 src/experiencias.py --hipoteses > relatorio/HIPOTESES.md

# Regenerar os cenários das experiências (cenarios_antigos/experiencias/)
python3 src/gerar_cenarios.py
```

Os gráficos SVG gerados abrem-se diretamente no browser (por exemplo,
`xdg-open relatorio/resultados/h2_taxa_captura.svg`), e os CSV podem ser abertos
no Excel/LibreOffice.

> Nota: a pasta `relatorio/resultados/` (CSV e gráficos SVG) é gerada por
> `src/experiencias.py` e não está versionada no Git. Depois de clonar o
> repositório, corre o comando acima para a recriar; o `relatorio/RESULTADOS.md`
> é versionado e refere esses gráficos.

### Testar

```bash
python3 -m unittest discover -s testes -v
```

Corre os testes automáticos do motor e da apresentação sem abrir a janela.

---

**Tema:** Perseguição, interceção e coordenação de drones em labirintos dinâmicos.
**Enunciado:** «2026_2027_Enunciado_TP_IA_PT_ VFinal-1.pdf» (4 páginas).

## Funcionalidades

1. Um **grafo** para o edifício, com portas/barreiras, bens, saídas e recargas.
2. Um **simulador por passos temporais**, com drones e intrusos de velocidades/custos distintos,
   deteção, recolha de bens, captura, fuga e replaneamento quando o mapa muda.
3. **BFS, DFS e custo uniforme** como procuras não informadas e **gulosa**, **A\*** e **Weighted A\*** como procuras informadas.
4. **Duas heurísticas desenvolvidas pelo grupo** para apoiar a procura e testar o seu impacto.
5. Uma estratégia de **perseguição simples** e outra de **coordenação original** entre drones.
6. **Dois perfis de intrusos** (por exemplo: prioriza bens vs. prioriza fuga).
7. **Três hipóteses** testadas por experiências repetidas em cenários diferentes.

## Estrutura

- `src/main.py` escolhe entre terminal e janela. Ambos usam `src/configuracao.py` para criar a simulação.
- `src/gui/` contém os controlos, o desenho do mapa, as imagens e o histórico de cada missão.
- `assets/` contém as folhas PNG usadas pela janela. Mantém esta pasta junto de `src/`.
- `cenarios/` contém as novas demonstrações do relatório e os novos cenários personalizados.
- `cenarios_antigos/` mantém os cenários anteriores e as variantes das experiências.
- `testes/` contém os testes automáticos.
- `relatorio/GUIA_RELATORIO.md` — tópicos obrigatórios do relatório/apresentação.
- `PLANO_FASES.txt` — checklist por fases, em sequência, para uma pessoa desenvolver o projeto de ponta a ponta.

## Escolhas para manter o trabalho pequeno

- Começar com **um mapa pequeno**, um intruso e um drone; adicionar complexidade depois.
- Representar portas/barreiras como ligações que abrem/fecham, sem física 3D.
- Usar um ciclo de simulação simples, sem threads, servidor, base de dados ou interface web.
- Gerar dados e gráficos apenas se forem úteis à comparação; não criar infraestrutura extra.
- Escolher **uma** estratégia original e **duas** heurísticas próprias: não multiplicar variantes.
- Fazer **três cenários representativos** e repetições com sementes controladas.

## Questões de modelação

- O que é uma posição/estado e qual é a ordem das ações em cada passo temporal?
- Como tratar velocidades diferentes, autonomia, recarga e custo operacional?
- Quando é que um intruso fica detetado, capturado ou consegue fugir?
- Como garantir que um cenário tem sempre rota de evacuação válida, como pede o enunciado?
- Qual é a função de custo comum às comparações? Que métricas não entram no custo?
- Como definir a coordenação original e as duas heurísticas sem confundi-las com BFS/A*?
- Que bibliotecas usar? Python standard chega para o núcleo; terceiros são opcionais.

## Limites de âmbito

**Não exigido pelo enunciado:** Ollama, LLMs, Prolog, aplicação web, GUI 3D, otimização
meta-heurística ou implementação de todos os algoritmos estudados em IA.
Esses conteúdos da cadeira podem ser úteis para ideias, mas não são necessários para
cumprir o trabalho.
