# SectorTail コードツリーおよび各ファイルの詳細要約

## 1. ディレクトリツリー

```text
./
    AGENTS.md
    CONTRIBUTING.md
    DESIGN.md
    LICENSE
    README.md
    file_list.txt
    fix_cloud.py
    fix_next_config.py
    pyproject.toml
    setup-termux.sh
    setup-ubuntu.sh
    setup-windows.ps1
    start-termux-dev.sh
    start-termux-prod.sh
    start-termux.sh
    start-ubuntu-dev-concurrently.sh
    start-ubuntu-dev.sh
    start-ubuntu-prod.sh
    start-windows-dev.bat
    start-windows-prod.bat
    summarize.py
    backend/
        database.py
        main.py
        models.py
        requirements-dev.txt
        requirements-termux.txt
        requirements.txt
        schemas.py
        core/
            __init__.py
            config.py
            crypto.py
            dependencies.py
            i18n_helper.py
            ids.py
            logging.py
            platform_utils.py
            rate_limiter.py
            security.py
        routers/
            __init__.py
            admin_logs.py
            alerts.py
            audit.py
            auth.py
            backup.py
            console.py
            delegation.py
            discord_bot.py
            discord_credentials.py
            files.py
            groups.py
            i18n.py
            import_local.py
            import_sessions.py
            java.py
            licenses.py
            metrics.py
            metrics_admin.py
            metrics_export.py
            metrics_views.py
            mods.py
            notifications.py
            players.py
            reports.py
            roles.py
            scheduler.py
            security.py
            server_mods.py
            server_mods_search.py
            server_mods_updates.py
            server_scope.py
            server_tags.py
            servers.py
            settings.py
            system.py
            tasks.py
            transfer.py
            users.py
            users_me.py
        services/
            __init__.py
            alert_engine.py
            alert_events.py
            alert_notify.py
            alert_service.py
            app_settings_helper.py
            audit_service.py
            backup_archiver.py
            backup_destinations.py
            backup_existence.py
            backup_history.py
            backup_restore.py
            backup_runtime.py
            backup_service.py
            backup_staging.py
            backup_state.py
            delegation_service.py
            discord_credentials.py
            discord_service.py
            download_ticket_service.py
            export_limiter.py
            file_service.py
            grant_expiry_service.py
            i18n_helper.py
            import_phase4_worker.py
            import_session_service.py
            import_upload_service.py
            java_manager.py
            launch_command.py
            metrics_aggregation.py
            metrics_analysis.py
            metrics_anomaly.py
            metrics_baseline.py
            metrics_downsample.py
            metrics_export.py
            metrics_forecast.py
            metrics_heatmap.py
            metrics_pdf_renderer.py
            metrics_permissions.py
            metrics_player_analysis.py
            metrics_probe.py
            metrics_report.py
            metrics_retention.py
            metrics_retention_policy.py
            metrics_service.py
            mfa_service.py
            minecraft.py
            minecraft_control.py
            minecraft_save_control.py
            modpack_worker.py
            neoforge_version.py
            notification_service.py
            oauth_client_store.py
            path_safety.py
            permission_service.py
            player_files_service.py
            player_presence.py
            privacy_service.py
            scheduler_service.py
            security_notification_service.py
            server_download.py
            server_import_service.py
            server_notification_service.py
            server_properties.py
            session_registry.py
            session_service.py
            sevenzip.py
            sftp_service.py
            storage_adapters.py
            storage_service.py
            task_manager.py
            transfer_service.py
            user_service.py
            webhook_guard.py
            import_engine/
                __init__.py
                archives.py
                flatten.py
                minecraft_detect.py
                os_fixups.py
                safety.py
            scheduler_engine/
                __init__.py
                comparison.py
                condition_eval.py
                cron_utils.py
                definitions.py
                describe.py
                discord_templates.py
                legacy_resource_monitor.py
                log_event_bridge.py
                models.py
                normalize.py
                runtime_resolver.py
                server_status_bridge.py
                state_tracker.py
                task_definitions.py
                task_executor.py
                task_handler_discord.py
                task_handler_io.py
                task_handler_schedule.py
                task_handler_wait.py
                task_handlers.py
                task_normalize.py
                timezone_resolver.py
                tz_utils.py
            storage/
                __init__.py
                base.py
                cloud.py
                local.py
                remote.py
        tests/
            conftest.py
            test_alerts_phase2.py
            test_app_info.py
            test_final_hardening.py
            test_import_commit_gc.py
            test_import_foundation.py
            test_import_legacy_removed.py
            test_import_local.py
            test_import_phase4.py
            test_import_sessions_api.py
            test_import_upload.py
            test_licenses_api.py
            test_logging.py
            test_metrics_anomaly.py
            test_metrics_dashboard.py
            test_metrics_foundation.py
            test_metrics_phase3.py
            test_metrics_phase5.py
            test_metrics_phase7.py
            test_no_redirect_slashes.py
            test_player_privacy_and_org_summary.py
            test_server_control_types.py
            test_server_download.py
            test_server_import_api.py
            test_server_java_version.py
            test_server_mods.py
            test_server_mods_modpack.py
            test_server_mods_search.py
            test_server_mods_updates.py
            test_server_tags_routing.py
    data/
        app-info.json
        config/
            executable_allowlist.default.json
        lang/
            en_US.json
            ja_JP.json
        license/
            node-licenses.json
            python-licenses.json
            validation-report.json
    deploy/
        sector-tail-backend.service
        sector-tail-frontend.service
    docs/
        CODE_TREE_ja.md
        design-tokens.json
        licensing.en.md
        licensing.md
        logging.md
    frontend/
        eslint.config.mjs
        next-env.d.ts
        next.config.js
        package-lock.json
        package.json
        postcss.config.js
        tsconfig.json
        scripts/
            generate-licenses.js
            license-i18n.js
            run-next.js
            sync-app-info.js
            validate-licenses.js
        src/
            app/
                globals.css
                layout.tsx
                page.tsx
                sw.ts
                admin/
                    audit/
                        page.tsx
                    delegation/
                        page.tsx
                    groups/
                        page.tsx
                    java/
                        page.tsx
                    roles/
                        page.tsx
                    scheduler/
                        page.tsx
                    security/
                        page.tsx
                    settings/
                        page.tsx
                    users/
                        page.tsx
                alerts/
                    page.tsx
                    incidents/
                        page.tsx
                        [id]/
                            page.tsx
                analytics/
                    page.tsx
                dashboard/
                    page.tsx
                files/
                    page.tsx
                mods/
                    page.tsx
                notifications/
                    page.tsx
                oauth/
                    callback/
                        page.tsx
                servers/
                    page.tsx
                    [id]/
                        page.tsx
                        backup/
                            page.tsx
                        console/
                            page.tsx
                        edit/
                            page.tsx
                        files/
                            page.tsx
                        mods/
                            page.tsx
                        players/
                            page.tsx
                        scheduler/
                            page.tsx
                        settings/
                            page.tsx
            components/
                BackButton.tsx
                ClientErrorLogger.tsx
                DynamicManifest.tsx
                I18nLoadingSplash.tsx
                LanguageSelector.tsx
                LoadingSpinner.tsx
                NotificationCenter.tsx
                PermissionGate.tsx
                PwaHeaderColor.tsx
                ReauthModal.tsx
                SwCleanup.tsx
                TaskOverlay.tsx
                ThemeToggle.tsx
                TimezonePicker.tsx
                Tooltip.tsx
                about/
                    AboutAppModal.tsx
                alerts/
                    AlertRuleModal.tsx
                auth/
                    MfaStepForm.tsx
                backup/
                    BackupHistoryList.tsx
                    BackupPathTree.tsx
                    BackupProfileModal.tsx
                    BackupRunProfileModal.tsx
                    BackupStorageTargetsEditor.tsx
                    BackupTaskEditor.tsx
                    RestoreModal.tsx
                    destination/
                        AuthStateBadge.tsx
                        DestinationBrowserModal.tsx
                        DestinationForms.tsx
                console/
                    ConsoleFilter.tsx
                    ConsoleInput.tsx
                    ConsoleViewer.tsx
                discord/
                    DiscordCredentialEditor.tsx
                    DiscordCredentialInheritModal.tsx
                    DiscordCredentialsPanel.tsx
                editor/
                    BackupConfirmModal.tsx
                    EditorContainer.tsx
                    EditorSidebar.tsx
                    EditorStatusBar.tsx
                    EditorTabs.tsx
                    EditorToolbar.tsx
                    EncodingConfirmModal.tsx
                    MonacoDiffWrapper.tsx
                    MonacoEditorWrapper.tsx
                    UnsavedConfirmModal.tsx
                files/
                    FileActionBar.tsx
                    FileBreadcrumbs.tsx
                    FileContextMenu.tsx
                    FileEditorModal.tsx
                    FileList.tsx
                    FileManager.tsx
                    FileRow.tsx
                    FileToolbar.tsx
                    RenameModal.tsx
                    TransferModal.tsx
                icons/
                    JavaCupIcon.tsx
                import/
                    ImportModal.tsx
                    LocalServerDirectoryPicker.tsx
                    useImportSession.ts
                layout/
                    AppLayout.tsx
                    Header.tsx
                    Sidebar.tsx
                metrics/
                    AdvancedChart.tsx
                    AutoRefreshControl.tsx
                    BaselinePanel.tsx
                    ChangeEventForm.tsx
                    ComparePanel.tsx
                    CustomRangeForm.tsx
                    ExportPanel.tsx
                    ForecastCard.tsx
                    JvmWorldPanel.tsx
                    KpiCards.tsx
                    MetricsChart.tsx
                    MetricsHeatmap.tsx
                    MetricsSummaryTable.tsx
                    MissingDataDetailModal.tsx
                    PlayerAnalyticsCard.tsx
                    PlayerUniqueRepeatPanel.tsx
                    PrivacyConsentModal.tsx
                    ReportButton.tsx
                    SavedViewsBar.tsx
                roles/
                    RoleEditModal.tsx
                scheduler/
                    ExecutionControlEditor.tsx
                    NumberDraftInput.tsx
                    SchedulerPreviewPanel.tsx
                    SchedulerProfileModal.tsx
                    SchedulerScheduleTab.tsx
                    SchedulerTaskList.tsx
                    TargetsEditor.tsx
                    useNumberDraft.ts
                    useSchedulerProfileForm.ts
                    conditions/
                        ConditionGroupEditor.tsx
                        ConditionModifierPanel.tsx
                        ConditionRow.tsx
                        ConditionValueInput.tsx
                    cron/
                        CronAdvancedMode.tsx
                        CronBuilder.tsx
                        CronDirectInput.tsx
                        CronEasyMode.tsx
                        CronFieldEditor.tsx
                    execution/
                        ExclusiveGroupPicker.tsx
                        TagSelector.tsx
                        useExecutionCandidates.ts
                    tasks/
                        TaskCommonMetaEditor.tsx
                        TaskDynamicForm.tsx
                        TaskFieldInputs.tsx
                        TaskItemEditor.tsx
                security/
                    AdminSessionsCard.tsx
                    MfaSetupCard.tsx
                    QrCode.tsx
                server/
                    CreateServerModBedrockFields.tsx
                    CreateServerModal.tsx
                    CreateServerVersionFields.tsx
                    DownloadUrlPreview.tsx
                    McVersionSelector.tsx
                    ModSearchModal.tsx
                    MotdEditorModal.tsx
                    MotdField.tsx
                    MotdPreview.tsx
                    ServerBackupQuickPanel.tsx
                    ServerCard.tsx
                    ServerCategoryAppSelector.tsx
                    ServerIcon.tsx
                    ServerMetricsPanel.tsx
                    ServerQuickLinks.tsx
                    ServerTagManager.tsx
                    useCreateServerVersions.ts
                    useServerTags.ts
                    useVersionBuildPair.ts
                server-scope/
                    ServerScopeEditor.tsx
                users/
                    CreateUserModal.tsx
                    PasswordChangeModal.tsx
                    UserEditModal.tsx
                    UserMfaPanel.tsx
                    UserPermissionPanel.tsx
                    UserRoleSelector.tsx
                    UserSettingsModal.tsx
                    UserTable.tsx
            contexts/
                AuthContext.tsx
                I18nContext.tsx
                SettingsContext.tsx
                i18nFallbacks.ts
            hooks/
                useAutoSave.ts
                useBackupHistory.ts
                useEditorState.ts
                useFileManager.ts
                useFileOperations.ts
                useFileSelection.ts
                useFileTree.ts
                useMonacoTheme.ts
                useServerPageTitle.ts
                useVisualViewport.ts
            lib/
                api.ts
                appInfo.generated.json
                appInfo.ts
                archiveUtils.ts
                authState.ts
                chartColors.ts
                createServerPayload.ts
                datetimeTz.ts
                designTokens.ts
                editorUtils.ts
                importUpload.ts
                logClassifier.ts
                logger.ts
                metricsAnomaly.ts
                metricsFormat.ts
                motd.ts
                notificationStore.ts
                permissions.ts
                reauth.ts
                schedulerUi.ts
                serverIcon.ts
                serverTypes.ts
                utils.ts
                scheduler/
                    cron.ts
                    datetimeLocal.ts
                    defaults.ts
                    describe.ts
                    discordTemplates.ts
                    index.ts
                    migrate.ts
                    taskDefinitions.ts
                    taskTypes.ts
                    types.ts
            types/
                index.ts
    scripts/
        check_app_info_sync.py
        check_design.py
        generate_code_tree.py
```

