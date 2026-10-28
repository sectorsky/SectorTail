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
        CODE_TREE_en.md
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
        public/
            manifest.json
            images/
                README.md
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
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `CONTRIBUTING.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `DESIGN.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `LICENSE`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `README.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `fix_cloud.py`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数:** なし

### `fix_next_config.py`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **依存関係 (Imports):** re
- **クラス:** なし
- **関数:** なし

### `pyproject.toml`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `setup-termux.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `setup-ubuntu.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `setup-windows.ps1`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-termux-dev.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-termux-prod.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-termux.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-ubuntu-dev-concurrently.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-ubuntu-dev.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-ubuntu-prod.sh`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-windows-dev.bat`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `start-windows-prod.bat`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `backend/database.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** logging, os, core.config.settings, sqlalchemy.event, sqlalchemy.text, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, sqlalchemy.orm.DeclarativeBase, models, core.security.hash_password, models.User, sqlalchemy.select, services.permission_service
- **クラス:** Base
- **関数:** init_db, create_default_admin, create_default_roles_and_permissions, get_db, migrate_metrics_retention_days

### `backend/main.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** warnings, asyncio, logging, contextlib.asynccontextmanager, core.config.APP_VERSION, core.config.settings, core.logging.get_logger, core.logging.setup_logging, core.logging.unify_uvicorn_loggers, core.rate_limiter.limiter, database.create_default_admin, database.create_default_roles_and_permissions, database.init_db, database.migrate_metrics_retention_days, fastapi.FastAPI, fastapi.Request, fastapi.middleware.cors.CORSMiddleware, fastapi.responses.JSONResponse, routers.alerts, routers.audit, routers.auth, routers.backup, routers.console, routers.delegation, routers.discord_bot, routers.discord_credentials, routers.files, routers.groups, routers.import_local, routers.import_sessions, routers.java, routers.metrics, routers.metrics_admin, routers.metrics_export, routers.metrics_views, routers.notifications, routers.players, routers.reports, routers.roles, routers.scheduler, routers.security, routers.servers, routers.transfer, routers.users, routers.admin_logs.router, routers.i18n.router, routers.licenses.router, routers.mods.router, routers.server_mods.router, routers.server_mods_search.router, routers.server_mods_updates.router, routers.server_scope.router, routers.server_tags.router, routers.settings.router, routers.system.router, routers.tasks.router, routers.users_me.me_router, services.discord_service.DiscordService, services.metrics_retention.retention_cleanup_loop, services.metrics_service.MetricsCollector, services.scheduler_service.SchedulerService, services.sftp_service.sftp_router, slowapi._rate_limit_exceeded_handler, slowapi.errors.RateLimitExceeded, uvicorn.middleware.proxy_headers.ProxyHeadersMiddleware, database.AsyncSessionLocal, services.permission_service, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.update, services.alert_service.start_alert_engine, services.metrics_downsample.rollup_loop, services.grant_expiry_service.grant_expiry_loop, services.download_ticket_service, services.import_session_service, services.alert_service.stop_alert_engine, uvicorn, services.sftp_service.SFTPService, core.security.verify_password, database.AsyncSessionLocal, models.User, sqlalchemy.select, database.AsyncSessionLocal, models.User, services.mfa_service, sqlalchemy.select
- **クラス:** なし
- **関数:** lifespan, health_check, global_exception_handler

### `backend/models.py`
**概要:** データベースのORMモデル定義
- **Docstring:** SQLAlchemy データモデル定義。
- **依存関係 (Imports):** uuid, datetime.datetime, datetime.timezone, core.ids.new_uuid7, database.Base, sqlalchemy.BigInteger, sqlalchemy.Boolean, sqlalchemy.DateTime, sqlalchemy.Float, sqlalchemy.ForeignKey, sqlalchemy.Index, sqlalchemy.Integer, sqlalchemy.String, sqlalchemy.Text, sqlalchemy.UniqueConstraint, sqlalchemy.orm.Mapped, sqlalchemy.orm.mapped_column, sqlalchemy.orm.relationship
- **クラス:** User, Role, Permission, RolePermission, UserRole, MinecraftServer, ServerTag, DiscordCredentialSet, BackupProfile, Backup, SchedulerProfile, Notification, ScheduledTask, ServerMetric, AuditLog, RoleServerScope, UserPermissionGrant, AppSetting, Usergroup, GroupMember, GroupRole, GroupPermissionGrant, DelegationRule, OAuthClientSecret, UserSession, AlertRule, AlertIncident, AlertIncidentEntry, ServerMetricEvent, MetricRollup, SavedView, PlayerSessionHash, ImportSession, ImportTask
- **関数:** utcnow

### `backend/requirements-dev.txt`
**概要:** バックエンドのモジュール
- **種別:** その他のファイル

### `backend/requirements-termux.txt`
**概要:** バックエンドのモジュール
- **種別:** その他のファイル

### `backend/requirements.txt`
**概要:** バックエンドのモジュール
- **種別:** その他のファイル

### `backend/schemas.py`
**概要:** バックエンドのモジュール
- **Docstring:** Pydantic スキーマ定義。
- **依存関係 (Imports):** datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Literal, typing.Optional, pydantic.BaseModel, pydantic.ConfigDict, pydantic.Field, pydantic.computed_field, pydantic.field_serializer, pydantic.model_validator
- **クラス:** LoginRequest, TokenResponse, UserCreate, UserUpdate, RoleBrief, UserOut, PasswordChangeSelf, PasswordChangeAdmin, RoleServerScopeSet, RoleServerScopeOut, RoleCreate, RoleUpdate, RoleOut, PermissionOut, UserRoleAssign, ServerCreate, ServerUpdate, ServerOut, LaunchPreviewRequest, LaunchPreviewOut, DownloadPreviewRequest, DownloadPreviewOut, ServerTypeMetadataOut, ServerTypesCatalogOut, ServerTagCreate, ServerTagUpdate, ServerTagOut, ConsoleCommand, BackupCreate, BackupOut, BackupProfileCreate, BackupProfileOut, SchedulerProfileCreate, SchedulerProfileOut, SchedulerCronPreviewRequest, SchedulerProfilePreviewRequest, SchedulerExternalEvent, NotificationOut, TaskCreate, TaskOut, MetricOut, MetricsResponseOut, MetricAggregateOut, DataQualityOut, UptimeSummaryOut, MetricsSummaryOut, MetricCapability, MetricsCapabilitiesOut, ServerSummaryItemOut, DailyUUTrendItem, PlayerAnalysisOut, PlayerDetailSettingsIn, PlayerDetailSettingsOut, OrgSummaryItemOut, OrgSummaryOut, HeatmapCellOut, HeatmapOut, CompareSeriesOut, MetricsCompareOut, AuditLogOut, FileTransferRequest, TransferConflictCheckRequest, DiscordCredentialSetCreate, DiscordCredentialSetUpdate, DiscordCredentialSetInherit, DiscordCredentialSetOut, UserPermissionGrantSet, GroupCreate, GroupUpdate, GroupMemberBrief, GroupRoleBrief, GroupOut, GroupMembersSet, GroupRolesSet, GroupPermissionGrantSet, DelegationRuleCreate, DelegationRuleUpdate, DelegationRuleOut, UserPermissionGrantOut, MfaVerifyRequest, MfaBootstrapRequest, MfaConfirmRequest, MfaDismissRequest, MfaDisableRequest, MfaStatusOut, MfaSetupDismissedRequest, ReauthRequest, ReauthResponse, SessionOut, AdminSessionOut, MfaPolicySetRequest, MfaUserStateOut, AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertIncidentOut, AlertIncidentsResponse, AlertIncidentUpdateRequest, AlertIncidentEntryOut, AlertIncidentDetailOut, AlertCapabilitiesOut, AlertActionExecuteRequest, MetricEventOut, MetricsEventsResponse, MetricBucketMetricOut, MetricBucketOut, AggregateResponseOut, BaselineWindowOut, BaselineCompareOut, ForecastPredictionOut, ForecastOut, MetricChangeEventCreate, SavedViewCreate, SavedViewUpdate, SavedViewOut, AnomalyBandPointOut, AnomalyEventOut, AnomalyDetectionResponseOut, ImportErrorDetail, ImportSessionCreate, ImportSessionPatch, ImportSessionCommit, ImportLocalCreate, ImportLocalDirectoryItem, ImportLocalDirectoriesOut, ImportSessionOut
- **関数:** status

### `backend/core/__init__.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数:** なし

### `backend/core/config.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** Core configuration using pydantic-settings
- **依存関係 (Imports):** json, warnings, pathlib.Path, typing.Any, typing.ClassVar, typing.List, typing.Union, pydantic.BaseModel, pydantic.Field, pydantic.field_validator, pydantic_settings.BaseSettings, pydantic_settings.SettingsConfigDict
- **クラス:** CopyrightConfig, LocalizedText, LicenseSummary, LicenseConfig, AppInfoConfig, Settings
- **関数:** parse_cors, parse_database_url, parse_log_level, parse_log_dir, clamp_non_negative_log_ints, is_default_secret

### `backend/core/crypto.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** 小さな対称暗号ユーティリティ。
- **依存関係 (Imports):** __future__.annotations, base64, hashlib, json, logging, typing.Any, cryptography.fernet.Fernet, cryptography.fernet.InvalidToken, core.config.settings
- **クラス:** なし
- **関数:** encrypt_str, decrypt_str, encrypt_dict, decrypt_dict

### `backend/core/dependencies.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **依存関係 (Imports):** typing.Annotated, typing.Any, typing.Optional, database.get_db, fastapi.Depends, models.User, sqlalchemy.ext.asyncio.AsyncSession, core.security.get_current_user, core.security.oauth2_scheme, core.security.oauth2_scheme_optional, core.security.require_admin, core.security.require_reauth
- **クラス:** なし
- **関数:** なし

### `backend/core/i18n_helper.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** [TSK-BUG-C] i18n パラメタエスケープユーティリティ。
- **依存関係 (Imports):** __future__.annotations, urllib.parse.quote
- **クラス:** なし
- **関数:** なし

### `backend/core/ids.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。
- **依存関係 (Imports):** os, time, uuid
- **クラス:** なし
- **関数:** new_uuid7

### `backend/core/logging.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** SectorTail バックエンド共通ロギング設定 (責務別ディレクトリ分割・自動zip圧縮アーカイブ対応)。
- **依存関係 (Imports):** __future__.annotations, logging, os, re, shutil, sys, time, zipfile, datetime.date, datetime.datetime, datetime.timedelta, logging.handlers.RotatingFileHandler, pathlib.Path, typing.Any, typing.Optional, typing.Union, .config, core.config
- **クラス:** SensitiveDataFilter, CategoryFilter, MaskingFormatter, SafeRotatingFileHandler, DailyCategoryFileHandler, SectorTailLogger
- **関数:** resolve_log_level, classify_logger_category, ensure_log_directories, get_category_log_path, get_instance_log_path, mask_sensitive_text, archive_and_cleanup_logs, get_logger, log_fatal, fatal, unify_uvicorn_loggers, setup_logging, filter, __init__, filter, format, __init__, shouldRollover, doRollover, emit, __init__, emit

### `backend/core/platform_utils.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** プラットフォーム検出ユーティリティ
- **依存関係 (Imports):** __future__.annotations, os, platform, time, psutil, psutil
- **クラス:** なし
- **関数:** is_termux, is_windows, is_linux, psutil_disk_root, clamp_cpu_percent, cpu_percent_safe, process_cpu_percent_safe, termux_cpu_percent, termux_memory_info, termux_disk_usage

### `backend/core/rate_limiter.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** [F-021] slowapi Limiter の共有インスタンス。
- **依存関係 (Imports):** slowapi.Limiter, slowapi.util.get_remote_address
- **クラス:** なし
- **関数:** なし

### `backend/core/security.py`
**概要:** 設定、認証、ロギングなどの基盤機能
- **Docstring:** Security utilities: JWT, password hashing, RBAC.
- **依存関係 (Imports):** uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Callable, argon2.PasswordHasher, argon2.exceptions.InvalidHashError, argon2.exceptions.VerificationError, argon2.exceptions.VerifyMismatchError, fastapi.Depends, fastapi.Header, fastapi.HTTPException, fastapi.status, fastapi.security.OAuth2PasswordBearer, joserfc.jwt, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, joserfc.jwk.import_key, joserfc.jwt.JWTClaimsRegistry, core.config.settings, models.User, sqlalchemy.select, services.session_service, services.session_registry, database.get_db, services.mfa_service.REAUTH_SCOPE, database.get_db, services.permission_service, database.get_db, services.permission_service
- **クラス:** なし
- **関数:** decode_access_token, hash_password, verify_password, create_access_token, authenticate_token, get_current_user, require_admin, require_permission, require_reauth, require_server_permission

### `backend/routers/__init__.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** ルーターパッケージ。
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数:** なし

### `backend/routers/admin_logs.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Admin log download router — トラブルシューティング用の管理者限定ログ取得 API。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, re, shutil, tempfile, zipfile, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Iterator, typing.Literal, typing.Optional, core.config, core.dependencies.AdminUser, core.logging.get_category_log_path, core.logging.get_logger, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.status, fastapi.responses.StreamingResponse
- **クラス:** なし
- **関数:** resolve_safe_log_path, list_admin_logs, download_admin_logs

