# Simetria para IngeTrazo — v1.3.0

Simetria ao vivo: o plano pode ser arrastado e girado em tempo real, e o
resultado aparece na hora. Funciona em geometria solta, grupos e componentes.

## Instalação
1. No IngeTrazo: **Extensões ▸ Abrir pasta de extensões**.
2. Copie para lá a pasta `simetria` (de dentro do zip).
   Ou use **Extensões ▸ Gerenciar extensões… ▸ Fontes** e aponte para o zip/pasta.
3. Reinicie o IngeTrazo. Aparece o menu **Simetria**.

**Atualizar:** pelo gerenciador, a pasta antiga é substituída por inteiro. Se for
atualizar à mão, **apague a pasta `simetria` antiga** antes de copiar a nova. A versão
aparece em **Simetria ▸ Sobre**.

## Uso
Selecione faces/arestas soltas, grupos ou componentes, depois **Simetria ▸ Simetria X/Y/Z**
(ou clique direito ▸ Simetria). **Simetria…** abre a janela de opções: eixos, posição
inicial do plano (centro, mínimo, máximo, origem do objeto), corte e lado mantido.

| Ação | Como |
|---|---|
| Mover o plano | arraste o quadro colorido do plano |
| Girar o plano | arraste um dos anéis (X vermelho, Y verde, Z azul) |
| Rotação livre | segure **Shift** enquanto gira |
| Valor exato | digite e Enter: distância (ao mover) ou graus (ao girar) |
| Ligar/desligar eixos | **X**, **Y**, **Z** |
| Cortar (manter um lado) | **C** |
| Trocar o lado mantido | **F** (todos) ou botão direito ▸ Inverter lado X/Y/Z |
| Zerar rotação | **R** |
| Alinhar o plano a uma face | **A** e clique na face (da peça ou do resto do modelo) |
| Plano passando por um ponto | **P** e clique num vértice ou numa face |
| Todas as opções | **botão direito** com o gizmo aberto |
| Aplicar | **Enter**, botão **Aplicar** da barra ou trocar de ferramenta |
| Cancelar | **Esc** ou botão **Cancelar** da barra (Esc durante um arrasto desfaz só o arrasto) |

Passo de rotação: **Simetria ▸ Passo de rotação** (1°, 5°, 10°, 15°, 30°, 45°, 90°,
Livre ou outro valor). O padrão é 5°.

## Resultado
- As duas metades ficam **unidas numa peça só**: a costura é soldada, as faces
  coplanares são mescladas e as arestas da costura viram suaves quando a
  superfície é lisa. Não sobra linha grossa.
- **Não vira componente**: cada lado pode ser editado individualmente.
  - Geometria solta continua solta.
  - Um grupo continua grupo.
  - Um componente vira um grupo independente; a definição original não é alterada.
- Tudo cabe num único **Ctrl+Z**.

## Limitações
- Grupos aninhados dentro do grupo selecionado são achatados numa malha só.
- Grupos travados são ignorados.