## 2. 各ファイルの機能要約

### `AGENTS.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `CONTRIBUTING.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `DESIGN.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `LICENSE`
設定、ビルド、またはドキュメントに関するファイルです。

### `README.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `file_list.txt`
設定、ビルド、またはドキュメントに関するファイルです。

### `fix_cloud.py`
このファイルは各種処理を担当しています。

### `fix_next_config.py`
このファイルは各種処理を担当しています。

### `pyproject.toml`
設定、ビルド、またはドキュメントに関するファイルです。

### `setup-termux.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `setup-ubuntu.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `setup-windows.ps1`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-termux-dev.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-termux-prod.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-termux.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-ubuntu-dev-concurrently.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-ubuntu-dev.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-ubuntu-prod.sh`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-windows-dev.bat`
設定、ビルド、またはドキュメントに関するファイルです。

### `start-windows-prod.bat`
設定、ビルド、またはドキュメントに関するファイルです。

### `summarize.py`
このファイルは各種処理を担当しています。 主に `get_dir_context` などの関数を提供しています。

### `backend/database.py`
このファイルは各種処理を担当しています。 主に `Base` 等のクラスと、 `init_db` などの関数を利用して機能を実現しています。

### `backend/main.py`
このファイルは各種処理を担当しています。 主に `lifespan` などの関数を提供しています。