### `backend/routers/alerts.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [第4回追加: 監査 Phase2] アラートルール / インシデント / 通知能力 API。
- **依存関係 (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.AlertIncident, models.AlertIncidentEntry, models.AlertRule, models.AuditLog, models.MinecraftServer, models.User, schemas.AlertActionExecuteRequest, schemas.AlertCapabilitiesOut, schemas.AlertIncidentDetailOut, schemas.AlertIncidentEntryOut, schemas.AlertIncidentOut, schemas.AlertIncidentsResponse, schemas.AlertIncidentUpdateRequest, schemas.AlertRuleCreate, schemas.AlertRuleOut, schemas.AlertRuleUpdate, services.alert_engine, services.alert_notify, services.alert_service, services.audit_service, services.permission_service, services.audit_service.AuditAction, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** get_alert_capabilities, list_rules, create_rule, update_rule, delete_rule, toggle_rule, list_incidents, get_incident, update_incident, execute_incident_action

### `backend/routers/audit.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Audit log router
- **依存関係 (Imports):** typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, models.AuditLog, models.User, sqlalchemy.or_, sqlalchemy.select
- **クラス:** なし
- **関数:** list_audit_actions, list_audit_logs

### `backend/routers/auth.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Auth router
- **依存関係 (Imports):** datetime.datetime, datetime.timezone, core.dependencies.CurrentUser, core.dependencies.DbSession, core.rate_limiter.limiter, core.security.create_access_token, core.security.decode_access_token, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, fastapi.status, fastapi.security.OAuth2PasswordRequestForm, models.User, schemas.MfaBootstrapRequest, schemas.MfaDismissRequest, schemas.MfaVerifyRequest, schemas.RoleBrief, schemas.TokenResponse, services.audit_service, services.mfa_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** login, mfa_bootstrap, mfa_skip, mfa_dismiss, mfa_verify, me, logout

### `backend/routers/backup.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** バックアップ API ルーター。
- **依存関係 (Imports):** __future__.annotations, json, logging, os, shutil, tempfile, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Body, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.UploadFile, fastapi.responses.FileResponse, models.Backup, models.BackupProfile, models.MinecraftServer, models.Notification, models.User, schemas.BackupProfileCreate, services.backup_service, services.backup_archiver.calculate_hashes, services.backup_destinations.DESTINATION_TYPES, services.backup_destinations.SUPPORTED_TYPE_SET, services.backup_destinations.build_oauth_start, services.backup_destinations.exchange_oauth_callback, services.backup_destinations.find_target, services.backup_destinations.parse_targets_raw, services.backup_destinations.refresh_oauth, services.backup_destinations.reorder_targets, services.backup_state.is_job_running, services.backup_state.register_cancel_event, services.backup_state.request_cancel, services.notification_service.NotificationService, services.storage_service.StorageService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, services.alert_events, database.AsyncSessionLocal, models.BackupProfile, models.MinecraftServer, os, services.alert_events, database.AsyncSessionLocal, time
- **クラス:** なし
- **関数:** list_profiles, create_profile, update_profile, delete_profile, list_backups, check_backup_source, run_profile_backup, cancel_backup_job, get_server_status, preview_backup, restore_backup, delete_backup_endpoint, upload_backup, download_backup, list_destination_types, adhoc_test_connection, adhoc_browse, oauth_start, oauth_callback, oauth_refresh, list_destinations, reorder_destinations, test_destination, browse_destination, select_destination_root, upload_to_destination

### `backend/routers/console.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Console router — WebSocket コンソール / コマンド送信 / ログ取得。
- **依存関係 (Imports):** asyncio, json, logging, typing.Annotated, core.security.decode_access_token, core.security.require_server_permission, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.WebSocket, fastapi.WebSocketDisconnect, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, models.User, schemas.ConsoleCommand, services.permission_service, services.minecraft.MinecraftManager, sqlalchemy.select, collections.deque, pathlib.Path, models.MinecraftServer
- **クラス:** なし
- **関数:** console_ws, send_command, get_logs, clear_logs, send_logs

### `backend/routers/delegation.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Delegation router — 中間管理者への限定委任ルール管理。
- **依存関係 (Imports):** json, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.DelegationRule, models.User, schemas.DelegationRuleCreate, schemas.DelegationRuleOut, schemas.DelegationRuleUpdate, services.audit_service, services.session_registry, services.delegation_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.MinecraftServer, models.Permission, models.Role
- **クラス:** なし
- **関数:** list_rules, create_rule, update_rule, delete_rule, get_my_delegation

### `backend/routers/discord_bot.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化
- **依存関係 (Imports):** typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.AppSetting, models.MinecraftServer, models.User, services.i18n_helper, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** start_discord_bot, stop_discord_bot, send_notification, test_webhook, discord_status

### `backend/routers/discord_credentials.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Discord 資格情報セット API (第3回追加)。
- **依存関係 (Imports):** __future__.annotations, logging, typing.Annotated, typing.Any, typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, models.DiscordCredentialSet, schemas.DiscordCredentialSetCreate, schemas.DiscordCredentialSetInherit, schemas.DiscordCredentialSetUpdate, services.discord_credentials, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** list_global_credentials, create_global_credential, update_global_credential, delete_global_credential, inherit_global_credential, list_server_credentials, create_server_credential, update_server_credential, delete_server_credential, inherit_server_credential, list_for_task

### `backend/routers/files.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Files router - Web file manager
- **依存関係 (Imports):** os, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OptionalOauthToken, core.rate_limiter.limiter, core.security.authenticate_token, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.MinecraftServer, services.download_ticket_service, services.file_service, services.permission_service, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, fastapi.HTTPException
- **クラス:** なし
- **関数:** list_files, read_file, write_file, delete_file, move_file, copy_file, make_dir, upload_file, create_download_ticket, download_file, rename_file, compress_files, extract_file, batch_delete, batch_move, batch_copy, batch_download

### `backend/routers/groups.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Groups router — グループ管理 CRUD + メンバー / ロール / 個別権限。
- **依存関係 (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.MinecraftServer, models.Permission, models.Role, models.RolePermission, models.User, models.Usergroup, schemas.GroupCreate, schemas.GroupMembersSet, schemas.GroupOut, schemas.GroupPermissionGrantSet, schemas.GroupRolesSet, schemas.GroupUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload
- **クラス:** なし
- **関数:** list_groups, get_group, create_group, update_group, delete_group, set_group_members, set_group_roles, list_group_permission_grants, upsert_group_permission_grant, delete_group_permission_grant, upsert_group_grant

### `backend/routers/i18n.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** 言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。
- **依存関係 (Imports):** __future__.annotations, json, logging, os, re, tempfile, pathlib.Path, typing.Any, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.UploadFile, fastapi.responses.FileResponse, fastapi.responses.JSONResponse, services.i18n_helper
- **クラス:** なし
- **関数:** canonicalize_code, list_languages, get_language, download_language, upload_language, delete_language

### `backend/routers/import_local.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。
- **依存関係 (Imports):** __future__.annotations, json, logging, os, pathlib.Path, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.DbSession, core.ids.new_uuid7, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.ImportSession, models.MinecraftServer, models.User, schemas.ImportLocalDirectoriesOut, services.import_session_service, services.import_engine.minecraft_detect.ALLOWED_SERVER_TYPES, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** import_local, list_local_directories

### `backend/routers/import_sessions.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Optional, core.config.settings, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.Request, models.ImportSession, models.ImportTask, models.User, schemas.ImportSessionCommit, schemas.ImportSessionCreate, schemas.ImportSessionOut, schemas.ImportSessionPatch, services.import_session_service, services.import_upload_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** create_import_session, patch_import_session, get_import_session, list_import_sessions, delete_import_session, upload_import_chunk, commit_import_session

### `backend/routers/java.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Java management router
- **依存関係 (Imports):** core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, services.java_manager.delete_java, services.java_manager.download_java, services.java_manager.get_java_major_from_identifier, services.java_manager.get_java_usage_counts, services.java_manager.get_required_java, services.java_manager.list_installed_javas, os, core.config.settings
- **クラス:** なし
- **関数:** installed_javas, download_java_version, remove_java_version, required_java

### `backend/routers/licenses.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** サードパーティライセンス配信 API (公開・読み取り専用)。
- **依存関係 (Imports):** __future__.annotations, hashlib, json, logging, pathlib.Path, typing.Annotated, typing.Any, core.config.APP_INFO, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Response
- **クラス:** なし
- **関数:** get_summary, get_meta, get_node_detail, get_python_detail

### `backend/routers/metrics.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Metrics router
- **依存関係 (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.ServerMetric, models.User, schemas.AnomalyBandPointOut, schemas.AnomalyDetectionResponseOut, schemas.AnomalyEventOut, schemas.CompareSeriesOut, schemas.HeatmapOut, schemas.MetricOut, schemas.MetricsCapabilitiesOut, schemas.MetricsCompareOut, schemas.MetricsEventsResponse, schemas.MetricsResponseOut, schemas.MetricsSummaryOut, schemas.OrgSummaryItemOut, schemas.OrgSummaryOut, schemas.PlayerAnalysisOut, schemas.PlayerDetailSettingsIn, schemas.PlayerDetailSettingsOut, schemas.ServerSummaryItemOut, services.audit_service, services.metrics_analysis, services.metrics_anomaly, services.metrics_heatmap, services.metrics_player_analysis, services.player_presence, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_int, services.metrics_permissions.filter_metrics_readable, services.metrics_probe.edition_capabilities, sqlalchemy.extract, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service, services.minecraft.MinecraftManager, services.metrics_service.resolve_jmx_url, services.metrics_service.resolve_rcon_config, services.metrics_probe.jcmd_local_available, services.minecraft.MinecraftManager, models.AuditLog, models.ServerMetricEvent, services.alert_events.EVT_AUDIT, services.alert_events.serialize_event, sqlalchemy.and_, sqlalchemy.or_, base64, base64
- **クラス:** なし
- **関数:** validate_metrics_query, validate_summary_query, validate_custom_range, get_all_server_summaries, get_organization_summary, get_platform_capabilities, get_metrics_summary, get_server_capabilities, compare_metrics, get_metrics_heatmap, get_player_analysis, get_player_analysis_settings, update_player_analysis_settings, rotate_player_salt, get_metric_events, get_metrics, get_server_anomalies

### `backend/routers/metrics_admin.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Request, models.MetricRollup, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_retention, services.metrics_retention_policy, services.privacy_service, services.permission_service, services.app_settings_helper.get_app_setting_int, sqlalchemy.func, sqlalchemy.select
- **クラス:** なし
- **関数:** get_org_summary, get_retention_policy, run_retention_now, get_privacy_policy

### `backend/routers/metrics_export.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8] メトリクス拡張 API。
- **依存関係 (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.rate_limiter.limiter, core.security.require_server_permission, database.get_db, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.responses.StreamingResponse, models.MinecraftServer, models.ServerMetric, models.ServerMetricEvent, schemas.AggregateResponseOut, schemas.BaselineCompareOut, schemas.BaselineWindowOut, schemas.ForecastOut, schemas.ForecastPredictionOut, schemas.MetricAggregateOut, schemas.MetricBucketOut, schemas.MetricChangeEventCreate, schemas.MetricEventOut, services.alert_events, services.audit_service, services.metrics_forecast, services.app_settings_helper.get_app_setting_int, services.export_limiter.DEFAULT_MAX_CONCURRENT, services.export_limiter.export_concurrency, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.GRANULARITY_SECONDS, services.metrics_aggregation.MAX_BUCKETS, services.metrics_aggregation.TooManyBucketsError, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.validate_range_granularity, services.metrics_baseline.BASELINE_PRESETS, services.metrics_baseline.compare_windows, services.metrics_baseline.resolve_baseline_window, services.metrics_export.EXPORT_METRIC_FIELDS, services.metrics_export.ExportTracker, services.metrics_export.build_export_filename, services.metrics_export.generate_metrics_excel, services.metrics_export.iter_json_rows, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, starlette.background.BackgroundTask, services.alert_events.serialize_event, zoneinfo.ZoneInfo, database.AsyncSessionLocal, fastapi.Response, models.AlertIncident, models.ServerMetricEvent, services.metrics_report, csv, io, services.metrics_export.csv_columns, services.metrics_export.iter_csv_rows, csv, io, services.metrics_export.csv_columns
- **クラス:** なし
- **関数:** export_metrics, get_aggregate, get_baseline, get_forecast, create_change_event

### `backend/routers/metrics_views.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。
- **依存関係 (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, models.SavedView, schemas.SavedViewCreate, schemas.SavedViewOut, schemas.SavedViewUpdate, services.audit_service, services.permission_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.User
- **クラス:** なし
- **関数:** list_views, create_view, update_view, delete_view

### `backend/routers/mods.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Modrinth & CurseForge mod/plugin downloader router
- **依存関係 (Imports):** logging, os, typing.Annotated, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.path_safety.safe_join, sqlalchemy.select, services.alert_events, services.task_manager.TaskManager, services.task_manager.TaskManager, services.alert_events, services.task_manager.TaskManager
- **クラス:** なし
- **関数:** modrinth_search, modrinth_versions, modrinth_install, curseforge_search, curseforge_install, curseforge_files

### `backend/routers/notifications.py`
**概要:** APIエンドポイントのルーティング定義
- **依存関係 (Imports):** csv, io, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.responses.StreamingResponse, models.Notification, models.User, schemas.NotificationOut, services.i18n_helper.translate, sqlalchemy.desc, sqlalchemy.or_, sqlalchemy.select, models.ImportSession, services.import_session_service.compute_session_progress
- **クラス:** なし
- **関数:** list_notifications, export_notifications

### `backend/routers/players.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Players router - whitelist / ban / op / kick management
- **依存関係 (Imports):** json, os, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.MinecraftServer, models.User, services.player_files_service, services.minecraft.MinecraftManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** online_players, get_whitelist, whitelist_add, whitelist_remove, get_banned, ban_player, unban_player, op_player, deop_player, kick_player

### `backend/routers/reports.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。
- **依存関係 (Imports):** __future__.annotations, typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.Response, fastapi.responses.HTMLResponse, models.AlertIncident, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_report, services.app_settings_helper.get_app_setting_int, services.metrics_export.sanitize_filename_part, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, zoneinfo.ZoneInfo
- **クラス:** なし
- **関数:** get_report, get_report_pdf, get_direct_daily_pdf, get_direct_weekly_pdf

### `backend/routers/roles.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Roles router — ロール管理 CRUD + permission key 一覧。
- **依存関係 (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupRole, models.MinecraftServer, models.Role, models.User, models.UserRole, schemas.PermissionOut, schemas.RoleCreate, schemas.RoleOut, schemas.RoleServerScopeOut, schemas.RoleServerScopeSet, schemas.RoleUpdate, services.audit_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission
- **クラス:** なし
- **関数:** list_all_permissions, list_roles, get_role, create_role, update_role, delete_role, get_role_server_scope, set_role_server_scope

### `backend/routers/scheduler.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** スケジューラ API ルーター。
- **依存関係 (Imports):** __future__.annotations, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.SchedulerProfile, models.User, schemas.SchedulerCronPreviewRequest, schemas.SchedulerExternalEvent, schemas.SchedulerProfileCreate, schemas.SchedulerProfileOut, schemas.SchedulerProfilePreviewRequest, services.permission_service, services.scheduler_engine.build_cron_from_fields, services.scheduler_engine.describe_conditions, services.scheduler_engine.describe_execution_control, services.scheduler_engine.describe_schedule, services.scheduler_engine.next_runs_for_schedule, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.parse_cron_to_fields, services.scheduler_engine.validate_cron, services.scheduler_engine.definitions.get_definitions, services.scheduler_engine.discord_templates.DISCORD_TEMPLATES, services.scheduler_engine.models.ScheduleSpec, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.task_definitions.get_all_tasks, services.scheduler_engine.task_definitions.get_task_categories, services.scheduler_engine.task_normalize.DEFAULT_META, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** list_profiles, create_profile, update_profile, delete_profile, toggle_profile, run_now, get_scheduler_definitions, preview_cron, preview_profile, push_external_event

### `backend/routers/security.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [今回追加] セキュリティ router — MFA / 再認証 / セッション管理。
- **依存関係 (Imports):** typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OauthToken, core.security.decode_access_token, core.security.require_admin, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.User, schemas.AdminSessionOut, schemas.MfaConfirmRequest, schemas.MfaDisableRequest, schemas.MfaSetupDismissedRequest, schemas.MfaStatusOut, schemas.ReauthRequest, schemas.ReauthResponse, schemas.SessionOut, services.audit_service, services.mfa_service, services.session_registry, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.security_notification_service
- **クラス:** なし
- **関数:** mfa_status, mfa_setup_dismissed, mfa_setup, mfa_confirm, mfa_disable, reauth, list_my_sessions, list_all_sessions, admin_revoke_user_session, revoke_my_session, revoke_other_sessions

### `backend/routers/server_mods.py`
**概要:** APIエンドポイントのルーティング定義
- **依存関係 (Imports):** logging, os, shutil, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.UploadFile, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select
- **クラス:** なし
- **関数:** list_server_mods, enable_server_mod, disable_server_mod, delete_server_mod, upload_server_mod

### `backend/routers/server_mods_search.py`
**概要:** APIエンドポイントのルーティング定義
- **依存関係 (Imports):** logging, os, typing.Annotated, typing.List, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.task_manager.TaskManager, services.task_manager.TaskManager
- **クラス:** なし
- **関数:** get_modrinth_loaders, get_modrinth_project_type, get_curseforge_modloader_type, get_curseforge_class_id, search_mods, get_mod_details, resolve_dependencies, install_mod

### `backend/routers/server_mods_updates.py`
**概要:** APIエンドポイントのルーティング定義
- **依存関係 (Imports):** hashlib, logging, os, typing.Annotated, typing.Dict, httpx, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.modpack_worker.run_modpack_install, services.task_manager.TaskManager, re
- **クラス:** なし
- **関数:** check_server_mods_updates, update_server_mod, install_server_modpack, rollback_server_mod, get_config_candidates, bulk_action_server_mods

### `backend/routers/server_scope.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Server scope router — サーバー単位アクセス制御の補助 API。
- **依存関係 (Imports):** core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, services.permission_service
- **クラス:** なし
- **関数:** get_my_server_scope

### `backend/routers/server_tags.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** サーバー単位のユーザー定義タグ CRUD API。
- **依存関係 (Imports):** __future__.annotations, logging, re, typing.List, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.MinecraftServer, models.ServerTag, schemas.ServerTagCreate, schemas.ServerTagOut, schemas.ServerTagUpdate, sqlalchemy.select, sqlalchemy.exc.IntegrityError, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** list_all_user_tags, list_server_tags, create_server_tag, update_server_tag, delete_server_tag

### `backend/routers/servers.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Servers router — 全面修正版
- **依存関係 (Imports):** asyncio, glob, os, platform, re, shutil, stat, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, httpx, psutil, core.config.settings, core.crypto.encrypt_str, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.i18n_helper._i18n_param, core.logging.get_logger, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.AuditLog, models.MinecraftServer, models.User, schemas.DownloadPreviewOut, schemas.DownloadPreviewRequest, schemas.LaunchPreviewOut, schemas.LaunchPreviewRequest, schemas.ServerCreate, schemas.ServerOut, schemas.ServerTypeMetadataOut, schemas.ServerTypesCatalogOut, schemas.ServerUpdate, services.alert_events, services.permission_service, services.security_notification_service, services.server_notification_service, services.java_manager.ensure_java, services.java_manager.resolve_java_for_server, services.java_manager.resolve_java_path_for_version, services.launch_command._bedrock_default_exe, services.launch_command.build_launch_preview, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.neoforge_version.derive_mc_version, services.neoforge_version.mc_version_sort_key, services.server_download.ALLOWED_SERVER_TYPES, services.server_download.SERVER_CATEGORIES, services.server_download.SERVER_CATEGORY_MAP, services.server_download.SERVER_TYPE_LABELS, services.server_download.SERVER_TYPES_BY_CATEGORY, services.server_download.InvalidDownloadRequestError, services.server_download.VersionNotFoundError, services.server_download._download_jar_for_server, services.server_download._fetch_bedrock_latest_version, services.server_download.default_jar_filename_for_type, services.server_download.extract_filename_from_resolved_url, services.server_download.fetch_bungeecord_versions, services.server_download.fetch_folia_builds, services.server_download.fetch_folia_versions, services.server_download.fetch_paper_builds, services.server_download.fetch_paper_versions, services.server_download.fetch_purpur_builds, services.server_download.fetch_purpur_versions, services.server_download.fetch_velocity_builds, services.server_download.fetch_velocity_versions, services.server_download.fetch_youer_builds, services.server_download.fetch_youer_versions, services.server_download.get_server_category, services.server_download.resolve_download_url, services.server_properties.encode_java_motd_for_properties, services.server_properties.normalize_bedrock_server_name, services.server_properties.read_server_properties_max_players, services.server_properties.sync_properties_to_db, services.server_properties.sync_server_properties, services.task_manager.TaskManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, platform, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, models.ImportSession, models.MetricRollup, models.Notification, models.PlayerSessionHash, models.ServerMetric, models.ServerMetricEvent, sqlalchemy.delete, sqlalchemy.update, services.player_presence, secrets, core.platform_utils.is_termux, xml.etree.ElementTree, xml.etree.ElementTree, core.platform_utils.is_termux, io, PIL.Image, re, urllib.parse.quote, urllib.parse.quote, re
- **クラス:** _ServerShim
- **関数:** get_mc_versions, get_paper_versions, get_paper_builds, get_forge_versions, get_neoforge_versions, get_fabric_versions, get_server_types_catalog, get_purpur_versions, get_purpur_builds, get_folia_versions, get_folia_builds, get_velocity_versions, get_velocity_builds, get_bungeecord_versions, get_youer_versions, get_youer_builds, get_bedrock_latest_version, get_download_preview, post_download_preview, system_info, list_servers, create_server, get_server, get_server_icon, upload_server_icon, delete_server_icon, update_server, launch_preview, delete_server, download_jar, start_server, stop_server, restart_server, regenerate_rcon_password, force_kill_server, accept_eula, server_status, broadcast, import_from_zip_legacy_removed, import_folder_start_legacy_removed, import_folder_upload_legacy_removed, import_folder_finalize_legacy_removed, import_from_directory_legacy_removed, import_from_orphan_legacy_removed, list_import_orphans_legacy_removed, __init__

### `backend/routers/settings.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新
- **依存関係 (Imports):** re, datetime.datetime, typing.Annotated, pytz, core.config.settings, core.crypto.encrypt_str, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.AppSetting, models.User, services.app_settings_helper.invalidate_app_settings_cache, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.oauth_client_store, services.oauth_client_store, services.oauth_client_store, services.webhook_guard
- **クラス:** なし
- **関数:** get_all_settings, update_settings, list_oauth_clients, upsert_oauth_client, delete_oauth_client, get_env_settings, list_timezones

### `backend/routers/system.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** System router — フロントエンドからのクライアントエラーログ集約 API。
- **依存関係 (Imports):** __future__.annotations, json, logging, re, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, typing.Union, core.logging.LOG_LEVEL_MAP, core.logging.get_logger, core.logging.resolve_log_level, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, fastapi.status, pydantic.BaseModel, pydantic.Field, pydantic.ValidationError, pydantic.field_validator
- **クラス:** ClientLogPayload
- **関数:** ingest_client_log, validate_level, validate_message, truncate_stack, truncate_url, normalize_timestamp

### `backend/routers/tasks.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** タスク進捗 API
- **依存関係 (Imports):** core.dependencies.CurrentUser, fastapi.APIRouter, services.task_manager.TaskManager
- **クラス:** なし
- **関数:** list_tasks

### `backend/routers/transfer.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** Server-to-Server file transfer router
- **依存関係 (Imports):** os, urllib.parse.quote, core.dependencies.CurrentUser, core.dependencies.DbSession, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.HTTPException, models.MinecraftServer, models.User, schemas.FileTransferRequest, schemas.TransferConflictCheckRequest, services.file_service, services.transfer_service, services.permission_service, services.audit_service.AuditAction, services.audit_service.record, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** list_eligible_destination_servers, check_conflicts, transfer_files

### `backend/routers/users.py`
**概要:** APIエンドポイントのルーティング定義
- **依存関係 (Imports):** typing.Any, typing.List, typing.Optional, core.security.hash_password, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.Permission, models.Role, models.User, models.UserRole, schemas.MfaPolicySetRequest, schemas.MfaUserStateOut, schemas.PasswordChangeAdmin, schemas.RoleBrief, schemas.UserCreate, schemas.UserOut, schemas.UserPermissionGrantOut, schemas.UserPermissionGrantSet, schemas.UserRoleAssign, schemas.UserUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, services.session_service, services.user_service, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, typing.Annotated, core.dependencies.DbSession, core.dependencies.ReauthDep, services.privacy_service
- **クラス:** なし
- **関数:** list_users, create_user, update_user, admin_reset_password, delete_user, get_user_roles, set_user_roles, list_user_permission_grants, upsert_user_permission_grant, delete_user_permission_grant, get_user_mfa_state, set_user_mfa_policy, force_reset_user_mfa, get_user_effective_permissions

### `backend/routers/users_me.py`
**概要:** APIエンドポイントのルーティング定義
- **Docstring:** [今回拡張] Users router — 実運用向けユーザー管理基盤。
- **依存関係 (Imports):** re, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.hash_password, core.security.verify_password, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.User, schemas.PasswordChangeSelf, schemas.RoleBrief, schemas.UserOut, services.permission_service, services.session_service, services.user_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, pathlib.Path
- **クラス:** なし
- **関数:** update_my_language, list_my_permission_grants, get_my_effective_permissions, change_my_password, export_my_data

### `backend/services/__init__.py`
**概要:** ビジネスロジック・コア機能の実装
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数:** なし

### `backend/services/alert_engine.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1, 2, 3] アラート閾値評価の純粋関数群。
- **依存関係 (Imports):** __future__.annotations, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Tuple, services.metrics_anomaly.evaluate_statistical_anomalies
- **クラス:** なし
- **関数:** compare, default_direction, default_recover_threshold, evaluate_samples

### `backend/services/alert_events.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, time, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, models.ServerMetricEvent, sqlalchemy.exc.IntegrityError, services.audit_service.sanitize_detail
- **クラス:** なし
- **関数:** emit_event, emit_event_bg, serialize_event

### `backend/services/alert_notify.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, smtplib, email.message.EmailMessage, typing.Any, typing.Dict, typing.List, typing.Optional, urllib.parse.urlparse, httpx, services.app_settings_helper.get_app_setting, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, core.crypto.decrypt_str, pathlib.Path, database.AsyncSessionLocal, services.notification_service.NotificationService, services.webhook_guard
- **クラス:** なし
- **関数:** mask_url, available_channels, build_notification_text, deliver

### `backend/services/alert_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1-3, 5, 7, 8] アラート評価エンジン (常駐タスク)。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, services.alert_notify.ALL_CHANNELS, models.ServerMetric, sqlalchemy.select, services.alert_notify, services.alert_engine.METRIC_DEFS, models.AlertIncidentEntry, services.minecraft.MinecraftManager, models.AlertIncident, sqlalchemy.select, services.alert_engine, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.minecraft.MinecraftManager, database.AsyncSessionLocal, models.AlertRule, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.app_settings_helper.get_app_setting_int, services.minecraft.MinecraftManager, database.AsyncSessionLocal, services.notification_service.NotificationService, models.MetricRollup, services.metrics_anomaly, database.AsyncSessionLocal, models.BackupProfile, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, services.alert_notify._fmt, services.alert_notify._load_templates
- **クラス:** なし
- **関数:** is_valid_transition, parse_rule_channels, parse_rule_action, schedule_allows, run_evaluation_cycle, start_alert_engine, stop_alert_engine, execute_approved_action

### `backend/services/app_settings_helper.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。
- **依存関係 (Imports):** __future__.annotations, logging, time, typing.Optional, core.config.settings, database.AsyncSessionLocal, models.AppSetting, sqlalchemy.select
- **クラス:** なし
- **関数:** invalidate_app_settings_cache, get_app_setting, get_app_setting_int, get_app_setting_bool

### `backend/services/audit_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] 監査ログ記録サービス (一元化)。
- **依存関係 (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, fastapi.Request, sqlalchemy.ext.asyncio.AsyncSession, models.AuditLog, models.User, core.logging.get_logger
- **クラス:** AuditAction, AuditLog
- **関数:** client_ip, sanitize_detail, record, __init__

### `backend/services/backup_archiver.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップアーカイバ。
- **依存関係 (Imports):** hashlib, os, tarfile, zipfile, pathlib.Path, typing.Callable, typing.Iterable, typing.List, typing.Optional, typing.Tuple, services.sevenzip
- **クラス:** なし
- **関数:** preset_to_level, resolve_level, collect_backup_items, create_archive, calculate_hashes, verify_archive_integrity, verify_archive_contents

### `backend/services/backup_destinations.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップ保存先に関するサービス関数。
- **依存関係 (Imports):** __future__.annotations, json, secrets, time, typing.Any, urllib.parse.urlencode, httpx, services.storage.SUPPORTED_TYPES, services.oauth_client_store, services.oauth_client_store
- **クラス:** なし
- **関数:** build_oauth_start, exchange_oauth_callback, refresh_oauth, parse_targets_raw, find_target, reorder_targets

### `backend/services/backup_existence.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップアーカイブの「保存先存在チェック」ヘルパー。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, os, stat, dataclasses.dataclass, typing.Any, typing.Optional, httpx, httpx, httpx, asyncssh, boto3, botocore.exceptions.ClientError, ftplib.FTP, ftplib.FTP_TLS, ftplib.error_perm, smbclient
- **クラス:** ExistenceResult
- **関数:** check_source_existence, check_sources_existence, to_dict

### `backend/services/backup_history.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップ履歴・リストア候補生成サービス。
- **依存関係 (Imports):** __future__.annotations, logging, os, datetime.datetime, datetime.timezone, typing.Any, sqlalchemy.select, services.backup_existence.ExistenceResult, services.backup_existence.check_source_existence, services.backup_existence.check_sources_existence, services.storage_service.StorageService, models.Backup, models.BackupProfile
- **クラス:** なし
- **関数:** list_backups, refresh_source_existence

### `backend/services/backup_restore.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップリストア処理。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, os, shutil, tempfile, typing.Any, typing.Optional, services.sevenzip, services.backup_state.get_lock, services.minecraft.MinecraftManager, services.notification_service.NotificationService, services.path_safety.validate_archive_members, boto3, httpx, httpx, json, httpx, ftplib.FTP, ftplib.FTP_TLS, asyncssh, smbclient, zipfile, tarfile, zipfile, tarfile, services.server_properties.read_server_properties_port, services.path_safety.resolve_within
- **クラス:** なし
- **関数:** preview_backup, check_server_running, restore_backup

### `backend/services/backup_runtime.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップ実行ランタイム。
- **依存関係 (Imports):** asyncio, base64, hashlib, json, os, tempfile, time, datetime.datetime, datetime.timedelta, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.logging.get_logger, sqlalchemy.select, services.backup_archiver.calculate_hashes, services.backup_archiver.collect_backup_items, services.backup_archiver.create_archive, services.backup_archiver.resolve_level, services.backup_archiver.verify_archive_contents, services.backup_archiver.verify_archive_integrity, services.backup_staging.StagingIntegrityError, services.backup_staging.cleanup_staging, services.backup_staging.manifest_items_for_archive, services.backup_staging.stage_items, services.backup_state.BackupCancelled, services.backup_state.clear_cancel_event, services.backup_state.get_lock, services.backup_state.is_cancelled, services.backup_state.mark_job_running, services.backup_state.mark_job_terminated, services.backup_state.raise_if_cancelled, services.backup_state.register_cancel_event, services.minecraft.MinecraftManager, services.minecraft_save_control.freeze_world_writes, services.notification_service.NotificationService, services.scheduler_engine.timezone_resolver.resolve_tz, services.storage_service.StorageService, cryptography.fernet.Fernet, models.Backup, re, models.Backup, models.AppSetting, urllib.parse.urlencode, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.storage.resolve_adapter, time, services.storage_service.StorageService, services.app_settings_helper.get_app_setting_int, math, services.scheduler_engine.state_tracker.SchedulerStateTracker, time, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker
- **クラス:** _SubReporter
- **関数:** parse_json_list, parse_tasks, encrypt_file, encrypt_file_with_progress, resolve_backup_dir, execute_profile_backup, execute_tasks, run_shell_command, create_with_verification, cleanup_old_backups, prune_by_retention, archive_ext, __init__, start, emit, finish

### `backend/services/backup_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップサービスのファサード。
- **依存関係 (Imports):** __future__.annotations, os, core.logging.get_logger, sqlalchemy.select, services.backup_history.list_backups, services.backup_history.refresh_source_existence, services.backup_restore.check_server_running, services.backup_restore.preview_backup, services.backup_restore.restore_backup, services.backup_runtime.cleanup_old_backups, services.backup_runtime.execute_profile_backup, models.Backup
- **クラス:** なし
- **関数:** delete_backup

### `backend/services/backup_staging.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップ用ステージング (一時退避コピー) サービス。
- **依存関係 (Imports):** __future__.annotations, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, typing.Callable, typing.List, typing.Optional, typing.Tuple, services.backup_archiver.ALWAYS_SKIPPED_BASENAMES, services.backup_state.BackupCancelled
- **クラス:** StagingManifestEntry, StagingResult, StagingIntegrityError
- **関数:** stage_items, cleanup_staging, manifest_items_for_archive, __init__

### `backend/services/backup_state.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックアップ状態管理。
- **依存関係 (Imports):** asyncio, logging, typing.Optional
- **クラス:** BackupCancelled
- **関数:** get_lock, register_cancel_event, request_cancel, get_cancel_event, is_cancelled, clear_cancel_event, raise_if_cancelled, mark_job_running, mark_job_terminated, is_job_running, get_job_server_id

### `backend/services/delegation_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 委任管理サービス (中間管理者への限定委任)。
- **依存関係 (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, models.DelegationRule, models.Role, models.User, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission, services.permission_service, models.Permission, models.RolePermission, services.permission_service, services.permission_service
- **クラス:** DelegationLimits
- **関数:** is_admin_user, rule_to_dict, list_rules, list_rules_for_delegatee, get_rule_or_none, get_rule_for_delegatee, effective_limits, server_allowed, can_manage_target, can_set_permission_level, validate_role_assignment, validate_permission_grant, delegatee_summary, __init__, merge_rule

### `backend/services/discord_credentials.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Discord 資格情報セット — サービス層 (第3回追加)。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.DiscordCredentialSet, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** to_safe_dict, decrypt_secret, list_credentials, list_for_task_selection, get_credential, create_credential, update_credential, delete_credential, inherit_from

### `backend/services/discord_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Discord Bot Service - FIXED & Enhanced
- **依存関係 (Imports):** asyncio, logging, httpx, discord, discord.ext.commands, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager
- **クラス:** DiscordService
- **関数:** __init__, start_bot, stop_bot, send_webhook, notify_server_event, send_embed, send_notification, close, on_ready, on_message, slash_status, slash_players

### `backend/services/download_ticket_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, secrets, time, datetime.datetime, datetime.timezone, typing.Optional
- **クラス:** なし
- **関数:** create_ticket, consume_ticket, cleanup_loop

### `backend/services/export_limiter.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。
- **依存関係 (Imports):** __future__.annotations, logging
- **クラス:** ExportConcurrencyLimiter
- **関数:** __init__, active, try_acquire, release

### `backend/services/file_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** File Service - directory listing, read, write, move, copy, delete, compress, extract
- **依存関係 (Imports):** asyncio, logging, os, shutil, tarfile, tempfile, zipfile, typing.List, aiofiles, services.path_safety.resolve_within, services.path_safety.validate_archive_members, codecs
- **クラス:** なし
- **関数:** safe_path, list_directory, read_file, write_file, delete_path, move_path, copy_path, create_directory, transfer_between_servers, rename_path, compress_paths, extract_archive, create_batch_download_zip

### `backend/services/grant_expiry_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, datetime.timezone, core.config.settings, database.AsyncSessionLocal, models.GroupMember, models.GroupPermissionGrant, models.MinecraftServer, models.Permission, models.UserPermissionGrant, sqlalchemy.select, services.audit_service, services.security_notification_service
- **クラス:** なし
- **関数:** process_expiring_grants, grant_expiry_loop

### `backend/services/i18n_helper.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。
- **依存関係 (Imports):** __future__.annotations, json, logging, os, functools.lru_cache, typing.Optional
- **クラス:** なし
- **関数:** translate

### `backend/services/import_phase4_worker.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 ワーカー。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, os, platform, shutil, stat, pathlib.Path, typing.Any, core.config.settings, core.platform_utils.is_windows, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.select, services.import_session_service, services.server_properties, services.backup_state.get_lock, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.java_manager.get_required_java, services.notification_service.NotificationService, services.task_manager.TaskManager, core.i18n_helper._i18n_param, core.i18n_helper._i18n_param, database.AsyncSessionLocal
- **クラス:** _Phase4Failure, _Phase4Aborted
- **関数:** run_import_phase4

### `backend/services/import_session_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, shutil, socket, datetime.datetime, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.ids.new_uuid7, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, fastapi.HTTPException, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, database.AsyncSessionLocal, services.import_phase4_worker, services.import_upload_service, database.AsyncSessionLocal, datetime.timedelta, os, platform, stat, database.AsyncSessionLocal, services.import_phase4_worker, datetime.timedelta, database.AsyncSessionLocal
- **クラス:** なし
- **関数:** staging_dir_for, check_port_bindable, audit_import, reserve_port, release_port_reservation, append_warning, transition, create_session, get_session_for_user, list_sessions, patch_session, cancel_session, maybe_dispatch_phase4, compute_session_progress, recover_sessions_on_startup, gc_import_sessions, gc_loop

### `backend/services/import_upload_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジン。
- **依存関係 (Imports):** __future__.annotations, asyncio, hashlib, json, logging, urllib.parse, pathlib.Path, typing.Any, typing.Optional, core.config.settings, fastapi.HTTPException, models.ImportSession, sqlalchemy.ext.asyncio.AsyncSession, services.import_session_service
- **クラス:** なし
- **関数:** handle_archive_chunk, handle_folder_file, get_resume_state, mark_upload_complete

### `backend/services/java_manager.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Java Version Auto-Manager
- **依存関係 (Imports):** glob, os, platform, shutil, stat, tarfile, zipfile, pathlib.Path, typing.Any, typing.Optional, httpx, core.config.settings, core.logging.get_logger, core.platform_utils.is_termux, re, re, models.MinecraftServer, sqlalchemy.select, subprocess
- **クラス:** なし
- **関数:** get_required_java, get_os_arch, get_java_executable, ensure_java, download_java, get_java_major_from_identifier, resolve_java_path_for_version, resolve_java_for_server, list_installed_javas, get_java_usage_counts, delete_java

### `backend/services/launch_command.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 起動コマンド生成ロジック (表示用 / 実起動用の単一ソース)
- **依存関係 (Imports):** __future__.annotations, glob, os, platform, re, shlex, typing.Any, typing.Dict, typing.List, typing.Optional
- **クラス:** なし
- **関数:** find_modded_argfile, build_launch_argv, build_launch_preview, launch_file_exists

### `backend/services/metrics_aggregation.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, zoneinfo.ZoneInfo, services.metrics_analysis.percentile
- **クラス:** TooManyBucketsError
- **関数:** resolve_tz, bucket_floor, bucket_range, validate_range_granularity, aggregate_buckets, __init__

### `backend/services/metrics_analysis.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence
- **クラス:** なし
- **関数:** percentile, aggregate_field, aggregate_metrics, compute_data_quality, classify_state, compute_uptime

### `backend/services/metrics_anomaly.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (純粋関数・計算モジュール)。
- **依存関係 (Imports):** __future__.annotations, math, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Tuple
- **クラス:** なし
- **関数:** calculate_series_stats, calculate_pooled_stats_from_rollups, detect_zscore_anomaly, detect_spike_anomaly, detect_burst_missing, evaluate_statistical_anomalies, compute_bollinger_bands

### `backend/services/metrics_baseline.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence, typing.Tuple
- **クラス:** なし
- **関数:** resolve_baseline_window, compare_windows

### `backend/services/metrics_downsample.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.bucket_floor, models.MetricRollup, models.ServerMetric, database.AsyncSessionLocal, models.AppSetting, models.MinecraftServer, services.app_settings_helper.get_app_setting, models.MetricRollup
- **クラス:** なし
- **関数:** rollup_server, run_rollup_once, rollup_loop

### `backend/services/metrics_export.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。
- **依存関係 (Imports):** __future__.annotations, csv, io, json, re, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterator, typing.List, typing.Optional, typing.Sequence, services.i18n_helper.translate, zipfile, time, time
- **クラス:** ExportTracker
- **関数:** sanitize_filename_part, build_export_filename, csv_columns, iter_csv_rows, iter_json_rows, generate_metrics_excel, __init__, start, check

### `backend/services/metrics_forecast.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence
- **クラス:** なし
- **関数:** forecast_trend, days_until_threshold

### `backend/services/metrics_heatmap.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第3回追加: 改修2] 曜日 × 時間帯ヒートマップ集計の純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, services.metrics_analysis._attr, datetime.timezone
- **クラス:** なし
- **関数:** compute_heatmap

### `backend/services/metrics_pdf_renderer.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [F-35] ネイティブ PDF レポート生成エンジン。
- **依存関係 (Imports):** __future__.annotations, io, os, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, PIL.Image, PIL.ImageDraw, PIL.ImageFont, services.i18n_helper.translate
- **クラス:** なし
- **関数:** render_report_pdf, draw_chart

### `backend/services/metrics_permissions.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。
- **依存関係 (Imports):** __future__.annotations, typing.List, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service
- **クラス:** なし
- **関数:** filter_metrics_readable

### `backend/services/metrics_player_analysis.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第3回追加: 改修1] プレイヤー分析の純粋関数。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Set, sqlalchemy.distinct, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.metrics_analysis._attr, services.metrics_analysis._ts, models.PlayerSessionHash, services.player_presence
- **クラス:** なし
- **関数:** compute_player_analysis, compute_player_detail_analytics

### `backend/services/metrics_probe.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。
- **依存関係 (Imports):** asyncio, json, os, platform, re, shutil, socket, struct, time, urllib.error, urllib.parse, urllib.request, dataclasses.dataclass, typing.Callable, typing.Dict, typing.Optional, typing.Tuple, psutil
- **クラス:** ProbeResult, HostMetrics, MetricsProbe, VanillaMetricsProbe, PaperMetricsProbe, ForgeMetricsProbe, FabricMetricsProbe, BedrockMetricsProbe
- **関数:** safe_error_message, running_on_termux, probe_host_metrics, probe_world_size_mb, rcon_execute_sync, rcon_execute, parse_advanced_metrics, parse_jolokia_memory, parse_jolokia_gc_time, parse_prometheus_jvm, probe_jvm_metrics_local, jcmd_local_available, probe_jvm_metrics, get_probe_for_server, edition_capabilities, probe_player_count_ex, probe_player_count, probe_player_names, probe_tps, probe_world_metrics, probe_world_metrics_ex, probe

### `backend/services/metrics_report.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。
- **依存関係 (Imports):** __future__.annotations, html, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, services.i18n_helper.translate, services.metrics_analysis.aggregate_field, services.metrics_analysis.compute_data_quality, services.metrics_analysis.compute_uptime, services.metrics_pdf_renderer.render_report_pdf
- **クラス:** なし
- **関数:** report_window, collect_report_data, build_report_html, build_report_pdf

### `backend/services/metrics_retention.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。
- **依存関係 (Imports):** asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, database.AsyncSessionLocal, models.MinecraftServer, models.PlayerSessionHash, models.ServerMetric
- **クラス:** なし
- **関数:** resolve_retention_cutoff, run_retention_cleanup, retention_cleanup_loop

### `backend/services/metrics_retention_policy.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。
- **依存関係 (Imports):** __future__.annotations, dataclasses.dataclass, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional
- **クラス:** RetentionTarget
- **関数:** normalize_days, retention_cutoff, resolve_raw_retention_days, resolve_rollup_retention_days, plan_raw_retention, plan_rollup_retention, describe_targets

### `backend/services/metrics_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Metrics Collector - periodically collects server metrics
- **依存関係 (Imports):** asyncio, os, sqlite3, datetime.datetime, datetime.timezone, core.logging.get_logger, sqlalchemy.exc.IntegrityError, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_bool, services.app_settings_helper.get_app_setting_int, services.metrics_probe.ERR_PROCESS_MISSING, services.metrics_probe.ERR_PROCESS_NOT_RUNNING, services.metrics_probe.STATUS_FAILED, services.metrics_probe.STATUS_NOT_RUNNING, services.metrics_probe.STATUS_OK, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.STATUS_UNREACHABLE, services.metrics_probe.TPS_NOT_MEASURED, services.metrics_probe.get_probe_for_server, services.metrics_probe.probe_host_metrics, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.probe_jvm_metrics_local, services.metrics_probe.probe_world_size_mb, services.metrics_probe.safe_error_message, services.minecraft.MinecraftManager, services.server_properties.read_rcon_config_from_server, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, models.ServerMetric, database.AsyncSessionLocal, services.player_presence, services.player_presence
- **クラス:** MetricsCollector
- **関数:** resolve_rcon_config, resolve_jmx_url, __init__, start, stop

### `backend/services/mfa_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] MFA (TOTP) / 再認証サービス。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.timedelta, pyotp, core.config.settings, core.crypto.decrypt_str, core.crypto.encrypt_str, core.security.create_access_token, core.security.create_access_token
- **クラス:** なし
- **関数:** generate_totp_secret, encrypt_secret, provisioning_uri, verify_totp, create_mfa_pending_token, create_reauth_token

### `backend/services/minecraft.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Minecraft Process Management Service
- **依存関係 (Imports):** asyncio, glob, os, platform, re, stat, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, psutil, core.config.settings, core.logging.get_instance_log_path, core.logging.get_logger, core.platform_utils.is_termux, core.platform_utils.process_cpu_percent_safe, services.java_manager.ensure_java, services.launch_command.build_launch_argv, services.launch_command.find_modded_argfile, services.neoforge_version.derive_mc_version, urllib.parse.quote, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_bool
- **クラス:** MinecraftProcess, BedrockProcess, FabricProcess, ForgeProcess, NeoForgeProcess, MinecraftManager
- **関数:** __init__, subscribe, unsubscribe, start, send_command, get_online_player_names, get_online_player_count, stop, force_kill, get_resource_usage, __init__, start, send_command, stop, start, start, start, get, set, remove, all

### `backend/services/minecraft_control.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Minecraft サーバー制御の共通ヘルパー
- **依存関係 (Imports):** __future__.annotations, os, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.logging.get_logger, models.MinecraftServer, sqlalchemy.select, services.java_manager.resolve_java_for_server, services.launch_command._bedrock_default_exe, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.server_properties.sync_server_properties, glob, platform, core.platform_utils.is_termux
- **クラス:** ServerControlResult, _ServerShim
- **関数:** ensure_minecraft_process, perform_server_start, perform_server_stop, perform_server_restart, perform_server_force_stop, perform_server_force_restart, __init__

### `backend/services/minecraft_save_control.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, time, contextlib.asynccontextmanager, typing.Any
- **クラス:** なし
- **関数:** freeze_world_writes

### `backend/services/modpack_worker.py`
**概要:** ビジネスロジック・コア機能の実装
- **依存関係 (Imports):** json, logging, os, shutil, tempfile, zipfile, httpx, database.async_session_maker, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.path_safety.safe_join, services.task_manager.TaskManager, core.config.settings
- **クラス:** なし
- **関数:** run_modpack_install

### `backend/services/neoforge_version.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** NeoForge バージョン文字列ハンドリングの専用ヘルパー。
- **依存関係 (Imports):** __future__.annotations, typing.Optional, typing.Tuple
- **クラス:** なし
- **関数:** is_new_scheme, derive_mc_version, mc_version_sort_key

### `backend/services/notification_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 通知サービス。
- **依存関係 (Imports):** json, logging, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, database.AsyncSessionLocal, models.Notification, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** NotificationService
- **関数:** create, update

### `backend/services/oauth_client_store.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。
- **依存関係 (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.OAuthClientSecret, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** get_secret, upsert_client, list_clients, delete_client

### `backend/services/path_safety.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [F-023] 共通パストラバーサル対策ユーティリティ。
- **依存関係 (Imports):** __future__.annotations, pathlib.Path, typing.Iterable, typing.Union, fastapi.HTTPException
- **クラス:** なし
- **関数:** resolve_within, safe_join, validate_archive_members

### `backend/services/permission_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** ロール・権限管理サービス。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterable, typing.List, typing.Optional, typing.Set, typing.Tuple, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.Permission, models.Role, models.RolePermission, models.RoleServerScope, models.User, models.UserPermissionGrant, models.UserRole, sqlalchemy.delete, sqlalchemy.func, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload, models.MinecraftServer
- **クラス:** なし
- **関数:** is_server_scoped_permission, seed_initial_permissions, seed_system_roles, assign_admin_role_to_admin_users, role_permission_keys, group_permission_keys, user_permissions, user_has_permission, user_roles, get_role_or_none, list_roles_with_stats, role_to_dict, validate_permission_keys, replace_role_permissions, is_last_system_admin_role_assignment, role_allowed_server_ids, group_allowed_server_ids, allowed_server_ids, server_scope_allows, user_has_server_permission, role_server_scope_dict, set_role_server_scope, seed_role_server_scopes, seed_server_permissions, seed_feature_permissions, list_active_grants, list_active_group_grants, list_user_grants, get_user_grant_or_none, upsert_user_grant, user_effective_permissions, seed_metrics_read_compatibility, seed_metrics_export_permissions_compatibility, seed_alert_permissions_compatibility

### `backend/services/player_files_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **依存関係 (Imports):** __future__.annotations, json, os, shutil, tempfile, pathlib.Path, typing.Any, typing.Optional, httpx
- **クラス:** なし
- **関数:** resolve_uuid, add_to_whitelist, remove_from_whitelist, add_ban, remove_ban, add_op, remove_op

### `backend/services/player_presence.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。
- **依存関係 (Imports):** __future__.annotations, hashlib, logging, secrets, threading, time, collections.OrderedDict, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.AppSetting, models.AppSetting, models.AppSetting, models.AppSetting, models.PlayerSessionHash
- **クラス:** なし
- **関数:** record_names, unique_count, reset, is_detail_enabled, set_detail_enabled, get_or_create_salt, rotate_salt, get_salt_rotated_at, hash_player_name, record_names_persistent

### `backend/services/privacy_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。
- **依存関係 (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, models.UserSession, sqlalchemy.update
- **クラス:** なし
- **関数:** retention_policy_document, anonymize_user

### `backend/services/scheduler_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラサービス本体 (新エンジン版)。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, random, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, apscheduler.schedulers.asyncio.AsyncIOScheduler, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.date.DateTrigger, apscheduler.triggers.interval.IntervalTrigger, core.logging.get_logger, services.notification_service.NotificationService, services.scheduler_engine.SchedulerStateTracker, services.scheduler_engine.evaluate_conditions, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.scan_logs_and_record, services.scheduler_engine.legacy_resource_monitor.monitor_legacy_resource_profiles, services.scheduler_engine.runtime_resolver.build_runtime_state, services.scheduler_engine.runtime_resolver.resolve_target_servers, services.scheduler_engine.server_status_bridge.check_server_tag_filter, services.scheduler_engine.server_status_bridge.emit_server_status_change, services.scheduler_engine.task_executor.run_profile_tasks, services.scheduler_engine.timezone_resolver.resolve_tz, database.AsyncSessionLocal, models.MinecraftServer, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select, database.AsyncSessionLocal, services.minecraft.MinecraftManager
- **クラス:** SchedulerService
- **関数:** __init__, start, stop, reload_from_db, run_now, record_backup_event

### `backend/services/security_notification_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回改修] セキュリティ関連イベントの監査記録サービス。
- **依存関係 (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, services.audit_service
- **クラス:** なし
- **関数:** record_security_event, notify_permission_changed, notify_high_risk_operation, notify_grant_expiring, notify_grant_expired, notify_sessions_revoked

### `backend/services/server_download.py`
**概要:** ビジネスロジック・コア機能の実装
- **依存関係 (Imports):** asyncio, io, os, platform, re, stat, xml.etree.ElementTree, zipfile, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, urllib.parse.urlparse, httpx, core.logging.get_logger, core.platform_utils.is_termux, database.AsyncSessionLocal, models.MinecraftServer, services.java_manager.ensure_java, services.neoforge_version.derive_mc_version, services.notification_service.NotificationService, services.path_safety.resolve_within, services.path_safety.validate_archive_members, services.task_manager.TaskManager, services.webhook_guard._check_host_literal_or_none, json, platform, subprocess, sqlalchemy.update, services.server_properties.sync_server_properties
- **クラス:** InvalidDownloadRequestError, VersionNotFoundError, _ProgressReporter, _FakeResp
- **関数:** get_server_category, default_jar_filename_for_type, fetch_purpur_versions, fetch_purpur_builds, fetch_papermc_fill_versions, fetch_papermc_fill_builds, fetch_paper_versions, fetch_paper_builds, fetch_folia_versions, fetch_folia_builds, fetch_velocity_versions, fetch_velocity_builds, fetch_bungeecord_versions, fetch_youer_versions, fetch_youer_builds, resolve_download_url, extract_filename_from_resolved_url, __init__, emit

### `backend/services/server_import_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [インポート刷新 Part 06] 後方互換の再エクスポートモジュール。
- **依存関係 (Imports):** __future__.annotations, services.import_engine.archives._normalize_member_name
- **クラス:** なし
- **関数:** なし

### `backend/services/server_notification_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] サーバー関連通知サービス (通知センター表示)。
- **依存関係 (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, database.AsyncSessionLocal, services.notification_service.NotificationService
- **クラス:** なし
- **関数:** notify_server_event

### `backend/services/server_properties.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** server.properties 同期ヘルパー
- **依存関係 (Imports):** __future__.annotations, logging, os, secrets, typing.Dict, typing.Optional, typing.Tuple, core.crypto.decrypt_str, core.crypto.encrypt_str, re
- **クラス:** なし
- **関数:** read_rcon_config_from_server, motd_property_key, secondary_port_key, read_server_properties_max_players, mc_version_requires_unicode_escape, encode_java_motd_for_properties, normalize_bedrock_server_name, read_server_properties_port, sync_properties_to_db, sync_server_properties, apply_import_properties

### `backend/services/session_registry.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] セッションレジストリ (アクティブセッション管理)。
- **依存関係 (Imports):** __future__.annotations, ipaddress, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.List, typing.Optional, typing.Tuple, core.config.settings, models.User, models.UserSession, sqlalchemy.delete, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** utcnow, register_session, purge_expired_sessions, list_active_sessions, get_session_by_jti, touch_session, revoke_session, revoke_other_sessions, list_all_active_sessions, admin_revoke_session, revoke_all_sessions, is_session_active

### `backend/services/session_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] セッション失効管理サービス。
- **依存関係 (Imports):** datetime.datetime, datetime.timezone, models.User, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** utcnow, invalidate_user_sessions, is_token_revoked

### `backend/services/sevenzip.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 7z backend with a Termux-safe external-command implementation.
- **依存関係 (Imports):** __future__.annotations, shutil, subprocess, pathlib.Path, typing.Iterable, core.platform_utils.is_termux, services.path_safety.validate_archive_members, py7zr
- **クラス:** SevenZipUnavailable
- **関数:** create, test, list_entries, extract

### `backend/services/sftp_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **依存関係 (Imports):** fastapi.APIRouter, fastapi.Request, logging, os, datetime.datetime, datetime.timezone, typing.Optional, asyncssh, core.config.settings, core.dependencies.AdminUser
- **クラス:** SectorTailSFTPServer, SectorTailSSHServer, SFTPService, _Handler
- **関数:** sftp_status, restart_sftp, __init__, __init__, connection_made, connection_lost, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, session_requested, server_requested, __init__, start, restart, stop, status, __init__, connection_made, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, sftp_factory

### `backend/services/storage_adapters.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 後方互換のための再エクスポート。
- **依存関係 (Imports):** services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BaseStorageAdapter, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.RemoteEntry, services.storage.UploadResult, services.storage.ValidationResult, services.storage.resolve_adapter
- **クラス:** なし
- **関数:** なし

### `backend/services/storage_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** StorageService — 保存先設定の正規化、直列アップロード、UI 連携 API。
- **依存関係 (Imports):** __future__.annotations, fnmatch, json, logging, time, uuid, typing.Any, typing.Dict, typing.List, core.crypto.decrypt_dict, core.crypto.encrypt_dict, services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.UploadResult, services.storage.resolve_adapter
- **クラス:** StorageService
- **関数:** normalize_targets, to_storage_json, public_view, search_entries, test_connection, browse, single_upload, upload_serial, upload

### `backend/services/task_manager.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** バックグラウンドタスク進捗管理サービス
- **依存関係 (Imports):** uuid, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional
- **クラス:** BgTask, TaskManager
- **関数:** resolve_detail_key, create, update, done, error, get, list_all

### `backend/services/transfer_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** サーバー間転送エンジン (バックグラウンド実行用)。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, urllib.parse.quote, sqlalchemy.ext.asyncio.AsyncSession, services.file_service, services.notification_service.NotificationService
- **クラス:** TransferItemResult, TransferJobResult
- **関数:** format_bytes, detect_conflicts, execute_transfer_job, success

### `backend/services/user_service.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加] ユーザー管理共通サービス。
- **依存関係 (Imports):** re, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **クラス:** なし
- **関数:** effective_rank, is_admin, is_superuser_admin, can_edit, can_manage_lower_level, count_admins, is_last_active_admin, can_delete, can_disable, can_change_role, validate_permission_level, validate_password_strength

### `backend/services/webhook_guard.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。
- **依存関係 (Imports):** __future__.annotations, asyncio, ipaddress, logging, socket, typing.Optional, typing.Tuple, urllib.parse.urlparse
- **クラス:** なし
- **関数:** resolve_host_ips, validate_webhook_url

### `backend/services/import_engine/__init__.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数:** なし

### `backend/services/import_engine/archives.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, os, stat, tarfile, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.config.settings, core.platform_utils.is_termux, services.sevenzip, services.import_engine.safety.classify_member, py7zr
- **クラス:** ExtractLimits, ExtractReport, ExtractTooLarge, ArchiveInvalid
- **関数:** default_limits, detect_archive_format, extract_archive, __init__

### `backend/services/import_engine/flatten.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] ルート平坦化。
- **依存関係 (Imports):** __future__.annotations, logging, shutil, pathlib.Path
- **クラス:** なし
- **関数:** maybe_flatten

### `backend/services/import_engine/minecraft_detect.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。
- **依存関係 (Imports):** __future__.annotations, json, re, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.logging.get_logger
- **クラス:** DetectResult
- **関数:** detect_server

### `backend/services/import_engine/os_fixups.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。
- **依存関係 (Imports):** __future__.annotations, json, logging, os, pathlib.Path, core.config.settings, core.platform_utils.is_windows, services.import_engine.safety.sanitize_windows_name
- **クラス:** なし
- **関数:** load_executable_allowlist, apply_os_fixups

### `backend/services/import_engine/safety.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。
- **依存関係 (Imports):** __future__.annotations, posixpath, re
- **クラス:** なし
- **関数:** classify_member, is_safe_link_target, sanitize_windows_name

### `backend/services/scheduler_engine/__init__.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Sector-Tail スケジューラ拡張エンジン
- **依存関係 (Imports):** .task_handler_discord, .task_handler_io, .task_handler_schedule, .task_handler_wait, condition_eval.evaluate_conditions, cron_utils.build_cron_from_fields, cron_utils.next_runs_for_schedule, cron_utils.parse_cron_to_fields, cron_utils.validate_cron, describe.describe_conditions, describe.describe_execution_control, describe.describe_schedule, discord_templates.DISCORD_TEMPLATES, discord_templates.get_discord_template, log_event_bridge.reset_log_index, log_event_bridge.scan_logs_and_record, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, normalize.normalize_profile_config, normalize.serialize_profile_config, state_tracker.SchedulerStateTracker, task_definitions.ALL_TASKS, task_definitions.TASK_CATEGORIES, task_definitions.get_all_tasks, task_definitions.get_task_categories, task_definitions.get_task_definition, task_definitions.is_task_dangerous, task_definitions.secret_fields_for, task_definitions.task_handler_id, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_handlers.get_handler, task_handlers.register, task_normalize.DEFAULT_META, task_normalize.TASK_TYPE_ALIASES, task_normalize.is_sensitive_key, task_normalize.mask_task_for_log, task_normalize.mask_tasks_for_log, task_normalize.normalize_task, task_normalize.normalize_task_list, task_normalize.parse_tasks_field, task_normalize.validate_task, task_normalize.visible_params, tz_utils.DEFAULT_TIMEZONE, tz_utils.get_app_timezone, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **クラス:** なし
- **関数:** なし

### `backend/services/scheduler_engine/comparison.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 比較演算子の実装。
- **依存関係 (Imports):** __future__.annotations, logging, re, typing.Any
- **クラス:** なし
- **関数:** to_number, compare

### `backend/services/scheduler_engine/condition_eval.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 条件評価エンジン本体。
- **依存関係 (Imports):** __future__.annotations, logging, re, typing.Any, comparison.compare, comparison.to_number, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, state_tracker.SchedulerStateTracker, datetime.datetime, datetime.timezone, datetime.datetime, datetime.timezone
- **クラス:** なし
- **関数:** evaluate_conditions

### `backend/services/scheduler_engine/cron_utils.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Cron 式の検証 / 解析 / 次回実行予定算出。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Optional, croniter.croniter, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.cron.CronTrigger
- **クラス:** なし
- **関数:** validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields

### `backend/services/scheduler_engine/definitions.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。
- **依存関係 (Imports):** __future__.annotations
- **クラス:** なし
- **関数:** is_obsolete_condition, get_definitions

### `backend/services/scheduler_engine/describe.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジュール / 条件 / 実行制御 を自然言語化するロジック。
- **依存関係 (Imports):** __future__.annotations, typing.Any, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.ScheduleSpec
- **クラス:** なし
- **関数:** describe_schedule, describe_conditions, describe_execution_control

### `backend/services/scheduler_engine/discord_templates.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Discord 送信テンプレート (第3回追加)。
- **依存関係 (Imports):** __future__.annotations, typing.Any
- **クラス:** なし
- **関数:** get_discord_template

### `backend/services/scheduler_engine/legacy_resource_monitor.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 条件駆動プロファイルの発火ループ。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Awaitable, typing.Callable, condition_eval.evaluate_conditions, normalize.normalize_profile_config, runtime_resolver.build_runtime_state, state_tracker.SchedulerStateTracker, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select
- **クラス:** なし
- **関数:** monitor_legacy_resource_profiles

### `backend/services/scheduler_engine/log_event_bridge.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして
- **依存関係 (Imports):** __future__.annotations, logging, re, typing.Any, state_tracker.SchedulerStateTracker
- **クラス:** なし
- **関数:** scan_logs_and_record, reset_log_index, get_external_event_kind

### `backend/services/scheduler_engine/models.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ拡張のデータモデル。
- **依存関係 (Imports):** __future__.annotations, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Optional
- **クラス:** ScheduleSpec, ConditionLeaf, ConditionGroup, ExecutionControl, TargetSelector, NormalizedProfile
- **関数:** to_dict, to_dict, to_dict, to_dict, to_dict, to_dict

### `backend/services/scheduler_engine/normalize.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。
- **依存関係 (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, models.TargetSelector
- **クラス:** なし
- **関数:** normalize_profile_config, serialize_profile_config

### `backend/services/scheduler_engine/runtime_resolver.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 評価エンジンに渡す runtime 情報を組み立てるヘルパー。
- **依存関係 (Imports):** __future__.annotations, logging, os, re, time, typing.Any, typing.Optional, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, core.platform_utils.is_termux, core.platform_utils.is_termux, psutil, time, psutil, psutil, psutil, server_status_bridge.server_tags, psutil, services.minecraft.MinecraftManager
- **クラス:** なし
- **関数:** build_runtime_state, resolve_target_servers

### `backend/services/scheduler_engine/server_status_bridge.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** SchedulerService から呼び出される、サーバープロセスの状態遷移検出と
- **依存関係 (Imports):** __future__.annotations, logging, typing.Iterable, typing.Optional, state_tracker.SchedulerStateTracker
- **クラス:** なし
- **関数:** emit_server_status_change, server_tags, check_server_tag_filter, collect_all_known_tags

### `backend/services/scheduler_engine/state_tracker.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラの単発イベント / 継続状態を覚えるインメモリトラッカー。
- **依存関係 (Imports):** __future__.annotations, collections.defaultdict, collections.deque, datetime.datetime, datetime.timezone, typing.Any, typing.Deque, typing.Optional
- **クラス:** SchedulerStateTracker
- **関数:** __init__, instance, update_continuous, get_continuous, record_event, event_count_within, last_event_at, mark_run, runs_within, cooldown_active, acquire_exclusive, release_exclusive, push_external_event, list_external_events

### `backend/services/scheduler_engine/task_definitions.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク分類 / タスク定義の中央データ。
- **依存関係 (Imports):** __future__.annotations, typing.Any
- **クラス:** なし
- **関数:** get_task_definition, get_task_categories, get_all_tasks, secret_fields_for, is_task_dangerous, task_handler_id

### `backend/services/scheduler_engine/task_executor.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラの「タスク」実行パイプライン (第2回拡張版)。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Optional, services.notification_service.NotificationService, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_normalize.mask_task_for_log, task_normalize.parse_tasks_field, task_normalize.task_summary_for_log, task_normalize.validate_task, task_normalize.visible_params, task_normalize._DISCORD_WEBHOOK_URL_RE, task_normalize.is_sensitive_key
- **クラス:** なし
- **関数:** run_profile_tasks

### `backend/services/scheduler_engine/task_handler_discord.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — Discord 送信タスクの実行ハンドラ。
- **依存関係 (Imports):** __future__.annotations, json, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, httpx, core.crypto.decrypt_str, models.DiscordCredentialSet, sqlalchemy.select, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, asyncio, discord, discord.Embed
- **クラス:** なし
- **関数:** on_ready

### `backend/services/scheduler_engine/task_handler_io.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。
- **依存関係 (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, httpx, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, task_normalize.MASK, task_normalize.is_sensitive_key, services.notification_service.NotificationService
- **クラス:** なし
- **関数:** なし

### `backend/services/scheduler_engine/task_handler_schedule.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — スケジュール制御タスクの実行ハンドラ。
- **依存関係 (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, main.app, services.scheduler_service
- **クラス:** なし
- **関数:** なし

### `backend/services/scheduler_engine/task_handler_wait.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 待機 (wait) タスクの実行ハンドラ。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, typing.Any, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **クラス:** なし
- **関数:** なし

### `backend/services/scheduler_engine/task_handlers.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク実行ハンドラのレジストリ。
- **依存関係 (Imports):** __future__.annotations, asyncio, logging, shlex, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Awaitable, typing.Callable, typing.Optional, services.minecraft.MinecraftManager, services.minecraft_control.perform_server_start, services.minecraft_control.perform_server_stop, services.minecraft_control.perform_server_restart, services.minecraft_control.perform_server_force_stop, services.minecraft_control.perform_server_force_restart, models.BackupProfile, models.MinecraftServer, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, models.MinecraftServer, sqlalchemy.select
- **クラス:** TaskExecContext, TaskExecResult
- **関数:** register, get_handler, run_task, task_type, params, server_id, deco

### `backend/services/scheduler_engine/task_normalize.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。
- **依存関係 (Imports):** __future__.annotations, json, logging, re, typing.Any, typing.Iterable, task_definitions.get_task_definition, task_definitions.secret_fields_for
- **クラス:** なし
- **関数:** resolve_task_type, normalize_task, normalize_task_list, parse_tasks_field, is_sensitive_key, mask_task_for_log, mask_tasks_for_log, task_summary_for_log, visible_params, validate_task

### `backend/services/scheduler_engine/timezone_resolver.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, zoneinfo.ZoneInfo, pytz
- **クラス:** なし
- **関数:** resolve_tz, localize_tz, now_in_tz

### `backend/services/scheduler_engine/tz_utils.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。
- **依存関係 (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, services.scheduler_engine.timezone_resolver.localize_tz, services.scheduler_engine.timezone_resolver.now_in_tz, services.scheduler_engine.timezone_resolver.resolve_tz, models.AppSetting, sqlalchemy.select
- **クラス:** なし
- **関数:** get_app_timezone, resolve_zoneinfo, now_in, parse_local_datetime, resolve_task_timezone

### `backend/services/storage/__init__.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 保存先アダプタレジストリ。
- **依存関係 (Imports):** services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult, services.storage.cloud.DriveStorageAdapter, services.storage.cloud.DropboxStorageAdapter, services.storage.cloud.OneDriveStorageAdapter, services.storage.cloud.S3StorageAdapter, services.storage.local.LocalStorageAdapter, services.storage.remote.FtpsStorageAdapter, services.storage.remote.FtpStorageAdapter, services.storage.remote.SftpStorageAdapter, services.storage.remote.SmbStorageAdapter
- **クラス:** なし
- **関数:** resolve_adapter

### `backend/services/storage/base.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** 保存先アダプタの共通基底と共通データ構造。
- **依存関係 (Imports):** __future__.annotations, json, tempfile, abc.ABC, abc.abstractmethod, dataclasses.asdict, dataclasses.dataclass, dataclasses.field, pathlib.Path, typing.Any, time, services.storage_service._decrypt_credentials
- **クラス:** UploadResult, ConnectionTestResult, RemoteEntry, BrowseResult, ValidationResult, BaseStorageAdapter
- **関数:** to_dict, to_dict, to_dict, to_dict, __init__, upload_file, upload_temp_file, list_directory, test_connection, refresh_auth, validate_config, copy_checksum_manifest

### `backend/services/storage/cloud.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** クラウド系の保存先アダプタ (S3 互換 / Google Drive / OneDrive / Dropbox)。
- **依存関係 (Imports):** __future__.annotations, asyncio, json, logging, mimetypes, os, posixpath, re, time, pathlib.Path, typing.Any, urllib.parse.quote, httpx, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, boto3, boto3.s3.transfer.TransferConfig, datetime.datetime
- **クラス:** S3StorageAdapter, DriveStorageAdapter, OneDriveStorageAdapter, DropboxStorageAdapter
- **関数:** test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/local.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** Local Disk 保存先アダプタ。
- **依存関係 (Imports):** __future__.annotations, os, shutil, time, pathlib.Path, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult
- **クラス:** LocalStorageAdapter
- **関数:** validate_config, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/remote.py`
**概要:** ビジネスロジック・コア機能の実装
- **Docstring:** ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。
- **依存関係 (Imports):** __future__.annotations, asyncio, os, ssl, stat, time, ftplib.FTP, ftplib.FTP_TLS, typing.Any, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, asyncssh, smbclient, smbclient, asyncssh, smbclient, smbclient
- **クラス:** FtpStorageAdapter, _ImplicitFTPTLS, FtpsStorageAdapter, SftpStorageAdapter, SmbStorageAdapter
- **関数:** connect, test_connection, list_directory, store_binary, upload_file, upload_temp_file, __init__, sock, sock, test_connection, list_directory, upload_file, upload_temp_file, test_connection, list_directory, write_remote, upload_file, upload_temp_file

### `backend/tests/conftest.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加] バックエンドテスト共通設定。
- **依存関係 (Imports):** os, sys
- **クラス:** なし
- **関数:** なし

### `backend/tests/test_alerts_phase2.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第4回追加: 監査 Phase2 / 改修10] アラート基盤の回帰テスト。
- **依存関係 (Imports):** datetime.datetime, datetime.timezone, types.SimpleNamespace, services.alert_engine.EVAL_MISSING, services.alert_engine.EVAL_NO_DATA, services.alert_engine.EVAL_NOT_MEASURED, services.alert_engine.EVAL_NOT_RUNNING, services.alert_engine.EVAL_OK, services.alert_engine.compare, services.alert_engine.default_recover_threshold, services.alert_engine.evaluate_samples, services.alert_events._is_duplicate, services.alert_events._last_emitted, services.alert_notify._FALLBACK_TEMPLATES, services.alert_notify.mask_url, services.alert_service.is_valid_transition, services.alert_service.parse_rule_action, services.alert_service.parse_rule_channels, services.alert_service.schedule_allows, services.audit_service.sanitize_detail, json
- **クラス:** なし
- **関数:** test_compare_boundaries, test_threshold_boundary_exact_fires, test_missing_sample_is_not_normal, test_last_sample_missing_does_not_fire_or_recover, test_stopped_server_is_not_evaluated_as_normal, test_not_measured_tps_is_explicit, test_no_data_is_explicit, test_duration_requires_continuous_breach, test_normal_value_breaks_breach_chain, test_hysteresis_separates_fire_and_recover, test_schedule_window_utc_minutes, test_schedule_overnight_window, test_schedule_weekday_filter, test_schedule_disabled_or_invalid_is_open, test_incident_status_transitions, test_event_dedup_window, test_mask_url_hides_credentials_and_path, test_audit_sanitize_masks_secrets, test_notification_templates_contain_no_secrets, test_parse_rule_channels_drops_unknown, test_parse_rule_action_whitelist, test_collection_delay_maps_to_duration_ms, test_statistical_anomaly_zscore_evaluation, test_statistical_anomaly_spike_evaluation, test_statistical_anomaly_missing_and_stopped_handling, is_nav_item_active, test_sidebar_active_path_matching

### `backend/tests/test_app_info.py`
**概要:** バックエンドのモジュール
- **Docstring:** [SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。
- **依存関係 (Imports):** json, pathlib.Path, pytest, backend.core.config, backend.core.config.APP_INFO, backend.core.config.APP_NAME, backend.core.config.APP_VERSION, backend.core.config.AppInfoConfig, backend.core.config._load_app_info
- **クラス:** なし
- **関数:** test_app_info_constants, test_app_info_pydantic_schema_validation, test_load_app_info_utf8_bom, test_load_app_info_missing_file, test_load_app_info_invalid_json, test_load_app_info_missing_required_key

### `backend/tests/test_final_hardening.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第6回追加: 指示6] 最終品質仕上げの回帰テスト。
- **依存関係 (Imports):** __future__.annotations, asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, services.metrics_retention_policy, services.privacy_service, services.webhook_guard, services.export_limiter.ExportConcurrencyLimiter, services.metrics_permissions.filter_metrics_readable
- **クラス:** _StubUser, _StubDB, _U
- **関数:** test_zero_days_means_keep_forever, test_retention_cutoff_boundary, test_normalize_days_invalid_and_negative, test_resolve_raw_retention_prefers_server, test_resolve_rollup_retention_defaults, test_describe_targets_unlimited, test_webhook_rejects_private_ips, test_webhook_rejects_bad_scheme_and_userinfo, test_webhook_accepts_public_ip_literal, test_webhook_dns_name_allowed_without_resolution, test_export_limiter_enforces_cap, test_export_limiter_no_negative_on_double_release, test_export_limiter_min_limit_is_one, test_privacy_policy_document_values, test_anonymize_user_is_idempotent, test_filter_metrics_readable_admin_passthrough, execute

### `backend/tests/test_import_commit_gc.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。
- **依存関係 (Imports):** asyncio, hashlib, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, core.ids.new_uuid7, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.ImportTask, models.Notification, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_phase4_worker, services.import_session_service, sqlalchemy.select, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **クラス:** なし
- **関数:** svc_ctx, app_ctx, test_commit_after_complete_dispatches_once, test_commit_during_upload_auto_dispatches_on_complete, test_commit_before_any_upload_waits_then_dispatches, test_commit_waits_when_not_requested, test_commit_rejected_in_terminal_state, test_commit_other_user_404, test_recover_resumes_only_persisted_phase4, test_recover_completes_interrupted_cancelling, test_recover_is_idempotent, test_gc_marks_stale_upload_interrupted, test_gc_skips_session_with_active_heartbeat, test_gc_expires_old_interrupted_and_deletes_staging, test_gc_completed_retention_logical_delete, test_gc_cleans_failed_and_cancelled_staging, test_gc_is_idempotent, test_progress_upload_weight_and_phase_percent, test_progress_completed_is_100, test_progress_terminal_states_are_zero, test_progress_phase4_uses_import_task, test_progress_local_weights, test_progress_speed_eta_moving_average, test_progress_speed_none_for_phase4, test_notify_completed_and_failed

### `backend/tests/test_import_foundation.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。
- **依存関係 (Imports):** asyncio, os, sys, uuid, core.ids.new_uuid7, core.ids.new_uuid7, time, core.ids.new_uuid7, models, database._IMPORT_REQUIRED_COLUMNS, database.Base, database._set_sqlite_pragma, database._verify_import_tables, sqlalchemy.event, sqlalchemy.ext.asyncio.create_async_engine, database._verify_import_tables, sqlalchemy.ext.asyncio.create_async_engine, core.config.settings, core.config.Settings
- **クラス:** なし
- **関数:** test_new_uuid7_format_and_version, test_new_uuid7_monotonic, test_new_uuid7_timestamp_is_unix_ms, test_import_tables_created_and_pragma, test_verify_import_tables_missing_columns_raise, test_settings_import_defaults, test_settings_import_env_override

### `backend/tests/test_import_legacy_removed.py`
**概要:** バックエンドのモジュール
- **Docstring:** [インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。
- **依存関係 (Imports):** os, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, json
- **クラス:** なし
- **関数:** client, test_legacy_import_endpoints_return_410, test_legacy_removed_i18n_key_exists_in_both_languages

### `backend/tests/test_import_local.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。
- **依存関係 (Imports):** asyncio, os, sys, pathlib.Path, pytest, fastapi.FastAPI, fastapi.HTTPException, httpx.ASGITransport, httpx.AsyncClient, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, models, core.config.settings, database.Base, database.get_db, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, routers.import_local, routers.import_local._REQUIRE_CREATE
- **クラス:** なし
- **関数:** app_ctx, test_list_local_directories_returns_unmanaged_dirs_sorted, test_list_local_directories_excludes_registered_servers, test_list_local_directories_includes_orphaned_directory_after_db_delete, test_list_local_directories_excludes_symlinks_pointing_outside, test_list_local_directories_requires_permission, test_import_local_rejects_path_traversal

### `backend/tests/test_import_phase4.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 コア + ローカル登録のテスト。
- **依存関係 (Imports):** asyncio, hashlib, io, json, os, stat, sys, tarfile, zipfile, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.MinecraftServer, models.User, routers.import_local, routers.import_sessions, services.import_session_service, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.import_engine.safety, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, services.server_properties, io, zipfile, sqlalchemy.select, sqlalchemy.select
- **クラス:** なし
- **関数:** app_ctx, test_classify_member_skip_rules, test_sanitize_windows_name, test_maybe_flatten, test_apply_import_properties, test_os_fixups_unix, test_os_fixups_windows, test_load_executable_allowlist, test_detect_archive_format, test_extract_all_formats, test_zip_skip_unsafe_entries, test_tar_skip_special_and_symlink, test_extract_limits_enforced, test_detect_server, test_phase4_archive_end_to_end, test_phase4_eula_not_accepted, test_phase4_unsafe_zip_skips_and_warns, test_phase4_unsupported_archive_fails, test_local_directory_register, test_local_orphan_register, test_local_orphan_out_of_root_rejected, test_local_running_directory_rejected, test_local_name_in_use_rejected

### `backend/tests/test_import_sessions_api.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: インポート刷新 Part 02] セッション管理 API テスト。
- **依存関係 (Imports):** asyncio, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, uuid, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select
- **クラス:** なし
- **関数:** app_ctx, test_create_archive_session, test_create_folder_session_suggested_name, test_create_persists_row_and_audit, test_create_rejects_invalid_type, test_create_storage_exhausted, test_get_owner_ok, test_get_other_user_404, test_get_admin_ok, test_patch_rename_ok_and_audit, test_patch_name_conflict_409, test_patch_port_conflict_409, test_patch_port_ok_and_audit, test_patch_rejected_in_terminal_state, test_list_paging, test_list_only_own_for_non_admin, test_delete_idempotent_and_releases, test_delete_releases_port_for_reuse, test_create_session_duplicate_archive_autonumbers

### `backend/tests/test_import_upload.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジンのテスト。
- **依存関係 (Imports):** asyncio, hashlib, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **クラス:** なし
- **関数:** app_ctx, test_archive_chunk_order_rejected, test_archive_chunk_idempotent_resend_and_complete, test_archive_chunk_hash_mismatch, test_archive_declare_exceeded, test_archive_resume_state, test_folder_manifest_mismatch_path, test_folder_path_traversal_rejected, test_folder_source_changed_size, test_folder_source_changed_mtime, test_folder_upload_complete_resume_and_empty_dirs, test_folder_idempotent_resend_before_complete, test_folder_upload_concurrent_files_success, test_corrupt_archive_commit_fails_with_archive_invalid

### `backend/tests/test_licenses_api.py`
**概要:** バックエンドのモジュール
- **Docstring:** [TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。
- **依存関係 (Imports):** asyncio, urllib.parse.quote, pytest, main.app
- **クラス:** なし
- **関数:** test_summary_shape_and_etag, test_summary_rows_exclude_license_text, test_node_detail_returns_license_text, test_node_detail_unknown_id_returns_404, test_python_detail_unknown_id_returns_404, test_meta_returns_etag_only

### `backend/tests/test_logging.py`
**概要:** バックエンドのモジュール
- **Docstring:** SectorTail ロギング基盤・責務別ディレクトリ分割・自動zip圧縮・エラー集約・管理者取得APIの自動テスト。
- **依存関係 (Imports):** __future__.annotations, asyncio, io, json, logging, os, sys, zipfile, datetime.datetime, logging.handlers.RotatingFileHandler, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Optional, urllib.parse.quote, pytest, pydantic.ValidationError, core.config.Settings, core.config.settings, core.logging.LOG_SUBDIRS, core.logging.MASK_TOKEN, core.logging.SafeRotatingFileHandler, core.logging.archive_and_cleanup_logs, core.logging.get_category_log_path, core.logging.get_instance_log_path, core.logging.get_logger, core.logging.log_fatal, core.logging.resolve_log_level, core.logging.setup_logging, core.rate_limiter.limiter, core.security.get_current_user, main.app, routers.system.MAX_CLIENT_LOG_BODY_BYTES, routers.system.MAX_STACK_LENGTH, routers.system.ClientLogPayload, services.audit_service, services.minecraft.MinecraftProcess
- **クラス:** _FakeStdout
- **関数:** test_five_log_levels_normalization, test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema, test_console_vs_file_filtering_and_fatal_helpers, test_responsibility_based_namespace_routing_and_audit_sync, test_sensitive_strings_are_masked_in_log_file, test_archive_past_logs_retention_cleanup_and_active_exclusion, test_daily_category_handler_midnight_rollover_archives_previous_day, test_safe_rotating_handler_and_windows_permission_error_resilience, test_minecraft_process_streams_stdout_to_instances_log_isolated_from_system_log, test_client_logs_ingest_routes_to_client_dir_truncates_stack_and_masks_secrets, test_client_logs_rejects_invalid_payloads, test_client_logs_rejects_payload_exceeding_64kb, test_client_logs_rate_limiter_enforces_limit, test_admin_logs_download_auth_and_safe_delivery, __init__, readline

### `backend/tests/test_metrics_anomaly.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。
- **依存関係 (Imports):** json, unittest, datetime.datetime, datetime.timezone, types.SimpleNamespace, services.metrics_anomaly, services.metrics_anomaly.calculate_pooled_stats_from_rollups, services.metrics_anomaly.calculate_series_stats, services.metrics_anomaly.compute_bollinger_bands, services.metrics_anomaly.detect_burst_missing, services.metrics_anomaly.detect_spike_anomaly, services.metrics_anomaly.detect_zscore_anomaly, services.metrics_anomaly.evaluate_statistical_anomalies
- **クラス:** TestMetricsAnomaly
- **関数:** test_series_stats_insufficient_samples, test_series_stats_zero_variance_protection, test_series_stats_normal_calculation, test_detect_zscore_normal_and_anomaly, test_detect_zscore_low_direction_tps, test_detect_spike_anomaly, test_detect_burst_missing, test_evaluate_statistical_anomalies_excludes_stopped_and_null, test_pooled_stats_from_rollups, test_compute_bollinger_bands

### `backend/tests/test_metrics_dashboard.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修13] ダッシュボード機能の回帰テスト。
- **依存関係 (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, pytest, services.metrics_analysis, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_OK, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.edition_capabilities, services.metrics_probe.probe_host_metrics, services.metrics_probe, services.metrics_probe
- **クラス:** _FakeProc
- **関数:** test_aggregate_basic_stats, test_aggregate_all_missing_returns_nulls_not_zero, test_aggregate_p95_linear_interpolation, test_aggregate_latest_skips_trailing_nulls, test_data_quality_counts_and_rate, test_data_quality_empty, test_uptime_uses_sample_intervals_not_sample_counts, test_uptime_marks_unobserved_head_and_tail, test_uptime_no_samples_returns_reason, test_uptime_failed_sample_counts_as_error, test_capabilities_forge_supports_tps_and_entities, test_capabilities_vanilla_reasons_are_explanatory, test_capabilities_fabric_notes_carpet_requirement, test_capabilities_platform_flags_present, test_world_probe_forge_parses_entity_total, test_world_probe_unsupported_editions_do_not_fabricate, test_world_probe_unknown_command_is_not_supported, test_world_probe_timeout_returns_no_value, test_probe_host_metrics_never_raises, test_probe_host_metrics_real_sample_smoke, __init__, send_command

### `backend/tests/test_metrics_foundation.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** schemas.MetricOut, asyncio, importlib.util, pathlib, datetime.datetime, datetime.timezone, types.SimpleNamespace, pytest, fastapi.HTTPException, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.ERR_TIMEOUT, services.metrics_probe.SAFE_ERROR_MESSAGES, services.metrics_probe.TPS_MEASURED, services.metrics_probe.TPS_NOT_SUPPORTED, services.metrics_probe.BedrockMetricsProbe, services.metrics_probe.FabricMetricsProbe, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.get_probe_for_server, services.metrics_probe.safe_error_message, services.metrics_retention.resolve_retention_cutoff
- **クラス:** _FakeProc
- **関数:** test_paper_tps_parsed_from_log, test_forge_tps_and_mspt_parsed_from_log, test_tick_lag_is_mspt_over_50ms, test_vanilla_tps_is_not_supported_never_fabricated, test_bedrock_tps_is_not_supported, test_unknown_command_maps_to_not_supported, test_tps_timeout_returns_no_value, test_player_count_zero_is_real_zero_not_failure, test_player_count_bedrock_format, test_player_count_timeout_is_failure_not_zero, test_player_count_send_failure_is_failure_not_zero, test_safe_error_messages_contain_no_secrets, test_probe_selection_by_server_type, test_retention_zero_days_means_keep_forever, test_retention_positive_days_returns_cutoff, test_query_validation_accepts_defaults_and_valid_values, test_query_validation_rejects_invalid_values, test_metric_out_serializes_utc_iso_and_nullable_fields, __init__, send_command

### `backend/tests/test_metrics_phase3.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第3回追加: 改修1,2,3,4,12] プレイヤー分析・ヒートマップ・比較・期間検証のテスト。
- **依存関係 (Imports):** importlib.util, pathlib, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, fastapi.HTTPException, services.metrics_heatmap, services.metrics_player_analysis, services.metrics_analysis.compute_data_quality, types.SimpleNamespace
- **クラス:** なし
- **関数:** test_player_analysis_basic, test_player_analysis_no_data, test_heatmap_buckets_utc, test_heatmap_missing_excluded, test_custom_range_rejects_inverted_and_future, test_data_quality_counts

### `backend/tests/test_metrics_phase5.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。
- **依存関係 (Imports):** csv, io, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, types.SimpleNamespace, services.metrics_aggregation, services.metrics_baseline, services.metrics_export, services.metrics_forecast, pytest, fastapi.HTTPException, random, importlib.util, pathlib, zipfile, services.metrics_report, services.audit_service, models.AuditLog, models.ServerMetricEvent, contextlib
- **クラス:** _MockPytest, HTTPException
- **関数:** test_aggregate_excludes_missing, test_aggregate_quality_states, test_too_many_buckets, test_daily_bucket_dst_aware, test_invalid_tz_falls_back_utc, test_csv_unicode_and_escaping, test_csv_injection_escaped, test_csv_missing_is_empty_not_zero, test_json_lines_unicode_and_null, test_export_tracker_limits, test_baseline_insufficient_data, test_baseline_ok, test_baseline_zero_division, test_baseline_window_presets, test_forecast_insufficient_points, test_forecast_unstable, test_forecast_ok_linear, test_forecast_invalid_metric, test_view_config_validation, test_excel_multisheet_generation_and_i18n, test_pdf_report_generation_font_independent, test_event_correlation_server_id_fk_strictness, raises, skip, __init__

### `backend/tests/test_metrics_phase7.py`
**概要:** バックエンドのモジュール
- **Docstring:** [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。
- **依存関係 (Imports):** asyncio, json, socket, struct, threading, services.metrics_probe.ERR_AUTH_FAILED, services.metrics_probe.ERR_CONNECTION_FAILED, services.metrics_probe.ERR_JMX_HOST_NOT_ALLOWED, services.metrics_probe.ERR_JMX_NOT_CONFIGURED, services.metrics_probe.ERR_RCON_NOT_CONFIGURED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe._rcon_packet, services.metrics_probe.edition_capabilities, services.metrics_probe.parse_advanced_metrics, services.metrics_probe.parse_jolokia_gc_time, services.metrics_probe.parse_jolokia_memory, services.metrics_probe.parse_prometheus_jvm, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.rcon_execute_sync, services.metrics_probe.safe_error_message
- **クラス:** _FakeRconServer, _FakeProc
- **関数:** test_rcon_packet_layout, test_rcon_execute_success, test_rcon_execute_auth_failed, test_rcon_execute_connection_failed, test_rcon_error_messages_do_not_leak_secret, test_parse_advanced_metrics_spark_format, test_parse_advanced_metrics_forge_chunks_sum, test_parse_advanced_metrics_empty, test_parse_jolokia_memory, test_parse_jolokia_gc_time, test_parse_prometheus_jvm, test_probe_jvm_metrics_not_configured, test_probe_jvm_metrics_rejects_non_loopback, test_capabilities_default_not_configured, test_capabilities_with_integrations_configured, test_probe_world_metrics_ex_forge_without_rcon, test_probe_world_metrics_ex_vanilla_without_rcon, __init__, close, __init__, send_command

### `backend/tests/test_no_redirect_slashes.py`
**概要:** バックエンドのモジュール
- **Docstring:** [F-101/F-103/F-204] トレーリングスラッシュ 307 根絶・401 i18n 化・CSV ヘッダー i18n のテスト。
- **依存関係 (Imports):** asyncio, pytest, main.app, services.i18n_helper.translate
- **クラス:** なし
- **関数:** test_no_trailing_slash_redirect, test_unauthenticated_detail_is_i18n_key, test_create_server_post_no_redirect, test_notification_csv_headers_i18n

### `backend/tests/test_player_privacy_and_org_summary.py`
**概要:** バックエンドのモジュール
- **Docstring:** [今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および
- **依存関係 (Imports):** hashlib, unittest, datetime.datetime, datetime.timedelta, datetime.timezone, unittest.mock.AsyncMock, unittest.mock.MagicMock, unittest.mock.patch, services.player_presence, sqlalchemy.column, services.metrics_player_analysis, services.metrics_player_analysis, services.metrics_permissions.filter_metrics_readable, services.metrics_permissions.filter_metrics_readable, services.metrics_retention.resolve_retention_cutoff
- **クラス:** TestPlayerPrivacyAndHashing, TestDetailConsentAndPersistence, TestMetricsPlayerDetailAnalytics, TestMultiTenantOrgSummary, TestRetentionCleanupPlayerHash, DummyPlayerSessionHash, MockPlayerSessionHash, MockPlayerSessionHash
- **関数:** test_salted_hash_irreversibility, test_different_salts_produce_different_hashes, test_salt_rotation_severs_correlation, test_whitespace_normalization, test_in_memory_presence_reset, test_detail_disabled_by_default_does_not_persist, test_detail_enabled_persists_hashes_only, test_always_enabled_returns_detail_schema, test_is_detail_enabled_is_always_true, test_new_vs_returning_ratio_calculation, test_filter_metrics_readable_hides_unauthorized_servers, test_admin_has_full_access, test_cutoff_resolution, mock_allowed_server_ids, mock_has_server_perm, __init__

### `backend/tests/test_server_control_types.py`
**概要:** バックエンドのモジュール
- **Docstring:** Minecraft サーバー各種別 (Velocity, BungeeCord, Purpur, Folia, Youer 等) の制御テスト。
- **依存関係 (Imports):** unittest.mock.AsyncMock, unittest.mock.MagicMock, pytest, models.MinecraftServer, services.minecraft.MinecraftProcess, services.minecraft_control.ensure_minecraft_process
- **クラス:** なし
- **関数:** test_stop_command_selection, test_proxy_eula_not_required

### `backend/tests/test_server_download.py`
**概要:** バックエンドのモジュール
- **Docstring:** SectorTail サーバー種別 (Category)・11種サーバーアプリ・バージョン取得・統一ダウンロードURLプレビューの単体テスト。
- **依存関係 (Imports):** __future__.annotations, asyncio, platform, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Callable, typing.Optional, httpx, pytest, core.security.get_current_user, main.app, models.MinecraftServer, schemas.ServerOut, services.server_download, services.import_engine.minecraft_detect, services.java_manager.get_required_java, services.launch_command.build_launch_preview, datetime.datetime, datetime.timezone, routers.servers
- **クラス:** なし
- **関数:** auth_override, test_categories_and_allowed_server_types_mapping, test_server_out_schema_populates_category, test_fetch_purpur_versions_and_builds_reversed, test_fetch_folia_versions_and_builds, test_fetch_velocity_versions_and_builds, test_fetch_bungeecord_versions_success_and_fallback, test_fetch_youer_versions_formats, test_fetch_youer_versions_error_raises, test_fetch_youer_builds, test_resolve_download_url_all_11_server_types, test_resolve_download_url_fallbacks_for_purpur_bungeecord_paper_youer, test_download_jar_reuses_resolve_download_url_and_follows_redirects, test_youer_preview_and_download_url_identical_and_no_legacy_fallback, test_resolve_download_url_blocks_traversal_and_ssrf, test_jenkins_unsafe_relative_path_is_sanitized, test_server_types_catalog_endpoint, test_new_version_endpoints_and_download_preview_endpoints, test_proxy_launch_args_java_version_and_import_detection, test_papermc_fill_v3_folia_and_velocity_spec, test_extract_embedded_build_from_jar_ignores_keywords_and_non_numeric, test_resolve_youer_url_ignores_server_and_non_numeric_build, handler, handler, handler, ok_handler, fail_handler, handler, handler, handler, handler, handler, handler, fake_emit_notif, patched_async_client, handler, patched_async_client, handler, fake_purpur_versions, fake_folia_versions, fake_velocity_versions, fake_bungeecord_versions, fake_youer_versions, fake_youer_builds, fake_resolve, handler

### `backend/tests/test_server_import_api.py`
**概要:** バックエンドのモジュール
- **Docstring:** [インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。
- **依存関係 (Imports):** json, os, re, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, core.i18n_helper._i18n_param, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.server_import_service, services.import_engine.archives, services.path_safety.validate_archive_members, services.path_safety.validate_archive_members, routers.servers._import_memory_values
- **クラス:** なし
- **関数:** test_i18n_param_escapes_query_breakers, test_normalize_member_name_ascii_passthrough, test_normalize_member_name_cp932_restore, test_normalize_member_name_utf8_flagged_untouched, test_normalize_member_name_reexport_backward_compat, test_validate_archive_members_blocks_zip_slip, test_validate_archive_members_allows_normal_entries, test_import_memory_values_bedrock_blank, legacy_client, test_legacy_import_api_returns_410_gone, test_new_i18n_keys_symmetric_ja_en

### `backend/tests/test_server_java_version.py`
**概要:** バックエンドのモジュール
- **Docstring:** サーバー単位の Java バージョン選択・起動解決・上書き防止・Java管理連携のテスト。
- **依存関係 (Imports):** unittest.mock.AsyncMock, unittest.mock.patch, pytest, fastapi.HTTPException, models.MinecraftServer, models.User, routers.java.remove_java_version, routers.servers.launch_preview, routers.servers.update_server, schemas.LaunchPreviewRequest, schemas.ServerUpdate, services.java_manager.delete_java, services.java_manager.get_java_usage_counts, services.java_manager.resolve_java_for_server, services.minecraft_control._build_process_for, unittest.mock.MagicMock, unittest.mock.MagicMock, unittest.mock.MagicMock, datetime.datetime, datetime.timezone, unittest.mock.MagicMock
- **クラス:** なし
- **関数:** test_resolve_java_for_server_default, test_resolve_java_for_server_specified, test_resolve_java_for_server_fallback_when_missing, test_minecraft_control_does_not_overwrite_java_version, test_java_usage_counts, test_delete_java_validation, test_delete_installed_java_endpoint_blocks_when_in_use, test_launch_preview_with_java_version, test_update_server_java_version

### `backend/tests/test_server_mods.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** pathlib.Path, pytest, httpx.AsyncClient, models.MinecraftServer, routers.server_mods._find_mod_file, routers.server_mods._get_mods_dir, routers.server_mods._get_mods_dirs, routers.server_mods_search.get_curseforge_class_id, routers.server_mods_search.get_curseforge_modloader_type, routers.server_mods_search.get_modrinth_loaders, routers.server_mods_search.get_modrinth_project_type
- **クラス:** なし
- **関数:** test_server_mods_lifecycle, test_server_mods_youer_hybrid, test_server_mods_search_loaders_mappings

### `backend/tests/test_server_mods_modpack.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **クラス:** なし
- **関数:** test_server_mods_modpack_endpoint

### `backend/tests/test_server_mods_search.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **クラス:** なし
- **関数:** test_server_mods_search_modrinth, test_server_mods_install_validation

### `backend/tests/test_server_mods_updates.py`
**概要:** バックエンドのモジュール
- **依存関係 (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **クラス:** なし
- **関数:** test_server_mods_updates_bulk_action, test_server_mods_config_candidates

### `backend/tests/test_server_tags_routing.py`
**概要:** バックエンドのモジュール
- **Docstring:** /api/servers/tags のルーティング先勝ちマッチ回避テスト。
- **依存関係 (Imports):** pytest, core.security.get_current_user, httpx.ASGITransport, httpx.AsyncClient, main.app, models.User
- **クラス:** なし
- **関数:** test_servers_tags_endpoint_not_captured_by_server_id

### `data/app-info.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/config/executable_allowlist.default.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/lang/en_US.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/lang/ja_JP.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/license/node-licenses.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/license/python-licenses.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `data/license/validation-report.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `deploy/sector-tail-backend.service`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `deploy/sector-tail-frontend.service`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/CODE_TREE_en.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/CODE_TREE_ja.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/design-tokens.json`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/licensing.en.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/licensing.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `docs/logging.md`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **種別:** その他のファイル

### `frontend/eslint.config.mjs`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/next-env.d.ts`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** なし

### `frontend/next.config.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** next
- **クラス:** なし
- **関数/コンポーネント:** origins
- **インターフェース/型:** なし

### `frontend/package-lock.json`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/package.json`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/postcss.config.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** なし

### `frontend/tsconfig.json`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/public/manifest.json`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/public/images/README.md`
**概要:** フロントエンドのモジュール
- **種別:** その他のファイル

### `frontend/scripts/generate-licenses.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** of, name, defined
- **関数/コンポーネント:** listDirEntries, execWithFallback, locateDistInfoDir, or, names, scanDistInfoLicenses, pushFile, readPythonCopyrightHolder, isLikelyLicenseText, packageCopyrightHolder, main, resolvePythonPackageDirs, guessBundledNameFromText, isDistInfoDir, parts, missing, add, getPackageJson, ensureComponentCoverage, readTextFile, fillHolderPlaceholders, resolveBackendPython, isSymlink, buildComponentLicenseText, collectBundledLicenses, ensureCopyrightHolder, resolveNodeCopyrightHolder, collectLicenseFiles, joinLicenseTexts, pyResult, coverage, aliasForLicenseToken, normalizeLicenseExpression
- **インターフェース/型:** presents, definition, displays, provided, that

### `frontend/scripts/license-i18n.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** t, loadDict, createTranslator, argIdx, detectLang
- **インターフェース/型:** なし

### `frontend/scripts/run-next.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** resolveNextBin, stream, resolvePort, closeNextLogStream, writeNextLogLine, errLine, resolveHost, openNextLogStream, resolveNextLogPath
- **インターフェース/型:** なし

### `frontend/scripts/sync-app-info.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** syncAppInfo
- **インターフェース/型:** なし

### `frontend/scripts/validate-licenses.js`
**概要:** フロントエンドのモジュール
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** missingComponents, isSuspectedTruncated, rules, validateEntry, loadTargets, isTrustedTextSource
- **インターフェース/型:** なし

### `frontend/src/app/globals.css`
**概要:** Next.js App Routerのページ/レイアウト定義
- **種別:** その他のファイル

### `frontend/src/app/layout.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** next, @/components/ClientErrorLogger, @/components/SwCleanup, @/contexts/SettingsContext, @/contexts/AuthContext, @/components/PwaHeaderColor, next/font/google, @/lib/appInfo, @/components/DynamicManifest, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** RootLayout, PageSkeleton
- **インターフェース/型:** なし

### `frontend/src/app/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/auth/MfaStepForm, @/components/about/AboutAppModal, @/contexts/AuthContext, lucide-react, @/components/ThemeToggle, @/lib/appInfo, @/lib/api, @/lib/utils, @/contexts/I18nContext, next/navigation, @/components/LanguageSelector, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** handleMfaSkip, LoginPage, handleSubmit, handleMfaSubmit, routerRef
- **インターフェース/型:** なし

### `frontend/src/app/sw.ts`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** serwist, @serwist/next/worker
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** WorkerGlobalScope

### `frontend/src/app/admin/audit/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/contexts/SettingsContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** values, AuditPage, load, res, getActionLabel
- **インターフェース/型:** なし

### `frontend/src/app/admin/delegation/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** DelegationPage, DelegationEditModal, submit, usernameMap, serverNameMap, load, renderServers, del
- **インターフェース/型:** なし

### `frontend/src/app/admin/groups/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/Tooltip, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** effectivePreview, stageRemove, stageAdd, fmtDate, load, res, GroupsPage, dirty, curMembers, master, visibleGrants, submitAll, FieldLabel, permLabelInline, unstageAdd, handleCancel, curRoles, serverNameMap, openEdit, del, GroupEditModal
- **インターフェース/型:** ServerOption, GroupTab, PendingGroupGrant

### `frontend/src/app/admin/java/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** lucide-react, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** response, download, checkRequiredJava, JavaManagementPage, handleDelete, loadInstalled
- **インターフェース/型:** JavaRuntime, SystemInfo

### `frontend/src/app/admin/roles/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/components/roles/RoleEditModal, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** RolesPage, res, load, del, names
- **インターフェース/型:** なし

### `frontend/src/app/admin/scheduler/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, lucide-react, @/components/layout/AppLayout, @/lib/schedulerUi, @/lib/api, @/components/scheduler/SchedulerProfileModal, @/contexts/I18nContext, @/lib/utils, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** toggleProfile, handleSaveProfile, runNowProfile, backupProfileResults, load, handleDeleteProfile, AdminSchedulerPage
- **インターフェース/型:** なし

### `frontend/src/app/admin/security/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, @/components/security/AdminSessionsCard, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/components/security/MfaSetupCard, react
- **クラス:** なし
- **関数/コンポーネント:** SecurityPage, revoke, load, res, revokeOthers
- **インターフェース/型:** SessionInfo

### `frontend/src/app/admin/settings/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, @/components/LoadingSpinner, @/components/discord/DiscordCredentialsPanel, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** deleteOauthClient, clients, downloadLanguageFile, load, res, applyLanguage, TzSearchModal, response, deleteLanguageFile, ENV_ROWS, AdminSettingsPage, handleLangSelect, timer, langToFlag, set, filtered, selectedLangLabel, sortedFiltered, refreshSftpStatus, reloadLanguageFiles, registered, draft, currentTzEntry, PrivacyRetentionCard, q, save, SftpHost, LangSearchModal, saveOauthClient, uploadLanguageFile, restartSftp
- **インターフェース/型:** TzEntry, Settings, EnvEntry

### `frontend/src/app/admin/users/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/users/UserEditModal, @/contexts/AuthContext, lucide-react, @/types, @/components/users/CreateUserModal, @/components/layout/AppLayout, @/lib/api, @/components/users/UserTable, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** UsersPage, load, del
- **インターフェース/型:** を優先する

### `frontend/src/app/alerts/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/lib/permissions, @/contexts/AuthContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/alerts/AlertRuleModal, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** AlertsPage, saveChannelSettings, toggleRule, load, removeRule, saveRule
- **インターフェース/型:** Rule, AlertRuleFormData

### `frontend/src/app/alerts/incidents/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/contexts/SettingsContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** AlertIncidentsPage, load, fmt
- **インターフェース/型:** なし

### `frontend/src/app/alerts/incidents/[id]/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** AlertIncidentDetailPage, doExecute, load, res, doUpdate, fmt
- **インターフェース/型:** なし

### `frontend/src/app/analytics/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/components/metrics/JvmWorldPanel, lucide-react, @/types, @/components/layout/AppLayout, @/components/metrics/ReportButton, @/lib/utils, @/components/metrics/MetricsSummaryTable, @/components/metrics/PlayerUniqueRepeatPanel, @/components/metrics/ExportPanel, @/lib/datetimeTz, @/components/metrics/SavedViewsBar, @/contexts/SettingsContext, @/components/metrics/ChangeEventForm, @/lib/metricsFormat, @/components/metrics/AutoRefreshControl, @/components/metrics/AdvancedChart, @/components/metrics/MissingDataDetailModal, react, @/components/metrics/BaselinePanel, @/components/metrics/MetricsHeatmap, @/components/metrics/KpiCards, @/lib/designTokens, @/components/metrics/CustomRangeForm, @/lib/api, @/components/metrics/PlayerAnalyticsCard, @/components/metrics/ForecastCard, @/components/metrics/ComparePanel, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** timer, kpiFields, vis, missingCount, formatMetricTime, urlInitRef, initial, seriesDefs, onVis, fmtEpoch, keys, AnalyticsPage, eventLabel, fmtTime, fmtHour
- **インターフェース/型:** ViewState, MetricsQueryParams, AnalyticsTab, ChartEvent, SeriesDef, AdvancedPoint

### `frontend/src/app/dashboard/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** StatCard, timer, running, DashboardPage
- **インターフェース/型:** なし

### `frontend/src/app/files/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** next/dynamic, framer-motion, lucide-react, @/components/layout/AppLayout, @/components/files/FileManager, @/lib/api, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, @/components/server/ServerIcon, react
- **クラス:** なし
- **関数/コンポーネント:** FilesPageInner, s, FileManager, selectServer, FilesPage
- **インターフェース/型:** なし

### `frontend/src/app/mods/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, js-cookie, @/contexts/AuthContext, lucide-react, @/types, axios, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** primaryFile, loadServers, api, openVersions, install, formatNumber, search, ModsPage
- **インターフェース/型:** ModVersion, ModHit

### `frontend/src/app/notifications/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/NotificationCenter, @/contexts/SettingsContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** isOther, parseDetail, NotificationsPage, getIcon, loadServers, handleExport, res, formatEta, sp, useTranslateNotifText
- **インターフェース/型:** SubProgressShape

### `frontend/src/app/oauth/callback/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** next/navigation, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** OAuthCallbackFallback, copyCode, retryTimer, onUnload, OAuthCallbackInner, closeTimer, OAuthCallbackPage, tryPost
- **インターフェース/型:** なし

### `frontend/src/app/servers/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, @/components/server/CreateServerModal, @/types, lucide-react, @/components/server/ServerCard, @/components/layout/AppLayout, @/lib/api, @/components/import/ImportModal, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** timer, ServersPage, handleVisibilityChange, handleDelete, DeleteModal, ghostCount
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/metrics/JvmWorldPanel, lucide-react, @/types, @/components/server/ServerMetricsPanel, next/link, @/components/layout/AppLayout, @/lib/utils, @/lib/permissions, @/contexts/AuthContext, @/components/server/ServerQuickLinks, next/navigation, @/components/server/ServerIcon, @/components/server/ServerBackupQuickPanel, @/contexts/SettingsContext, @/lib/serverTypes, @/components/LoadingSpinner, react-hot-toast, react, @/components/server/MotdPreview, @/lib/api, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** value, loadLiveStatus, splitLastStartedLabel, get, toFullDateTimeLabel, restoreBackup, res, parseJvmMemoryToMb, handleForceKill, ActionButton, formatUptime, timeStr, handleAcceptEula, formatMemoryValue, ServerDetailPage, timer, prevStatus, handleDownloadJar, toTzLabel, tick, uptimeNow, serverAction, decodeStoredMotd, pollTasks, loadBackups, InfoCard
- **インターフェース/型:** InfoIconName

### `frontend/src/app/servers/[id]/backup/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/hooks/useBackupHistory, framer-motion, @/lib/notificationStore, lucide-react, @/types, @/components/backup/BackupHistoryList, @/components/layout/AppLayout, @/lib/utils, @/lib/permissions, @/components/backup/BackupProfileModal, @/contexts/AuthContext, @/hooks/useServerPageTitle, next/navigation, react-hot-toast, react, @/components/BackButton, @/components/backup/RestoreModal, @/lib/api, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** set, storageLabelKey, handleSaveProfile, found, handleUpload, availableStorageTypes, runProfile, handleDeleteProfile, handleRestore, filteredBackups, openRestoreModal, normalizePreset, BackupPage, downloadBackup, deleteBackup
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/console/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/components/BackButton, js-cookie, @/contexts/AuthContext, @/components/console/ConsoleInput, lucide-react, @/hooks/useServerPageTitle, @/components/console/ConsoleViewer, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** ConsolePage, handleSendCommand, onOnline, connect, onVisibilityChange, enterHttpFallback, stopWsRetry, tryReconnectWsRef, pollStatus, tryReconnectWs, handleForceStop, clearLogs, downloadLogs, handleRestart, refreshLogsHttp, resetWsFallback, stopLogPolling, handleStop, handleStart
- **インターフェース/型:** ServerStatus

### `frontend/src/app/servers/[id]/edit/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** next/dynamic, @/components/editor/EditorContainer, @/components/PermissionGate, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react
- **クラス:** なし
- **関数/コンポーネント:** EditorPage, toggleTheme, detail, EditorContainer, handleThemeChange
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/files/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** next/dynamic, @/components/BackButton, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/components/files/FileManager, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner
- **クラス:** なし
- **関数/コンポーネント:** FilesPage, FileManager
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/mods/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/BackButton, js-cookie, @/components/server/ModSearchModal, @/contexts/AuthContext, lucide-react, axios, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** handleFileUpload, checkUpdates, relevant, previousTasksCount, openConfig, filenames, toggleAll, performSingleUpdate, ServerModsPage, toUpdate, toggleSelection, rollbackMod, bulkUpdate, fetchMods, bulkAction, handleTaskStarted, formData, data, fetchTasks, currentNames
- **インターフェース/型:** InstalledMod, UpdateInfo

### `frontend/src/app/servers/[id]/players/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** @/components/BackButton, @/contexts/AuthContext, lucide-react, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** PlayersPage, act
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/scheduler/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** framer-motion, @/components/BackButton, @/lib/permissions, @/contexts/AuthContext, lucide-react, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/schedulerUi, @/lib/api, @/components/scheduler/SchedulerProfileModal, @/contexts/I18nContext, @/lib/utils, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** toggleProfile, handleSaveProfile, runNowProfile, ServerSchedulerPage, load, handleDeleteProfile
- **インターフェース/型:** なし

### `frontend/src/app/servers/[id]/settings/page.tsx`
**概要:** Next.js App Routerのページ/レイアウト定義
- **依存関係 (Imports):** lucide-react, @/types, @/components/server/ServerCategoryAppSelector, @/components/layout/AppLayout, next/link, @/components/server/MotdField, @/lib/utils, @/lib/permissions, @/components/server/ServerTagManager, @/contexts/AuthContext, next/navigation, @/lib/motd, @/lib/serverTypes, @/components/LoadingSpinner, @/components/discord/DiscordCredentialsPanel, react-hot-toast, react, @/components/BackButton, @/lib/api, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** parts, timer, regenerateRcon, recommendedMajor, getRecommendedJava, save, isCustomJavaMissing, autoTags, load, handleDelete, ServerSettingsPage, testWebhook
- **インターフェース/型:** なし

### `frontend/src/components/BackButton.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** next/link, lucide-react, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** BackButton
- **インターフェース/型:** Props

### `frontend/src/components/ClientErrorLogger.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/api, @/hooks/useMonacoTheme, @/lib/logger, react
- **クラス:** なし
- **関数/コンポーネント:** handleUnhandledRejection, isBenignBrowserError, handleWindowError, serializeRejectionReason, ClientErrorLogger, errorMsg, IGNORED_ERROR_PATTERNS, obj
- **インターフェース/型:** なし

### `frontend/src/components/DynamicManifest.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/lib/appInfo, @/lib/utils, react
- **クラス:** なし
- **関数/コンポーネント:** onTheme, build, lastDefaultTitleRef, DynamicManifest
- **インターフェース/型:** なし

### `frontend/src/components/I18nLoadingSplash.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/appInfo, @/contexts/i18nFallbacks, react
- **クラス:** なし
- **関数/コンポーネント:** I18nLoadingSplash, resolveSplashLang
- **インターフェース/型:** SplashLang

### `frontend/src/components/LanguageSelector.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** langToFlag, filtered, LanguageSelector, q, handleSelect, offset, currentLabel
- **インターフェース/型:** LanguageSelectorProps

### `frontend/src/components/LoadingSpinner.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** Spinner, PuffySpinnerVisual, PuffySpinner, LoadingSpinner
- **インターフェース/型:** Props

### `frontend/src/components/NotificationCenter.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/lib/notificationStore, lucide-react, next/link, @/lib/api, @/contexts/I18nContext, next/navigation, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** parseDetail, ProgressBar, statusBadgeLabel, useNotificationPoller, toggleDetail, translateNotifText, isOtherKey, translateApiDetail, getIcon, NotificationCenter, grouped, detail, handleCancel, toggleGroup, running, formatEta, notifications, sp
- **インターフェース/型:** SubProgressShape, の表示は変更しない, NotificationItem, Props

### `frontend/src/components/PermissionGate.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, @/contexts/AuthContext, react
- **クラス:** なし
- **関数/コンポーネント:** PermissionGate
- **インターフェース/型:** Props

### `frontend/src/components/PwaHeaderColor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** mo, apply, readPageBg, PwaHeaderColor, onMq, onTheme
- **インターフェース/型:** なし

### `frontend/src/components/ReauthModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/lib/reauth, react
- **クラス:** なし
- **関数/コンポーネント:** cancel, handler, ReauthModal, submit
- **インターフェース/型:** なし

### `frontend/src/components/SwCleanup.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** keys, SwCleanup, PURGE_VERSION, regs
- **インターフェース/型:** なし

### `frontend/src/components/TaskOverlay.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/lib/api, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** formatDetail, ProgressBar, isUrl, shortenUrl, TaskPopup, filename, translateI18nText, handleVisibilityChange, useTaskPoller, poll, running, sp, handleTaskStarted, TaskOverlay
- **インターフェース/型:** Props, BgTask

### `frontend/src/components/ThemeToggle.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** ThemeToggle, toggleTheme, onThemeChange
- **インターフェース/型:** なし

### `frontend/src/components/TimezonePicker.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/SettingsContext, lucide-react, @/lib/api, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** TzSearchModal, formatOffsetBadge, cancelled, filtered, q, TimezonePicker, currentEntry
- **インターフェース/型:** TzEntry, Props

### `frontend/src/components/Tooltip.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react-dom, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** onScroll, tipId, Tooltip, onTriggerKeyDown, onTriggerClick, onKey, normalizeText, onDoc
- **インターフェース/型:** PositionState, Props

### `frontend/src/components/about/AboutAppModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/lib/appInfo, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** renderNodeDetail, renderAppTab, AboutAppModal, toggleRow, intervalId, pythonItems, renderExternalLink, cacheKey, fetchWithTimeout, renderLicenseText, throwHttpError, renderRow, loadDetail, retrySummary, update, renderPythonDetail, nodeItems, loadMoreRef, classifyLicenseError, renderBundled, tRef, onKey, data, renderDetailRow, renderOssTab
- **インターフェース/型:** ReactNode, LicenseSummary, TabKey, Ecosystem, DetailState

### `frontend/src/components/alerts/AlertRuleModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** next, m, emptyForm, submit, set, minuteToTime, AlertRuleModal, timeToMinute
- **インターフェース/型:** Props, AlertRuleFormData

### `frontend/src/components/auth/MfaStepForm.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/security/QrCode, framer-motion
- **クラス:** なし
- **関数/コンポーネント:** MfaStepForm
- **インターフェース/型:** MfaStepFormProps

### `frontend/src/components/backup/BackupHistoryList.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/SettingsContext, lucide-react, @/types, @/lib/utils, @/contexts/I18nContext, @/components/LoadingSpinner
- **クラス:** なし
- **関数/コンポーネント:** backupCardKey, BackupHistoryList
- **インターフェース/型:** Props

### `frontend/src/components/backup/BackupPathTree.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** BackupPathTree, result, cancelled, ancestor, expand, expandAncestorExcluding, checkboxRef, coveredByAncestor, useTreeCtx, toggleNode, ctxValue, visibleItems, registerLoaded, next, isDescendantOf, hasDescendant, filtered, PathNode, isHiddenForBackupTree, HIDDEN_FILE_NAMES, computeState
- **インターフェース/型:** Props, SelState, TreeCtxValue, NodeProps

### `frontend/src/components/backup/BackupProfileModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/backup/BackupTaskEditor, lucide-react, @/types, @/components/backup/BackupPathTree, @/contexts/I18nContext, @/components/backup/BackupStorageTargetsEditor, react
- **クラス:** なし
- **関数/コンポーネント:** onCurrentChange, submit, parseJson, handleBackdropMouseDown, handleOAuthCompleted, handleTargetModeChange, BackupProfileModal, handleBackdropMouseUp, NumberField, handleChange, initializedRef, normalizePreset, tabs, persistDraft, handleBlur
- **インターフェース/型:** TargetMode, Props, Tab

### `frontend/src/components/backup/BackupRunProfileModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** normalizePreset, BackupRunProfileModal
- **インターフェース/型:** Props

### `frontend/src/components/backup/BackupStorageTargetsEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/backup/destination/AuthStateBadge, lucide-react, @/types, @/components/backup/destination/DestinationBrowserModal, @/lib/api, @/lib/authState, @/contexts/I18nContext, @/components/backup/destination/DestinationForms, react-hot-toast, uuid, react
- **クラス:** なし
- **関数/コンポーネント:** normalized, remove, testConnection, index, commit, waitForOAuthMessage, sorted, refreshOAuth, cleanup, parseCredentials, emptyTarget, next, add, timeoutTimer, startOAuth, popupTimer, openFolderPicker, stripMaskedSecrets, BackupStorageTargetsEditor, onStorage, move, onMessage, consumeBridge, derived, accept
- **インターフェース/型:** Props

### `frontend/src/components/backup/BackupTaskEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** updateKind, lines, commandLines, firstAction, optionLabel, BackupTaskEditor, deriveSelected, hasCommandEntry, updateCommandText
- **インターフェース/型:** Props, SelectedKind

### `frontend/src/components/backup/RestoreModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** RestoreModal, TriStateCheckbox, arr, collapseAll, submit, deriveSourceUi, res, detectPreviewErrorKey, buildTree, toggleNode, toggleExpand, StopConfirmDialog, visible, computeNodeState, visibleTree, dfs, sorted, filterTree, expandAll, buildTargetPaths, collectLeaves, results, selectionSummary, formatBytes, decorated, tree, ref, sortRec, blocked, data, TreeRow
- **インターフェース/型:** TreeNode, return, SourceUiState, NodeState, Props, PreviewItem, PreviewResponse, TreeRowProps

### `frontend/src/components/backup/destination/AuthStateBadge.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** ConnectionResultBadge, AuthStateBadge
- **インターフェース/型:** Entry

### `frontend/src/components/backup/destination/DestinationBrowserModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/lib/authState, @/contexts/I18nContext, @/components/backup/destination/DestinationForms, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** handleEnter, buildBreadcrumbs, stripMaskedSecrets, cursor, key, handleConfirm, handleUp, humanizeBackendErrorKey, breadcrumbs, handleSearchSubmit, buildOverrideTarget, handleRefresh, DestinationBrowserModal, preflightError
- **インターフェース/型:** Props

### `frontend/src/components/backup/destination/DestinationForms.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/backup/destination/AuthStateBadge, lucide-react, @/types, @/lib/authState, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** S3Form, OneDriveForm, file, GoogleDriveForm, SmbForm, FtpCommonFields, Field, FtpForm, Label, DestinationAuthFooter, RootPathField, helperLabelByType, maskPlaceholder, SftpForm, DestinationForm, LocalForm, useStorageTypeLabel, DropboxForm, FtpsForm, READONLY_INPUT, OAuthCommonFields
- **インターフェース/型:** FormProps

### `frontend/src/components/console/ConsoleFilter.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** handleClickOutside, ConsoleFilter, toggleCategory, ref, clearFilters
- **インターフェース/型:** Props

### `frontend/src/components/console/ConsoleInput.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** trimmed, sendCommand, handleKeyDown, ConsoleInput, navigateHistory
- **インターフェース/型:** Props

### `frontend/src/components/console/ConsoleViewer.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, ./ConsoleFilter, @/contexts/I18nContext, @/lib/logClassifier, react
- **クラス:** なし
- **関数/コンポーネント:** parts, prevMatch, scrollToBottom, classifier, parseI18nLine, filteredLogs, scrollToLine, ConsoleViewer, lineColor, HighlightedLine, handleScroll, nextMatch, scrollToTop, cats, indices
- **インターフェース/型:** Props

### `frontend/src/components/discord/DiscordCredentialEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/Tooltip, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** DiscordCredentialEditor, handleSubmit
- **インターフェース/型:** Props

### `frontend/src/components/discord/DiscordCredentialInheritModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/Tooltip, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** DiscordCredentialInheritModal, src, source, handleSelectSource, handleSubmit
- **インターフェース/型:** Props

### `frontend/src/components/discord/DiscordCredentialsPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/Tooltip, lucide-react, ./DiscordCredentialInheritModal, @/lib/scheduler/taskTypes, @/lib/api, @/contexts/I18nContext, ./DiscordCredentialEditor, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** toggleEnabled, filtered, openCreate, handleSubmit, handleInheritSubmit, load, openEdit, gres, DiscordCredentialsPanel, handleDelete
- **インターフェース/型:** Props

### `frontend/src/components/editor/BackupConfirmModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** BackupConfirmModal
- **インターフェース/型:** Props

### `frontend/src/components/editor/EditorContainer.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, ./EncodingConfirmModal, ./MonacoEditorWrapper, ./MonacoDiffWrapper, @/hooks/useEditorState, ./UnsavedConfirmModal, next/navigation, ./EditorTabs, ../LoadingSpinner, @/hooks/useVisualViewport, @/hooks/useFileTree, ./EditorSidebar, @/hooks/useMonacoTheme, @/hooks/useAutoSave, ./EditorStatusBar, react-hot-toast, react, ./BackupConfirmModal, ./EditorToolbar, @/lib/api, @/contexts/I18nContext, @/lib/logger
- **クラス:** なし
- **関数/コンポーネント:** handleUnhandledRejection, safeStringify, handleSaveRequest, handleConfirmSaveAndClose, handleGotoLine, handleKeyDown, tab, handleOpenFile, isMonacoNoise, handleCloseRequest, handleFormat, performSave, content, target, handleExitRequest, safeRunAction, hasDirty, handleEncodingConvert, handleSearch, editorRef, handleConfirmCloseWithoutSaving, exists, EditorContainer, handleError
- **インターフェース/型:** Props

### `frontend/src/components/editor/EditorSidebar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/hooks/useFileTree, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** renderTree, EditorSidebar
- **インターフェース/型:** Props

### `frontend/src/components/editor/EditorStatusBar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/editorUtils, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** EditorStatusBar
- **インターフェース/型:** Props

### `frontend/src/components/editor/EditorTabs.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/hooks/useEditorState, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** EditorTabs
- **インターフェース/型:** Props

### `frontend/src/components/editor/EditorToolbar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** EditorToolbar
- **インターフェース/型:** Props

### `frontend/src/components/editor/EncodingConfirmModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** EncodingConfirmModal
- **インターフェース/型:** Props

### `frontend/src/components/editor/MonacoDiffWrapper.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/editorUtils, @/hooks/useMonacoTheme, @/components/LoadingSpinner, @monaco-editor/react
- **クラス:** なし
- **関数/コンポーネント:** handleBeforeMount, MonacoDiffWrapper
- **インターフェース/型:** Props

### `frontend/src/components/editor/MonacoEditorWrapper.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/editorUtils, @/hooks/useMonacoTheme, @monaco-editor/react, @/components/LoadingSpinner, react
- **クラス:** なし
- **関数/コンポーネント:** handleEditorDidMount, handleEditorBeforeMount, MonacoEditorWrapper
- **インターフェース/型:** Props

### `frontend/src/components/editor/UnsavedConfirmModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** UnsavedConfirmModal
- **インターフェース/型:** Props

### `frontend/src/components/files/FileActionBar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/lib/archiveUtils
- **クラス:** なし
- **関数/コンポーネント:** ActionButton, FileActionBar
- **インターフェース/型:** Props

### `frontend/src/components/files/FileBreadcrumbs.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react
- **クラス:** なし
- **関数/コンポーネント:** FileBreadcrumbs
- **インターフェース/型:** Props

### `frontend/src/components/files/FileContextMenu.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/lib/archiveUtils, lucide-react, @/types, react
- **クラス:** なし
- **関数/コンポーネント:** handle, handleClickOutside, handleEsc, FileContextMenu, handleReflow, MenuItem, raf
- **インターフェース/型:** ContextMenuState, Props

### `frontend/src/components/files/FileEditorModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** handleSave, FileEditorModal, handleKeyDown
- **インターフェース/型:** Props

### `frontend/src/components/files/FileList.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, ./FileRow, lucide-react, @/types, @/hooks/useFileManager, react
- **クラス:** なし
- **関数/コンポーネント:** handleDragOver, handleDragEnter, handleDrop, handleDragLeave, SortIcon, FileList
- **インターフェース/型:** Props

### `frontend/src/components/files/FileManager.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/types, ./FileList, @/lib/permissions, @/hooks/useFileSelection, @/contexts/AuthContext, next/navigation, ./FileActionBar, @/contexts/SettingsContext, ./FileContextMenu, @/hooks/useFileOperations, react-hot-toast, react, ./TransferModal, ./FileToolbar, @/hooks/useFileManager, ./FileBreadcrumbs, @/lib/api, ./RenameModal
- **クラス:** なし
- **関数/コンポーネント:** handleItemClick, openEditor, handleNewFolder, isEditable, FileManager, handleContextMenuAction
- **インターフェース/型:** Props

### `frontend/src/components/files/FileRow.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/lib/utils, react
- **クラス:** なし
- **関数/コンポーネント:** handleCheckboxClick, handleTouchEnd, handleContextMenu, isEditable, handleTouchStart, FileRow, handleTouchMove
- **インターフェース/型:** Props

### `frontend/src/components/files/FileToolbar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/hooks/useFileManager, @/hooks/useFileOperations
- **クラス:** なし
- **関数/コンポーネント:** FileToolbar
- **インターフェース/型:** Props

### `frontend/src/components/files/RenameModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** RenameModal, handleEsc, submit
- **インターフェース/型:** Props

### `frontend/src/components/files/TransferModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, @/lib/api, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** destDirs, handleExecute, destServer, TransferModal, loadDestDir, breadcrumbs, handleStart, res, names
- **インターフェース/型:** Props, ConflictStrategy, EligibleServer, Operation

### `frontend/src/components/icons/JavaCupIcon.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** JavaCupIcon
- **インターフェース/型:** JavaCupIconProps

### `frontend/src/components/import/ImportModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/logger, framer-motion, ./useImportSession, @/lib/notificationStore, lucide-react, @/components/server/ServerCategoryAppSelector, @/lib/serverTypes, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/importUpload, ./LocalServerDirectoryPicker, react-hot-toast, @/components/server/McVersionSelector, react
- **クラス:** なし
- **関数/コンポーネント:** t, handleLocalSubmit, active, ImportModal, v, handleCommit, patchField, entries, startUpload, data, CompletedMessage, handler, onDrop, selectSource, handleError, applyCreateResponse
- **インターフェース/型:** が判明した際にも連動, Props, const, が返った場合は, FolderEntry

### `frontend/src/components/import/LocalServerDirectoryPicker.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** fetchDirectories, res, found, LocalServerDirectoryPicker
- **インターフェース/型:** LocalDirectoryItem, Props

### `frontend/src/components/import/useImportSession.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/logger, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** patchSession, refresh, useImportSession, commitSession, data, flushPatch, clearPatchError, tick, sendPatch, cancelSession
- **インターフェース/型:** ImportSessionState, UseImportSessionResult

### `frontend/src/components/layout/AppLayout.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/AuthContext, @/components/ReauthModal, @/components/layout/Sidebar, @/components/layout/Header, @/components/PermissionGate, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, react
- **クラス:** なし
- **関数/コンポーネント:** AppLayout, routerRef
- **インターフェース/型:** AppLayoutProps

### `frontend/src/components/layout/Header.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/NotificationCenter, react, lucide-react, @/lib/appInfo, @/contexts/I18nContext, @/components/users/UserSettingsModal
- **クラス:** なし
- **関数/コンポーネント:** toggleTheme, Header
- **インターフェース/型:** HeaderProps

### `frontend/src/components/layout/Sidebar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/NotificationCenter, @/components/about/AboutAppModal, @/components/icons/JavaCupIcon, @/contexts/AuthContext, lucide-react, next/link, @/lib/appInfo, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, react
- **クラス:** なし
- **関数/コンポーネント:** Sidebar, next, visibleNavItems, TaskBadge, isNavItemActive, renderSidebarContent, handleThemeChange, handleClick, timerRef, handleNavStart, allHrefs, detail, toggleDark, handler, hasLongerMatch, NavLink, visibleAdminItems, NavigationOverlay
- **インターフェース/型:** NavItem

### `frontend/src/components/metrics/AdvancedChart.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsAnomaly, @/types, @/lib/designTokens, @/lib/metricsFormat, recharts, @/lib/chartColors, react
- **クラス:** なし
- **関数/コンポーネント:** allEvents, def, onUp, bandsMap, active, AdvancedChart, groups, g, label, chartData, axisOf
- **インターフェース/型:** をそのまま表示, Props, ChartEvent, SeriesDef, AdvancedPoint, MetricUnit

### `frontend/src/components/metrics/AutoRefreshControl.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, react
- **クラス:** なし
- **関数/コンポーネント:** AutoRefreshControl, timer, delaySec
- **インターフェース/型:** Props

### `frontend/src/components/metrics/BaselinePanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** BaselinePanel, cancelled, fmt
- **インターフェース/型:** なし

### `frontend/src/components/metrics/ChangeEventForm.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** ChangeEventForm, TYPES, submit
- **インターフェース/型:** なし

### `frontend/src/components/metrics/ComparePanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/types, @/lib/designTokens, @/lib/metricsFormat, recharts, @/lib/api, @/lib/utils, react
- **クラス:** なし
- **関数/コンポーネント:** id, ComparePanel, rows, toggle, epochs, fmtVal
- **インターフェース/型:** MetricKey, MetricUnit, Props

### `frontend/src/components/metrics/CustomRangeForm.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/datetimeTz, react
- **クラス:** なし
- **関数/コンポーネント:** CustomRangeForm, apply, FUTURE_SKEW_MS
- **インターフェース/型:** Props

### `frontend/src/components/metrics/ExportPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/components/LoadingSpinner, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** run, ExportPanel
- **インターフェース/型:** ExportFormat, ExportState

### `frontend/src/components/metrics/ForecastCard.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** ForecastCard, cancelled
- **インターフェース/型:** なし

### `frontend/src/components/metrics/JvmWorldPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, recharts, @/types, @/lib/designTokens
- **クラス:** なし
- **関数/コンポーネント:** JvmWorldPanel, capOf, hasGc, reasonText, hasWorld, noteBox, hasJvm
- **インターフェース/型:** Props, Cap

### `frontend/src/components/metrics/KpiCards.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, @/types
- **クラス:** なし
- **関数/コンポーネント:** KpiCards, stat
- **インターフェース/型:** Props

### `frontend/src/components/metrics/MetricsChart.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** recharts, @/types, @/lib/designTokens
- **クラス:** なし
- **関数/コンポーネント:** hasData, MetricsChart
- **インターフェース/型:** ChartPoint, Props

### `frontend/src/components/metrics/MetricsHeatmap.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, @/types, @/lib/designTokens, react
- **クラス:** なし
- **関数/コンポーネント:** grid, MetricsHeatmap, hours, c, cellColor
- **インターフェース/型:** Props, MetricUnit

### `frontend/src/components/metrics/MetricsSummaryTable.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, @/types
- **クラス:** なし
- **関数/コンポーネント:** stateLabel, MetricsSummaryTable, cell, missingLabel
- **インターフェース/型:** Props

### `frontend/src/components/metrics/MissingDataDetailModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/types, react
- **クラス:** なし
- **関数/コンポーネント:** tpsNotMeasured, errorRows, statusCounts, fieldRows, missingTimes, MissingDataDetailModal
- **インターフェース/型:** Props

### `frontend/src/components/metrics/PlayerAnalyticsCard.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, @/types
- **クラス:** なし
- **関数/コンポーネント:** PlayerAnalyticsCard, item
- **インターフェース/型:** Props

### `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/types, @/lib/metricsFormat, @/lib/api, @/lib/utils, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** fetchSettings, kpiBox, PlayerUniqueRepeatPanel, handleRotateSalt, res
- **インターフェース/型:** Props

### `frontend/src/components/metrics/PrivacyConsentModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, lucide-react, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** PrivacyConsentModal, handleSubmit
- **インターフェース/型:** Props

### `frontend/src/components/metrics/ReportButton.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/lib/api, js-cookie, react
- **クラス:** なし
- **関数/コンポーネント:** downloadPdf, openHtml, ReportButton
- **インターフェース/型:** なし

### `frontend/src/components/metrics/SavedViewsBar.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** remove, SavedViewsBar, save, res
- **インターフェース/型:** なし

### `frontend/src/components/roles/RoleEditModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/server-scope/ServerScopeEditor, framer-motion, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** RoleEditModal, submit, renderSection, alive, grouped, toggle, sortEntries
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/ExecutionControlEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./execution/useExecutionCandidates, @/components/Tooltip, ./NumberDraftInput, ./execution/TagSelector, @/contexts/I18nContext, ./execution/ExclusiveGroupPicker, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** ExecutionControlEditor, set, FieldLabel
- **インターフェース/型:** Props, FlagDef

### `frontend/src/components/scheduler/NumberDraftInput.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./useNumberDraft
- **クラス:** なし
- **関数/コンポーネント:** NumberDraftInput
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/SchedulerPreviewPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/SettingsContext, react, @/lib/api, @/contexts/I18nContext, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** run, SchedulerPreviewPanel, res
- **インターフェース/型:** SchedulerDefinitions, Props, NormalizedProfileConfig

### `frontend/src/components/scheduler/SchedulerProfileModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, ./SchedulerPreviewPanel, @/lib/scheduler/taskDefinitions, ./ExecutionControlEditor, lucide-react, ./SchedulerScheduleTab, ./conditions/ConditionGroupEditor, ./useSchedulerProfileForm, ./SchedulerTaskList, ./TargetsEditor, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** SchedulerProfileModal, validateForSubmit, isBlank, submit
- **インターフェース/型:** が空のままなら未選択エラー, Props, Tab, が未選択

### `frontend/src/components/scheduler/SchedulerScheduleTab.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./cron/CronBuilder, @/components/Tooltip, ./useNumberDraft, @/contexts/SettingsContext, @/contexts/I18nContext, @/components/TimezonePicker, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** jitterDraft, setSched, delayDraft, handleTimezoneChange, currentKindDef, intervalDraft, handleRunAtChange, SchedulerScheduleTab, FieldLabel
- **インターフェース/型:** Props, NormalizedProfileConfig, CronPresetDef, ScheduleKindDef

### `frontend/src/components/scheduler/SchedulerTaskList.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, @/lib/scheduler/discordTemplates, ./tasks/TaskItemEditor, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** add, remove, move, update, showEmptyHint, replace, SchedulerTaskList
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/TargetsEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/scheduler, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** TargetsEditor, toggleServer, set
- **インターフェース/型:** 等を簡易タグとして扱う, Props

### `frontend/src/components/scheduler/useNumberDraft.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** normalized, useNumberDraft, commit, parseNumber, setText
- **インターフェース/型:** UseNumberDraftOptions

### `frontend/src/components/scheduler/useSchedulerProfileForm.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/api, @/lib/scheduler, react
- **クラス:** なし
- **関数/コンポーネント:** safeJsonArray, arr, discordTemplates, update, taskDefs, taskCategories, run, buildSubmitPayload, data, presetOptions, res, taskMeta, useSchedulerProfileForm, updateConfig
- **インターフェース/型:** SchedulerDefinitions, SchedulerTaskItem, SchedulerFormState, DiscordCredentialSetSafe, SchedulerProfileLite, DiscordTemplateDef, NormalizedProfileConfig, TaskCommonMetaDefaults

### `frontend/src/components/scheduler/conditions/ConditionGroupEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./ConditionRow, lucide-react, @/lib/scheduler, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** updateChild, children, removeChild, addGroup, ConditionGroupEditor, addLeaf
- **インターフェース/型:** SchedulerDefinitions, ConditionLeaf, ConditionNode, ConditionGroup, Props

### `frontend/src/components/scheduler/conditions/ConditionModifierPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ../NumberDraftInput, @/components/Tooltip, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** ConditionModifierPanel
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/conditions/ConditionRow.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, react, lucide-react, ./ConditionModifierPanel, ./ConditionValueInput, @/contexts/I18nContext, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** categoryKinds, filteredOperators, firstKind, onKindChange, k, ConditionRow, update, currentKindDef, operators, INPUT_CLS, currentCatDef, tOrEmpty
- **インターフェース/型:** Props, as

### `frontend/src/components/scheduler/conditions/ConditionValueInput.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** ConditionValueInput, tOrEmpty
- **インターフェース/型:** Props, as, ごとに

### `frontend/src/components/scheduler/cron/CronAdvancedMode.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/scheduler, ./CronFieldEditor, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** CronAdvancedMode, set
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/cron/CronBuilder.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react, ./CronAdvancedMode, ./CronEasyMode, ./CronDirectInput, @/lib/api, @/contexts/I18nContext, @/lib/scheduler
- **クラス:** なし
- **関数/コンポーネント:** CronBuilder, updateFromEasy, run, validation, updateFromRaw, updateFromFields
- **インターフェース/型:** Props, CronPresetDef, CronFieldsState

### `frontend/src/components/scheduler/cron/CronDirectInput.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** CronDirectInput
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/cron/CronEasyMode.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, ../NumberDraftInput, @/lib/scheduler, react
- **クラス:** なし
- **関数/コンポーネント:** preset, apply, CronEasyMode, applyWeekly, applyMonthly, applyDaily
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/cron/CronFieldEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, ../NumberDraftInput, @/lib/scheduler, react
- **クラス:** なし
- **関数/コンポーネント:** labelOf, CronFieldEditor, initialFor, cur, items
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/execution/ExclusiveGroupPicker.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** ExclusiveGroupPicker, handleSelect, merged
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/execution/TagSelector.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./useExecutionCandidates, react
- **クラス:** なし
- **関数/コンポーネント:** commitFreeInput, TagSelector, selected, savedOnly, knownSet, toggle, list
- **インターフェース/型:** Props, GroupRow

### `frontend/src/components/scheduler/execution/useExecutionCandidates.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** useExecutionCandidates, ids, serverTags, serverTagGroups, results, run, data, extractGroups
- **インターフェース/型:** 由来, から自動収集, ServerTagGroups, ServerLite, ExecutionCandidates

### `frontend/src/components/scheduler/tasks/TaskCommonMetaEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ../NumberDraftInput, @/lib/scheduler/taskTypes, @/components/Tooltip, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** TaskCommonMetaEditor
- **インターフェース/型:** Props

### `frontend/src/components/scheduler/tasks/TaskDynamicForm.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, @/lib/scheduler/discordTemplates, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, ./TaskFieldInputs, react
- **クラス:** なし
- **関数/コンポーネント:** prevTemplateRef, cred, TaskDynamicForm, renderField, lastInheritedRef, channelIdHelper, FieldRow, visibleFields, computeChannelIdHelper, effectiveBackups
- **インターフェース/型:** ChannelIdHelper, Props, FieldRowProps

### `frontend/src/components/scheduler/tasks/TaskFieldInputs.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/scheduler/taskDefinitions, lucide-react, @/lib/scheduler/taskTypes, ../useNumberDraft, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** isSensitive, remove, WeekdaysInput, BoolInput, EmbedFieldsInput, has, SchedulerProfileSelectInput, ColorInput, INPUT_CLS, setOne, HeadersInput, TimeInput, IntInput, StringInput, SecretInput, next, add, srv, filtered, normalizeHex, toggle, DateTimeInput, setPair, ServerSelectInput, DiscordCredentialSelectInput, BackupProfileSelectInput, s, TextareaInput, tryTranslate, EnumInput
- **インターフェース/型:** ServerSelectProps, SchedulerProfileSelectProps, BackupSelectProps, BaseProps, DiscordCredSelectProps

### `frontend/src/components/scheduler/tasks/TaskItemEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, ./TaskDynamicForm, lucide-react, ./TaskCommonMetaEditor, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** TaskItemEditor, tasksForCat
- **インターフェース/型:** が解決できているなら, は無効になり得るので, と, が空のままカテゴリだけ選んでも値が保存されず, が空, が変わった場合に追従する, が選ばれていればそちらを優先, が変わった場合, から派生したカテゴリ, Props, が反映されたとき, から派生

### `frontend/src/components/security/AdminSessionsCard.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/SettingsContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** revoke, alive, load, res, regionLabel, AdminSessionsCard
- **インターフェース/型:** UserOption, AdminSessionInfo

### `frontend/src/components/security/MfaSetupCard.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/security/QrCode, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** toggleDismissed, startSetup, MfaSetupCard, disable, confirm
- **インターフェース/型:** なし

### `frontend/src/components/security/QrCode.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** qrcode, react
- **クラス:** なし
- **関数/コンポーネント:** QrCode, cancelled
- **インターフェース/型:** なし

### `frontend/src/components/server/CreateServerModBedrockFields.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/server/useCreateServerVersions, lucide-react, @/types, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** visible, CreateServerModBedrockFields
- **インターフェース/型:** Props

### `frontend/src/components/server/CreateServerModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/lib/createServerPayload, @/lib/notificationStore, lucide-react, @/types, @/components/server/ServerCategoryAppSelector, @/components/server/useCreateServerVersions, @/lib/serverTypes, @/lib/api, @/components/server/CreateServerVersionFields, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** cancelled, submit, CreateServerModal, INPUT_CLS, handleServerTypeChange, isProxy, setMcVersion, defaultVer
- **インターフェース/型:** CreateServerFormState, CreateServerModalProps

### `frontend/src/components/server/CreateServerVersionFields.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/types, @/components/server/useCreateServerVersions, @/components/server/DownloadUrlPreview, @/contexts/I18nContext, @/components/server/CreateServerModBedrockFields
- **クラス:** なし
- **関数/コンポーネント:** renderSimpleVersionSelect, CreateServerVersionFields
- **インターフェース/型:** Props

### `frontend/src/components/server/DownloadUrlPreview.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/types, axios, @/lib/api, @/lib/utils, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** timer, DownloadUrlPreview, ready, canRequestPreview, res
- **インターフェース/型:** DownloadUrlPreviewProps

### `frontend/src/components/server/McVersionSelector.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/I18nContext, lucide-react, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** updateSnapshots, McVersionSelector, displayOptions, loadVersions, effectiveSnapshots
- **インターフェース/型:** McVersionItem, Props

### `frontend/src/components/server/ModSearchModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, js-cookie, lucide-react, @/lib/api, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** ModSearchModal, file, confirmInstall, toggleDep, fetchDetails, handleInstallClick, data
- **インターフェース/型:** ModSearchModalProps

### `frontend/src/components/server/MotdEditorModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/motd, @/components/server/MotdPreview, lucide-react, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** result, insertBreak, copyEncoded, lineCount, encoded, MotdEditorModal, insertFormat, applyInsert, insertColor, handleSave, errors, formatIcon
- **インターフェース/型:** MotdEditorModalProps

### `frontend/src/components/server/MotdField.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/motd, @/components/server/MotdEditorModal, @/components/server/MotdPreview, lucide-react, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** MotdField
- **インターフェース/型:** MotdFieldProps

### `frontend/src/components/server/MotdPreview.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/motd, react
- **クラス:** なし
- **関数/コンポーネント:** MotdPreview, obfuscateChar, lines, segmentStyle
- **インターフェース/型:** MotdPreviewProps

### `frontend/src/components/server/ServerBackupQuickPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/SettingsContext, lucide-react, @/types, next/link, @/lib/api, @/lib/utils, @/components/backup/BackupRunProfileModal, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** ServerBackupQuickPanel, openModal, hasProfiles, runProfile
- **インターフェース/型:** Props

### `frontend/src/components/server/ServerCard.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/components/server/ServerIcon, @/contexts/AuthContext, lucide-react, @/types, next/link, @/components/TaskOverlay, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** runningTask, restart, start, stop, forceKill, ServerCard
- **インターフェース/型:** Props, const, ではなく

### `frontend/src/components/server/ServerCategoryAppSelector.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/serverIcon, @/types, @/lib/serverTypes, @/lib/utils, @/contexts/I18nContext, react
- **クラス:** なし
- **関数/コンポーネント:** handleCategoryChange, ServerCategoryAppSelector
- **インターフェース/型:** ServerCategoryAppSelectorProps, 変更コールバック, が変化した場合に第1段階カテゴリを連動

### `frontend/src/components/server/ServerIcon.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/types, @/lib/serverIcon, react
- **クラス:** なし
- **関数/コンポーネント:** ServerIcon
- **インターフェース/型:** Props

### `frontend/src/components/server/ServerMetricsPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/lib/metricsFormat, recharts, @/types, @/lib/designTokens
- **クラス:** なし
- **関数/コンポーネント:** hasTps, ServerMetricsPanel
- **インターフェース/型:** Props

### `frontend/src/components/server/ServerQuickLinks.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, next/link, @/lib/utils, @/lib/permissions
- **クラス:** なし
- **関数/コンポーネント:** visibleLinks, href, ServerQuickLinks, label
- **インターフェース/型:** Props

### `frontend/src/components/server/ServerTagManager.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** ./useServerTags, @/contexts/I18nContext, lucide-react, react
- **クラス:** なし
- **関数/コンポーネント:** handleAdd, handleConfirmEdit, ServerTagManager, handleStartEdit, handleCancelEdit
- **インターフェース/型:** Props

### `frontend/src/components/server/useCreateServerVersions.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/server/useVersionBuildPair, @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** safeReleases, installers, visible, filtered, getDefaultVersionForType, fallback, initMc, firstStable, res, releases, useCreateServerVersions
- **インターフェース/型:** BuildChannelItem, NeoForgeVersionItem, NeoForgeMeta

### `frontend/src/components/server/useServerTags.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/types, @/lib/api, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** remove, useServerTags, update, prev, err, validate, create, normalize, res, reload
- **インターフェース/型:** UseServerTagsResult

### `frontend/src/components/server/useVersionBuildPair.ts`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** cancelled, useVersionBuildPair
- **インターフェース/型:** UseVersionBuildPairOptions

### `frontend/src/components/server-scope/ServerScopeEditor.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** scope, save, ServerScopeEditor, alive, toggle, getPayload
- **インターフェース/型:** ServerScopeEditorHandle, Props

### `frontend/src/components/users/CreateUserModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, ./UserPermissionPanel, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, ./UserRoleSelector, react
- **クラス:** なし
- **関数/コンポーネント:** toggleRole, submit, CreateUserModal, selectedPermKeys, alive
- **インターフェース/型:** Props

### `frontend/src/components/users/PasswordChangeModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/components/security/MfaSetupCard, react
- **クラス:** なし
- **関数/コンポーネント:** PasswordChangeModal, submit
- **インターフェース/型:** Props

### `frontend/src/components/users/UserEditModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** framer-motion, @/contexts/AuthContext, ./UserPermissionPanel, lucide-react, @/types, ./UserMfaPanel, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, ./UserRoleSelector, react
- **クラス:** なし
- **関数/コンポーネント:** uroles, grantsSaveRef, toggleRole, submit, currentIds, alive, handleCancel, UserEditModal
- **インターフェース/型:** Props

### `frontend/src/components/users/UserMfaPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/AuthContext, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** UserMfaPanel, forceReset, load, res, savePolicy
- **インターフェース/型:** MfaState

### `frontend/src/components/users/UserPermissionPanel.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/components/Tooltip, @/contexts/AuthContext, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** UserPermissionPanel, stageRemove, stageAdd, fmtDate, load, sourceBadge, globalDeny, combined, originalCount, dirty, master, scopeLabel, visibleGrants, FieldLabel, rel, persistChanges, remaining, unstageAdd, allowSids, permLabel, permLabelByKey, denySids, serverNameMap, mergedEffective, adds, globalAllow
- **インターフェース/型:** ServerOption, Props, PendingGrant

### `frontend/src/components/users/UserRoleSelector.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** UserRoleSelector
- **インターフェース/型:** Props

### `frontend/src/components/users/UserSettingsModal.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/AuthContext, lucide-react, react-hot-toast, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/LanguageSelector, react
- **クラス:** なし
- **関数/コンポーネント:** renderPw, savePassword, UserSettingsModal, applyLanguage
- **インターフェース/型:** なし

### `frontend/src/components/users/UserTable.tsx`
**概要:** 再利用可能なReactコンポーネント
- **依存関係 (Imports):** @/contexts/AuthContext, lucide-react, @/types, @/lib/utils, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** canEditTarget, isSuper, UserTable, fmt
- **インターフェース/型:** Props

### `frontend/src/contexts/AuthContext.tsx`
**概要:** React Contextを用いた状態管理
- **依存関係 (Imports):** @/types, @/lib/api, js-cookie, react
- **クラス:** なし
- **関数/コンポーネント:** useAuth, hasPermission, t, refreshUser, logout, loginWithMfa, AuthProvider, grants, res, login, hasServerPermission, hasGroupGrant
- **インターフェース/型:** AuthContextType, PermissionGrantBrief, AuthUser

### `frontend/src/contexts/I18nContext.tsx`
**概要:** React Contextを用いた状態管理
- **依存関係 (Imports):** react, @/lib/api, @/components/I18nLoadingSplash, react-hot-toast, ./i18nFallbacks
- **クラス:** なし
- **関数/コンポーネント:** t, onStorage, fetchLanguages, I18nProvider, match, data, useI18n, fetchLang, detectBrowserLang, applyLang, markReady, getFallback, watchdog, getNestedValue
- **インターフェース/型:** I18nContextType

### `frontend/src/contexts/SettingsContext.tsx`
**概要:** React Contextを用いた状態管理
- **依存関係 (Imports):** @/lib/api, @/lib/utils, react
- **クラス:** なし
- **関数/コンポーネント:** SettingsProvider, getToken, patchSettings, res, formatDateTZ, useAppSettings, reload
- **インターフェース/型:** SettingsContextType, AppSettings

### `frontend/src/contexts/i18nFallbacks.ts`
**概要:** React Contextを用いた状態管理
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** LangData

### `frontend/src/hooks/useAutoSave.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** timerRef, useAutoSave
- **インターフェース/型:** なし

### `frontend/src/hooks/useBackupHistory.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **クラス:** なし
- **関数/コンポーネント:** useResolveProfileName, onCompleted, stopPolling, POLL_DURATION_AFTER_TASK_MS, scheduleNextPoll, computePollInterval, isOtherProfileName, onStarted, useBackupHistory
- **インターフェース/型:** UseBackupHistoryResult

### `frontend/src/hooks/useEditorState.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/lib/logger, react
- **クラス:** なし
- **関数/コンポーネント:** next, useEditorState, updateContent, toggleReadOnly, parsedTabs, closeFile, draftKey, activeTab, existing, dirtyTabs, markSaved
- **インターフェース/型:** EditorTab

### `frontend/src/hooks/useFileManager.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** react-hot-toast, @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** useFileManager, handleSort, sortedItems, loadDir
- **インターフェース/型:** SortKey, SortDirection, ViewMode

### `frontend/src/hooks/useFileOperations.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** react-hot-toast, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** handleBatchMove, handleBatchCopy, handleBatchDelete, handleExtract, handleRename, handlePaste, handleDownload, handleUpload, handleBatchDownload, handleCompress, useFileOperations, handleBatchExtract
- **インターフェース/型:** ClipboardState

### `frontend/src/hooks/useFileSelection.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/types, react
- **クラス:** なし
- **関数/コンポーネント:** toggleSelection, selectAll, clearSelection, useFileSelection
- **インターフェース/型:** なし

### `frontend/src/hooks/useFileTree.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/types, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** children, useFileTree, findNode, loadRoot, res, updateTree, toggleNode
- **インターフェース/型:** TreeNode

### `frontend/src/hooks/useMonacoTheme.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/lib/designTokens, @/lib/logger, @monaco-editor/react, react
- **クラス:** なし
- **関数/コンポーネント:** active, useMonacoTheme, existingLangs, registerMonacoCustomThemes, isMonacoCancelation
- **インターフェース/型:** Monaco

### `frontend/src/hooks/useServerPageTitle.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** @/contexts/I18nContext, @/lib/appInfo, @/lib/api, react
- **クラス:** なし
- **関数/コンポーネント:** useServerPageTitle, cancelled, title
- **インターフェース/型:** なし

### `frontend/src/hooks/useVisualViewport.ts`
**概要:** カスタムReactフック
- **依存関係 (Imports):** react
- **クラス:** なし
- **関数/コンポーネント:** handleResize, useVisualViewport
- **インターフェース/型:** なし

### `frontend/src/lib/api.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** js-cookie, axios, @/lib/logger, @/lib/reauth, @/contexts/i18nFallbacks, react-hot-toast
- **クラス:** なし
- **関数/コンポーネント:** javaApi, delegationApi, playerApi, alertApi, res, transferApi, discordApi, serverScopeApi, groupApi, backupDestApi, pick, settingsApi, isDocumentHidden, getWsBase, sftpApi, form, reportsApi, roleApi, notificationApi, clearAuthCookie, isBackgroundNetworkError, getApiBase, consoleApi, discordCredentialsApi, serverApi, SERVER_ICON_PATH_RE, serverIconApi, setAuthCookie, api, serverTagApi, authApi, languageApi, securityApi, schedulerApi, resolveBuiltinMessage, viewsApi, cookieOptions, backupApi
- **インターフェース/型:** LangData, MetricsQueryParams, AxiosRequestConfig

### `frontend/src/lib/appInfo.generated.json`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **種別:** その他のファイル

### `frontend/src/lib/appInfo.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./appInfo.generated.json
- **クラス:** なし
- **関数/コンポーネント:** resolveLocalizedText, sanitize, matchedKey
- **インターフェース/型:** LicenseInfo, AppInfo, CopyrightInfo

### `frontend/src/lib/archiveUtils.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** areAllExtractable, isExtractableArchive
- **インターフェース/型:** なし

### `frontend/src/lib/authState.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/types
- **クラス:** なし
- **関数/コンポーネント:** missing, nextActionHint, nowSec, readCredentials, deriveAuthState, isOAuthType, canBrowseDestination, isSecretPresent, nextActionHintKey
- **インターフェース/型:** なし

### `frontend/src/lib/chartColors.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** なし

### `frontend/src/lib/createServerPayload.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/serverTypes, @/types, @/components/server/useCreateServerVersions
- **クラス:** なし
- **関数/コンポーネント:** buildCreateServerPayload
- **インターフェース/型:** CreateServerFormState, const

### `frontend/src/lib/datetimeTz.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** formatEpochInTz, wallTimeToUtcIso, offsetAt, get
- **インターフェース/型:** なし

### `frontend/src/lib/designTokens.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** なし

### `frontend/src/lib/editorUtils.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** getLanguageFromPath, getWordCount, getCharCount, getLineCount, detectLineEnding
- **インターフェース/型:** なし

### `frontend/src/lib/importUpload.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/api
- **クラス:** UploadSourceChangedError
- **関数/コンポーネント:** assertSourceUnchanged, buildFolderManifest, sha256Hex, collectDropEntries, files, queue, readBatch, uploadArchiveChunks, normalizeRelPath, uploadFolderFiles, collectDirectoryEntry, worker, digest, f, reader, collectDroppedFiles, collectPickerEntries
- **インターフェース/型:** FolderUploadResult, ImportResumeState, FolderManifest, ArchiveUploadResult, FolderEntry

### `frontend/src/lib/logClassifier.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** FabricLogClassifier, BedrockLogClassifier, ForgeLogClassifier, PaperLogClassifier, CommonLogClassifier
- **関数/コンポーネント:** getClassifier
- **インターフェース/型:** ILogClassifier

### `frontend/src/lib/logger.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** getConfiguredLogLevel, shouldOutputToConsole, stringifyArg, shouldSendWithDebounce, isErrorLike, dispatchToBackend, logger, normalizeLogLevel, writeConsole, extractMessageAndStack, resolveApiBase
- **インターフェース/型:** LogLevel, LogLevelInput, ClientLogPayload

### `frontend/src/lib/metricsAnomaly.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/components/metrics/AdvancedChart
- **クラス:** なし
- **関数/コンポーネント:** calculateBollingerBands, variance, mean, extractAnomalyEvents
- **インターフェース/型:** BollingerBandData, SensitivityLevel

### `frontend/src/lib/metricsFormat.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** formatPercent, formatDuration, formatMs, formatKbps, formatTps, formatCount, formatByUnit, formatMb
- **インターフェース/型:** MetricUnit

### `frontend/src/lib/motd.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** decodeMotdFromProperties, lines, escapeNonAscii, normalizeBedrockServerName, encodeMotdForProperties, requiresUnicodeEscape, insertCodeAt, insertNewlineAt, validateJavaMotd, parseMotdToLines, validateBedrockServerName
- **インターフェース/型:** MotdStyle, MotdSegment, MotdColor, MotdFormat

### `frontend/src/lib/notificationStore.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/api, @/components/NotificationCenter, react-hot-toast
- **クラス:** なし
- **関数/コンポーネント:** subscribeNotifications, queuedImmediate, wasRunning, pollOnce, startNotificationPolling, dispatchCompletionEvents, scheduleNext, currentInterval, getNotificationsSnapshot, notificationsAreEqual, justCompleted, refreshNotificationsNow, listeners, emit
- **インターフェース/型:** なし

### `frontend/src/lib/permissions.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** isServerScopedPermission, isServerInScope
- **インターフェース/型:** ServerPermissionKey

### `frontend/src/lib/reauth.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/api, axios
- **クラス:** なし
- **関数/コンポーネント:** setReauthToken, requestReauth, getReauthToken, onCompleted, onCancelled, completed, isReauthRequired, withReauth, cleanup
- **インターフェース/型:** なし

### `frontend/src/lib/schedulerUi.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/scheduler, @/contexts/I18nContext
- **クラス:** なし
- **関数/コンポーネント:** schedulerTaskNeedsServer, buildSchedulerTriggerSummary, buildSchedulerLastRunLabel, schedulerTaskTypeOptions
- **インターフェース/型:** Translator

### `frontend/src/lib/serverIcon.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/lib/api, axios, @/lib/logger
- **クラス:** なし
- **関数/コンポーネント:** getDefaultServerIcon, fetchServerIconUrl, revokeServerIconUrl
- **インターフェース/型:** 用の汎用フォールバックアイコン, の場合, からデフォルトアイコンのパスを返す

### `frontend/src/lib/serverTypes.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** @/types
- **クラス:** なし
- **関数/コンポーネント:** getCategoryByServerType, getDefaultServerTypeForCategory, allowed, isProxyServerType, isServerType
- **インターフェース/型:** なし

### `frontend/src/lib/utils.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** clsx, tailwind-merge, @/contexts/i18nFallbacks
- **クラス:** なし
- **関数/コンポーネント:** builtinLookup, formatBytes, langToBcp47, tag, cn, formatDate, formatUptime, extractErrorMessage, fb, i, detail, formatDateShort
- **インターフェース/型:** LangData, ClassValue

### `frontend/src/lib/scheduler/cron.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./types
- **クラス:** なし
- **関数/コンポーネント:** ok, values, parseField, parseCronToFields, fieldHumanText, buildField, dayName, validateCronSyntax, buildCronFromFields, parseToken
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/datetimeLocal.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** isoToDatetimeLocal, datetimeLocalToIso, getZonedParts, resolveEffectiveTimezone, formatIsoForDisplay, reencodeIsoForTimezone, formatOffset, pad2, getTimezoneOffsetMinutes
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/defaults.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./types
- **クラス:** なし
- **関数/コンポーネント:** defaultConditions, defaultCronField, defaultProfileConfig, newId, defaultCronFields, newConditionGroup, defaultTargets, newConditionLeaf, defaultSchedule, defaultExecutionControl
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/describe.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./types, ./datetimeLocal
- **クラス:** なし
- **関数/コンポーネント:** describeLeaf, isGroup, describeSchedule, describeConditions, describeExecution, humanWeekdays, isAny, weekdayIndex, tokens, pad2, formatValue, body, describeCronSchedule, applyModifiers
- **インターフェース/型:** DescribeScheduleOptions, Translator, as

### `frontend/src/lib/scheduler/discordTemplates.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./taskTypes
- **クラス:** なし
- **関数/コンポーネント:** applyDiscordTemplate, tryFill, list, findDiscordTemplate
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/index.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/migrate.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./cron, ./types, ./defaults
- **クラス:** なし
- **関数/コンポーネント:** serializeProfileConfig, migrateLeafShape, sanitizeConditionTree, migrateTriggerConfig, mergeWithDefaults, isObsoleteCondition
- **インターフェース/型:** なし

### `frontend/src/lib/scheduler/taskDefinitions.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./taskTypes
- **クラス:** なし
- **関数/コンポーネント:** findTaskDefinition, newSchedulerTask, resolveTaskType, categoryOfTask, visibleFieldsForParams, prunedParamsForDefs, serializeTaskArray, normalizeHeaders, params, prunedParams, newTaskUid, isDisabledWhenSatisfied, migrateTaskArray, applyTaskTypeChange, splitBasicAdvanced, normalizeEmbedFields, isShowWhenSatisfied, findCategoryDef, tasksByCategory, visibleFields, normalizeWeekdays, migrateSingleTask
- **インターフェース/型:** 名のエイリアス, 名

### `frontend/src/lib/scheduler/taskTypes.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** SchedulerTaskItem, TaskDefinition, DiscordCredentialSetSafe, SchedulerProfileLite, TaskFieldType, DiscordTemplateDef, EmbedFieldPair, HeaderPair, TaskContext, TaskFieldDef, TaskCommonMetaDefaults, ShowWhen, TaskCategoryDef, TaskDanger

### `frontend/src/lib/scheduler/types.ts`
**概要:** フロントエンドのユーティリティ・APIクライアント
- **依存関係 (Imports):** ./taskTypes
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** SchedulerDefinitions, ConditionGroup, CronFieldSpec, CronFieldMode, TargetSelector, ConditionValueType, ExecutionControl, CronPreviewResult, ConditionKindDef, ScheduleKind, ConditionLeaf, ConditionNode, ScheduleSpec, CategoryDef, ScheduleKindDef, NormalizedProfileConfig, CronPresetDef, OperatorDef, CronFieldsState

### `frontend/src/types/index.ts`
**概要:** TypeScriptの型定義
- **依存関係 (Imports):** なし
- **クラス:** なし
- **関数/コンポーネント:** なし
- **インターフェース/型:** RoleBrief, DataQuality, UserPermissionGrant, CompareNormalize, UptimeSummary, TokenResponse, GroupMemberBrief, BackupStorageType, Backup, SavedView, MetricBucketMetric, User, ServerScope, BrowseResult, MetricServerState, RestoreSource, HeatmapField, AuditLog, MetricTpsStatus, LaunchPreview, BackupCompressionPreset, OrganizationSummary, RestoreSourceUnavailableReason, BackupProfile, DownloadPreview, BackupStorageTarget, GroupRoleBrief, ServerStatus, MetricCollectionStatus, GroupPermissionGrant, MinecraftServer, JavaRuntime, ScheduledTask, EffectivePermission, BaselineWindow, FileItem, MetricAggregate, ServerStatusInfo, RestoreSourceKind, DailyUUTrendItem, Metric, SystemInfo, DelegationSummary, CompareSeries, Role, Group, DelegationRule, ServerTag, Heatmap, BaselineCompare, ServerSummaryItem, MetricsCapabilities, BackupDestinationAuthState, ForecastPrediction, ServerCategory, Permission, PlayerDetailSettings, MetricsResponse, MetricBucket, Forecast, MetricsCompareResponse, OrgSummaryItem, MetricsSummaryResponse, RemoteEntry, HeatmapCell, ConnectionTestResult, ServerType, BackupTaskItem, MetricCapability, PlayerAnalysis

### `scripts/check_app_info_sync.py`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **Docstring:** check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター
- **依存関係 (Imports):** __future__.annotations, json, sys, tomllib, pathlib.Path, typing.Any
- **クラス:** なし
- **関数:** main

### `scripts/check_design.py`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **Docstring:** check_design.py — Sector-Tail デザイン一貫性リンター
- **依存関係 (Imports):** __future__.annotations, re, sys, pathlib.Path
- **クラス:** なし
- **関数:** is_allowed_line, is_allowed_file, main

### `scripts/generate_code_tree.py`
**概要:** プロジェクトの設定やドキュメント、スクリプト
- **依存関係 (Imports):** os, ast, re
- **クラス:** なし
- **関数:** get_tree, parse_python_file, parse_ts_js_file, summarize_path, main
