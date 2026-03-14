"""
Discord Bot Service - notification + bidirectional chat sync
"""
import asyncio
import logging
from typing import Optional
import discord
from discord.ext import commands
from core.config import settings

logger = logging.getLogger(__name__)


class DiscordService:
    def __init__(self):
        self.bots: dict[str, commands.Bot] = {}

    async def start_bot(self, server_id: str, token: str, channel_id: str):
        if server_id in self.bots:
            await self.stop_bot(server_id)

        intents = discord.Intents.default()
        intents.message_content = True
        bot = commands.Bot(command_prefix="!", intents=intents)

        @bot.event
        async def on_ready():
            logger.info(f"Discord bot ready for server {server_id}: {bot.user}")

        @bot.event
        async def on_message(message: discord.Message):
            if message.author.bot:
                return
            if str(message.channel.id) == channel_id:
                # チャット同期: DiscordメッセージをMinecraftへ転送
                from services.minecraft import MinecraftManager
                proc = MinecraftManager.get(server_id)
                if proc and proc.status == "running":
                    clean = message.content.replace('"', "'")
                    await proc.send_command(
                        f'tellraw @a {{"text":"[Discord] {message.author.display_name}: {clean}","color":"aqua"}}'
                    )

        self.bots[server_id] = bot
        asyncio.create_task(bot.start(token))

    async def stop_bot(self, server_id: str):
        bot = self.bots.pop(server_id, None)
        if bot:
            await bot.close()

    async def send_embed(self, server_id: str, channel_id: str,
                         title: str, description: str, color: int = 0x00ff99):
        """Embedメッセージ送信"""
        bot = self.bots.get(server_id)
        if not bot:
            return
        try:
            channel = bot.get_channel(int(channel_id))
            if channel:
                embed = discord.Embed(title=title, description=description, color=color)
                await channel.send(embed=embed)
        except Exception as e:
            logger.warning(f"Discord send error: {e}")

    async def send_notification(self, server_id: str, channel_id: str, message: str):
        await self.send_embed(server_id, channel_id, "📢 Sector-Tail", message)

    async def close(self):
        for bot in self.bots.values():
            try:
                await bot.close()
            except Exception:
                pass
        self.bots.clear()