### `backend/models.py`
このファイルはデータベースのデータモデル定義を担当しています。 SQLAlchemy データモデル定義。 主に `User` 等のクラスと、 `utcnow` などの関数を利用して機能を実現しています。

### `backend/requirements-dev.txt`
設定、ビルド、またはドキュメントに関するファイルです。

### `backend/requirements-termux.txt`
設定、ビルド、またはドキュメントに関するファイルです。

### `backend/requirements.txt`
設定、ビルド、またはドキュメントに関するファイルです。

### `backend/schemas.py`
このファイルは各種処理を担当しています。 Pydantic スキーマ定義。 主に `LoginRequest` 等のクラスと、 `status` などの関数を利用して機能を実現しています。

### `backend/core/__init__.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。

### `backend/core/config.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 Core configuration using pydantic-settings 主に `CopyrightConfig` 等のクラスと、 `parse_cors` などの関数を利用して機能を実現しています。

### `backend/core/crypto.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 小さな対称暗号ユーティリティ。 主に `encrypt_str` などの関数を提供しています。

### `backend/core/dependencies.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。

### `backend/core/i18n_helper.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 [TSK-BUG-C] i18n パラメタエスケープユーティリティ。

### `backend/core/ids.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 [今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。 主に `new_uuid7` などの関数を提供しています。

### `backend/core/logging.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 SectorTail バックエンド共通ロギング設定 (責務別ディレクトリ分割・自動zip圧縮アーカイブ対応)。 主に `SensitiveDataFilter` 等のクラスと、 `resolve_log_level` などの関数を利用して機能を実現しています。

### `backend/core/platform_utils.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 プラットフォーム検出ユーティリティ 主に `is_termux` などの関数を提供しています。

### `backend/core/rate_limiter.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 [F-021] slowapi Limiter の共有インスタンス。

### `backend/core/security.py`
このファイルはシステム基盤や共通ユーティリティを担当しています。 Security utilities: JWT, password hashing, RBAC. 主に `decode_access_token` などの関数を提供しています。

### `backend/routers/__init__.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 ルーターパッケージ。

### `backend/routers/admin_logs.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Admin log download router — トラブルシューティング用の管理者限定ログ取得 API。 主に `resolve_safe_log_path` などの関数を提供しています。

### `backend/routers/alerts.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [第4回追加: 監査 Phase2] アラートルール / インシデント / 通知能力 API。 主に `get_alert_capabilities` などの関数を提供しています。

### `backend/routers/audit.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Audit log router 主に `list_audit_actions` などの関数を提供しています。

### `backend/routers/auth.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Auth router 主に `login` などの関数を提供しています。

### `backend/routers/backup.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 バックアップ API ルーター。 主に `list_profiles` などの関数を提供しています。

### `backend/routers/console.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Console router — WebSocket コンソール / コマンド送信 / ログ取得。 主に `console_ws` などの関数を提供しています。

### `backend/routers/delegation.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Delegation router — 中間管理者への限定委任ルール管理。 主に `list_rules` などの関数を提供しています。

### `backend/routers/discord_bot.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化 主に `start_discord_bot` などの関数を提供しています。

### `backend/routers/discord_credentials.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Discord 資格情報セット API (第3回追加)。 主に `list_global_credentials` などの関数を提供しています。

### `backend/routers/files.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Files router - Web file manager 主に `list_files` などの関数を提供しています。

### `backend/routers/groups.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Groups router — グループ管理 CRUD + メンバー / ロール / 個別権限。 主に `list_groups` などの関数を提供しています。

### `backend/routers/i18n.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。 主に `canonicalize_code` などの関数を提供しています。

### `backend/routers/import_local.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。 主に `import_local` などの関数を提供しています。

### `backend/routers/import_sessions.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。 主に `create_import_session` などの関数を提供しています。

### `backend/routers/java.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Java management router 主に `installed_javas` などの関数を提供しています。

### `backend/routers/licenses.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 サードパーティライセンス配信 API (公開・読み取り専用)。 主に `get_summary` などの関数を提供しています。

### `backend/routers/metrics.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Metrics router 主に `validate_metrics_query` などの関数を提供しています。

### `backend/routers/metrics_admin.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。 主に `get_org_summary` などの関数を提供しています。

### `backend/routers/metrics_export.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8] メトリクス拡張 API。 主に `export_metrics` などの関数を提供しています。

### `backend/routers/metrics_views.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。 主に `list_views` などの関数を提供しています。

### `backend/routers/mods.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Modrinth & CurseForge mod/plugin downloader router 主に `modrinth_search` などの関数を提供しています。

### `backend/routers/notifications.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 主に `list_notifications` などの関数を提供しています。

### `backend/routers/players.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Players router - whitelist / ban / op / kick management 主に `online_players` などの関数を提供しています。

### `backend/routers/reports.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。 主に `get_report` などの関数を提供しています。

### `backend/routers/roles.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Roles router — ロール管理 CRUD + permission key 一覧。 主に `list_all_permissions` などの関数を提供しています。

### `backend/routers/scheduler.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 スケジューラ API ルーター。 主に `list_profiles` などの関数を提供しています。

### `backend/routers/security.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [今回追加] セキュリティ router — MFA / 再認証 / セッション管理。 主に `mfa_status` などの関数を提供しています。

### `backend/routers/server_mods.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 主に `list_server_mods` などの関数を提供しています。

### `backend/routers/server_mods_search.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 主に `get_modrinth_loaders` などの関数を提供しています。

### `backend/routers/server_mods_updates.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 主に `check_server_mods_updates` などの関数を提供しています。

### `backend/routers/server_scope.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Server scope router — サーバー単位アクセス制御の補助 API。 主に `get_my_server_scope` などの関数を提供しています。

### `backend/routers/server_tags.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 サーバー単位のユーザー定義タグ CRUD API。 主に `list_all_user_tags` などの関数を提供しています。

### `backend/routers/servers.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Servers router — 全面修正版 主に `_ServerShim` 等のクラスと、 `get_mc_versions` などの関数を利用して機能を実現しています。

### `backend/routers/settings.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新 主に `get_all_settings` などの関数を提供しています。

### `backend/routers/system.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 System router — フロントエンドからのクライアントエラーログ集約 API。 主に `ClientLogPayload` 等のクラスと、 `ingest_client_log` などの関数を利用して機能を実現しています。

### `backend/routers/tasks.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 タスク進捗 API 主に `list_tasks` などの関数を提供しています。

### `backend/routers/transfer.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 Server-to-Server file transfer router 主に `list_eligible_destination_servers` などの関数を提供しています。

