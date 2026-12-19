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
- [ ] **Integração opcional com LLM local (Ollama)** para interpretação avançada de comandos (em desenvolvimento)
- [ ] **Interface tray / overlay minimalista** com indicador de escuta (planejado)

---

## 🏗️ Arquitetura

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
│   ├── router.py              # Mapeamento de texto -> intenção -> skill
│   └── speaker.py             # Resposta por voz local (TTS)
├── skills/
│   ├── system_info.py         # CPU, RAM, disco, IP e uptime
│   ├── app_launcher.py        # Abertura de apps e pastas configuradas
│   └── script_runner.py       # Execução segura de scripts autorizados
├── config/
│   └── commands.example.yaml  # Exemplo de comandos e atalhos
├── tests/                     # Testes unitários do roteador e skills
├── main.py                    # Entry point do assistente
├── requirements.txt           # Dependências Python
├── .env.example               # Modelo de variáveis de ambiente
└── README.md
```
