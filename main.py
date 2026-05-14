import os
import asyncio
import logging
import random
from dataclasses import dataclass, field
from collections import deque
from typing import Literal

import discord
from discord.ext import commands
import yt_dlp
from dotenv import load_dotenv

# ===================== CONFIG =====================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN não encontrado no .env")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
bot.remove_command("help")

# ===================== YT-DLP =====================
ytdl_format_options = {
    "format": "bestaudio/best",
    "quiet": True,
    "extract_flat": "in_playlist",
    "ignoreerrors": True,
    "noplaylist": False,
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

ffmpeg_options = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

SPOTIFY_GREEN = 0x1DB954
RepeatMode = Literal["off", "track", "queue"]


# ===================== MODELS =====================
@dataclass
class Track:
    title: str
    webpage_url: str
    requester: str
    duration: int | float | None = None
    thumbnail: str | None = None


@dataclass
class GuildMusicState:
    queue: deque[Track] = field(default_factory=deque)
    condition: asyncio.Condition = field(default_factory=asyncio.Condition)
    current: Track | None = None
    repeat_mode: RepeatMode = "off"
    skip_current: bool = False
    stop_requested: bool = False
    player_task: asyncio.Task | None = None


music_states: dict[int, GuildMusicState] = {}


def get_state(guild_id: int) -> GuildMusicState:
    if guild_id not in music_states:
        music_states[guild_id] = GuildMusicState()
    return music_states[guild_id]


# ===================== FORMAT DURATION (FIXADO) =====================
def format_duration(seconds: int | float | None) -> str:
    if seconds is None or seconds <= 0:
        return "🔴 Ao vivo"
    
    # CONVERTE FLOAT PARA INT (resolve o erro)
    seconds = int(round(seconds))
    
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


# ===================== EMBEDS =====================
def create_now_playing_embed(track: Track, state: GuildMusicState) -> discord.Embed:
    embed = discord.Embed(
        title="🎵 Tocando agora",
        description=f"**{track.title}**",
        color=SPOTIFY_GREEN,
        timestamp=discord.utils.utcnow()
    )
    if track.thumbnail:
        embed.set_thumbnail(url=track.thumbnail)
    
    embed.add_field(name="Duração", value=format_duration(track.duration), inline=True)
    embed.add_field(name="Pedido por", value=track.requester, inline=True)
    embed.add_field(name="Loop", value=f"**{state.repeat_mode.upper()}**", inline=True)
    embed.set_footer(text=f"{bot.user.name}")
    return embed


def create_added_embed(tracks: list[Track]) -> discord.Embed:
    track = tracks[0]
    embed = discord.Embed(
        title="✅ Adicionado à fila",
        description=f"**{track.title}**",
        color=SPOTIFY_GREEN
    )
    if track.thumbnail:
        embed.set_thumbnail(url=track.thumbnail)
    embed.add_field(name="Quantidade", value=f"{len(tracks)} música(s)", inline=True)
    embed.add_field(name="Pedido por", value=track.requester, inline=True)
    return embed


async def create_queue_embed(state: GuildMusicState) -> discord.Embed:
    embed = discord.Embed(title="📜 Fila de reprodução", color=SPOTIFY_GREEN)

    if state.current:
        embed.add_field(
            name="Tocando agora",
            value=f"**{state.current.title}** ({format_duration(state.current.duration)})",
            inline=False
        )

    async with state.condition:
        queue_list = list(state.queue)

    if not queue_list:
        embed.description = "A fila está vazia."
        return embed

    queue_text = ""
    for i, track in enumerate(queue_list[:15], 1):
        queue_text += f"`{i:2}.` **{track.title}** • {format_duration(track.duration)}\n"

    if len(queue_list) > 15:
        queue_text += f"\n... e mais **{len(queue_list)-15}** músicas"

    embed.description = queue_text
    embed.set_footer(text=f"Total na fila: {len(queue_list)}")
    return embed


# ===================== EXTRACT TRACKS =====================
async def extract_tracks(url: str, requester: str) -> list[Track]:
    loop = asyncio.get_running_loop()

    def _extract():
        return ytdl.extract_info(url, download=False)

    info = await loop.run_in_executor(None, _extract)
    if not info:
        return []

    tracks = []
    if "entries" in info:  # PLAYLIST
        for entry in info.get("entries", []):
            if not entry:
                continue
            video_url = entry.get("webpage_url")
            if not video_url and entry.get("id"):
                video_url = f"https://www.youtube.com/watch?v={entry['id']}"
            if not video_url:
                continue
            tracks.append(Track(
                title=entry.get("title") or "Sem título",
                webpage_url=video_url,
                requester=requester,
                duration=entry.get("duration"),
                thumbnail=entry.get("thumbnail")
            ))
    else:
        tracks.append(Track(
            title=info.get("title") or "Sem título",
            webpage_url=info.get("webpage_url") or url,
            requester=requester,
            duration=info.get("duration"),
            thumbnail=info.get("thumbnail")
        ))
    return tracks


# ===================== PLAYER LOOP =====================
async def player_loop(guild_id: int):
    await bot.wait_until_ready()
    state = get_state(guild_id)

    try:
        while not state.stop_requested:
            if state.repeat_mode == "track" and state.current and not state.skip_current:
                track = state.current
            else:
                async with state.condition:
                    while not state.queue and not state.stop_requested:
                        try:
                            await asyncio.wait_for(state.condition.wait(), timeout=300)
                        except asyncio.TimeoutError:
                            return
                    if not state.queue or state.stop_requested:
                        return
                    track = state.queue.popleft()

                state.skip_current = False

            state.current = track

            guild = bot.get_guild(guild_id)
            if not guild:
                break
            voice = guild.voice_client
            if not voice or not voice.is_connected():
                break

            try:
                loop = asyncio.get_running_loop()
                info = await loop.run_in_executor(
                    None, lambda u=track.webpage_url: ytdl.extract_info(u, download=False)
                )
                if info and "entries" in info:
                    info = info["entries"][0]
                stream_url = info.get("url") if info else None
                if not stream_url:
                    continue
            except Exception as e:
                logging.error(f"Erro ao extrair stream: {e}")
                continue

            finished = asyncio.Event()

            def after_play(error):
                if error:
                    logging.error(f"Playback error: {error}")
                try:
                    bot.loop.call_soon_threadsafe(finished.set)
                except:
                    pass

            try:
                source = discord.FFmpegPCMAudio(stream_url, **ffmpeg_options)
                voice.play(source, after=after_play)

                embed = create_now_playing_embed(track, state)
                try:
                    await voice.channel.send(embed=embed)
                except:
                    pass
            except Exception as e:
                logging.error(f"Erro ao reproduzir: {e}")
                continue

            await finished.wait()

            if state.stop_requested:
                break
            if state.skip_current:
                state.skip_current = False
                continue

            if state.repeat_mode == "queue":
                async with state.condition:
                    state.queue.append(track)
                    state.condition.notify_all()
    finally:
        state.current = None
        state.player_task = None


async def start_player(guild_id: int):
    state = get_state(guild_id)
    if state.player_task and not state.player_task.done():
        return
    state.stop_requested = False
    state.player_task = asyncio.create_task(player_loop(guild_id))


# ===================== VOICE =====================
async def ensure_voice(ctx: commands.Context) -> discord.VoiceClient:
    if not ctx.author.voice or not ctx.author.voice.channel:
        raise commands.CommandError("❌ Você precisa estar em um canal de voz!")
    channel = ctx.author.voice.channel
    voice = ctx.guild.voice_client
    if voice is None:
        return await channel.connect()
    if voice.channel != channel:
        await voice.move_to(channel)
    return voice


# ===================== AJUDA =====================
@bot.command(aliases=["help", "comandos"])
async def ajuda(ctx: commands.Context):
    embed = discord.Embed(title=f"🎵 {bot.user.name} - Comandos", color=SPOTIFY_GREEN)
    embed.add_field(name="▶️ !play <link> ou !p", value="Música ou **playlist** do YouTube", inline=False)
    embed.add_field(name="📜 !queue ou !q", value="Ver fila", inline=False)
    embed.add_field(name="🎤 !np ou !nowplaying", value="Música atual", inline=False)
    embed.add_field(name="⏭️ !skip", value="Pular música", inline=False)
    embed.add_field(name="⏸️ !pause", value="Pausar", inline=False)
    embed.add_field(name="▶️ !resume", value="Retomar", inline=False)
    embed.add_field(name="🔁 !loop [off|track|queue]", value="Modo de repetição", inline=False)
    embed.add_field(name="🗑️ !remove <número>", value="Remover da fila", inline=False)
    embed.add_field(name="🧹 !clear", value="Limpar fila", inline=False)
    embed.add_field(name="🔀 !shuffle", value="Embaralhar fila", inline=False)
    embed.add_field(name="⏹️ !stop", value="Parar e desconectar", inline=False)
    embed.add_field(name="❓ !ajuda / !help", value="Esta mensagem", inline=False)
    await ctx.send(embed=embed)


# ===================== COMANDOS =====================
@bot.event
async def on_ready():
    print(f"✅ Bot online como {bot.user} | Playlists funcionando!")

@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return
    voice = member.guild.voice_client
    if not voice:
        return
    # Se o canal de voz ficou vazio (só o bot)
    if len(voice.channel.members) == 1:
        state = get_state(member.guild.id)
        state.stop_requested = True
        state.queue.clear()
        await voice.disconnect()

@bot.command(aliases=["p"])
async def play(ctx: commands.Context, *, url: str):
    if ctx.guild is None:
        return await ctx.send("Use em um servidor.")

    try:
        await ensure_voice(ctx)
    except commands.CommandError as e:
        return await ctx.send(str(e))

    await ctx.send("🔍 Buscando...")

    tracks = await extract_tracks(url, ctx.author.display_name)
    if not tracks:
        return await ctx.send("❌ Nada encontrado.")

    state = get_state(ctx.guild.id)
    async with state.condition:
        state.queue.extend(tracks)
        state.condition.notify_all()

    await start_player(ctx.guild.id)

    embed = create_added_embed(tracks)
    await ctx.send(embed=embed)


@bot.command(aliases=["np"])
async def nowplaying(ctx: commands.Context):
    state = get_state(ctx.guild.id)
    if not state.current:
        return await ctx.send("❌ Nada tocando.")
    await ctx.send(embed=create_now_playing_embed(state.current, state))


@bot.command(aliases=["q"])
async def queue(ctx: commands.Context):
    state = get_state(ctx.guild.id)
    embed = await create_queue_embed(state)
    await ctx.send(embed=embed)


@bot.command()
async def skip(ctx: commands.Context):
    voice = ctx.guild.voice_client if ctx.guild else None
    if voice and voice.is_connected():
        state = get_state(ctx.guild.id)
        state.skip_current = True
        voice.stop()
        await ctx.send("⏭️ Música pulada.")
    else:
        await ctx.send("❌ Não estou tocando nada.")


@bot.command()
async def pause(ctx: commands.Context):
    voice = ctx.guild.voice_client if ctx.guild else None
    if voice and voice.is_playing():
        voice.pause()
        await ctx.send("⏸️ Pausado.")
    else:
        await ctx.send("❌ Nada tocando.")


@bot.command()
async def resume(ctx: commands.Context):
    voice = ctx.guild.voice_client if ctx.guild else None
    if voice and voice.is_paused():
        voice.resume()
        await ctx.send("▶️ Retomado.")
    else:
        await ctx.send("❌ Nada pausado.")


@bot.command()
async def loop(ctx: commands.Context, mode: str = "toggle"):
    state = get_state(ctx.guild.id)
    mode = mode.lower()
    if mode == "toggle":
        state.repeat_mode = "track" if state.repeat_mode == "off" else "off"
    elif mode in ["off", "0"]:
        state.repeat_mode = "off"
    elif mode in ["track", "song", "1"]:
        state.repeat_mode = "track"
    elif mode in ["queue", "all", "2"]:
        state.repeat_mode = "queue"
    else:
        return await ctx.send("Uso: `!loop [off | track | queue]`")
    await ctx.send(f"🔁 Loop: **{state.repeat_mode}**")


@bot.command()
async def remove(ctx: commands.Context, position: int):
    state = get_state(ctx.guild.id)
    if position < 1:
        return await ctx.send("Número inválido.")
    async with state.condition:
        if position > len(state.queue):
            return await ctx.send("Posição não existe na fila.")
        removed = state.queue[position - 1]
        del state.queue[position - 1]
    await ctx.send(f"🗑️ Removido: **{removed.title}**")


@bot.command()
async def clear(ctx: commands.Context):
    state = get_state(ctx.guild.id)
    async with state.condition:
        state.queue.clear()
    await ctx.send("🧹 Fila limpa!")


@bot.command()
async def shuffle(ctx: commands.Context):
    state = get_state(ctx.guild.id)
    async with state.condition:
        if len(state.queue) < 2:
            return await ctx.send("Precisa de pelo menos 2 músicas.")
        queue_list = list(state.queue)
        random.shuffle(queue_list)
        state.queue.clear()
        state.queue.extend(queue_list)
    await ctx.send("🔀 Fila embaralhada!")


@bot.command()
async def stop(ctx: commands.Context):
    state = get_state(ctx.guild.id)
    state.stop_requested = True
    state.queue.clear()
    voice = ctx.guild.voice_client if ctx.guild else None
    if voice and voice.is_connected():
        voice.stop()
        await voice.disconnect()
    if state.player_task and not state.player_task.done():
        state.player_task.cancel()
    await ctx.send("⏹️ Parado e desconectado.")


# ===================== RUN =====================
bot.run(TOKEN)