### `backend/routers/users.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 主に `list_users` などの関数を提供しています。

### `backend/routers/users_me.py`
このファイルはAPIエンドポイントのルーティングとリクエスト処理を担当しています。 [今回拡張] Users router — 実運用向けユーザー管理基盤。 主に `update_my_language` などの関数を提供しています。

### `backend/services/__init__.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。

### `backend/services/alert_engine.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第4回追加: 監査 Phase2 / 改修1, 2, 3] アラート閾値評価の純粋関数群。 主に `compare` などの関数を提供しています。

### `backend/services/alert_events.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。 主に `emit_event` などの関数を提供しています。

### `backend/services/alert_notify.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。 主に `mask_url` などの関数を提供しています。

### `backend/services/alert_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第4回追加: 監査 Phase2 / 改修1-3, 5, 7, 8] アラート評価エンジン (常駐タスク)。 主に `is_valid_transition` などの関数を提供しています。

### `backend/services/app_settings_helper.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。 主に `invalidate_app_settings_cache` などの関数を提供しています。

### `backend/services/audit_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] 監査ログ記録サービス (一元化)。 主に `AuditAction` 等のクラスと、 `client_ip` などの関数を利用して機能を実現しています。

### `backend/services/backup_archiver.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップアーカイバ。 主に `preset_to_level` などの関数を提供しています。

### `backend/services/backup_destinations.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップ保存先に関するサービス関数。 主に `build_oauth_start` などの関数を提供しています。

### `backend/services/backup_existence.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップアーカイブの「保存先存在チェック」ヘルパー。 主に `ExistenceResult` 等のクラスと、 `check_source_existence` などの関数を利用して機能を実現しています。

### `backend/services/backup_history.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップ履歴・リストア候補生成サービス。 主に `list_backups` などの関数を提供しています。

### `backend/services/backup_restore.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップリストア処理。 主に `preview_backup` などの関数を提供しています。

### `backend/services/backup_runtime.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップ実行ランタイム。 主に `_SubReporter` 等のクラスと、 `parse_json_list` などの関数を利用して機能を実現しています。

### `backend/services/backup_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップサービスのファサード。 主に `delete_backup` などの関数を提供しています。

### `backend/services/backup_staging.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップ用ステージング (一時退避コピー) サービス。 主に `StagingManifestEntry` 等のクラスと、 `stage_items` などの関数を利用して機能を実現しています。

### `backend/services/backup_state.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックアップ状態管理。 主に `BackupCancelled` 等のクラスと、 `get_lock` などの関数を利用して機能を実現しています。

### `backend/services/delegation_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 委任管理サービス (中間管理者への限定委任)。 主に `DelegationLimits` 等のクラスと、 `is_admin_user` などの関数を利用して機能を実現しています。

### `backend/services/discord_credentials.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Discord 資格情報セット — サービス層 (第3回追加)。 主に `to_safe_dict` などの関数を提供しています。

### `backend/services/discord_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Discord Bot Service - FIXED & Enhanced 主に `DiscordService` 等のクラスと、 `__init__` などの関数を利用して機能を実現しています。

### `backend/services/download_ticket_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。 主に `create_ticket` などの関数を提供しています。

### `backend/services/export_limiter.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。 主に `ExportConcurrencyLimiter` 等のクラスと、 `__init__` などの関数を利用して機能を実現しています。

### `backend/services/file_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 File Service - directory listing, read, write, move, copy, delete, compress, extract 主に `safe_path` などの関数を提供しています。

### `backend/services/grant_expiry_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。 主に `process_expiring_grants` などの関数を提供しています。

### `backend/services/i18n_helper.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。 主に `translate` などの関数を提供しています。

### `backend/services/import_phase4_worker.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] Phase 4 ワーカー。 主に `_Phase4Failure` 等のクラスと、 `run_import_phase4` などの関数を利用して機能を実現しています。

### `backend/services/import_session_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。 主に `staging_dir_for` などの関数を提供しています。

### `backend/services/import_upload_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 03] アップロードエンジン。 主に `handle_archive_chunk` などの関数を提供しています。

### `backend/services/java_manager.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Java Version Auto-Manager 主に `get_required_java` などの関数を提供しています。

### `backend/services/launch_command.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 起動コマンド生成ロジック (表示用 / 実起動用の単一ソース) 主に `find_modded_argfile` などの関数を提供しています。

### `backend/services/metrics_aggregation.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。 主に `TooManyBucketsError` 等のクラスと、 `resolve_tz` などの関数を利用して機能を実現しています。

### `backend/services/metrics_analysis.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。 主に `percentile` などの関数を提供しています。

### `backend/services/metrics_anomaly.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第8回追加: 監査 F-30] 統計的異常検知エンジン (純粋関数・計算モジュール)。 主に `calculate_series_stats` などの関数を提供しています。

### `backend/services/metrics_baseline.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。 主に `resolve_baseline_window` などの関数を提供しています。

### `backend/services/metrics_downsample.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。 主に `rollup_server` などの関数を提供しています。

### `backend/services/metrics_export.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。 主に `ExportTracker` 等のクラスと、 `sanitize_filename_part` などの関数を利用して機能を実現しています。

### `backend/services/metrics_forecast.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。 主に `forecast_trend` などの関数を提供しています。

### `backend/services/metrics_heatmap.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第3回追加: 改修2] 曜日 × 時間帯ヒートマップ集計の純粋関数。 主に `compute_heatmap` などの関数を提供しています。

### `backend/services/metrics_pdf_renderer.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [F-35] ネイティブ PDF レポート生成エンジン。 主に `render_report_pdf` などの関数を提供しています。

### `backend/services/metrics_permissions.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。 主に `filter_metrics_readable` などの関数を提供しています。

### `backend/services/metrics_player_analysis.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第3回追加: 改修1] プレイヤー分析の純粋関数。 主に `compute_player_analysis` などの関数を提供しています。

### `backend/services/metrics_probe.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。 主に `ProbeResult` 等のクラスと、 `safe_error_message` などの関数を利用して機能を実現しています。

### `backend/services/metrics_report.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。 主に `report_window` などの関数を提供しています。

### `backend/services/metrics_retention.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。 主に `resolve_retention_cutoff` などの関数を提供しています。

### `backend/services/metrics_retention_policy.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。 主に `RetentionTarget` 等のクラスと、 `normalize_days` などの関数を利用して機能を実現しています。

### `backend/services/metrics_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Metrics Collector - periodically collects server metrics 主に `MetricsCollector` 等のクラスと、 `resolve_rcon_config` などの関数を利用して機能を実現しています。

### `backend/services/mfa_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] MFA (TOTP) / 再認証サービス。 主に `generate_totp_secret` などの関数を提供しています。

### `backend/services/minecraft.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Minecraft Process Management Service 主に `MinecraftProcess` 等のクラスと、 `__init__` などの関数を利用して機能を実現しています。

### `backend/services/minecraft_control.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Minecraft サーバー制御の共通ヘルパー 主に `ServerControlResult` 等のクラスと、 `ensure_minecraft_process` などの関数を利用して機能を実現しています。

