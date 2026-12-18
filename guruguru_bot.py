"""
「ぐるぐる 検索内容」でGoogle検索+AI要約を返すDiscordボット

必要なもの:
    pip install -U discord.py google-genai

環境変数:
    DISCORD_TOKEN   ... Discord Botのトークン
    GEMINI_API_KEY  ... Google AI StudioのAPIキー
"""

import os
import re

import discord
from google import genai
from google.genai import types

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-2.5-flash"

# 「ぐるぐる」+ 半角/全角スペース(1個以上) + 残り全部
COMMAND_RE = re.compile(r"^ぐるぐる[ \u3000]+(.+)$", re.DOTALL)

intents = discord.Intents.default()
intents.message_content = True  # 開発者ポータルでも「Message Content Intent」をON
client = discord.Client(intents=intents)
gemini = genai.Client(api_key=GEMINI_API_KEY)

SEARCH_CONFIG = types.GenerateContentConfig(
    tools=[types.Tool(google_search=types.GoogleSearch())],
    system_instruction=(
        "あなたはGoogle検索の結果をまとめる検索アシスタントです。"
        "検索結果に基づいて、正確で簡潔に回答してください。"
        "ユーザーが使った言語で答えてください。"
    ),
)


def split_text(text: str, limit: int = 1900) -> list[str]:
    """Discordの2000文字制限に合わせて分割"""
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        chunks.append(text)
    return chunks


async def ai_search(query: str) -> str:
    resp = await gemini.aio.models.generate_content(
        model=MODEL, contents=query, config=SEARCH_CONFIG
    )
    answer = (resp.text or "").strip() or "結果が得られませんでした。"

    # 参照元URLを付ける
    sources = []
    try:
        meta = resp.candidates[0].grounding_metadata
        seen = set()
        for ch in meta.grounding_chunks or []:
            if ch.web and ch.web.uri not in seen:
                seen.add(ch.web.uri)
                sources.append(f"- {ch.web.title or 'link'}: <{ch.web.uri}>")
    except Exception:
        pass

    if sources:
        answer += "\n\n**参照元**\n" + "\n".join(sources[:5])
    return answer


@client.event
async def on_ready():
    print(f"ログイン完了: {client.user}")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    m = COMMAND_RE.match(message.content.strip())
    if not m:
        return

    query = m.group(1).strip()
    if not query:
        return

    async with message.channel.typing():
        try:
            result = await ai_search(query)
        except Exception as e:
            await message.reply(f"検索中にエラーが起きました: {e}")
            return

    chunks = split_text(result)
    await message.reply(chunks[0], mention_author=False)
    for c in chunks[1:]:
        await message.channel.send(c)


client.run(DISCORD_TOKEN)
