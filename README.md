# 🎵 Discord Music Bot

Bot de música para Discord com suporte a playlists do YouTube, sistema de fila completo e múltiplos modos de repetição.

## ✨ Funcionalidades

- 🎶 **Reprodução de Música**: Suporte completo para músicas do YouTube
- 📜 **Playlists**: Adicione playlists inteiras de uma vez
- 🔁 **Modos de Loop**: Loop de música atual, fila completa ou desativado
- 📋 **Sistema de Fila**: Gerenciamento completo com visualização, remoção e embaralhamento
- ⏯️ **Controles de Reprodução**: Pause, resume, skip e stop
- 🎤 **Now Playing**: Veja informações da música atual com thumbnail e duração
- 🤖 **Auto-disconnect**: O bot desconecta automaticamente quando todos saem do canal
- 🎨 **Interface Visual**: Embeds com estilo Spotify e informações detalhadas

## 🚀 Comandos

| Comando | Aliases | Descrição |
|---------|---------|-----------|
| `!play <link>` | `!p` | Adiciona música ou playlist à fila |
| `!queue` | `!q` | Mostra a fila de reprodução |
| `!nowplaying` | `!np` | Exibe a música atual |
| `!skip` | - | Pula a música atual |
| `!pause` | - | Pausa a reprodução |
| `!resume` | - | Retoma a reprodução |
| `!loop [modo]` | - | Define o modo de repetição (`off`, `track`, `queue`) |
| `!remove <nº>` | - | Remove uma música da fila pela posição |
| `!clear` | - | Limpa toda a fila |
| `!shuffle` | - | Embaralha a fila |
| `!stop` | - | Para a reprodução e desconecta o bot |
| `!ajuda` | `!help`, `!comandos` | Mostra a lista de comandos |

## 🛠️ Tecnologias

- **Python 3.14+**
- **discord.py**: Biblioteca para interação com a API do Discord
- **yt-dlp**: Extração de áudio do YouTube
- **FFmpeg**: Processamento de áudio
- **Docker**: Containerização da aplicação

## 📦 Instalação

### Pré-requisitos

- Python 3.14 ou superior
- FFmpeg instalado no sistema
- Token de bot do Discord

### 1. Clone o repositório

```bash
git clone https://github.com/seu-usuario/discord-music-bot.git
cd discord-music-bot
```

### 2. Configure as variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
DISCORD_TOKEN=seu_token_aqui
```

### 3. Instale as dependências

#### Usando uv (recomendado)

```bash
uv sync
```

#### Usando pip

```bash
pip install discord.py yt-dlp python-dotenv
```

### 4. Execute o bot

```bash
python main.py
```

## 🐳 Docker

### Build da imagem

```bash
docker build -t discord-music-bot .
```

### Execução com Docker

#### Production

```bash
docker run -d \
  --name music-bot \
  -e DISCORD_TOKEN=seu_token_aqui \
  --target production \
  discord-music-bot
```

### Docker Compose

Crie um arquivo `docker-compose.yml`:

```yaml
version: '3.8'

services:
  bot:
    build:
      context: .
      target: production
    environment:
      - DISCORD_TOKEN=${DISCORD_TOKEN}
    restart: unless-stopped
```

Execute com:

```bash
docker-compose up -d
```

## 🔧 Configuração do Bot no Discord

1. Acesse o [Discord Developer Portal](https://discord.com/developers/applications)
2. Crie uma nova aplicação
3. Vá em "Bot" e clique em "Add Bot"
4. Copie o token do bot
5. Em "Privileged Gateway Intents", ative:
   - ✅ Message Content Intent
6. Em "OAuth2" > "URL Generator":
   - **Scopes**: `bot`
   - **Bot Permissions**: 
     - View Channels
     - Send Messages
     - Embed Links
     - Connect
     - Speak
7. Use o link gerado para adicionar o bot ao seu servidor

## 📝 Exemplos de Uso

```bash
# Tocar uma música
!play https://www.youtube.com/watch?v=dQw4w9WgXcQ

# Adicionar uma playlist
!play https://www.youtube.com/playlist?list=PLxxxxx

# Ativar loop da música atual
!loop track

# Ver a fila
!queue

# Embaralhar e tocar
!shuffle
```

## 🎨 Modos de Loop

- **`off`**: Sem repetição, toca a fila normalmente
- **`track`**: Repete a música atual indefinidamente
- **`queue`**: Ao terminar a fila, recomeça do início

## 🔒 Segurança

- Nunca compartilhe seu token do Discord
- Use variáveis de ambiente para dados sensíveis
- Mantenha o arquivo `.env` no `.gitignore`

## 🙏 Agradecimentos

- [discord.py](https://github.com/Rapptz/discord.py)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- Comunidade Discord

---

⭐ Se este projeto foi útil para você, considere dar uma estrela no repositório!