### `backend/services/minecraft_save_control.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。 主に `freeze_world_writes` などの関数を提供しています。

### `backend/services/modpack_worker.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 主に `run_modpack_install` などの関数を提供しています。

### `backend/services/neoforge_version.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 NeoForge バージョン文字列ハンドリングの専用ヘルパー。 主に `is_new_scheme` などの関数を提供しています。

### `backend/services/notification_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 通知サービス。 主に `NotificationService` 等のクラスと、 `create` などの関数を利用して機能を実現しています。

### `backend/services/oauth_client_store.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。 主に `get_secret` などの関数を提供しています。

### `backend/services/path_safety.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [F-023] 共通パストラバーサル対策ユーティリティ。 主に `resolve_within` などの関数を提供しています。

### `backend/services/permission_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 ロール・権限管理サービス。 主に `is_server_scoped_permission` などの関数を提供しています。

### `backend/services/player_files_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 主に `resolve_uuid` などの関数を提供しています。

### `backend/services/player_presence.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。 主に `record_names` などの関数を提供しています。

### `backend/services/privacy_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。 主に `retention_policy_document` などの関数を提供しています。

### `backend/services/scheduler_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラサービス本体 (新エンジン版)。 主に `SchedulerService` 等のクラスと、 `__init__` などの関数を利用して機能を実現しています。

### `backend/services/security_notification_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回改修] セキュリティ関連イベントの監査記録サービス。 主に `record_security_event` などの関数を提供しています。

### `backend/services/server_download.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 主に `InvalidDownloadRequestError` 等のクラスと、 `get_server_category` などの関数を利用して機能を実現しています。

### `backend/services/server_import_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [インポート刷新 Part 06] 後方互換の再エクスポートモジュール。

### `backend/services/server_notification_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] サーバー関連通知サービス (通知センター表示)。 主に `notify_server_event` などの関数を提供しています。

### `backend/services/server_properties.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 server.properties 同期ヘルパー 主に `read_rcon_config_from_server` などの関数を提供しています。

### `backend/services/session_registry.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] セッションレジストリ (アクティブセッション管理)。 主に `utcnow` などの関数を提供しています。

### `backend/services/session_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] セッション失効管理サービス。 主に `utcnow` などの関数を提供しています。

### `backend/services/sevenzip.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 7z backend with a Termux-safe external-command implementation. 主に `SevenZipUnavailable` 等のクラスと、 `create` などの関数を利用して機能を実現しています。

### `backend/services/sftp_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 主に `SectorTailSFTPServer` 等のクラスと、 `sftp_status` などの関数を利用して機能を実現しています。

### `backend/services/storage_adapters.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 後方互換のための再エクスポート。

### `backend/services/storage_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 StorageService — 保存先設定の正規化、直列アップロード、UI 連携 API。 主に `StorageService` 等のクラスと、 `normalize_targets` などの関数を利用して機能を実現しています。

### `backend/services/task_manager.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 バックグラウンドタスク進捗管理サービス 主に `BgTask` 等のクラスと、 `resolve_detail_key` などの関数を利用して機能を実現しています。

### `backend/services/transfer_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 サーバー間転送エンジン (バックグラウンド実行用)。 主に `TransferItemResult` 等のクラスと、 `format_bytes` などの関数を利用して機能を実現しています。

### `backend/services/user_service.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加] ユーザー管理共通サービス。 主に `effective_rank` などの関数を提供しています。

### `backend/services/webhook_guard.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。 主に `resolve_host_ips` などの関数を提供しています。

### `backend/services/import_engine/__init__.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。

### `backend/services/import_engine/archives.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。 主に `ExtractLimits` 等のクラスと、 `default_limits` などの関数を利用して機能を実現しています。

### `backend/services/import_engine/flatten.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] ルート平坦化。 主に `maybe_flatten` などの関数を提供しています。

### `backend/services/import_engine/minecraft_detect.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。 主に `DetectResult` 等のクラスと、 `detect_server` などの関数を利用して機能を実現しています。

### `backend/services/import_engine/os_fixups.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。 主に `load_executable_allowlist` などの関数を提供しています。

### `backend/services/import_engine/safety.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 [今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。 主に `classify_member` などの関数を提供しています。

### `backend/services/scheduler_engine/__init__.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Sector-Tail スケジューラ拡張エンジン

### `backend/services/scheduler_engine/comparison.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 比較演算子の実装。 主に `to_number` などの関数を提供しています。

### `backend/services/scheduler_engine/condition_eval.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 条件評価エンジン本体。 主に `evaluate_conditions` などの関数を提供しています。

### `backend/services/scheduler_engine/cron_utils.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Cron 式の検証 / 解析 / 次回実行予定算出。 主に `validate_cron` などの関数を提供しています。

### `backend/services/scheduler_engine/definitions.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。 主に `is_obsolete_condition` などの関数を提供しています。

### `backend/services/scheduler_engine/describe.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジュール / 条件 / 実行制御 を自然言語化するロジック。 主に `describe_schedule` などの関数を提供しています。

### `backend/services/scheduler_engine/discord_templates.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Discord 送信テンプレート (第3回追加)。 主に `get_discord_template` などの関数を提供しています。

### `backend/services/scheduler_engine/legacy_resource_monitor.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 条件駆動プロファイルの発火ループ。 主に `monitor_legacy_resource_profiles` などの関数を提供しています。

### `backend/services/scheduler_engine/log_event_bridge.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして 主に `scan_logs_and_record` などの関数を提供しています。

### `backend/services/scheduler_engine/models.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ拡張のデータモデル。 主に `ScheduleSpec` 等のクラスと、 `to_dict` などの関数を利用して機能を実現しています。

### `backend/services/scheduler_engine/normalize.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。 主に `normalize_profile_config` などの関数を提供しています。

### `backend/services/scheduler_engine/runtime_resolver.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 評価エンジンに渡す runtime 情報を組み立てるヘルパー。 主に `build_runtime_state` などの関数を提供しています。

### `backend/services/scheduler_engine/server_status_bridge.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 SchedulerService から呼び出される、サーバープロセスの状態遷移検出と 主に `emit_server_status_change` などの関数を提供しています。

### `backend/services/scheduler_engine/state_tracker.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラの単発イベント / 継続状態を覚えるインメモリトラッカー。 主に `SchedulerStateTracker` 等のクラスと、 `__init__` などの関数を利用して機能を実現しています。

### `backend/services/scheduler_engine/task_definitions.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 — タスク分類 / タスク定義の中央データ。 主に `get_task_definition` などの関数を提供しています。

### `backend/services/scheduler_engine/task_executor.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラの「タスク」実行パイプライン (第2回拡張版)。 主に `run_profile_tasks` などの関数を提供しています。

### `backend/services/scheduler_engine/task_handler_discord.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 第3回 — Discord 送信タスクの実行ハンドラ。 主に `on_ready` などの関数を提供しています。

### `backend/services/scheduler_engine/task_handler_io.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。

### `backend/services/scheduler_engine/task_handler_schedule.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 第3回 — スケジュール制御タスクの実行ハンドラ。

### `backend/services/scheduler_engine/task_handler_wait.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 第2回 — 待機 (wait) タスクの実行ハンドラ。

