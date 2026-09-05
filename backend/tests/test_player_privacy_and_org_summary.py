"""[今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および
マルチテナント組織集計 API の単体テスト。

- ソルト付き SHA-256 不可逆ハッシュ化・平文非保存の検証
- ソルト再生成による過去データとの遮断 (即時完全匿名化・リセット)
- プライバシー同意 (オプトイン) 制御の検証
- 初回 vs リピーター比率・平均滞在時間・UU 集計ロジックの検証
- filter_metrics_readable によるサーバースコープ二重評価と存在秘匿の検証
- 保持期限超過データの自動削除 logic の検証
"""
import asyncio
import hashlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from services import player_presence


class TestPlayerPrivacyAndHashing(unittest.TestCase):
    """F-17/F-42: 不可逆ハッシュ化とソルト管理のテスト"""

    def test_salted_hash_irreversibility(self):
        """ソルト付きハッシュが64文字の16進数であり、平文を含まないこと"""
        player = "Notch"
        salt = "a1b2c3d4e5f67890" * 2
        h = player_presence.hash_player_name(player, salt)

        # 64文字のSHA-256 16進数
        self.assertEqual(len(h), 64)
        self.assertTrue(all(c in "0123456789abcdef" for c in h))

        # 平文がハッシュに含まれないこと
        self.assertNotIn(player, h)
        self.assertNotIn(player.lower(), h)

    def test_different_salts_produce_different_hashes(self):
        """同一プレイヤー名でもソルトが異なれば全く異なるハッシュになること"""
        player = "Alex"
        salt1 = "salt_alpha_12345678901234567890"
        salt2 = "salt_beta__12345678901234567890"

        h1 = player_presence.hash_player_name(player, salt1)
        h2 = player_presence.hash_player_name(player, salt2)

        self.assertNotEqual(h1, h2)

    def test_salt_rotation_severs_correlation(self):
        """ソルト再生成により同一プレイヤーの過去ハッシュと新規ハッシュが突合不能になること (即時完全匿名化)"""
        player = "Steve"
        old_salt = "old_salt_secret_11111111111111"
        new_salt = "new_salt_secret_22222222222222"

        hash_before = player_presence.hash_player_name(player, old_salt)
        hash_after = player_presence.hash_player_name(player, new_salt)

        self.assertNotEqual(hash_before, hash_after)
        # 過去データから現在のプレイヤー名への逆算も、現在データから過去データへの突合も不可能
        self.assertNotEqual(
            hashlib.sha256((player + new_salt).encode()).hexdigest(),
            hash_before,
        )

    def test_whitespace_normalization(self):
        """プレイヤー名の前後の余白が正規化されてハッシュ化されること"""
        salt = "common_salt_test_12345678901234"
        h1 = player_presence.hash_player_name("PlayerOne", salt)
        h2 = player_presence.hash_player_name("  PlayerOne  ", salt)
        self.assertEqual(h1, h2)

    def test_in_memory_presence_reset(self):
        """インメモリ一時スナップショットの登録とリセット動作"""
        sid = "server-test-1"
        player_presence.reset(sid)
        self.assertEqual(player_presence.unique_count(sid), 0)

        player_presence.record_names(sid, ["Alice", "Bob"])
        self.assertEqual(player_presence.unique_count(sid), 2)

        # 重複はカウントされない
        player_presence.record_names(sid, ["Alice", "Charlie"])
        self.assertEqual(player_presence.unique_count(sid), 3)

        player_presence.reset(sid)
        self.assertEqual(player_presence.unique_count(sid), 0)


