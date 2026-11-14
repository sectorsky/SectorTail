"""
EN: Discord service managing bot client integration and server lifecycle notification broadcasts.
JA: Bot クライアント連携およびサーバーライフサイクル通知配信を管理する Discord サービス。
"""

import asyncio
import logging

import httpx

try:
    import discord
    from discord.ext import commands

    DISCORD_AVAILABLE = True
except ImportError:
    DISCORD_AVAILABLE = False


logger = logging.getLogger(__name__)


class DiscordService:
    def __init__(self):
        self.bots: dict[str, "commands.Bot"] = {}
        self._webhook_cache: dict[str, str] = {}  # server_id → webhook_url

    async def start_bot(self, server_id: str, token: str, channel_id: str):
        if not DISCORD_AVAILABLE:
            logger.warning("discord.py not installed; skipping bot start")
            return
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
                from services.minecraft import MinecraftManager

                proc = MinecraftManager.get(server_id)
                if proc and proc.status == "running":
                    clean = message.content.replace('"', "'")
                    await proc.send_command(
                        f'tellraw @a {{"text":"[Discord] {message.author.display_name}: {clean}","color":"aqua"}}'
                    )

        # スラッシュコマンド: /status
        @bot.tree.command(name="status", description="Minecraftサーバーの状態を確認")
        async def slash_status(interaction: discord.Interaction):
            from services.minecraft import MinecraftManager

            proc = MinecraftManager.get(server_id)
            if proc and proc.status == "running":
                usage = proc.get_resource_usage()
                msg = f"🟢 **稼働中**\nCPU: {usage.get('cpu', 0):.1f}%\nメモリ: {usage.get('memory_mb', 0):.0f} MB"
            else:
                msg = "🔴 **停止中**"
            await interaction.response.send_message(msg)

        # スラッシュコマンド: /players
        @bot.tree.command(name="players", description="オンラインプレイヤーを確認")
        async def slash_players(interaction: discord.Interaction):
            from services.minecraft import MinecraftManager

            proc = MinecraftManager.get(server_id)
            if proc and proc.status == "running":
                await proc.send_command("list")
                msg = "プレイヤーリストをMinecraftに送信しました"
            else:
                msg = "サーバーが起動していません"
            await interaction.response.send_message(msg)

        self.bots[server_id] = bot
        asyncio.create_task(bot.start(token))

    async def stop_bot(self, server_id: str):
        if not DISCORD_AVAILABLE:
            return
        bot = self.bots.pop(server_id, None)
        if bot:
            await bot.close()

    # ── Webhook 通知 ──────────────────────────────────────────────

    async def send_webhook(self, webhook_url: str, content: str = None, embed: dict = None):
        """
        EN: Validate target webhook URL against SSRF rules and post notification payload without following redirects.
        JA: SSRF ルールで送信先 Webhook URL を検証し、リダイレクトを追跡せずに通知ペイロードを送信する。
        """
        if not webhook_url:
            return
        from services import webhook_guard

        ok, reason = await webhook_guard.validate_webhook_url(webhook_url, resolve_dns=True)
        if not ok:
            logger.warning("Webhook blocked by SSRF guard: %s", reason)
            return
        payload: dict = {}
        if content:
            payload["content"] = content
        if embed:
            payload["embeds"] = [embed]
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
                resp = await client.post(webhook_url, json=payload)
                if resp.status_code not in (200, 204):
                    logger.warning(f"Webhook returned {resp.status_code}: {resp.text}")
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Webhook send error: {e}")

    async def notify_server_event(
        self, server_id: str, channel_id: str, event: str, server_name: str, webhook_url: str = None
    ):
        """
        EN: Broadcast server lifecycle event (start, stop, crash) to configured Discord channels.
        JA: サーバーライフサイクルイベント（起動、停止、クラッシュ）を設定済み Discord チャネルへ通知する。
        """
        event_map = {
            "start": ("🟢", "起動", 0x57F287),
            "stop": ("🔴", "停止", 0xED4245),
            "crash": ("⚠️", "クラッシュ", 0xFEE75C),
            "restart": ("🔄", "再起動", 0x5865F2),
            "backup": ("💾", "バックアップ完了", 0x3BA55D),
        }
        icon, label, color = event_map.get(event, ("ℹ️", event, 0x99AAB5))
        title = f"{icon} {server_name} が {label} しました"

        embed = {
            "title": title,
            "color": color,
            "footer": {"text": "SectorTail"},
        }

        # Webhook があればそちらを優先（Bot不要）
        if webhook_url:
            await self.send_webhook(webhook_url, embed=embed)

        # Bot が起動中ならEmbedを送信
        bot = self.bots.get(server_id)
        if bot and DISCORD_AVAILABLE:
            try:
                channel = bot.get_channel(int(channel_id))
                if channel:
                    dc_embed = discord.Embed(title=title, color=color)
                    await channel.send(embed=dc_embed)
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Discord bot embed send error: {e}")

    async def send_embed(self, server_id: str, channel_id: str, title: str, description: str, color: int = 0x00FF99):
        bot = self.bots.get(server_id)
        if not bot or not DISCORD_AVAILABLE:
            return
        try:
            channel = bot.get_channel(int(channel_id))
            if channel:
                embed = discord.Embed(title=title, description=description, color=color)
                await channel.send(embed=embed)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Discord send error: {e}")

    async def send_notification(self, server_id: str, channel_id: str, message: str):
        await self.send_embed(server_id, channel_id, "📢 SectorTail", message)

    async def close(self):
        for bot in self.bots.values():
            try:
                await bot.close()
            except Exception:  # noqa: BLE001
                pass
        self.bots.clear()
