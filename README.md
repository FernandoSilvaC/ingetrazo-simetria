# Simetria para IngeTrazo

**[Português](#português) · [English](#english)**

Simetria ao vivo para o [IngeTrazo](https://github.com/ingelibre/ingetrazo):
você vê o resultado enquanto arrasta e gira o plano de simetria.

![Gizmo da Simetria girando o plano](catalogo/simetria.webp)

---

## Português

### O que faz

- **Plano ao vivo:** arraste o plano para mover; arraste um anel para girar.
  O espelhamento é atualizado em tempo real.
- **Passo de rotação configurável:** 1°, 5°, 10°, 15°, 30°, 45°, 90°, livre
  ou qualquer valor. **Shift** durante o giro deixa a rotação livre.
- **Valores exatos:** digite uma distância ou um ângulo e tecle Enter.
- **Um, dois ou três eixos** ao mesmo tempo (X, Y e Z).
- **Cortar ou não:** mantém um lado e espelha, ou espelha a peça inteira.
- **Costura soldada:** as duas metades viram uma peça só. As faces
  coplanares são mescladas e a costura fica suave em superfícies curvas.
  Não sobra linha grossa.
- **Não vira componente:** cada lado pode ser editado individualmente.
- **Funciona em:**
  - geometria solta, que continua solta;
  - grupos, que continuam grupos;
  - componentes, que viram um grupo independente sem alterar a definição
    original.
- **Desfazer:** a operação inteira volta com um único **Ctrl+Z**.
- **Botão direito no gizmo:** menu com eixos, corte, inverter lado por eixo,
  centralizar, mover o plano, passo de rotação, aplicar e cancelar.
- **Botões Aplicar e Cancelar** na barra, ativos enquanto o gizmo está aberto.
- **Janela «Simetria…»:** eixos, posição inicial do plano (centro, mínimo,
  máximo ou origem do objeto), corte e lado mantido.
- **Alinhar a uma face (A):** clique numa face, da peça ou de qualquer
  outra parte do modelo, e o plano fica paralelo a ela, passando pelo
  ponto clicado, já espelhando a peça através da face. Ótimo para peças
  inclinadas.
- **Passar por um ponto (P):** clique num vértice (o clique gruda nele) ou
  numa face, e o plano passa por ali sem mudar a rotação.
- **Seta "fica":** com o corte ligado, cada plano mostra uma seta apontando
  para o lado que é mantido.
- **Gizmo do mesmo tamanho na tela**, com qualquer zoom.

### Barra de ferramentas

![Barra de ferramentas](catalogo/barra.png)

| Botão | Função |
|---|---|
| Simetria… (bolinhas coloridas) | Janela de opções: eixos, posição do plano, corte e lado |
| X · Y · Z | Abre a simetria no eixo escolhido |
| Anel amarelo | Abre a simetria com os últimos eixos usados |
| Losango azul ✓ | **Aplicar**: une as metades numa geometria só (Enter) |
| X vermelho | **Cancelar**: fecha o gizmo e devolve o original (Esc) |
| Tesoura | Liga ou desliga o corte (manter só um lado) |
| ↻ 5° | Passo de rotação, outro valor e o item *Sobre* |

As mesmas opções estão em **Extensões ▸ Simetria** e no **clique direito**
sobre a seleção.

### Como usar

1. Selecione faces/arestas soltas, um grupo ou um componente.
2. Clique em **X**, **Y** ou **Z** na barra.
3. Ajuste o plano:

| Ação | Como |
|---|---|
| Mover o plano | arraste o quadro colorido do plano |
| Girar o plano | arraste um anel (X vermelho, Y verde, Z azul) |
| Rotação livre | segure **Shift** enquanto gira |
| Valor exato | digite e tecle **Enter** (distância ao mover, graus ao girar) |
| Ligar/desligar eixos | **X**, **Y**, **Z** |
| Cortar (manter um lado) | **C** |
| Trocar o lado mantido | **F** (todos) ou botão direito ▸ *Inverter lado X/Y/Z* |
| Zerar a rotação | **R** |
| Centralizar / mover o plano | botão direito ▸ *Centralizar gizmo* ou *Mover plano para* |
| Alinhar o plano a uma face | **A** e clique na face |
| Plano passando por um ponto | **P** e clique no vértice ou na face |
| Todas as opções | **botão direito** com o gizmo aberto |
| Aplicar | **Enter**, botão **Aplicar** ou trocar de ferramenta |
| Cancelar | **Esc** ou botão **Cancelar** (Esc durante um arrasto desfaz só o arrasto) |

### Instalação

**Pelo gerenciador (recomendado):** abra **Extensões ▸ Gerenciar
extensões…**, procure **Simetria** e clique em instalar.

**Manual:**
1. Baixe `Simetria_IngeTrazo_vX.Y.Z.zip` em
   [Releases](../../releases/latest).
2. No IngeTrazo, abra **Extensões ▸ Abrir pasta de extensões**.
3. Descompacte o zip ali: deve ficar a pasta `simetria`.
4. Reinicie o IngeTrazo.

**Atualizar:** o gerenciador substitui a pasta inteira. Se você copiar a
pasta nova por cima da antiga, a extensão apaga sozinha os arquivos da
versão anterior. A versão instalada aparece em **Simetria ▸ Sobre**.

### Requisitos

- IngeTrazo **0.6.5** ou mais novo.
- Windows, macOS ou Linux.

### Limitações conhecidas

- Grupos aninhados dentro do grupo selecionado são achatados numa malha só.
- Grupos travados são ignorados.
- A API de extensões do IngeTrazo ainda está em 0.x; versões futuras podem
  exigir ajustes.

### Para desenvolvedores

```
simetria/
  __init__.py    setup(app): menu, clique direito e barra
  barra.py       barra de ferramentas (ícones desenhados em código)
  gizmo.py       ferramenta interativa (plano, anéis, teclas, valores digitados)
  geometria.py   corte por plano, espelhamento e solda da costura
  operacao.py    seleção-alvo, prévia e comando com desfazer
  config.py      preferências (passo de rotação, corte, últimos eixos)
```

Para gerar o zip da release, rode `./build.sh`. Ele cria o `extension.json` e
empacota a pasta `simetria/` em
`Simetria_IngeTrazo_v<versão>.zip`. A versão vem de `__version__` em
`simetria/__init__.py`.

Problemas e sugestões: abra uma *issue* neste repositório.

### Licença

[MIT](LICENSE).

---

## English

Live symmetry for [IngeTrazo](https://github.com/ingelibre/ingetrazo): drag
and rotate the mirror plane and see the result as you go.

**Features**
- Drag the plane to move it and a ring to rotate it, with a live result.
- Rotation step can be set (1°, 5°, 10°… or free; hold **Shift** for free
  rotation).
- Type exact distances or angles.
- Use one, two or three axes at once.
- Optionally slice one side away.
- The seam is welded into one clean piece.
- Works on loose geometry, groups and components. The result is never a
  component, so each side stays editable.
- One **Ctrl+Z** undoes it all.
- Right-click while the gizmo is open for every option (axes, slice, flip
  per axis, center, move plane, rotation step, apply, cancel).
- **Apply** and **Cancel** toolbar buttons, and a **Simetria…** options
  dialog (axes, initial plane position, slice, kept side).
- Align the plane to any face (**A**) or move it through a vertex (**P**).
- A "fica" arrow shows the kept side; the gizmo keeps the same size on
  screen at any zoom.

**Keys while the gizmo is open**

| Key | Action |
|---|---|
| X / Y / Z | Toggle axes |
| C | Slice |
| F | Flip the kept side |
| R | Reset rotation |
| A | Align the plane to a clicked face |
| P | Move the plane through a clicked point |
| Enter | Apply |
| Esc | Cancel |
| Right-click | All options |

**Install:** use **Extensions ▸ Manage extensions…**. Or download the zip from
[Releases](../../releases/latest), unzip it into **Extensions ▸ Open
extensions folder** and restart IngeTrazo.

**Requires** IngeTrazo 0.6.5 or later. **License:** MIT.
