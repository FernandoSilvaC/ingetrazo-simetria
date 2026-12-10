## Simetria 1.1.0

Simetria ao vivo para o IngeTrazo, no estilo do Symmetry do 3ds Max.
*Live symmetry for IngeTrazo, like 3ds Max's Symmetry modifier.*

![Simetria](https://raw.githubusercontent.com/SEU_USUARIO/ingetrazo-simetria/v1.1.0/catalogo/simetria.webp)

### Novidades
- **Barra de ferramentas própria** (como no SketchUp):
  - Simetria X, Y e Z;
  - últimos eixos usados;
  - botão de corte;
  - botão do passo de rotação (↻ 5°).
- A limpeza de arquivos de versões antigas agora só roda com o manifesto da
  mesma versão, o que evita apagar arquivos novos.
- O zip agora contém só a pasta `simetria/`, como o catálogo de extensões
  exige. O LEIA-ME e a licença foram para dentro dela.

### Tudo o que a extensão faz
- Plano arrastável e girável em tempo real, com passo configurável
  (padrão 5°; **Shift** = livre).
- Valores exatos digitados (distância ou ângulo).
- Um, dois ou três eixos ao mesmo tempo.
- Corte de um lado opcional.
- Costura soldada: as metades viram uma peça só, sem linha grossa.
- Não vira componente; cada lado continua editável.
- Funciona em geometria solta, grupos e componentes.
- Um único **Ctrl+Z** desfaz tudo.

### Instalação
**Pelo gerenciador:** **Extensões ▸ Gerenciar extensões…** ▸ procure **Simetria**.

**Manual:**
1. Baixe `Simetria_IngeTrazo_v1.1.0.zip` abaixo.
2. Abra **Extensões ▸ Abrir pasta de extensões**.
3. Descompacte o zip ali; deve ficar a pasta `simetria`.
4. Reinicie o IngeTrazo.

**Atualizando da 1.0.0:** substitua a pasta `simetria` e reinicie.

### Atalhos (com a ferramenta aberta)
| Tecla | Ação |
|---|---|
| X / Y / Z | liga/desliga eixos |
| C | cortar |
| F | inverter o lado |
| R | zerar a rotação |
| Enter | aplicar |
| Esc | cancelar |

### Requisitos
IngeTrazo 0.6.5 ou mais novo · Windows, macOS ou Linux.

### Arquivo
| Arquivo | SHA-256 |
|---|---|
| `Simetria_IngeTrazo_v1.1.0.zip` | `ba3c3a5905c90d26a1ee2ead66764e2fde06bbd5354c06e3d7da47407efe8ca3` |

---

**English:** adds a toolbar (X, Y, Z, last axes, slice toggle, rotation step).
The old-version cleanup now runs only with a matching manifest. The zip now
holds only the `simetria/` folder. Install via **Extensions ▸ Manage
extensions…**, or unzip into the extensions folder and restart IngeTrazo.
