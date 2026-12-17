"""Sol (musica) - parte de musica do bot Sol, servidor Alves Cloud 3D.

Roda na FadeHost com o MESMO token da Sol (variavel DISCORD_TOKEN).
Os modelos 3D continuam no verificador de sempre (~2 min); aqui so
ficam os comandos de musica, que respondem na hora.

Entra na call de voz de quem pediu, toca a musica e sai sozinho
quando a fila acaba.

Comandos:
  !tocar <nome ou link>  toca / adiciona na fila
  !pular                 pula a musica atual
  !parar                 para tudo e sai da call
  !fila                  mostra a fila
  !teste                 toca um tom de teste (5s) pra conferir o som
  !ajuda                 lista os comandos

O token vem SOMENTE da variavel de ambiente DISCORD_TOKEN.
Nunca cole o token neste arquivo.
"""

import asyncio
import os
import re
import threading
from urllib.parse import urlparse
from collections import deque

import discord
from discord.ext import commands
import yt_dlp

TOKEN = os.environ.get("DISCORD_TOKEN", "").strip()

intents = discord.Intents.default()
intents.message_content = True  # ligar "Message Content Intent" no portal

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

YTDL_BASE_OPTS = {
    "format": "bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "source_address": "0.0.0.0",
    "extract_flat": False,
    "socket_timeout": 20,
    "retries": 2,
    "ignoreerrors": True,
}

# Servidor de hospedagem costuma tomar bloqueio do YouTube no cliente
# "web". Os clientes android/ios passam com mais facilidade.
YTDL_YOUTUBE_OPTS = {
    **YTDL_BASE_OPTS,
    "extractor_args": {"youtube": {"player_client": ["android", "ios", "web"]}},
}

SPOTIFY_RE = re.compile(r"open\.spotify\.com|spotify:", re.IGNORECASE)

# Sinais de que a fonte bloqueou o servidor (nao e "musica nao existe")
BLOCK_HINTS = (
    "sign in to confirm",
    "not a bot",
    "403",
    "429",
    "forbidden",
    "too many requests",
    "blocked",
    "login required",
    "cookies",
)

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

URL_RE = re.compile(r"^https?://", re.IGNORECASE)


class GuildPlayer:
    """Fila e estado de reproducao de um servidor."""

    def __init__(self):
        self.queue = deque()  # itens: dict(title, url, duration, requester)
        self.current = None
        self.lock = asyncio.Lock()


players = {}


def get_player(guild_id):
    if guild_id not in players:
        players[guild_id] = GuildPlayer()
    return players[guild_id]


def format_duration(seconds):
    if not seconds:
        return "?"
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


class SearchBlocked(Exception):
    """A fonte bloqueou o servidor (ex.: YouTube pedindo login)."""


def _extract(target, opts):
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(target, download=False)


def _track_from_info(info, source):
    if info is None:
        return None
    if "entries" in info:
        entries = [e for e in info["entries"] if e]
        if not entries:
            return None
        info = entries[0]
    stream_url = info.get("url")
    if not stream_url:
        return None
    return {
        "title": info.get("title") or "Musica",
        "stream_url": stream_url,
        "page_url": info.get("webpage_url") or "",
        "duration": info.get("duration"),
        "source": source,
        "ext": info.get("ext"),
        "acodec": info.get("acodec"),
        "abr": info.get("abr"),
    }


async def search_track(query):
    """Busca a faixa com fallbacks em cascata. Nao baixa arquivo.

    1) Link direto (YouTube etc.) com cliente android/ios/web.
    2) Nome: ytsearch no YouTube com esses clientes.
    3) Se o YouTube bloquear/falhar: scsearch no SoundCloud.
    Levanta SearchBlocked se todas as fontes bloquearem/falharem,
    devolve None so se de verdade nao achou nada.
    """
    loop = asyncio.get_running_loop()
    is_url = bool(URL_RE.match(query))

    attempts = []
    if is_url:
        attempts.append(("link", query, YTDL_YOUTUBE_OPTS))
    else:
        # search5: o 1o resultado costuma ser audio oficial protegido
        # (DRM) ou bloqueado; tenta os proximos antes de desistir.
        attempts.append(("youtube", f"ytsearch5:{query}", YTDL_YOUTUBE_OPTS))
        attempts.append(("soundcloud", f"scsearch5:{query}", YTDL_BASE_OPTS))

    errors = []
    for source, target, opts in attempts:
        try:
            info = await loop.run_in_executor(None, _extract, target, opts)
        except Exception as exc:
            print(f"[busca:{source}] erro para {query!r}: {exc}", flush=True)
            errors.append(str(exc))
            continue
        entries = []
        if info and "entries" in info:
            entries = [e for e in info["entries"] if e]
        elif info:
            entries = [info]
        for entry in entries:
            track = _track_from_info(entry, source)
            if track:
                print(f"[busca:{source}] achou: {track['title']}", flush=True)
                return track
            # resultado sem stream (DRM/bloqueado): tenta resolver o
            # link dele direto, depois passa pro proximo
            page = entry.get("webpage_url") or entry.get("url")
            if page and URL_RE.match(str(page)):
                try:
                    full = await loop.run_in_executor(None, _extract, page, opts)
                except Exception as exc:
                    print(f"[busca:{source}] pulando {page}: {exc}", flush=True)
                    errors.append(str(exc))
                    continue
                track = _track_from_info(full, source)
                if track:
                    print(f"[busca:{source}] achou: {track['title']}", flush=True)
                    return track
        print(f"[busca:{source}] sem resultado utilizavel para {query!r}", flush=True)

    if errors and all(
        any(hint in err.lower() for hint in BLOCK_HINTS) for err in errors
    ):
        raise SearchBlocked("; ".join(errors))
    if errors and len(errors) == len(attempts):
        raise SearchBlocked("; ".join(errors))
    return None


