# transcribe

[English](README.md) · **Português**

Transcreve gravações com o modelo `gpt-transcribe` da OpenAI. Aceita conversas presenciais gravadas no celular ou num gravador (`.m4a`, `.mp3`, `.wav`…) e chamadas gravadas no PC (`.mka` de duas trilhas). Gera um `.md` legível e um `.json` com o resultado bruto e os metadados.

O áudio original nunca é modificado.

- **O áudio vai para a API da OpenAI.** Cada pessoa usa a própria chave e paga os próprios créditos (~US$ 0,27 por hora de áudio). Veja [Privacidade e consentimento](#privacidade-e-consentimento).
- **Sistemas:** a transcrição deve funcionar em Linux, macOS e Windows. A gravação de chamadas (`record-call`) hoje só funciona no Linux. Ver [Instalação](#instalação-em-cada-computador).
- **Como foi feito:** com o Claude Code, como exemplo de IA generativa para ferramentas pessoais úteis. Ver [Como foi feito](#como-foi-feito).

## Organização

Gravações, transcrições e glossários ficam em `conversations/`, dentro do clone, separados por assunto, com uma pasta por conversa:

```
conversations/
  keywords.txt                      glossário base, usado em toda conversa
  trabalho/                         um assunto: conversas do trabalho
    keywords.txt                    glossário do assunto
    2026-10-28_reuniao-arquitetura/ uma pasta por conversa: áudio, transcrição e o que mais for dela
      2026-10-28_reuniao-arquitetura.m4a
      2026-10-28_reuniao-arquitetura.md
      2026-10-28_reuniao-arquitetura.json
    2026-11-05_reuniao-cliente/     uma chamada gravada no PC: .mka (duas trilhas), .md e .json
  pessoal/                          outro assunto
    keywords.txt
```

- **`conversations/` é sua e não vai para este repositório** (ver `.gitignore`). Para levar os glossários a outro computador, ela pode ser um repositório Git **privado** seu, clonado em `conversations/`. Nesse caso, versione só os `keywords.txt` (e notas, se quiser): áudio e transcrições não devem ir para Git nenhum.
- **Novo assunto:** crie `conversations/<assunto>/`, com um `keywords.txt` se tiver vocabulário próprio. Pode haver subpastas (ex.: `conversations/trabalho/cliente-x/`).
- **Glossário em camadas:** a CLI junta o `keywords.txt` de cada pasta entre a raiz do repositório e o áudio: o de `conversations/`, depois o do assunto, e assim por diante. Termos gerais vão no de `conversations/`, e nomes de pessoas, clientes e produtos vão no do assunto.
- **Notas para o Claude Code:** se existir, o `conversations/NOTES.md` é carregado pelo `CLAUDE.md` do repositório. É o lugar para o que só vale para você (suas máquinas, conversas já feitas, próximos passos).
- **Uma pasta por conversa:** `conversations/<assunto>/AAAA-MM-DD_assunto-curto/`, com o áudio com o mesmo nome: o arquivo copiado do celular ou do gravador, ou o `.mka` que o `record-call` grava ali. O `.json` guarda o hash para identificar a origem.

## Guia rápido

Antes de tudo, em cada computador: [Instalação](#instalação-em-cada-computador). Para conferir se está tudo certo:

```bash
cd ~/dev/transcript-pipeline && git pull
which ffmpeg uv transcribe record-call && echo ${OPENAI_API_KEY:+chave ok}
```

Os comandos abaixo rodam na raiz do repositório. Cada conversa ganha uma pasta própria, `conversations/<assunto>/AAAA-MM-DD_assunto-curto/` (ver [Organização](#organização)).

### Conversa presencial (celular ou gravador)

1. Grave no celular ou num gravador seguindo o [checklist](#gravação-presencial-celular-ou-gravador).
2. Crie a pasta e copie o áudio para ela, com o mesmo nome da pasta (por cabo ou nuvem, nunca por app de mensagem):

   ```bash
   mkdir -p conversations/trabalho/2026-11-04_reuniao-arquitetura
   # copie o arquivo para conversations/trabalho/2026-11-04_reuniao-arquitetura/2026-11-04_reuniao-arquitetura.m4a
   ```

3. Transcreva. No `-c`, conte quem participou e cite os nomes de pessoas, clientes e produtos que vão aparecer:

   ```bash
   transcribe conversations/trabalho/2026-11-04_reuniao-arquitetura/2026-11-04_reuniao-arquitetura.m4a -l pt \
     -c "Reunião de arquitetura de uma plataforma de telemetria, com o tech lead e o gerente de produto; citam LTE-M, MQTT e Grafana"
   ```

4. Revise o `.md` gerado na mesma pasta.

### Chamada no PC (Teams, Meet; hoje só no Linux)

1. Coloque o fone e confira em **Configurações → Som** se a entrada é o microfone USB ou o embutido, **nunca o do fone Bluetooth**, e a saída é o fone.
2. **Antes** de entrar na chamada, comece a gravar e confira os dois dispositivos que o comando mostra:

   ```bash
   record-call conversations/trabalho/2026-11-05_reuniao-cliente
   ```

   Se aparecer `warning: the default mic is a Bluetooth headset`, pare (Ctrl+C), troque o microfone e comece de novo.
3. No Teams ou no Meet, use o mesmo microfone e a mesma saída.
4. **Depois** de sair da chamada, pare a gravação com **Ctrl+C**.
5. Transcreva. No `-n`, dê os nomes das trilhas, com o seu primeiro e depois quem estava do outro lado:

   ```bash
   transcribe conversations/trabalho/2026-11-05_reuniao-cliente/2026-11-05_reuniao-cliente.mka -l pt -n "Eu,Cliente" \
     -c "Reunião com o cliente sobre a escolha entre NB-IoT e LTE-M para um rastreador"
   ```

6. Revise o `.md`: cada fala aparece como `[hh:mm:ss] **Nome:** …`.

Mais detalhes em [Gravação de chamadas no PC](#gravação-de-chamadas-no-pc-teams-meet).

### Problemas comuns

| Sintoma | Solução |
|---|---|
| Ao ouvir a gravação da chamada, só aparece a sua voz | O player toca só a primeira trilha. Use `ffplay -nodisp -autoexit -ast a:1 arquivo.mka` ou, no VLC, Áudio → Faixa de áudio. |
| `already exists` | Nada é sobrescrito. Escolha outro nome de pasta, ou, para transcrever de novo, use `--force` no `transcribe`. |
| Um nome ou termo saiu errado | Cite-o no `-c` e acrescente-o ao `keywords.txt` do assunto. O que ainda ficar errado, corrija à mão no `.md`. |
| `transcribe: command not found` ou `record-call: command not found` | Rode `uv tool install --editable . --force` na raiz do repositório. |

## Instalação (em cada computador)

O código fica no GitHub; a configuração local (ffmpeg, uv, API key) precisa ser feita uma vez em cada máquina.

| Sistema | `transcribe` (qualquer gravação) | `record-call` (chamadas) |
|---|---|---|
| **Linux** (Ubuntu 24.04, PipeWire) | testado | testado |
| **macOS** | deve funcionar; não testado | falta fazer ([ver abaixo](#macos-não-testado)) |
| **Windows** | deve funcionar; não testado | falta fazer ([ver abaixo](#windows-não-testado)) |

**1. Instale o ffmpeg e o uv**, conforme o sistema:

- **Linux:**

  ```bash
  sudo apt install ffmpeg
  curl -LsSf https://astral.sh/uv/install.sh | sh    # instala o uv em ~/.local/bin
  ```

- **macOS:** `brew install ffmpeg uv`
- **Windows:** `winget install Gyan.FFmpeg astral-sh.uv`

**2. Clone e instale:**

```bash
git clone https://github.com/JoaoBerlese/transcript-pipeline.git ~/dev/transcript-pipeline
cd ~/dev/transcript-pipeline
uv run pytest                     # confere o ambiente; não gasta créditos
uv tool install --editable .      # deixa os comandos `transcribe` e `record-call` no PATH
```

Com `--editable`, os comandos rodam direto do código do repositório: depois de um `git pull`, as mudanças já valem, sem reinstalar. Só é preciso repetir o `uv tool install --editable . --force` quando o `pyproject.toml` muda (dependências, comandos novos ou versão).

**3. Crie a sua pasta `conversations/`**, com um glossário base a partir do exemplo:

```bash
mkdir -p conversations && cp keywords.example.txt conversations/keywords.txt
```

A pasta é ignorada pelo Git deste repositório (ver [Organização](#organização)).

**4. Crie uma API key e exporte-a** no arquivo de inicialização do shell: `~/.bashrc` no Linux, `~/.zshrc` no macOS. No Windows, use `setx OPENAI_API_KEY sk-...` e abra um terminal novo. O passo a passo (cadastro, créditos, chave e verificação gratuita) está em [`docs/openai-setup.md`](docs/openai-setup.md), em inglês.

```bash
export OPENAI_API_KEY=sk-...
export TRANSCRIBE_LANGUAGES=pt    # opcional
export TRANSCRIBE_NAMES="Eu,Remoto"   # opcional: nomes das trilhas de uma chamada (microfone primeiro)
```

### Linux: gravação de chamadas

Para gravar chamadas no PC, o sistema precisa usar **PipeWire** com o servidor PulseAudio dele (`pipewire-pulse`). Esse é o padrão do Ubuntu 24.04, mas confira:

```bash
systemctl --user is-active pipewire pipewire-pulse wireplumber   # três vezes "active"
wpctl status                     # lista os dispositivos; o * marca o padrão
ffmpeg -hide_banner -sources pulse   # o ffmpeg precisa enxergar as fontes (microfones e "Monitor of ...")
```

Se faltar algum desses serviços, instale com `sudo apt install pipewire-pulse wireplumber` e reinicie a sessão.

### macOS (não testado)

O `transcribe` não depende do sistema. O `record-call` ainda não existe para o macOS, que não tem um monitor da saída de áudio. Um caminho provável:

- instalar o [BlackHole](https://github.com/ExistentialAudio/BlackHole), um driver de áudio virtual;
- criar um *Multi-Output Device* (fone + BlackHole), para ouvir a chamada e capturá-la ao mesmo tempo;
- criar um *Aggregate Device* (microfone + BlackHole), para as duas trilhas ficarem no mesmo relógio;
- gravar com `ffmpeg -f avfoundation` e separar os canais em duas trilhas, `mic` e `remote`.

Contribuições são bem-vindas (ver [Contribuir](#contribuir)).

### Windows (não testado)

O `transcribe` não depende do sistema. O `record-call` ainda não existe para o Windows. O `ffmpeg` não grava o loopback do WASAPI direto. Os caminhos prováveis são:

- um cabo virtual (VB-CABLE) ou o "Mixagem estéreo", quando a placa oferece, via `ffmpeg -f dshow`;
- ou um utilitário pequeno que use o loopback do WASAPI.

Contribuições são bem-vindas (ver [Contribuir](#contribuir)).

## Gravação presencial (celular ou gravador)

Serve qualquer app ou aparelho que grave num arquivo de áudio: o gravador que vem no celular (Android ou iPhone), outro app de gravação ou um gravador portátil. O `transcribe` aceita qualquer formato que o `ffmpeg` leia (`.m4a`, `.mp3`, `.wav`…).

O ambiente pesa mais que as configurações. Num lugar barulhento, como uma recepção, a voz pode ficar só ~7 dB acima do ruído de fundo.

**Configurações do app (os nomes variam):**

- **A maior qualidade disponível:** sem perda, ou AAC de 128 kbps ou mais. A API cobra por minuto, não por tamanho, e o pipeline já converte para FLAC mono 16 kHz.
- **Modo de gravação, se houver:**
  - o modo comum, para várias pessoas em volta da mesa;
  - um modo "entrevista" ou estéreo, para duas pessoas frente a frente com o celular entre elas. Cada microfone fica com um lado, o que pode ajudar a separar falantes no futuro.
  - Transcrição do próprio app não é necessária.
- **Microfone Bluetooth desligado.** O microfone dos fones usa banda estreita e só capta quem está com o fone.
- **Supressão de ruído ou "foco na voz" desligados.** O modelo lida melhor com ruído do que com os artefatos desses filtros.

**Na hora de gravar:**

- [ ] Sala fechada, longe de corredor, entrada ou ar-condicionado barulhento.
- [ ] Celular deitado na mesa, entre os falantes, a menos de 1 m de cada um, longe da ventoinha do notebook.
- [ ] Algo macio embaixo (um caderno ou um pano) para abafar batidas na mesa.
- [ ] Modo **Não perturbe** ligado, porque as chamadas e a vibração das notificações entram no áudio.

**Para passar ao PC:** use cabo USB, AirDrop, Quick Share ou nuvem com o arquivo original. Não mande por app de mensagem (WhatsApp, Telegram…), que recomprime o áudio.

## Gravação de chamadas no PC (Teams, Meet)

Hoje só no Linux (ver [Instalação](#instalação-em-cada-computador)).

O `record-call` grava a chamada num único `.mka` com **duas trilhas** FLAC (48 kHz, mono):

- **trilha 1 (`mic`):** o microfone padrão do sistema, ou seja, você;
- **trilha 2 (`remote`):** o *monitor* da saída padrão, ou seja, tudo o que toca no fone (as outras pessoas).

Como captura o áudio do sistema, funciona com qualquer app ou navegador. As trilhas separadas identificam quem falou de forma confiável. Com três ou mais pessoas do outro lado, porém, a trilha remota continua misturada.

```bash
record-call conversations/trabalho/2026-11-03_reuniao    # grava em .../2026-11-03_reuniao/2026-11-03_reuniao.mka; Ctrl+C para parar
record-call --list                                   # lista as fontes, para usar com --mic/--remote
```

**Antes de cada chamada:**

- [ ] **Use fone.** Com caixa de som, o microfone capta as outras pessoas, e as falas saem duplicadas nas duas trilhas.
- [ ] **Fique sozinho na sala**, ou saiba o que esperar. Quem está ao seu lado e também está na chamada chega às duas trilhas: pelo próprio microfone, na `remote`, e pelo seu, na `mic`. As falas dessa pessoa saem duas vezes, uma delas com o seu nome.
- [ ] No app, deixe o **mesmo microfone e a mesma saída** que o sistema usa por padrão. Os dois aparecem quando o `record-call` começa.
- [ ] **Não use o microfone de um fone Bluetooth.** Ele muda o fone para o modo chamada (HFP), que tem som pior e troca a saída de áudio. Prefira um microfone USB ou o embutido. O `record-call` avisa se o microfone padrão for Bluetooth.
- [ ] Comece a gravar antes de entrar na chamada e pare (Ctrl+C) depois de sair. As notificações do sistema também entram na trilha remota.

**Para ouvir:** a maioria dos players toca só a primeira trilha (o microfone). Para ouvir a remota, use `ffplay -nodisp -autoexit -ast a:1 arquivo.mka` ou, no VLC, Áudio → Faixa de áudio.

Para transcrever, passe o `.mka` ao `transcribe`, com o nome de cada trilha (microfone primeiro):

```bash
transcribe conversations/trabalho/2026-11-03_reuniao/2026-11-03_reuniao.mka -l pt -n "Eu,Cliente" -c "Reunião com o cliente sobre o rastreador"
```

O resultado intercala as falas por horário, com o nome de quem falou:

```
[00:00:05] **Eu:** Para o rastreador, a ideia é começar com LTE-M.
[00:00:09] **Cliente:** Certo, e o NB-IoT fica para a segunda fase.
```

## Opções do `transcribe`

```bash
transcribe conversations/trabalho/2026-10-28_reuniao-arquitetura/2026-10-28_reuniao-arquitetura.m4a -l pt -c "O CTO e o tech lead alinham a arquitetura da plataforma"
transcribe conversations/pessoal/2026-11-03_aula-de-ingles/2026-11-03_aula-de-ingles.m4a -l pt,en
```

O mesmo comando serve para uma gravação presencial e para o `.mka` de uma chamada. Ele gera o `.md` e o `.json` ao lado do áudio (ou na pasta indicada em `-o`). Ele não sobrescreve transcrições existentes sem `--force`.

| Opção | Para quê |
|---|---|
| `-k, --keywords ARQ` | Glossário extra (um termo por linha; formato em [`keywords.example.txt`](keywords.example.txt)), somado aos `keywords.txt` das pastas entre a raiz e o áudio, que entram sempre. Padrão: `TRANSCRIBE_KEYWORDS`, ou nenhum. |
| `-l, --lang pt,en` | Idiomas esperados. Se omitido, a detecção é automática. |
| `-c, --context TEXTO` | Descrição curta da conversa: tema, participantes e nomes de pessoas, clientes e produtos citados. Vai como prompt para o modelo, e acerta nomes que o glossário sozinho não acerta. |
| `-n, --names A,B` | Só para chamadas (`.mka` de duas trilhas): nome de quem fala em cada trilha, microfone primeiro. Padrão: `TRANSCRIBE_NAMES`, ou `Mic,Remote`. |
| `--chunk-minutes N` | Tamanho máximo de cada pedaço enviado à API (padrão: 10). Não vale para chamadas. |

## Como funciona

1. O `ffprobe` lê a duração e o script calcula o SHA-256 do arquivo original.
2. O `ffmpeg silencedetect` encontra pausas, e o áudio é dividido em pedaços de até 10 min, sempre cortando na pausa mais longa perto do limite para não partir palavras. O limiar de pausa fica 5 dB abaixo do volume médio da gravação, para funcionar também em lugares com ruído. Cada pedaço é convertido para FLAC mono 16 kHz, sem perda, e fica num diretório temporário.
3. Cada pedaço vai para o `gpt-transcribe` com as `keywords`, os idiomas e um prompt formado pelo contexto mais o final do texto do pedaço anterior, para dar continuidade.
4. A saída é montada assim:
   - **`.md`**: texto com uma marcação `[hh:mm:ss]` no início de cada pedaço.
   - **`.json`**: hash e metadados da origem, parâmetros usados e texto, idiomas detectados e uso de cada pedaço.

**Chamadas (`.mka` de duas trilhas):** cada trilha é de uma pessoa, então o corte é por turno de fala, não em pedaços de 10 min.

1. Cada trilha passa por um filtro passa-altas de 100 Hz, que tira o ronco grave do microfone. Depois, o nível de cada janela de 100 ms indica onde há fala: tudo o que fica 10 dB acima do ruído de fundo da trilha, e nunca abaixo de -50 dB.
2. As falas de uma pessoa se juntam num turno até a outra começar a falar. Interjeições de menos de 1 s ("uhum") não quebram o turno. Uma pausa de 3 s ou mais, ou um turno que passe de 2 min, também fecha o turno.
3. Só os turnos vão para a API, em ordem cronológica, cada um com o final do turno anterior no prompt. O silêncio não é enviado.
4. No `.md`, cada turno vira uma linha com horário e nome. No `.json`, cada pedaço guarda a trilha e o falante.

Se a API falhar no meio, o que já foi transcrito é salvo e marcado como **INCOMPLETE**.

## Limitações

- O `gpt-transcribe` devolve só texto. Os timestamps existem apenas por pedaço, não por frase, e não há identificação de falantes. Nas chamadas gravadas com o `record-call`, o falante vem da trilha. Nas gravações do celular e entre várias pessoas do outro lado da chamada (a trilha remota fica misturada), a atribuição de falantes pode ser feita depois por um LLM.
- Nas chamadas, cada turno é uma requisição. A API cobra por segundo arredondado para cima, com mínimo de 2 s, então o total fica ~10% acima do áudio enviado. Isso compensa, porque o silêncio não é enviado.
- O custo estimado mostrado (US$ 0,0045/min) é o preço de tabela de out/2026 e serve só como referência.

## Privacidade e consentimento

- O áudio e o contexto (`-c`) vão para a API da OpenAI, com a conta de quem transcreve. Se a conversa é de trabalho, veja se a empresa permite.
- Avise as pessoas de que a conversa está sendo gravada e peça o consentimento delas.
- Nada de `conversations/` vai para este repositório. Se você versionar a sua pasta, use um repositório privado e deixe áudio e transcrições fora dele.

## Contribuir

Melhorias são bem-vindas, em especial o `record-call` no macOS e no Windows.

1. Faça um fork e crie uma branch.
2. Rode `uv run pytest`. Os testes simulam o ffmpeg e a OpenAI e não gastam créditos.
3. Abra um pull request.

Use exemplos genéricos no código, nos testes e na documentação. Nada de nomes de pessoas, clientes ou projetos reais. A documentação é em inglês; o `README.md` é a referência, e toda mudança nele vale também para este arquivo, no mesmo pull request. As decisões do projeto estão no [`CLAUDE.md`](CLAUDE.md).

## Como foi feito

Esta é uma ferramenta pessoal pequena, feita em conversa com o [Claude Code](https://claude.com/claude-code) a partir de outubro de 2026. Ela é também um exemplo de IA generativa usada para construir algo útil para si mesmo:

- **O autor decide; o Claude Code faz o trabalho braçal.** O autor, um engenheiro de embarcados e IoT, descreveu o objetivo e tomou as decisões. O Claude Code escreveu o código, os testes e a documentação, rodou a CLI em gravações reais e mediu o áudio com o `ffmpeg` (ruído de fundo, vazamento entre trilhas, sincronia) para apoiar cada decisão com números.
- **Começou grande e foi cortado.** A primeira visão, um `AGENTS.md` esboçado com o ChatGPT, tinha processo demais. Ela foi trocada por um princípio só, simplicidade acima de tudo. O que ainda era útil foi para [`docs/future-ideas.md`](docs/future-ideas.md).
- **O `CLAUDE.md` é a memória do projeto.** Toda sessão começa por ele: objetivo, princípios, decisões técnicas com o porquê e lições. As notas pessoais (máquinas, conversas já feitas, próximos passos) ficam em `conversations/NOTES.md`, fora deste repositório, e o `CLAUDE.md` as importa. O mesmo arranjo serve para qualquer pessoa que clonar o repositório.
- **Os dados reais guiaram o desenho.** Um limiar fixo de silêncio (-35 dB) não achou nenhuma pausa numa gravação barulhenta, e o limiar virou relativo ao volume médio. O ronco de um microfone de notebook abaixo de 150 Hz levou ao passa-altas de 100 Hz na detecção de fala. O microfone de um fone Bluetooth cortou a trilha em ~8 kHz, e o `record-call` passou a avisar.
- **Os testes nunca gastam créditos.** O ffmpeg, o `wpctl` e a OpenAI são simulados, e a suíte roda em menos de um segundo.
- **Lições sobre a qualidade da transcrição:**
  - o glossário corrige a grafia do que o modelo ouviu bem, mas não conserta o que ele ouviu errado;
  - citar no contexto os nomes de pessoas, clientes e produtos ajuda mais;
  - o contexto precisa descrever o que a conversa de fato tratou, porque assunto citado mas não falado vira palavra inventada;
  - rodar, ler, reescrever o contexto e rodar de novo funciona.
- **As transcrições são a entrada do passo seguinte.** Elas vão como contexto para LLMs (Claude, ChatGPT), para resumos, decisões e próximos passos.

## Testes

```bash
uv run pytest
```

## Licença

[MIT](LICENSE).
