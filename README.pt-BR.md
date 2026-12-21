# transcribe

[English](README.md) · **Português**

Transcreve gravações com o modelo `gpt-transcribe` da OpenAI. Aceita conversas presenciais gravadas no celular ou num gravador (`.m4a`, `.mp3`, `.wav`…) e chamadas gravadas no PC (`.mka` de duas trilhas). Gera um `.md` legível e um `.json` com o resultado bruto e os metadados.

O áudio original nunca é modificado.

- **O áudio vai para a API da OpenAI.** Cada pessoa usa a própria chave e paga os próprios créditos (~US$ 0,27 por hora de áudio). Veja [Privacidade e consentimento](#privacidade-e-consentimento).
- **Sistemas:** a transcrição foi testada no Linux, no Windows e no macOS. A gravação de chamadas (`record-call`) funciona no Linux e, com o driver de áudio virtual BlackHole, no macOS. Ver [Instalação](#instalação-em-cada-computador).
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

No Windows (PowerShell):

```powershell
cd ~\dev\transcript-pipeline; git pull
Get-Command ffmpeg, uv, transcribe | Select-Object Name, Source; if ($env:OPENAI_API_KEY) { 'chave ok' }
```

Os comandos abaixo estão escritos para bash (Linux) e zsh (macOS). A maioria também roda como está no PowerShell; para os poucos que mudam, ver [Windows: PowerShell](#powershell). Eles rodam na raiz do repositório. Cada conversa ganha uma pasta própria, `conversations/<assunto>/AAAA-MM-DD_assunto-curto/` (ver [Organização](#organização)).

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

### Chamada no PC (Teams, Meet; Linux e macOS)

No macOS, configure antes o BlackHole, uma vez só (ver [macOS](#macos)).

1. Coloque o fone e confira em **Configurações → Som** se a entrada é o microfone USB ou o embutido, **nunca o do fone Bluetooth**, e a saída é o fone (no macOS, o dispositivo de saída múltipla com o fone e o BlackHole).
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
| `ffmpeg, ffprobe not found on PATH` | Instale o ffmpeg (passo 1 da [Instalação](#instalação-em-cada-computador)) e abra um terminal novo. |
| Um comando ou variável recém-instalado não é encontrado (Windows) | O `winget` e o `setx` só valem nos terminais abertos depois. Abra um terminal novo. |
| `os error 4551` ou `An Application Control policy has blocked this file` (Windows) | O Smart App Control bloqueou o Python do uv. Ver [Windows](#windows). |
| `record-call only works on Linux and macOS for now` | O `record-call` ainda não tem versão para Windows. Gravações do celular ou do gravador transcrevem em qualquer sistema. No Windows, o microfone do PC pode ser gravado com o ffmpeg (ver [Windows](#gravação-com-o-microfone-do-pc)). |
| `At least one output file must be specified` (ffmpeg), e a linha seguinte roda como um comando à parte | Um comando longo quebrou em dois ao colar. Guarde o caminho numa variável (`$f = "..."`), como em [Gravação com o microfone do PC](#gravação-com-o-microfone-do-pc). |

## Instalação (em cada computador)

O código fica no GitHub; a configuração local (git, ffmpeg, uv, API key) precisa ser feita uma vez em cada máquina.

| Sistema | `transcribe` (qualquer gravação) | `record-call` (chamadas) |
|---|---|---|
| **Linux** (Ubuntu 24.04, PipeWire) | testado | testado |
| **macOS** (macOS 27, Apple Silicon M2) | testado | testado, com o BlackHole ([ver abaixo](#macos)) |
| **Windows** (Windows 11, PowerShell 5.1) | testado | falta fazer; só o microfone do PC pode ser gravado com o ffmpeg ([ver abaixo](#windows)) |

**1. Instale o git, o ffmpeg e o uv**, conforme o sistema:

- **Linux:**

  ```bash
  sudo apt install git ffmpeg
  curl -LsSf https://astral.sh/uv/install.sh | sh    # instala o uv em ~/.local/bin
  ```

- **macOS**, com o [Homebrew](https://brew.sh): `brew install git ffmpeg uv`
- **Windows:**

  ```powershell
  winget install Git.Git Gyan.FFmpeg astral-sh.uv Python.Python.3.12
  setx UV_PYTHON_PREFERENCE only-system    # faz o uv usar o Python do python.org (ver Windows, abaixo)
  ```

  Depois abra um terminal novo, para ele enxergar os comandos novos.

**2. Clone e instale:**

```bash
git clone https://github.com/JoaoBerlese/transcript-pipeline.git ~/dev/transcript-pipeline
cd ~/dev/transcript-pipeline
uv run pytest                     # confere o ambiente; não gasta créditos
uv tool install --editable .      # deixa os comandos `transcribe` e `record-call` no PATH
```

No Windows (o PowerShell não expande o `~` nos argumentos de outros programas, como o git):

```powershell
git clone https://github.com/JoaoBerlese/transcript-pipeline.git "$HOME\dev\transcript-pipeline"
cd "$HOME\dev\transcript-pipeline"
uv run pytest
uv tool install --editable .
```

Com `--editable`, os comandos rodam direto do código do repositório: depois de um `git pull`, as mudanças já valem, sem reinstalar. Só é preciso repetir o `uv tool install --editable . --force` quando o `pyproject.toml` muda (dependências, comandos novos ou versão).

**3. Crie a sua pasta `conversations/`**, com um glossário base a partir do exemplo:

```bash
mkdir -p conversations && cp keywords.example.txt conversations/keywords.txt
```

No Windows (PowerShell):

```powershell
mkdir conversations; cp keywords.example.txt conversations\keywords.txt
```

A pasta é ignorada pelo Git deste repositório (ver [Organização](#organização)).

**4. Crie uma API key e exporte-a.** O passo a passo (cadastro, créditos, chave e verificação gratuita) está em [`docs/openai-setup.md`](docs/openai-setup.md), em inglês. No Linux e no macOS, acrescente as linhas ao arquivo de inicialização do shell (`~/.bashrc` no Linux, `~/.zshrc` no macOS):

```bash
export OPENAI_API_KEY=sk-...
export TRANSCRIBE_LANGUAGES=pt    # opcional
export TRANSCRIBE_NAMES="Eu,Remoto"   # opcional: nomes das trilhas de uma chamada (microfone primeiro)
```

No Windows, o `setx` grava cada variável para o seu usuário. Rode uma vez e abra um terminal novo:

```powershell
setx OPENAI_API_KEY sk-...
setx TRANSCRIBE_LANGUAGES pt          # opcional
setx TRANSCRIBE_NAMES "Eu,Remoto"     # opcional
```

### Linux: gravação de chamadas

Para gravar chamadas no PC, o sistema precisa usar **PipeWire** com o servidor PulseAudio dele (`pipewire-pulse`). Esse é o padrão do Ubuntu 24.04, mas confira:

```bash
systemctl --user is-active pipewire pipewire-pulse wireplumber   # três vezes "active"
wpctl status                     # lista os dispositivos; o * marca o padrão
ffmpeg -hide_banner -sources pulse   # o ffmpeg precisa enxergar as fontes (microfones e "Monitor of ...")
```

Se faltar algum desses serviços, instale com `sudo apt install pipewire-pulse wireplumber` e reinicie a sessão.

### macOS

Rodado num MacBook Air M2 (Apple Silicon) com macOS 27, o ffmpeg 7.1 do Homebrew e Python 3.12: o `uv run pytest` passa, e transcrições reais pela API saíram como esperado: um `.m4a` de 20 s bateu palavra por palavra com o texto falado (termos técnicos inclusive), e um `.mka` de duas trilhas foi cortado nos turnos certos, cada um com o falante certo.

- **Instalação:** o Homebrew instala o git, o ffmpeg e o uv (passo 1); no Apple Silicon, eles ficam em `/opt/homebrew/bin`. O shell padrão é o zsh, então o arquivo de inicialização é o `~/.zshrc`. Os comandos bash deste README funcionam no zsh sem mudança.
- **Python:** o uv usa o Python 3.12 do Homebrew, se houver, ou o baixa, como no Linux.

**Gravação de chamadas.** O macOS não tem um monitor da saída de áudio, então o `record-call` captura o outro lado pelo [BlackHole](https://github.com/ExistentialAudio/BlackHole), um driver de áudio virtual. Configure uma vez:

1. Instale (ele pede a sua senha e pode pedir para sair e entrar de novo na sessão):

   ```bash
   brew install --cask blackhole-2ch
   ```

2. Abra o **Configuração de Áudio e MIDI** (Audio MIDI Setup), clique em **+** → **Criar Dispositivo de Saída Múltipla**, e marque primeiro o fone e depois o **BlackHole 2ch**. Com o fone como dispositivo principal, marque também *Correção de Deriva* no BlackHole. Assim o som vai para o fone e para o BlackHole ao mesmo tempo.
3. Antes de cada chamada, escolha esse dispositivo de saída múltipla como saída em **Ajustes do Sistema → Som** e como alto-falante no Teams/Meet. O microfone continua sendo o seu (embutido ou USB), nunca o BlackHole.

Depois disso, o `record-call` funciona como no Linux:

- a trilha 1 (`mic`) é a entrada padrão (o `default` do avfoundation), e a trilha 2 (`remote`) é a primeira entrada cujo nome começa com `BlackHole`;
- o `record-call --list` lista as entradas de áudio, por índice e nome, para usar com `--mic`/`--remote`;
- o comando para se faltar o BlackHole, avisa se a saída padrão não parece um dispositivo de saída múltipla (a trilha remota sairia muda) e avisa sobre microfone Bluetooth;
- na primeira gravação, o macOS pergunta se o terminal pode usar o microfone (Ajustes do Sistema → Privacidade e Segurança → Microfone).

As duas trilhas vêm de dois dispositivos do CoreAudio num único processo do `ffmpeg`; eles não compartilham um relógio, então podem se afastar. A estimativa é de uma fração de segundo por hora, o que não atrapalha o corte em turnos, mas chamadas longas ainda não foram testadas. Testado no M2: uma chamada real de 2 minutos com um fone com fio (o microfone dele como entrada, e o fone mais o BlackHole num dispositivo de saída múltipla como saída). As duas trilhas foram gravadas, a `mic` pelo fone e a `remote` pelo BlackHole, e a transcrição atribuiu cada fala ao falante certo. A recusa sem o BlackHole também foi testada.

**Nível do microfone:** nesse teste, o microfone do fone chegou a 0 dB de pico, o limite antes de saturar. Se a voz sair alta demais, baixe o volume de entrada em **Ajustes do Sistema → Som → Entrada**, mirando picos entre -10 e -6 dB.

### Windows

O `transcribe` foi testado no Windows 11, no Windows PowerShell 5.1: os testes passam, e gravações reais (do celular e do `record-call`) saíram com os mesmos cortes que no Linux. Gravar o microfone do PC com o ffmpeg também funciona (ver [abaixo](#gravação-com-o-microfone-do-pc)); gravar chamadas, ainda não.

**Smart App Control.** Com o Smart App Control ligado (Windows 11), o Python que o uv baixa não roda dentro de um ambiente virtual. O uv cria no `.venv` um lançador `python.exe` sem assinatura, o Windows o bloqueia, e o `uv run` falha com `os error 4551` ("An Application Control policy has blocked this file"). O Python do python.org evita isso, porque o lançador dele é assinado, e assim o Smart App Control pode continuar ligado. Por isso o passo 1 instala o `Python.Python.3.12` e define `UV_PYTHON_PREFERENCE=only-system`. Se um `.venv` já tiver sido criado com o Python do próprio uv, apague-o, rode `uv run pytest` de novo e reinstale os comandos com `uv tool install --editable . --force`.

#### PowerShell

A maioria dos comandos deste README roda como está no PowerShell, inclusive com `/` nos caminhos. Onde muda:

| bash / zsh | PowerShell 5.1 |
|---|---|
| `a && b` | `a; b` (ou `a; if ($?) { b }`, para parar quando `a` falha) |
| `\` no fim da linha, para continuar o comando | `` ` `` (crase) |
| `export VAR=valor` | `$env:VAR = "valor"` (só neste terminal) ou `setx VAR valor` (nos terminais novos) |
| `mkdir -p a/b` | `mkdir a/b` (cria as pastas intermediárias também) |
| `which cmd` | `Get-Command cmd` |
| `~/dev/...` como argumento de outro programa (git…) | `"$HOME\dev\..."` |

#### Gravação com o microfone do PC

Enquanto o `record-call` não existe no Windows, o ffmpeg sozinho grava o microfone do PC: uma conversa presencial em volta do computador, ou um teste com a sua própria voz. Isso foi testado no Windows 11 com um microfone USB, e a transcrição saiu exata.

1. Descubra o nome do microfone. A lista termina com `Error opening input file dummy`, o que é esperado:

   ```powershell
   ffmpeg -hide_banner -list_devices true -f dshow -i dummy
   ```

   Procure as linhas que terminam em `(audio)`, como `"Microphone (USB PnP Sound Device)" (audio)`.
2. Crie a pasta da conversa e grave nela. Guardar o caminho numa variável deixa as linhas curtas, e assim elas não quebram ao colar:

   ```powershell
   mkdir conversations\trabalho\2026-11-04_reuniao-arquitetura
   $f = "conversations\trabalho\2026-11-04_reuniao-arquitetura\2026-11-04_reuniao-arquitetura.flac"
   ffmpeg -f dshow -i "audio=Microphone (USB PnP Sound Device)" -ac 1 -ar 48000 -c:a flac $f
   ```

   Aperte **q** para parar. O `-ac 1 -ar 48000` grava em mono a 48 kHz, como o `record-call` faz no Linux.
3. Transcreva, no mesmo terminal:

   ```powershell
   transcribe $f -l pt -c "Reunião de arquitetura com o tech lead"
   ```

**Nível do microfone:** se a voz sair baixa, aumente o volume de entrada do microfone em **Configurações → Sistema → Som → Entrada**. Mire em picos entre -10 e -6 dB. No teste, um microfone USB no volume padrão chegou a só -23 dB de pico, sobre -75 dB de ruído, e mesmo assim a transcrição saiu exata.

#### Gravação de chamadas

O `record-call` ainda não existe para o Windows, e o comando avisa isso. O `ffmpeg` não grava o loopback do WASAPI direto. Os caminhos prováveis são:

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

Linux e macOS (ver [Instalação](#instalação-em-cada-computador); no macOS, configure antes o BlackHole, ver [macOS](#macos)).

O `record-call` grava a chamada num único `.mka` com **duas trilhas** FLAC (48 kHz, mono):

- **trilha 1 (`mic`):** o microfone padrão do sistema, ou seja, você;
- **trilha 2 (`remote`):** o *monitor* da saída padrão (no macOS, o BlackHole), ou seja, tudo o que toca no fone (as outras pessoas).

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

Melhorias são bem-vindas, em especial o `record-call` no Windows.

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
