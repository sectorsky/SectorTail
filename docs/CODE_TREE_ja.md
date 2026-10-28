# SectorTail コードツリーおよび仕様書

## 1. ディレクトリツリー

```text
./
    AGENTS.md
    CONTRIBUTING.md
    DESIGN.md
    LICENSE
    README.md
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

## 2. 各ファイルの詳細

### `AGENTS.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `CONTRIBUTING.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `DESIGN.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `LICENSE`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `README.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `fix_cloud.py`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `fix_next_config.py`
**詳細:** 依存モジュール: re

### `pyproject.toml`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `setup-termux.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `setup-ubuntu.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `setup-windows.ps1`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-termux-dev.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-termux-prod.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-termux.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-ubuntu-dev-concurrently.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-ubuntu-dev.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-ubuntu-prod.sh`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-windows-dev.bat`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `start-windows-prod.bat`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `backend/database.py`
**詳細:** 定義されている主なクラス: Base 主要な関数: init_db, create_default_admin, create_default_roles_and_permissions, get_db, migrate_metrics_retention_days 依存モジュール: os, sqlalchemy.ext.asyncio, sqlalchemy, services, core.security, sqlalchemy.orm, models, logging, core.config

### `backend/main.py`
**詳細:** 主要な関数: lifespan, health_check, global_exception_handler 依存モジュール: fastapi, routers.system, services.discord_service, services, contextlib, routers, fastapi.middleware.cors, routers.mods, routers.server_scope, services.metrics_service, services.metrics_downsample, warnings, fastapi.responses, core.security, services.alert_service, uvicorn.middleware.proxy_headers, models, core.config, routers.server_mods, routers.admin_logs, uvicorn, slowapi, routers.i18n, routers.licenses, core.logging, routers.server_tags, sqlalchemy, services.grant_expiry_service, asyncio, routers.server_mods_search, routers.settings, routers.tasks, services.scheduler_service, core.rate_limiter, database, routers.server_mods_updates, services.metrics_retention, services.sftp_service, routers.users_me, logging, slowapi.errors

### `backend/models.py`
**詳細:** モジュールのドキュメント: SQLAlchemy データモデル定義。 定義されている主なクラス: User, Role, Permission, RolePermission, UserRole, MinecraftServer, ServerTag, DiscordCredentialSet, BackupProfile, Backup, SchedulerProfile, Notification, ScheduledTask, ServerMetric, AuditLog, RoleServerScope, UserPermissionGrant, AppSetting, Usergroup, GroupMember, GroupRole, GroupPermissionGrant, DelegationRule, OAuthClientSecret, UserSession, AlertRule, AlertIncident, AlertIncidentEntry, ServerMetricEvent, MetricRollup, SavedView, PlayerSessionHash, ImportSession, ImportTask 主要な関数: utcnow 依存モジュール: datetime, uuid, sqlalchemy, sqlalchemy.orm, core.ids, database

### `backend/requirements-dev.txt`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `backend/requirements-termux.txt`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `backend/requirements.txt`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `backend/schemas.py`
**詳細:** モジュールのドキュメント: Pydantic スキーマ定義。 定義されている主なクラス: LoginRequest, TokenResponse, UserCreate, UserUpdate, RoleBrief, UserOut, PasswordChangeSelf, PasswordChangeAdmin, RoleServerScopeSet, RoleServerScopeOut, RoleCreate, RoleUpdate, RoleOut, PermissionOut, UserRoleAssign, ServerCreate, ServerUpdate, ServerOut, LaunchPreviewRequest, LaunchPreviewOut, DownloadPreviewRequest, DownloadPreviewOut, ServerTypeMetadataOut, ServerTypesCatalogOut, ServerTagCreate, ServerTagUpdate, ServerTagOut, ConsoleCommand, BackupCreate, BackupOut, BackupProfileCreate, BackupProfileOut, SchedulerProfileCreate, SchedulerProfileOut, SchedulerCronPreviewRequest, SchedulerProfilePreviewRequest, SchedulerExternalEvent, NotificationOut, TaskCreate, TaskOut, MetricOut, MetricsResponseOut, MetricAggregateOut, DataQualityOut, UptimeSummaryOut, MetricsSummaryOut, MetricCapability, MetricsCapabilitiesOut, ServerSummaryItemOut, DailyUUTrendItem, PlayerAnalysisOut, PlayerDetailSettingsIn, PlayerDetailSettingsOut, OrgSummaryItemOut, OrgSummaryOut, HeatmapCellOut, HeatmapOut, CompareSeriesOut, MetricsCompareOut, AuditLogOut, FileTransferRequest, TransferConflictCheckRequest, DiscordCredentialSetCreate, DiscordCredentialSetUpdate, DiscordCredentialSetInherit, DiscordCredentialSetOut, UserPermissionGrantSet, GroupCreate, GroupUpdate, GroupMemberBrief, GroupRoleBrief, GroupOut, GroupMembersSet, GroupRolesSet, GroupPermissionGrantSet, DelegationRuleCreate, DelegationRuleUpdate, DelegationRuleOut, UserPermissionGrantOut, MfaVerifyRequest, MfaBootstrapRequest, MfaConfirmRequest, MfaDismissRequest, MfaDisableRequest, MfaStatusOut, MfaSetupDismissedRequest, ReauthRequest, ReauthResponse, SessionOut, AdminSessionOut, MfaPolicySetRequest, MfaUserStateOut, AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertIncidentOut, AlertIncidentsResponse, AlertIncidentUpdateRequest, AlertIncidentEntryOut, AlertIncidentDetailOut, AlertCapabilitiesOut, AlertActionExecuteRequest, MetricEventOut, MetricsEventsResponse, MetricBucketMetricOut, MetricBucketOut, AggregateResponseOut, BaselineWindowOut, BaselineCompareOut, ForecastPredictionOut, ForecastOut, MetricChangeEventCreate, SavedViewCreate, SavedViewUpdate, SavedViewOut, AnomalyBandPointOut, AnomalyEventOut, AnomalyDetectionResponseOut, ImportErrorDetail, ImportSessionCreate, ImportSessionPatch, ImportSessionCommit, ImportLocalCreate, ImportLocalDirectoryItem, ImportLocalDirectoriesOut, ImportSessionOut 主要な関数: status 依存モジュール: datetime, typing, pydantic

### `backend/core/__init__.py`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `backend/core/config.py`
**詳細:** モジュールのドキュメント: Core configuration using pydantic-settings 定義されている主なクラス: CopyrightConfig, LocalizedText, LicenseSummary, LicenseConfig, AppInfoConfig, Settings 主要な関数: parse_cors, parse_database_url, parse_log_level, parse_log_dir, clamp_non_negative_log_ints, is_default_secret 依存モジュール: warnings, pathlib, json, pydantic, typing, pydantic_settings

### `backend/core/crypto.py`
**詳細:** モジュールのドキュメント: 小さな対称暗号ユーティリティ。 主要な関数: encrypt_str, decrypt_str, encrypt_dict, decrypt_dict 依存モジュール: hashlib, base64, json, typing, cryptography.fernet, __future__, logging, core.config

### `backend/core/dependencies.py`
**詳細:** 依存モジュール: fastapi, sqlalchemy.ext.asyncio, core.security, typing, models, database

### `backend/core/i18n_helper.py`
**詳細:** モジュールのドキュメント: [TSK-BUG-C] i18n パラメタエスケープユーティリティ。 依存モジュール: __future__, urllib.parse

### `backend/core/ids.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。 主要な関数: new_uuid7 依存モジュール: uuid, os, time

### `backend/core/logging.py`
**詳細:** モジュールのドキュメント: SectorTail バックエンド共通ロギング設定 (責務別ディレクトリ分割・自動zip圧縮アーカイブ対応)。 定義されている主なクラス: SensitiveDataFilter, CategoryFilter, MaskingFormatter, SafeRotatingFileHandler, DailyCategoryFileHandler, SectorTailLogger 主要な関数: resolve_log_level, classify_logger_category, ensure_log_directories, get_category_log_path, get_instance_log_path, mask_sensitive_text, archive_and_cleanup_logs, get_logger, log_fatal, fatal, unify_uvicorn_loggers, setup_logging, filter, __init__, filter, format, __init__, shouldRollover, doRollover, emit, __init__, emit 依存モジュール: , os, sys, pathlib, datetime, logging.handlers, re, time, zipfile, shutil, typing, __future__, logging, core

### `backend/core/platform_utils.py`
**詳細:** モジュールのドキュメント: プラットフォーム検出ユーティリティ 主要な関数: is_termux, is_windows, is_linux, psutil_disk_root, clamp_cpu_percent, cpu_percent_safe, process_cpu_percent_safe, termux_cpu_percent, termux_memory_info, termux_disk_usage 依存モジュール: os, psutil, time, __future__, platform

### `backend/core/rate_limiter.py`
**詳細:** モジュールのドキュメント: [F-021] slowapi Limiter の共有インスタンス。 依存モジュール: slowapi.util, slowapi

### `backend/core/security.py`
**詳細:** モジュールのドキュメント: Security utilities: JWT, password hashing, RBAC. 主要な関数: decode_access_token, hash_password, verify_password, create_access_token, authenticate_token, get_current_user, require_admin, require_permission, require_reauth, require_server_permission 依存モジュール: fastapi, joserfc.jwk, joserfc.errors, datetime, uuid, argon2.exceptions, services.mfa_service, services, sqlalchemy, database, typing, joserfc, joserfc.jwt, fastapi.security, models, argon2, core.config

### `backend/routers/__init__.py`
**詳細:** モジュールのドキュメント: ルーターパッケージ。

### `backend/routers/admin_logs.py`
**詳細:** モジュールのドキュメント: Admin log download router — トラブルシューティング用の管理者限定ログ取得 API。 主要な関数: resolve_safe_log_path, list_admin_logs, download_admin_logs 依存モジュール: fastapi, pathlib, datetime, core.logging, re, tempfile, core.rate_limiter, core.dependencies, zipfile, fastapi.responses, asyncio, shutil, typing, __future__, logging, core

### `backend/routers/alerts.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2] アラートルール / インシデント / 通知能力 API。 主要な関数: get_alert_capabilities, list_rules, create_rule, update_rule, delete_rule, toggle_rule, list_incidents, get_incident, update_incident, execute_incident_action 依存モジュール: fastapi, datetime, json, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, services.audit_service, schemas, __future__, models

### `backend/routers/audit.py`
**詳細:** モジュールのドキュメント: Audit log router 主要な関数: list_audit_actions, list_audit_logs 依存モジュール: fastapi, core.dependencies, sqlalchemy, core.security, typing, models

### `backend/routers/auth.py`
**詳細:** モジュールのドキュメント: Auth router 主要な関数: login, mfa_bootstrap, mfa_skip, mfa_dismiss, mfa_verify, me, logout 依存モジュール: fastapi, datetime, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, schemas, core.rate_limiter, models, fastapi.security

### `backend/routers/backup.py`
**詳細:** モジュールのドキュメント: バックアップ API ルーター。 主要な関数: list_profiles, create_profile, update_profile, delete_profile, list_backups, check_backup_source, run_profile_backup, cancel_backup_job, get_server_status, preview_backup, restore_backup, delete_backup_endpoint, upload_backup, download_backup, list_destination_types, adhoc_test_connection, adhoc_browse, oauth_start, oauth_callback, oauth_refresh, list_destinations, reorder_destinations, test_destination, browse_destination, select_destination_root, upload_to_destination 依存モジュール: fastapi, os, services, services.backup_destinations, services.notification_service, shutil, typing, __future__, fastapi.responses, time, core.security, services.backup_archiver, models, core.config, json, tempfile, re, sqlalchemy.ext.asyncio, sqlalchemy, services.backup_state, schemas, database, services.storage_service, datetime, core.dependencies, logging

### `backend/routers/console.py`
**詳細:** モジュールのドキュメント: Console router — WebSocket コンソール / コマンド送信 / ログ取得。 主要な関数: console_ws, send_command, get_logs, clear_logs, send_logs 依存モジュール: fastapi, joserfc.errors, pathlib, json, services, sqlalchemy, services.minecraft, core.security, asyncio, typing, schemas, models, logging, database, collections

### `backend/routers/delegation.py`
**詳細:** モジュールのドキュメント: Delegation router — 中間管理者への限定委任ルール管理。 主要な関数: list_rules, create_rule, update_rule, delete_rule, get_my_delegation 依存モジュール: fastapi, json, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, schemas, models

### `backend/routers/discord_bot.py`
**詳細:** モジュールのドキュメント: Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化 主要な関数: start_discord_bot, stop_discord_bot, send_notification, test_webhook, discord_status 依存モジュール: fastapi, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, models

### `backend/routers/discord_credentials.py`
**詳細:** モジュールのドキュメント: Discord 資格情報セット API (第3回追加)。 主要な関数: list_global_credentials, create_global_credential, update_global_credential, delete_global_credential, inherit_global_credential, list_server_credentials, create_server_credential, update_server_credential, delete_server_credential, inherit_server_credential, list_for_task 依存モジュール: fastapi, core.dependencies, services, sqlalchemy.ext.asyncio, typing, schemas, __future__, models, logging

### `backend/routers/files.py`
**詳細:** モジュールのドキュメント: Files router - Web file manager 主要な関数: list_files, read_file, write_file, delete_file, move_file, copy_file, make_dir, upload_file, create_download_ticket, download_file, rename_file, compress_files, extract_file, batch_delete, batch_move, batch_copy, batch_download 依存モジュール: fastapi, os, core.dependencies, fastapi.responses, services, core.security, sqlalchemy, services.notification_service, typing, sqlalchemy.ext.asyncio, core.rate_limiter, models, core.config

### `backend/routers/groups.py`
**詳細:** モジュールのドキュメント: Groups router — グループ管理 CRUD + メンバー / ロール / 個別権限。 主要な関数: list_groups, get_group, create_group, update_group, delete_group, set_group_members, set_group_roles, list_group_permission_grants, upsert_group_permission_grant, delete_group_permission_grant, upsert_group_grant 依存モジュール: fastapi, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, sqlalchemy.orm, schemas, models

### `backend/routers/i18n.py`
**詳細:** モジュールのドキュメント: 言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。 主要な関数: canonicalize_code, list_languages, get_language, download_language, upload_language, delete_language 依存モジュール: fastapi, os, pathlib, json, re, tempfile, fastapi.responses, services, core.security, typing, __future__, logging

### `backend/routers/import_local.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。 主要な関数: import_local, list_local_directories 依存モジュール: fastapi, os, pathlib, models, json, services.import_engine.minecraft_detect, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, schemas, __future__, core.ids, logging, core.config

### `backend/routers/import_sessions.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。 主要な関数: create_import_session, patch_import_session, get_import_session, list_import_sessions, delete_import_session, upload_import_chunk, commit_import_session 依存モジュール: fastapi, datetime, json, core.dependencies, services, sqlalchemy, core.security, asyncio, sqlalchemy.ext.asyncio, typing, schemas, __future__, models, logging, core.config

### `backend/routers/java.py`
**詳細:** モジュールのドキュメント: Java management router 主要な関数: installed_javas, download_java_version, remove_java_version, required_java 依存モジュール: fastapi, os, services.java_manager, core.dependencies, core.config

### `backend/routers/licenses.py`
**詳細:** モジュールのドキュメント: サードパーティライセンス配信 API (公開・読み取り専用)。 主要な関数: get_summary, get_meta, get_node_detail, get_python_detail 依存モジュール: hashlib, fastapi, pathlib, json, typing, __future__, logging, core.config

### `backend/routers/metrics.py`
**詳細:** モジュールのドキュメント: Metrics router 主要な関数: validate_metrics_query, validate_summary_query, validate_custom_range, get_all_server_summaries, get_organization_summary, get_platform_capabilities, get_metrics_summary, get_server_capabilities, compare_metrics, get_metrics_heatmap, get_player_analysis, get_player_analysis_settings, update_player_analysis_settings, rotate_player_salt, get_metric_events, get_metrics, get_server_anomalies 依存モジュール: fastapi, services.metrics_service, datetime, base64, core.dependencies, services, sqlalchemy, core.security, services.app_settings_helper, services.metrics_permissions, typing, sqlalchemy.ext.asyncio, services.minecraft, services.alert_events, schemas, models, services.metrics_probe

### `backend/routers/metrics_admin.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。 主要な関数: get_org_summary, get_retention_policy, run_retention_now, get_privacy_policy 依存モジュール: fastapi, datetime, core.dependencies, services, sqlalchemy, core.security, services.app_settings_helper, typing, __future__, models, logging

### `backend/routers/metrics_export.py`
**詳細:** モジュールのドキュメント: [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8] メトリクス拡張 API。 主要な関数: export_metrics, get_aggregate, get_baseline, get_forecast, create_change_event 依存モジュール: fastapi, services, io, typing, __future__, services.export_limiter, fastapi.responses, services.metrics_aggregation, core.security, zoneinfo, csv, starlette.background, models, json, sqlalchemy.ext.asyncio, sqlalchemy, services.metrics_baseline, services.app_settings_helper, schemas, core.rate_limiter, database, services.metrics_export, datetime, services.alert_events

### `backend/routers/metrics_views.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。 主要な関数: list_views, create_view, update_view, delete_view 依存モジュール: fastapi, json, core.dependencies, services, sqlalchemy, sqlalchemy.ext.asyncio, typing, schemas, __future__, models, logging

### `backend/routers/mods.py`
**詳細:** モジュールのドキュメント: Modrinth & CurseForge mod/plugin downloader router 主要な関数: modrinth_search, modrinth_versions, modrinth_install, curseforge_search, curseforge_install, curseforge_files 依存モジュール: fastapi, os, services.path_safety, core.dependencies, sqlalchemy, services, core.security, typing, httpx, models, logging, core.config, services.task_manager

### `backend/routers/notifications.py`
**詳細:** 主要な関数: list_notifications, export_notifications 依存モジュール: fastapi, services.i18n_helper, services.import_session_service, io, core.dependencies, fastapi.responses, core.security, sqlalchemy, csv, typing, schemas, models

### `backend/routers/players.py`
**詳細:** モジュールのドキュメント: Players router - whitelist / ban / op / kick management 主要な関数: online_players, get_whitelist, whitelist_add, whitelist_remove, get_banned, ban_player, unban_player, op_player, deop_player, kick_player 依存モジュール: fastapi, os, json, core.dependencies, services, services.minecraft, core.security, sqlalchemy, sqlalchemy.ext.asyncio, typing, models

### `backend/routers/reports.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。 主要な関数: get_report, get_report_pdf, get_direct_daily_pdf, get_direct_weekly_pdf 依存モジュール: fastapi, services.metrics_export, core.dependencies, fastapi.responses, services, core.security, services.app_settings_helper, sqlalchemy, typing, sqlalchemy.ext.asyncio, zoneinfo, __future__, models

### `backend/routers/roles.py`
**詳細:** モジュールのドキュメント: Roles router — ロール管理 CRUD + permission key 一覧。 主要な関数: list_all_permissions, list_roles, get_role, create_role, update_role, delete_role, get_role_server_scope, set_role_server_scope 依存モジュール: fastapi, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, schemas, models