### `backend/services/scheduler_engine/task_handlers.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 — タスク実行ハンドラのレジストリ。 主に `TaskExecContext` 等のクラスと、 `register` などの関数を利用して機能を実現しています。

### `backend/services/scheduler_engine/task_normalize.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。 主に `resolve_task_type` などの関数を提供しています。

### `backend/services/scheduler_engine/timezone_resolver.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。 主に `resolve_tz` などの関数を提供しています。

### `backend/services/scheduler_engine/tz_utils.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。 主に `get_app_timezone` などの関数を提供しています。

### `backend/services/storage/__init__.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 保存先アダプタレジストリ。 主に `resolve_adapter` などの関数を提供しています。

### `backend/services/storage/base.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 保存先アダプタの共通基底と共通データ構造。 主に `UploadResult` 等のクラスと、 `to_dict` などの関数を利用して機能を実現しています。

### `backend/services/storage/cloud.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 クラウド系の保存先アダプタ (S3 互換 / Google Drive / OneDrive / Dropbox)。 主に `S3StorageAdapter` 等のクラスと、 `test_connection` などの関数を利用して機能を実現しています。

### `backend/services/storage/local.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 Local Disk 保存先アダプタ。 主に `LocalStorageAdapter` 等のクラスと、 `validate_config` などの関数を利用して機能を実現しています。

### `backend/services/storage/remote.py`
このファイルはビジネスロジックや外部サービス連携を担当しています。 ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。 主に `FtpStorageAdapter` 等のクラスと、 `connect` などの関数を利用して機能を実現しています。

### `backend/tests/conftest.py`
このファイルは各種処理を担当しています。 [今回追加] バックエンドテスト共通設定。

### `backend/tests/test_alerts_phase2.py`
このファイルは各種処理を担当しています。 [第4回追加: 監査 Phase2 / 改修10] アラート基盤の回帰テスト。 主に `test_compare_boundaries` などの関数を提供しています。

