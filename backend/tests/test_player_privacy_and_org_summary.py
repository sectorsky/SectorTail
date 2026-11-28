# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for privacy-preserving player detail analytics, salted hashing, and multi-tenant summaries.
JA: プライバシー配慮型プレイヤー詳細分析、ソルト付きハッシュ化、およびマルチテナント集約のテスト。
"""

import hashlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from services import player_presence
from sqlalchemy import column as sa_column


class TestPlayerPrivacyAndHashing(unittest.TestCase):
    """
    EN: Test suite for irreversible salted player hashing and salt rotation.
    JA: 不可逆ソルト付きプレイヤーハッシュ化およびソルトローテーションのテストスイート。
    """

    def test_salted_hash_irreversibility(self):
        """
        EN: Verify that salted hashes produce 64-character hex strings without plaintext.
        JA: ソルト付きハッシュが平文を含まない64文字の16進数文字列であることを検証する。
        """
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
        """
        EN: Verify that different salts produce distinct hashes for the same player name.
        JA: 同一プレイヤー名でも異なるソルトでは完全に異なるハッシュが生成されることを検証する。
        """
        player = "Alex"
        salt1 = "salt_alpha_12345678901234567890"
        salt2 = "salt_beta__12345678901234567890"

        h1 = player_presence.hash_player_name(player, salt1)
        h2 = player_presence.hash_player_name(player, salt2)

        self.assertNotEqual(h1, h2)

    def test_salt_rotation_severs_correlation(self):
        """
        EN: Verify that salt rotation severs correlation between old and new sessions.
        JA: ソルト再生成により過去と新規のセッション突合が不可能になることを検証する。
        """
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
        """
        EN: Verify that whitespace around player names is normalized prior to hashing.
        JA: ハッシュ化前にプレイヤー名の前後の空白が正規化されることを検証する。
        """
        salt = "common_salt_test_12345678901234"
        h1 = player_presence.hash_player_name("PlayerOne", salt)
        h2 = player_presence.hash_player_name("  PlayerOne  ", salt)
        self.assertEqual(h1, h2)

    def test_in_memory_presence_reset(self):
        """
        EN: Verify registration and reset lifecycle of in-memory presence snapshots.
        JA: インメモリ一時スナップショットの登録とリセット動作を検証する。
        """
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
    """
    EN: Test suite for detail analytics consent management and persistence.
    JA: 詳細分析の同意管理および永続化処理のテストスイート。
    """

    async def test_detail_disabled_by_default_does_not_persist(self):
        """
        EN: Verify that hashes are not persisted when detail analytics is disabled.
        JA: 詳細収集が無効な場合にDBへのハッシュ保存が行われないことを検証する。
        """
        db = AsyncMock()
        db.add_all = MagicMock()
        sid = "server-opt-out"

        with patch("services.player_presence.is_detail_enabled", return_value=False):
            now = datetime.now(timezone.utc)
            await player_presence.record_names_persistent(db, sid, ["Player1", "Player2"], now)

            # DB への add / commit が一切呼ばれないこと
            db.add_all.assert_not_called()
            db.commit.assert_not_called()

    async def test_detail_enabled_persists_hashes_only(self):
        """
        EN: Verify that only salted hashes and no plaintext player names are persisted.
        JA: 詳細収集が有効な場合にソルト付きハッシュのみが保存され平文が残らないことを検証する。
        """
        db = AsyncMock()
        db.add_all = MagicMock()
        sid = "server-opt-in"
        test_salt = "mock_secure_salt_value_12345678"

        class DummyPlayerSessionHash:
            def __init__(self, server_id=None, player_hash=None, sampled_at=None):
                self.server_id = server_id
                self.player_hash = player_hash
                self.sampled_at = sampled_at

        with (
            patch("services.player_presence.is_detail_enabled", return_value=True),
            patch("services.player_presence.get_or_create_salt", return_value=test_salt),
            patch("models.PlayerSessionHash", DummyPlayerSessionHash),
        ):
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
    """
    EN: Test suite for first-time vs returning players, UU, and session durations.
    JA: 初回 vs リピーター、UU数、および滞在時間集計のテストスイート。
    """

    async def test_always_enabled_returns_detail_schema(self):
        """
        EN: Verify detail schema response contract under default analytics configuration.
        JA: 常時有効化設定における詳細分析スキーマのレスポンス契約を検証する。
        """
        from services import metrics_player_analysis

        db = AsyncMock()
        sid = "server-unconsented"
        since = datetime.now(timezone.utc) - timedelta(days=7)
        until = datetime.now(timezone.utc)

        # 期間内データ 0 件のモック:
        #   DAU/WAU/MAU / period_uu → 0、min_seen / 日別 / 期間行 → 空
        empty_scalar = MagicMock()
        empty_scalar.scalar.return_value = 0
        empty_rows = MagicMock()
        empty_rows.all.return_value = []

        db.execute.side_effect = [
            empty_scalar,  # 24h UU
            empty_scalar,  # 7d UU
            empty_scalar,  # 30d UU
            empty_scalar,  # period UU (count distinct)
            empty_rows,  # min(sampled_at) ハッシュ別
            empty_rows,  # 日別 distinct ハッシュ
            empty_rows,  # 期間内全サンプル (滞在時間用)
        ]

        # [] SQL 集約 (count(distinct) / min / strftime GROUP BY) を
        # 通すため、裸のモックではなく SQLAlchemy の column() を使う
        # (ステートメント構築は実物、実行は db.execute のモックが担う)。
        class MockPlayerSessionHash:
            server_id = sa_column("server_id")
            sampled_at = sa_column("sampled_at")
            player_hash = sa_column("player_hash")

        with (
            patch("services.player_presence.is_detail_enabled", return_value=False),
            patch("services.player_presence.get_salt_rotated_at", return_value=None),
            patch("models.PlayerSessionHash", MockPlayerSessionHash),
        ):
            res = await metrics_player_analysis.compute_player_detail_analytics(db, sid, since, until)

            # 同意状態 (旧ゲート) を偽にしても常時有効契約が返ること
            self.assertTrue(res["detailed_analytics_enabled"])
            self.assertFalse(res["consent_required"])
            self.assertEqual(res["period_uu"], 0)
            self.assertEqual(res["daily_uu"], 0)
            self.assertEqual(res["new_players_count"], 0)
            self.assertEqual(res["returning_players_count"], 0)

    async def test_is_detail_enabled_is_always_true(self):
        """
        EN: Verify that is_detail_enabled consistently returns True.
        JA: is_detail_enabledが常にTrueを返すことを検証する。
        """
        db = AsyncMock()
        self.assertTrue(await player_presence.is_detail_enabled(db, "server-any-1"))
        self.assertTrue(await player_presence.is_detail_enabled(db, "server-any-2"))

    async def test_new_vs_returning_ratio_calculation(self):
        """
        EN: Verify accurate categorization of new and returning players based on prior history.
        JA: 期間前の履歴有無に基づいて初回プレイヤーとリピーターが正確に分類されることを検証する。
        """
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

        # DAU/WAU/MAU / period UU クエリ結果モック (count distinct)
        scalar_mock = MagicMock()
        scalar_mock.scalar.side_effect = [5, 10, 20, 3]

        # [] 初回出現時刻 (min sampled_at) モック:
        # hash_ret は期間前に初出現 (リピーター)、hash_new1/2 は期間内に初出現 (新規)
        min_seen_mock = MagicMock()
        min_seen_mock.all.return_value = [
            (hash_ret, since - timedelta(days=1)),
            (hash_new1, since + timedelta(days=3)),
            (hash_new2, since + timedelta(days=4)),
        ]

        # 日別 distinct ハッシュ行モック (日次推移用)
        daily_rows_mock = MagicMock()
        daily_rows_mock.all.return_value = period_rows

        # 期間内全サンプル行モック (平均滞在時間用)
        period_res_mock = MagicMock()
        period_res_mock.all.return_value = period_rows

        db.execute.side_effect = [
            scalar_mock,  # 24h / 7d / 30d / period UU
            scalar_mock,
            scalar_mock,
            scalar_mock,
            min_seen_mock,  # min(sampled_at) ハッシュ別
            daily_rows_mock,  # 日別 distinct ハッシュ
            period_res_mock,  # 期間内全サンプル
        ]

        # [] SQL 集約 (count(distinct) / min / strftime GROUP BY) を
        # 通すため、裸のモックではなく SQLAlchemy の column() を使う
        # (ステートメント構築は実物、実行は db.execute のモックが担う)。
        class MockPlayerSessionHash:
            server_id = sa_column("server_id")
            sampled_at = sa_column("sampled_at")
            player_hash = sa_column("player_hash")

        with (
            patch("services.player_presence.is_detail_enabled", return_value=True),
            patch("services.player_presence.get_salt_rotated_at", return_value="2026-09-01T00:00:00Z"),
            patch("models.PlayerSessionHash", MockPlayerSessionHash),
        ):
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
            # [] 日次推移の新規/リピーター分岐は初出現時刻 (min sampled_at) ベース。
            # hash_ret は期間前初出現のため全日程でリピーター、
            # hash_new1/2 は初出現日のみ新規、翌日以降はリピーターとなる。
            trend = {row["date"]: row for row in res["daily_uu_trend"]}
            d1 = (since + timedelta(days=3)).strftime("%Y-%m-%d")
            d2 = (since + timedelta(days=4)).strftime("%Y-%m-%d")
            self.assertEqual(trend[d1]["new_count"], 1)
            self.assertEqual(trend[d1]["returning_count"], 0)
            self.assertEqual(trend[d2]["new_count"], 1)
            self.assertEqual(trend[d2]["returning_count"], 0)


class TestMultiTenantOrgSummary(unittest.IsolatedAsyncioTestCase):
    """
    EN: Test suite for cross-server organization metrics aggregation and isolation.
    JA: 組織横断メトリクス集計および存在秘匿のテストスイート。
    """

    async def test_filter_metrics_readable_hides_unauthorized_servers(self):
        """
        EN: Verify that unauthorized servers are strictly hidden from metrics viewing.
        JA: 閲覧権限のないサーバーがメトリクス閲覧から完全に除外されることを検証する。
        """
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

        with (
            patch("services.permission_service.allowed_server_ids", side_effect=mock_allowed_server_ids),
            patch("services.permission_service.server_scope_allows", side_effect=lambda allowed, sid: sid in allowed),
            patch("services.permission_service.user_has_server_permission", side_effect=mock_has_server_perm),
        ):
            readable = await filter_metrics_readable(db, user, server_ids)

            # 許可されたサーバーのみが返り、秘匿サーバーは存在すら漏らさない
            self.assertEqual(readable, ["srv-allowed-1", "srv-allowed-3"])
            self.assertNotIn("srv-secret-2", readable)

    async def test_admin_has_full_access(self):
        """
        EN: Verify that admin role has access to view metrics across all servers.
        JA: 管理者ロールが全サーバーのメトリクス閲覧権限を持つことを検証する。
        """
        from services.metrics_permissions import filter_metrics_readable

        db = AsyncMock()
        admin_user = MagicMock()
        admin_user.role = "admin"

        server_ids = ["srv-1", "srv-2", "srv-3"]
        readable = await filter_metrics_readable(db, admin_user, server_ids)
        self.assertEqual(readable, server_ids)


class TestRetentionCleanupPlayerHash(unittest.TestCase):
    """
    EN: Test suite for retention policy automated cleanup of old player hashes.
    JA: 保持期限切れプレイヤーハッシュの自動クリーンアップテストスイート。
    """

    def test_cutoff_resolution(self):
        """
        EN: Verify resolution of retention cutoff datetime strings and indefinite retention.
        JA: 保持期限カットオフ日時の算出および無期限保持の判定を検証する。
        """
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