### `backend/routers/scheduler.py`
**詳細:** モジュールのドキュメント: スケジューラ API ルーター。 主要な関数: list_profiles, create_profile, update_profile, delete_profile, toggle_profile, run_now, get_scheduler_definitions, preview_cron, preview_profile, push_external_event 依存モジュール: fastapi, services.scheduler_engine.discord_templates, core.dependencies, services, services.scheduler_engine.task_normalize, core.security, services.scheduler_engine.state_tracker, sqlalchemy, typing, sqlalchemy.ext.asyncio, services.scheduler_engine.models, services.scheduler_engine.task_definitions, schemas, __future__, models, services.scheduler_engine.definitions, services.scheduler_engine

### `backend/routers/security.py`
**詳細:** モジュールのドキュメント: [今回追加] セキュリティ router — MFA / 再認証 / セッション管理。 主要な関数: mfa_status, mfa_setup_dismissed, mfa_setup, mfa_confirm, mfa_disable, reauth, list_my_sessions, list_all_sessions, admin_revoke_user_session, revoke_my_session, revoke_other_sessions 依存モジュール: fastapi, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, schemas, models

### `backend/routers/server_mods.py`
**詳細:** 主要な関数: list_server_mods, enable_server_mod, disable_server_mod, delete_server_mod, upload_server_mod 依存モジュール: fastapi, os, services.path_safety, core.dependencies, services, sqlalchemy, core.security, shutil, typing, models, logging

### `backend/routers/server_mods_search.py`
**詳細:** 主要な関数: get_modrinth_loaders, get_modrinth_project_type, get_curseforge_modloader_type, get_curseforge_class_id, search_mods, get_mod_details, resolve_dependencies, install_mod 依存モジュール: fastapi, os, services.path_safety, core.dependencies, services, sqlalchemy, core.security, typing, httpx, models, logging, core.config, services.task_manager

### `backend/routers/server_mods_updates.py`
**詳細:** 主要な関数: check_server_mods_updates, update_server_mod, install_server_modpack, rollback_server_mod, get_config_candidates, bulk_action_server_mods 依存モジュール: hashlib, fastapi, os, services.path_safety, re, core.dependencies, services, sqlalchemy, core.security, typing, services.modpack_worker, httpx, models, logging, services.task_manager

### `backend/routers/server_scope.py`
**詳細:** モジュールのドキュメント: Server scope router — サーバー単位アクセス制御の補助 API。 主要な関数: get_my_server_scope 依存モジュール: fastapi, services, core.dependencies

### `backend/routers/server_tags.py`
**詳細:** モジュールのドキュメント: サーバー単位のユーザー定義タグ CRUD API。 主要な関数: list_all_user_tags, list_server_tags, create_server_tag, update_server_tag, delete_server_tag 依存モジュール: fastapi, re, core.dependencies, sqlalchemy, sqlalchemy.ext.asyncio, typing, sqlalchemy.exc, schemas, __future__, models, logging

### `backend/routers/servers.py`
**詳細:** モジュールのドキュメント: Servers router — 全面修正版 定義されている主なクラス: _ServerShim 主要な関数: get_mc_versions, get_paper_versions, get_paper_builds, get_forge_versions, get_neoforge_versions, get_fabric_versions, get_server_types_catalog, get_purpur_versions, get_purpur_builds, get_folia_versions, get_folia_builds, get_velocity_versions, get_velocity_builds, get_bungeecord_versions, get_youer_versions, get_youer_builds, get_bedrock_latest_version, get_download_preview, post_download_preview, system_info, list_servers, create_server, get_server, get_server_icon, upload_server_icon, delete_server_icon, update_server, launch_preview, delete_server, download_jar, start_server, stop_server, restart_server, regenerate_rcon_password, force_kill_server, accept_eula, server_status, broadcast, import_from_zip_legacy_removed, import_folder_start_legacy_removed, import_folder_upload_legacy_removed, import_folder_finalize_legacy_removed, import_from_directory_legacy_removed, import_from_orphan_legacy_removed, list_import_orphans_legacy_removed, __init__ 依存モジュール: fastapi, os, stat, services.java_manager, services, io, shutil, typing, services.server_download, httpx, services.task_manager, glob, pathlib, urllib.parse, fastapi.responses, secrets, core.security, services.neoforge_version, core.platform_utils, xml.etree.ElementTree, models, core.config, psutil, services.server_properties, core.logging, core.crypto, re, sqlalchemy.ext.asyncio, sqlalchemy, asyncio, schemas, platform, datetime, core.i18n_helper, core.dependencies, services.launch_command, services.minecraft, PIL

### `backend/routers/settings.py`
**詳細:** モジュールのドキュメント: Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新 主要な関数: get_all_settings, update_settings, list_oauth_clients, upsert_oauth_client, delete_oauth_client, get_env_settings, list_timezones 依存モジュール: fastapi, datetime, core.crypto, re, core.dependencies, sqlalchemy, sqlalchemy.ext.asyncio, core.security, services.app_settings_helper, services, typing, pytz, models, core.config

### `backend/routers/system.py`
**詳細:** モジュールのドキュメント: System router — フロントエンドからのクライアントエラーログ集約 API。 定義されている主なクラス: ClientLogPayload 主要な関数: ingest_client_log, validate_level, validate_message, truncate_stack, truncate_url, normalize_timestamp 依存モジュール: fastapi, core.rate_limiter, datetime, json, re, core.logging, pydantic, typing, __future__, logging

### `backend/routers/tasks.py`
**詳細:** モジュールのドキュメント: タスク進捗 API 主要な関数: list_tasks 依存モジュール: fastapi, core.dependencies, services.task_manager

### `backend/routers/transfer.py`
**詳細:** モジュールのドキュメント: Server-to-Server file transfer router 主要な関数: list_eligible_destination_servers, check_conflicts, transfer_files 依存モジュール: fastapi, os, core.dependencies, services, sqlalchemy, sqlalchemy.ext.asyncio, services.notification_service, services.audit_service, schemas, models, urllib.parse, database

### `backend/routers/users.py`
**詳細:** 主要な関数: list_users, create_user, update_user, admin_reset_password, delete_user, get_user_roles, set_user_roles, list_user_permission_grants, upsert_user_permission_grant, delete_user_permission_grant, get_user_mfa_state, set_user_mfa_policy, force_reset_user_mfa, get_user_effective_permissions 依存モジュール: fastapi, re, services, sqlalchemy, sqlalchemy.ext.asyncio, core.security, core.dependencies, typing, schemas, models

### `backend/routers/users_me.py`
**詳細:** モジュールのドキュメント: [今回拡張] Users router — 実運用向けユーザー管理基盤。 主要な関数: update_my_language, list_my_permission_grants, get_my_effective_permissions, change_my_password, export_my_data 依存モジュール: fastapi, pathlib, re, core.dependencies, services, sqlalchemy, core.security, sqlalchemy.ext.asyncio, typing, schemas, models

### `backend/services/__init__.py`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `backend/services/alert_engine.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2 / 改修1, 2, 3] アラート閾値評価の純粋関数群。 主要な関数: compare, default_direction, default_recover_threshold, evaluate_samples 依存モジュール: __future__, typing, services.metrics_anomaly

### `backend/services/alert_events.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。 主要な関数: emit_event, emit_event_bg, serialize_event 依存モジュール: datetime, json, uuid, time, asyncio, typing, sqlalchemy.exc, services.audit_service, __future__, models, logging, database

### `backend/services/alert_notify.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。 主要な関数: mask_url, available_channels, build_notification_text, deliver 依存モジュール: smtplib, pathlib, email.message, json, core.crypto, urllib.parse, services, sqlalchemy, asyncio, services.app_settings_helper, typing, services.notification_service, httpx, __future__, models, logging, database

### `backend/services/alert_service.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2 / 改修1-3, 5, 7, 8] アラート評価エンジン (常駐タスク)。 主要な関数: is_valid_transition, parse_rule_channels, parse_rule_action, schedule_allows, run_evaluation_cycle, start_alert_engine, stop_alert_engine, execute_approved_action 依存モジュール: services.alert_notify, services.alert_engine, datetime, json, uuid, services, sqlalchemy, services.minecraft, asyncio, services.app_settings_helper, typing, services.notification_service, __future__, models, logging, database