def _ffmpeg_stderr_pipe(tag):
    """Pipe pro stderr do ffmpeg: cada linha vai pro log da hospedagem."""
    read_fd, write_fd = os.pipe()

    def _reader():
        with os.fdopen(read_fd, "r", errors="replace") as stream:
            for line in stream:
                line = line.strip()
                if line:
                    print(f"[ffmpeg:{tag}] {line}", flush=True)

    threading.Thread(target=_reader, daemon=True).start()
    return os.fdopen(write_fd, "wb")


def make_audio_source(track):
    """Monta a fonte de audio com volume 1.0 e log do ffmpeg."""
    if track.get("test_tone"):
        print("[audio] tocando tom de teste (sine 440Hz, 5s)", flush=True)
        raw = discord.FFmpegPCMAudio(
            "sine=frequency=440:duration=5",
            before_options="-f lavfi",
            options="-vn",
            stderr=_ffmpeg_stderr_pipe("teste"),
        )
    else:
        host = urlparse(track["stream_url"]).hostname or "?"
        print(
            f"[audio] fonte={track.get('source')} host={host} "
            f"ext={track.get('ext')} codec={track.get('acodec')} "
            f"abr={track.get('abr')} titulo={track['title']!r}",
            flush=True,
        )
        raw = discord.FFmpegPCMAudio(
            track["stream_url"],
            **FFMPEG_OPTS,
            stderr=_ffmpeg_stderr_pipe(track.get("source") or "stream"),
        )
    return discord.PCMVolumeTransformer(raw, volume=1.0)


async def play_next(ctx):
    """Toca a proxima da fila; se acabou, sai da call."""
    player = get_player(ctx.guild.id)
    voice = ctx.guild.voice_client
    if voice is None:
        player.current = None
        return
    if not player.queue:
        player.current = None
        await ctx.send("Fila acabou, saindo da call. Ate mais! 👋")
        await voice.disconnect()
        return

    track = player.queue.popleft()
    player.current = track

    def after(error):
        if error:
            print(f"Erro ao tocar: {error}")
        asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop)

    voice.play(make_audio_source(track), after=after)
    await ctx.send(
        f"▶️ Tocando agora: **{track['title']}** "
        f"({format_duration(track['duration'])}) — pedido por {track['requester']}"
    )


@bot.event
async def on_ready():
    print(f"Sol (musica) online como {bot.user} (id {bot.user.id})")


@bot.event
async def on_command_error(ctx, error):
    # Comando que nao e de musica (ex.: !ticket, !modelo) e do outro
    # sistema da Sol: ignora em silencio pra nao responder duas vezes.
    if isinstance(error, commands.CommandNotFound):
        return
    print(f"Erro no comando {ctx.command}: {error}")


@bot.command(name="tocar", aliases=["play", "p"])
async def tocar(ctx, *, query=None):
    if not query:
        await ctx.send("Usa assim: `!tocar nome da musica` ou `!tocar link`")
        return
    if SPOTIFY_RE.search(query):
        await ctx.send(
            "Link do Spotify eu nao consigo ler. 🙏 "
            "Manda o **nome da musica** que eu acho: "
            "`!tocar 300 no 7 MC GP`"
        )
        return
    if ctx.author.voice is None or ctx.author.voice.channel is None:
        await ctx.send("Entra numa call de voz primeiro, depois pede a musica. 🎧")
        return

    channel = ctx.author.voice.channel
    voice = ctx.guild.voice_client
    try:
        if voice is None:
            voice = await channel.connect()
        elif voice.channel != channel:
            await voice.move_to(channel)
    except discord.ClientException:
        await ctx.send("Nao consegui entrar na call. Confere minhas permissoes de voz.")
        return

    blocked = False
    async with ctx.typing():
        try:
            track = await search_track(query)
        except SearchBlocked as exc:
            print(f"Busca bloqueada para {query!r}: {exc}", flush=True)
            track = None
            blocked = True
        except Exception as exc:  # erro inesperado
            print(f"Erro inesperado na busca {query!r}: {exc!r}", flush=True)
            track = None
            blocked = True
    if track is None:
        if blocked:
            await ctx.send(
                "A fonte de musica bloqueou o servidor agora. 😕 "
                "Nao e que a musica nao exista — tenta de novo daqui a pouco "
                "ou pede outra musica."
            )
        else:
            await ctx.send(f"Nao achei nada para **{query}**. Tenta outro nome.")
        if not voice.is_playing():
            await voice.disconnect()
        return

    track["requester"] = ctx.author.display_name
    player = get_player(ctx.guild.id)
    player.queue.append(track)

    if voice.is_playing() or voice.is_paused():
        await ctx.send(
            f"➕ Na fila (posicao {len(player.queue)}): **{track['title']}** "
            f"({format_duration(track['duration'])})"
        )
    else:
        await play_next(ctx)