class TestDetailConsentAndPersistence(unittest.IsolatedAsyncioTestCase):
    """F-17/F-42: 同意管理と永続化処理のテスト"""

    async def test_detail_disabled_by_default_does_not_persist(self):
        """詳細収集が無効 (未同意) の場合、DBへのハッシュ保存が一切行われないこと"""
        db = AsyncMock()
        sid = "server-opt-out"

        with patch("services.player_presence.is_detail_enabled", return_value=False):
            now = datetime.now(timezone.utc)
            await player_presence.record_names_persistent(db, sid, ["Player1", "Player2"], now)

            # DB への add / commit が一切呼ばれないこと
            db.add_all.assert_not_called()
            db.commit.assert_not_called()

    async def test_detail_enabled_persists_hashes_only(self):
        """詳細収集が有効な場合、ソルト付きハッシュのみが保存され平文は保存されないこと"""
        db = AsyncMock()
        sid = "server-opt-in"
        test_salt = "mock_secure_salt_value_12345678"

        class DummyPlayerSessionHash:
            def __init__(self, server_id=None, player_hash=None, sampled_at=None):
                self.server_id = server_id
                self.player_hash = player_hash
                self.sampled_at = sampled_at

        with patch("services.player_presence.is_detail_enabled", return_value=True), \
             patch("services.player_presence.get_or_create_salt", return_value=test_salt), \
             patch("models.PlayerSessionHash", DummyPlayerSessionHash):

            now = datetime.now(timezone.utc)
            players = ["Alice", "Bob"]
            await player_presence.record_names_persistent(db, sid, players, now)

            db.add_all.assert_called_once()
            entries = db.add_all.call_args[0][0]
            self.assertEqual(len(entries), 2)

            # 保存されたオブジェクトを検証
            saved_hashes = [e.player_hash for e in entries]
            for p in players:
                # 平文が保存されていないこと
                self.assertNotIn(p, saved_hashes)
                # 正しいソルト付きハッシュであること
                expected_hash = hashlib.sha256((p + test_salt).encode("utf-8")).hexdigest()
                self.assertIn(expected_hash, saved_hashes)

            db.commit.assert_called_once()


class TestMetricsPlayerDetailAnalytics(unittest.IsolatedAsyncioTestCase):
    """F-17: 初回 vs リピーター・UU・滞在時間集計のテスト"""

    async def test_unconsented_returns_consent_required(self):
        """同意が無効な場合、consent_required: True かつ UU フィールドが None で返ること"""
        from services import metrics_player_analysis
        db = AsyncMock()
        sid = "server-unconsented"
        since = datetime.now(timezone.utc) - timedelta(days=7)
        until = datetime.now(timezone.utc)

        with patch("services.player_presence.is_detail_enabled", return_value=False), \
             patch("services.player_presence.get_salt_rotated_at", return_value=None):

            res = await metrics_player_analysis.compute_player_detail_analytics(
                db, sid, since, until
            )

            self.assertFalse(res["detailed_analytics_enabled"])
            self.assertTrue(res["consent_required"])
            self.assertIsNone(res["period_uu"])
            self.assertIsNone(res["daily_uu"])
            self.assertEqual(res["new_players_count"], 0)
            self.assertEqual(res["returning_players_count"], 0)

    async def test_new_vs_returning_ratio_calculation(self):
        """期間前の履歴有無により初回プレイヤーとリピーターが正確に分類されること"""
        from services import metrics_player_analysis

        db = AsyncMock()
        sid = "server-analytics"
        now = datetime.now(timezone.utc)
        since = now - timedelta(days=7)
        until = now

        # モックデータ: 期間内のプレイヤー hash1, hash2, hash3
        # hash1 は期間前にも出現歴あり (リピーター)
        # hash2, hash3 は初出現 (新規)
        hash_ret = "hash_returning_000000000000000000000000000000000000000000000000001"
        hash_new1 = "hash_new_user_1_000000000000000000000000000000000000000000000000002"
        hash_new2 = "hash_new_user_2_000000000000000000000000000000000000000000000000003"

        period_rows = [
            (hash_ret, since + timedelta(days=1)),
            (hash_ret, since + timedelta(days=2)),
            (hash_new1, since + timedelta(days=3)),
            (hash_new2, since + timedelta(days=4)),
        ]

        # DAU/WAU/MAU クエリ結果モック
        scalar_mock = MagicMock()
        scalar_mock.scalar.side_effect = [5, 10, 20]

        # 期間クエリ結果モック
        period_res_mock = MagicMock()
        period_res_mock.all.return_value = period_rows

        # 期間前リピーター判定サブクエリ結果モック (hash_ret のみ存在)
        prior_res_mock = MagicMock()
        prior_res_mock.scalars.return_value.all.return_value = [hash_ret]

        db.execute.side_effect = [
            scalar_mock,      # 24h
            scalar_mock,      # 7d
            scalar_mock,      # 30d
            period_res_mock,  # period rows
            prior_res_mock,   # prior hashes
        ]

        class MockColumn:
            def __eq__(self, other): return self
            def __ge__(self, other): return self
            def __le__(self, other): return self
            def __lt__(self, other): return self
            def asc(self): return self
            def desc(self): return self
            def in_(self, other): return self

        class MockPlayerSessionHash:
            server_id = MockColumn()
            sampled_at = MockColumn()
            player_hash = MockColumn()

        with patch("services.player_presence.is_detail_enabled", return_value=True), \
             patch("services.player_presence.get_salt_rotated_at", return_value="2026-09-01T00:00:00Z"), \
             patch("models.PlayerSessionHash", MockPlayerSessionHash):

            res = await metrics_player_analysis.compute_player_detail_analytics(
                db, sid, since, until, nominal_interval_seconds=10.0
            )

            self.assertTrue(res["detailed_analytics_enabled"])
            self.assertFalse(res["consent_required"])
            self.assertEqual(res["period_uu"], 3)
            self.assertEqual(res["returning_players_count"], 1)
            self.assertEqual(res["new_players_count"], 2)
            self.assertAlmostEqual(res["returning_ratio"], round(1 / 3, 3))
            self.assertAlmostEqual(res["new_ratio"], round(2 / 3, 3))
            self.assertIsNotNone(res["avg_playtime_seconds"])
            self.assertGreater(len(res["daily_uu_trend"]), 0)