### `backend/services/app_settings_helper.py`
**詳細:** モジュールのドキュメント: [今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。 主要な関数: invalidate_app_settings_cache, get_app_setting, get_app_setting_int, get_app_setting_bool 依存モジュール: time, sqlalchemy, database, typing, __future__, models, logging, core.config

### `backend/services/audit_service.py`
**詳細:** モジュールのドキュメント: [今回追加] 監査ログ記録サービス (一元化)。 定義されている主なクラス: AuditAction, AuditLog 主要な関数: client_ip, sanitize_detail, record, __init__ 依存モジュール: fastapi, core.logging, json, sqlalchemy.ext.asyncio, typing, __future__, models, logging

### `backend/services/backup_archiver.py`
**詳細:** モジュールのドキュメント: バックアップアーカイバ。 主要な関数: preset_to_level, resolve_level, collect_backup_items, create_archive, calculate_hashes, verify_archive_integrity, verify_archive_contents 依存モジュール: hashlib, os, tarfile, pathlib, services, zipfile, typing

### `backend/services/backup_destinations.py`
**詳細:** モジュールのドキュメント: バックアップ保存先に関するサービス関数。 主要な関数: build_oauth_start, exchange_oauth_callback, refresh_oauth, parse_targets_raw, find_target, reorder_targets 依存モジュール: services.storage, json, secrets, time, services, typing, httpx, __future__, urllib.parse

### `backend/services/backup_existence.py`
**詳細:** モジュールのドキュメント: バックアップアーカイブの「保存先存在チェック」ヘルパー。 定義されている主なクラス: ExistenceResult 主要な関数: check_source_existence, check_sources_existence, to_dict 依存モジュール: asyncssh, os, stat, botocore.exceptions, asyncio, dataclasses, typing, smbclient, boto3, httpx, __future__, logging, ftplib

### `backend/services/backup_history.py`
**詳細:** モジュールのドキュメント: バックアップ履歴・リストア候補生成サービス。 主要な関数: list_backups, refresh_source_existence 依存モジュール: os, services.storage_service, datetime, sqlalchemy, typing, services.backup_existence, __future__, models, logging

### `backend/services/backup_restore.py`
**詳細:** モジュールのドキュメント: バックアップリストア処理。 主要な関数: preview_backup, check_server_running, restore_backup 依存モジュール: os, services.path_safety, services, services.notification_service, shutil, typing, httpx, __future__, ftplib, tarfile, smbclient, asyncssh, services.server_properties, json, tempfile, asyncio, services.backup_state, boto3, zipfile, services.minecraft, logging

### `backend/services/backup_runtime.py`
**詳細:** モジュールのドキュメント: バックアップ実行ランタイム。 定義されている主なクラス: _SubReporter 主要な関数: parse_json_list, parse_tasks, encrypt_file, encrypt_file_with_progress, resolve_backup_dir, execute_profile_backup, execute_tasks, run_shell_command, create_with_verification, cleanup_old_backups, prune_by_retention, archive_ext, __init__, start, emit, finish 依存モジュール: os, services.notification_service, typing, cryptography.fernet, hashlib, pathlib, time, services.scheduler_engine.timezone_resolver, services.backup_archiver, models, core.config, services.backup_staging, core.logging, json, tempfile, re, math, sqlalchemy, asyncio, services.app_settings_helper, services.backup_state, services.minecraft_save_control, services.storage_service, base64, datetime, services.minecraft, services.scheduler_engine.state_tracker, services.storage, urllib.parse

### `backend/services/backup_service.py`
**詳細:** モジュールのドキュメント: バックアップサービスのファサード。 主要な関数: delete_backup 依存モジュール: os, core.logging, sqlalchemy, services.backup_restore, services.backup_runtime, services.backup_history, __future__, models

### `backend/services/backup_staging.py`
**詳細:** モジュールのドキュメント: バックアップ用ステージング (一時退避コピー) サービス。 定義されている主なクラス: StagingManifestEntry, StagingResult, StagingIntegrityError 主要な関数: stage_items, cleanup_staging, manifest_items_for_archive, __init__ 依存モジュール: os, time, dataclasses, shutil, typing, services.backup_state, __future__, services.backup_archiver, logging

### `backend/services/backup_state.py`
**詳細:** モジュールのドキュメント: バックアップ状態管理。 定義されている主なクラス: BackupCancelled 主要な関数: get_lock, register_cancel_event, request_cancel, get_cancel_event, is_cancelled, clear_cancel_event, raise_if_cancelled, mark_job_running, mark_job_terminated, is_job_running, get_job_server_id 依存モジュール: asyncio, typing, logging

### `backend/services/delegation_service.py`
**詳細:** モジュールのドキュメント: 委任管理サービス (中間管理者への限定委任)。 定義されている主なクラス: DelegationLimits 主要な関数: is_admin_user, rule_to_dict, list_rules, list_rules_for_delegatee, get_rule_or_none, get_rule_for_delegatee, effective_limits, server_allowed, can_manage_target, can_set_permission_level, validate_role_assignment, validate_permission_grant, delegatee_summary, __init__, merge_rule 依存モジュール: json, sqlalchemy.ext.asyncio, sqlalchemy, services, typing, __future__, models, logging

### `backend/services/discord_credentials.py`
**詳細:** モジュールのドキュメント: Discord 資格情報セット — サービス層 (第3回追加)。 主要な関数: to_safe_dict, decrypt_secret, list_credentials, list_for_task_selection, get_credential, create_credential, update_credential, delete_credential, inherit_from 依存モジュール: datetime, core.crypto, sqlalchemy.ext.asyncio, sqlalchemy, typing, __future__, models, logging

### `backend/services/discord_service.py`
**詳細:** モジュールのドキュメント: Discord Bot Service - FIXED & Enhanced 定義されている主なクラス: DiscordService 主要な関数: __init__, start_bot, stop_bot, send_webhook, notify_server_event, send_embed, send_notification, close, on_ready, on_message, slash_status, slash_players 依存モジュール: discord.ext, discord, services.minecraft, asyncio, httpx, logging

### `backend/services/download_ticket_service.py`
**詳細:** モジュールのドキュメント: [F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。 主要な関数: create_ticket, consume_ticket, cleanup_loop 依存モジュール: datetime, secrets, time, asyncio, typing, __future__, logging

### `backend/services/export_limiter.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。 定義されている主なクラス: ExportConcurrencyLimiter 主要な関数: __init__, active, try_acquire, release 依存モジュール: __future__, logging

### `backend/services/file_service.py`
**詳細:** モジュールのドキュメント: File Service - directory listing, read, write, move, copy, delete, compress, extract 主要な関数: safe_path, list_directory, read_file, write_file, delete_path, move_path, copy_path, create_directory, transfer_between_servers, rename_path, compress_paths, extract_archive, create_batch_download_zip 依存モジュール: codecs, os, services.path_safety, tarfile, tempfile, zipfile, aiofiles, asyncio, shutil, typing, logging

### `backend/services/grant_expiry_service.py`
**詳細:** モジュールのドキュメント: [今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。 主要な関数: process_expiring_grants, grant_expiry_loop 依存モジュール: datetime, services, sqlalchemy, asyncio, database, __future__, models, logging, core.config

### `backend/services/i18n_helper.py`
**詳細:** モジュールのドキュメント: バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。 主要な関数: translate 依存モジュール: os, json, functools, typing, __future__, logging

### `backend/services/import_phase4_worker.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] Phase 4 ワーカー。 定義されている主なクラス: _Phase4Failure, _Phase4Aborted 主要な関数: run_import_phase4 依存モジュール: os, stat, services.java_manager, services, services.notification_service, shutil, typing, __future__, services.task_manager, pathlib, core.platform_utils, models, core.config, json, sqlalchemy, asyncio, services.backup_state, platform, database, core.i18n_helper, services.import_engine, logging

### `backend/services/import_session_service.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。 主要な関数: staging_dir_for, check_port_bindable, audit_import, reserve_port, release_port_reservation, append_warning, transition, create_session, get_session_for_user, list_sessions, patch_session, cancel_session, maybe_dispatch_phase4, compute_session_progress, recover_sessions_on_startup, gc_import_sessions, gc_loop 依存モジュール: fastapi, os, stat, services, shutil, typing, __future__, pathlib, core.platform_utils, models, core.config, json, sqlalchemy.ext.asyncio, sqlalchemy, asyncio, socket, platform, database, datetime, core.ids, logging

### `backend/services/import_upload_service.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 03] アップロードエンジン。 主要な関数: handle_archive_chunk, handle_folder_file, get_resume_state, mark_upload_complete 依存モジュール: hashlib, fastapi, pathlib, json, urllib.parse, sqlalchemy.ext.asyncio, services, asyncio, typing, __future__, models, logging, core.config

### `backend/services/java_manager.py`
**詳細:** モジュールのドキュメント: Java Version Auto-Manager 主要な関数: get_required_java, get_os_arch, get_java_executable, ensure_java, download_java, get_java_major_from_identifier, resolve_java_path_for_version, resolve_java_for_server, list_installed_javas, get_java_usage_counts, delete_java 依存モジュール: glob, subprocess, os, tarfile, stat, pathlib, core.logging, re, zipfile, sqlalchemy, shutil, typing, httpx, core.platform_utils, models, platform, core.config

### `backend/services/launch_command.py`
**詳細:** モジュールのドキュメント: 起動コマンド生成ロジック (表示用 / 実起動用の単一ソース) 主要な関数: find_modded_argfile, build_launch_argv, build_launch_preview, launch_file_exists 依存モジュール: glob, os, shlex, re, typing, __future__, platform

### `backend/services/metrics_aggregation.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。 定義されている主なクラス: TooManyBucketsError 主要な関数: resolve_tz, bucket_floor, bucket_range, validate_range_granularity, aggregate_buckets, __init__ 依存モジュール: datetime, services.metrics_analysis, typing, zoneinfo, __future__

### `backend/services/metrics_analysis.py`
**詳細:** モジュールのドキュメント: [今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。 主要な関数: percentile, aggregate_field, aggregate_metrics, compute_data_quality, classify_state, compute_uptime 依存モジュール: __future__, typing, datetime

### `backend/services/metrics_anomaly.py`
**詳細:** モジュールのドキュメント: [第8回追加: 監査 F-30] 統計的異常検知エンジン (純粋関数・計算モジュール)。 主要な関数: calculate_series_stats, calculate_pooled_stats_from_rollups, detect_zscore_anomaly, detect_spike_anomaly, detect_burst_missing, evaluate_statistical_anomalies, compute_bollinger_bands 依存モジュール: __future__, typing, math, datetime

### `backend/services/metrics_baseline.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。 主要な関数: resolve_baseline_window, compare_windows 依存モジュール: __future__, typing, datetime

### `backend/services/metrics_downsample.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。 主要な関数: rollup_server, run_rollup_once, rollup_loop 依存モジュール: datetime, json, core.logging, sqlalchemy, services.metrics_aggregation, asyncio, services.app_settings_helper, typing, __future__, models, database

### `backend/services/metrics_export.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。 定義されている主なクラス: ExportTracker 主要な関数: sanitize_filename_part, build_export_filename, csv_columns, iter_csv_rows, iter_json_rows, generate_metrics_excel, __init__, start, check 依存モジュール: services.i18n_helper, datetime, json, re, io, zipfile, time, csv, typing, __future__

### `backend/services/metrics_forecast.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。 主要な関数: forecast_trend, days_until_threshold 依存モジュール: __future__, typing, datetime

### `backend/services/metrics_heatmap.py`
**詳細:** モジュールのドキュメント: [第3回追加: 改修2] 曜日 × 時間帯ヒートマップ集計の純粋関数。 主要な関数: compute_heatmap 依存モジュール: __future__, typing, datetime, services.metrics_analysis

### `backend/services/metrics_pdf_renderer.py`
**詳細:** モジュールのドキュメント: [F-35] ネイティブ PDF レポート生成エンジン。 主要な関数: render_report_pdf, draw_chart 依存モジュール: os, services.i18n_helper, datetime, io, typing, zoneinfo, __future__, PIL

### `backend/services/metrics_permissions.py`
**詳細:** モジュールのドキュメント: [第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。 主要な関数: filter_metrics_readable 依存モジュール: __future__, services, typing, sqlalchemy.ext.asyncio

### `backend/services/metrics_player_analysis.py`
**詳細:** モジュールのドキュメント: [第3回追加: 改修1] プレイヤー分析の純粋関数。 主要な関数: compute_player_analysis, compute_player_detail_analytics 依存モジュール: datetime, sqlalchemy.ext.asyncio, sqlalchemy, services.metrics_analysis, services, typing, __future__, models

### `backend/services/metrics_probe.py`
**詳細:** モジュールのドキュメント: [Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。 定義されている主なクラス: ProbeResult, HostMetrics, MetricsProbe, VanillaMetricsProbe, PaperMetricsProbe, ForgeMetricsProbe, FabricMetricsProbe, BedrockMetricsProbe 主要な関数: safe_error_message, running_on_termux, probe_host_metrics, probe_world_size_mb, rcon_execute_sync, rcon_execute, parse_advanced_metrics, parse_jolokia_memory, parse_jolokia_gc_time, parse_prometheus_jvm, probe_jvm_metrics_local, jcmd_local_available, probe_jvm_metrics, get_probe_for_server, edition_capabilities, probe_player_count_ex, probe_player_count, probe_player_names, probe_tps, probe_world_metrics, probe_world_metrics_ex, probe 依存モジュール: os, struct, psutil, json, re, urllib.parse, time, urllib.request, asyncio, dataclasses, shutil, typing, socket, platform, urllib.error

### `backend/services/metrics_report.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。 主要な関数: report_window, collect_report_data, build_report_html, build_report_pdf 依存モジュール: html, services.i18n_helper, datetime, services.metrics_analysis, services.metrics_pdf_renderer, typing, zoneinfo, __future__, logging

### `backend/services/metrics_retention.py`
**詳細:** モジュールのドキュメント: [今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。 主要な関数: resolve_retention_cutoff, run_retention_cleanup, retention_cleanup_loop 依存モジュール: datetime, core.logging, sqlalchemy, asyncio, services.app_settings_helper, models, database

### `backend/services/metrics_retention_policy.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。 定義されている主なクラス: RetentionTarget 主要な関数: normalize_days, retention_cutoff, resolve_raw_retention_days, resolve_rollup_retention_days, plan_raw_retention, plan_rollup_retention, describe_targets 依存モジュール: __future__, dataclasses, typing, datetime

### `backend/services/metrics_service.py`
**詳細:** モジュールのドキュメント: Metrics Collector - periodically collects server metrics 定義されている主なクラス: MetricsCollector 主要な関数: resolve_rcon_config, resolve_jmx_url, __init__, start, stop 依存モジュール: os, services.server_properties, core.logging, datetime, services, sqlalchemy, services.minecraft, asyncio, services.app_settings_helper, sqlalchemy.exc, sqlite3, models, services.metrics_probe, database

### `backend/services/mfa_service.py`
**詳細:** モジュールのドキュメント: [今回追加] MFA (TOTP) / 再認証サービス。 主要な関数: generate_totp_secret, encrypt_secret, provisioning_uri, verify_totp, create_mfa_pending_token, create_reauth_token 依存モジュール: pyotp, datetime, core.crypto, core.security, __future__, logging, core.config

### `backend/services/minecraft.py`
**詳細:** モジュールのドキュメント: Minecraft Process Management Service 定義されている主なクラス: MinecraftProcess, BedrockProcess, FabricProcess, ForgeProcess, NeoForgeProcess, MinecraftManager 主要な関数: __init__, subscribe, unsubscribe, start, send_command, get_online_player_names, get_online_player_count, stop, force_kill, get_resource_usage, __init__, start, send_command, stop, start, start, start, get, set, remove, all 依存モジュール: os, stat, services.java_manager, typing, glob, services.neoforge_version, core.platform_utils, models, core.config, psutil, core.logging, re, sqlalchemy, asyncio, services.app_settings_helper, platform, database, datetime, services.launch_command, urllib.parse

### `backend/services/minecraft_control.py`
**詳細:** モジュールのドキュメント: Minecraft サーバー制御の共通ヘルパー 定義されている主なクラス: ServerControlResult, _ServerShim 主要な関数: ensure_minecraft_process, perform_server_start, perform_server_stop, perform_server_restart, perform_server_force_stop, perform_server_force_restart, __init__ 依存モジュール: glob, os, services.server_properties, services.java_manager, datetime, core.logging, core.platform_utils, sqlalchemy, services.launch_command, services.minecraft, dataclasses, typing, __future__, models, platform

### `backend/services/minecraft_save_control.py`
**詳細:** モジュールのドキュメント: Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。 主要な関数: freeze_world_writes 依存モジュール: time, asyncio, typing, contextlib, __future__, logging

### `backend/services/modpack_worker.py`
**詳細:** 主要な関数: run_modpack_install 依存モジュール: os, services.path_safety, json, tempfile, services, zipfile, sqlalchemy, core.config, shutil, httpx, models, logging, database, services.task_manager

### `backend/services/neoforge_version.py`
**詳細:** モジュールのドキュメント: NeoForge バージョン文字列ハンドリングの専用ヘルパー。 主要な関数: is_new_scheme, derive_mc_version, mc_version_sort_key 依存モジュール: __future__, typing

### `backend/services/notification_service.py`
**詳細:** モジュールのドキュメント: 通知サービス。 定義されている主なクラス: NotificationService 主要な関数: create, update 依存モジュール: datetime, json, uuid, sqlalchemy.ext.asyncio, sqlalchemy, typing, models, logging, database

### `backend/services/oauth_client_store.py`
**詳細:** モジュールのドキュメント: [F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。 主要な関数: get_secret, upsert_client, list_clients, delete_client 依存モジュール: core.crypto, sqlalchemy.ext.asyncio, sqlalchemy, typing, __future__, models, logging

### `backend/services/path_safety.py`
**詳細:** モジュールのドキュメント: [F-023] 共通パストラバーサル対策ユーティリティ。 主要な関数: resolve_within, safe_join, validate_archive_members 依存モジュール: __future__, fastapi, typing, pathlib

### `backend/services/permission_service.py`
**詳細:** モジュールのドキュメント: ロール・権限管理サービス。 主要な関数: is_server_scoped_permission, seed_initial_permissions, seed_system_roles, assign_admin_role_to_admin_users, role_permission_keys, group_permission_keys, user_permissions, user_has_permission, user_roles, get_role_or_none, list_roles_with_stats, role_to_dict, validate_permission_keys, replace_role_permissions, is_last_system_admin_role_assignment, role_allowed_server_ids, group_allowed_server_ids, allowed_server_ids, server_scope_allows, user_has_server_permission, role_server_scope_dict, set_role_server_scope, seed_role_server_scopes, seed_server_permissions, seed_feature_permissions, list_active_grants, list_active_group_grants, list_user_grants, get_user_grant_or_none, upsert_user_grant, user_effective_permissions, seed_metrics_read_compatibility, seed_metrics_export_permissions_compatibility, seed_alert_permissions_compatibility 依存モジュール: datetime, sqlalchemy.ext.asyncio, sqlalchemy, typing, sqlalchemy.orm, __future__, models, logging

### `backend/services/player_files_service.py`
**詳細:** 主要な関数: resolve_uuid, add_to_whitelist, remove_from_whitelist, add_ban, remove_ban, add_op, remove_op 依存モジュール: os, pathlib, json, tempfile, shutil, typing, httpx, __future__

### `backend/services/player_presence.py`
**詳細:** モジュールのドキュメント: [第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。 主要な関数: record_names, unique_count, reset, is_detail_enabled, set_detail_enabled, get_or_create_salt, rotate_salt, get_salt_rotated_at, hash_player_name, record_names_persistent 依存モジュール: hashlib, datetime, secrets, time, sqlalchemy, sqlalchemy.ext.asyncio, threading, typing, __future__, models, logging, collections

### `backend/services/privacy_service.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。 主要な関数: retention_policy_document, anonymize_user 依存モジュール: datetime, sqlalchemy, typing, __future__, models

### `backend/services/scheduler_service.py`
**詳細:** モジュールのドキュメント: スケジューラサービス本体 (新エンジン版)。 定義されている主なクラス: SchedulerService 主要な関数: __init__, start, stop, reload_from_db, run_now, record_backup_event 依存モジュール: apscheduler.schedulers.asyncio, services.scheduler_engine.runtime_resolver, services.notification_service, typing, __future__, services.scheduler_engine, services.scheduler_engine.timezone_resolver, random, services.scheduler_engine.legacy_resource_monitor, models, core.logging, json, sqlalchemy, asyncio, apscheduler.triggers.date, services.scheduler_engine.task_executor, database, apscheduler.triggers.cron, datetime, services.minecraft, services.scheduler_engine.server_status_bridge, apscheduler.triggers.interval

### `backend/services/security_notification_service.py`
**詳細:** モジュールのドキュメント: [今回改修] セキュリティ関連イベントの監査記録サービス。 主要な関数: record_security_event, notify_permission_changed, notify_high_risk_operation, notify_grant_expiring, notify_grant_expired, notify_sessions_revoked 依存モジュール: services, typing, __future__, logging, database

### `backend/services/server_download.py`
**詳細:** 定義されている主なクラス: InvalidDownloadRequestError, VersionNotFoundError, _ProgressReporter, _FakeResp 主要な関数: get_server_category, default_jar_filename_for_type, fetch_purpur_versions, fetch_purpur_builds, fetch_papermc_fill_versions, fetch_papermc_fill_builds, fetch_paper_versions, fetch_paper_builds, fetch_folia_versions, fetch_folia_builds, fetch_velocity_versions, fetch_velocity_builds, fetch_bungeecord_versions, fetch_youer_versions, fetch_youer_builds, resolve_download_url, extract_filename_from_resolved_url, __init__, emit 依存モジュール: os, services.path_safety, stat, services.java_manager, io, services.notification_service, typing, httpx, services.webhook_guard, services.task_manager, services.neoforge_version, core.platform_utils, xml.etree.ElementTree, models, services.server_properties, core.logging, json, re, sqlalchemy, asyncio, platform, database, zipfile, subprocess, urllib.parse

### `backend/services/server_import_service.py`
**詳細:** モジュールのドキュメント: [インポート刷新 Part 06] 後方互換の再エクスポートモジュール。 依存モジュール: __future__, services.import_engine.archives

### `backend/services/server_notification_service.py`
**詳細:** モジュールのドキュメント: [今回追加] サーバー関連通知サービス (通知センター表示)。 主要な関数: notify_server_event 依存モジュール: urllib.parse, services.notification_service, typing, __future__, logging, database

### `backend/services/server_properties.py`
**詳細:** モジュールのドキュメント: server.properties 同期ヘルパー 主要な関数: read_rcon_config_from_server, motd_property_key, secondary_port_key, read_server_properties_max_players, mc_version_requires_unicode_escape, encode_java_motd_for_properties, normalize_bedrock_server_name, read_server_properties_port, sync_properties_to_db, sync_server_properties, apply_import_properties 依存モジュール: os, core.crypto, re, secrets, typing, __future__, logging

### `backend/services/session_registry.py`
**詳細:** モジュールのドキュメント: [今回追加] セッションレジストリ (アクティブセッション管理)。 主要な関数: utcnow, register_session, purge_expired_sessions, list_active_sessions, get_session_by_jti, touch_session, revoke_session, revoke_other_sessions, list_all_active_sessions, admin_revoke_session, revoke_all_sessions, is_session_active 依存モジュール: ipaddress, datetime, uuid, sqlalchemy.ext.asyncio, sqlalchemy, typing, __future__, models, logging, core.config

### `backend/services/session_service.py`
**詳細:** モジュールのドキュメント: [今回追加] セッション失効管理サービス。 主要な関数: utcnow, invalidate_user_sessions, is_token_revoked 依存モジュール: datetime, models, sqlalchemy.ext.asyncio

### `backend/services/sevenzip.py`
**詳細:** モジュールのドキュメント: 7z backend with a Termux-safe external-command implementation. 定義されている主なクラス: SevenZipUnavailable 主要な関数: create, test, list_entries, extract 依存モジュール: services.path_safety, pathlib, core.platform_utils, shutil, typing, subprocess, __future__, py7zr

### `backend/services/sftp_service.py`
**詳細:** 定義されている主なクラス: SectorTailSFTPServer, SectorTailSSHServer, SFTPService, _Handler 主要な関数: sftp_status, restart_sftp, __init__, __init__, connection_made, connection_lost, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, session_requested, server_requested, __init__, start, restart, stop, status, __init__, connection_made, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, sftp_factory 依存モジュール: fastapi, asyncssh, os, datetime, core.dependencies, typing, logging, core.config

### `backend/services/storage_adapters.py`
**詳細:** モジュールのドキュメント: 後方互換のための再エクスポート。 依存モジュール: services.storage

### `backend/services/storage_service.py`
**詳細:** モジュールのドキュメント: StorageService — 保存先設定の正規化、直列アップロード、UI 連携 API。 定義されている主なクラス: StorageService 主要な関数: normalize_targets, to_storage_json, public_view, search_entries, test_connection, browse, single_upload, upload_serial, upload 依存モジュール: fnmatch, json, uuid, core.crypto, time, typing, services.storage, __future__, logging

### `backend/services/task_manager.py`
**詳細:** モジュールのドキュメント: バックグラウンドタスク進捗管理サービス 定義されている主なクラス: BgTask, TaskManager 主要な関数: resolve_detail_key, create, update, done, error, get, list_all 依存モジュール: datetime, uuid, dataclasses, typing

### `backend/services/transfer_service.py`
**詳細:** モジュールのドキュメント: サーバー間転送エンジン (バックグラウンド実行用)。 定義されている主なクラス: TransferItemResult, TransferJobResult 主要な関数: format_bytes, detect_conflicts, execute_transfer_job, success 依存モジュール: os, urllib.parse, sqlalchemy.ext.asyncio, time, services, asyncio, dataclasses, shutil, services.notification_service, __future__, logging

### `backend/services/user_service.py`
**詳細:** モジュールのドキュメント: [今回追加] ユーザー管理共通サービス。 主要な関数: effective_rank, is_admin, is_superuser_admin, can_edit, can_manage_lower_level, count_admins, is_last_active_admin, can_delete, can_disable, can_change_role, validate_permission_level, validate_password_strength 依存モジュール: models, re, sqlalchemy.ext.asyncio, sqlalchemy

### `backend/services/webhook_guard.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。 主要な関数: resolve_host_ips, validate_webhook_url 依存モジュール: ipaddress, urllib.parse, asyncio, typing, __future__, logging, socket

### `backend/services/import_engine/__init__.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。

### `backend/services/import_engine/archives.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。 定義されている主なクラス: ExtractLimits, ExtractReport, ExtractTooLarge, ArchiveInvalid 主要な関数: default_limits, detect_archive_format, extract_archive, __init__ 依存モジュール: os, services.import_engine.safety, tarfile, stat, pathlib, py7zr, core.platform_utils, services, zipfile, asyncio, typing, __future__, logging, core.config

### `backend/services/import_engine/flatten.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] ルート平坦化。 主要な関数: maybe_flatten 依存モジュール: __future__, shutil, logging, pathlib

### `backend/services/import_engine/minecraft_detect.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。 定義されている主なクラス: DetectResult 主要な関数: detect_server 依存モジュール: pathlib, core.logging, json, re, zipfile, typing, __future__

### `backend/services/import_engine/os_fixups.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。 主要な関数: load_executable_allowlist, apply_os_fixups 依存モジュール: os, services.import_engine.safety, pathlib, json, core.platform_utils, __future__, logging, core.config

### `backend/services/import_engine/safety.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。 主要な関数: classify_member, is_safe_link_target, sanitize_windows_name 依存モジュール: __future__, re, posixpath

### `backend/services/scheduler_engine/__init__.py`
**詳細:** モジュールのドキュメント: Sector-Tail スケジューラ拡張エンジン 依存モジュール: , discord_templates, normalize, task_definitions, task_handlers, task_normalize, tz_utils, describe, cron_utils, condition_eval, models, state_tracker, log_event_bridge

### `backend/services/scheduler_engine/comparison.py`
**詳細:** モジュールのドキュメント: 比較演算子の実装。 主要な関数: to_number, compare 依存モジュール: __future__, re, typing, logging

### `backend/services/scheduler_engine/condition_eval.py`
**詳細:** モジュールのドキュメント: 条件評価エンジン本体。 主要な関数: evaluate_conditions 依存モジュール: definitions, datetime, re, comparison, typing, __future__, models, state_tracker, logging

### `backend/services/scheduler_engine/cron_utils.py`
**詳細:** モジュールのドキュメント: Cron 式の検証 / 解析 / 次回実行予定算出。 主要な関数: validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields 依存モジュール: apscheduler.triggers.cron, datetime, typing, croniter, __future__, logging

### `backend/services/scheduler_engine/definitions.py`
**詳細:** モジュールのドキュメント: トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。 主要な関数: is_obsolete_condition, get_definitions 依存モジュール: __future__

### `backend/services/scheduler_engine/describe.py`
**詳細:** モジュールのドキュメント: スケジュール / 条件 / 実行制御 を自然言語化するロジック。 主要な関数: describe_schedule, describe_conditions, describe_execution_control 依存モジュール: __future__, models, typing

### `backend/services/scheduler_engine/discord_templates.py`
**詳細:** モジュールのドキュメント: Discord 送信テンプレート (第3回追加)。 主要な関数: get_discord_template 依存モジュール: __future__, typing

### `backend/services/scheduler_engine/legacy_resource_monitor.py`
**詳細:** モジュールのドキュメント: 条件駆動プロファイルの発火ループ。 主要な関数: monitor_legacy_resource_profiles 依存モジュール: normalize, json, sqlalchemy, runtime_resolver, asyncio, typing, condition_eval, __future__, models, state_tracker, logging, database

### `backend/services/scheduler_engine/log_event_bridge.py`
**詳細:** モジュールのドキュメント: Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして 主要な関数: scan_logs_and_record, reset_log_index, get_external_event_kind 依存モジュール: re, typing, __future__, state_tracker, logging

### `backend/services/scheduler_engine/models.py`
**詳細:** モジュールのドキュメント: スケジューラ拡張のデータモデル。 定義されている主なクラス: ScheduleSpec, ConditionLeaf, ConditionGroup, ExecutionControl, TargetSelector, NormalizedProfile 主要な関数: to_dict, to_dict, to_dict, to_dict, to_dict, to_dict 依存モジュール: __future__, dataclasses, typing

### `backend/services/scheduler_engine/normalize.py`
**詳細:** モジュールのドキュメント: 旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。 主要な関数: normalize_profile_config, serialize_profile_config 依存モジュール: definitions, json, typing, __future__, models, logging

### `backend/services/scheduler_engine/runtime_resolver.py`
**詳細:** モジュールのドキュメント: 評価エンジンに渡す runtime 情報を組み立てるヘルパー。 主要な関数: build_runtime_state, resolve_target_servers 依存モジュール: os, psutil, server_status_bridge, re, core.platform_utils, time, services.minecraft, typing, __future__, logging

### `backend/services/scheduler_engine/server_status_bridge.py`
**詳細:** モジュールのドキュメント: SchedulerService から呼び出される、サーバープロセスの状態遷移検出と 主要な関数: emit_server_status_change, server_tags, check_server_tag_filter, collect_all_known_tags 依存モジュール: __future__, typing, logging, state_tracker

### `backend/services/scheduler_engine/state_tracker.py`
**詳細:** モジュールのドキュメント: スケジューラの単発イベント / 継続状態を覚えるインメモリトラッカー。 定義されている主なクラス: SchedulerStateTracker 主要な関数: __init__, instance, update_continuous, get_continuous, record_event, event_count_within, last_event_at, mark_run, runs_within, cooldown_active, acquire_exclusive, release_exclusive, push_external_event, list_external_events 依存モジュール: __future__, typing, datetime, collections

### `backend/services/scheduler_engine/task_definitions.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 — タスク分類 / タスク定義の中央データ。 主要な関数: get_task_definition, get_task_categories, get_all_tasks, secret_fields_for, is_task_dangerous, task_handler_id 依存モジュール: __future__, typing

### `backend/services/scheduler_engine/task_executor.py`
**詳細:** モジュールのドキュメント: スケジューラの「タスク」実行パイプライン (第2回拡張版)。 主要な関数: run_profile_tasks 依存モジュール: task_normalize, json, asyncio, services.notification_service, typing, __future__, task_handlers, logging

### `backend/services/scheduler_engine/task_handler_discord.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 第3回 — Discord 送信タスクの実行ハンドラ。 主要な関数: on_ready 依存モジュール: task_handlers, datetime, json, core.crypto, sqlalchemy, discord, asyncio, typing, httpx, __future__, models, logging

### `backend/services/scheduler_engine/task_handler_io.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。 依存モジュール: task_normalize, json, services.notification_service, typing, httpx, __future__, task_handlers, logging

### `backend/services/scheduler_engine/task_handler_schedule.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 第3回 — スケジュール制御タスクの実行ハンドラ。 依存モジュール: task_handlers, main, services, sqlalchemy, typing, __future__, models, logging

### `backend/services/scheduler_engine/task_handler_wait.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 第2回 — 待機 (wait) タスクの実行ハンドラ。 依存モジュール: datetime, tz_utils, asyncio, typing, __future__, task_handlers, logging

### `backend/services/scheduler_engine/task_handlers.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 — タスク実行ハンドラのレジストリ。 定義されている主なクラス: TaskExecContext, TaskExecResult 主要な関数: register, get_handler, run_task, task_type, params, server_id, deco 依存モジュール: shlex, services, sqlalchemy, services.minecraft, asyncio, dataclasses, typing, services.minecraft_control, services.notification_service, __future__, models, logging

### `backend/services/scheduler_engine/task_normalize.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。 主要な関数: resolve_task_type, normalize_task, normalize_task_list, parse_tasks_field, is_sensitive_key, mask_task_for_log, mask_tasks_for_log, task_summary_for_log, visible_params, validate_task 依存モジュール: task_definitions, json, re, typing, __future__, logging

### `backend/services/scheduler_engine/timezone_resolver.py`
**詳細:** モジュールのドキュメント: タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。 主要な関数: resolve_tz, localize_tz, now_in_tz 依存モジュール: pytz, datetime, typing, zoneinfo, __future__, logging

### `backend/services/scheduler_engine/tz_utils.py`
**詳細:** モジュールのドキュメント: スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。 主要な関数: get_app_timezone, resolve_zoneinfo, now_in, parse_local_datetime, resolve_task_timezone 依存モジュール: datetime, sqlalchemy, services.scheduler_engine.timezone_resolver, typing, __future__, models, logging

### `backend/services/storage/__init__.py`
**詳細:** モジュールのドキュメント: 保存先アダプタレジストリ。 主要な関数: resolve_adapter 依存モジュール: services.storage.base, services.storage.remote, services.storage.local, services.storage.cloud

### `backend/services/storage/base.py`
**詳細:** モジュールのドキュメント: 保存先アダプタの共通基底と共通データ構造。 定義されている主なクラス: UploadResult, ConnectionTestResult, RemoteEntry, BrowseResult, ValidationResult, BaseStorageAdapter 主要な関数: to_dict, to_dict, to_dict, to_dict, __init__, upload_file, upload_temp_file, list_directory, test_connection, refresh_auth, validate_config, copy_checksum_manifest 依存モジュール: services.storage_service, pathlib, abc, json, tempfile, time, dataclasses, typing, __future__

### `backend/services/storage/cloud.py`
**詳細:** モジュールのドキュメント: クラウド系の保存先アダプタ (S3 互換 / Google Drive / OneDrive / Dropbox)。 定義されている主なクラス: S3StorageAdapter, DriveStorageAdapter, OneDriveStorageAdapter, DropboxStorageAdapter 主要な関数: test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file 依存モジュール: services.storage.base, boto3.s3.transfer, os, posixpath, pathlib, datetime, json, re, urllib.parse, time, asyncio, typing, boto3, httpx, __future__, mimetypes, logging

### `backend/services/storage/local.py`
**詳細:** モジュールのドキュメント: Local Disk 保存先アダプタ。 定義されている主なクラス: LocalStorageAdapter 主要な関数: validate_config, test_connection, list_directory, upload_file, upload_temp_file 依存モジュール: services.storage.base, os, pathlib, time, shutil, __future__

### `backend/services/storage/remote.py`
**詳細:** モジュールのドキュメント: ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。 定義されている主なクラス: FtpStorageAdapter, _ImplicitFTPTLS, FtpsStorageAdapter, SftpStorageAdapter, SmbStorageAdapter 主要な関数: connect, test_connection, list_directory, store_binary, upload_file, upload_temp_file, __init__, sock, sock, test_connection, list_directory, upload_file, upload_temp_file, test_connection, list_directory, write_remote, upload_file, upload_temp_file 依存モジュール: services.storage.base, asyncssh, os, stat, time, asyncio, typing, ssl, smbclient, __future__, ftplib

### `backend/tests/conftest.py`
**詳細:** モジュールのドキュメント: [今回追加] バックエンドテスト共通設定。 依存モジュール: os, sys

### `backend/tests/test_alerts_phase2.py`
**詳細:** モジュールのドキュメント: [第4回追加: 監査 Phase2 / 改修10] アラート基盤の回帰テスト。 主要な関数: test_compare_boundaries, test_threshold_boundary_exact_fires, test_missing_sample_is_not_normal, test_last_sample_missing_does_not_fire_or_recover, test_stopped_server_is_not_evaluated_as_normal, test_not_measured_tps_is_explicit, test_no_data_is_explicit, test_duration_requires_continuous_breach, test_normal_value_breaks_breach_chain, test_hysteresis_separates_fire_and_recover, test_schedule_window_utc_minutes, test_schedule_overnight_window, test_schedule_weekday_filter, test_schedule_disabled_or_invalid_is_open, test_incident_status_transitions, test_event_dedup_window, test_mask_url_hides_credentials_and_path, test_audit_sanitize_masks_secrets, test_notification_templates_contain_no_secrets, test_parse_rule_channels_drops_unknown, test_parse_rule_action_whitelist, test_collection_delay_maps_to_duration_ms, test_statistical_anomaly_zscore_evaluation, test_statistical_anomaly_spike_evaluation, test_statistical_anomaly_missing_and_stopped_handling, is_nav_item_active, test_sidebar_active_path_matching 依存モジュール: services.alert_notify, services.alert_engine, datetime, json, services.alert_events, services.alert_service, types, services.audit_service

### `backend/tests/test_app_info.py`
**詳細:** モジュールのドキュメント: [SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。 主要な関数: test_app_info_constants, test_app_info_pydantic_schema_validation, test_load_app_info_utf8_bom, test_load_app_info_missing_file, test_load_app_info_invalid_json, test_load_app_info_missing_required_key 依存モジュール: pathlib, pytest, json, backend.core.config, backend.core

### `backend/tests/test_final_hardening.py`
**詳細:** モジュールのドキュメント: [第6回追加: 指示6] 最終品質仕上げの回帰テスト。 定義されている主なクラス: _StubUser, _StubDB, _U 主要な関数: test_zero_days_means_keep_forever, test_retention_cutoff_boundary, test_normalize_days_invalid_and_negative, test_resolve_raw_retention_prefers_server, test_resolve_rollup_retention_defaults, test_describe_targets_unlimited, test_webhook_rejects_private_ips, test_webhook_rejects_bad_scheme_and_userinfo, test_webhook_accepts_public_ip_literal, test_webhook_dns_name_allowed_without_resolution, test_export_limiter_enforces_cap, test_export_limiter_no_negative_on_double_release, test_export_limiter_min_limit_is_one, test_privacy_policy_document_values, test_anonymize_user_is_idempotent, test_filter_metrics_readable_admin_passthrough, execute 依存モジュール: services.export_limiter, datetime, services, asyncio, services.metrics_permissions, __future__

### `backend/tests/test_import_commit_gc.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。 主要な関数: svc_ctx, app_ctx, test_commit_after_complete_dispatches_once, test_commit_during_upload_auto_dispatches_on_complete, test_commit_before_any_upload_waits_then_dispatches, test_commit_waits_when_not_requested, test_commit_rejected_in_terminal_state, test_commit_other_user_404, test_recover_resumes_only_persisted_phase4, test_recover_completes_interrupted_cancelling, test_recover_is_idempotent, test_gc_marks_stale_upload_interrupted, test_gc_skips_session_with_active_heartbeat, test_gc_expires_old_interrupted_and_deletes_staging, test_gc_completed_retention_logical_delete, test_gc_cleans_failed_and_cancelled_staging, test_gc_is_idempotent, test_progress_upload_weight_and_phase_percent, test_progress_completed_is_100, test_progress_terminal_states_are_zero, test_progress_phase4_uses_import_task, test_progress_local_weights, test_progress_speed_eta_moving_average, test_progress_speed_none_for_phase4, test_notify_completed_and_failed 依存モジュール: hashlib, fastapi, os, sys, datetime, json, pytest, routers.import_sessions, services, sqlalchemy, sqlalchemy.ext.asyncio, asyncio, core.ids, database, httpx, routers, models, core.config

### `backend/tests/test_import_foundation.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。 主要な関数: test_new_uuid7_format_and_version, test_new_uuid7_monotonic, test_new_uuid7_timestamp_is_unix_ms, test_import_tables_created_and_pragma, test_verify_import_tables_missing_columns_raise, test_settings_import_defaults, test_settings_import_env_override 依存モジュール: os, sys, models, uuid, sqlalchemy.ext.asyncio, time, sqlalchemy, core.config, asyncio, core.ids, database

### `backend/tests/test_import_legacy_removed.py`
**詳細:** モジュールのドキュメント: [インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。 主要な関数: client, test_legacy_import_endpoints_return_410, test_legacy_removed_i18n_key_exists_in_both_languages 依存モジュール: fastapi, os, sys, pytest, json, fastapi.testclient, routers

### `backend/tests/test_import_local.py`
**詳細:** モジュールのドキュメント: [今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。 主要な関数: app_ctx, test_list_local_directories_returns_unmanaged_dirs_sorted, test_list_local_directories_excludes_registered_servers, test_list_local_directories_includes_orphaned_directory_after_db_delete, test_list_local_directories_excludes_symlinks_pointing_outside, test_list_local_directories_requires_permission, test_import_local_rejects_path_traversal 依存モジュール: fastapi, os, sys, routers.import_local, pathlib, pytest, sqlalchemy.ext.asyncio, asyncio, database, httpx, routers, models, core.config

### `backend/tests/test_import_phase4.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 04] Phase 4 コア + ローカル登録のテスト。 主要な関数: app_ctx, test_classify_member_skip_rules, test_sanitize_windows_name, test_maybe_flatten, test_apply_import_properties, test_os_fixups_unix, test_os_fixups_windows, test_load_executable_allowlist, test_detect_archive_format, test_extract_all_formats, test_zip_skip_unsafe_entries, test_tar_skip_special_and_symlink, test_extract_limits_enforced, test_detect_server, test_phase4_archive_end_to_end, test_phase4_eula_not_accepted, test_phase4_unsafe_zip_skips_and_warns, test_phase4_unsupported_archive_fails, test_local_directory_register, test_local_orphan_register, test_local_orphan_out_of_root_rejected, test_local_running_directory_rejected, test_local_name_in_use_rejected 依存モジュール: fastapi, os, stat, pytest, io, services, httpx, routers, hashlib, tarfile, models, core.config, sys, json, sqlalchemy.ext.asyncio, sqlalchemy, asyncio, database, zipfile, services.import_engine

### `backend/tests/test_import_sessions_api.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 02] セッション管理 API テスト。 主要な関数: app_ctx, test_create_archive_session, test_create_folder_session_suggested_name, test_create_persists_row_and_audit, test_create_rejects_invalid_type, test_create_storage_exhausted, test_get_owner_ok, test_get_other_user_404, test_get_admin_ok, test_patch_rename_ok_and_audit, test_patch_name_conflict_409, test_patch_port_conflict_409, test_patch_port_ok_and_audit, test_patch_rejected_in_terminal_state, test_list_paging, test_list_only_own_for_non_admin, test_delete_idempotent_and_releases, test_delete_releases_port_for_reuse, test_create_session_duplicate_archive_autonumbers 依存モジュール: fastapi, os, sys, pytest, uuid, routers.import_sessions, services, sqlalchemy.ext.asyncio, sqlalchemy, asyncio, httpx, routers, models, database

### `backend/tests/test_import_upload.py`
**詳細:** モジュールのドキュメント: [今回追加: インポート刷新 Part 03] アップロードエンジンのテスト。 主要な関数: app_ctx, test_archive_chunk_order_rejected, test_archive_chunk_idempotent_resend_and_complete, test_archive_chunk_hash_mismatch, test_archive_declare_exceeded, test_archive_resume_state, test_folder_manifest_mismatch_path, test_folder_path_traversal_rejected, test_folder_source_changed_size, test_folder_source_changed_mtime, test_folder_upload_complete_resume_and_empty_dirs, test_folder_idempotent_resend_before_complete, test_folder_upload_concurrent_files_success, test_corrupt_archive_commit_fails_with_archive_invalid 依存モジュール: hashlib, fastapi, os, sys, pytest, routers.import_sessions, services, sqlalchemy.ext.asyncio, asyncio, database, httpx, routers, models, core.config

### `backend/tests/test_licenses_api.py`
**詳細:** モジュールのドキュメント: [TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。 主要な関数: test_summary_shape_and_etag, test_summary_rows_exclude_license_text, test_node_detail_returns_license_text, test_node_detail_unknown_id_returns_404, test_python_detail_unknown_id_returns_404, test_meta_returns_etag_only 依存モジュール: pytest, asyncio, urllib.parse, main

### `backend/tests/test_logging.py`
**詳細:** モジュールのドキュメント: SectorTail ロギング基盤・責務別ディレクトリ分割・自動zip圧縮・エラー集約・管理者取得APIの自動テスト。 定義されている主なクラス: _FakeStdout 主要な関数: test_five_log_levels_normalization, test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema, test_console_vs_file_filtering_and_fatal_helpers, test_responsibility_based_namespace_routing_and_audit_sync, test_sensitive_strings_are_masked_in_log_file, test_archive_past_logs_retention_cleanup_and_active_exclusion, test_daily_category_handler_midnight_rollover_archives_previous_day, test_safe_rotating_handler_and_windows_permission_error_resilience, test_minecraft_process_streams_stdout_to_instances_log_isolated_from_system_log, test_client_logs_ingest_routes_to_client_dir_truncates_stack_and_masks_secrets, test_client_logs_rejects_invalid_payloads, test_client_logs_rejects_payload_exceeding_64kb, test_client_logs_rate_limiter_enforces_limit, test_admin_logs_download_auth_and_safe_delivery, __init__, readline 依存モジュール: os, routers.system, pytest, main, io, pydantic, services, typing, types, __future__, pathlib, urllib.parse, core.security, core.config, sys, core.logging, json, asyncio, core.rate_limiter, logging, datetime, zipfile, services.minecraft, logging.handlers

### `backend/tests/test_metrics_anomaly.py`
**詳細:** モジュールのドキュメント: [第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。 定義されている主なクラス: TestMetricsAnomaly 主要な関数: test_series_stats_insufficient_samples, test_series_stats_zero_variance_protection, test_series_stats_normal_calculation, test_detect_zscore_normal_and_anomaly, test_detect_zscore_low_direction_tps, test_detect_spike_anomaly, test_detect_burst_missing, test_evaluate_statistical_anomalies_excludes_stopped_and_null, test_pooled_stats_from_rollups, test_compute_bollinger_bands 依存モジュール: services.metrics_anomaly, datetime, json, services, unittest, types

### `backend/tests/test_metrics_dashboard.py`
**詳細:** モジュールのドキュメント: [今回追加: 監査 Phase1 / ダッシュボード改修13] ダッシュボード機能の回帰テスト。 定義されている主なクラス: _FakeProc 主要な関数: test_aggregate_basic_stats, test_aggregate_all_missing_returns_nulls_not_zero, test_aggregate_p95_linear_interpolation, test_aggregate_latest_skips_trailing_nulls, test_data_quality_counts_and_rate, test_data_quality_empty, test_uptime_uses_sample_intervals_not_sample_counts, test_uptime_marks_unobserved_head_and_tail, test_uptime_no_samples_returns_reason, test_uptime_failed_sample_counts_as_error, test_capabilities_forge_supports_tps_and_entities, test_capabilities_vanilla_reasons_are_explanatory, test_capabilities_fabric_notes_carpet_requirement, test_capabilities_platform_flags_present, test_world_probe_forge_parses_entity_total, test_world_probe_unsupported_editions_do_not_fabricate, test_world_probe_unknown_command_is_not_supported, test_world_probe_timeout_returns_no_value, test_probe_host_metrics_never_raises, test_probe_host_metrics_real_sample_smoke, __init__, send_command 依存モジュール: datetime, pytest, services.metrics_probe, services

### `backend/tests/test_metrics_foundation.py`
**詳細:** 定義されている主なクラス: _FakeProc 主要な関数: test_paper_tps_parsed_from_log, test_forge_tps_and_mspt_parsed_from_log, test_tick_lag_is_mspt_over_50ms, test_vanilla_tps_is_not_supported_never_fabricated, test_bedrock_tps_is_not_supported, test_unknown_command_maps_to_not_supported, test_tps_timeout_returns_no_value, test_player_count_zero_is_real_zero_not_failure, test_player_count_bedrock_format, test_player_count_timeout_is_failure_not_zero, test_player_count_send_failure_is_failure_not_zero, test_safe_error_messages_contain_no_secrets, test_probe_selection_by_server_type, test_retention_zero_days_means_keep_forever, test_retention_positive_days_returns_cutoff, test_query_validation_accepts_defaults_and_valid_values, test_query_validation_rejects_invalid_values, test_metric_out_serializes_utc_iso_and_nullable_fields, __init__, send_command 依存モジュール: fastapi, importlib.util, pathlib, datetime, pytest, services.metrics_retention, types, asyncio, schemas, services.metrics_probe

### `backend/tests/test_metrics_phase3.py`
**詳細:** モジュールのドキュメント: [第3回追加: 改修1,2,3,4,12] プレイヤー分析・ヒートマップ・比較・期間検証のテスト。 主要な関数: test_player_analysis_basic, test_player_analysis_no_data, test_heatmap_buckets_utc, test_heatmap_missing_excluded, test_custom_range_rejects_inverted_and_future, test_data_quality_counts 依存モジュール: fastapi, importlib.util, pathlib, datetime, pytest, services, services.metrics_analysis, types

### `backend/tests/test_metrics_phase5.py`
**詳細:** モジュールのドキュメント: [第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。 定義されている主なクラス: _MockPytest, HTTPException 主要な関数: test_aggregate_excludes_missing, test_aggregate_quality_states, test_too_many_buckets, test_daily_bucket_dst_aware, test_invalid_tz_falls_back_utc, test_csv_unicode_and_escaping, test_csv_injection_escaped, test_csv_missing_is_empty_not_zero, test_json_lines_unicode_and_null, test_export_tracker_limits, test_baseline_insufficient_data, test_baseline_ok, test_baseline_zero_division, test_baseline_window_presets, test_forecast_insufficient_points, test_forecast_unstable, test_forecast_ok_linear, test_forecast_invalid_metric, test_view_config_validation, test_excel_multisheet_generation_and_i18n, test_pdf_report_generation_font_independent, test_event_correlation_server_id_fk_strictness, raises, skip, __init__ 依存モジュール: fastapi, os, sys, importlib.util, pathlib, datetime, json, pytest, contextlib, io, services, zipfile, csv, random, types, models

### `backend/tests/test_metrics_phase7.py`
**詳細:** モジュールのドキュメント: [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。 定義されている主なクラス: _FakeRconServer, _FakeProc 主要な関数: test_rcon_packet_layout, test_rcon_execute_success, test_rcon_execute_auth_failed, test_rcon_execute_connection_failed, test_rcon_error_messages_do_not_leak_secret, test_parse_advanced_metrics_spark_format, test_parse_advanced_metrics_forge_chunks_sum, test_parse_advanced_metrics_empty, test_parse_jolokia_memory, test_parse_jolokia_gc_time, test_parse_prometheus_jvm, test_probe_jvm_metrics_not_configured, test_probe_jvm_metrics_rejects_non_loopback, test_capabilities_default_not_configured, test_capabilities_with_integrations_configured, test_probe_world_metrics_ex_forge_without_rcon, test_probe_world_metrics_ex_vanilla_without_rcon, __init__, close, __init__, send_command 依存モジュール: struct, json, asyncio, threading, socket, services.metrics_probe

### `backend/tests/test_no_redirect_slashes.py`
**詳細:** モジュールのドキュメント: [F-101/F-103/F-204] トレーリングスラッシュ 307 根絶・401 i18n 化・CSV ヘッダー i18n のテスト。 主要な関数: test_no_trailing_slash_redirect, test_unauthenticated_detail_is_i18n_key, test_create_server_post_no_redirect, test_notification_csv_headers_i18n 依存モジュール: pytest, asyncio, services.i18n_helper, main

### `backend/tests/test_player_privacy_and_org_summary.py`
**詳細:** モジュールのドキュメント: [今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および 定義されている主なクラス: TestPlayerPrivacyAndHashing, TestDetailConsentAndPersistence, TestMetricsPlayerDetailAnalytics, TestMultiTenantOrgSummary, TestRetentionCleanupPlayerHash, DummyPlayerSessionHash, MockPlayerSessionHash, MockPlayerSessionHash 主要な関数: test_salted_hash_irreversibility, test_different_salts_produce_different_hashes, test_salt_rotation_severs_correlation, test_whitespace_normalization, test_in_memory_presence_reset, test_detail_disabled_by_default_does_not_persist, test_detail_enabled_persists_hashes_only, test_always_enabled_returns_detail_schema, test_is_detail_enabled_is_always_true, test_new_vs_returning_ratio_calculation, test_filter_metrics_readable_hides_unauthorized_servers, test_admin_has_full_access, test_cutoff_resolution, mock_allowed_server_ids, mock_has_server_perm, __init__ 依存モジュール: hashlib, datetime, unittest.mock, services, sqlalchemy, services.metrics_retention, services.metrics_permissions, unittest

### `backend/tests/test_server_control_types.py`
**詳細:** モジュールのドキュメント: Minecraft サーバー各種別 (Velocity, BungeeCord, Purpur, Folia, Youer 等) の制御テスト。 主要な関数: test_stop_command_selection, test_proxy_eula_not_required 依存モジュール: pytest, unittest.mock, services.minecraft, services.minecraft_control, models

### `backend/tests/test_server_download.py`
**詳細:** モジュールのドキュメント: SectorTail サーバー種別 (Category)・11種サーバーアプリ・バージョン取得・統一ダウンロードURLプレビューの単体テスト。 主要な関数: auth_override, test_categories_and_allowed_server_types_mapping, test_server_out_schema_populates_category, test_fetch_purpur_versions_and_builds_reversed, test_fetch_folia_versions_and_builds, test_fetch_velocity_versions_and_builds, test_fetch_bungeecord_versions_success_and_fallback, test_fetch_youer_versions_formats, test_fetch_youer_versions_error_raises, test_fetch_youer_builds, test_resolve_download_url_all_11_server_types, test_resolve_download_url_fallbacks_for_purpur_bungeecord_paper_youer, test_download_jar_reuses_resolve_download_url_and_follows_redirects, test_youer_preview_and_download_url_identical_and_no_legacy_fallback, test_resolve_download_url_blocks_traversal_and_ssrf, test_jenkins_unsafe_relative_path_is_sanitized, test_server_types_catalog_endpoint, test_new_version_endpoints_and_download_preview_endpoints, test_proxy_launch_args_java_version_and_import_detection, test_papermc_fill_v3_folia_and_velocity_spec, test_extract_embedded_build_from_jar_ignores_keywords_and_non_numeric, test_resolve_youer_url_ignores_server_and_non_numeric_build, handler, handler, handler, ok_handler, fail_handler, handler, handler, handler, handler, handler, handler, fake_emit_notif, patched_async_client, handler, patched_async_client, handler, fake_purpur_versions, fake_folia_versions, fake_velocity_versions, fake_bungeecord_versions, fake_youer_versions, fake_youer_builds, fake_resolve, handler 依存モジュール: httpx, services.import_engine, pathlib, pytest, main, schemas, services.java_manager, datetime, services, services.launch_command, core.security, asyncio, typing, routers.servers, types, __future__, models, platform

### `backend/tests/test_server_import_api.py`
**詳細:** モジュールのドキュメント: [インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。 主要な関数: test_i18n_param_escapes_query_breakers, test_normalize_member_name_ascii_passthrough, test_normalize_member_name_cp932_restore, test_normalize_member_name_utf8_flagged_untouched, test_normalize_member_name_reexport_backward_compat, test_validate_archive_members_blocks_zip_slip, test_validate_archive_members_allows_normal_entries, test_import_memory_values_bedrock_blank, legacy_client, test_legacy_import_api_returns_410_gone, test_new_i18n_keys_symmetric_ja_en 依存モジュール: fastapi, services.import_engine.archives, os, sys, services.path_safety, pytest, json, re, core.i18n_helper, services, fastapi.testclient, routers.servers, routers, services.import_engine

### `backend/tests/test_server_java_version.py`
**詳細:** モジュールのドキュメント: サーバー単位の Java バージョン選択・起動解決・上書き防止・Java管理連携のテスト。 主要な関数: test_resolve_java_for_server_default, test_resolve_java_for_server_specified, test_resolve_java_for_server_fallback_when_missing, test_minecraft_control_does_not_overwrite_java_version, test_java_usage_counts, test_delete_java_validation, test_delete_installed_java_endpoint_blocks_when_in_use, test_launch_preview_with_java_version, test_update_server_java_version 依存モジュール: fastapi, services.java_manager, pytest, unittest.mock, routers.java, datetime, services.minecraft_control, routers.servers, schemas, models

### `backend/tests/test_server_mods.py`
**詳細:** 主要な関数: test_server_mods_lifecycle, test_server_mods_youer_hybrid, test_server_mods_search_loaders_mappings 依存モジュール: pathlib, pytest, routers.server_mods_search, httpx, models, routers.server_mods

### `backend/tests/test_server_mods_modpack.py`
**詳細:** 主要な関数: test_server_mods_modpack_endpoint 依存モジュール: pytest, models, httpx

### `backend/tests/test_server_mods_search.py`
**詳細:** 主要な関数: test_server_mods_search_modrinth, test_server_mods_install_validation 依存モジュール: pytest, models, httpx

### `backend/tests/test_server_mods_updates.py`
**詳細:** 主要な関数: test_server_mods_updates_bulk_action, test_server_mods_config_candidates 依存モジュール: pytest, models, httpx

### `backend/tests/test_server_tags_routing.py`
**詳細:** モジュールのドキュメント: /api/servers/tags のルーティング先勝ちマッチ回避テスト。 主要な関数: test_servers_tags_endpoint_not_captured_by_server_id 依存モジュール: pytest, main, core.security, httpx, models

### `data/app-info.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/config/executable_allowlist.default.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/lang/en_US.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/lang/ja_JP.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/license/node-licenses.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/license/python-licenses.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `data/license/validation-report.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `deploy/sector-tail-backend.service`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `deploy/sector-tail-frontend.service`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `docs/design-tokens.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `docs/licensing.en.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `docs/licensing.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `docs/logging.md`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/eslint.config.mjs`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/next-env.d.ts`
**詳細:** コメント: / <reference types="next" />

### `frontend/next.config.js`
**詳細:** コメント: リポジトリルート直下の .env を読み込み、NEXT_PUBLIC_* を Next.js へ確実に伝播させる 関数/コンポーネント: origins

### `frontend/package-lock.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/package.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/postcss.config.js`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `frontend/tsconfig.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/scripts/generate-licenses.js`
**詳細:** コメント: * execSync の明示バッファ上限 (ENOBUFS 対策: 既定 1MB -> 64MB) クラス: name, of, defined, of, of 関数/コンポーネント: isDistInfoDir, main, pyResult, scanDistInfoLicenses, missing, resolvePythonPackageDirs, buildComponentLicenseText, parts, fillHolderPlaceholders, collectBundledLicenses, coverage, resolveBackendPython, execWithFallback, or, ensureComponentCoverage, collectLicenseFiles, ensureCopyrightHolder, locateDistInfoDir, isLikelyLicenseText, add, normalizeLicenseExpression, readPythonCopyrightHolder, isSymlink, packageCopyrightHolder, getPackageJson, pushFile, aliasForLicenseToken, joinLicenseTexts, names, guessBundledNameFromText, resolveNodeCopyrightHolder, readTextFile, listDirEntries 型定義/インターフェース: provided, provided, displays, presents, that, definition, displays, presents, that, definition

### `frontend/scripts/license-i18n.js`
**詳細:** コメント: * 言語コード -> lang ファイル名の対応表 関数/コンポーネント: t, loadDict, createTranslator, argIdx, detectLang

### `frontend/scripts/run-next.js`
**詳細:** コメント: eslint-disable 関数/コンポーネント: resolveNextBin, stream, resolveNextLogPath, openNextLogStream, errLine, writeNextLogLine, resolveHost, resolvePort, closeNextLogStream

### `frontend/scripts/sync-app-info.js`
**詳細:** コメント: Remove UTF-8 BOM if present 関数/コンポーネント: syncAppInfo

### `frontend/scripts/validate-licenses.js`
**詳細:** コメント: * 本文の最小許容文字数 関数/コンポーネント: loadTargets, isSuspectedTruncated, isTrustedTextSource, validateEntry, rules, missingComponents

### `frontend/src/app/globals.css`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/src/app/layout.tsx`
**詳細:** コメント: favicon 系: 既存の SVG ロゴを維持 (PNG fallback として 192px を併記) 関数/コンポーネント: PageSkeleton, RootLayout

### `frontend/src/app/page.tsx`
**詳細:** コメント: [今回追加] MFA セットアップ / コード入力用ステップフォーム 関数/コンポーネント: handleSubmit, routerRef, LoginPage, handleMfaSkip, handleMfaSubmit

### `frontend/src/app/sw.ts`
**詳細:** コメント: [TSK-03] ライセンス配信 API は常にネットワークから最新を取得させる。 型定義/インターフェース: WorkerGlobalScope

### `frontend/src/app/admin/audit/page.tsx`
**詳細:** コメント: [今回追加] キーワードフィルタ (対象 / 実行者 / アクション名で検索) 関数/コンポーネント: load, AuditPage, getActionLabel, values, res

### `frontend/src/app/admin/delegation/page.tsx`
**詳細:** 関数/コンポーネント: load, DelegationPage, serverNameMap, submit, DelegationEditModal, renderServers, del, usernameMap

### `frontend/src/app/admin/groups/page.tsx`
**詳細:** 関数/コンポーネント: load, curRoles, GroupEditModal, submitAll, stageAdd, effectivePreview, permLabelInline, stageRemove, master, visibleGrants, dirty, openEdit, unstageAdd, handleCancel, fmtDate, del, serverNameMap, FieldLabel, curMembers, res, GroupsPage 型定義/インターフェース: ServerOption, GroupTab, PendingGroupGrant

### `frontend/src/app/admin/java/page.tsx`
**詳細:** 関数/コンポーネント: download, response, handleDelete, JavaManagementPage, loadInstalled, checkRequiredJava 型定義/インターフェース: JavaRuntime, SystemInfo

### `frontend/src/app/admin/roles/page.tsx`
**詳細:** コメント: [今回改修] サーバー一覧 (アクセス可能サーバーの名前解決用) を取得する。 関数/コンポーネント: load, RolesPage, names, del, res

### `frontend/src/app/admin/scheduler/page.tsx`
**詳細:** コメント: [改修 i18n] lang を取り出し、日付フォーマットのロケールに反映する。 関数/コンポーネント: backupProfileResults, load, toggleProfile, runNowProfile, handleDeleteProfile, handleSaveProfile, AdminSchedulerPage

### `frontend/src/app/admin/security/page.tsx`
**詳細:** コメント: [今回追加] 管理者向け: 全ユーザーのアクティブセッション管理 (8) 関数/コンポーネント: load, SecurityPage, revoke, revokeOthers, res 型定義/インターフェース: SessionInfo

### `frontend/src/app/admin/settings/page.tsx`
**詳細:** コメント: [今回追加] 全体設定の変更権限 (menu.settings.write) による UI 表示制御。 関数/コンポーネント: q, load, PrivacyRetentionCard, selectedLangLabel, registered, reloadLanguageFiles, set, refreshSftpStatus, langToFlag, uploadLanguageFile, filtered, applyLanguage, save, TzSearchModal, downloadLanguageFile, AdminSettingsPage, saveOauthClient, sortedFiltered, response, LangSearchModal, restartSftp, handleLangSelect, deleteOauthClient, SftpHost, deleteLanguageFile, clients, draft, currentTzEntry, timer, ENV_ROWS, res 型定義/インターフェース: Settings, TzEntry, EnvEntry

### `frontend/src/app/admin/users/page.tsx`
**詳細:** コメント: NOTE: API 側は `role` を維持するため state 名も変更しない 関数/コンポーネント: del, load, UsersPage 型定義/インターフェース: を優先する

### `frontend/src/app/alerts/page.tsx`
**詳細:** 関数/コンポーネント: load, toggleRule, saveChannelSettings, AlertsPage, saveRule, removeRule 型定義/インターフェース: AlertRuleFormData, Rule

### `frontend/src/app/alerts/incidents/page.tsx`
**詳細:** 関数/コンポーネント: fmt, AlertIncidentsPage, load

### `frontend/src/app/alerts/incidents/[id]/page.tsx`
**詳細:** 関数/コンポーネント: load, AlertIncidentDetailPage, doUpdate, fmt, doExecute, res

### `frontend/src/app/analytics/page.tsx`
**詳細:** コメント: [TSK-05] 欠測バッジの詳細モーダル 関数/コンポーネント: fmtHour, eventLabel, missingCount, kpiFields, fmtTime, urlInitRef, initial, keys, timer, formatMetricTime, fmtEpoch, AnalyticsPage, vis, seriesDefs, onVis 型定義/インターフェース: MetricsQueryParams, AdvancedPoint, ChartEvent, SeriesDef, ViewState, AnalyticsTab

### `frontend/src/app/dashboard/page.tsx`
**詳細:** 関数/コンポーネント: DashboardPage, StatCard, timer, running

### `frontend/src/app/files/page.tsx`
**詳細:** コメント: [改修①-アイコン] サーバー選択カードのアイコンを ServerIcon に統一。 関数/コンポーネント: FilesPage, FileManager, s, FilesPageInner, selectServer

### `frontend/src/app/mods/page.tsx`
**詳細:** コメント: [今回追加] MOD インストールは server.file.write 権限を要求 (サーバーのファイルへの書き込み操作のため)。 関数/コンポーネント: search, ModsPage, openVersions, primaryFile, formatNumber, install, loadServers, api 型定義/インターフェース: ModHit, ModVersion

### `frontend/src/app/notifications/page.tsx`
**詳細:** コメント: 修正 (不具合 ②⑨): 関数/コンポーネント: parseDetail, isOther, res, NotificationsPage, useTranslateNotifText, formatEta, getIcon, sp, loadServers, handleExport 型定義/インターフェース: SubProgressShape

### `frontend/src/app/oauth/callback/page.tsx`
**詳細:** コメント: 修正 (不具合 ①): ポップアップ -> 親 のフォールバック共有チャネル。 関数/コンポーネント: closeTimer, copyCode, retryTimer, OAuthCallbackFallback, OAuthCallbackPage, OAuthCallbackInner, tryPost, onUnload

### `frontend/src/app/servers/page.tsx`
**詳細:** コメント: ────────────────────────────── DeleteModal ────────────────────────────────── 関数/コンポーネント: handleDelete, ghostCount, handleVisibilityChange, timer, DeleteModal, ServersPage

### `frontend/src/app/servers/[id]/page.tsx`
**詳細:** コメント: [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標パネル 関数/コンポーネント: loadBackups, prevStatus, ActionButton, ServerDetailPage, timeStr, pollTasks, toTzLabel, formatMemoryValue, parseJvmMemoryToMb, restoreBackup, get, handleDownloadJar, decodeStoredMotd, InfoCard, loadLiveStatus, splitLastStartedLabel, uptimeNow, formatUptime, value, toFullDateTimeLabel, handleForceKill, handleAcceptEula, serverAction, timer, tick, res 型定義/インターフェース: InfoIconName

### `frontend/src/app/servers/[id]/backup/page.tsx`
**詳細:** コメント: [TSK-04] バックアップ / リストア開始直後に通知ストアへ即時リフレッシュを要求 関数/コンポーネント: normalizePreset, handleRestore, BackupPage, availableStorageTypes, openRestoreModal, found, downloadBackup, filteredBackups, handleUpload, handleDeleteProfile, handleSaveProfile, set, storageLabelKey, deleteBackup, runProfile

### `frontend/src/app/servers/[id]/console/page.tsx`
**詳細:** コメント: [改修⑥] ライフサイクル権限 (ロール紐付け) に基づくボタン表示制御。 関数/コンポーネント: handleForceStop, enterHttpFallback, connect, handleRestart, ConsolePage, tryReconnectWsRef, refreshLogsHttp, onVisibilityChange, onOnline, handleSendCommand, handleStart, pollStatus, clearLogs, handleStop, resetWsFallback, stopWsRetry, downloadLogs, stopLogPolling, tryReconnectWs 型定義/インターフェース: ServerStatus

### `frontend/src/app/servers/[id]/edit/page.tsx`
**詳細:** コメント: [今回追加] ファイルエディタは server.file.read 権限を要求。 関数/コンポーネント: detail, EditorPage, EditorContainer, toggleTheme, handleThemeChange

### `frontend/src/app/servers/[id]/files/page.tsx`
**詳細:** コメント: FileManager とその依存ツリー（framer-motion, lucide-react, hooks）を 関数/コンポーネント: FileManager, FilesPage

### `frontend/src/app/servers/[id]/mods/page.tsx`
**詳細:** 関数/コンポーネント: relevant, handleFileUpload, handleTaskStarted, checkUpdates, fetchMods, performSingleUpdate, currentNames, formData, rollbackMod, data, ServerModsPage, toUpdate, toggleSelection, toggleAll, openConfig, previousTasksCount, fetchTasks, filenames, bulkUpdate, bulkAction 型定義/インターフェース: InstalledMod, UpdateInfo

### `frontend/src/app/servers/[id]/players/page.tsx`
**詳細:** コメント: [今回追加] プレイヤー機能単位権限 (kick / ban / op / whitelist) による UI 表示制御。 関数/コンポーネント: act, PlayersPage

### `frontend/src/app/servers/[id]/scheduler/page.tsx`
**詳細:** コメント: [今回追加] スケジューラ機能単位権限 (write / execute) による UI 表示制御。 関数/コンポーネント: load, ServerSchedulerPage, toggleProfile, runNowProfile, handleDeleteProfile, handleSaveProfile

### `frontend/src/app/servers/[id]/settings/page.tsx`
**詳細:** コメント: [今回追加] サーバー設定の変更権限 (server.settings.write) による UI 表示制御。 関数/コンポーネント: ServerSettingsPage, save, load, parts, isCustomJavaMissing, handleDelete, timer, getRecommendedJava, autoTags, recommendedMajor, testWebhook, regenerateRcon

### `frontend/src/components/BackButton.tsx`
**詳細:** 関数/コンポーネント: BackButton 型定義/インターフェース: Props

### `frontend/src/components/ClientErrorLogger.tsx`
**詳細:** 関数/コンポーネント: errorMsg, IGNORED_ERROR_PATTERNS, isBenignBrowserError, handleWindowError, handleUnhandledRejection, ClientErrorLogger, serializeRejectionReason, obj

### `frontend/src/components/DynamicManifest.tsx`
**詳細:** 関数/コンポーネント: onTheme, build, lastDefaultTitleRef, DynamicManifest

### `frontend/src/components/I18nLoadingSplash.tsx`
**詳細:** 関数/コンポーネント: resolveSplashLang, I18nLoadingSplash 型定義/インターフェース: SplashLang

### `frontend/src/components/LanguageSelector.tsx`
**詳細:** コメント: 特殊なマッピング (言語コードと国コードが一致しない場合等) 関数/コンポーネント: q, handleSelect, currentLabel, langToFlag, LanguageSelector, offset, filtered 型定義/インターフェース: LanguageSelectorProps

### `frontend/src/components/LoadingSpinner.tsx`
**詳細:** コメント: * true にすると画面全体を占有するローディング表示 関数/コンポーネント: PuffySpinnerVisual, LoadingSpinner, Spinner, PuffySpinner 型定義/インターフェース: Props

### `frontend/src/components/NotificationCenter.tsx`
**詳細:** 関数/コンポーネント: ProgressBar, NotificationCenter, parseDetail, detail, translateNotifText, grouped, toggleDetail, handleCancel, statusBadgeLabel, running, translateApiDetail, formatEta, toggleGroup, getIcon, sp, isOtherKey, useNotificationPoller, notifications 型定義/インターフェース: NotificationItem, SubProgressShape, Props, の表示は変更しない

### `frontend/src/components/PermissionGate.tsx`
**詳細:** コメント: * 表示に必要な permission key。未指定なら常に表示する。 関数/コンポーネント: PermissionGate 型定義/インターフェース: Props

### `frontend/src/components/PwaHeaderColor.tsx`
**詳細:** コメント: * 現在のページ背景色 (--color-bg) を computed style から読む。 関数/コンポーネント: readPageBg, apply, onTheme, onMq, PwaHeaderColor, mo

### `frontend/src/components/ReauthModal.tsx`
**詳細:** コメント: 再試行のトリガ (withReauth 側で待ち受けている) 関数/コンポーネント: submit, handler, cancel, ReauthModal

### `frontend/src/components/SwCleanup.tsx`
**詳細:** 関数/コンポーネント: regs, SwCleanup, PURGE_VERSION, keys

### `frontend/src/components/TaskOverlay.tsx`
**詳細:** 関数/コンポーネント: ProgressBar, TaskPopup, useTaskPoller, running, formatDetail, handleVisibilityChange, handleTaskStarted, sp, poll, TaskOverlay, shortenUrl, isUrl, filename, translateI18nText 型定義/インターフェース: BgTask, Props

### `frontend/src/components/ThemeToggle.tsx`
**詳細:** 関数/コンポーネント: ThemeToggle, toggleTheme, onThemeChange

### `frontend/src/components/TimezonePicker.tsx`
**詳細:** コメント: * 現在値 (空文字列の場合は全体設定の TZ にフォールバック表示する) 関数/コンポーネント: q, TimezonePicker, formatOffsetBadge, currentEntry, TzSearchModal, cancelled, filtered 型定義/インターフェース: TzEntry, Props

### `frontend/src/components/Tooltip.tsx`
**詳細:** 関数/コンポーネント: onTriggerClick, onScroll, onDoc, tipId, Tooltip, onKey, normalizeText, onTriggerKeyDown 型定義/インターフェース: Props, PositionState

### `frontend/src/components/about/AboutAppModal.tsx`
**詳細:** 関数/コンポーネント: loadMoreRef, classifyLicenseError, renderExternalLink, cacheKey, renderOssTab, renderRow, pythonItems, retrySummary, intervalId, throwHttpError, renderPythonDetail, renderNodeDetail, onKey, renderLicenseText, toggleRow, data, renderBundled, loadDetail, AboutAppModal, fetchWithTimeout, update, renderDetailRow, tRef, renderAppTab, nodeItems 型定義/インターフェース: ReactNode, TabKey, Ecosystem, LicenseSummary, DetailState

### `frontend/src/components/alerts/AlertRuleModal.tsx`
**詳細:** 関数/コンポーネント: minuteToTime, m, timeToMinute, submit, next, emptyForm, AlertRuleModal, set 型定義/インターフェース: AlertRuleFormData, Props

### `frontend/src/components/auth/MfaStepForm.tsx`
**詳細:** 関数/コンポーネント: MfaStepForm 型定義/インターフェース: MfaStepFormProps

### `frontend/src/components/backup/BackupHistoryList.tsx`
**詳細:** コメント: * [今回追加] 権限: false なら該当ボタンを非表示にする。 関数/コンポーネント: backupCardKey, BackupHistoryList 型定義/インターフェース: Props

### `frontend/src/components/backup/BackupPathTree.tsx`
**詳細:** コメント: * 不具合①: バックアップ対象選択 UI で常に隠すファイル名。 関数/コンポーネント: ctxValue, toggleNode, registerLoaded, next, ancestor, HIDDEN_FILE_NAMES, filtered, useTreeCtx, expand, checkboxRef, BackupPathTree, PathNode, result, computeState, visibleItems, isDescendantOf, expandAncestorExcluding, hasDescendant, isHiddenForBackupTree, cancelled, coveredByAncestor 型定義/インターフェース: Props, SelState, TreeCtxValue, NodeProps

### `frontend/src/components/backup/BackupProfileModal.tsx`
**詳細:** 関数/コンポーネント: handleBlur, normalizePreset, BackupProfileModal, handleChange, handleOAuthCompleted, NumberField, submit, onCurrentChange, parseJson, initializedRef, handleTargetModeChange, handleBackdropMouseUp, persistDraft, handleBackdropMouseDown, tabs 型定義/インターフェース: Props, Tab, TargetMode

### `frontend/src/components/backup/BackupRunProfileModal.tsx`
**詳細:** 関数/コンポーネント: BackupRunProfileModal, normalizePreset 型定義/インターフェース: Props

### `frontend/src/components/backup/BackupStorageTargetsEditor.tsx`
**詳細:** 関数/コンポーネント: emptyTarget, parseCredentials, startOAuth, remove, consumeBridge, next, refreshOAuth, cleanup, waitForOAuthMessage, timeoutTimer, sorted, add, popupTimer, openFolderPicker, derived, stripMaskedSecrets, commit, BackupStorageTargetsEditor, accept, onMessage, index, onStorage, normalized, testConnection, move 型定義/インターフェース: Props

### `frontend/src/components/backup/BackupTaskEditor.tsx`
**詳細:** 関数/コンポーネント: optionLabel, hasCommandEntry, lines, commandLines, BackupTaskEditor, deriveSelected, updateCommandText, updateKind, firstAction 型定義/インターフェース: Props, SelectedKind

### `frontend/src/components/backup/RestoreModal.tsx`
**詳細:** 関数/コンポーネント: toggleNode, submit, detectPreviewErrorKey, buildTree, computeNodeState, results, formatBytes, blocked, RestoreModal, collectLeaves, StopConfirmDialog, ref, sorted, decorated, data, selectionSummary, TriStateCheckbox, buildTargetPaths, visibleTree, deriveSourceUi, TreeRow, tree, dfs, expandAll, filterTree, sortRec, collapseAll, visible, toggleExpand, res, arr 型定義/インターフェース: Props, PreviewItem, PreviewResponse, TreeNode, NodeState, TreeRowProps, SourceUiState, return, return

### `frontend/src/components/backup/destination/AuthStateBadge.tsx`
**詳細:** コメント: * バッジの短い表示キー (i18n) 関数/コンポーネント: ConnectionResultBadge, AuthStateBadge 型定義/インターフェース: Entry

### `frontend/src/components/backup/destination/DestinationBrowserModal.tsx`
**詳細:** 関数/コンポーネント: DestinationBrowserModal, cursor, breadcrumbs, stripMaskedSecrets, buildOverrideTarget, handleEnter, humanizeBackendErrorKey, buildBreadcrumbs, preflightError, handleConfirm, key, handleUp, handleRefresh, handleSearchSubmit 型定義/インターフェース: Props

### `frontend/src/components/backup/destination/DestinationForms.tsx`
**詳細:** コメント: * Google Drive など ID ベース保存先の「人間が読めるパス」 関数/コンポーネント: FtpsForm, OneDriveForm, FtpForm, file, SftpForm, DropboxForm, OAuthCommonFields, Field, LocalForm, DestinationAuthFooter, DestinationForm, SmbForm, GoogleDriveForm, maskPlaceholder, Label, RootPathField, READONLY_INPUT, S3Form, FtpCommonFields, helperLabelByType, useStorageTypeLabel 型定義/インターフェース: FormProps

### `frontend/src/components/console/ConsoleFilter.tsx`
**詳細:** 関数/コンポーネント: clearFilters, toggleCategory, handleClickOutside, ConsoleFilter, ref 型定義/インターフェース: Props

### `frontend/src/components/console/ConsoleInput.tsx`
**詳細:** 関数/コンポーネント: navigateHistory, ConsoleInput, sendCommand, handleKeyDown, trimmed 型定義/インターフェース: Props

### `frontend/src/components/console/ConsoleViewer.tsx`
**詳細:** コメント: [改修①-2/i18n] バックエンドがコンソールへ配信するユーザー向けシステム 関数/コンポーネント: scrollToBottom, parts, parseI18nLine, filteredLogs, ConsoleViewer, classifier, HighlightedLine, lineColor, prevMatch, handleScroll, indices, nextMatch, scrollToTop, scrollToLine, cats 型定義/インターフェース: Props

### `frontend/src/components/discord/DiscordCredentialEditor.tsx`
**詳細:** コメント: * 編集対象。null なら新規作成。 関数/コンポーネント: handleSubmit, DiscordCredentialEditor 型定義/インターフェース: Props

### `frontend/src/components/discord/DiscordCredentialInheritModal.tsx`
**詳細:** コメント: * 継承元候補一覧 (UI 側で scope に応じて事前に絞り込んでから渡す) 関数/コンポーネント: handleSubmit, handleSelectSource, DiscordCredentialInheritModal, source, src 型定義/インターフェース: Props

### `frontend/src/components/discord/DiscordCredentialsPanel.tsx`
**詳細:** 関数/コンポーネント: DiscordCredentialsPanel, load, openEdit, handleSubmit, handleDelete, openCreate, handleInheritSubmit, gres, toggleEnabled, filtered 型定義/インターフェース: Props

### `frontend/src/components/editor/BackupConfirmModal.tsx`
**詳細:** 関数/コンポーネント: BackupConfirmModal 型定義/インターフェース: Props

### `frontend/src/components/editor/EditorContainer.tsx`
**詳細:** コメント: [AUDIT-08] これまで未参照で画面に出なかったエンコーディング変換モーダルを接続 関数/コンポーネント: content, handleSaveRequest, performSave, handleOpenFile, handleError, handleUnhandledRejection, editorRef, safeStringify, hasDirty, handleEncodingConvert, handleConfirmSaveAndClose, target, EditorContainer, handleFormat, exists, handleExitRequest, tab, handleKeyDown, isMonacoNoise, handleConfirmCloseWithoutSaving, handleCloseRequest, handleGotoLine, safeRunAction, handleSearch 型定義/インターフェース: Props

### `frontend/src/components/editor/EditorSidebar.tsx`
**詳細:** 関数/コンポーネント: renderTree, EditorSidebar 型定義/インターフェース: Props

### `frontend/src/components/editor/EditorStatusBar.tsx`
**詳細:** コメント: [AUDIT-08] エンコーディング変換モーダルを開くためのコールバック。 関数/コンポーネント: EditorStatusBar 型定義/インターフェース: Props

### `frontend/src/components/editor/EditorTabs.tsx`
**詳細:** 関数/コンポーネント: EditorTabs 型定義/インターフェース: Props

### `frontend/src/components/editor/EditorToolbar.tsx`
**詳細:** 関数/コンポーネント: EditorToolbar 型定義/インターフェース: Props

### `frontend/src/components/editor/EncodingConfirmModal.tsx`
**詳細:** 関数/コンポーネント: EncodingConfirmModal 型定義/インターフェース: Props

### `frontend/src/components/editor/MonacoDiffWrapper.tsx`
**詳細:** 関数/コンポーネント: handleBeforeMount, MonacoDiffWrapper 型定義/インターフェース: Props

### `frontend/src/components/editor/MonacoEditorWrapper.tsx`
**詳細:** コメント: 保存ショートカット (Ctrl+S / Cmd+S) のデフォルト挙動を無効化 関数/コンポーネント: handleEditorBeforeMount, handleEditorDidMount, MonacoEditorWrapper 型定義/インターフェース: Props

### `frontend/src/components/editor/UnsavedConfirmModal.tsx`
**詳細:** 関数/コンポーネント: UnsavedConfirmModal 型定義/インターフェース: Props

### `frontend/src/components/files/FileActionBar.tsx`
**詳細:** コメント: * [今回追加] 選択項目のサーバー間転送 (ファイル/ディレクトリ混在可)。 関数/コンポーネント: ActionButton, FileActionBar 型定義/インターフェース: Props

### `frontend/src/components/files/FileBreadcrumbs.tsx`
**詳細:** 関数/コンポーネント: FileBreadcrumbs 型定義/インターフェース: Props

### `frontend/src/components/files/FileContextMenu.tsx`
**詳細:** コメント: * [今回追加] server.file.write / server.file.delete 権限。 関数/コンポーネント: handleClickOutside, handleEsc, handle, FileContextMenu, MenuItem, raf, handleReflow 型定義/インターフェース: ContextMenuState, Props

### `frontend/src/components/files/FileEditorModal.tsx`
**詳細:** 関数/コンポーネント: FileEditorModal, handleKeyDown, handleSave 型定義/インターフェース: Props

### `frontend/src/components/files/FileList.tsx`
**詳細:** 関数/コンポーネント: handleDragEnter, FileList, handleDragLeave, handleDragOver, SortIcon, handleDrop 型定義/インターフェース: Props

### `frontend/src/components/files/FileManager.tsx`
**詳細:** コメント: [今回追加] ファイル機能単位権限 (read / write / delete) による UI 表示制御。 関数/コンポーネント: handleContextMenuAction, handleNewFolder, openEditor, FileManager, handleItemClick, isEditable 型定義/インターフェース: Props

### `frontend/src/components/files/FileRow.tsx`
**詳細:** 関数/コンポーネント: handleTouchStart, handleContextMenu, handleTouchEnd, handleTouchMove, FileRow, handleCheckboxClick, isEditable 型定義/インターフェース: Props

### `frontend/src/components/files/FileToolbar.tsx`
**詳細:** コメント: * [今回追加] server.file.write 権限。false なら作成/アップロード系を非表示。 関数/コンポーネント: FileToolbar 型定義/インターフェース: Props

### `frontend/src/components/files/RenameModal.tsx`
**詳細:** 関数/コンポーネント: handleEsc, submit, RenameModal 型定義/インターフェース: Props

### `frontend/src/components/files/TransferModal.tsx`
**詳細:** コメント: * 転送種別 関数/コンポーネント: loadDestDir, breadcrumbs, names, TransferModal, handleStart, handleExecute, destDirs, res, destServer 型定義/インターフェース: Operation, ConflictStrategy, EligibleServer, Props

### `frontend/src/components/icons/JavaCupIcon.tsx`
**詳細:** 関数/コンポーネント: JavaCupIcon 型定義/インターフェース: JavaCupIconProps

### `frontend/src/components/import/ImportModal.tsx`
**詳細:** 関数/コンポーネント: patchField, onDrop, applyCreateResponse, handleError, selectSource, data, active, handler, t, v, entries, handleCommit, handleLocalSubmit, ImportModal, CompletedMessage, startUpload 型定義/インターフェース: FolderEntry, Props, が返った場合は, const, が判明した際にも連動, const

### `frontend/src/components/import/LocalServerDirectoryPicker.tsx`
**詳細:** 関数/コンポーネント: fetchDirectories, LocalServerDirectoryPicker, found, res 型定義/インターフェース: LocalDirectoryItem, Props

### `frontend/src/components/import/useImportSession.ts`
**詳細:** コメント: * セッション詳細 (GET /sessions/{id} 応答)。 関数/コンポーネント: data, clearPatchError, useImportSession, cancelSession, flushPatch, commitSession, tick, refresh, sendPatch, patchSession 型定義/インターフェース: ImportSessionState, UseImportSessionResult

### `frontend/src/components/layout/AppLayout.tsx`
**詳細:** コメント: [今回追加] 高危険操作の再認証モーダル (全認証済みページで共通利用)。 関数/コンポーネント: AppLayout, routerRef 型定義/インターフェース: AppLayoutProps

### `frontend/src/components/layout/Header.tsx`
**詳細:** コメント: [改修④] ユーザー設定ボタンを鍵アイコン (KeyRound) から UserCog に変更 関数/コンポーネント: Header, toggleTheme 型定義/インターフェース: HeaderProps

### `frontend/src/components/layout/Sidebar.tsx`
**詳細:** コメント: [第4回追加: 監査 Phase2] アラート運用メニューのアイコン 関数/コンポーネント: detail, toggleDark, timerRef, handler, visibleAdminItems, isNavItemActive, allHrefs, handleClick, NavigationOverlay, hasLongerMatch, renderSidebarContent, next, NavLink, handleNavStart, TaskBadge, handleThemeChange, Sidebar, visibleNavItems 型定義/インターフェース: NavItem

### `frontend/src/components/metrics/AdvancedChart.tsx`
**詳細:** コメント: * [第4回追加: 監査 Phase2 / 改修6] グラフ上のイベントマーカー。 関数/コンポーネント: bandsMap, active, AdvancedChart, chartData, label, def, allEvents, g, onUp, groups, axisOf 型定義/インターフェース: MetricUnit, SeriesDef, AdvancedPoint, ChartEvent, Props, をそのまま表示

### `frontend/src/components/metrics/AutoRefreshControl.tsx`
**詳細:** コメント: [TSK-04] データ遅延を実時間で追従させるための 1 秒ティック。 関数/コンポーネント: timer, AutoRefreshControl, delaySec 型定義/インターフェース: Props

### `frontend/src/components/metrics/BaselinePanel.tsx`
**詳細:** コメント: eslint-disable-next-line react-hooks/exhaustive-deps 関数/コンポーネント: cancelled, fmt, BaselinePanel

### `frontend/src/components/metrics/ChangeEventForm.tsx`
**詳細:** 関数/コンポーネント: submit, ChangeEventForm, TYPES

### `frontend/src/components/metrics/ComparePanel.tsx`
**詳細:** 関数/コンポーネント: rows, id, epochs, toggle, ComparePanel, fmtVal 型定義/インターフェース: MetricUnit, MetricKey, Props

### `frontend/src/components/metrics/CustomRangeForm.tsx`
**詳細:** 関数/コンポーネント: CustomRangeForm, apply, FUTURE_SKEW_MS 型定義/インターフェース: Props

### `frontend/src/components/metrics/ExportPanel.tsx`
**詳細:** 関数/コンポーネント: run, ExportPanel 型定義/インターフェース: ExportFormat, ExportState

### `frontend/src/components/metrics/ForecastCard.tsx`
**詳細:** コメント: [TSK-07] バックエンドが将来新しい status を返してもキーが生表示されないよう、 関数/コンポーネント: cancelled, ForecastCard

### `frontend/src/components/metrics/JvmWorldPanel.tsx`
**詳細:** コメント: * サーバー詳細パネル等での埋め込み時に高さを抑える 関数/コンポーネント: reasonText, hasGc, hasJvm, JvmWorldPanel, hasWorld, capOf, noteBox 型定義/インターフェース: Cap, Props

### `frontend/src/components/metrics/KpiCards.tsx`
**詳細:** コメント: * 表示する指標 (フィールド名, タイトルキー, フォーマッタ) 関数/コンポーネント: KpiCards, stat 型定義/インターフェース: Props

### `frontend/src/components/metrics/MetricsChart.tsx`
**詳細:** 関数/コンポーネント: hasData, MetricsChart 型定義/インターフェース: ChartPoint, Props

### `frontend/src/components/metrics/MetricsHeatmap.tsx`
**詳細:** コメント: 薄い青 → 濃い青 の単色スケール (色覚多様性に配慮し色相は変えない)。 関数/コンポーネント: hours, MetricsHeatmap, grid, cellColor, c 型定義/インターフェース: MetricUnit, Props

### `frontend/src/components/metrics/MetricsSummaryTable.tsx`
**詳細:** 関数/コンポーネント: stateLabel, missingLabel, cell, MetricsSummaryTable 型定義/インターフェース: Props

### `frontend/src/components/metrics/MissingDataDetailModal.tsx`
**詳細:** コメント: 指標別 実測/欠測の対象フィールド。 関数/コンポーネント: errorRows, MissingDataDetailModal, tpsNotMeasured, missingTimes, statusCounts, fieldRows 型定義/インターフェース: Props

### `frontend/src/components/metrics/PlayerAnalyticsCard.tsx`
**詳細:** 関数/コンポーネント: PlayerAnalyticsCard, item 型定義/インターフェース: Props

### `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx`
**詳細:** コメント: 設定読み込み (保持日数・ソルト更新日時の表示用。同意トグルは廃止) 関数/コンポーネント: fetchSettings, PlayerUniqueRepeatPanel, kpiBox, handleRotateSalt, res 型定義/インターフェース: Props

### `frontend/src/components/metrics/PrivacyConsentModal.tsx`
**詳細:** 関数/コンポーネント: PrivacyConsentModal, handleSubmit 型定義/インターフェース: Props

### `frontend/src/components/metrics/ReportButton.tsx`
**詳細:** コメント: 認証ヘッダ付きで取得するため fetch → Blob → object URL で開く。 関数/コンポーネント: ReportButton, openHtml, downloadPdf

### `frontend/src/components/metrics/SavedViewsBar.tsx`
**詳細:** 関数/コンポーネント: save, res, remove, SavedViewsBar

### `frontend/src/components/roles/RoleEditModal.tsx`
**詳細:** 関数/コンポーネント: grouped, alive, sortEntries, submit, renderSection, toggle, RoleEditModal 型定義/インターフェース: Props

### `frontend/src/components/scheduler/ExecutionControlEditor.tsx`
**詳細:** 関数/コンポーネント: set, ExecutionControlEditor, FieldLabel 型定義/インターフェース: Props, FlagDef

### `frontend/src/components/scheduler/NumberDraftInput.tsx`
**詳細:** コメント: * 親 state にある現在値 (number)。空欄編集中は外部からの上書きを抑制する 関数/コンポーネント: NumberDraftInput 型定義/インターフェース: Props

### `frontend/src/components/scheduler/SchedulerPreviewPanel.tsx`
**詳細:** コメント: * サーバー単位スケジューラでは false。未指定なら従来挙動 (グローバル版扱い)。 関数/コンポーネント: SchedulerPreviewPanel, res, run 型定義/インターフェース: NormalizedProfileConfig, SchedulerDefinitions, Props

### `frontend/src/components/scheduler/SchedulerProfileModal.tsx`
**詳細:** 関数/コンポーネント: submit, SchedulerProfileModal, isBlank, validateForSubmit 型定義/インターフェース: が空のままなら未選択エラー, Props, Tab, が未選択

### `frontend/src/components/scheduler/SchedulerScheduleTab.tsx`
**詳細:** 関数/コンポーネント: handleTimezoneChange, handleRunAtChange, jitterDraft, delayDraft, SchedulerScheduleTab, intervalDraft, FieldLabel, currentKindDef, setSched 型定義/インターフェース: CronPresetDef, NormalizedProfileConfig, ScheduleKindDef, Props

### `frontend/src/components/scheduler/SchedulerTaskList.tsx`
**詳細:** コメント: * /api/scheduler/definitions のタスク定義一覧 関数/コンポーネント: add, showEmptyHint, replace, remove, update, SchedulerTaskList, move 型定義/インターフェース: Props

### `frontend/src/components/scheduler/TargetsEditor.tsx`
**詳細:** 関数/コンポーネント: TargetsEditor, set, toggleServer 型定義/インターフェース: 等を簡易タグとして扱う, Props

### `frontend/src/components/scheduler/useNumberDraft.ts`
**詳細:** コメント: * 親 state にある現在値 (number) 関数/コンポーネント: parseNumber, useNumberDraft, normalized, setText, commit 型定義/インターフェース: UseNumberDraftOptions

### `frontend/src/components/scheduler/useSchedulerProfileForm.ts`
**詳細:** 関数/コンポーネント: data, presetOptions, buildSubmitPayload, run, safeJsonArray, update, taskMeta, useSchedulerProfileForm, updateConfig, discordTemplates, taskDefs, res, arr, taskCategories 型定義/インターフェース: DiscordCredentialSetSafe, DiscordTemplateDef, NormalizedProfileConfig, SchedulerDefinitions, SchedulerProfileLite, SchedulerTaskItem, TaskCommonMetaDefaults, SchedulerFormState

### `frontend/src/components/scheduler/conditions/ConditionGroupEditor.tsx`
**詳細:** 関数/コンポーネント: ConditionGroupEditor, removeChild, updateChild, addGroup, children, addLeaf 型定義/インターフェース: ConditionGroup, ConditionLeaf, ConditionNode, SchedulerDefinitions, Props

### `frontend/src/components/scheduler/conditions/ConditionModifierPanel.tsx`
**詳細:** 関数/コンポーネント: ConditionModifierPanel 型定義/インターフェース: Props

### `frontend/src/components/scheduler/conditions/ConditionRow.tsx`
**詳細:** 関数/コンポーネント: onKindChange, firstKind, update, ConditionRow, currentKindDef, currentCatDef, filteredOperators, k, operators, INPUT_CLS, categoryKinds, tOrEmpty 型定義/インターフェース: Props, as, as, as

### `frontend/src/components/scheduler/conditions/ConditionValueInput.tsx`
**詳細:** 関数/コンポーネント: ConditionValueInput, tOrEmpty 型定義/インターフェース: ごとに, Props, as

### `frontend/src/components/scheduler/cron/CronAdvancedMode.tsx`
**詳細:** 関数/コンポーネント: set, CronAdvancedMode 型定義/インターフェース: Props

### `frontend/src/components/scheduler/cron/CronBuilder.tsx`
**詳細:** 関数/コンポーネント: updateFromEasy, updateFromFields, run, CronBuilder, updateFromRaw, validation 型定義/インターフェース: CronFieldsState, CronPresetDef, Props

### `frontend/src/components/scheduler/cron/CronDirectInput.tsx`
**詳細:** 関数/コンポーネント: CronDirectInput 型定義/インターフェース: Props

### `frontend/src/components/scheduler/cron/CronEasyMode.tsx`
**詳細:** 関数/コンポーネント: CronEasyMode, apply, preset, applyDaily, applyMonthly, applyWeekly 型定義/インターフェース: Props

### `frontend/src/components/scheduler/cron/CronFieldEditor.tsx`
**詳細:** 関数/コンポーネント: items, CronFieldEditor, initialFor, labelOf, cur 型定義/インターフェース: Props

### `frontend/src/components/scheduler/execution/ExclusiveGroupPicker.tsx`
**詳細:** コメント: * 自由入力モード時の placeholder。 関数/コンポーネント: merged, handleSelect, ExclusiveGroupPicker 型定義/インターフェース: Props

### `frontend/src/components/scheduler/execution/TagSelector.tsx`
**詳細:** コメント: * 全候補フラット (後方互換 + 「現在選択中だが候補に無いもの」検出用) 関数/コンポーネント: list, commitFreeInput, selected, toggle, savedOnly, knownSet, TagSelector 型定義/インターフェース: Props, GroupRow

### `frontend/src/components/scheduler/execution/useExecutionCandidates.ts`
**詳細:** コメント: * ステータス系の固定タグ。type/index.ts の ServerStatus と整合させる。 関数/コンポーネント: data, ids, results, useExecutionCandidates, serverTagGroups, serverTags, run, extractGroups 型定義/インターフェース: から自動収集, ServerTagGroups, 由来, ExecutionCandidates, ServerLite

### `frontend/src/components/scheduler/tasks/TaskCommonMetaEditor.tsx`
**詳細:** 関数/コンポーネント: TaskCommonMetaEditor 型定義/インターフェース: Props

### `frontend/src/components/scheduler/tasks/TaskDynamicForm.tsx`
**詳細:** 関数/コンポーネント: lastInheritedRef, computeChannelIdHelper, TaskDynamicForm, cred, visibleFields, renderField, effectiveBackups, channelIdHelper, FieldRow, prevTemplateRef 型定義/インターフェース: Props, ChannelIdHelper, FieldRowProps

### `frontend/src/components/scheduler/tasks/TaskFieldInputs.tsx`
**詳細:** 関数/コンポーネント: IntInput, HeadersInput, remove, next, toggle, EmbedFieldsInput, ColorInput, normalizeHex, SchedulerProfileSelectInput, filtered, srv, BackupProfileSelectInput, TextareaInput, DiscordCredentialSelectInput, DateTimeInput, has, add, WeekdaysInput, setOne, ServerSelectInput, BoolInput, setPair, StringInput, EnumInput, SecretInput, tryTranslate, isSensitive, s, INPUT_CLS, TimeInput 型定義/インターフェース: BaseProps, ServerSelectProps, BackupSelectProps, DiscordCredSelectProps, SchedulerProfileSelectProps

### `frontend/src/components/scheduler/tasks/TaskItemEditor.tsx`
**詳細:** 関数/コンポーネント: TaskItemEditor, tasksForCat 型定義/インターフェース: から派生, が空のままカテゴリだけ選んでも値が保存されず, が変わった場合, Props, から派生したカテゴリ, が空, が変わった場合に追従する, が反映されたとき, が解決できているなら, が空, が選ばれていればそちらを優先, は無効になり得るので, と

### `frontend/src/components/security/AdminSessionsCard.tsx`
**詳細:** 関数/コンポーネント: load, alive, AdminSessionsCard, revoke, res, regionLabel 型定義/インターフェース: AdminSessionInfo, UserOption

### `frontend/src/components/security/MfaSetupCard.tsx`
**詳細:** コメント: [今回追加] ② MFA セットアップ用 QR コード表示コンポーネント 関数/コンポーネント: startSetup, toggleDismissed, MfaSetupCard, confirm, disable

### `frontend/src/components/security/QrCode.tsx`
**詳細:** コメント: 生成中のプレースホルダ (レイアウトのガタつき防止) 関数/コンポーネント: cancelled, QrCode

### `frontend/src/components/server/CreateServerModBedrockFields.tsx`
**詳細:** 関数/コンポーネント: visible, CreateServerModBedrockFields 型定義/インターフェース: Props

### `frontend/src/components/server/CreateServerModal.tsx`
**詳細:** 関数/コンポーネント: handleServerTypeChange, defaultVer, submit, isProxy, CreateServerModal, INPUT_CLS, cancelled, setMcVersion 型定義/インターフェース: CreateServerFormState, CreateServerModalProps

### `frontend/src/components/server/CreateServerVersionFields.tsx`
**詳細:** 関数/コンポーネント: renderSimpleVersionSelect, CreateServerVersionFields 型定義/インターフェース: Props

### `frontend/src/components/server/DownloadUrlPreview.tsx`
**詳細:** コメント: * MC バージョン（Velocity の場合は Velocity バージョン、BungeeCord の場合はビルド） 関数/コンポーネント: ready, timer, canRequestPreview, DownloadUrlPreview, res 型定義/インターフェース: DownloadUrlPreviewProps

### `frontend/src/components/server/McVersionSelector.tsx`
**詳細:** 関数/コンポーネント: loadVersions, McVersionSelector, effectiveSnapshots, updateSnapshots, displayOptions 型定義/インターフェース: McVersionItem, Props

### `frontend/src/components/server/ModSearchModal.tsx`
**詳細:** 関数/コンポーネント: data, toggleDep, ModSearchModal, file, confirmInstall, handleInstallClick, fetchDetails 型定義/インターフェース: ModSearchModalProps

### `frontend/src/components/server/MotdEditorModal.tsx`
**詳細:** コメント: * 初期値 (UI 内部表現: § 記法 + 実改行) 関数/コンポーネント: encoded, result, lineCount, MotdEditorModal, insertFormat, handleSave, formatIcon, applyInsert, errors, insertBreak, copyEncoded, insertColor 型定義/インターフェース: MotdEditorModalProps

### `frontend/src/components/server/MotdField.tsx`
**詳細:** コメント: * サーバー種別 ('bedrock' なら統合版扱い) 関数/コンポーネント: MotdField 型定義/インターフェース: MotdFieldProps

### `frontend/src/components/server/MotdPreview.tsx`
**詳細:** コメント: * UI 内部表現の MOTD (§ 記法 + 実改行) 関数/コンポーネント: MotdPreview, lines, obfuscateChar, segmentStyle 型定義/インターフェース: MotdPreviewProps

### `frontend/src/components/server/ServerBackupQuickPanel.tsx`
**詳細:** コメント: 修正: 全体設定のタイムゾーンを使って日付を表示する。 関数/コンポーネント: ServerBackupQuickPanel, hasProfiles, openModal, runProfile 型定義/インターフェース: Props

### `frontend/src/components/server/ServerCard.tsx`
**詳細:** コメント: [改修①-アイコン] アイコン描画を ServerIcon コンポーネントに集約。 関数/コンポーネント: stop, runningTask, start, ServerCard, forceKill, restart 型定義/インターフェース: Props, const, ではなく

### `frontend/src/components/server/ServerCategoryAppSelector.tsx`
**詳細:** コメント: * 現在選択されている server_type ('vanilla', 'paper', 等) 関数/コンポーネント: ServerCategoryAppSelector, handleCategoryChange 型定義/インターフェース: ServerCategoryAppSelectorProps, 変更コールバック, が変化した場合に第1段階カテゴリを連動

### `frontend/src/components/server/ServerIcon.tsx`
**詳細:** コメント: * 表示サイズ (px)。w/h ともこの値で正方形に描画する。 関数/コンポーネント: ServerIcon 型定義/インターフェース: Props

### `frontend/src/components/server/ServerMetricsPanel.tsx`
**詳細:** コメント: * 改修10: 読み込み中 / エラー / 権限不足を区別表示する 関数/コンポーネント: hasTps, ServerMetricsPanel 型定義/インターフェース: Props

### `frontend/src/components/server/ServerQuickLinks.tsx`
**詳細:** コメント: [今回改修] サーバー設定画面で登録された Dynmap/BlueMap の URL。 関数/コンポーネント: ServerQuickLinks, href, label, visibleLinks 型定義/インターフェース: Props

### `frontend/src/components/server/ServerTagManager.tsx`
**詳細:** コメント: * 自動生成タグ (server_type / status) — 表示専用 (削除不可)。 関数/コンポーネント: handleAdd, handleStartEdit, handleCancelEdit, handleConfirmEdit, ServerTagManager 型定義/インターフェース: Props

### `frontend/src/components/server/useCreateServerVersions.ts`
**詳細:** コメント: Forge / NeoForge / Fabric 関数/コンポーネント: fallback, installers, getDefaultVersionForType, initMc, visible, safeReleases, releases, useCreateServerVersions, res, filtered, firstStable 型定義/インターフェース: NeoForgeVersionItem, NeoForgeMeta, BuildChannelItem

### `frontend/src/components/server/useServerTags.ts`
**詳細:** コメント: * タグの新規追加 (重複・空文字は API 側でも弾くがクライアントでも一次チェック)。 関数/コンポーネント: normalize, create, useServerTags, reload, err, update, remove, prev, validate, res 型定義/インターフェース: UseServerTagsResult

### `frontend/src/components/server/useVersionBuildPair.ts`
**詳細:** 関数/コンポーネント: cancelled, useVersionBuildPair 型定義/インターフェース: UseVersionBuildPairOptions

### `frontend/src/components/server-scope/ServerScopeEditor.tsx`
**詳細:** コメント: * [今回改修] ロール単位のみ (ユーザー単位スコープは廃止)。 関数/コンポーネント: save, alive, getPayload, toggle, ServerScopeEditor, scope 型定義/インターフェース: Props, ServerScopeEditorHandle

### `frontend/src/components/users/CreateUserModal.tsx`
**詳細:** コメント: NOTE: `role` は API 互換のため名称維持 (UI 表示上は「アカウント種別」) 関数/コンポーネント: CreateUserModal, alive, submit, toggleRole, selectedPermKeys 型定義/インターフェース: Props

### `frontend/src/components/users/PasswordChangeModal.tsx`
**詳細:** コメント: [今回追加] 一般ユーザー本人による MFA 設定は本画面 (パスワード変更) からのみ行う (6.1)。 関数/コンポーネント: PasswordChangeModal, submit 型定義/インターフェース: Props

### `frontend/src/components/users/UserEditModal.tsx`
**詳細:** コメント: [今回追加] MFA 管理タブ (他ユーザーの運用区分 / 強制解除。ユーザー管理画面からのみ、6.2) 関数/コンポーネント: grantsSaveRef, alive, uroles, toggleRole, submit, UserEditModal, currentIds, handleCancel 型定義/インターフェース: Props

### `frontend/src/components/users/UserMfaPanel.tsx`
**詳細:** 関数/コンポーネント: load, forceReset, UserMfaPanel, savePolicy, res 型定義/インターフェース: MfaState

### `frontend/src/components/users/UserPermissionPanel.tsx`
**詳細:** コメント: * admin アカウントは常に全権限を保持するため、参照専用 (編集不可) にする。 関数/コンポーネント: load, sourceBadge, scopeLabel, stageAdd, originalCount, denySids, master, stageRemove, visibleGrants, dirty, rel, adds, unstageAdd, fmtDate, permLabel, mergedEffective, permLabelByKey, globalDeny, serverNameMap, UserPermissionPanel, FieldLabel, globalAllow, persistChanges, combined, remaining, allowSids 型定義/インターフェース: Props, ServerOption, PendingGrant

### `frontend/src/components/users/UserRoleSelector.tsx`
**詳細:** コメント: * [今回追加] true のとき全チェックボックスを操作不可にする (admin ユーザー用)。 関数/コンポーネント: UserRoleSelector 型定義/インターフェース: Props

### `frontend/src/components/users/UserSettingsModal.tsx`
**詳細:** コメント: 国旗付きリッチ言語セレクター (全体設定画面のデザインを共通化) 関数/コンポーネント: savePassword, applyLanguage, UserSettingsModal, renderPw

### `frontend/src/components/users/UserTable.tsx`
**詳細:** コメント: [今回修正] replace('_','-') は最初の 1 個しか置換しないため 関数/コンポーネント: canEditTarget, fmt, isSuper, UserTable 型定義/インターフェース: Props

### `frontend/src/contexts/AuthContext.tsx`
**詳細:** コメント: * [今回追加] MFA (TOTP) が有効か 関数/コンポーネント: refreshUser, login, t, hasGroupGrant, loginWithMfa, useAuth, logout, AuthProvider, hasPermission, grants, hasServerPermission, res 型定義/インターフェース: PermissionGrantBrief, AuthUser, AuthContextType

### `frontend/src/contexts/I18nContext.tsx`
**詳細:** コメント: * [F-151] バックエンドの辞書 API に到達できなかった場合 true。 関数/コンポーネント: data, watchdog, I18nProvider, detectBrowserLang, t, useI18n, onStorage, getFallback, fetchLang, markReady, getNestedValue, match, fetchLanguages, applyLang 型定義/インターフェース: I18nContextType

### `frontend/src/contexts/SettingsContext.tsx`
**詳細:** 関数/コンポーネント: formatDateTZ, useAppSettings, SettingsProvider, reload, patchSettings, res, getToken 型定義/インターフェース: AppSettings, SettingsContextType

### `frontend/src/contexts/i18nFallbacks.ts`
**詳細:** コメント: [今回追加: ライセンス画面 TSK-03] サイドバー「アプリについて」導線 型定義/インターフェース: LangData

### `frontend/src/hooks/useAutoSave.ts`
**詳細:** 関数/コンポーネント: timerRef, useAutoSave

### `frontend/src/hooks/useBackupHistory.ts`
**詳細:** コメント: * API を 1 度だけ叩き、 profiles / backups を最新に更新する。 関数/コンポーネント: onStarted, POLL_DURATION_AFTER_TASK_MS, stopPolling, useResolveProfileName, scheduleNextPoll, onCompleted, computePollInterval, isOtherProfileName, useBackupHistory 型定義/インターフェース: UseBackupHistoryResult

### `frontend/src/hooks/useEditorState.ts`
**詳細:** コメント: 初期ロード時にドラフトを復元 関数/コンポーネント: closeFile, toggleReadOnly, markSaved, existing, useEditorState, next, draftKey, updateContent, dirtyTabs, activeTab, parsedTabs 型定義/インターフェース: EditorTab

### `frontend/src/hooks/useFileManager.ts`
**詳細:** コメント: [Fix②] 初期値を true にすることで、最初の loadDir 完了前に 関数/コンポーネント: handleSort, loadDir, sortedItems, useFileManager 型定義/インターフェース: ViewMode, SortKey, SortDirection

### `frontend/src/hooks/useFileOperations.ts`
**詳細:** コメント: [F-002] 単体ファイルの直接ダウンロード: 短命・ワンタイムのチケットを発行してから 関数/コンポーネント: handleBatchExtract, handleBatchDelete, handleDownload, handlePaste, handleExtract, handleUpload, handleBatchCopy, useFileOperations, handleCompress, handleBatchMove, handleBatchDownload, handleRename 型定義/インターフェース: ClipboardState

### `frontend/src/hooks/useFileSelection.ts`
**詳細:** コメント: Shift+クリック: 範囲選択 関数/コンポーネント: selectAll, useFileSelection, clearSelection, toggleSelection

### `frontend/src/hooks/useFileTree.ts`
**詳細:** コメント: 既に開いている場合は閉じるだけ 関数/コンポーネント: useFileTree, toggleNode, loadRoot, updateTree, children, res, findNode 型定義/インターフェース: TreeNode

### `frontend/src/hooks/useMonacoTheme.ts`
**詳細:** コメント: Minecraftログ用カスタム言語の登録 (未登録の場合のみ) 関数/コンポーネント: active, isMonacoCancelation, registerMonacoCustomThemes, existingLangs, useMonacoTheme 型定義/インターフェース: Monaco

### `frontend/src/hooks/useServerPageTitle.ts`
**詳細:** コメント: 取得失敗時はページ名のみ表示 (従来動作と同等) 関数/コンポーネント: cancelled, useServerPageTitle, title

### `frontend/src/hooks/useVisualViewport.ts`
**詳細:** コメント: 初期設定 関数/コンポーネント: useVisualViewport, handleResize

### `frontend/src/lib/api.ts`
**詳細:** コメント: [F-104/F-105] フック外 (axios インターセプタ / 通知ポーラー) から 関数/コンポーネント: getApiBase, cookieOptions, isDocumentHidden, discordCredentialsApi, sftpApi, serverIconApi, isBackgroundNetworkError, javaApi, playerApi, backupApi, getWsBase, setAuthCookie, serverApi, viewsApi, roleApi, serverScopeApi, backupDestApi, pick, form, languageApi, groupApi, delegationApi, settingsApi, authApi, api, transferApi, discordApi, alertApi, resolveBuiltinMessage, notificationApi, SERVER_ICON_PATH_RE, consoleApi, serverTagApi, schedulerApi, reportsApi, res, clearAuthCookie, securityApi 型定義/インターフェース: LangData, AxiosRequestConfig, MetricsQueryParams

### `frontend/src/lib/appInfo.generated.json`
**詳細:** 設定ファイルまたはドキュメントファイルです。

### `frontend/src/lib/appInfo.ts`
**詳細:** 関数/コンポーネント: resolveLocalizedText, sanitize, matchedKey 型定義/インターフェース: CopyrightInfo, LicenseInfo, AppInfo

### `frontend/src/lib/archiveUtils.ts`
**詳細:** 関数/コンポーネント: isExtractableArchive, areAllExtractable

### `frontend/src/lib/authState.ts`
**詳細:** コメント: * OAuth ベースの保存先種別 関数/コンポーネント: nextActionHintKey, isSecretPresent, nowSec, nextActionHint, deriveAuthState, readCredentials, canBrowseDestination, isOAuthType, missing

### `frontend/src/lib/chartColors.ts`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `frontend/src/lib/createServerPayload.ts`
**詳細:** 関数/コンポーネント: buildCreateServerPayload 型定義/インターフェース: CreateServerFormState, const

### `frontend/src/lib/datetimeTz.ts`
**詳細:** コメント: * 壁時計時刻 (YYYY-MM-DDTHH:mm) を tz における瞬間の UTC ISO 文字列へ変換する。 関数/コンポーネント: wallTimeToUtcIso, formatEpochInTz, offsetAt, get

### `frontend/src/lib/designTokens.ts`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `frontend/src/lib/editorUtils.ts`
**詳細:** 関数/コンポーネント: getCharCount, detectLineEnding, getWordCount, getLineCount, getLanguageFromPath

### `frontend/src/lib/importUpload.ts`
**詳細:** コメント: * レジューム状態 (GET 応答の resume)。archive は次チャンク、folder は受信済み一覧。 クラス: UploadSourceChangedError 関数/コンポーネント: readBatch, uploadArchiveChunks, worker, files, digest, f, assertSourceUnchanged, collectPickerEntries, collectDropEntries, collectDirectoryEntry, normalizeRelPath, uploadFolderFiles, reader, sha256Hex, queue, buildFolderManifest, collectDroppedFiles 型定義/インターフェース: ImportResumeState, FolderEntry, FolderManifest, ArchiveUploadResult, FolderUploadResult

### `frontend/src/lib/logClassifier.ts`
**詳細:** クラス: CommonLogClassifier, BedrockLogClassifier, PaperLogClassifier, FabricLogClassifier, ForgeLogClassifier 関数/コンポーネント: getClassifier 型定義/インターフェース: ILogClassifier

### `frontend/src/lib/logger.ts`
**詳細:** 関数/コンポーネント: shouldOutputToConsole, logger, normalizeLogLevel, resolveApiBase, stringifyArg, dispatchToBackend, getConfiguredLogLevel, shouldSendWithDebounce, writeConsole, extractMessageAndStack, isErrorLike 型定義/インターフェース: LogLevel, LogLevelInput, ClientLogPayload

### `frontend/src/lib/metricsAnomaly.ts`
**詳細:** 関数/コンポーネント: mean, calculateBollingerBands, variance, extractAnomalyEvents 型定義/インターフェース: SensitivityLevel, BollingerBandData

### `frontend/src/lib/metricsFormat.ts`
**詳細:** コメント: * 秒数を「1日 2時間 3分」形式へ。0 秒は 0秒相当。 関数/コンポーネント: formatDuration, formatKbps, formatPercent, formatTps, formatByUnit, formatMb, formatMs, formatCount 型定義/インターフェース: MetricUnit

### `frontend/src/lib/motd.ts`
**詳細:** コメント: ────────────────────────────────────────────── 関数/コンポーネント: validateJavaMotd, escapeNonAscii, requiresUnicodeEscape, parseMotdToLines, lines, validateBedrockServerName, normalizeBedrockServerName, insertCodeAt, insertNewlineAt, encodeMotdForProperties, decodeMotdFromProperties 型定義/インターフェース: MotdColor, MotdFormat, MotdSegment, MotdStyle

### `frontend/src/lib/notificationStore.ts`
**詳細:** コメント: [TSK-04] アイドル間隔を 5000ms → 3000ms に短縮 (タスク反映遅延の改善。 関数/コンポーネント: getNotificationsSnapshot, pollOnce, dispatchCompletionEvents, wasRunning, currentInterval, refreshNotificationsNow, justCompleted, scheduleNext, subscribeNotifications, notificationsAreEqual, listeners, queuedImmediate, emit, startNotificationPolling

### `frontend/src/lib/permissions.ts`
**詳細:** コメント: * サーバーの閲覧 (一覧/詳細/アイコン/起動コマンドプレビュー) 関数/コンポーネント: isServerScopedPermission, isServerInScope 型定義/インターフェース: ServerPermissionKey

### `frontend/src/lib/reauth.ts`
**詳細:** コメント: * 再認証完了後に発行された再認証トークンを保持する (1 回の再試行で消費)。 関数/コンポーネント: isReauthRequired, setReauthToken, withReauth, completed, requestReauth, getReauthToken, cleanup, onCompleted, onCancelled

### `frontend/src/lib/schedulerUi.ts`
**詳細:** 関数/コンポーネント: buildSchedulerLastRunLabel, buildSchedulerTriggerSummary, schedulerTaskNeedsServer, schedulerTaskTypeOptions 型定義/インターフェース: Translator

### `frontend/src/lib/serverIcon.ts`
**詳細:** コメント: * 未知の server_type 用の汎用フォールバックアイコン。 関数/コンポーネント: revokeServerIconUrl, fetchServerIconUrl, getDefaultServerIcon 型定義/インターフェース: の場合, 用の汎用フォールバックアイコン, からデフォルトアイコンのパスを返す

### `frontend/src/lib/serverTypes.ts`
**詳細:** コメント: * 第1段階のサーバー種別 (カテゴリ) の順序付き一覧 関数/コンポーネント: getCategoryByServerType, getDefaultServerTypeForCategory, allowed, isProxyServerType, isServerType

### `frontend/src/lib/utils.ts`
**詳細:** コメント: [F-206] t 未指定時のフォールバック解決用 (日本語ハードコード廃止)。 関数/コンポーネント: detail, i, builtinLookup, formatBytes, langToBcp47, fb, tag, formatDateShort, extractErrorMessage, formatUptime, formatDate, cn 型定義/インターフェース: ClassValue, LangData

### `frontend/src/lib/scheduler/cron.ts`
**詳細:** コメント: 各フィールドが許容文字のみで構成されているか軽くチェック 関数/コンポーネント: buildField, parseCronToFields, fieldHumanText, dayName, ok, parseToken, parseField, validateCronSyntax, values, buildCronFromFields

### `frontend/src/lib/scheduler/datetimeLocal.ts`
**詳細:** コメント: * `schedule.timezone` が空でも必ず有効な IANA 名を返す。 関数/コンポーネント: formatIsoForDisplay, datetimeLocalToIso, reencodeIsoForTimezone, getZonedParts, getTimezoneOffsetMinutes, isoToDatetimeLocal, pad2, resolveEffectiveTimezone, formatOffset

### `frontend/src/lib/scheduler/defaults.ts`
**詳細:** コメント: [今回修正] 興吝モチベーション: 旧 UI では `value={interval_seconds || 60}` と 関数/コンポーネント: defaultCronField, newConditionGroup, defaultConditions, defaultTargets, defaultProfileConfig, newConditionLeaf, defaultCronFields, newId, defaultExecutionControl, defaultSchedule

### `frontend/src/lib/scheduler/describe.ts`
**詳細:** 関数/コンポーネント: describeExecution, isGroup, humanWeekdays, weekdayIndex, describeConditions, describeCronSchedule, applyModifiers, isAny, body, formatValue, pad2, describeSchedule, describeLeaf, tokens 型定義/インターフェース: Translator, DescribeScheduleOptions, as

### `frontend/src/lib/scheduler/discordTemplates.ts`
**詳細:** 関数/コンポーネント: findDiscordTemplate, applyDiscordTemplate, tryFill, list

### `frontend/src/lib/scheduler/index.ts`
**詳細:** このファイルには特定のクラスや関数の定義が見当たりません。

### `frontend/src/lib/scheduler/migrate.ts`
**詳細:** コメント: * UI から削除済みの条件 (cat, kind) リスト。 関数/コンポーネント: isObsoleteCondition, mergeWithDefaults, sanitizeConditionTree, serializeProfileConfig, migrateTriggerConfig, migrateLeafShape

### `frontend/src/lib/scheduler/taskDefinitions.ts`
**詳細:** コメント: * 既定の共通メタ (バックエンド未取得時のフォールバック)。 関数/コンポーネント: prunedParamsForDefs, visibleFields, params, isDisabledWhenSatisfied, categoryOfTask, migrateTaskArray, visibleFieldsForParams, newSchedulerTask, findTaskDefinition, splitBasicAdvanced, normalizeHeaders, prunedParams, tasksByCategory, isShowWhenSatisfied, findCategoryDef, normalizeWeekdays, normalizeEmbedFields, newTaskUid, resolveTaskType, serializeTaskArray, migrateSingleTask, applyTaskTypeChange 型定義/インターフェース: 名, 名のエイリアス

### `frontend/src/lib/scheduler/taskTypes.ts`
**詳細:** コメント: * 利用可能コンテキスト。サーバー単位画面 / 全体管理画面で使えるか。 型定義/インターフェース: TaskContext, TaskDanger, TaskFieldType, HeaderPair, EmbedFieldPair, ShowWhen, TaskFieldDef, TaskDefinition, TaskCategoryDef, TaskCommonMetaDefaults, SchedulerTaskItem, DiscordCredentialSetSafe, DiscordTemplateDef, SchedulerProfileLite

### `frontend/src/lib/scheduler/types.ts`
**詳細:** 型定義/インターフェース: CronFieldMode, CronFieldSpec, CronFieldsState, ScheduleKind, ScheduleSpec, ConditionLeaf, ConditionGroup, ConditionNode, ExecutionControl, TargetSelector, NormalizedProfileConfig, CategoryDef, ConditionValueType, ConditionKindDef, OperatorDef, CronPresetDef, ScheduleKindDef, SchedulerDefinitions, CronPreviewResult

### `frontend/src/types/index.ts`
**詳細:** コメント: [今回改修] allowed_servers (ユーザー個別スコープ) は廃止したため API から返却されない。 型定義/インターフェース: User, RoleBrief, Role, Permission, UserPermissionGrant, EffectivePermission, ServerCategory, ServerType, ServerStatus, DownloadPreview, BackupStorageType, BackupCompressionPreset, BackupDestinationAuthState, MinecraftServer, ServerStatusInfo, LaunchPreview, ServerTag, BackupTaskItem, BackupStorageTarget, BackupProfile, RestoreSourceKind, RestoreSourceUnavailableReason, RestoreSource, Backup, ScheduledTask, MetricCollectionStatus, MetricTpsStatus, MetricServerState, Metric, DailyUUTrendItem, PlayerAnalysis, PlayerDetailSettings, OrgSummaryItem, OrganizationSummary, HeatmapField, HeatmapCell, Heatmap, CompareSeries, CompareNormalize, MetricsCompareResponse, MetricsResponse, MetricAggregate, DataQuality, UptimeSummary, MetricsSummaryResponse, MetricCapability, MetricsCapabilities, ServerSummaryItem, SystemInfo, AuditLog, FileItem, TokenResponse, RemoteEntry, BrowseResult, ConnectionTestResult, ServerScope, Group, GroupMemberBrief, GroupRoleBrief, GroupPermissionGrant, DelegationRule, DelegationSummary, MetricBucketMetric, MetricBucket, BaselineWindow, BaselineCompare, ForecastPrediction, Forecast, SavedView, JavaRuntime

### `scripts/check_app_info_sync.py`
**詳細:** モジュールのドキュメント: check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター 主要な関数: main 依存モジュール: sys, tomllib, pathlib, json, typing, __future__

### `scripts/check_design.py`
**詳細:** モジュールのドキュメント: check_design.py — Sector-Tail デザイン一貫性リンター 主要な関数: is_allowed_line, is_allowed_file, main 依存モジュール: __future__, re, sys, pathlib

### `scripts/generate_code_tree.py`
**詳細:** 主要な関数: analyze_python_file, analyze_ts_file, main 依存モジュール: ast, re, os