### `backend/tests/test_app_info.py`
このファイルは各種処理を担当しています。 [SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。 主に `test_app_info_constants` などの関数を提供しています。

### `backend/tests/test_final_hardening.py`
このファイルは各種処理を担当しています。 [第6回追加: 指示6] 最終品質仕上げの回帰テスト。 主に `_StubUser` 等のクラスと、 `test_zero_days_means_keep_forever` などの関数を利用して機能を実現しています。

### `backend/tests/test_import_commit_gc.py`
このファイルは各種処理を担当しています。 [今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。 主に `svc_ctx` などの関数を提供しています。

### `backend/tests/test_import_foundation.py`
このファイルは各種処理を担当しています。 [今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。 主に `test_new_uuid7_format_and_version` などの関数を提供しています。

### `backend/tests/test_import_legacy_removed.py`
このファイルは各種処理を担当しています。 [インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。 主に `client` などの関数を提供しています。

### `backend/tests/test_import_local.py`
このファイルは各種処理を担当しています。 [今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。 主に `app_ctx` などの関数を提供しています。

### `backend/tests/test_import_phase4.py`
このファイルは各種処理を担当しています。 [今回追加: インポート刷新 Part 04] Phase 4 コア + ローカル登録のテスト。 主に `app_ctx` などの関数を提供しています。

### `backend/tests/test_import_sessions_api.py`
このファイルは各種処理を担当しています。 [今回追加: インポート刷新 Part 02] セッション管理 API テスト。 主に `app_ctx` などの関数を提供しています。

### `backend/tests/test_import_upload.py`
このファイルは各種処理を担当しています。 [今回追加: インポート刷新 Part 03] アップロードエンジンのテスト。 主に `app_ctx` などの関数を提供しています。

### `backend/tests/test_licenses_api.py`
このファイルは各種処理を担当しています。 [TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。 主に `test_summary_shape_and_etag` などの関数を提供しています。

### `backend/tests/test_logging.py`
このファイルは各種処理を担当しています。 SectorTail ロギング基盤・責務別ディレクトリ分割・自動zip圧縮・エラー集約・管理者取得APIの自動テスト。 主に `_FakeStdout` 等のクラスと、 `test_five_log_levels_normalization` などの関数を利用して機能を実現しています。

### `backend/tests/test_metrics_anomaly.py`
このファイルは各種処理を担当しています。 [第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。 主に `TestMetricsAnomaly` 等のクラスと、 `test_series_stats_insufficient_samples` などの関数を利用して機能を実現しています。

### `backend/tests/test_metrics_dashboard.py`
このファイルは各種処理を担当しています。 [今回追加: 監査 Phase1 / ダッシュボード改修13] ダッシュボード機能の回帰テスト。 主に `_FakeProc` 等のクラスと、 `test_aggregate_basic_stats` などの関数を利用して機能を実現しています。

### `backend/tests/test_metrics_foundation.py`
このファイルは各種処理を担当しています。 主に `_FakeProc` 等のクラスと、 `test_paper_tps_parsed_from_log` などの関数を利用して機能を実現しています。

### `backend/tests/test_metrics_phase3.py`
このファイルは各種処理を担当しています。 [第3回追加: 改修1,2,3,4,12] プレイヤー分析・ヒートマップ・比較・期間検証のテスト。 主に `test_player_analysis_basic` などの関数を提供しています。

### `backend/tests/test_metrics_phase5.py`
このファイルは各種処理を担当しています。 [第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。 主に `_MockPytest` 等のクラスと、 `test_aggregate_excludes_missing` などの関数を利用して機能を実現しています。

### `backend/tests/test_metrics_phase7.py`
このファイルは各種処理を担当しています。 [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。 主に `_FakeRconServer` 等のクラスと、 `test_rcon_packet_layout` などの関数を利用して機能を実現しています。

### `backend/tests/test_no_redirect_slashes.py`
このファイルは各種処理を担当しています。 [F-101/F-103/F-204] トレーリングスラッシュ 307 根絶・401 i18n 化・CSV ヘッダー i18n のテスト。 主に `test_no_trailing_slash_redirect` などの関数を提供しています。

### `backend/tests/test_player_privacy_and_org_summary.py`
このファイルは各種処理を担当しています。 [今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および 主に `TestPlayerPrivacyAndHashing` 等のクラスと、 `test_salted_hash_irreversibility` などの関数を利用して機能を実現しています。

### `backend/tests/test_server_control_types.py`
このファイルは各種処理を担当しています。 Minecraft サーバー各種別 (Velocity, BungeeCord, Purpur, Folia, Youer 等) の制御テスト。 主に `test_stop_command_selection` などの関数を提供しています。

### `backend/tests/test_server_download.py`
このファイルは各種処理を担当しています。 SectorTail サーバー種別 (Category)・11種サーバーアプリ・バージョン取得・統一ダウンロードURLプレビューの単体テスト。 主に `auth_override` などの関数を提供しています。

### `backend/tests/test_server_import_api.py`
このファイルは各種処理を担当しています。 [インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。 主に `test_i18n_param_escapes_query_breakers` などの関数を提供しています。

### `backend/tests/test_server_java_version.py`
このファイルは各種処理を担当しています。 サーバー単位の Java バージョン選択・起動解決・上書き防止・Java管理連携のテスト。 主に `test_resolve_java_for_server_default` などの関数を提供しています。

### `backend/tests/test_server_mods.py`
このファイルは各種処理を担当しています。 主に `test_server_mods_lifecycle` などの関数を提供しています。

### `backend/tests/test_server_mods_modpack.py`
このファイルは各種処理を担当しています。 主に `test_server_mods_modpack_endpoint` などの関数を提供しています。

### `backend/tests/test_server_mods_search.py`
このファイルは各種処理を担当しています。 主に `test_server_mods_search_modrinth` などの関数を提供しています。

### `backend/tests/test_server_mods_updates.py`
このファイルは各種処理を担当しています。 主に `test_server_mods_updates_bulk_action` などの関数を提供しています。

### `backend/tests/test_server_tags_routing.py`
このファイルは各種処理を担当しています。 /api/servers/tags のルーティング先勝ちマッチ回避テスト。 主に `test_servers_tags_endpoint_not_captured_by_server_id` などの関数を提供しています。

### `data/app-info.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/config/executable_allowlist.default.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/lang/en_US.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/lang/ja_JP.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/license/node-licenses.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/license/python-licenses.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `data/license/validation-report.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `deploy/sector-tail-backend.service`
設定、ビルド、またはドキュメントに関するファイルです。

### `deploy/sector-tail-frontend.service`
設定、ビルド、またはドキュメントに関するファイルです。

### `docs/CODE_TREE_ja.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `docs/design-tokens.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `docs/licensing.en.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `docs/licensing.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `docs/logging.md`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/eslint.config.mjs`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/next-env.d.ts`
このファイルは各種処理を担当しています。

### `frontend/next.config.js`
このファイルは各種処理を担当しています。 主に `origins` などの関数やUIコンポーネントを提供しています。

### `frontend/package-lock.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/package.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/postcss.config.js`
このファイルは各種処理を担当しています。

### `frontend/tsconfig.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/scripts/generate-licenses.js`
このファイルは各種処理を担当しています。 主に `name` 等のクラスと、 `aliasForLicenseToken` などの関数/コンポーネントを用いて実装されています。

### `frontend/scripts/license-i18n.js`
このファイルは各種処理を担当しています。 主に `loadDict` などの関数やUIコンポーネントを提供しています。

### `frontend/scripts/run-next.js`
このファイルは各種処理を担当しています。 主に `errLine` などの関数やUIコンポーネントを提供しています。

### `frontend/scripts/sync-app-info.js`
このファイルは各種処理を担当しています。 主に `syncAppInfo` などの関数やUIコンポーネントを提供しています。

### `frontend/scripts/validate-licenses.js`
このファイルは各種処理を担当しています。 主に `validateEntry` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/globals.css`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/src/app/layout.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `PageSkeleton` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `handleMfaSubmit` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/sw.ts`
このファイルは各種処理を担当しています。

### `frontend/src/app/admin/audit/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `values` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/delegation/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `serverNameMap` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/groups/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `FieldLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/java/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `response` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/roles/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `names` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/scheduler/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `runNowProfile` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/security/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `revoke` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/settings/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `clients` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/admin/users/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `load` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/alerts/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `AlertsPage` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/alerts/incidents/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `AlertIncidentsPage` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/alerts/incidents/[id]/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `fmt` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/analytics/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `fmtHour` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/dashboard/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `timer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/files/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `FileManager` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/mods/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `openVersions` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/notifications/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `handleExport` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/oauth/callback/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `retryTimer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `ghostCount` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `parseJvmMemoryToMb` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/backup/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `normalizePreset` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/console/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `enterHttpFallback` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/edit/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `detail` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/files/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `FileManager` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/mods/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `relevant` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/players/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `act` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/scheduler/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `runNowProfile` などの関数やUIコンポーネントを提供しています。

### `frontend/src/app/servers/[id]/settings/page.tsx`
このファイルは画面レイアウトとページルーティングを担当しています。 主に `timer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/BackButton.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `BackButton` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/ClientErrorLogger.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleWindowError` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/DynamicManifest.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `onTheme` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/I18nLoadingSplash.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `I18nLoadingSplash` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/LanguageSelector.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `currentLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/LoadingSpinner.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `PuffySpinner` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/NotificationCenter.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `statusBadgeLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/PermissionGate.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `PermissionGate` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/PwaHeaderColor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `onMq` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/ReauthModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `submit` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/SwCleanup.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `keys` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/TaskOverlay.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `isUrl` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/ThemeToggle.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `toggleTheme` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/TimezonePicker.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `cancelled` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/Tooltip.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `onDoc` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/about/AboutAppModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `renderRow` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/alerts/AlertRuleModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `set` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/auth/MfaStepForm.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `MfaStepForm` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupHistoryList.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `backupCardKey` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupPathTree.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `hasDescendant` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupProfileModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `normalizePreset` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupRunProfileModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `normalizePreset` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupStorageTargetsEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `accept` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/BackupTaskEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `lines` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/RestoreModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `formatBytes` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/destination/AuthStateBadge.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `AuthStateBadge` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/destination/DestinationBrowserModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `stripMaskedSecrets` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/backup/destination/DestinationForms.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `SmbForm` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/console/ConsoleFilter.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ref` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/console/ConsoleInput.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleKeyDown` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/console/ConsoleViewer.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ConsoleViewer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/discord/DiscordCredentialEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `DiscordCredentialEditor` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/discord/DiscordCredentialInheritModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `src` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/discord/DiscordCredentialsPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleInheritSubmit` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/BackupConfirmModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `BackupConfirmModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EditorContainer.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleError` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EditorSidebar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EditorSidebar` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EditorStatusBar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EditorStatusBar` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EditorTabs.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EditorTabs` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EditorToolbar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EditorToolbar` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/EncodingConfirmModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EncodingConfirmModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/MonacoDiffWrapper.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleBeforeMount` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/MonacoEditorWrapper.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleEditorDidMount` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/editor/UnsavedConfirmModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `UnsavedConfirmModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileActionBar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ActionButton` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileBreadcrumbs.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FileBreadcrumbs` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileContextMenu.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleReflow` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileEditorModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleKeyDown` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileList.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FileList` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileManager.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleItemClick` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileRow.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleTouchEnd` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/FileToolbar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FileToolbar` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/RenameModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleEsc` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/files/TransferModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleStart` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/icons/JavaCupIcon.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `JavaCupIcon` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/import/ImportModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleLocalSubmit` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/import/LocalServerDirectoryPicker.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `res` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/import/useImportSession.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `flushPatch` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/layout/AppLayout.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `AppLayout` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/layout/Header.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `Header` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/layout/Sidebar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `visibleNavItems` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/AdvancedChart.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `bandsMap` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/AutoRefreshControl.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `timer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/BaselinePanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `BaselinePanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/ChangeEventForm.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `TYPES` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/ComparePanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `toggle` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/CustomRangeForm.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `CustomRangeForm` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/ExportPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `run` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/ForecastCard.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ForecastCard` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/JvmWorldPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `noteBox` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/KpiCards.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `stat` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/MetricsChart.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `hasData` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/MetricsHeatmap.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `hours` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/MetricsSummaryTable.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `cell` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/MissingDataDetailModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `missingTimes` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/PlayerAnalyticsCard.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `item` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `PlayerUniqueRepeatPanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/PrivacyConsentModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `PrivacyConsentModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/ReportButton.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `downloadPdf` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/metrics/SavedViewsBar.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `SavedViewsBar` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/roles/RoleEditModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `toggle` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/ExecutionControlEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FieldLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/NumberDraftInput.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `NumberDraftInput` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/SchedulerPreviewPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `SchedulerPreviewPanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/SchedulerProfileModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `SchedulerProfileModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/SchedulerScheduleTab.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FieldLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/SchedulerTaskList.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `replace` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/TargetsEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `TargetsEditor` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/useNumberDraft.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `parseNumber` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/useSchedulerProfileForm.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `presetOptions` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/conditions/ConditionGroupEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `addLeaf` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/conditions/ConditionModifierPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ConditionModifierPanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/conditions/ConditionRow.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `k` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/conditions/ConditionValueInput.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ConditionValueInput` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/cron/CronAdvancedMode.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `set` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/cron/CronBuilder.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `run` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/cron/CronDirectInput.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `CronDirectInput` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/cron/CronEasyMode.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `applyMonthly` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/cron/CronFieldEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `cur` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/execution/ExclusiveGroupPicker.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `merged` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/execution/TagSelector.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `selected` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/execution/useExecutionCandidates.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `extractGroups` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/tasks/TaskCommonMetaEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `TaskCommonMetaEditor` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/tasks/TaskDynamicForm.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `TaskDynamicForm` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/tasks/TaskFieldInputs.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `EnumInput` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/scheduler/tasks/TaskItemEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `TaskItemEditor` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/security/AdminSessionsCard.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `revoke` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/security/MfaSetupCard.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `startSetup` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/security/QrCode.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `cancelled` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/CreateServerModBedrockFields.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `CreateServerModBedrockFields` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/CreateServerModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `defaultVer` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/CreateServerVersionFields.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `CreateServerVersionFields` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/DownloadUrlPreview.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `DownloadUrlPreview` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/McVersionSelector.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `displayOptions` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ModSearchModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ModSearchModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/MotdEditorModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `lineCount` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/MotdField.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `MotdField` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/MotdPreview.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `MotdPreview` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerBackupQuickPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ServerBackupQuickPanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerCard.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `start` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerCategoryAppSelector.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ServerCategoryAppSelector` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerIcon.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ServerIcon` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerMetricsPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `ServerMetricsPanel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerQuickLinks.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `href` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/ServerTagManager.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `handleAdd` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/useCreateServerVersions.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `initMc` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/useServerTags.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `useServerTags` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server/useVersionBuildPair.ts`
このファイルはUIコンポーネントの描画を担当しています。 主に `useVersionBuildPair` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/server-scope/ServerScopeEditor.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `toggle` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/CreateUserModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `toggleRole` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/PasswordChangeModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `PasswordChangeModal` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserEditModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `grantsSaveRef` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserMfaPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `forceReset` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserPermissionPanel.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `FieldLabel` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserRoleSelector.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `UserRoleSelector` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserSettingsModal.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `renderPw` などの関数やUIコンポーネントを提供しています。

### `frontend/src/components/users/UserTable.tsx`
このファイルはUIコンポーネントの描画を担当しています。 主に `isSuper` などの関数やUIコンポーネントを提供しています。

### `frontend/src/contexts/AuthContext.tsx`
このファイルは各種処理を担当しています。 主に `useAuth` などの関数やUIコンポーネントを提供しています。

### `frontend/src/contexts/I18nContext.tsx`
このファイルは各種処理を担当しています。 主に `getFallback` などの関数やUIコンポーネントを提供しています。

### `frontend/src/contexts/SettingsContext.tsx`
このファイルは各種処理を担当しています。 主に `useAppSettings` などの関数やUIコンポーネントを提供しています。

### `frontend/src/contexts/i18nFallbacks.ts`
このファイルは各種処理を担当しています。

### `frontend/src/hooks/useAutoSave.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `timerRef` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useBackupHistory.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `onCompleted` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useEditorState.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `updateContent` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useFileManager.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `loadDir` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useFileOperations.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `handleExtract` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useFileSelection.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `useFileSelection` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useFileTree.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `findNode` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useMonacoTheme.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `isMonacoCancelation` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useServerPageTitle.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `title` などの関数やUIコンポーネントを提供しています。

### `frontend/src/hooks/useVisualViewport.ts`
このファイルは状態管理とAPIアクセスのカスタムフックを担当しています。 主に `useVisualViewport` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/api.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `playerApi` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/appInfo.generated.json`
設定、ビルド、またはドキュメントに関するファイルです。

### `frontend/src/lib/appInfo.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `matchedKey` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/archiveUtils.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `isExtractableArchive` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/authState.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `nextActionHint` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/chartColors.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。

### `frontend/src/lib/createServerPayload.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `buildCreateServerPayload` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/datetimeTz.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `get` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/designTokens.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。

### `frontend/src/lib/editorUtils.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `detectLineEnding` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/importUpload.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `UploadSourceChangedError` 等のクラスと、 `readBatch` などの関数/コンポーネントを用いて実装されています。

### `frontend/src/lib/logClassifier.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `CommonLogClassifier` 等のクラスと、 `getClassifier` などの関数/コンポーネントを用いて実装されています。

### `frontend/src/lib/logger.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `extractMessageAndStack` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/metricsAnomaly.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `extractAnomalyEvents` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/metricsFormat.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `formatKbps` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/motd.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `lines` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/notificationStore.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `pollOnce` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/permissions.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `isServerScopedPermission` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/reauth.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `onCancelled` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/schedulerUi.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `schedulerTaskTypeOptions` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/serverIcon.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `getDefaultServerIcon` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/serverTypes.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `getCategoryByServerType` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/utils.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `formatBytes` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/cron.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `parseCronToFields` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/datetimeLocal.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `getTimezoneOffsetMinutes` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/defaults.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `defaultCronField` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/describe.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `describeExecution` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/discordTemplates.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `tryFill` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/index.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。

### `frontend/src/lib/scheduler/migrate.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `migrateTriggerConfig` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/taskDefinitions.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。 主に `normalizeEmbedFields` などの関数やUIコンポーネントを提供しています。

### `frontend/src/lib/scheduler/taskTypes.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。

### `frontend/src/lib/scheduler/types.ts`
このファイルは共通ライブラリとヘルパー関数を担当しています。

### `frontend/src/types/index.ts`
このファイルは型定義を担当しています。

### `scripts/check_app_info_sync.py`
このファイルは各種処理を担当しています。 check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター 主に `main` などの関数を提供しています。

### `scripts/check_design.py`
このファイルは各種処理を担当しています。 check_design.py — Sector-Tail デザイン一貫性リンター 主に `is_allowed_line` などの関数を提供しています。

### `scripts/generate_code_tree.py`
このファイルは各種処理を担当しています。 主に `analyze_python_file` などの関数を提供しています。