class TestMultiTenantOrgSummary(unittest.IsolatedAsyncioTestCase):
    """F-41: 組織横断メトリクス集計および存在秘匿のテスト"""

    async def test_filter_metrics_readable_hides_unauthorized_servers(self):
        """メトリクス閲覧権限のないサーバーが完全に除外され、存在が秘匿されること"""
        from services.metrics_permissions import filter_metrics_readable

        db = AsyncMock()
        user = MagicMock()
        user.role = "user"

        server_ids = ["srv-allowed-1", "srv-secret-2", "srv-allowed-3"]

        # srv-secret-2 は権限スコープ外
        async def mock_allowed_server_ids(d, u):
            return ["srv-allowed-1", "srv-allowed-3"]

        async def mock_has_server_perm(d, u, perm, sid):
            return sid in ("srv-allowed-1", "srv-allowed-3")

        with patch("services.permission_service.allowed_server_ids", side_effect=mock_allowed_server_ids), \
             patch("services.permission_service.server_scope_allows", side_effect=lambda allowed, sid: sid in allowed), \
             patch("services.permission_service.user_has_server_permission", side_effect=mock_has_server_perm):

            readable = await filter_metrics_readable(db, user, server_ids)

            # 許可されたサーバーのみが返り、秘匿サーバーは存在すら漏らさない
            self.assertEqual(readable, ["srv-allowed-1", "srv-allowed-3"])
            self.assertNotIn("srv-secret-2", readable)

    async def test_admin_has_full_access(self):
        """管理者ロールは全サーバーのメトリクス閲覧が可能であること"""
        from services.metrics_permissions import filter_metrics_readable

        db = AsyncMock()
        admin_user = MagicMock()
        admin_user.role = "admin"

        server_ids = ["srv-1", "srv-2", "srv-3"]
        readable = await filter_metrics_readable(db, admin_user, server_ids)
        self.assertEqual(readable, server_ids)


class TestRetentionCleanupPlayerHash(unittest.TestCase):
    """F-42: 保持期限自動クリーンアップのテスト"""

    def test_cutoff_resolution(self):
        """保持日数が0の場合は無期限保持 (None)、正の整数の場合は過去の cutoff 日時が返ること"""
        from services.metrics_retention import resolve_retention_cutoff

        now = datetime(2026, 9, 5, 12, 0, 0, tzinfo=timezone.utc)

        self.assertIsNone(resolve_retention_cutoff(0, now))
        self.assertIsNone(resolve_retention_cutoff(-1, now))

        cutoff_30d = resolve_retention_cutoff(30, now)
        self.assertEqual(cutoff_30d, now - timedelta(days=30))

        cutoff_7d = resolve_retention_cutoff(7, now)
        self.assertEqual(cutoff_7d, now - timedelta(days=7))


if __name__ == "__main__":
    unittest.main()
