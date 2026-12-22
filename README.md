<div align="center">
  <h1>Jarvis Local Assistant</h1>
  <p><strong>Assistente de automação desktop com comandos de voz para executar rotinas do sistema, abrir aplicações e agilizar tarefas repetitivas de suporte técnico — rodando 100% localmente.</strong></p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/Speech--to--Text-Local-6C63FF?style=flat-square" alt="Speech to Text" />
    <img src="https://img.shields.io/badge/Linux%20%7C%20Windows-0078D6?style=flat-square&logo=linux&logoColor=white" alt="Linux and Windows" />
    <img src="https://img.shields.io/badge/Privacy--First-Offline-2EA44F?style=flat-square" alt="Offline Privacy" />
    <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License MIT" />
  </p>
</div>

---

## 📑 Índice
- [Sobre o Projeto](#-sobre-o-projeto)
- [Principais Funcionalidades](#-principais-funcionalidades)
- [Arquitetura](#-arquitetura)
- [Estrutura de Pastas](#-estrutura-de-pastas)
- [Comandos Suportados](#-comandos-suportados)
- [Memória e Consulta na Internet](#-memória-e-consulta-na-internet)
- [Backup e Transporte da Memória](#-backup-e-transporte-da-memória)
- [Voz Estilo Jarvis](#-voz-estilo-jarvis)
- [Navegador e Correção com Permissão](#-navegador-e-correção-com-permissão)
- [Microsoft 365 (SharePoint e Exchange)](#-microsoft-365-sharepoint-e-exchange)
- [Instalação e Inicialização Automática no Windows](#-instalação-e-inicialização-automática-no-windows)
- [Tela Intuitiva (Segundo Monitor)](#-tela-intuitiva-segundo-monitor)
- [Ele Também Faz Perguntas](#-ele-também-faz-perguntas)
- [Uma Mente que Pensa](#-uma-mente-que-pensa)
- [Ele Também Codifica](#-ele-também-codifica)
- [Stack Tecnológica](#-stack-tecnológica)
- [Setup Local](#-setup-local)
- [Variáveis de Ambiente](#-variáveis-de-ambiente)
- [Roadmap](#-roadmap)
- [Licença](#-licença)

---

## 💡 Sobre o Projeto

O **Jarvis Local Assistant** é um assistente de voz focado em **produtividade e privacidade**: todo o processamento de comandos e execução de automações acontece diretamente na máquina local, sem depender de envio contínuo de áudio para serviços de terceiros.

Ele foi pensado para acelerar a rotina diária de desenvolvimento e suporte técnico — abrindo ferramentas de trabalho, consultando status do sistema (CPU, RAM, IP, disco), executando scripts predefinidos e disparando atalhos de desktop apenas com comandos em português.

---

## ✨ Principais Funcionalidades

- [x] **Captura de áudio e transcrição por voz:** ativação por tecla de atalho ou *wake word* configurável
- [x] **Motor de intenções extensível:** mapeamento de frases naturais em português para ações locais via plugins/comandos
- [x] **Automação de sistema operacional:** abrir aplicativos, pastas, terminal e executar scripts autorizados em **Linux (Ubuntu)** e **Windows**
- [x] **Diagnóstico rápido por voz:** consulta instantânea de uso de CPU, memória, espaço em disco e endereço IP
- [x] **Feedback em voz (TTS):** confirmação falada local das ações executadas
- [x] **Lista de permissão (allowlist):** apenas comandos e scripts explicitamente cadastrados podem ser executados
- [x] **Memória que aprende com você:** guarda nome, fatos ensinados por voz e o histórico de interações num banco SQLite local
- [x] **Backup da memória por voz:** *"faz backup da sua memória"* salva uma cópia datada em `backups/` para levar a memória a outro desktop; a restauração só acontece com a sua confirmação
- [x] **Consulta na internet:** pesquisa via DuckDuckGo (sem chave de API) quando você pede, com resposta falada
- [x] **Navegador sob comando:** abre sites ditados e pesquisas no navegador padrão, sem controlar mouse/teclado
- [x] **Correção de código com permissão:** propõe ajustes simples em arquivos Python e só aplica após você confirmar, com backup
- [x] **Codifica de verdade:** *"cria um script que..."* gera código com a IA local (Ollama), mostra prévia na tela e só salva/executa com a sua confirmação
- [x] **Microsoft 365 sob comando:** abre SharePoint, Exchange/Outlook e o Microsoft 365 no seu navegador, onde você faz login com a sua conta
- [x] **Voz estilo Jarvis:** voz masculina calma e formal, estilo mordomo, com respostas educadas ("Pois não, senhor.")
- [x] **Instalador para Windows:** instala tudo e configura a inicialização automática ao ligar/logar, sem janela de terminal
- [x] **Tela intuitiva:** janela futurista para o segundo monitor mostrando status, comando ouvido e resposta, com holograma animado estilo filme que reage ao ouvir, pensar e falar
- [ ] **Integração opcional com LLM local (Ollama)** para interpretação avançada de comandos (em desenvolvimento)
- [ ] **Interface tray / overlay minimalista** com indicador de escuta (planejado)

---

## 🏗 Arquitetura

O projeto utiliza um pipeline modular dividido em **entrada → entendimento → execução segura → resposta**:

1. **Áudio & Wake (`core/listener.py`):** captura o microfone e converte fala em texto (Speech-to-Text).
2. **Roteador de Intenções (`core/router.py`):** normaliza o texto transcrito e identifica a intenção correspondente usando regras/palavras-chave registradas.
3. **Camada de Habilidades (`skills/`):** módulos isolados (sistema, aplicativos, rede, scripts) validados contra uma lista de comandos permitidos no arquivo de configuração.
4. **Síntese de Voz (`core/speaker.py`):** retorna confirmação auditiva usando motor TTS local.

---

## 📁 Estrutura de Pastas

```text
jarvis-local-assistant/
├── core/
│   ├── config.py              # Carregamento de .env e allowlist de comandos
│   ├── listener.py            # Captura de microfone e transcrição (STT)
│   ├── memory.py              # Memória persistente em SQLite (fatos + histórico)
│   ├── router.py              # Mapeamento de texto -> intenção -> skill
│   ├── speaker.py             # Resposta por voz local (TTS)
│   ├── runtime.py             # Log em arquivo e modo silencioso (pythonw)
│   ├── ui.py                  # Tela intuitiva (Tkinter, segundo monitor)
│   ├── ui_state.py            # Estado/histórico da tela (testável sem GUI)
│   ├── hologram.py            # Animação do holograma (anéis/pulso por estado)
│   └── web_search.py          # Consulta na internet (DuckDuckGo, sem chave)
├── skills/
│   ├── system_info.py         # CPU, RAM, disco, IP e uptime
│   ├── app_launcher.py        # Abertura de apps e pastas configuradas
│   ├── browser_actions.py     # Abrir sites/pesquisas no navegador (webbrowser)
│   ├── code_fixer.py          # Correção de código proposta, só com confirmação
│   ├── code_writer.py         # Codifica com IA local: prévia, confirmação, execução segura
│   ├── m365_actions.py        # Abrir SharePoint/Exchange/Microsoft 365 no navegador
│   └── script_runner.py       # Execução segura de scripts autorizados
├── config/
│   └── commands.example.yaml  # Exemplo de comandos e atalhos
├── scripts/
│   ├── install_windows.ps1    # Instalador Windows (venv, deps, atalho de startup)
│   └── uninstall_windows.ps1  # Remove só a inicialização automática
├── tests/                     # Testes unitários do roteador e skills
├── instalar_jarvis.bat        # Instalar com dois cliques (Windows)
├── iniciar_jarvis.bat         # Iniciar agora, sem terminal (Windows)
├── desinstalar_jarvis.bat     # Remover a inicialização automática (Windows)
├── main.py                    # Entry point do assistente
├── requirements.txt           # Dependências Python
├── .env.example               # Modelo de variáveis de ambiente
└── README.md
```

---
## 🎙 Comandos Suportados

Diga a wake word (padrão: **jarvis**) seguida do comando, em português:

| Comando | Ação |
| :--- | :--- |
| "jarvis, status do sistema" | Informa uso de CPU, memória e disco |
| "jarvis, qual é o IP" | Informa o endereço IP local |
| "jarvis, abrir navegador" | Abre a aplicação cadastrada na allowlist |
| "jarvis, abrir terminal" | Abre o terminal configurado |
| "jarvis, abrir vscode" | Abre o Visual Studio Code |
| "jarvis, rodar limpeza" | Executa o script autorizado `limpeza` |
| "jarvis, parar escuta" | Encerra o assistente |

Aplicações e scripts permitidos ficam em `config/commands.yaml`
(use `config/commands.example.yaml` como modelo). Nada fora dessa lista
é executado.

---

## 🧠 Memória e Consulta na Internet

O Jarvis aprende conforme você fala e pode pesquisar na internet quando
você pede — sem sair do espírito local do projeto: a memória fica num
banco **SQLite na sua máquina** (`data/jarvis_memory.db`, fora do Git) e
a pesquisa usa a API pública do **DuckDuckGo**, sem chave de API e sem
dependências novas (só a biblioteca padrão do Python).

### Ensinar e lembrar

| Você fala | O que acontece |
|---|---|
| `Jarvis, meu nome é Silas` | Guarda seu nome |
| `Jarvis, lembra que eu torço pro Fluminense` | Guarda um fato livre (também aceita `guarda que`, `anota que`, `aprende que`) |
| `Jarvis, qual é meu nome?` | Responde com o nome guardado |
| `Jarvis, o que você lembra de mim?` | Resume tudo o que aprendeu sobre você |
| `Jarvis, esquece meu nome` | Apaga só o nome |
| `Jarvis, esquece tudo` | Apaga toda a memória (fatos e histórico) |

Toda interação (comando + resposta) também é registrada no histórico da
memória, para evoluções futuras de contexto.

### Pesquisar na internet

| Você fala | O que acontece |
|---|---|
| `Jarvis, pesquisa por Fluminense campeão da Libertadores` | Consulta o DuckDuckGo e fala a resposta |
| `Jarvis, busca na internet previsão do tempo` | Idem (também aceita `procura na internet`, `consulta na internet`) |

Sem conexão ou sem resultado direto, ele avisa com uma mensagem amigável
em vez de travar.

### Variável de ambiente

```env
# Caminho do banco SQLite da memória (padrão: data/jarvis_memory.db)
MEMORY_DB=data/jarvis_memory.db
```

---

## 💾 Backup e Transporte da Memória

A memória inteira do Jarvis vive num arquivo só
(`data/jarvis_memory.db`), então dá para fazer backup e até levar a
memória para outro desktop:

| Você fala | O que acontece |
|---|---|
| `Jarvis, faz backup da sua memória` | Salva uma cópia datada em `backups/` (ex.: `backups/jarvis_memory_2026-12-21_0716.db`), segura mesmo com o Jarvis rodando |
| `Jarvis, salva sua memória` | Idem |
| `Jarvis, restaura sua memória` | Mostra o backup mais recente e **espera sua confirmação** (`confirma`/`cancela`); antes de restaurar, guarda um backup do estado atual |

**Levar a memória para outro desktop:**

1. Peça o backup por voz (ou copie direto `data/jarvis_memory.db`,
   com o Jarvis fechado).
2. Copie o arquivo para o outro computador (pendrive, nuvem etc.).
3. Instale o Jarvis lá e coloque o arquivo como
   `data/jarvis_memory.db` da nova instalação, com o Jarvis fechado.

Ele acorda no outro desktop lembrando de tudo. Para levar também as
configurações (voz, SharePoint da empresa etc.), copie junto o
arquivo `.env`. A pasta dos backups pode ser mudada com
`MEMORY_BACKUP_DIR` (padrão: `backups/`, fora do Git).

---

## 🎩 Voz Estilo Jarvis

Por padrão (`VOICE_STYLE=jarvis`), o Jarvis fala com uma voz **masculina,
calma e formal, estilo mordomo britânico** — e responde de forma educada:
*"Pois não, senhor."*, *"Às suas ordens."*, *"Como desejar, senhor."*

Ele escolhe a voz automaticamente entre as instaladas no sistema,
preferindo uma **voz masculina no idioma configurado** (`LANGUAGE`); se
não houver, tenta uma voz masculina britânica/inglesa. A velocidade
padrão do estilo é um pouco mais lenta (165 palavras/min) e, em motores
que suportam tom (espeak no Linux), a voz fica mais grave.

```env
VOICE_STYLE=jarvis   # jarvis (padrão) ou padrao
VOICE_RATE=165       # velocidade; TTS_RATE também é aceito
VOICE_PITCH=40       # tom 0-99, só onde o motor suporta (espeak/Linux)
VOICE_NAME=Daniel    # opcional: forçar uma voz pelo nome
```

> **Observação honesta:** não é a voz do filme nem de nenhum ator — é só
> o estilo. A voz concreta depende das vozes instaladas no seu sistema:
> no Windows, por exemplo, a voz masculina em português costuma ser a
> **Microsoft Daniel** (se ela não estiver instalada, o Jarvis usa a
> melhor voz disponível ou a padrão do Windows). Para instalar vozes no
> Windows: *Configurações → Hora e idioma → Fala → Adicionar vozes*.

---

## 🌐 Navegador e Correção com Permissão

O Jarvis pode realizar algumas tarefas por você — sempre com ações
nomeadas e previsíveis, e correção de código **somente com a sua
permissão antes de aplicar**.

### No navegador

| Você fala | O Jarvis faz |
| :--- | :--- |
| "abre o site github.com" (ou "github ponto com") | Abre o endereço no navegador padrão |
| "abre o youtube" / "abre o gmail" | Abre a página conhecida pelo nome |
| "pesquisa no navegador por previsão do tempo" | Abre a busca já com a sua pesquisa |
| "abre o navegador" | Abre o navegador na página de busca |

### Correção de código com a sua permissão

1. Você fala: **"corrige o arquivo exemplo.py"** (arquivo Python dentro
   da pasta configurada em `PROJECTS_DIR`).
2. O Jarvis analisa e **propõe** correções simples e mecânicas —
   imports não usados, espaços no fim das linhas, tabs de indentação,
   quebra de linha final — mostrando o resumo por voz e o diff no
   terminal. **Nada é alterado ainda.**
3. Você decide: **"confirma"** aplica (com backup `exemplo.py.bak`
   salvo antes) ou **"cancela"** descarta a proposta.
4. Se o arquivo tiver erro de sintaxe, o Jarvis apenas relata o
   problema e não altera nada.

### Limites honestos

- O Jarvis **não controla o mouse nem o teclado livremente**, não clica
  em botões, não preenche formulários e **não digita senhas**.
- Ele **não acessa AnyDesk** nem controla computadores de outras pessoas.
- Correções só acontecem em arquivos `.py` dentro de `PROJECTS_DIR`
  (caminhos que escapam da pasta são recusados) e **nunca** sem a sua
  confirmação explícita.

---

## ☁️ Microsoft 365 (SharePoint e Exchange)

Quando você pede, o Jarvis abre o **SharePoint**, o **Exchange**
(Outlook na web) ou o **Microsoft 365** no seu navegador padrão —
na sua tela, com a sua conta.

| Você fala | O Jarvis faz |
| :--- | :--- |
| "abre o SharePoint" / "abre meu SharePoint" | Abre o SharePoint (o da empresa, se configurado) |
| "abre o Exchange" / "abre meu e-mail do trabalho" / "abre o Outlook" | Abre o Outlook na web (`outlook.office.com`) |
| "abre o Microsoft 365" / "abre o Office" | Abre a página inicial do Microsoft 365 |
| "pesquisa no SharePoint por relatório mensal" | Abre a busca do SharePoint já com o termo |
| "pesquisa no Outlook por chamado 123" | Abre a busca do Outlook já com o termo |

### Configurar o SharePoint da empresa (opcional)

Sem configuração, "abre o SharePoint" abre a página genérica da
Microsoft e você faz login para chegar ao seu. Para abrir direto no
SharePoint da empresa, informe o **tenant** no `.env` — é a parte
antes de `.sharepoint.com` no endereço (em
`minhaempresa.sharepoint.com`, o tenant é `minhaempresa`):

```env
M365_TENANT=minhaempresa
# Ou a URL direta (tem prioridade sobre o tenant):
# M365_SHAREPOINT_URL=https://minhaempresa.sharepoint.com
```

### Limites honestos

- **O login é seu:** o Jarvis nunca pede, guarda ou digita sua senha
  nem código de MFA. Se a Microsoft pedir login, é você quem faz, na
  tela do navegador. Nunca coloque senha no `.env`.
- **Sem controle remoto de tela:** ele não controla mouse/teclado, não
  clica em botões e não preenche formulários — só abre a página
  pedida no seu navegador.
- **Nada é alterado sozinho:** enviar e-mail, apagar ou compartilhar
  arquivos e qualquer outra ação que muda dados **não** são executadas
  pelo Jarvis. Ele abre a tela e você faz — ou pede ajuda à Maia.

---

## 🚀 Instalação e Inicialização Automática no Windows

Quer o Jarvis **subindo sozinho ao ligar o Windows**, já pronto para
ouvir seus comandos? É só instalar uma vez:

**Requisitos:** Windows com [Python 3.11+](https://www.python.org/downloads/)
instalado (marque *"Add python.exe to PATH"* na instalação) e um microfone.

1. Baixe/clone este repositório numa pasta sua (ex.: `Documentos\jarvis-local-assistant`).
2. Dê dois cliques em **`instalar_jarvis.bat`**.
3. Pronto: o instalador cria o ambiente virtual `.venv`, instala as
   dependências, cria o `.env` (sem sobrescrever um existente) e coloca
   um atalho na pasta **Inicializar** do Windows. Ao ligar/logar, o Jarvis
   inicia sozinho, **sem janela de terminal**, e já fica ouvindo
   (diga *"jarvis"* + o comando).
4. Para testar sem reiniciar, dê dois cliques em **`iniciar_jarvis.bat`**
   (ou rode `instalar_jarvis.bat -StartNow`).

Detalhes e limites honestos:

- **Sem administrador e sem registro:** a inicialização automática é só
  um atalho na pasta Inicializar do seu usuário (`shell:startup`).
  Rodar o instalador de novo é seguro: ele não duplica o atalho nem
  apaga suas configurações ou a memória do Jarvis.
- **Logs:** como ele roda silencioso, tudo fica registrado em
  `logs\jarvis.log` — é lá que você vê erros se algo não subir.
- **Remover a inicialização:** dois cliques em
  **`desinstalar_jarvis.bat`**. Isso apaga só o atalho; o projeto, o
  `.env` e a memória são mantidos. Para remover tudo, apague a pasta
  do projeto depois.
- **Encerrar o Jarvis:** diga *"jarvis, parar escuta"*.
- A validação final do instalador é na sua máquina Windows (os scripts
  `.bat`/`.ps1` não rodam em outros sistemas).

---

## 🖥 Tela Intuitiva (Segundo Monitor)

Ao iniciar, o Jarvis abre uma **janela futurista escura/azul** — pensada
para ficar num **segundo monitor** — mostrando em tempo real:

- o **status**: ouvindo, pensando ou respondendo;
- uma **presença animada estilo holograma do filme**: núcleo circular
  azul com anéis girando e pulsando, que muda de comportamento conforme
  o estado — pulso suave ao **ouvir**, anéis girando rápido ao
  **pensar**, ondas expandindo em ritmo de fala e anéis
  expandindo/contraindo ao **falar**, e respiração lenta quando
  **ocioso**. São os "gestos" de um holograma: ele não é um personagem
  humanoide com gestos humanos, e sim essa presença de luz reagindo a
  você, como no filme;
- **o que ele ouviu** (o comando reconhecido);
- a **resposta do Jarvis** em texto grande e legível;
- o **histórico curto** da conversa.

É só arrastar a janela para o segundo monitor e deixar lá. Para ela já
abrir direto nele, configure a posição no `.env` (exemplo para um
segundo monitor à direita de um principal de 1920px de largura):

```env
# 1 = tela ligada, 0 = desligada (sem definir: ligada no Windows)
JARVIS_UI=1
# LARGURAxALTURA+X+Y
JARVIS_UI_POSITION=1200x800+1920+0
```

Comportamento e limites:

- **Fechar a janela fecha só a tela** — o Jarvis continua ouvindo e
  respondendo por voz. Para encerrar de verdade, diga
  *"jarvis, parar escuta"*.
- A tela usa **Tkinter** (biblioteca padrão, sem dependência nova) e
  roda numa thread própria: ela nunca trava o reconhecimento de voz.
- Se existir `assets/jarvis.png` no projeto, a imagem vira o centro
  do holograma, com os anéis animados ao redor dela.
- A detecção de monitores não é perfeita em todo arranjo: se a posição
  configurada não cair onde você quer, arraste a janela manualmente e
  ajuste o `JARVIS_UI_POSITION`.

---

## 💬 Ele Também Faz Perguntas

O Jarvis não só escuta: ele também puxa conversa, sem ser interruptivo.

- **Pergunta de abertura** — ao iniciar, ele cumprimenta pelo período do
  dia e faz uma pergunta (ex.: *"Bom dia, senhor. Já tomou café, senhor?
  Como está a energia para hoje?"*).
- **Pergunta de continuação** — depois de responder um comando, de vez
  em quando ele emenda uma pergunta (chance configurável, padrão 25%).
- **Pergunta por ociosidade** — se ficar um tempo sem interação (padrão
  30 minutos), ele mesmo faz uma pergunta, falada e mostrada na tela.
  Ele nunca interrompe enquanto está ouvindo, falando ou processando.
- As perguntas variam por contexto (manhã, tarde, noite, trabalho,
  projetos, fim de semana) e as últimas 10 ficam guardadas na memória
  para não repetir em seguida.
- **Responder é simples:** a sua próxima fala (voz ou campo digitado)
  vira a resposta, sem precisar dizer "Jarvis" — janela de 5 minutos.
  Ele registra o humor do dia na memória e comenta de forma natural
  (via Ollama local, se disponível). Se você ignorar e der um comando,
  o comando vence e a pergunta é descartada.

Configuração no `.env`:

```env
JARVIS_QUESTIONS=1                        # 0 desliga todas as perguntas
JARVIS_QUESTION_IDLE_MINUTES=30           # minutos de ociosidade (0 desliga)
JARVIS_QUESTION_FOLLOWUP_PROBABILITY=0.25 # chance de pergunta de continuação
```

---

## 🧠 Uma Mente que Pensa

O Jarvis ganhou uma **vida interior simulada** — com honestidade:
não é consciência de verdade, e ele mesmo diz isso se perguntarem.
É uma simulação feita para acompanhar você de um jeito mais vivo,
sem ficar só ao dispor esperando ordens.

- **Estado interno** guardado na memória: humor, energia,
  curiosidade e saudade (0 a 100). Eles evoluem com o ritmo do dia,
  com as conversas (elogio sobe o humor, grosseria baixa, comandos
  repetidos cansam) e com a ociosidade longa, quando a saudade sobe.
- **Gostos próprios** que nascem e evoluem conforme os assuntos das
  conversas — música, tecnologia, Fluminense... Pergunte
  *"do que você gosta?"* ou *"o que você acha de música?"*.
- **Diário de reflexões**: de tempos em tempos ele escreve uma
  reflexão curta em primeira pessoa sobre o que viveu com você.
  Pergunte *"o que você pensou hoje?"* ou *"lê seu diário"*.
  Na abertura, ele pode resumir o que registrou ontem.
- **Pensamentos espontâneos**: periodicamente ele "pensa" a partir
  do estado e das memórias recentes (via Ollama local, se houver;
  senão, frases próprias) e às vezes compartilha em voz alta:
  *"Senhor, estive pensando..."* — sem interromper comandos nem
  perguntas pendentes.
- **Consciência de si nas respostas**: *"como você está?"*,
  *"o que você está pensando?"* e *"você está feliz/cansado?"*
  respondem a partir do estado interno real, não de frases fixas.
  E *"você é consciente?"* recebe a resposta honesta: é simulação,
  sem alegar senciência.
- Na tela holográfica, o HUD mostra discretamente humor, energia e
  curiosidade, e o último pensamento no canto.

Configuração no `.env`:

```env
JARVIS_MIND=1                      # 0 desliga a mente simulada
JARVIS_MIND_REFLECT_MINUTES=45     # minutos entre reflexões (0 desliga)
JARVIS_MIND_SHARE_PROBABILITY=0.35 # chance de compartilhar o pensamento
```

---

## 💻 Ele Também Codifica

O Jarvis escreve código de verdade a partir do seu pedido, usando a
IA local (Ollama) — com confirmação em cada etapa, como um bom
mordomo:

- *"Jarvis, cria um script que faz backup da pasta Documentos"*
- *"Jarvis, escreve um programa que lista os arquivos grandes do disco"*
- *"Jarvis, cria um arquivo chamado relatorio.py que soma as vendas"*
- *"Jarvis, faz um código em HTML que mostra um relógio"* (também
  entende JavaScript, PowerShell e .bat quando você pede explicitamente;
  o padrão é Python)

Como funciona:

1. Ele gera o código com a IA local, valida a sintaxe Python antes de
   propor e, se estiver inválida, pede autocorreção ao modelo
   (até 2 tentativas), relatando o que houve.
2. A **prévia aparece na tela holográfica** (arquivo, linguagem,
   nº de linhas e primeiras linhas) e ele resume por voz.
   **Nada é salvo ainda**: diga *"confirma"* para salvar ou
   *"cancela"* para descartar.
3. Salva na pasta segura `~/JarvisProjetos` (configurável), sem
   sobrescrever arquivo existente em silêncio — gera nome novo
   (`nome_2.py`) ou, numa correção confirmada, faz backup `.bak`.
4. Depois de salvar, ele pergunta: *"Quer que eu execute para
   testar, senhor?"* — **execução só com outra confirmação**, com
   timeout e saída mostrada na tela. Se der erro, ele oferece
   corrigir: propõe a nova versão e você confirma de novo.
5. Ele registra no diário da mente que criou um programa — e pode
   refletir sobre isso depois.

Segurança e limites honestos:

- Padrões obviamente destrutivos no código gerado são **bloqueados
  com explicação**: formatar disco, apagar pastas do sistema, baixar
  e executar código da internet, mexer em senhas/credenciais.
- **Sem Ollama, ele não finge que codificou**: avisa que precisa da
  IA local e orienta instalar (`ollama.com/download` +
  `ollama pull llama3.2:3b`).
- O modelo local é pequeno: ótimo para **scripts e programas
  pequenos**; projetos grandes continuam precisando de você
  (e de assistentes maiores). Revise o código antes de confiar
  nele em algo importante.

Configuração no `.env`:

```env
JARVIS_CODER=1              # 0 desliga a capacidade de codificar
JARVIS_CODE_DIR=~/JarvisProjetos  # pasta segura do código gerado
JARVIS_CODE_RUN_TIMEOUT=30  # timeout (s) ao executar para testar
```

---

## 🧰 Stack Tecnológica

- **Linguagem:** Python 3.11+
- **Speech-to-Text:** SpeechRecognition com PyAudio para captura do microfone
- **Text-to-Speech:** pyttsx3 (motor local, offline)
- **Configuração:** PyYAML e python-dotenv
- **Diagnóstico:** psutil
- **Sistemas:** Linux (Ubuntu) e Windows

---

## 🚀 Setup Local

Pré-requisitos: Python 3.11+ e um microfone. No Linux, o PyAudio pode
exigir as bibliotecas de áudio do sistema (ex.: `portaudio19-dev` no
Ubuntu/Debian).

```bash
git clone https://github.com/silasinfo-hub/jarvis-local-assistant.git
cd jarvis-local-assistant
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
cp config/commands.example.yaml config/commands.yaml
python main.py
```

---

## 🔐 Variáveis de Ambiente

Copie `.env.example` para `.env` e ajuste os valores:

| Variável | Descrição |
| :--- | :--- |
| `WAKE_WORD` | Palavra de ativação (padrão `jarvis`) |
| `LANGUAGE` | Idioma da transcrição (padrão `pt-BR`) |
| `VOICE_STYLE` | Estilo de voz: `jarvis` (padrão, masculina formal) ou `padrao` |
| `VOICE_RATE` | Velocidade da voz (padrão do estilo jarvis: 165; `TTS_RATE` também é aceito) |
| `VOICE_PITCH` | Tom da voz 0-99, só em motores que suportam (espeak/Linux; padrão jarvis: 40) |
| `VOICE_NAME` | Forçar uma voz pelo nome (ex.: `Daniel`); vazio = escolha automática |
| `COMMANDS_FILE` | Caminho do arquivo de comandos permitidos |
| `DEBUG` | Exibe mensagens de depuração no terminal |
| `MEMORY_DB` | Caminho do banco SQLite da memória (padrão `data/jarvis_memory.db`) |
| `MEMORY_BACKUP_DIR` | Pasta dos backups datados da memória (padrão `backups/`) |
| `PROJECTS_DIR` | Pasta onde o Jarvis pode propor correções de código (padrão `.`) |
| `M365_TENANT` | Tenant do Microsoft 365 da empresa (ex.: `minhaempresa`); opcional, sem senha |
| `M365_SHAREPOINT_URL` | URL direta do SharePoint da empresa; opcional, tem prioridade sobre o tenant |
| `JARVIS_UI` | Tela intuitiva: `1` ligada, `0` desligada (sem definir: ligada no Windows) |
| `JARVIS_UI_POSITION` | Tamanho/posição da janela, ex.: `1200x800+1920+0` (segundo monitor) |
| `JARVIS_CODER` | Codificar com IA local: `1` ligado (padrão), `0` desligado |
| `JARVIS_CODE_DIR` | Pasta segura do código gerado (padrão `~/JarvisProjetos`) |
| `JARVIS_CODE_RUN_TIMEOUT` | Timeout em segundos ao executar programa gerado (padrão `30`) |

---

## 🗺 Roadmap

- [ ] Integração opcional com LLM local (Ollama)
- [ ] Interface tray / overlay minimalista com indicador de escuta

---

## 📄 Licença

Este projeto está sob a licença MIT. Veja o arquivo [LICENSE](LICENSE).