@bot.command(name="pular", aliases=["skip"])
async def pular(ctx):
    voice = ctx.guild.voice_client
    if voice is None or not voice.is_playing():
        await ctx.send("Nao tem nada tocando pra pular.")
        return
    await ctx.send("⏭️ Pulando...")
    voice.stop()  # dispara o play_next da fila


@bot.command(name="parar", aliases=["stop", "sair"])
async def parar(ctx):
    player = get_player(ctx.guild.id)
    player.queue.clear()
    player.current = None
    voice = ctx.guild.voice_client
    if voice is not None:
        await voice.disconnect()
        await ctx.send("⏹️ Parei tudo e sai da call.")
    else:
        await ctx.send("Eu ja nao estava em nenhuma call.")


@bot.command(name="fila", aliases=["queue", "q"])
async def fila(ctx):
    player = get_player(ctx.guild.id)
    lines = []
    if player.current:
        lines.append(
            f"▶️ Agora: **{player.current['title']}** "
            f"({format_duration(player.current['duration'])})"
        )
    if player.queue:
        for i, track in enumerate(player.queue, start=1):
            lines.append(
                f"{i}. **{track['title']}** ({format_duration(track['duration'])})"
            )
    if not lines:
        await ctx.send("Fila vazia. Pede com `!tocar nome da musica`.")
        return
    await ctx.send("🎶 **Fila**\n" + "\n".join(lines[:15]))


@bot.command(name="teste", aliases=["test", "tom"])
async def teste(ctx):
    """Tom de teste local: se ouvir o apito, voz ok e o problema e a fonte."""
    if ctx.author.voice is None or ctx.author.voice.channel is None:
        await ctx.send("Entra numa call de voz primeiro, depois manda `!teste`. 🎧")
        return
    channel = ctx.author.voice.channel
    voice = ctx.guild.voice_client
    try:
        if voice is None:
            voice = await channel.connect()
        elif voice.channel != channel:
            await voice.move_to(channel)
    except discord.ClientException:
        await ctx.send("Nao consegui entrar na call. Confere minhas permissoes de voz.")
        return
    track = {
        "title": "Tom de teste (apito de 5 segundos)",
        "stream_url": None,
        "duration": 5,
        "source": "teste",
        "test_tone": True,
        "requester": ctx.author.display_name,
    }
    player = get_player(ctx.guild.id)
    player.queue.appendleft(track)
    if voice.is_playing() or voice.is_paused():
        await ctx.send("🔊 Tom de teste na fila, toca ja ja. Se ouvir o apito, o som da call ta ok!")
    else:
        await ctx.send("🔊 Tocando tom de teste... se ouvir o apito, o som da call ta ok!")
        await play_next(ctx)


@bot.command(name="ajuda", aliases=["help", "comandos"])
async def ajuda(ctx):
    await ctx.send(
        "🎵 **Sol — musica**\n"
        "`!tocar <nome ou link>` — entra na tua call e toca\n"
        "`!pular` — pula a musica atual\n"
        "`!parar` — para tudo e sai da call\n"
        "`!fila` — mostra a fila\n"
        "`!teste` — apito de teste pra conferir o som\n"
        "Quando a fila acaba, eu saio da call sozinha."
    )


@bot.event
async def on_voice_state_update(member, before, after):
    """Se a call ficar vazia (so o bot), sai sozinho."""
    if member.bot:
        return
    voice = member.guild.voice_client
    if voice is None or voice.channel is None:
        return
    humans = [m for m in voice.channel.members if not m.bot]
    if not humans:
        player = get_player(member.guild.id)
        player.queue.clear()
        player.current = None
        await voice.disconnect()


def main():
    if not TOKEN:
        raise SystemExit(
            "Falta a variavel de ambiente DISCORD_TOKEN. "
            "Coloca o token do bot nas variaveis de ambiente da hospedagem."
        )
    bot.run(TOKEN)


if __name__ == "__main__":
    main()
