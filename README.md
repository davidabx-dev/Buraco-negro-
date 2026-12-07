# Buraco Negro

Um buraco negro de Kerr (com rotação) desenhado em tempo real no navegador. Cada pixel segue o caminho da luz pelo espaço-tempo curvo: a lente gravitacional é calculada, não imitada.

O ponto de partida foi o buraco negro verde feito no Blender a partir de um tutorial do canal Poly3Blend. A estética é a mesma: disco esmeralda, filamentos finos, anel de luz sobre a sombra. A diferença é o motor.

## Abrir

Abra `index.html` em um navegador com WebGL2: Chrome, Edge, Firefox ou Safari 15 em diante, no computador ou no celular. Não precisa de servidor nem de instalação. Sem internet, a página só perde a fonte.

| Ação | Como |
|---|---|
| Girar a câmera | arrastar |
| Aproximar | roda do mouse ou pinça |
| Esconder a interface | toque duplo, ou tecla `H` |
| Passeio de câmera | botão **Cinema**, ou tecla `C` |
| Pausar | barra de espaço |
| Tomadas, cores, rotação, Doppler, qualidade | botão **Ajustes** |
| Foto em alta resolução | botão **Foto** |
| Vídeo de 12 s | botão **Gravar** |
| Som ambiente | botão **Som** |

A qualidade **Automática** ajusta a resolução para manter a fluidez e, em aparelhos fracos, desliga o volume de gás.

## O que muda em relação ao Blender

Os tutoriais de buraco negro no Blender que encontrei imitam a lente. As técnicas mais comuns são três:

- uma esfera transparente com índice de refração ajustado;
- cones ou malhas de Geometry Nodes que dobram o disco;
- um shader de lente aproximado.

O Cycles traça raios em linha reta e não segue geodésicas. Por isso o resultado depende do olho do artista. Um render 4K bem feito leva dezenas de minutos por quadro.

Não consegui assistir ao tutorial específico do Poly3Blend: o YouTube estava bloqueado no ambiente em que este projeto foi feito. A comparação abaixo é com as técnicas documentadas nas fontes do fim deste arquivo.

| | Blender (tutoriais típicos) | Este projeto |
|---|---|---|
| Lente gravitacional | imitada por refração ou deformação | geodésica nula de Kerr integrada por pixel |
| Rotação do buraco | em geral ausente | `a` de 0 a 0,99: sombra achatada e arrasto do referencial |
| Lado do disco que vem na sua direção | em geral igual ao outro | Doppler relativístico e desvio gravitacional |
| Cor "real" | não | paleta Física real: corpo negro com a temperatura de Novikov–Thorne |
| Tempo por quadro | minutos | tempo real |
| Câmera | fixa no vídeo | livre, com tomadas prontas |

## A física

- **Métrica**: Kerr com massa M = 1, em coordenadas de Boyer-Lindquist. A câmera usa o referencial ZAMO, como no DNGR, o renderizador de *Interstellar* (James et al. 2015, apêndice A).
- **Raios**: são integrados em tempo de Mino.
  - Parte radial: em u = 1/r, por *leapfrog*.
  - Parte angular: um vetor unitário na esfera, sem singularidade nos polos.
  - Arrasto do referencial: aplicado como rotação exata em torno do eixo.
- **Captura analítica**: um raio sem ponto de retorno radial (critério de Bardeen 1973) cai no buraco. Assim que ele passa da borda interna do disco, a integração para, porque abaixo dela o disco do modelo não emite.
- **Disco**: começa na ISCO, a órbita estável mais interna, que muda com a rotação. A temperatura segue o perfil de Novikov–Thorne. O brilho e a cor dependem do fator g, que soma o efeito Doppler e o desvio gravitacional para o vermelho. O disco é feito de duas partes:
  - uma lâmina fina com filamentos;
  - um volume de gás com absorção.
- **Pós-processamento**: HDR em ponto flutuante, *bloom* em várias escalas, tonemapping ACES.

**Física e arte**: a geometria da luz é física. São escolhas estéticas:

- a lei de brilho;
- os filamentos;
- as paletas fora de Física real;
- a intensidade do *bloom*.

## Validação

O script `tools/validar_shader.js` renderiza a sombra com o próprio shader da página e compara a borda com a teoria. A sombra é uma máscara: branco onde o raio escapou, preto onde caiu. Resultados na máquina de desenvolvimento:

| Caso | Teoria | Medido | Erro |
|---|---|---|---|
| a = 0, câmera em r = 30 M, raio da sombra | 381,88 px | 381,23 / 382,00 px | −0,17% / +0,03% |
| a = 0,99, câmera em r = 1000 M, borda prógrada (Bardeen) | 179,96 px | 179,21 px | −0,42% |
| a = 0,99, câmera em r = 1000 M, borda retrógrada (Bardeen) | 558,12 px | 558,02 px | −0,02% |
| a = 0,99, r = 40 M, qualidade Média em relação à offline | — | — | 0,01 px |
| a = 0,99, r = 40 M, qualidade Baixa em relação à offline | — | — | 1,05 px |

O integrador de referência em Python (`tools/kerr_ref.py` e `tools/validar_ref.py`) usa o mesmo algoritmo em precisão dupla. Foram testadas rotações a = 0 e 0,99 e inclinações de 17°, 60° e 90°. Raios mirados a 0,997 vezes a curva crítica caem 100%; a 1,003 vezes, escapam 100%.

```
node tools/validar_shader.js      # requer Playwright + Chromium
cd tools && python3 validar_ref.py
```

## O vídeo

Os 720 quadros do vídeo (24 s a 30 fps) foram renderizados pelo próprio motor, sem GPU, em Chromium headless com SwiftShader:

- 1280×720;
- 4 amostras por pixel, com desfoque de movimento;
- ampliados para 1080p na codificação.

O roteiro de câmera está em `tools/timeline.json`. No fim, a rotação sobe de 0,25 para 0,99 e a sombra se achata. A trilha é sintetizada em numpy e segue a câmera: o filtro abre quando ela se aproxima, e um tom sobe junto com a rotação.

```
node tools/render.js "$PWD/index.html" quadros 0 1 720 1280 720 4
python3 tools/audio.py tools/timeline.json trilha.wav
python3 tools/encode.py quadros trilha.wav trilha_spin.npy buraco-negro.mp4
```

Os argumentos de `render.js` são: arquivo, pasta de saída, índice do processo, total de processos, quadros, largura, altura e amostras. Para dividir o trabalho, rode vários processos com índices diferentes. Com quatro processos, a renderização levou cerca de 35 minutos.

O vídeo entregue foi renderizado com uma versão anterior da página, que interpolava a câmera com Catmull-Rom. Renderizar de novo com a versão atual dá um movimento um pouco mais suave. O MP4 não fica no repositório.

## Limites conhecidos

- **Não é um arquivo do Blender.** O resultado não tem `.blend` e não entra num pipeline do Blender.
- **Desempenho no celular.** Não foi medido em GPU de celular real, só simulado. A resolução adaptativa protege a fluidez, mas em aparelhos fracos a imagem fica mais suave.
- **Precisão por qualidade.** Com a = 0,99 e qualidade Baixa, alguns raios rente à órbita de fótons não terminam e saem pretos. A borda achatada da sombra desloca cerca de 1 pixel.
- **Disco simplificado.** É um disco fino idealizado, não uma simulação de plasma (GRMHD).

## Fontes

- O. James, E. von Tunzelmann, P. Franklin, K. S. Thorne (2015). [*Gravitational lensing by spinning black holes in astrophysics, and in the movie Interstellar*](https://arxiv.org/abs/1502.03808). Classical and Quantum Gravity 32, 065001.
- J. M. Bardeen (1973). *Timelike and null geodesics in the Kerr metric*. Em *Black Holes* (Les Houches).
- I. D. Novikov, K. S. Thorne (1973). *Astrophysics of black holes*. Em *Black Holes* (Les Houches).
- C. Wyman, P.-P. Sloan, P. Shirley (2013). *Simple analytic approximations to the CIE XYZ color matching functions*. JCGT 2(2).
- [Canal Poly3Blend](https://www.youtube.com/@Poly3Blend-fm6bf/videos), autor do tutorial original.
- [Kammerbild, buraco negro de Interstellar com Geometry Nodes](https://lesterbanks.com/2022/06/how-to-make-an-a-interstellar-black-hole-with-blender/).
- [Christian Scubli, série em oito partes](https://digitalproduction.com/2020/07/08/schwarzes-loch-bauen-mit-blender/).
- [Blender Artists: luz e lente aproximadas com Geometry Nodes](https://blenderartists.org/t/realistic-black-hole-with-accurate-light-orbits-and-lensing/1632820).
- [Blender Artists: render 4K de 37 min em GPU de notebook](https://blenderartists.org/t/sigma-b-4k-poster-with-breakdown/1510552).
- [Esfera transparente com refração ajustada para a lente](https://orlox.github.io/posts/2026-03-04-blender).
- [*Interstellar* sem Doppler: discussão no Wolfram Community](https://community.wolfram.com/groups/-/m/t/2017849).
