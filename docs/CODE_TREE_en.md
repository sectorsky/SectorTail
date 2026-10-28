# SectorTail Code Tree and Specifications

## 1. Directory Tree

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

## 2. File Details

### `AGENTS.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `CONTRIBUTING.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `DESIGN.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `LICENSE`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `README.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `fix_cloud.py`
**Summary:** Project configuration, documentation, or scripts
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `fix_next_config.py`
**Summary:** Project configuration, documentation, or scripts
- **Dependencies (Imports):** re
- **Classes:** None
- **Functions:** None

### `pyproject.toml`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `setup-termux.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `setup-ubuntu.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `setup-windows.ps1`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-termux-dev.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-termux-prod.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-termux.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-ubuntu-dev-concurrently.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-ubuntu-dev.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-ubuntu-prod.sh`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-windows-dev.bat`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `start-windows-prod.bat`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `backend/database.py`
**Summary:** Backend module
- **Dependencies (Imports):** logging, os, core.config.settings, sqlalchemy.event, sqlalchemy.text, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, sqlalchemy.orm.DeclarativeBase, models, core.security.hash_password, models.User, sqlalchemy.select, services.permission_service
- **Classes:** Base
- **Functions:** init_db, create_default_admin, create_default_roles_and_permissions, get_db, migrate_metrics_retention_days

### `backend/main.py`
**Summary:** Backend module
- **Dependencies (Imports):** warnings, asyncio, logging, contextlib.asynccontextmanager, core.config.APP_VERSION, core.config.settings, core.logging.get_logger, core.logging.setup_logging, core.logging.unify_uvicorn_loggers, core.rate_limiter.limiter, database.create_default_admin, database.create_default_roles_and_permissions, database.init_db, database.migrate_metrics_retention_days, fastapi.FastAPI, fastapi.Request, fastapi.middleware.cors.CORSMiddleware, fastapi.responses.JSONResponse, routers.alerts, routers.audit, routers.auth, routers.backup, routers.console, routers.delegation, routers.discord_bot, routers.discord_credentials, routers.files, routers.groups, routers.import_local, routers.import_sessions, routers.java, routers.metrics, routers.metrics_admin, routers.metrics_export, routers.metrics_views, routers.notifications, routers.players, routers.reports, routers.roles, routers.scheduler, routers.security, routers.servers, routers.transfer, routers.users, routers.admin_logs.router, routers.i18n.router, routers.licenses.router, routers.mods.router, routers.server_mods.router, routers.server_mods_search.router, routers.server_mods_updates.router, routers.server_scope.router, routers.server_tags.router, routers.settings.router, routers.system.router, routers.tasks.router, routers.users_me.me_router, services.discord_service.DiscordService, services.metrics_retention.retention_cleanup_loop, services.metrics_service.MetricsCollector, services.scheduler_service.SchedulerService, services.sftp_service.sftp_router, slowapi._rate_limit_exceeded_handler, slowapi.errors.RateLimitExceeded, uvicorn.middleware.proxy_headers.ProxyHeadersMiddleware, database.AsyncSessionLocal, services.permission_service, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.update, services.alert_service.start_alert_engine, services.metrics_downsample.rollup_loop, services.grant_expiry_service.grant_expiry_loop, services.download_ticket_service, services.import_session_service, services.alert_service.stop_alert_engine, uvicorn, services.sftp_service.SFTPService, core.security.verify_password, database.AsyncSessionLocal, models.User, sqlalchemy.select, database.AsyncSessionLocal, models.User, services.mfa_service, sqlalchemy.select
- **Classes:** None
- **Functions:** lifespan, health_check, global_exception_handler

### `backend/models.py`
**Summary:** Database ORM model definitions
- **Docstring:** SQLAlchemy データモデル定義。
- **Dependencies (Imports):** uuid, datetime.datetime, datetime.timezone, core.ids.new_uuid7, database.Base, sqlalchemy.BigInteger, sqlalchemy.Boolean, sqlalchemy.DateTime, sqlalchemy.Float, sqlalchemy.ForeignKey, sqlalchemy.Index, sqlalchemy.Integer, sqlalchemy.String, sqlalchemy.Text, sqlalchemy.UniqueConstraint, sqlalchemy.orm.Mapped, sqlalchemy.orm.mapped_column, sqlalchemy.orm.relationship
- **Classes:** User, Role, Permission, RolePermission, UserRole, MinecraftServer, ServerTag, DiscordCredentialSet, BackupProfile, Backup, SchedulerProfile, Notification, ScheduledTask, ServerMetric, AuditLog, RoleServerScope, UserPermissionGrant, AppSetting, Usergroup, GroupMember, GroupRole, GroupPermissionGrant, DelegationRule, OAuthClientSecret, UserSession, AlertRule, AlertIncident, AlertIncidentEntry, ServerMetricEvent, MetricRollup, SavedView, PlayerSessionHash, ImportSession, ImportTask
- **Functions:** utcnow

### `backend/requirements-dev.txt`
**Summary:** Backend module
- **Type:** Other file

### `backend/requirements-termux.txt`
**Summary:** Backend module
- **Type:** Other file

### `backend/requirements.txt`
**Summary:** Backend module
- **Type:** Other file

### `backend/schemas.py`
**Summary:** Backend module
- **Docstring:** Pydantic スキーマ定義。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Literal, typing.Optional, pydantic.BaseModel, pydantic.ConfigDict, pydantic.Field, pydantic.computed_field, pydantic.field_serializer, pydantic.model_validator
- **Classes:** LoginRequest, TokenResponse, UserCreate, UserUpdate, RoleBrief, UserOut, PasswordChangeSelf, PasswordChangeAdmin, RoleServerScopeSet, RoleServerScopeOut, RoleCreate, RoleUpdate, RoleOut, PermissionOut, UserRoleAssign, ServerCreate, ServerUpdate, ServerOut, LaunchPreviewRequest, LaunchPreviewOut, DownloadPreviewRequest, DownloadPreviewOut, ServerTypeMetadataOut, ServerTypesCatalogOut, ServerTagCreate, ServerTagUpdate, ServerTagOut, ConsoleCommand, BackupCreate, BackupOut, BackupProfileCreate, BackupProfileOut, SchedulerProfileCreate, SchedulerProfileOut, SchedulerCronPreviewRequest, SchedulerProfilePreviewRequest, SchedulerExternalEvent, NotificationOut, TaskCreate, TaskOut, MetricOut, MetricsResponseOut, MetricAggregateOut, DataQualityOut, UptimeSummaryOut, MetricsSummaryOut, MetricCapability, MetricsCapabilitiesOut, ServerSummaryItemOut, DailyUUTrendItem, PlayerAnalysisOut, PlayerDetailSettingsIn, PlayerDetailSettingsOut, OrgSummaryItemOut, OrgSummaryOut, HeatmapCellOut, HeatmapOut, CompareSeriesOut, MetricsCompareOut, AuditLogOut, FileTransferRequest, TransferConflictCheckRequest, DiscordCredentialSetCreate, DiscordCredentialSetUpdate, DiscordCredentialSetInherit, DiscordCredentialSetOut, UserPermissionGrantSet, GroupCreate, GroupUpdate, GroupMemberBrief, GroupRoleBrief, GroupOut, GroupMembersSet, GroupRolesSet, GroupPermissionGrantSet, DelegationRuleCreate, DelegationRuleUpdate, DelegationRuleOut, UserPermissionGrantOut, MfaVerifyRequest, MfaBootstrapRequest, MfaConfirmRequest, MfaDismissRequest, MfaDisableRequest, MfaStatusOut, MfaSetupDismissedRequest, ReauthRequest, ReauthResponse, SessionOut, AdminSessionOut, MfaPolicySetRequest, MfaUserStateOut, AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertIncidentOut, AlertIncidentsResponse, AlertIncidentUpdateRequest, AlertIncidentEntryOut, AlertIncidentDetailOut, AlertCapabilitiesOut, AlertActionExecuteRequest, MetricEventOut, MetricsEventsResponse, MetricBucketMetricOut, MetricBucketOut, AggregateResponseOut, BaselineWindowOut, BaselineCompareOut, ForecastPredictionOut, ForecastOut, MetricChangeEventCreate, SavedViewCreate, SavedViewUpdate, SavedViewOut, AnomalyBandPointOut, AnomalyEventOut, AnomalyDetectionResponseOut, ImportErrorDetail, ImportSessionCreate, ImportSessionPatch, ImportSessionCommit, ImportLocalCreate, ImportLocalDirectoryItem, ImportLocalDirectoriesOut, ImportSessionOut
- **Functions:** status

### `backend/core/__init__.py`
**Summary:** Core utilities like settings, auth, and logging
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/core/config.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** Core configuration using pydantic-settings
- **Dependencies (Imports):** json, warnings, pathlib.Path, typing.Any, typing.ClassVar, typing.List, typing.Union, pydantic.BaseModel, pydantic.Field, pydantic.field_validator, pydantic_settings.BaseSettings, pydantic_settings.SettingsConfigDict
- **Classes:** CopyrightConfig, LocalizedText, LicenseSummary, LicenseConfig, AppInfoConfig, Settings
- **Functions:** parse_cors, parse_database_url, parse_log_level, parse_log_dir, clamp_non_negative_log_ints, is_default_secret

### `backend/core/crypto.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** 小さな対称暗号ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, base64, hashlib, json, logging, typing.Any, cryptography.fernet.Fernet, cryptography.fernet.InvalidToken, core.config.settings
- **Classes:** None
- **Functions:** encrypt_str, decrypt_str, encrypt_dict, decrypt_dict

### `backend/core/dependencies.py`
**Summary:** Core utilities like settings, auth, and logging
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.Optional, database.get_db, fastapi.Depends, models.User, sqlalchemy.ext.asyncio.AsyncSession, core.security.get_current_user, core.security.oauth2_scheme, core.security.oauth2_scheme_optional, core.security.require_admin, core.security.require_reauth
- **Classes:** None
- **Functions:** None

### `backend/core/i18n_helper.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** [TSK-BUG-C] i18n パラメタエスケープユーティリティ。
- **Dependencies (Imports):** __future__.annotations, urllib.parse.quote
- **Classes:** None
- **Functions:** None

### `backend/core/ids.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。
- **Dependencies (Imports):** os, time, uuid
- **Classes:** None
- **Functions:** new_uuid7

### `backend/core/logging.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** SectorTail バックエンド共通ロギング設定 (責務別ディレクトリ分割・自動zip圧縮アーカイブ対応)。
- **Dependencies (Imports):** __future__.annotations, logging, os, re, shutil, sys, time, zipfile, datetime.date, datetime.datetime, datetime.timedelta, logging.handlers.RotatingFileHandler, pathlib.Path, typing.Any, typing.Optional, typing.Union, .config, core.config
- **Classes:** SensitiveDataFilter, CategoryFilter, MaskingFormatter, SafeRotatingFileHandler, DailyCategoryFileHandler, SectorTailLogger
- **Functions:** resolve_log_level, classify_logger_category, ensure_log_directories, get_category_log_path, get_instance_log_path, mask_sensitive_text, archive_and_cleanup_logs, get_logger, log_fatal, fatal, unify_uvicorn_loggers, setup_logging, filter, __init__, filter, format, __init__, shouldRollover, doRollover, emit, __init__, emit

### `backend/core/platform_utils.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** プラットフォーム検出ユーティリティ
- **Dependencies (Imports):** __future__.annotations, os, platform, time, psutil, psutil
- **Classes:** None
- **Functions:** is_termux, is_windows, is_linux, psutil_disk_root, clamp_cpu_percent, cpu_percent_safe, process_cpu_percent_safe, termux_cpu_percent, termux_memory_info, termux_disk_usage

### `backend/core/rate_limiter.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** [F-021] slowapi Limiter の共有インスタンス。
- **Dependencies (Imports):** slowapi.Limiter, slowapi.util.get_remote_address
- **Classes:** None
- **Functions:** None

### `backend/core/security.py`
**Summary:** Core utilities like settings, auth, and logging
- **Docstring:** Security utilities: JWT, password hashing, RBAC.
- **Dependencies (Imports):** uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Callable, argon2.PasswordHasher, argon2.exceptions.InvalidHashError, argon2.exceptions.VerificationError, argon2.exceptions.VerifyMismatchError, fastapi.Depends, fastapi.Header, fastapi.HTTPException, fastapi.status, fastapi.security.OAuth2PasswordBearer, joserfc.jwt, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, joserfc.jwk.import_key, joserfc.jwt.JWTClaimsRegistry, core.config.settings, models.User, sqlalchemy.select, services.session_service, services.session_registry, database.get_db, services.mfa_service.REAUTH_SCOPE, database.get_db, services.permission_service, database.get_db, services.permission_service
- **Classes:** None
- **Functions:** decode_access_token, hash_password, verify_password, create_access_token, authenticate_token, get_current_user, require_admin, require_permission, require_reauth, require_server_permission

### `backend/routers/__init__.py`
**Summary:** API endpoint routing definitions
- **Docstring:** ルーターパッケージ。
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/routers/admin_logs.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Admin log download router — トラブルシューティング用の管理者限定ログ取得 API。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, re, shutil, tempfile, zipfile, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Iterator, typing.Literal, typing.Optional, core.config, core.dependencies.AdminUser, core.logging.get_category_log_path, core.logging.get_logger, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.status, fastapi.responses.StreamingResponse
- **Classes:** None
- **Functions:** resolve_safe_log_path, list_admin_logs, download_admin_logs

### `backend/routers/alerts.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [第4回追加: 監査 Phase2] アラートルール / インシデント / 通知能力 API。
- **Dependencies (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.AlertIncident, models.AlertIncidentEntry, models.AlertRule, models.AuditLog, models.MinecraftServer, models.User, schemas.AlertActionExecuteRequest, schemas.AlertCapabilitiesOut, schemas.AlertIncidentDetailOut, schemas.AlertIncidentEntryOut, schemas.AlertIncidentOut, schemas.AlertIncidentsResponse, schemas.AlertIncidentUpdateRequest, schemas.AlertRuleCreate, schemas.AlertRuleOut, schemas.AlertRuleUpdate, services.alert_engine, services.alert_notify, services.alert_service, services.audit_service, services.permission_service, services.audit_service.AuditAction, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** get_alert_capabilities, list_rules, create_rule, update_rule, delete_rule, toggle_rule, list_incidents, get_incident, update_incident, execute_incident_action

### `backend/routers/audit.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Audit log router
- **Dependencies (Imports):** typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, models.AuditLog, models.User, sqlalchemy.or_, sqlalchemy.select
- **Classes:** None
- **Functions:** list_audit_actions, list_audit_logs

### `backend/routers/auth.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Auth router
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, core.dependencies.CurrentUser, core.dependencies.DbSession, core.rate_limiter.limiter, core.security.create_access_token, core.security.decode_access_token, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, fastapi.status, fastapi.security.OAuth2PasswordRequestForm, models.User, schemas.MfaBootstrapRequest, schemas.MfaDismissRequest, schemas.MfaVerifyRequest, schemas.RoleBrief, schemas.TokenResponse, services.audit_service, services.mfa_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** login, mfa_bootstrap, mfa_skip, mfa_dismiss, mfa_verify, me, logout

### `backend/routers/backup.py`
**Summary:** API endpoint routing definitions
- **Docstring:** バックアップ API ルーター。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, shutil, tempfile, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Body, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.UploadFile, fastapi.responses.FileResponse, models.Backup, models.BackupProfile, models.MinecraftServer, models.Notification, models.User, schemas.BackupProfileCreate, services.backup_service, services.backup_archiver.calculate_hashes, services.backup_destinations.DESTINATION_TYPES, services.backup_destinations.SUPPORTED_TYPE_SET, services.backup_destinations.build_oauth_start, services.backup_destinations.exchange_oauth_callback, services.backup_destinations.find_target, services.backup_destinations.parse_targets_raw, services.backup_destinations.refresh_oauth, services.backup_destinations.reorder_targets, services.backup_state.is_job_running, services.backup_state.register_cancel_event, services.backup_state.request_cancel, services.notification_service.NotificationService, services.storage_service.StorageService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, services.alert_events, database.AsyncSessionLocal, models.BackupProfile, models.MinecraftServer, os, services.alert_events, database.AsyncSessionLocal, time
- **Classes:** None
- **Functions:** list_profiles, create_profile, update_profile, delete_profile, list_backups, check_backup_source, run_profile_backup, cancel_backup_job, get_server_status, preview_backup, restore_backup, delete_backup_endpoint, upload_backup, download_backup, list_destination_types, adhoc_test_connection, adhoc_browse, oauth_start, oauth_callback, oauth_refresh, list_destinations, reorder_destinations, test_destination, browse_destination, select_destination_root, upload_to_destination

### `backend/routers/console.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Console router — WebSocket コンソール / コマンド送信 / ログ取得。
- **Dependencies (Imports):** asyncio, json, logging, typing.Annotated, core.security.decode_access_token, core.security.require_server_permission, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.WebSocket, fastapi.WebSocketDisconnect, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, models.User, schemas.ConsoleCommand, services.permission_service, services.minecraft.MinecraftManager, sqlalchemy.select, collections.deque, pathlib.Path, models.MinecraftServer
- **Classes:** None
- **Functions:** console_ws, send_command, get_logs, clear_logs, send_logs

### `backend/routers/delegation.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Delegation router — 中間管理者への限定委任ルール管理。
- **Dependencies (Imports):** json, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.DelegationRule, models.User, schemas.DelegationRuleCreate, schemas.DelegationRuleOut, schemas.DelegationRuleUpdate, services.audit_service, services.session_registry, services.delegation_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.MinecraftServer, models.Permission, models.Role
- **Classes:** None
- **Functions:** list_rules, create_rule, update_rule, delete_rule, get_my_delegation

### `backend/routers/discord_bot.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化
- **Dependencies (Imports):** typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.AppSetting, models.MinecraftServer, models.User, services.i18n_helper, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** start_discord_bot, stop_discord_bot, send_notification, test_webhook, discord_status

### `backend/routers/discord_credentials.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Discord 資格情報セット API (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Annotated, typing.Any, typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, models.DiscordCredentialSet, schemas.DiscordCredentialSetCreate, schemas.DiscordCredentialSetInherit, schemas.DiscordCredentialSetUpdate, services.discord_credentials, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_global_credentials, create_global_credential, update_global_credential, delete_global_credential, inherit_global_credential, list_server_credentials, create_server_credential, update_server_credential, delete_server_credential, inherit_server_credential, list_for_task

### `backend/routers/files.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Files router - Web file manager
- **Dependencies (Imports):** os, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OptionalOauthToken, core.rate_limiter.limiter, core.security.authenticate_token, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.MinecraftServer, services.download_ticket_service, services.file_service, services.permission_service, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, fastapi.HTTPException
- **Classes:** None
- **Functions:** list_files, read_file, write_file, delete_file, move_file, copy_file, make_dir, upload_file, create_download_ticket, download_file, rename_file, compress_files, extract_file, batch_delete, batch_move, batch_copy, batch_download

### `backend/routers/groups.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Groups router — グループ管理 CRUD + メンバー / ロール / 個別権限。
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.MinecraftServer, models.Permission, models.Role, models.RolePermission, models.User, models.Usergroup, schemas.GroupCreate, schemas.GroupMembersSet, schemas.GroupOut, schemas.GroupPermissionGrantSet, schemas.GroupRolesSet, schemas.GroupUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload
- **Classes:** None
- **Functions:** list_groups, get_group, create_group, update_group, delete_group, set_group_members, set_group_roles, list_group_permission_grants, upsert_group_permission_grant, delete_group_permission_grant, upsert_group_grant

### `backend/routers/i18n.py`
**Summary:** API endpoint routing definitions
- **Docstring:** 言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, re, tempfile, pathlib.Path, typing.Any, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.UploadFile, fastapi.responses.FileResponse, fastapi.responses.JSONResponse, services.i18n_helper
- **Classes:** None
- **Functions:** canonicalize_code, list_languages, get_language, download_language, upload_language, delete_language

### `backend/routers/import_local.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, pathlib.Path, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.DbSession, core.ids.new_uuid7, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.ImportSession, models.MinecraftServer, models.User, schemas.ImportLocalDirectoriesOut, services.import_session_service, services.import_engine.minecraft_detect.ALLOWED_SERVER_TYPES, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** import_local, list_local_directories

### `backend/routers/import_sessions.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Optional, core.config.settings, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.Request, models.ImportSession, models.ImportTask, models.User, schemas.ImportSessionCommit, schemas.ImportSessionCreate, schemas.ImportSessionOut, schemas.ImportSessionPatch, services.import_session_service, services.import_upload_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** create_import_session, patch_import_session, get_import_session, list_import_sessions, delete_import_session, upload_import_chunk, commit_import_session

### `backend/routers/java.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Java management router
- **Dependencies (Imports):** core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, services.java_manager.delete_java, services.java_manager.download_java, services.java_manager.get_java_major_from_identifier, services.java_manager.get_java_usage_counts, services.java_manager.get_required_java, services.java_manager.list_installed_javas, os, core.config.settings
- **Classes:** None
- **Functions:** installed_javas, download_java_version, remove_java_version, required_java

### `backend/routers/licenses.py`
**Summary:** API endpoint routing definitions
- **Docstring:** サードパーティライセンス配信 API (公開・読み取り専用)。
- **Dependencies (Imports):** __future__.annotations, hashlib, json, logging, pathlib.Path, typing.Annotated, typing.Any, core.config.APP_INFO, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Response
- **Classes:** None
- **Functions:** get_summary, get_meta, get_node_detail, get_python_detail

### `backend/routers/metrics.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Metrics router
- **Dependencies (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.ServerMetric, models.User, schemas.AnomalyBandPointOut, schemas.AnomalyDetectionResponseOut, schemas.AnomalyEventOut, schemas.CompareSeriesOut, schemas.HeatmapOut, schemas.MetricOut, schemas.MetricsCapabilitiesOut, schemas.MetricsCompareOut, schemas.MetricsEventsResponse, schemas.MetricsResponseOut, schemas.MetricsSummaryOut, schemas.OrgSummaryItemOut, schemas.OrgSummaryOut, schemas.PlayerAnalysisOut, schemas.PlayerDetailSettingsIn, schemas.PlayerDetailSettingsOut, schemas.ServerSummaryItemOut, services.audit_service, services.metrics_analysis, services.metrics_anomaly, services.metrics_heatmap, services.metrics_player_analysis, services.player_presence, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_int, services.metrics_permissions.filter_metrics_readable, services.metrics_probe.edition_capabilities, sqlalchemy.extract, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service, services.minecraft.MinecraftManager, services.metrics_service.resolve_jmx_url, services.metrics_service.resolve_rcon_config, services.metrics_probe.jcmd_local_available, services.minecraft.MinecraftManager, models.AuditLog, models.ServerMetricEvent, services.alert_events.EVT_AUDIT, services.alert_events.serialize_event, sqlalchemy.and_, sqlalchemy.or_, base64, base64
- **Classes:** None
- **Functions:** validate_metrics_query, validate_summary_query, validate_custom_range, get_all_server_summaries, get_organization_summary, get_platform_capabilities, get_metrics_summary, get_server_capabilities, compare_metrics, get_metrics_heatmap, get_player_analysis, get_player_analysis_settings, update_player_analysis_settings, rotate_player_salt, get_metric_events, get_metrics, get_server_anomalies

### `backend/routers/metrics_admin.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Request, models.MetricRollup, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_retention, services.metrics_retention_policy, services.privacy_service, services.permission_service, services.app_settings_helper.get_app_setting_int, sqlalchemy.func, sqlalchemy.select
- **Classes:** None
- **Functions:** get_org_summary, get_retention_policy, run_retention_now, get_privacy_policy

### `backend/routers/metrics_export.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8] メトリクス拡張 API。
- **Dependencies (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.rate_limiter.limiter, core.security.require_server_permission, database.get_db, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.responses.StreamingResponse, models.MinecraftServer, models.ServerMetric, models.ServerMetricEvent, schemas.AggregateResponseOut, schemas.BaselineCompareOut, schemas.BaselineWindowOut, schemas.ForecastOut, schemas.ForecastPredictionOut, schemas.MetricAggregateOut, schemas.MetricBucketOut, schemas.MetricChangeEventCreate, schemas.MetricEventOut, services.alert_events, services.audit_service, services.metrics_forecast, services.app_settings_helper.get_app_setting_int, services.export_limiter.DEFAULT_MAX_CONCURRENT, services.export_limiter.export_concurrency, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.GRANULARITY_SECONDS, services.metrics_aggregation.MAX_BUCKETS, services.metrics_aggregation.TooManyBucketsError, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.validate_range_granularity, services.metrics_baseline.BASELINE_PRESETS, services.metrics_baseline.compare_windows, services.metrics_baseline.resolve_baseline_window, services.metrics_export.EXPORT_METRIC_FIELDS, services.metrics_export.ExportTracker, services.metrics_export.build_export_filename, services.metrics_export.generate_metrics_excel, services.metrics_export.iter_json_rows, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, starlette.background.BackgroundTask, services.alert_events.serialize_event, zoneinfo.ZoneInfo, database.AsyncSessionLocal, fastapi.Response, models.AlertIncident, models.ServerMetricEvent, services.metrics_report, csv, io, services.metrics_export.csv_columns, services.metrics_export.iter_csv_rows, csv, io, services.metrics_export.csv_columns
- **Classes:** None
- **Functions:** export_metrics, get_aggregate, get_baseline, get_forecast, create_change_event

### `backend/routers/metrics_views.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, models.SavedView, schemas.SavedViewCreate, schemas.SavedViewOut, schemas.SavedViewUpdate, services.audit_service, services.permission_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.User
- **Classes:** None
- **Functions:** list_views, create_view, update_view, delete_view

### `backend/routers/mods.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Modrinth & CurseForge mod/plugin downloader router
- **Dependencies (Imports):** logging, os, typing.Annotated, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.path_safety.safe_join, sqlalchemy.select, services.alert_events, services.task_manager.TaskManager, services.task_manager.TaskManager, services.alert_events, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** modrinth_search, modrinth_versions, modrinth_install, curseforge_search, curseforge_install, curseforge_files

### `backend/routers/notifications.py`
**Summary:** API endpoint routing definitions
- **Dependencies (Imports):** csv, io, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.responses.StreamingResponse, models.Notification, models.User, schemas.NotificationOut, services.i18n_helper.translate, sqlalchemy.desc, sqlalchemy.or_, sqlalchemy.select, models.ImportSession, services.import_session_service.compute_session_progress
- **Classes:** None
- **Functions:** list_notifications, export_notifications

### `backend/routers/players.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Players router - whitelist / ban / op / kick management
- **Dependencies (Imports):** json, os, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.MinecraftServer, models.User, services.player_files_service, services.minecraft.MinecraftManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** online_players, get_whitelist, whitelist_add, whitelist_remove, get_banned, ban_player, unban_player, op_player, deop_player, kick_player

### `backend/routers/reports.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。
- **Dependencies (Imports):** __future__.annotations, typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.Response, fastapi.responses.HTMLResponse, models.AlertIncident, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_report, services.app_settings_helper.get_app_setting_int, services.metrics_export.sanitize_filename_part, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, zoneinfo.ZoneInfo
- **Classes:** None
- **Functions:** get_report, get_report_pdf, get_direct_daily_pdf, get_direct_weekly_pdf

### `backend/routers/roles.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Roles router — ロール管理 CRUD + permission key 一覧。
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupRole, models.MinecraftServer, models.Role, models.User, models.UserRole, schemas.PermissionOut, schemas.RoleCreate, schemas.RoleOut, schemas.RoleServerScopeOut, schemas.RoleServerScopeSet, schemas.RoleUpdate, services.audit_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission
- **Classes:** None
- **Functions:** list_all_permissions, list_roles, get_role, create_role, update_role, delete_role, get_role_server_scope, set_role_server_scope

### `backend/routers/scheduler.py`
**Summary:** API endpoint routing definitions
- **Docstring:** スケジューラ API ルーター。
- **Dependencies (Imports):** __future__.annotations, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.SchedulerProfile, models.User, schemas.SchedulerCronPreviewRequest, schemas.SchedulerExternalEvent, schemas.SchedulerProfileCreate, schemas.SchedulerProfileOut, schemas.SchedulerProfilePreviewRequest, services.permission_service, services.scheduler_engine.build_cron_from_fields, services.scheduler_engine.describe_conditions, services.scheduler_engine.describe_execution_control, services.scheduler_engine.describe_schedule, services.scheduler_engine.next_runs_for_schedule, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.parse_cron_to_fields, services.scheduler_engine.validate_cron, services.scheduler_engine.definitions.get_definitions, services.scheduler_engine.discord_templates.DISCORD_TEMPLATES, services.scheduler_engine.models.ScheduleSpec, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.task_definitions.get_all_tasks, services.scheduler_engine.task_definitions.get_task_categories, services.scheduler_engine.task_normalize.DEFAULT_META, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_profiles, create_profile, update_profile, delete_profile, toggle_profile, run_now, get_scheduler_definitions, preview_cron, preview_profile, push_external_event

### `backend/routers/security.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [今回追加] セキュリティ router — MFA / 再認証 / セッション管理。
- **Dependencies (Imports):** typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OauthToken, core.security.decode_access_token, core.security.require_admin, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.User, schemas.AdminSessionOut, schemas.MfaConfirmRequest, schemas.MfaDisableRequest, schemas.MfaSetupDismissedRequest, schemas.MfaStatusOut, schemas.ReauthRequest, schemas.ReauthResponse, schemas.SessionOut, services.audit_service, services.mfa_service, services.session_registry, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.security_notification_service
- **Classes:** None
- **Functions:** mfa_status, mfa_setup_dismissed, mfa_setup, mfa_confirm, mfa_disable, reauth, list_my_sessions, list_all_sessions, admin_revoke_user_session, revoke_my_session, revoke_other_sessions

### `backend/routers/server_mods.py`
**Summary:** API endpoint routing definitions
- **Dependencies (Imports):** logging, os, shutil, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.UploadFile, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select
- **Classes:** None
- **Functions:** list_server_mods, enable_server_mod, disable_server_mod, delete_server_mod, upload_server_mod

### `backend/routers/server_mods_search.py`
**Summary:** API endpoint routing definitions
- **Dependencies (Imports):** logging, os, typing.Annotated, typing.List, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.task_manager.TaskManager, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** get_modrinth_loaders, get_modrinth_project_type, get_curseforge_modloader_type, get_curseforge_class_id, search_mods, get_mod_details, resolve_dependencies, install_mod

### `backend/routers/server_mods_updates.py`
**Summary:** API endpoint routing definitions
- **Dependencies (Imports):** hashlib, logging, os, typing.Annotated, typing.Dict, httpx, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.modpack_worker.run_modpack_install, services.task_manager.TaskManager, re
- **Classes:** None
- **Functions:** check_server_mods_updates, update_server_mod, install_server_modpack, rollback_server_mod, get_config_candidates, bulk_action_server_mods

### `backend/routers/server_scope.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Server scope router — サーバー単位アクセス制御の補助 API。
- **Dependencies (Imports):** core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, services.permission_service
- **Classes:** None
- **Functions:** get_my_server_scope

### `backend/routers/server_tags.py`
**Summary:** API endpoint routing definitions
- **Docstring:** サーバー単位のユーザー定義タグ CRUD API。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.List, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.MinecraftServer, models.ServerTag, schemas.ServerTagCreate, schemas.ServerTagOut, schemas.ServerTagUpdate, sqlalchemy.select, sqlalchemy.exc.IntegrityError, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_all_user_tags, list_server_tags, create_server_tag, update_server_tag, delete_server_tag

### `backend/routers/servers.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Servers router — 全面修正版
- **Dependencies (Imports):** asyncio, glob, os, platform, re, shutil, stat, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, httpx, psutil, core.config.settings, core.crypto.encrypt_str, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.i18n_helper._i18n_param, core.logging.get_logger, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.AuditLog, models.MinecraftServer, models.User, schemas.DownloadPreviewOut, schemas.DownloadPreviewRequest, schemas.LaunchPreviewOut, schemas.LaunchPreviewRequest, schemas.ServerCreate, schemas.ServerOut, schemas.ServerTypeMetadataOut, schemas.ServerTypesCatalogOut, schemas.ServerUpdate, services.alert_events, services.permission_service, services.security_notification_service, services.server_notification_service, services.java_manager.ensure_java, services.java_manager.resolve_java_for_server, services.java_manager.resolve_java_path_for_version, services.launch_command._bedrock_default_exe, services.launch_command.build_launch_preview, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.neoforge_version.derive_mc_version, services.neoforge_version.mc_version_sort_key, services.server_download.ALLOWED_SERVER_TYPES, services.server_download.SERVER_CATEGORIES, services.server_download.SERVER_CATEGORY_MAP, services.server_download.SERVER_TYPE_LABELS, services.server_download.SERVER_TYPES_BY_CATEGORY, services.server_download.InvalidDownloadRequestError, services.server_download.VersionNotFoundError, services.server_download._download_jar_for_server, services.server_download._fetch_bedrock_latest_version, services.server_download.default_jar_filename_for_type, services.server_download.extract_filename_from_resolved_url, services.server_download.fetch_bungeecord_versions, services.server_download.fetch_folia_builds, services.server_download.fetch_folia_versions, services.server_download.fetch_paper_builds, services.server_download.fetch_paper_versions, services.server_download.fetch_purpur_builds, services.server_download.fetch_purpur_versions, services.server_download.fetch_velocity_builds, services.server_download.fetch_velocity_versions, services.server_download.fetch_youer_builds, services.server_download.fetch_youer_versions, services.server_download.get_server_category, services.server_download.resolve_download_url, services.server_properties.encode_java_motd_for_properties, services.server_properties.normalize_bedrock_server_name, services.server_properties.read_server_properties_max_players, services.server_properties.sync_properties_to_db, services.server_properties.sync_server_properties, services.task_manager.TaskManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, platform, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, models.ImportSession, models.MetricRollup, models.Notification, models.PlayerSessionHash, models.ServerMetric, models.ServerMetricEvent, sqlalchemy.delete, sqlalchemy.update, services.player_presence, secrets, core.platform_utils.is_termux, xml.etree.ElementTree, xml.etree.ElementTree, core.platform_utils.is_termux, io, PIL.Image, re, urllib.parse.quote, urllib.parse.quote, re
- **Classes:** _ServerShim
- **Functions:** get_mc_versions, get_paper_versions, get_paper_builds, get_forge_versions, get_neoforge_versions, get_fabric_versions, get_server_types_catalog, get_purpur_versions, get_purpur_builds, get_folia_versions, get_folia_builds, get_velocity_versions, get_velocity_builds, get_bungeecord_versions, get_youer_versions, get_youer_builds, get_bedrock_latest_version, get_download_preview, post_download_preview, system_info, list_servers, create_server, get_server, get_server_icon, upload_server_icon, delete_server_icon, update_server, launch_preview, delete_server, download_jar, start_server, stop_server, restart_server, regenerate_rcon_password, force_kill_server, accept_eula, server_status, broadcast, import_from_zip_legacy_removed, import_folder_start_legacy_removed, import_folder_upload_legacy_removed, import_folder_finalize_legacy_removed, import_from_directory_legacy_removed, import_from_orphan_legacy_removed, list_import_orphans_legacy_removed, __init__

### `backend/routers/settings.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新
- **Dependencies (Imports):** re, datetime.datetime, typing.Annotated, pytz, core.config.settings, core.crypto.encrypt_str, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.AppSetting, models.User, services.app_settings_helper.invalidate_app_settings_cache, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.oauth_client_store, services.oauth_client_store, services.oauth_client_store, services.webhook_guard
- **Classes:** None
- **Functions:** get_all_settings, update_settings, list_oauth_clients, upsert_oauth_client, delete_oauth_client, get_env_settings, list_timezones

### `backend/routers/system.py`
**Summary:** API endpoint routing definitions
- **Docstring:** System router — フロントエンドからのクライアントエラーログ集約 API。
- **Dependencies (Imports):** __future__.annotations, json, logging, re, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, typing.Union, core.logging.LOG_LEVEL_MAP, core.logging.get_logger, core.logging.resolve_log_level, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, fastapi.status, pydantic.BaseModel, pydantic.Field, pydantic.ValidationError, pydantic.field_validator
- **Classes:** ClientLogPayload
- **Functions:** ingest_client_log, validate_level, validate_message, truncate_stack, truncate_url, normalize_timestamp

### `backend/routers/tasks.py`
**Summary:** API endpoint routing definitions
- **Docstring:** タスク進捗 API
- **Dependencies (Imports):** core.dependencies.CurrentUser, fastapi.APIRouter, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** list_tasks

### `backend/routers/transfer.py`
**Summary:** API endpoint routing definitions
- **Docstring:** Server-to-Server file transfer router
- **Dependencies (Imports):** os, urllib.parse.quote, core.dependencies.CurrentUser, core.dependencies.DbSession, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.HTTPException, models.MinecraftServer, models.User, schemas.FileTransferRequest, schemas.TransferConflictCheckRequest, services.file_service, services.transfer_service, services.permission_service, services.audit_service.AuditAction, services.audit_service.record, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_eligible_destination_servers, check_conflicts, transfer_files

### `backend/routers/users.py`
**Summary:** API endpoint routing definitions
- **Dependencies (Imports):** typing.Any, typing.List, typing.Optional, core.security.hash_password, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.Permission, models.Role, models.User, models.UserRole, schemas.MfaPolicySetRequest, schemas.MfaUserStateOut, schemas.PasswordChangeAdmin, schemas.RoleBrief, schemas.UserCreate, schemas.UserOut, schemas.UserPermissionGrantOut, schemas.UserPermissionGrantSet, schemas.UserRoleAssign, schemas.UserUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, services.session_service, services.user_service, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, typing.Annotated, core.dependencies.DbSession, core.dependencies.ReauthDep, services.privacy_service
- **Classes:** None
- **Functions:** list_users, create_user, update_user, admin_reset_password, delete_user, get_user_roles, set_user_roles, list_user_permission_grants, upsert_user_permission_grant, delete_user_permission_grant, get_user_mfa_state, set_user_mfa_policy, force_reset_user_mfa, get_user_effective_permissions

### `backend/routers/users_me.py`
**Summary:** API endpoint routing definitions
- **Docstring:** [今回拡張] Users router — 実運用向けユーザー管理基盤。
- **Dependencies (Imports):** re, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.hash_password, core.security.verify_password, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.User, schemas.PasswordChangeSelf, schemas.RoleBrief, schemas.UserOut, services.permission_service, services.session_service, services.user_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, pathlib.Path
- **Classes:** None
- **Functions:** update_my_language, list_my_permission_grants, get_my_effective_permissions, change_my_password, export_my_data

### `backend/services/__init__.py`
**Summary:** Business logic and core feature implementation
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/services/alert_engine.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1, 2, 3] アラート閾値評価の純粋関数群。
- **Dependencies (Imports):** __future__.annotations, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Tuple, services.metrics_anomaly.evaluate_statistical_anomalies
- **Classes:** None
- **Functions:** compare, default_direction, default_recover_threshold, evaluate_samples

### `backend/services/alert_events.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, time, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, models.ServerMetricEvent, sqlalchemy.exc.IntegrityError, services.audit_service.sanitize_detail
- **Classes:** None
- **Functions:** emit_event, emit_event_bg, serialize_event

### `backend/services/alert_notify.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, smtplib, email.message.EmailMessage, typing.Any, typing.Dict, typing.List, typing.Optional, urllib.parse.urlparse, httpx, services.app_settings_helper.get_app_setting, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, core.crypto.decrypt_str, pathlib.Path, database.AsyncSessionLocal, services.notification_service.NotificationService, services.webhook_guard
- **Classes:** None
- **Functions:** mask_url, available_channels, build_notification_text, deliver

### `backend/services/alert_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1-3, 5, 7, 8] アラート評価エンジン (常駐タスク)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, services.alert_notify.ALL_CHANNELS, models.ServerMetric, sqlalchemy.select, services.alert_notify, services.alert_engine.METRIC_DEFS, models.AlertIncidentEntry, services.minecraft.MinecraftManager, models.AlertIncident, sqlalchemy.select, services.alert_engine, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.minecraft.MinecraftManager, database.AsyncSessionLocal, models.AlertRule, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.app_settings_helper.get_app_setting_int, services.minecraft.MinecraftManager, database.AsyncSessionLocal, services.notification_service.NotificationService, models.MetricRollup, services.metrics_anomaly, database.AsyncSessionLocal, models.BackupProfile, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, services.alert_notify._fmt, services.alert_notify._load_templates
- **Classes:** None
- **Functions:** is_valid_transition, parse_rule_channels, parse_rule_action, schedule_allows, run_evaluation_cycle, start_alert_engine, stop_alert_engine, execute_approved_action

### `backend/services/app_settings_helper.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。
- **Dependencies (Imports):** __future__.annotations, logging, time, typing.Optional, core.config.settings, database.AsyncSessionLocal, models.AppSetting, sqlalchemy.select
- **Classes:** None
- **Functions:** invalidate_app_settings_cache, get_app_setting, get_app_setting_int, get_app_setting_bool

### `backend/services/audit_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] 監査ログ記録サービス (一元化)。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, fastapi.Request, sqlalchemy.ext.asyncio.AsyncSession, models.AuditLog, models.User, core.logging.get_logger
- **Classes:** AuditAction, AuditLog
- **Functions:** client_ip, sanitize_detail, record, __init__

### `backend/services/backup_archiver.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップアーカイバ。
- **Dependencies (Imports):** hashlib, os, tarfile, zipfile, pathlib.Path, typing.Callable, typing.Iterable, typing.List, typing.Optional, typing.Tuple, services.sevenzip
- **Classes:** None
- **Functions:** preset_to_level, resolve_level, collect_backup_items, create_archive, calculate_hashes, verify_archive_integrity, verify_archive_contents

### `backend/services/backup_destinations.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップ保存先に関するサービス関数。
- **Dependencies (Imports):** __future__.annotations, json, secrets, time, typing.Any, urllib.parse.urlencode, httpx, services.storage.SUPPORTED_TYPES, services.oauth_client_store, services.oauth_client_store
- **Classes:** None
- **Functions:** build_oauth_start, exchange_oauth_callback, refresh_oauth, parse_targets_raw, find_target, reorder_targets

### `backend/services/backup_existence.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップアーカイブの「保存先存在チェック」ヘルパー。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, stat, dataclasses.dataclass, typing.Any, typing.Optional, httpx, httpx, httpx, asyncssh, boto3, botocore.exceptions.ClientError, ftplib.FTP, ftplib.FTP_TLS, ftplib.error_perm, smbclient
- **Classes:** ExistenceResult
- **Functions:** check_source_existence, check_sources_existence, to_dict

### `backend/services/backup_history.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップ履歴・リストア候補生成サービス。
- **Dependencies (Imports):** __future__.annotations, logging, os, datetime.datetime, datetime.timezone, typing.Any, sqlalchemy.select, services.backup_existence.ExistenceResult, services.backup_existence.check_source_existence, services.backup_existence.check_sources_existence, services.storage_service.StorageService, models.Backup, models.BackupProfile
- **Classes:** None
- **Functions:** list_backups, refresh_source_existence

### `backend/services/backup_restore.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップリストア処理。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, shutil, tempfile, typing.Any, typing.Optional, services.sevenzip, services.backup_state.get_lock, services.minecraft.MinecraftManager, services.notification_service.NotificationService, services.path_safety.validate_archive_members, boto3, httpx, httpx, json, httpx, ftplib.FTP, ftplib.FTP_TLS, asyncssh, smbclient, zipfile, tarfile, zipfile, tarfile, services.server_properties.read_server_properties_port, services.path_safety.resolve_within
- **Classes:** None
- **Functions:** preview_backup, check_server_running, restore_backup

### `backend/services/backup_runtime.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップ実行ランタイム。
- **Dependencies (Imports):** asyncio, base64, hashlib, json, os, tempfile, time, datetime.datetime, datetime.timedelta, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.logging.get_logger, sqlalchemy.select, services.backup_archiver.calculate_hashes, services.backup_archiver.collect_backup_items, services.backup_archiver.create_archive, services.backup_archiver.resolve_level, services.backup_archiver.verify_archive_contents, services.backup_archiver.verify_archive_integrity, services.backup_staging.StagingIntegrityError, services.backup_staging.cleanup_staging, services.backup_staging.manifest_items_for_archive, services.backup_staging.stage_items, services.backup_state.BackupCancelled, services.backup_state.clear_cancel_event, services.backup_state.get_lock, services.backup_state.is_cancelled, services.backup_state.mark_job_running, services.backup_state.mark_job_terminated, services.backup_state.raise_if_cancelled, services.backup_state.register_cancel_event, services.minecraft.MinecraftManager, services.minecraft_save_control.freeze_world_writes, services.notification_service.NotificationService, services.scheduler_engine.timezone_resolver.resolve_tz, services.storage_service.StorageService, cryptography.fernet.Fernet, models.Backup, re, models.Backup, models.AppSetting, urllib.parse.urlencode, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.storage.resolve_adapter, time, services.storage_service.StorageService, services.app_settings_helper.get_app_setting_int, math, services.scheduler_engine.state_tracker.SchedulerStateTracker, time, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker
- **Classes:** _SubReporter
- **Functions:** parse_json_list, parse_tasks, encrypt_file, encrypt_file_with_progress, resolve_backup_dir, execute_profile_backup, execute_tasks, run_shell_command, create_with_verification, cleanup_old_backups, prune_by_retention, archive_ext, __init__, start, emit, finish

### `backend/services/backup_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップサービスのファサード。
- **Dependencies (Imports):** __future__.annotations, os, core.logging.get_logger, sqlalchemy.select, services.backup_history.list_backups, services.backup_history.refresh_source_existence, services.backup_restore.check_server_running, services.backup_restore.preview_backup, services.backup_restore.restore_backup, services.backup_runtime.cleanup_old_backups, services.backup_runtime.execute_profile_backup, models.Backup
- **Classes:** None
- **Functions:** delete_backup

### `backend/services/backup_staging.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップ用ステージング (一時退避コピー) サービス。
- **Dependencies (Imports):** __future__.annotations, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, typing.Callable, typing.List, typing.Optional, typing.Tuple, services.backup_archiver.ALWAYS_SKIPPED_BASENAMES, services.backup_state.BackupCancelled
- **Classes:** StagingManifestEntry, StagingResult, StagingIntegrityError
- **Functions:** stage_items, cleanup_staging, manifest_items_for_archive, __init__

### `backend/services/backup_state.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックアップ状態管理。
- **Dependencies (Imports):** asyncio, logging, typing.Optional
- **Classes:** BackupCancelled
- **Functions:** get_lock, register_cancel_event, request_cancel, get_cancel_event, is_cancelled, clear_cancel_event, raise_if_cancelled, mark_job_running, mark_job_terminated, is_job_running, get_job_server_id

### `backend/services/delegation_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 委任管理サービス (中間管理者への限定委任)。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, models.DelegationRule, models.Role, models.User, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission, services.permission_service, models.Permission, models.RolePermission, services.permission_service, services.permission_service
- **Classes:** DelegationLimits
- **Functions:** is_admin_user, rule_to_dict, list_rules, list_rules_for_delegatee, get_rule_or_none, get_rule_for_delegatee, effective_limits, server_allowed, can_manage_target, can_set_permission_level, validate_role_assignment, validate_permission_grant, delegatee_summary, __init__, merge_rule

### `backend/services/discord_credentials.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Discord 資格情報セット — サービス層 (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.DiscordCredentialSet, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** to_safe_dict, decrypt_secret, list_credentials, list_for_task_selection, get_credential, create_credential, update_credential, delete_credential, inherit_from

### `backend/services/discord_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Discord Bot Service - FIXED & Enhanced
- **Dependencies (Imports):** asyncio, logging, httpx, discord, discord.ext.commands, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager
- **Classes:** DiscordService
- **Functions:** __init__, start_bot, stop_bot, send_webhook, notify_server_event, send_embed, send_notification, close, on_ready, on_message, slash_status, slash_players

### `backend/services/download_ticket_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, secrets, time, datetime.datetime, datetime.timezone, typing.Optional
- **Classes:** None
- **Functions:** create_ticket, consume_ticket, cleanup_loop

### `backend/services/export_limiter.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。
- **Dependencies (Imports):** __future__.annotations, logging
- **Classes:** ExportConcurrencyLimiter
- **Functions:** __init__, active, try_acquire, release

### `backend/services/file_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** File Service - directory listing, read, write, move, copy, delete, compress, extract
- **Dependencies (Imports):** asyncio, logging, os, shutil, tarfile, tempfile, zipfile, typing.List, aiofiles, services.path_safety.resolve_within, services.path_safety.validate_archive_members, codecs
- **Classes:** None
- **Functions:** safe_path, list_directory, read_file, write_file, delete_path, move_path, copy_path, create_directory, transfer_between_servers, rename_path, compress_paths, extract_archive, create_batch_download_zip

### `backend/services/grant_expiry_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, datetime.timezone, core.config.settings, database.AsyncSessionLocal, models.GroupMember, models.GroupPermissionGrant, models.MinecraftServer, models.Permission, models.UserPermissionGrant, sqlalchemy.select, services.audit_service, services.security_notification_service
- **Classes:** None
- **Functions:** process_expiring_grants, grant_expiry_loop

### `backend/services/i18n_helper.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, functools.lru_cache, typing.Optional
- **Classes:** None
- **Functions:** translate

### `backend/services/import_phase4_worker.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 ワーカー。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, os, platform, shutil, stat, pathlib.Path, typing.Any, core.config.settings, core.platform_utils.is_windows, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.select, services.import_session_service, services.server_properties, services.backup_state.get_lock, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.java_manager.get_required_java, services.notification_service.NotificationService, services.task_manager.TaskManager, core.i18n_helper._i18n_param, core.i18n_helper._i18n_param, database.AsyncSessionLocal
- **Classes:** _Phase4Failure, _Phase4Aborted
- **Functions:** run_import_phase4

### `backend/services/import_session_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, shutil, socket, datetime.datetime, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.ids.new_uuid7, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, fastapi.HTTPException, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, database.AsyncSessionLocal, services.import_phase4_worker, services.import_upload_service, database.AsyncSessionLocal, datetime.timedelta, os, platform, stat, database.AsyncSessionLocal, services.import_phase4_worker, datetime.timedelta, database.AsyncSessionLocal
- **Classes:** None
- **Functions:** staging_dir_for, check_port_bindable, audit_import, reserve_port, release_port_reservation, append_warning, transition, create_session, get_session_for_user, list_sessions, patch_session, cancel_session, maybe_dispatch_phase4, compute_session_progress, recover_sessions_on_startup, gc_import_sessions, gc_loop

### `backend/services/import_upload_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジン。
- **Dependencies (Imports):** __future__.annotations, asyncio, hashlib, json, logging, urllib.parse, pathlib.Path, typing.Any, typing.Optional, core.config.settings, fastapi.HTTPException, models.ImportSession, sqlalchemy.ext.asyncio.AsyncSession, services.import_session_service
- **Classes:** None
- **Functions:** handle_archive_chunk, handle_folder_file, get_resume_state, mark_upload_complete

### `backend/services/java_manager.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Java Version Auto-Manager
- **Dependencies (Imports):** glob, os, platform, shutil, stat, tarfile, zipfile, pathlib.Path, typing.Any, typing.Optional, httpx, core.config.settings, core.logging.get_logger, core.platform_utils.is_termux, re, re, models.MinecraftServer, sqlalchemy.select, subprocess
- **Classes:** None
- **Functions:** get_required_java, get_os_arch, get_java_executable, ensure_java, download_java, get_java_major_from_identifier, resolve_java_path_for_version, resolve_java_for_server, list_installed_javas, get_java_usage_counts, delete_java

### `backend/services/launch_command.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 起動コマンド生成ロジック (表示用 / 実起動用の単一ソース)
- **Dependencies (Imports):** __future__.annotations, glob, os, platform, re, shlex, typing.Any, typing.Dict, typing.List, typing.Optional
- **Classes:** None
- **Functions:** find_modded_argfile, build_launch_argv, build_launch_preview, launch_file_exists

### `backend/services/metrics_aggregation.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, zoneinfo.ZoneInfo, services.metrics_analysis.percentile
- **Classes:** TooManyBucketsError
- **Functions:** resolve_tz, bucket_floor, bucket_range, validate_range_granularity, aggregate_buckets, __init__

### `backend/services/metrics_analysis.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence
- **Classes:** None
- **Functions:** percentile, aggregate_field, aggregate_metrics, compute_data_quality, classify_state, compute_uptime

### `backend/services/metrics_anomaly.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (純粋関数・計算モジュール)。
- **Dependencies (Imports):** __future__.annotations, math, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Tuple
- **Classes:** None
- **Functions:** calculate_series_stats, calculate_pooled_stats_from_rollups, detect_zscore_anomaly, detect_spike_anomaly, detect_burst_missing, evaluate_statistical_anomalies, compute_bollinger_bands

### `backend/services/metrics_baseline.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence, typing.Tuple
- **Classes:** None
- **Functions:** resolve_baseline_window, compare_windows

### `backend/services/metrics_downsample.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.bucket_floor, models.MetricRollup, models.ServerMetric, database.AsyncSessionLocal, models.AppSetting, models.MinecraftServer, services.app_settings_helper.get_app_setting, models.MetricRollup
- **Classes:** None
- **Functions:** rollup_server, run_rollup_once, rollup_loop

### `backend/services/metrics_export.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。
- **Dependencies (Imports):** __future__.annotations, csv, io, json, re, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterator, typing.List, typing.Optional, typing.Sequence, services.i18n_helper.translate, zipfile, time, time
- **Classes:** ExportTracker
- **Functions:** sanitize_filename_part, build_export_filename, csv_columns, iter_csv_rows, iter_json_rows, generate_metrics_excel, __init__, start, check

### `backend/services/metrics_forecast.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence
- **Classes:** None
- **Functions:** forecast_trend, days_until_threshold

### `backend/services/metrics_heatmap.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第3回追加: 改修2] 曜日 × 時間帯ヒートマップ集計の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, services.metrics_analysis._attr, datetime.timezone
- **Classes:** None
- **Functions:** compute_heatmap

### `backend/services/metrics_pdf_renderer.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [F-35] ネイティブ PDF レポート生成エンジン。
- **Dependencies (Imports):** __future__.annotations, io, os, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, PIL.Image, PIL.ImageDraw, PIL.ImageFont, services.i18n_helper.translate
- **Classes:** None
- **Functions:** render_report_pdf, draw_chart

### `backend/services/metrics_permissions.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。
- **Dependencies (Imports):** __future__.annotations, typing.List, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service
- **Classes:** None
- **Functions:** filter_metrics_readable

### `backend/services/metrics_player_analysis.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第3回追加: 改修1] プレイヤー分析の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Set, sqlalchemy.distinct, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.metrics_analysis._attr, services.metrics_analysis._ts, models.PlayerSessionHash, services.player_presence
- **Classes:** None
- **Functions:** compute_player_analysis, compute_player_detail_analytics

### `backend/services/metrics_probe.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。
- **Dependencies (Imports):** asyncio, json, os, platform, re, shutil, socket, struct, time, urllib.error, urllib.parse, urllib.request, dataclasses.dataclass, typing.Callable, typing.Dict, typing.Optional, typing.Tuple, psutil
- **Classes:** ProbeResult, HostMetrics, MetricsProbe, VanillaMetricsProbe, PaperMetricsProbe, ForgeMetricsProbe, FabricMetricsProbe, BedrockMetricsProbe
- **Functions:** safe_error_message, running_on_termux, probe_host_metrics, probe_world_size_mb, rcon_execute_sync, rcon_execute, parse_advanced_metrics, parse_jolokia_memory, parse_jolokia_gc_time, parse_prometheus_jvm, probe_jvm_metrics_local, jcmd_local_available, probe_jvm_metrics, get_probe_for_server, edition_capabilities, probe_player_count_ex, probe_player_count, probe_player_names, probe_tps, probe_world_metrics, probe_world_metrics_ex, probe

### `backend/services/metrics_report.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。
- **Dependencies (Imports):** __future__.annotations, html, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, services.i18n_helper.translate, services.metrics_analysis.aggregate_field, services.metrics_analysis.compute_data_quality, services.metrics_analysis.compute_uptime, services.metrics_pdf_renderer.render_report_pdf
- **Classes:** None
- **Functions:** report_window, collect_report_data, build_report_html, build_report_pdf

### `backend/services/metrics_retention.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。
- **Dependencies (Imports):** asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, database.AsyncSessionLocal, models.MinecraftServer, models.PlayerSessionHash, models.ServerMetric
- **Classes:** None
- **Functions:** resolve_retention_cutoff, run_retention_cleanup, retention_cleanup_loop

### `backend/services/metrics_retention_policy.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。
- **Dependencies (Imports):** __future__.annotations, dataclasses.dataclass, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional
- **Classes:** RetentionTarget
- **Functions:** normalize_days, retention_cutoff, resolve_raw_retention_days, resolve_rollup_retention_days, plan_raw_retention, plan_rollup_retention, describe_targets

### `backend/services/metrics_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Metrics Collector - periodically collects server metrics
- **Dependencies (Imports):** asyncio, os, sqlite3, datetime.datetime, datetime.timezone, core.logging.get_logger, sqlalchemy.exc.IntegrityError, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_bool, services.app_settings_helper.get_app_setting_int, services.metrics_probe.ERR_PROCESS_MISSING, services.metrics_probe.ERR_PROCESS_NOT_RUNNING, services.metrics_probe.STATUS_FAILED, services.metrics_probe.STATUS_NOT_RUNNING, services.metrics_probe.STATUS_OK, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.STATUS_UNREACHABLE, services.metrics_probe.TPS_NOT_MEASURED, services.metrics_probe.get_probe_for_server, services.metrics_probe.probe_host_metrics, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.probe_jvm_metrics_local, services.metrics_probe.probe_world_size_mb, services.metrics_probe.safe_error_message, services.minecraft.MinecraftManager, services.server_properties.read_rcon_config_from_server, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, models.ServerMetric, database.AsyncSessionLocal, services.player_presence, services.player_presence
- **Classes:** MetricsCollector
- **Functions:** resolve_rcon_config, resolve_jmx_url, __init__, start, stop

### `backend/services/mfa_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] MFA (TOTP) / 再認証サービス。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.timedelta, pyotp, core.config.settings, core.crypto.decrypt_str, core.crypto.encrypt_str, core.security.create_access_token, core.security.create_access_token
- **Classes:** None
- **Functions:** generate_totp_secret, encrypt_secret, provisioning_uri, verify_totp, create_mfa_pending_token, create_reauth_token

### `backend/services/minecraft.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Minecraft Process Management Service
- **Dependencies (Imports):** asyncio, glob, os, platform, re, stat, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, psutil, core.config.settings, core.logging.get_instance_log_path, core.logging.get_logger, core.platform_utils.is_termux, core.platform_utils.process_cpu_percent_safe, services.java_manager.ensure_java, services.launch_command.build_launch_argv, services.launch_command.find_modded_argfile, services.neoforge_version.derive_mc_version, urllib.parse.quote, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_bool
- **Classes:** MinecraftProcess, BedrockProcess, FabricProcess, ForgeProcess, NeoForgeProcess, MinecraftManager
- **Functions:** __init__, subscribe, unsubscribe, start, send_command, get_online_player_names, get_online_player_count, stop, force_kill, get_resource_usage, __init__, start, send_command, stop, start, start, start, get, set, remove, all

### `backend/services/minecraft_control.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Minecraft サーバー制御の共通ヘルパー
- **Dependencies (Imports):** __future__.annotations, os, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.logging.get_logger, models.MinecraftServer, sqlalchemy.select, services.java_manager.resolve_java_for_server, services.launch_command._bedrock_default_exe, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.server_properties.sync_server_properties, glob, platform, core.platform_utils.is_termux
- **Classes:** ServerControlResult, _ServerShim
- **Functions:** ensure_minecraft_process, perform_server_start, perform_server_stop, perform_server_restart, perform_server_force_stop, perform_server_force_restart, __init__

### `backend/services/minecraft_save_control.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, time, contextlib.asynccontextmanager, typing.Any
- **Classes:** None
- **Functions:** freeze_world_writes

### `backend/services/modpack_worker.py`
**Summary:** Business logic and core feature implementation
- **Dependencies (Imports):** json, logging, os, shutil, tempfile, zipfile, httpx, database.async_session_maker, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.path_safety.safe_join, services.task_manager.TaskManager, core.config.settings
- **Classes:** None
- **Functions:** run_modpack_install

### `backend/services/neoforge_version.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** NeoForge バージョン文字列ハンドリングの専用ヘルパー。
- **Dependencies (Imports):** __future__.annotations, typing.Optional, typing.Tuple
- **Classes:** None
- **Functions:** is_new_scheme, derive_mc_version, mc_version_sort_key

### `backend/services/notification_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 通知サービス。
- **Dependencies (Imports):** json, logging, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, database.AsyncSessionLocal, models.Notification, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** NotificationService
- **Functions:** create, update

### `backend/services/oauth_client_store.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.OAuthClientSecret, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** get_secret, upsert_client, list_clients, delete_client

### `backend/services/path_safety.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [F-023] 共通パストラバーサル対策ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, pathlib.Path, typing.Iterable, typing.Union, fastapi.HTTPException
- **Classes:** None
- **Functions:** resolve_within, safe_join, validate_archive_members

### `backend/services/permission_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** ロール・権限管理サービス。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterable, typing.List, typing.Optional, typing.Set, typing.Tuple, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.Permission, models.Role, models.RolePermission, models.RoleServerScope, models.User, models.UserPermissionGrant, models.UserRole, sqlalchemy.delete, sqlalchemy.func, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload, models.MinecraftServer
- **Classes:** None
- **Functions:** is_server_scoped_permission, seed_initial_permissions, seed_system_roles, assign_admin_role_to_admin_users, role_permission_keys, group_permission_keys, user_permissions, user_has_permission, user_roles, get_role_or_none, list_roles_with_stats, role_to_dict, validate_permission_keys, replace_role_permissions, is_last_system_admin_role_assignment, role_allowed_server_ids, group_allowed_server_ids, allowed_server_ids, server_scope_allows, user_has_server_permission, role_server_scope_dict, set_role_server_scope, seed_role_server_scopes, seed_server_permissions, seed_feature_permissions, list_active_grants, list_active_group_grants, list_user_grants, get_user_grant_or_none, upsert_user_grant, user_effective_permissions, seed_metrics_read_compatibility, seed_metrics_export_permissions_compatibility, seed_alert_permissions_compatibility

### `backend/services/player_files_service.py`
**Summary:** Business logic and core feature implementation
- **Dependencies (Imports):** __future__.annotations, json, os, shutil, tempfile, pathlib.Path, typing.Any, typing.Optional, httpx
- **Classes:** None
- **Functions:** resolve_uuid, add_to_whitelist, remove_from_whitelist, add_ban, remove_ban, add_op, remove_op

### `backend/services/player_presence.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。
- **Dependencies (Imports):** __future__.annotations, hashlib, logging, secrets, threading, time, collections.OrderedDict, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.AppSetting, models.AppSetting, models.AppSetting, models.AppSetting, models.PlayerSessionHash
- **Classes:** None
- **Functions:** record_names, unique_count, reset, is_detail_enabled, set_detail_enabled, get_or_create_salt, rotate_salt, get_salt_rotated_at, hash_player_name, record_names_persistent

### `backend/services/privacy_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, models.UserSession, sqlalchemy.update
- **Classes:** None
- **Functions:** retention_policy_document, anonymize_user

### `backend/services/scheduler_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラサービス本体 (新エンジン版)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, random, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, apscheduler.schedulers.asyncio.AsyncIOScheduler, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.date.DateTrigger, apscheduler.triggers.interval.IntervalTrigger, core.logging.get_logger, services.notification_service.NotificationService, services.scheduler_engine.SchedulerStateTracker, services.scheduler_engine.evaluate_conditions, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.scan_logs_and_record, services.scheduler_engine.legacy_resource_monitor.monitor_legacy_resource_profiles, services.scheduler_engine.runtime_resolver.build_runtime_state, services.scheduler_engine.runtime_resolver.resolve_target_servers, services.scheduler_engine.server_status_bridge.check_server_tag_filter, services.scheduler_engine.server_status_bridge.emit_server_status_change, services.scheduler_engine.task_executor.run_profile_tasks, services.scheduler_engine.timezone_resolver.resolve_tz, database.AsyncSessionLocal, models.MinecraftServer, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select, database.AsyncSessionLocal, services.minecraft.MinecraftManager
- **Classes:** SchedulerService
- **Functions:** __init__, start, stop, reload_from_db, run_now, record_backup_event

### `backend/services/security_notification_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回改修] セキュリティ関連イベントの監査記録サービス。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, services.audit_service
- **Classes:** None
- **Functions:** record_security_event, notify_permission_changed, notify_high_risk_operation, notify_grant_expiring, notify_grant_expired, notify_sessions_revoked

### `backend/services/server_download.py`
**Summary:** Business logic and core feature implementation
- **Dependencies (Imports):** asyncio, io, os, platform, re, stat, xml.etree.ElementTree, zipfile, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, urllib.parse.urlparse, httpx, core.logging.get_logger, core.platform_utils.is_termux, database.AsyncSessionLocal, models.MinecraftServer, services.java_manager.ensure_java, services.neoforge_version.derive_mc_version, services.notification_service.NotificationService, services.path_safety.resolve_within, services.path_safety.validate_archive_members, services.task_manager.TaskManager, services.webhook_guard._check_host_literal_or_none, json, platform, subprocess, sqlalchemy.update, services.server_properties.sync_server_properties
- **Classes:** InvalidDownloadRequestError, VersionNotFoundError, _ProgressReporter, _FakeResp
- **Functions:** get_server_category, default_jar_filename_for_type, fetch_purpur_versions, fetch_purpur_builds, fetch_papermc_fill_versions, fetch_papermc_fill_builds, fetch_paper_versions, fetch_paper_builds, fetch_folia_versions, fetch_folia_builds, fetch_velocity_versions, fetch_velocity_builds, fetch_bungeecord_versions, fetch_youer_versions, fetch_youer_builds, resolve_download_url, extract_filename_from_resolved_url, __init__, emit

### `backend/services/server_import_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [インポート刷新 Part 06] 後方互換の再エクスポートモジュール。
- **Dependencies (Imports):** __future__.annotations, services.import_engine.archives._normalize_member_name
- **Classes:** None
- **Functions:** None

### `backend/services/server_notification_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] サーバー関連通知サービス (通知センター表示)。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, database.AsyncSessionLocal, services.notification_service.NotificationService
- **Classes:** None
- **Functions:** notify_server_event

### `backend/services/server_properties.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** server.properties 同期ヘルパー
- **Dependencies (Imports):** __future__.annotations, logging, os, secrets, typing.Dict, typing.Optional, typing.Tuple, core.crypto.decrypt_str, core.crypto.encrypt_str, re
- **Classes:** None
- **Functions:** read_rcon_config_from_server, motd_property_key, secondary_port_key, read_server_properties_max_players, mc_version_requires_unicode_escape, encode_java_motd_for_properties, normalize_bedrock_server_name, read_server_properties_port, sync_properties_to_db, sync_server_properties, apply_import_properties

### `backend/services/session_registry.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] セッションレジストリ (アクティブセッション管理)。
- **Dependencies (Imports):** __future__.annotations, ipaddress, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.List, typing.Optional, typing.Tuple, core.config.settings, models.User, models.UserSession, sqlalchemy.delete, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** utcnow, register_session, purge_expired_sessions, list_active_sessions, get_session_by_jti, touch_session, revoke_session, revoke_other_sessions, list_all_active_sessions, admin_revoke_session, revoke_all_sessions, is_session_active

### `backend/services/session_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] セッション失効管理サービス。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, models.User, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** utcnow, invalidate_user_sessions, is_token_revoked

### `backend/services/sevenzip.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 7z backend with a Termux-safe external-command implementation.
- **Dependencies (Imports):** __future__.annotations, shutil, subprocess, pathlib.Path, typing.Iterable, core.platform_utils.is_termux, services.path_safety.validate_archive_members, py7zr
- **Classes:** SevenZipUnavailable
- **Functions:** create, test, list_entries, extract

### `backend/services/sftp_service.py`
**Summary:** Business logic and core feature implementation
- **Dependencies (Imports):** fastapi.APIRouter, fastapi.Request, logging, os, datetime.datetime, datetime.timezone, typing.Optional, asyncssh, core.config.settings, core.dependencies.AdminUser
- **Classes:** SectorTailSFTPServer, SectorTailSSHServer, SFTPService, _Handler
- **Functions:** sftp_status, restart_sftp, __init__, __init__, connection_made, connection_lost, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, session_requested, server_requested, __init__, start, restart, stop, status, __init__, connection_made, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, sftp_factory

### `backend/services/storage_adapters.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 後方互換のための再エクスポート。
- **Dependencies (Imports):** services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BaseStorageAdapter, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.RemoteEntry, services.storage.UploadResult, services.storage.ValidationResult, services.storage.resolve_adapter
- **Classes:** None
- **Functions:** None

### `backend/services/storage_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** StorageService — 保存先設定の正規化、直列アップロード、UI 連携 API。
- **Dependencies (Imports):** __future__.annotations, fnmatch, json, logging, time, uuid, typing.Any, typing.Dict, typing.List, core.crypto.decrypt_dict, core.crypto.encrypt_dict, services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.UploadResult, services.storage.resolve_adapter
- **Classes:** StorageService
- **Functions:** normalize_targets, to_storage_json, public_view, search_entries, test_connection, browse, single_upload, upload_serial, upload

### `backend/services/task_manager.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** バックグラウンドタスク進捗管理サービス
- **Dependencies (Imports):** uuid, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional
- **Classes:** BgTask, TaskManager
- **Functions:** resolve_detail_key, create, update, done, error, get, list_all

### `backend/services/transfer_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** サーバー間転送エンジン (バックグラウンド実行用)。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, urllib.parse.quote, sqlalchemy.ext.asyncio.AsyncSession, services.file_service, services.notification_service.NotificationService
- **Classes:** TransferItemResult, TransferJobResult
- **Functions:** format_bytes, detect_conflicts, execute_transfer_job, success

### `backend/services/user_service.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加] ユーザー管理共通サービス。
- **Dependencies (Imports):** re, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** effective_rank, is_admin, is_superuser_admin, can_edit, can_manage_lower_level, count_admins, is_last_active_admin, can_delete, can_disable, can_change_role, validate_permission_level, validate_password_strength

### `backend/services/webhook_guard.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。
- **Dependencies (Imports):** __future__.annotations, asyncio, ipaddress, logging, socket, typing.Optional, typing.Tuple, urllib.parse.urlparse
- **Classes:** None
- **Functions:** resolve_host_ips, validate_webhook_url

### `backend/services/import_engine/__init__.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/services/import_engine/archives.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, stat, tarfile, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.config.settings, core.platform_utils.is_termux, services.sevenzip, services.import_engine.safety.classify_member, py7zr
- **Classes:** ExtractLimits, ExtractReport, ExtractTooLarge, ArchiveInvalid
- **Functions:** default_limits, detect_archive_format, extract_archive, __init__

### `backend/services/import_engine/flatten.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] ルート平坦化。
- **Dependencies (Imports):** __future__.annotations, logging, shutil, pathlib.Path
- **Classes:** None
- **Functions:** maybe_flatten

### `backend/services/import_engine/minecraft_detect.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。
- **Dependencies (Imports):** __future__.annotations, json, re, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.logging.get_logger
- **Classes:** DetectResult
- **Functions:** detect_server

### `backend/services/import_engine/os_fixups.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, pathlib.Path, core.config.settings, core.platform_utils.is_windows, services.import_engine.safety.sanitize_windows_name
- **Classes:** None
- **Functions:** load_executable_allowlist, apply_os_fixups

### `backend/services/import_engine/safety.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。
- **Dependencies (Imports):** __future__.annotations, posixpath, re
- **Classes:** None
- **Functions:** classify_member, is_safe_link_target, sanitize_windows_name

### `backend/services/scheduler_engine/__init__.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Sector-Tail スケジューラ拡張エンジン
- **Dependencies (Imports):** .task_handler_discord, .task_handler_io, .task_handler_schedule, .task_handler_wait, condition_eval.evaluate_conditions, cron_utils.build_cron_from_fields, cron_utils.next_runs_for_schedule, cron_utils.parse_cron_to_fields, cron_utils.validate_cron, describe.describe_conditions, describe.describe_execution_control, describe.describe_schedule, discord_templates.DISCORD_TEMPLATES, discord_templates.get_discord_template, log_event_bridge.reset_log_index, log_event_bridge.scan_logs_and_record, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, normalize.normalize_profile_config, normalize.serialize_profile_config, state_tracker.SchedulerStateTracker, task_definitions.ALL_TASKS, task_definitions.TASK_CATEGORIES, task_definitions.get_all_tasks, task_definitions.get_task_categories, task_definitions.get_task_definition, task_definitions.is_task_dangerous, task_definitions.secret_fields_for, task_definitions.task_handler_id, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_handlers.get_handler, task_handlers.register, task_normalize.DEFAULT_META, task_normalize.TASK_TYPE_ALIASES, task_normalize.is_sensitive_key, task_normalize.mask_task_for_log, task_normalize.mask_tasks_for_log, task_normalize.normalize_task, task_normalize.normalize_task_list, task_normalize.parse_tasks_field, task_normalize.validate_task, task_normalize.visible_params, tz_utils.DEFAULT_TIMEZONE, tz_utils.get_app_timezone, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/comparison.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 比較演算子の実装。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any
- **Classes:** None
- **Functions:** to_number, compare

### `backend/services/scheduler_engine/condition_eval.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 条件評価エンジン本体。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any, comparison.compare, comparison.to_number, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, state_tracker.SchedulerStateTracker, datetime.datetime, datetime.timezone, datetime.datetime, datetime.timezone
- **Classes:** None
- **Functions:** evaluate_conditions

### `backend/services/scheduler_engine/cron_utils.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Cron 式の検証 / 解析 / 次回実行予定算出。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Optional, croniter.croniter, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.cron.CronTrigger
- **Classes:** None
- **Functions:** validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields

### `backend/services/scheduler_engine/definitions.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。
- **Dependencies (Imports):** __future__.annotations
- **Classes:** None
- **Functions:** is_obsolete_condition, get_definitions

### `backend/services/scheduler_engine/describe.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジュール / 条件 / 実行制御 を自然言語化するロジック。
- **Dependencies (Imports):** __future__.annotations, typing.Any, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.ScheduleSpec
- **Classes:** None
- **Functions:** describe_schedule, describe_conditions, describe_execution_control

### `backend/services/scheduler_engine/discord_templates.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Discord 送信テンプレート (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, typing.Any
- **Classes:** None
- **Functions:** get_discord_template

### `backend/services/scheduler_engine/legacy_resource_monitor.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 条件駆動プロファイルの発火ループ。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Awaitable, typing.Callable, condition_eval.evaluate_conditions, normalize.normalize_profile_config, runtime_resolver.build_runtime_state, state_tracker.SchedulerStateTracker, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select
- **Classes:** None
- **Functions:** monitor_legacy_resource_profiles

### `backend/services/scheduler_engine/log_event_bridge.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any, state_tracker.SchedulerStateTracker
- **Classes:** None
- **Functions:** scan_logs_and_record, reset_log_index, get_external_event_kind

### `backend/services/scheduler_engine/models.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ拡張のデータモデル。
- **Dependencies (Imports):** __future__.annotations, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Optional
- **Classes:** ScheduleSpec, ConditionLeaf, ConditionGroup, ExecutionControl, TargetSelector, NormalizedProfile
- **Functions:** to_dict, to_dict, to_dict, to_dict, to_dict, to_dict

### `backend/services/scheduler_engine/normalize.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, models.TargetSelector
- **Classes:** None
- **Functions:** normalize_profile_config, serialize_profile_config

### `backend/services/scheduler_engine/runtime_resolver.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 評価エンジンに渡す runtime 情報を組み立てるヘルパー。
- **Dependencies (Imports):** __future__.annotations, logging, os, re, time, typing.Any, typing.Optional, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, core.platform_utils.is_termux, core.platform_utils.is_termux, psutil, time, psutil, psutil, psutil, server_status_bridge.server_tags, psutil, services.minecraft.MinecraftManager
- **Classes:** None
- **Functions:** build_runtime_state, resolve_target_servers

### `backend/services/scheduler_engine/server_status_bridge.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** SchedulerService から呼び出される、サーバープロセスの状態遷移検出と
- **Dependencies (Imports):** __future__.annotations, logging, typing.Iterable, typing.Optional, state_tracker.SchedulerStateTracker
- **Classes:** None
- **Functions:** emit_server_status_change, server_tags, check_server_tag_filter, collect_all_known_tags

### `backend/services/scheduler_engine/state_tracker.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラの単発イベント / 継続状態を覚えるインメモリトラッカー。
- **Dependencies (Imports):** __future__.annotations, collections.defaultdict, collections.deque, datetime.datetime, datetime.timezone, typing.Any, typing.Deque, typing.Optional
- **Classes:** SchedulerStateTracker
- **Functions:** __init__, instance, update_continuous, get_continuous, record_event, event_count_within, last_event_at, mark_run, runs_within, cooldown_active, acquire_exclusive, release_exclusive, push_external_event, list_external_events

### `backend/services/scheduler_engine/task_definitions.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク分類 / タスク定義の中央データ。
- **Dependencies (Imports):** __future__.annotations, typing.Any
- **Classes:** None
- **Functions:** get_task_definition, get_task_categories, get_all_tasks, secret_fields_for, is_task_dangerous, task_handler_id

### `backend/services/scheduler_engine/task_executor.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラの「タスク」実行パイプライン (第2回拡張版)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Optional, services.notification_service.NotificationService, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_normalize.mask_task_for_log, task_normalize.parse_tasks_field, task_normalize.task_summary_for_log, task_normalize.validate_task, task_normalize.visible_params, task_normalize._DISCORD_WEBHOOK_URL_RE, task_normalize.is_sensitive_key
- **Classes:** None
- **Functions:** run_profile_tasks

### `backend/services/scheduler_engine/task_handler_discord.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — Discord 送信タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, json, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, httpx, core.crypto.decrypt_str, models.DiscordCredentialSet, sqlalchemy.select, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, asyncio, discord, discord.Embed
- **Classes:** None
- **Functions:** on_ready

### `backend/services/scheduler_engine/task_handler_io.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, httpx, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, task_normalize.MASK, task_normalize.is_sensitive_key, services.notification_service.NotificationService
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handler_schedule.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — スケジュール制御タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, main.app, services.scheduler_service
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handler_wait.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 待機 (wait) タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, typing.Any, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handlers.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク実行ハンドラのレジストリ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, shlex, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Awaitable, typing.Callable, typing.Optional, services.minecraft.MinecraftManager, services.minecraft_control.perform_server_start, services.minecraft_control.perform_server_stop, services.minecraft_control.perform_server_restart, services.minecraft_control.perform_server_force_stop, services.minecraft_control.perform_server_force_restart, models.BackupProfile, models.MinecraftServer, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, models.MinecraftServer, sqlalchemy.select
- **Classes:** TaskExecContext, TaskExecResult
- **Functions:** register, get_handler, run_task, task_type, params, server_id, deco

### `backend/services/scheduler_engine/task_normalize.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。
- **Dependencies (Imports):** __future__.annotations, json, logging, re, typing.Any, typing.Iterable, task_definitions.get_task_definition, task_definitions.secret_fields_for
- **Classes:** None
- **Functions:** resolve_task_type, normalize_task, normalize_task_list, parse_tasks_field, is_sensitive_key, mask_task_for_log, mask_tasks_for_log, task_summary_for_log, visible_params, validate_task

### `backend/services/scheduler_engine/timezone_resolver.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, zoneinfo.ZoneInfo, pytz
- **Classes:** None
- **Functions:** resolve_tz, localize_tz, now_in_tz

### `backend/services/scheduler_engine/tz_utils.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, services.scheduler_engine.timezone_resolver.localize_tz, services.scheduler_engine.timezone_resolver.now_in_tz, services.scheduler_engine.timezone_resolver.resolve_tz, models.AppSetting, sqlalchemy.select
- **Classes:** None
- **Functions:** get_app_timezone, resolve_zoneinfo, now_in, parse_local_datetime, resolve_task_timezone

### `backend/services/storage/__init__.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 保存先アダプタレジストリ。
- **Dependencies (Imports):** services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult, services.storage.cloud.DriveStorageAdapter, services.storage.cloud.DropboxStorageAdapter, services.storage.cloud.OneDriveStorageAdapter, services.storage.cloud.S3StorageAdapter, services.storage.local.LocalStorageAdapter, services.storage.remote.FtpsStorageAdapter, services.storage.remote.FtpStorageAdapter, services.storage.remote.SftpStorageAdapter, services.storage.remote.SmbStorageAdapter
- **Classes:** None
- **Functions:** resolve_adapter

### `backend/services/storage/base.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** 保存先アダプタの共通基底と共通データ構造。
- **Dependencies (Imports):** __future__.annotations, json, tempfile, abc.ABC, abc.abstractmethod, dataclasses.asdict, dataclasses.dataclass, dataclasses.field, pathlib.Path, typing.Any, time, services.storage_service._decrypt_credentials
- **Classes:** UploadResult, ConnectionTestResult, RemoteEntry, BrowseResult, ValidationResult, BaseStorageAdapter
- **Functions:** to_dict, to_dict, to_dict, to_dict, __init__, upload_file, upload_temp_file, list_directory, test_connection, refresh_auth, validate_config, copy_checksum_manifest

### `backend/services/storage/cloud.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** クラウド系の保存先アダプタ (S3 互換 / Google Drive / OneDrive / Dropbox)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, mimetypes, os, posixpath, re, time, pathlib.Path, typing.Any, urllib.parse.quote, httpx, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, boto3, boto3.s3.transfer.TransferConfig, datetime.datetime
- **Classes:** S3StorageAdapter, DriveStorageAdapter, OneDriveStorageAdapter, DropboxStorageAdapter
- **Functions:** test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/local.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** Local Disk 保存先アダプタ。
- **Dependencies (Imports):** __future__.annotations, os, shutil, time, pathlib.Path, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult
- **Classes:** LocalStorageAdapter
- **Functions:** validate_config, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/remote.py`
**Summary:** Business logic and core feature implementation
- **Docstring:** ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。
- **Dependencies (Imports):** __future__.annotations, asyncio, os, ssl, stat, time, ftplib.FTP, ftplib.FTP_TLS, typing.Any, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, asyncssh, smbclient, smbclient, asyncssh, smbclient, smbclient
- **Classes:** FtpStorageAdapter, _ImplicitFTPTLS, FtpsStorageAdapter, SftpStorageAdapter, SmbStorageAdapter
- **Functions:** connect, test_connection, list_directory, store_binary, upload_file, upload_temp_file, __init__, sock, sock, test_connection, list_directory, upload_file, upload_temp_file, test_connection, list_directory, write_remote, upload_file, upload_temp_file

### `backend/tests/conftest.py`
**Summary:** Backend module
- **Docstring:** [今回追加] バックエンドテスト共通設定。
- **Dependencies (Imports):** os, sys
- **Classes:** None
- **Functions:** None

### `backend/tests/test_alerts_phase2.py`
**Summary:** Backend module
- **Docstring:** [第4回追加: 監査 Phase2 / 改修10] アラート基盤の回帰テスト。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, types.SimpleNamespace, services.alert_engine.EVAL_MISSING, services.alert_engine.EVAL_NO_DATA, services.alert_engine.EVAL_NOT_MEASURED, services.alert_engine.EVAL_NOT_RUNNING, services.alert_engine.EVAL_OK, services.alert_engine.compare, services.alert_engine.default_recover_threshold, services.alert_engine.evaluate_samples, services.alert_events._is_duplicate, services.alert_events._last_emitted, services.alert_notify._FALLBACK_TEMPLATES, services.alert_notify.mask_url, services.alert_service.is_valid_transition, services.alert_service.parse_rule_action, services.alert_service.parse_rule_channels, services.alert_service.schedule_allows, services.audit_service.sanitize_detail, json
- **Classes:** None
- **Functions:** test_compare_boundaries, test_threshold_boundary_exact_fires, test_missing_sample_is_not_normal, test_last_sample_missing_does_not_fire_or_recover, test_stopped_server_is_not_evaluated_as_normal, test_not_measured_tps_is_explicit, test_no_data_is_explicit, test_duration_requires_continuous_breach, test_normal_value_breaks_breach_chain, test_hysteresis_separates_fire_and_recover, test_schedule_window_utc_minutes, test_schedule_overnight_window, test_schedule_weekday_filter, test_schedule_disabled_or_invalid_is_open, test_incident_status_transitions, test_event_dedup_window, test_mask_url_hides_credentials_and_path, test_audit_sanitize_masks_secrets, test_notification_templates_contain_no_secrets, test_parse_rule_channels_drops_unknown, test_parse_rule_action_whitelist, test_collection_delay_maps_to_duration_ms, test_statistical_anomaly_zscore_evaluation, test_statistical_anomaly_spike_evaluation, test_statistical_anomaly_missing_and_stopped_handling, is_nav_item_active, test_sidebar_active_path_matching

### `backend/tests/test_app_info.py`
**Summary:** Backend module
- **Docstring:** [SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。
- **Dependencies (Imports):** json, pathlib.Path, pytest, backend.core.config, backend.core.config.APP_INFO, backend.core.config.APP_NAME, backend.core.config.APP_VERSION, backend.core.config.AppInfoConfig, backend.core.config._load_app_info
- **Classes:** None
- **Functions:** test_app_info_constants, test_app_info_pydantic_schema_validation, test_load_app_info_utf8_bom, test_load_app_info_missing_file, test_load_app_info_invalid_json, test_load_app_info_missing_required_key

### `backend/tests/test_final_hardening.py`
**Summary:** Backend module
- **Docstring:** [第6回追加: 指示6] 最終品質仕上げの回帰テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, services.metrics_retention_policy, services.privacy_service, services.webhook_guard, services.export_limiter.ExportConcurrencyLimiter, services.metrics_permissions.filter_metrics_readable
- **Classes:** _StubUser, _StubDB, _U
- **Functions:** test_zero_days_means_keep_forever, test_retention_cutoff_boundary, test_normalize_days_invalid_and_negative, test_resolve_raw_retention_prefers_server, test_resolve_rollup_retention_defaults, test_describe_targets_unlimited, test_webhook_rejects_private_ips, test_webhook_rejects_bad_scheme_and_userinfo, test_webhook_accepts_public_ip_literal, test_webhook_dns_name_allowed_without_resolution, test_export_limiter_enforces_cap, test_export_limiter_no_negative_on_double_release, test_export_limiter_min_limit_is_one, test_privacy_policy_document_values, test_anonymize_user_is_idempotent, test_filter_metrics_readable_admin_passthrough, execute

### `backend/tests/test_import_commit_gc.py`
**Summary:** Backend module
- **Docstring:** [今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。
- **Dependencies (Imports):** asyncio, hashlib, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, core.ids.new_uuid7, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.ImportTask, models.Notification, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_phase4_worker, services.import_session_service, sqlalchemy.select, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **Classes:** None
- **Functions:** svc_ctx, app_ctx, test_commit_after_complete_dispatches_once, test_commit_during_upload_auto_dispatches_on_complete, test_commit_before_any_upload_waits_then_dispatches, test_commit_waits_when_not_requested, test_commit_rejected_in_terminal_state, test_commit_other_user_404, test_recover_resumes_only_persisted_phase4, test_recover_completes_interrupted_cancelling, test_recover_is_idempotent, test_gc_marks_stale_upload_interrupted, test_gc_skips_session_with_active_heartbeat, test_gc_expires_old_interrupted_and_deletes_staging, test_gc_completed_retention_logical_delete, test_gc_cleans_failed_and_cancelled_staging, test_gc_is_idempotent, test_progress_upload_weight_and_phase_percent, test_progress_completed_is_100, test_progress_terminal_states_are_zero, test_progress_phase4_uses_import_task, test_progress_local_weights, test_progress_speed_eta_moving_average, test_progress_speed_none_for_phase4, test_notify_completed_and_failed

### `backend/tests/test_import_foundation.py`
**Summary:** Backend module
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。
- **Dependencies (Imports):** asyncio, os, sys, uuid, core.ids.new_uuid7, core.ids.new_uuid7, time, core.ids.new_uuid7, models, database._IMPORT_REQUIRED_COLUMNS, database.Base, database._set_sqlite_pragma, database._verify_import_tables, sqlalchemy.event, sqlalchemy.ext.asyncio.create_async_engine, database._verify_import_tables, sqlalchemy.ext.asyncio.create_async_engine, core.config.settings, core.config.Settings
- **Classes:** None
- **Functions:** test_new_uuid7_format_and_version, test_new_uuid7_monotonic, test_new_uuid7_timestamp_is_unix_ms, test_import_tables_created_and_pragma, test_verify_import_tables_missing_columns_raise, test_settings_import_defaults, test_settings_import_env_override

### `backend/tests/test_import_legacy_removed.py`
**Summary:** Backend module
- **Docstring:** [インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。
- **Dependencies (Imports):** os, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, json
- **Classes:** None
- **Functions:** client, test_legacy_import_endpoints_return_410, test_legacy_removed_i18n_key_exists_in_both_languages

### `backend/tests/test_import_local.py`
**Summary:** Backend module
- **Docstring:** [今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。
- **Dependencies (Imports):** asyncio, os, sys, pathlib.Path, pytest, fastapi.FastAPI, fastapi.HTTPException, httpx.ASGITransport, httpx.AsyncClient, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, models, core.config.settings, database.Base, database.get_db, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, routers.import_local, routers.import_local._REQUIRE_CREATE
- **Classes:** None
- **Functions:** app_ctx, test_list_local_directories_returns_unmanaged_dirs_sorted, test_list_local_directories_excludes_registered_servers, test_list_local_directories_includes_orphaned_directory_after_db_delete, test_list_local_directories_excludes_symlinks_pointing_outside, test_list_local_directories_requires_permission, test_import_local_rejects_path_traversal

### `backend/tests/test_import_phase4.py`
**Summary:** Backend module
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 コア + ローカル登録のテスト。
- **Dependencies (Imports):** asyncio, hashlib, io, json, os, stat, sys, tarfile, zipfile, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.MinecraftServer, models.User, routers.import_local, routers.import_sessions, services.import_session_service, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.import_engine.safety, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, services.server_properties, io, zipfile, sqlalchemy.select, sqlalchemy.select
- **Classes:** None
- **Functions:** app_ctx, test_classify_member_skip_rules, test_sanitize_windows_name, test_maybe_flatten, test_apply_import_properties, test_os_fixups_unix, test_os_fixups_windows, test_load_executable_allowlist, test_detect_archive_format, test_extract_all_formats, test_zip_skip_unsafe_entries, test_tar_skip_special_and_symlink, test_extract_limits_enforced, test_detect_server, test_phase4_archive_end_to_end, test_phase4_eula_not_accepted, test_phase4_unsafe_zip_skips_and_warns, test_phase4_unsupported_archive_fails, test_local_directory_register, test_local_orphan_register, test_local_orphan_out_of_root_rejected, test_local_running_directory_rejected, test_local_name_in_use_rejected

### `backend/tests/test_import_sessions_api.py`
**Summary:** Backend module
- **Docstring:** [今回追加: インポート刷新 Part 02] セッション管理 API テスト。
- **Dependencies (Imports):** asyncio, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, uuid, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select
- **Classes:** None
- **Functions:** app_ctx, test_create_archive_session, test_create_folder_session_suggested_name, test_create_persists_row_and_audit, test_create_rejects_invalid_type, test_create_storage_exhausted, test_get_owner_ok, test_get_other_user_404, test_get_admin_ok, test_patch_rename_ok_and_audit, test_patch_name_conflict_409, test_patch_port_conflict_409, test_patch_port_ok_and_audit, test_patch_rejected_in_terminal_state, test_list_paging, test_list_only_own_for_non_admin, test_delete_idempotent_and_releases, test_delete_releases_port_for_reuse, test_create_session_duplicate_archive_autonumbers

### `backend/tests/test_import_upload.py`
**Summary:** Backend module
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジンのテスト。
- **Dependencies (Imports):** asyncio, hashlib, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **Classes:** None
- **Functions:** app_ctx, test_archive_chunk_order_rejected, test_archive_chunk_idempotent_resend_and_complete, test_archive_chunk_hash_mismatch, test_archive_declare_exceeded, test_archive_resume_state, test_folder_manifest_mismatch_path, test_folder_path_traversal_rejected, test_folder_source_changed_size, test_folder_source_changed_mtime, test_folder_upload_complete_resume_and_empty_dirs, test_folder_idempotent_resend_before_complete, test_folder_upload_concurrent_files_success, test_corrupt_archive_commit_fails_with_archive_invalid

### `backend/tests/test_licenses_api.py`
**Summary:** Backend module
- **Docstring:** [TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。
- **Dependencies (Imports):** asyncio, urllib.parse.quote, pytest, main.app
- **Classes:** None
- **Functions:** test_summary_shape_and_etag, test_summary_rows_exclude_license_text, test_node_detail_returns_license_text, test_node_detail_unknown_id_returns_404, test_python_detail_unknown_id_returns_404, test_meta_returns_etag_only

### `backend/tests/test_logging.py`
**Summary:** Backend module
- **Docstring:** SectorTail ロギング基盤・責務別ディレクトリ分割・自動zip圧縮・エラー集約・管理者取得APIの自動テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, io, json, logging, os, sys, zipfile, datetime.datetime, logging.handlers.RotatingFileHandler, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Optional, urllib.parse.quote, pytest, pydantic.ValidationError, core.config.Settings, core.config.settings, core.logging.LOG_SUBDIRS, core.logging.MASK_TOKEN, core.logging.SafeRotatingFileHandler, core.logging.archive_and_cleanup_logs, core.logging.get_category_log_path, core.logging.get_instance_log_path, core.logging.get_logger, core.logging.log_fatal, core.logging.resolve_log_level, core.logging.setup_logging, core.rate_limiter.limiter, core.security.get_current_user, main.app, routers.system.MAX_CLIENT_LOG_BODY_BYTES, routers.system.MAX_STACK_LENGTH, routers.system.ClientLogPayload, services.audit_service, services.minecraft.MinecraftProcess
- **Classes:** _FakeStdout
- **Functions:** test_five_log_levels_normalization, test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema, test_console_vs_file_filtering_and_fatal_helpers, test_responsibility_based_namespace_routing_and_audit_sync, test_sensitive_strings_are_masked_in_log_file, test_archive_past_logs_retention_cleanup_and_active_exclusion, test_daily_category_handler_midnight_rollover_archives_previous_day, test_safe_rotating_handler_and_windows_permission_error_resilience, test_minecraft_process_streams_stdout_to_instances_log_isolated_from_system_log, test_client_logs_ingest_routes_to_client_dir_truncates_stack_and_masks_secrets, test_client_logs_rejects_invalid_payloads, test_client_logs_rejects_payload_exceeding_64kb, test_client_logs_rate_limiter_enforces_limit, test_admin_logs_download_auth_and_safe_delivery, __init__, readline

### `backend/tests/test_metrics_anomaly.py`
**Summary:** Backend module
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。
- **Dependencies (Imports):** json, unittest, datetime.datetime, datetime.timezone, types.SimpleNamespace, services.metrics_anomaly, services.metrics_anomaly.calculate_pooled_stats_from_rollups, services.metrics_anomaly.calculate_series_stats, services.metrics_anomaly.compute_bollinger_bands, services.metrics_anomaly.detect_burst_missing, services.metrics_anomaly.detect_spike_anomaly, services.metrics_anomaly.detect_zscore_anomaly, services.metrics_anomaly.evaluate_statistical_anomalies
- **Classes:** TestMetricsAnomaly
- **Functions:** test_series_stats_insufficient_samples, test_series_stats_zero_variance_protection, test_series_stats_normal_calculation, test_detect_zscore_normal_and_anomaly, test_detect_zscore_low_direction_tps, test_detect_spike_anomaly, test_detect_burst_missing, test_evaluate_statistical_anomalies_excludes_stopped_and_null, test_pooled_stats_from_rollups, test_compute_bollinger_bands

### `backend/tests/test_metrics_dashboard.py`
**Summary:** Backend module
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修13] ダッシュボード機能の回帰テスト。
- **Dependencies (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, pytest, services.metrics_analysis, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_OK, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.edition_capabilities, services.metrics_probe.probe_host_metrics, services.metrics_probe, services.metrics_probe
- **Classes:** _FakeProc
- **Functions:** test_aggregate_basic_stats, test_aggregate_all_missing_returns_nulls_not_zero, test_aggregate_p95_linear_interpolation, test_aggregate_latest_skips_trailing_nulls, test_data_quality_counts_and_rate, test_data_quality_empty, test_uptime_uses_sample_intervals_not_sample_counts, test_uptime_marks_unobserved_head_and_tail, test_uptime_no_samples_returns_reason, test_uptime_failed_sample_counts_as_error, test_capabilities_forge_supports_tps_and_entities, test_capabilities_vanilla_reasons_are_explanatory, test_capabilities_fabric_notes_carpet_requirement, test_capabilities_platform_flags_present, test_world_probe_forge_parses_entity_total, test_world_probe_unsupported_editions_do_not_fabricate, test_world_probe_unknown_command_is_not_supported, test_world_probe_timeout_returns_no_value, test_probe_host_metrics_never_raises, test_probe_host_metrics_real_sample_smoke, __init__, send_command

### `backend/tests/test_metrics_foundation.py`
**Summary:** Backend module
- **Dependencies (Imports):** schemas.MetricOut, asyncio, importlib.util, pathlib, datetime.datetime, datetime.timezone, types.SimpleNamespace, pytest, fastapi.HTTPException, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.ERR_TIMEOUT, services.metrics_probe.SAFE_ERROR_MESSAGES, services.metrics_probe.TPS_MEASURED, services.metrics_probe.TPS_NOT_SUPPORTED, services.metrics_probe.BedrockMetricsProbe, services.metrics_probe.FabricMetricsProbe, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.get_probe_for_server, services.metrics_probe.safe_error_message, services.metrics_retention.resolve_retention_cutoff
- **Classes:** _FakeProc
- **Functions:** test_paper_tps_parsed_from_log, test_forge_tps_and_mspt_parsed_from_log, test_tick_lag_is_mspt_over_50ms, test_vanilla_tps_is_not_supported_never_fabricated, test_bedrock_tps_is_not_supported, test_unknown_command_maps_to_not_supported, test_tps_timeout_returns_no_value, test_player_count_zero_is_real_zero_not_failure, test_player_count_bedrock_format, test_player_count_timeout_is_failure_not_zero, test_player_count_send_failure_is_failure_not_zero, test_safe_error_messages_contain_no_secrets, test_probe_selection_by_server_type, test_retention_zero_days_means_keep_forever, test_retention_positive_days_returns_cutoff, test_query_validation_accepts_defaults_and_valid_values, test_query_validation_rejects_invalid_values, test_metric_out_serializes_utc_iso_and_nullable_fields, __init__, send_command

### `backend/tests/test_metrics_phase3.py`
**Summary:** Backend module
- **Docstring:** [第3回追加: 改修1,2,3,4,12] プレイヤー分析・ヒートマップ・比較・期間検証のテスト。
- **Dependencies (Imports):** importlib.util, pathlib, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, fastapi.HTTPException, services.metrics_heatmap, services.metrics_player_analysis, services.metrics_analysis.compute_data_quality, types.SimpleNamespace
- **Classes:** None
- **Functions:** test_player_analysis_basic, test_player_analysis_no_data, test_heatmap_buckets_utc, test_heatmap_missing_excluded, test_custom_range_rejects_inverted_and_future, test_data_quality_counts

### `backend/tests/test_metrics_phase5.py`
**Summary:** Backend module
- **Docstring:** [第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。
- **Dependencies (Imports):** csv, io, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, types.SimpleNamespace, services.metrics_aggregation, services.metrics_baseline, services.metrics_export, services.metrics_forecast, pytest, fastapi.HTTPException, random, importlib.util, pathlib, zipfile, services.metrics_report, services.audit_service, models.AuditLog, models.ServerMetricEvent, contextlib
- **Classes:** _MockPytest, HTTPException
- **Functions:** test_aggregate_excludes_missing, test_aggregate_quality_states, test_too_many_buckets, test_daily_bucket_dst_aware, test_invalid_tz_falls_back_utc, test_csv_unicode_and_escaping, test_csv_injection_escaped, test_csv_missing_is_empty_not_zero, test_json_lines_unicode_and_null, test_export_tracker_limits, test_baseline_insufficient_data, test_baseline_ok, test_baseline_zero_division, test_baseline_window_presets, test_forecast_insufficient_points, test_forecast_unstable, test_forecast_ok_linear, test_forecast_invalid_metric, test_view_config_validation, test_excel_multisheet_generation_and_i18n, test_pdf_report_generation_font_independent, test_event_correlation_server_id_fk_strictness, raises, skip, __init__

### `backend/tests/test_metrics_phase7.py`
**Summary:** Backend module
- **Docstring:** [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。
- **Dependencies (Imports):** asyncio, json, socket, struct, threading, services.metrics_probe.ERR_AUTH_FAILED, services.metrics_probe.ERR_CONNECTION_FAILED, services.metrics_probe.ERR_JMX_HOST_NOT_ALLOWED, services.metrics_probe.ERR_JMX_NOT_CONFIGURED, services.metrics_probe.ERR_RCON_NOT_CONFIGURED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe._rcon_packet, services.metrics_probe.edition_capabilities, services.metrics_probe.parse_advanced_metrics, services.metrics_probe.parse_jolokia_gc_time, services.metrics_probe.parse_jolokia_memory, services.metrics_probe.parse_prometheus_jvm, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.rcon_execute_sync, services.metrics_probe.safe_error_message
- **Classes:** _FakeRconServer, _FakeProc
- **Functions:** test_rcon_packet_layout, test_rcon_execute_success, test_rcon_execute_auth_failed, test_rcon_execute_connection_failed, test_rcon_error_messages_do_not_leak_secret, test_parse_advanced_metrics_spark_format, test_parse_advanced_metrics_forge_chunks_sum, test_parse_advanced_metrics_empty, test_parse_jolokia_memory, test_parse_jolokia_gc_time, test_parse_prometheus_jvm, test_probe_jvm_metrics_not_configured, test_probe_jvm_metrics_rejects_non_loopback, test_capabilities_default_not_configured, test_capabilities_with_integrations_configured, test_probe_world_metrics_ex_forge_without_rcon, test_probe_world_metrics_ex_vanilla_without_rcon, __init__, close, __init__, send_command

### `backend/tests/test_no_redirect_slashes.py`
**Summary:** Backend module
- **Docstring:** [F-101/F-103/F-204] トレーリングスラッシュ 307 根絶・401 i18n 化・CSV ヘッダー i18n のテスト。
- **Dependencies (Imports):** asyncio, pytest, main.app, services.i18n_helper.translate
- **Classes:** None
- **Functions:** test_no_trailing_slash_redirect, test_unauthenticated_detail_is_i18n_key, test_create_server_post_no_redirect, test_notification_csv_headers_i18n

### `backend/tests/test_player_privacy_and_org_summary.py`
**Summary:** Backend module
- **Docstring:** [今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および
- **Dependencies (Imports):** hashlib, unittest, datetime.datetime, datetime.timedelta, datetime.timezone, unittest.mock.AsyncMock, unittest.mock.MagicMock, unittest.mock.patch, services.player_presence, sqlalchemy.column, services.metrics_player_analysis, services.metrics_player_analysis, services.metrics_permissions.filter_metrics_readable, services.metrics_permissions.filter_metrics_readable, services.metrics_retention.resolve_retention_cutoff
- **Classes:** TestPlayerPrivacyAndHashing, TestDetailConsentAndPersistence, TestMetricsPlayerDetailAnalytics, TestMultiTenantOrgSummary, TestRetentionCleanupPlayerHash, DummyPlayerSessionHash, MockPlayerSessionHash, MockPlayerSessionHash
- **Functions:** test_salted_hash_irreversibility, test_different_salts_produce_different_hashes, test_salt_rotation_severs_correlation, test_whitespace_normalization, test_in_memory_presence_reset, test_detail_disabled_by_default_does_not_persist, test_detail_enabled_persists_hashes_only, test_always_enabled_returns_detail_schema, test_is_detail_enabled_is_always_true, test_new_vs_returning_ratio_calculation, test_filter_metrics_readable_hides_unauthorized_servers, test_admin_has_full_access, test_cutoff_resolution, mock_allowed_server_ids, mock_has_server_perm, __init__

### `backend/tests/test_server_control_types.py`
**Summary:** Backend module
- **Docstring:** Minecraft サーバー各種別 (Velocity, BungeeCord, Purpur, Folia, Youer 等) の制御テスト。
- **Dependencies (Imports):** unittest.mock.AsyncMock, unittest.mock.MagicMock, pytest, models.MinecraftServer, services.minecraft.MinecraftProcess, services.minecraft_control.ensure_minecraft_process
- **Classes:** None
- **Functions:** test_stop_command_selection, test_proxy_eula_not_required

### `backend/tests/test_server_download.py`
**Summary:** Backend module
- **Docstring:** SectorTail サーバー種別 (Category)・11種サーバーアプリ・バージョン取得・統一ダウンロードURLプレビューの単体テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, platform, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Callable, typing.Optional, httpx, pytest, core.security.get_current_user, main.app, models.MinecraftServer, schemas.ServerOut, services.server_download, services.import_engine.minecraft_detect, services.java_manager.get_required_java, services.launch_command.build_launch_preview, datetime.datetime, datetime.timezone, routers.servers
- **Classes:** None
- **Functions:** auth_override, test_categories_and_allowed_server_types_mapping, test_server_out_schema_populates_category, test_fetch_purpur_versions_and_builds_reversed, test_fetch_folia_versions_and_builds, test_fetch_velocity_versions_and_builds, test_fetch_bungeecord_versions_success_and_fallback, test_fetch_youer_versions_formats, test_fetch_youer_versions_error_raises, test_fetch_youer_builds, test_resolve_download_url_all_11_server_types, test_resolve_download_url_fallbacks_for_purpur_bungeecord_paper_youer, test_download_jar_reuses_resolve_download_url_and_follows_redirects, test_youer_preview_and_download_url_identical_and_no_legacy_fallback, test_resolve_download_url_blocks_traversal_and_ssrf, test_jenkins_unsafe_relative_path_is_sanitized, test_server_types_catalog_endpoint, test_new_version_endpoints_and_download_preview_endpoints, test_proxy_launch_args_java_version_and_import_detection, test_papermc_fill_v3_folia_and_velocity_spec, test_extract_embedded_build_from_jar_ignores_keywords_and_non_numeric, test_resolve_youer_url_ignores_server_and_non_numeric_build, handler, handler, handler, ok_handler, fail_handler, handler, handler, handler, handler, handler, handler, fake_emit_notif, patched_async_client, handler, patched_async_client, handler, fake_purpur_versions, fake_folia_versions, fake_velocity_versions, fake_bungeecord_versions, fake_youer_versions, fake_youer_builds, fake_resolve, handler

### `backend/tests/test_server_import_api.py`
**Summary:** Backend module
- **Docstring:** [インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。
- **Dependencies (Imports):** json, os, re, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, core.i18n_helper._i18n_param, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.server_import_service, services.import_engine.archives, services.path_safety.validate_archive_members, services.path_safety.validate_archive_members, routers.servers._import_memory_values
- **Classes:** None
- **Functions:** test_i18n_param_escapes_query_breakers, test_normalize_member_name_ascii_passthrough, test_normalize_member_name_cp932_restore, test_normalize_member_name_utf8_flagged_untouched, test_normalize_member_name_reexport_backward_compat, test_validate_archive_members_blocks_zip_slip, test_validate_archive_members_allows_normal_entries, test_import_memory_values_bedrock_blank, legacy_client, test_legacy_import_api_returns_410_gone, test_new_i18n_keys_symmetric_ja_en

### `backend/tests/test_server_java_version.py`
**Summary:** Backend module
- **Docstring:** サーバー単位の Java バージョン選択・起動解決・上書き防止・Java管理連携のテスト。
- **Dependencies (Imports):** unittest.mock.AsyncMock, unittest.mock.patch, pytest, fastapi.HTTPException, models.MinecraftServer, models.User, routers.java.remove_java_version, routers.servers.launch_preview, routers.servers.update_server, schemas.LaunchPreviewRequest, schemas.ServerUpdate, services.java_manager.delete_java, services.java_manager.get_java_usage_counts, services.java_manager.resolve_java_for_server, services.minecraft_control._build_process_for, unittest.mock.MagicMock, unittest.mock.MagicMock, unittest.mock.MagicMock, datetime.datetime, datetime.timezone, unittest.mock.MagicMock
- **Classes:** None
- **Functions:** test_resolve_java_for_server_default, test_resolve_java_for_server_specified, test_resolve_java_for_server_fallback_when_missing, test_minecraft_control_does_not_overwrite_java_version, test_java_usage_counts, test_delete_java_validation, test_delete_installed_java_endpoint_blocks_when_in_use, test_launch_preview_with_java_version, test_update_server_java_version

### `backend/tests/test_server_mods.py`
**Summary:** Backend module
- **Dependencies (Imports):** pathlib.Path, pytest, httpx.AsyncClient, models.MinecraftServer, routers.server_mods._find_mod_file, routers.server_mods._get_mods_dir, routers.server_mods._get_mods_dirs, routers.server_mods_search.get_curseforge_class_id, routers.server_mods_search.get_curseforge_modloader_type, routers.server_mods_search.get_modrinth_loaders, routers.server_mods_search.get_modrinth_project_type
- **Classes:** None
- **Functions:** test_server_mods_lifecycle, test_server_mods_youer_hybrid, test_server_mods_search_loaders_mappings

### `backend/tests/test_server_mods_modpack.py`
**Summary:** Backend module
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_modpack_endpoint

### `backend/tests/test_server_mods_search.py`
**Summary:** Backend module
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_search_modrinth, test_server_mods_install_validation

### `backend/tests/test_server_mods_updates.py`
**Summary:** Backend module
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_updates_bulk_action, test_server_mods_config_candidates

### `backend/tests/test_server_tags_routing.py`
**Summary:** Backend module
- **Docstring:** /api/servers/tags のルーティング先勝ちマッチ回避テスト。
- **Dependencies (Imports):** pytest, core.security.get_current_user, httpx.ASGITransport, httpx.AsyncClient, main.app, models.User
- **Classes:** None
- **Functions:** test_servers_tags_endpoint_not_captured_by_server_id

### `data/app-info.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/config/executable_allowlist.default.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/lang/en_US.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/lang/ja_JP.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/license/node-licenses.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/license/python-licenses.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `data/license/validation-report.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `deploy/sector-tail-backend.service`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `deploy/sector-tail-frontend.service`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/CODE_TREE_en.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/CODE_TREE_ja.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/design-tokens.json`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/licensing.en.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/licensing.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `docs/logging.md`
**Summary:** Project configuration, documentation, or scripts
- **Type:** Other file

### `frontend/eslint.config.mjs`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/next-env.d.ts`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/next.config.js`
**Summary:** Frontend module
- **Dependencies (Imports):** next
- **Classes:** None
- **Functions/Components:** origins
- **Interfaces/Types:** None

### `frontend/package-lock.json`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/package.json`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/postcss.config.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/tsconfig.json`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/public/manifest.json`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/public/images/README.md`
**Summary:** Frontend module
- **Type:** Other file

### `frontend/scripts/generate-licenses.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** of, name, defined
- **Functions/Components:** listDirEntries, execWithFallback, locateDistInfoDir, or, names, scanDistInfoLicenses, pushFile, readPythonCopyrightHolder, isLikelyLicenseText, packageCopyrightHolder, main, resolvePythonPackageDirs, guessBundledNameFromText, isDistInfoDir, parts, missing, add, getPackageJson, ensureComponentCoverage, readTextFile, fillHolderPlaceholders, resolveBackendPython, isSymlink, buildComponentLicenseText, collectBundledLicenses, ensureCopyrightHolder, resolveNodeCopyrightHolder, collectLicenseFiles, joinLicenseTexts, pyResult, coverage, aliasForLicenseToken, normalizeLicenseExpression
- **Interfaces/Types:** presents, definition, displays, provided, that

### `frontend/scripts/license-i18n.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** t, loadDict, createTranslator, argIdx, detectLang
- **Interfaces/Types:** None

### `frontend/scripts/run-next.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** resolveNextBin, stream, resolvePort, closeNextLogStream, writeNextLogLine, errLine, resolveHost, openNextLogStream, resolveNextLogPath
- **Interfaces/Types:** None

### `frontend/scripts/sync-app-info.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** syncAppInfo
- **Interfaces/Types:** None

### `frontend/scripts/validate-licenses.js`
**Summary:** Frontend module
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** missingComponents, isSuspectedTruncated, rules, validateEntry, loadTargets, isTrustedTextSource
- **Interfaces/Types:** None

### `frontend/src/app/globals.css`
**Summary:** Next.js App Router page/layout definitions
- **Type:** Other file

### `frontend/src/app/layout.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** next, @/components/ClientErrorLogger, @/components/SwCleanup, @/contexts/SettingsContext, @/contexts/AuthContext, @/components/PwaHeaderColor, next/font/google, @/lib/appInfo, @/components/DynamicManifest, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** RootLayout, PageSkeleton
- **Interfaces/Types:** None

### `frontend/src/app/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/auth/MfaStepForm, @/components/about/AboutAppModal, @/contexts/AuthContext, lucide-react, @/components/ThemeToggle, @/lib/appInfo, @/lib/api, @/lib/utils, @/contexts/I18nContext, next/navigation, @/components/LanguageSelector, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** handleMfaSkip, LoginPage, handleSubmit, handleMfaSubmit, routerRef
- **Interfaces/Types:** None

### `frontend/src/app/sw.ts`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** serwist, @serwist/next/worker
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** WorkerGlobalScope

### `frontend/src/app/admin/audit/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/contexts/SettingsContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** values, AuditPage, load, res, getActionLabel
- **Interfaces/Types:** None

### `frontend/src/app/admin/delegation/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** DelegationPage, DelegationEditModal, submit, usernameMap, serverNameMap, load, renderServers, del
- **Interfaces/Types:** None

### `frontend/src/app/admin/groups/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/Tooltip, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** effectivePreview, stageRemove, stageAdd, fmtDate, load, res, GroupsPage, dirty, curMembers, master, visibleGrants, submitAll, FieldLabel, permLabelInline, unstageAdd, handleCancel, curRoles, serverNameMap, openEdit, del, GroupEditModal
- **Interfaces/Types:** ServerOption, GroupTab, PendingGroupGrant

### `frontend/src/app/admin/java/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** lucide-react, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** response, download, checkRequiredJava, JavaManagementPage, handleDelete, loadInstalled
- **Interfaces/Types:** JavaRuntime, SystemInfo

### `frontend/src/app/admin/roles/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/types, @/components/layout/AppLayout, @/components/roles/RoleEditModal, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** RolesPage, res, load, del, names
- **Interfaces/Types:** None

### `frontend/src/app/admin/scheduler/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, lucide-react, @/components/layout/AppLayout, @/lib/schedulerUi, @/lib/api, @/components/scheduler/SchedulerProfileModal, @/contexts/I18nContext, @/lib/utils, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** toggleProfile, handleSaveProfile, runNowProfile, backupProfileResults, load, handleDeleteProfile, AdminSchedulerPage
- **Interfaces/Types:** None

### `frontend/src/app/admin/security/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, @/components/security/AdminSessionsCard, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/components/security/MfaSetupCard, react
- **Classes:** None
- **Functions/Components:** SecurityPage, revoke, load, res, revokeOthers
- **Interfaces/Types:** SessionInfo

### `frontend/src/app/admin/settings/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, @/components/LoadingSpinner, @/components/discord/DiscordCredentialsPanel, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** deleteOauthClient, clients, downloadLanguageFile, load, res, applyLanguage, TzSearchModal, response, deleteLanguageFile, ENV_ROWS, AdminSettingsPage, handleLangSelect, timer, langToFlag, set, filtered, selectedLangLabel, sortedFiltered, refreshSftpStatus, reloadLanguageFiles, registered, draft, currentTzEntry, PrivacyRetentionCard, q, save, SftpHost, LangSearchModal, saveOauthClient, uploadLanguageFile, restartSftp
- **Interfaces/Types:** TzEntry, Settings, EnvEntry

### `frontend/src/app/admin/users/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/users/UserEditModal, @/contexts/AuthContext, lucide-react, @/types, @/components/users/CreateUserModal, @/components/layout/AppLayout, @/lib/api, @/components/users/UserTable, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** UsersPage, load, del
- **Interfaces/Types:** を優先する

### `frontend/src/app/alerts/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/lib/permissions, @/contexts/AuthContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/alerts/AlertRuleModal, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** AlertsPage, saveChannelSettings, toggleRule, load, removeRule, saveRule
- **Interfaces/Types:** Rule, AlertRuleFormData

### `frontend/src/app/alerts/incidents/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/contexts/SettingsContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** AlertIncidentsPage, load, fmt
- **Interfaces/Types:** None

### `frontend/src/app/alerts/incidents/[id]/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/contexts/SettingsContext, @/contexts/AuthContext, lucide-react, next/link, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** AlertIncidentDetailPage, doExecute, load, res, doUpdate, fmt
- **Interfaces/Types:** None

### `frontend/src/app/analytics/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/components/metrics/JvmWorldPanel, lucide-react, @/types, @/components/layout/AppLayout, @/components/metrics/ReportButton, @/lib/utils, @/components/metrics/MetricsSummaryTable, @/components/metrics/PlayerUniqueRepeatPanel, @/components/metrics/ExportPanel, @/lib/datetimeTz, @/components/metrics/SavedViewsBar, @/contexts/SettingsContext, @/components/metrics/ChangeEventForm, @/lib/metricsFormat, @/components/metrics/AutoRefreshControl, @/components/metrics/AdvancedChart, @/components/metrics/MissingDataDetailModal, react, @/components/metrics/BaselinePanel, @/components/metrics/MetricsHeatmap, @/components/metrics/KpiCards, @/lib/designTokens, @/components/metrics/CustomRangeForm, @/lib/api, @/components/metrics/PlayerAnalyticsCard, @/components/metrics/ForecastCard, @/components/metrics/ComparePanel, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** timer, kpiFields, vis, missingCount, formatMetricTime, urlInitRef, initial, seriesDefs, onVis, fmtEpoch, keys, AnalyticsPage, eventLabel, fmtTime, fmtHour
- **Interfaces/Types:** ViewState, MetricsQueryParams, AnalyticsTab, ChartEvent, SeriesDef, AdvancedPoint

### `frontend/src/app/dashboard/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** StatCard, timer, running, DashboardPage
- **Interfaces/Types:** None

### `frontend/src/app/files/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** next/dynamic, framer-motion, lucide-react, @/components/layout/AppLayout, @/components/files/FileManager, @/lib/api, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, @/components/server/ServerIcon, react
- **Classes:** None
- **Functions/Components:** FilesPageInner, s, FileManager, selectServer, FilesPage
- **Interfaces/Types:** None

### `frontend/src/app/mods/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, js-cookie, @/contexts/AuthContext, lucide-react, @/types, axios, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** primaryFile, loadServers, api, openVersions, install, formatNumber, search, ModsPage
- **Interfaces/Types:** ModVersion, ModHit

### `frontend/src/app/notifications/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/NotificationCenter, @/contexts/SettingsContext, lucide-react, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** isOther, parseDetail, NotificationsPage, getIcon, loadServers, handleExport, res, formatEta, sp, useTranslateNotifText
- **Interfaces/Types:** SubProgressShape

### `frontend/src/app/oauth/callback/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** next/navigation, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** OAuthCallbackFallback, copyCode, retryTimer, onUnload, OAuthCallbackInner, closeTimer, OAuthCallbackPage, tryPost
- **Interfaces/Types:** None

### `frontend/src/app/servers/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, @/components/server/CreateServerModal, @/types, lucide-react, @/components/server/ServerCard, @/components/layout/AppLayout, @/lib/api, @/components/import/ImportModal, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** timer, ServersPage, handleVisibilityChange, handleDelete, DeleteModal, ghostCount
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/metrics/JvmWorldPanel, lucide-react, @/types, @/components/server/ServerMetricsPanel, next/link, @/components/layout/AppLayout, @/lib/utils, @/lib/permissions, @/contexts/AuthContext, @/components/server/ServerQuickLinks, next/navigation, @/components/server/ServerIcon, @/components/server/ServerBackupQuickPanel, @/contexts/SettingsContext, @/lib/serverTypes, @/components/LoadingSpinner, react-hot-toast, react, @/components/server/MotdPreview, @/lib/api, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** value, loadLiveStatus, splitLastStartedLabel, get, toFullDateTimeLabel, restoreBackup, res, parseJvmMemoryToMb, handleForceKill, ActionButton, formatUptime, timeStr, handleAcceptEula, formatMemoryValue, ServerDetailPage, timer, prevStatus, handleDownloadJar, toTzLabel, tick, uptimeNow, serverAction, decodeStoredMotd, pollTasks, loadBackups, InfoCard
- **Interfaces/Types:** InfoIconName

### `frontend/src/app/servers/[id]/backup/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/hooks/useBackupHistory, framer-motion, @/lib/notificationStore, lucide-react, @/types, @/components/backup/BackupHistoryList, @/components/layout/AppLayout, @/lib/utils, @/lib/permissions, @/components/backup/BackupProfileModal, @/contexts/AuthContext, @/hooks/useServerPageTitle, next/navigation, react-hot-toast, react, @/components/BackButton, @/components/backup/RestoreModal, @/lib/api, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** set, storageLabelKey, handleSaveProfile, found, handleUpload, availableStorageTypes, runProfile, handleDeleteProfile, handleRestore, filteredBackups, openRestoreModal, normalizePreset, BackupPage, downloadBackup, deleteBackup
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/console/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/components/BackButton, js-cookie, @/contexts/AuthContext, @/components/console/ConsoleInput, lucide-react, @/hooks/useServerPageTitle, @/components/console/ConsoleViewer, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** ConsolePage, handleSendCommand, onOnline, connect, onVisibilityChange, enterHttpFallback, stopWsRetry, tryReconnectWsRef, pollStatus, tryReconnectWs, handleForceStop, clearLogs, downloadLogs, handleRestart, refreshLogsHttp, resetWsFallback, stopLogPolling, handleStop, handleStart
- **Interfaces/Types:** ServerStatus

### `frontend/src/app/servers/[id]/edit/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** next/dynamic, @/components/editor/EditorContainer, @/components/PermissionGate, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react
- **Classes:** None
- **Functions/Components:** EditorPage, toggleTheme, detail, EditorContainer, handleThemeChange
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/files/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** next/dynamic, @/components/BackButton, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/components/files/FileManager, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner
- **Classes:** None
- **Functions/Components:** FilesPage, FileManager
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/mods/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/BackButton, js-cookie, @/components/server/ModSearchModal, @/contexts/AuthContext, lucide-react, axios, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** handleFileUpload, checkUpdates, relevant, previousTasksCount, openConfig, filenames, toggleAll, performSingleUpdate, ServerModsPage, toUpdate, toggleSelection, rollbackMod, bulkUpdate, fetchMods, bulkAction, handleTaskStarted, formData, data, fetchTasks, currentNames
- **Interfaces/Types:** InstalledMod, UpdateInfo

### `frontend/src/app/servers/[id]/players/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** @/components/BackButton, @/contexts/AuthContext, lucide-react, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/api, @/contexts/I18nContext, @/lib/permissions, next/navigation, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** PlayersPage, act
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/scheduler/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** framer-motion, @/components/BackButton, @/lib/permissions, @/contexts/AuthContext, lucide-react, @/hooks/useServerPageTitle, @/components/layout/AppLayout, @/lib/schedulerUi, @/lib/api, @/components/scheduler/SchedulerProfileModal, @/contexts/I18nContext, @/lib/utils, next/navigation, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** toggleProfile, handleSaveProfile, runNowProfile, ServerSchedulerPage, load, handleDeleteProfile
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/settings/page.tsx`
**Summary:** Next.js App Router page/layout definitions
- **Dependencies (Imports):** lucide-react, @/types, @/components/server/ServerCategoryAppSelector, @/components/layout/AppLayout, next/link, @/components/server/MotdField, @/lib/utils, @/lib/permissions, @/components/server/ServerTagManager, @/contexts/AuthContext, next/navigation, @/lib/motd, @/lib/serverTypes, @/components/LoadingSpinner, @/components/discord/DiscordCredentialsPanel, react-hot-toast, react, @/components/BackButton, @/lib/api, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** parts, timer, regenerateRcon, recommendedMajor, getRecommendedJava, save, isCustomJavaMissing, autoTags, load, handleDelete, ServerSettingsPage, testWebhook
- **Interfaces/Types:** None

### `frontend/src/components/BackButton.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** next/link, lucide-react, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** BackButton
- **Interfaces/Types:** Props

### `frontend/src/components/ClientErrorLogger.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/api, @/hooks/useMonacoTheme, @/lib/logger, react
- **Classes:** None
- **Functions/Components:** handleUnhandledRejection, isBenignBrowserError, handleWindowError, serializeRejectionReason, ClientErrorLogger, errorMsg, IGNORED_ERROR_PATTERNS, obj
- **Interfaces/Types:** None

### `frontend/src/components/DynamicManifest.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/appInfo, @/lib/utils, react
- **Classes:** None
- **Functions/Components:** onTheme, build, lastDefaultTitleRef, DynamicManifest
- **Interfaces/Types:** None

### `frontend/src/components/I18nLoadingSplash.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/appInfo, @/contexts/i18nFallbacks, react
- **Classes:** None
- **Functions/Components:** I18nLoadingSplash, resolveSplashLang
- **Interfaces/Types:** SplashLang

### `frontend/src/components/LanguageSelector.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** langToFlag, filtered, LanguageSelector, q, handleSelect, offset, currentLabel
- **Interfaces/Types:** LanguageSelectorProps

### `frontend/src/components/LoadingSpinner.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** Spinner, PuffySpinnerVisual, PuffySpinner, LoadingSpinner
- **Interfaces/Types:** Props

### `frontend/src/components/NotificationCenter.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/lib/notificationStore, lucide-react, next/link, @/lib/api, @/contexts/I18nContext, next/navigation, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** parseDetail, ProgressBar, statusBadgeLabel, useNotificationPoller, toggleDetail, translateNotifText, isOtherKey, translateApiDetail, getIcon, NotificationCenter, grouped, detail, handleCancel, toggleGroup, running, formatEta, notifications, sp
- **Interfaces/Types:** SubProgressShape, の表示は変更しない, NotificationItem, Props

### `frontend/src/components/PermissionGate.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, @/contexts/AuthContext, react
- **Classes:** None
- **Functions/Components:** PermissionGate
- **Interfaces/Types:** Props

### `frontend/src/components/PwaHeaderColor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** mo, apply, readPageBg, PwaHeaderColor, onMq, onTheme
- **Interfaces/Types:** None

### `frontend/src/components/ReauthModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/lib/reauth, react
- **Classes:** None
- **Functions/Components:** cancel, handler, ReauthModal, submit
- **Interfaces/Types:** None

### `frontend/src/components/SwCleanup.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** keys, SwCleanup, PURGE_VERSION, regs
- **Interfaces/Types:** None

### `frontend/src/components/TaskOverlay.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** formatDetail, ProgressBar, isUrl, shortenUrl, TaskPopup, filename, translateI18nText, handleVisibilityChange, useTaskPoller, poll, running, sp, handleTaskStarted, TaskOverlay
- **Interfaces/Types:** Props, BgTask

### `frontend/src/components/ThemeToggle.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, react
- **Classes:** None
- **Functions/Components:** ThemeToggle, toggleTheme, onThemeChange
- **Interfaces/Types:** None

### `frontend/src/components/TimezonePicker.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/SettingsContext, lucide-react, @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** TzSearchModal, formatOffsetBadge, cancelled, filtered, q, TimezonePicker, currentEntry
- **Interfaces/Types:** TzEntry, Props

### `frontend/src/components/Tooltip.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** react-dom, lucide-react, react
- **Classes:** None
- **Functions/Components:** onScroll, tipId, Tooltip, onTriggerKeyDown, onTriggerClick, onKey, normalizeText, onDoc
- **Interfaces/Types:** PositionState, Props

### `frontend/src/components/about/AboutAppModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/lib/appInfo, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** renderNodeDetail, renderAppTab, AboutAppModal, toggleRow, intervalId, pythonItems, renderExternalLink, cacheKey, fetchWithTimeout, renderLicenseText, throwHttpError, renderRow, loadDetail, retrySummary, update, renderPythonDetail, nodeItems, loadMoreRef, classifyLicenseError, renderBundled, tRef, onKey, data, renderDetailRow, renderOssTab
- **Interfaces/Types:** ReactNode, LicenseSummary, TabKey, Ecosystem, DetailState

### `frontend/src/components/alerts/AlertRuleModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, react
- **Classes:** None
- **Functions/Components:** next, m, emptyForm, submit, set, minuteToTime, AlertRuleModal, timeToMinute
- **Interfaces/Types:** Props, AlertRuleFormData

### `frontend/src/components/auth/MfaStepForm.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/security/QrCode, framer-motion
- **Classes:** None
- **Functions/Components:** MfaStepForm
- **Interfaces/Types:** MfaStepFormProps

### `frontend/src/components/backup/BackupHistoryList.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/SettingsContext, lucide-react, @/types, @/lib/utils, @/contexts/I18nContext, @/components/LoadingSpinner
- **Classes:** None
- **Functions/Components:** backupCardKey, BackupHistoryList
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupPathTree.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** BackupPathTree, result, cancelled, ancestor, expand, expandAncestorExcluding, checkboxRef, coveredByAncestor, useTreeCtx, toggleNode, ctxValue, visibleItems, registerLoaded, next, isDescendantOf, hasDescendant, filtered, PathNode, isHiddenForBackupTree, HIDDEN_FILE_NAMES, computeState
- **Interfaces/Types:** Props, SelState, TreeCtxValue, NodeProps

### `frontend/src/components/backup/BackupProfileModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/backup/BackupTaskEditor, lucide-react, @/types, @/components/backup/BackupPathTree, @/contexts/I18nContext, @/components/backup/BackupStorageTargetsEditor, react
- **Classes:** None
- **Functions/Components:** onCurrentChange, submit, parseJson, handleBackdropMouseDown, handleOAuthCompleted, handleTargetModeChange, BackupProfileModal, handleBackdropMouseUp, NumberField, handleChange, initializedRef, normalizePreset, tabs, persistDraft, handleBlur
- **Interfaces/Types:** TargetMode, Props, Tab

### `frontend/src/components/backup/BackupRunProfileModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** normalizePreset, BackupRunProfileModal
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupStorageTargetsEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/backup/destination/AuthStateBadge, lucide-react, @/types, @/components/backup/destination/DestinationBrowserModal, @/lib/api, @/lib/authState, @/contexts/I18nContext, @/components/backup/destination/DestinationForms, react-hot-toast, uuid, react
- **Classes:** None
- **Functions/Components:** normalized, remove, testConnection, index, commit, waitForOAuthMessage, sorted, refreshOAuth, cleanup, parseCredentials, emptyTarget, next, add, timeoutTimer, startOAuth, popupTimer, openFolderPicker, stripMaskedSecrets, BackupStorageTargetsEditor, onStorage, move, onMessage, consumeBridge, derived, accept
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupTaskEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** updateKind, lines, commandLines, firstAction, optionLabel, BackupTaskEditor, deriveSelected, hasCommandEntry, updateCommandText
- **Interfaces/Types:** Props, SelectedKind

### `frontend/src/components/backup/RestoreModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** RestoreModal, TriStateCheckbox, arr, collapseAll, submit, deriveSourceUi, res, detectPreviewErrorKey, buildTree, toggleNode, toggleExpand, StopConfirmDialog, visible, computeNodeState, visibleTree, dfs, sorted, filterTree, expandAll, buildTargetPaths, collectLeaves, results, selectionSummary, formatBytes, decorated, tree, ref, sortRec, blocked, data, TreeRow
- **Interfaces/Types:** TreeNode, return, SourceUiState, NodeState, Props, PreviewItem, PreviewResponse, TreeRowProps

### `frontend/src/components/backup/destination/AuthStateBadge.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** ConnectionResultBadge, AuthStateBadge
- **Interfaces/Types:** Entry

### `frontend/src/components/backup/destination/DestinationBrowserModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/lib/api, @/lib/authState, @/contexts/I18nContext, @/components/backup/destination/DestinationForms, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** handleEnter, buildBreadcrumbs, stripMaskedSecrets, cursor, key, handleConfirm, handleUp, humanizeBackendErrorKey, breadcrumbs, handleSearchSubmit, buildOverrideTarget, handleRefresh, DestinationBrowserModal, preflightError
- **Interfaces/Types:** Props

### `frontend/src/components/backup/destination/DestinationForms.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/backup/destination/AuthStateBadge, lucide-react, @/types, @/lib/authState, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** S3Form, OneDriveForm, file, GoogleDriveForm, SmbForm, FtpCommonFields, Field, FtpForm, Label, DestinationAuthFooter, RootPathField, helperLabelByType, maskPlaceholder, SftpForm, DestinationForm, LocalForm, useStorageTypeLabel, DropboxForm, FtpsForm, READONLY_INPUT, OAuthCommonFields
- **Interfaces/Types:** FormProps

### `frontend/src/components/console/ConsoleFilter.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, react
- **Classes:** None
- **Functions/Components:** handleClickOutside, ConsoleFilter, toggleCategory, ref, clearFilters
- **Interfaces/Types:** Props

### `frontend/src/components/console/ConsoleInput.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, react
- **Classes:** None
- **Functions/Components:** trimmed, sendCommand, handleKeyDown, ConsoleInput, navigateHistory
- **Interfaces/Types:** Props

### `frontend/src/components/console/ConsoleViewer.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, ./ConsoleFilter, @/contexts/I18nContext, @/lib/logClassifier, react
- **Classes:** None
- **Functions/Components:** parts, prevMatch, scrollToBottom, classifier, parseI18nLine, filteredLogs, scrollToLine, ConsoleViewer, lineColor, HighlightedLine, handleScroll, nextMatch, scrollToTop, cats, indices
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/Tooltip, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** DiscordCredentialEditor, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialInheritModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/Tooltip, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** DiscordCredentialInheritModal, src, source, handleSelectSource, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialsPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/Tooltip, lucide-react, ./DiscordCredentialInheritModal, @/lib/scheduler/taskTypes, @/lib/api, @/contexts/I18nContext, ./DiscordCredentialEditor, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** toggleEnabled, filtered, openCreate, handleSubmit, handleInheritSubmit, load, openEdit, gres, DiscordCredentialsPanel, handleDelete
- **Interfaces/Types:** Props

### `frontend/src/components/editor/BackupConfirmModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** BackupConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorContainer.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, ./EncodingConfirmModal, ./MonacoEditorWrapper, ./MonacoDiffWrapper, @/hooks/useEditorState, ./UnsavedConfirmModal, next/navigation, ./EditorTabs, ../LoadingSpinner, @/hooks/useVisualViewport, @/hooks/useFileTree, ./EditorSidebar, @/hooks/useMonacoTheme, @/hooks/useAutoSave, ./EditorStatusBar, react-hot-toast, react, ./BackupConfirmModal, ./EditorToolbar, @/lib/api, @/contexts/I18nContext, @/lib/logger
- **Classes:** None
- **Functions/Components:** handleUnhandledRejection, safeStringify, handleSaveRequest, handleConfirmSaveAndClose, handleGotoLine, handleKeyDown, tab, handleOpenFile, isMonacoNoise, handleCloseRequest, handleFormat, performSave, content, target, handleExitRequest, safeRunAction, hasDirty, handleEncodingConvert, handleSearch, editorRef, handleConfirmCloseWithoutSaving, exists, EditorContainer, handleError
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorSidebar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/hooks/useFileTree, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** renderTree, EditorSidebar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorStatusBar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/editorUtils, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** EditorStatusBar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorTabs.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/hooks/useEditorState, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** EditorTabs
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorToolbar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** EditorToolbar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EncodingConfirmModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** EncodingConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/editor/MonacoDiffWrapper.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/editorUtils, @/hooks/useMonacoTheme, @/components/LoadingSpinner, @monaco-editor/react
- **Classes:** None
- **Functions/Components:** handleBeforeMount, MonacoDiffWrapper
- **Interfaces/Types:** Props

### `frontend/src/components/editor/MonacoEditorWrapper.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/editorUtils, @/hooks/useMonacoTheme, @monaco-editor/react, @/components/LoadingSpinner, react
- **Classes:** None
- **Functions/Components:** handleEditorDidMount, handleEditorBeforeMount, MonacoEditorWrapper
- **Interfaces/Types:** Props

### `frontend/src/components/editor/UnsavedConfirmModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** UnsavedConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileActionBar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/lib/archiveUtils
- **Classes:** None
- **Functions/Components:** ActionButton, FileActionBar
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileBreadcrumbs.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react
- **Classes:** None
- **Functions/Components:** FileBreadcrumbs
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileContextMenu.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/lib/archiveUtils, lucide-react, @/types, react
- **Classes:** None
- **Functions/Components:** handle, handleClickOutside, handleEsc, FileContextMenu, handleReflow, MenuItem, raf
- **Interfaces/Types:** ContextMenuState, Props

### `frontend/src/components/files/FileEditorModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, react
- **Classes:** None
- **Functions/Components:** handleSave, FileEditorModal, handleKeyDown
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileList.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, ./FileRow, lucide-react, @/types, @/hooks/useFileManager, react
- **Classes:** None
- **Functions/Components:** handleDragOver, handleDragEnter, handleDrop, handleDragLeave, SortIcon, FileList
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileManager.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/types, ./FileList, @/lib/permissions, @/hooks/useFileSelection, @/contexts/AuthContext, next/navigation, ./FileActionBar, @/contexts/SettingsContext, ./FileContextMenu, @/hooks/useFileOperations, react-hot-toast, react, ./TransferModal, ./FileToolbar, @/hooks/useFileManager, ./FileBreadcrumbs, @/lib/api, ./RenameModal
- **Classes:** None
- **Functions/Components:** handleItemClick, openEditor, handleNewFolder, isEditable, FileManager, handleContextMenuAction
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileRow.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/lib/utils, react
- **Classes:** None
- **Functions/Components:** handleCheckboxClick, handleTouchEnd, handleContextMenu, isEditable, handleTouchStart, FileRow, handleTouchMove
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileToolbar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/hooks/useFileManager, @/hooks/useFileOperations
- **Classes:** None
- **Functions/Components:** FileToolbar
- **Interfaces/Types:** Props

### `frontend/src/components/files/RenameModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, react
- **Classes:** None
- **Functions/Components:** RenameModal, handleEsc, submit
- **Interfaces/Types:** Props

### `frontend/src/components/files/TransferModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, @/lib/api, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** destDirs, handleExecute, destServer, TransferModal, loadDestDir, breadcrumbs, handleStart, res, names
- **Interfaces/Types:** Props, ConflictStrategy, EligibleServer, Operation

### `frontend/src/components/icons/JavaCupIcon.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** JavaCupIcon
- **Interfaces/Types:** JavaCupIconProps

### `frontend/src/components/import/ImportModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/logger, framer-motion, ./useImportSession, @/lib/notificationStore, lucide-react, @/components/server/ServerCategoryAppSelector, @/lib/serverTypes, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/importUpload, ./LocalServerDirectoryPicker, react-hot-toast, @/components/server/McVersionSelector, react
- **Classes:** None
- **Functions/Components:** t, handleLocalSubmit, active, ImportModal, v, handleCommit, patchField, entries, startUpload, data, CompletedMessage, handler, onDrop, selectSource, handleError, applyCreateResponse
- **Interfaces/Types:** が判明した際にも連動, Props, const, が返った場合は, FolderEntry

### `frontend/src/components/import/LocalServerDirectoryPicker.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, @/lib/api, react
- **Classes:** None
- **Functions/Components:** fetchDirectories, res, found, LocalServerDirectoryPicker
- **Interfaces/Types:** LocalDirectoryItem, Props

### `frontend/src/components/import/useImportSession.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/logger, @/lib/api, react
- **Classes:** None
- **Functions/Components:** patchSession, refresh, useImportSession, commitSession, data, flushPatch, clearPatchError, tick, sendPatch, cancelSession
- **Interfaces/Types:** ImportSessionState, UseImportSessionResult

### `frontend/src/components/layout/AppLayout.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/AuthContext, @/components/ReauthModal, @/components/layout/Sidebar, @/components/layout/Header, @/components/PermissionGate, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, react
- **Classes:** None
- **Functions/Components:** AppLayout, routerRef
- **Interfaces/Types:** AppLayoutProps

### `frontend/src/components/layout/Header.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/NotificationCenter, react, lucide-react, @/lib/appInfo, @/contexts/I18nContext, @/components/users/UserSettingsModal
- **Classes:** None
- **Functions/Components:** toggleTheme, Header
- **Interfaces/Types:** HeaderProps

### `frontend/src/components/layout/Sidebar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/NotificationCenter, @/components/about/AboutAppModal, @/components/icons/JavaCupIcon, @/contexts/AuthContext, lucide-react, next/link, @/lib/appInfo, @/contexts/I18nContext, next/navigation, @/components/LoadingSpinner, react
- **Classes:** None
- **Functions/Components:** Sidebar, next, visibleNavItems, TaskBadge, isNavItemActive, renderSidebarContent, handleThemeChange, handleClick, timerRef, handleNavStart, allHrefs, detail, toggleDark, handler, hasLongerMatch, NavLink, visibleAdminItems, NavigationOverlay
- **Interfaces/Types:** NavItem

### `frontend/src/components/metrics/AdvancedChart.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsAnomaly, @/types, @/lib/designTokens, @/lib/metricsFormat, recharts, @/lib/chartColors, react
- **Classes:** None
- **Functions/Components:** allEvents, def, onUp, bandsMap, active, AdvancedChart, groups, g, label, chartData, axisOf
- **Interfaces/Types:** をそのまま表示, Props, ChartEvent, SeriesDef, AdvancedPoint, MetricUnit

### `frontend/src/components/metrics/AutoRefreshControl.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, react
- **Classes:** None
- **Functions/Components:** AutoRefreshControl, timer, delaySec
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/BaselinePanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** BaselinePanel, cancelled, fmt
- **Interfaces/Types:** None

### `frontend/src/components/metrics/ChangeEventForm.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/api, react
- **Classes:** None
- **Functions/Components:** ChangeEventForm, TYPES, submit
- **Interfaces/Types:** None

### `frontend/src/components/metrics/ComparePanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/types, @/lib/designTokens, @/lib/metricsFormat, recharts, @/lib/api, @/lib/utils, react
- **Classes:** None
- **Functions/Components:** id, ComparePanel, rows, toggle, epochs, fmtVal
- **Interfaces/Types:** MetricKey, MetricUnit, Props

### `frontend/src/components/metrics/CustomRangeForm.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/datetimeTz, react
- **Classes:** None
- **Functions/Components:** CustomRangeForm, apply, FUTURE_SKEW_MS
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/ExportPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/components/LoadingSpinner, @/lib/api, react
- **Classes:** None
- **Functions/Components:** run, ExportPanel
- **Interfaces/Types:** ExportFormat, ExportState

### `frontend/src/components/metrics/ForecastCard.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** ForecastCard, cancelled
- **Interfaces/Types:** None

### `frontend/src/components/metrics/JvmWorldPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, recharts, @/types, @/lib/designTokens
- **Classes:** None
- **Functions/Components:** JvmWorldPanel, capOf, hasGc, reasonText, hasWorld, noteBox, hasJvm
- **Interfaces/Types:** Props, Cap

### `frontend/src/components/metrics/KpiCards.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, @/types
- **Classes:** None
- **Functions/Components:** KpiCards, stat
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/MetricsChart.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** recharts, @/types, @/lib/designTokens
- **Classes:** None
- **Functions/Components:** hasData, MetricsChart
- **Interfaces/Types:** ChartPoint, Props

### `frontend/src/components/metrics/MetricsHeatmap.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, @/types, @/lib/designTokens, react
- **Classes:** None
- **Functions/Components:** grid, MetricsHeatmap, hours, c, cellColor
- **Interfaces/Types:** Props, MetricUnit

### `frontend/src/components/metrics/MetricsSummaryTable.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, @/types
- **Classes:** None
- **Functions/Components:** stateLabel, MetricsSummaryTable, cell, missingLabel
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/MissingDataDetailModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/types, react
- **Classes:** None
- **Functions/Components:** tpsNotMeasured, errorRows, statusCounts, fieldRows, missingTimes, MissingDataDetailModal
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PlayerAnalyticsCard.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, @/types
- **Classes:** None
- **Functions/Components:** PlayerAnalyticsCard, item
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/types, @/lib/metricsFormat, @/lib/api, @/lib/utils, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** fetchSettings, kpiBox, PlayerUniqueRepeatPanel, handleRotateSalt, res
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PrivacyConsentModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, lucide-react, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** PrivacyConsentModal, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/ReportButton.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/api, js-cookie, react
- **Classes:** None
- **Functions/Components:** downloadPdf, openHtml, ReportButton
- **Interfaces/Types:** None

### `frontend/src/components/metrics/SavedViewsBar.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** remove, SavedViewsBar, save, res
- **Interfaces/Types:** None

### `frontend/src/components/roles/RoleEditModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/server-scope/ServerScopeEditor, framer-motion, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** RoleEditModal, submit, renderSection, alive, grouped, toggle, sortEntries
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/ExecutionControlEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./execution/useExecutionCandidates, @/components/Tooltip, ./NumberDraftInput, ./execution/TagSelector, @/contexts/I18nContext, ./execution/ExclusiveGroupPicker, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** ExecutionControlEditor, set, FieldLabel
- **Interfaces/Types:** Props, FlagDef

### `frontend/src/components/scheduler/NumberDraftInput.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./useNumberDraft
- **Classes:** None
- **Functions/Components:** NumberDraftInput
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/SchedulerPreviewPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/SettingsContext, react, @/lib/api, @/contexts/I18nContext, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** run, SchedulerPreviewPanel, res
- **Interfaces/Types:** SchedulerDefinitions, Props, NormalizedProfileConfig

### `frontend/src/components/scheduler/SchedulerProfileModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, ./SchedulerPreviewPanel, @/lib/scheduler/taskDefinitions, ./ExecutionControlEditor, lucide-react, ./SchedulerScheduleTab, ./conditions/ConditionGroupEditor, ./useSchedulerProfileForm, ./SchedulerTaskList, ./TargetsEditor, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** SchedulerProfileModal, validateForSubmit, isBlank, submit
- **Interfaces/Types:** が空のままなら未選択エラー, Props, Tab, が未選択

### `frontend/src/components/scheduler/SchedulerScheduleTab.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./cron/CronBuilder, @/components/Tooltip, ./useNumberDraft, @/contexts/SettingsContext, @/contexts/I18nContext, @/components/TimezonePicker, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** jitterDraft, setSched, delayDraft, handleTimezoneChange, currentKindDef, intervalDraft, handleRunAtChange, SchedulerScheduleTab, FieldLabel
- **Interfaces/Types:** Props, NormalizedProfileConfig, CronPresetDef, ScheduleKindDef

### `frontend/src/components/scheduler/SchedulerTaskList.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, @/lib/scheduler/discordTemplates, ./tasks/TaskItemEditor, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** add, remove, move, update, showEmptyHint, replace, SchedulerTaskList
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/TargetsEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/scheduler, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** TargetsEditor, toggleServer, set
- **Interfaces/Types:** 等を簡易タグとして扱う, Props

### `frontend/src/components/scheduler/useNumberDraft.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** normalized, useNumberDraft, commit, parseNumber, setText
- **Interfaces/Types:** UseNumberDraftOptions

### `frontend/src/components/scheduler/useSchedulerProfileForm.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/api, @/lib/scheduler, react
- **Classes:** None
- **Functions/Components:** safeJsonArray, arr, discordTemplates, update, taskDefs, taskCategories, run, buildSubmitPayload, data, presetOptions, res, taskMeta, useSchedulerProfileForm, updateConfig
- **Interfaces/Types:** SchedulerDefinitions, SchedulerTaskItem, SchedulerFormState, DiscordCredentialSetSafe, SchedulerProfileLite, DiscordTemplateDef, NormalizedProfileConfig, TaskCommonMetaDefaults

### `frontend/src/components/scheduler/conditions/ConditionGroupEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./ConditionRow, lucide-react, @/lib/scheduler, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** updateChild, children, removeChild, addGroup, ConditionGroupEditor, addLeaf
- **Interfaces/Types:** SchedulerDefinitions, ConditionLeaf, ConditionNode, ConditionGroup, Props

### `frontend/src/components/scheduler/conditions/ConditionModifierPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ../NumberDraftInput, @/components/Tooltip, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** ConditionModifierPanel
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/conditions/ConditionRow.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, react, lucide-react, ./ConditionModifierPanel, ./ConditionValueInput, @/contexts/I18nContext, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** categoryKinds, filteredOperators, firstKind, onKindChange, k, ConditionRow, update, currentKindDef, operators, INPUT_CLS, currentCatDef, tOrEmpty
- **Interfaces/Types:** Props, as

### `frontend/src/components/scheduler/conditions/ConditionValueInput.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** ConditionValueInput, tOrEmpty
- **Interfaces/Types:** Props, as, ごとに

### `frontend/src/components/scheduler/cron/CronAdvancedMode.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/scheduler, ./CronFieldEditor, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** CronAdvancedMode, set
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronBuilder.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** react, ./CronAdvancedMode, ./CronEasyMode, ./CronDirectInput, @/lib/api, @/contexts/I18nContext, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** CronBuilder, updateFromEasy, run, validation, updateFromRaw, updateFromFields
- **Interfaces/Types:** Props, CronPresetDef, CronFieldsState

### `frontend/src/components/scheduler/cron/CronDirectInput.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** CronDirectInput
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronEasyMode.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, ../NumberDraftInput, @/lib/scheduler, react
- **Classes:** None
- **Functions/Components:** preset, apply, CronEasyMode, applyWeekly, applyMonthly, applyDaily
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronFieldEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, ../NumberDraftInput, @/lib/scheduler, react
- **Classes:** None
- **Functions/Components:** labelOf, CronFieldEditor, initialFor, cur, items
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/execution/ExclusiveGroupPicker.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** ExclusiveGroupPicker, handleSelect, merged
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/execution/TagSelector.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./useExecutionCandidates, react
- **Classes:** None
- **Functions/Components:** commitFreeInput, TagSelector, selected, savedOnly, knownSet, toggle, list
- **Interfaces/Types:** Props, GroupRow

### `frontend/src/components/scheduler/execution/useExecutionCandidates.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/api, react
- **Classes:** None
- **Functions/Components:** useExecutionCandidates, ids, serverTags, serverTagGroups, results, run, data, extractGroups
- **Interfaces/Types:** 由来, から自動収集, ServerTagGroups, ServerLite, ExecutionCandidates

### `frontend/src/components/scheduler/tasks/TaskCommonMetaEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ../NumberDraftInput, @/lib/scheduler/taskTypes, @/components/Tooltip, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** TaskCommonMetaEditor
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/tasks/TaskDynamicForm.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, @/lib/scheduler/discordTemplates, lucide-react, @/lib/scheduler/taskTypes, @/contexts/I18nContext, ./TaskFieldInputs, react
- **Classes:** None
- **Functions/Components:** prevTemplateRef, cred, TaskDynamicForm, renderField, lastInheritedRef, channelIdHelper, FieldRow, visibleFields, computeChannelIdHelper, effectiveBackups
- **Interfaces/Types:** ChannelIdHelper, Props, FieldRowProps

### `frontend/src/components/scheduler/tasks/TaskFieldInputs.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/scheduler/taskDefinitions, lucide-react, @/lib/scheduler/taskTypes, ../useNumberDraft, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** isSensitive, remove, WeekdaysInput, BoolInput, EmbedFieldsInput, has, SchedulerProfileSelectInput, ColorInput, INPUT_CLS, setOne, HeadersInput, TimeInput, IntInput, StringInput, SecretInput, next, add, srv, filtered, normalizeHex, toggle, DateTimeInput, setPair, ServerSelectInput, DiscordCredentialSelectInput, BackupProfileSelectInput, s, TextareaInput, tryTranslate, EnumInput
- **Interfaces/Types:** ServerSelectProps, SchedulerProfileSelectProps, BackupSelectProps, BaseProps, DiscordCredSelectProps

### `frontend/src/components/scheduler/tasks/TaskItemEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, @/lib/scheduler/taskDefinitions, ./TaskDynamicForm, lucide-react, ./TaskCommonMetaEditor, @/lib/scheduler/taskTypes, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** TaskItemEditor, tasksForCat
- **Interfaces/Types:** が解決できているなら, は無効になり得るので, と, が空のままカテゴリだけ選んでも値が保存されず, が空, が変わった場合に追従する, が選ばれていればそちらを優先, が変わった場合, から派生したカテゴリ, Props, が反映されたとき, から派生

### `frontend/src/components/security/AdminSessionsCard.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/SettingsContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** revoke, alive, load, res, regionLabel, AdminSessionsCard
- **Interfaces/Types:** UserOption, AdminSessionInfo

### `frontend/src/components/security/MfaSetupCard.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/security/QrCode, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** toggleDismissed, startSetup, MfaSetupCard, disable, confirm
- **Interfaces/Types:** None

### `frontend/src/components/security/QrCode.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** qrcode, react
- **Classes:** None
- **Functions/Components:** QrCode, cancelled
- **Interfaces/Types:** None

### `frontend/src/components/server/CreateServerModBedrockFields.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/server/useCreateServerVersions, lucide-react, @/types, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** visible, CreateServerModBedrockFields
- **Interfaces/Types:** Props

### `frontend/src/components/server/CreateServerModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/lib/createServerPayload, @/lib/notificationStore, lucide-react, @/types, @/components/server/ServerCategoryAppSelector, @/components/server/useCreateServerVersions, @/lib/serverTypes, @/lib/api, @/components/server/CreateServerVersionFields, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** cancelled, submit, CreateServerModal, INPUT_CLS, handleServerTypeChange, isProxy, setMcVersion, defaultVer
- **Interfaces/Types:** CreateServerFormState, CreateServerModalProps

### `frontend/src/components/server/CreateServerVersionFields.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/types, @/components/server/useCreateServerVersions, @/components/server/DownloadUrlPreview, @/contexts/I18nContext, @/components/server/CreateServerModBedrockFields
- **Classes:** None
- **Functions/Components:** renderSimpleVersionSelect, CreateServerVersionFields
- **Interfaces/Types:** Props

### `frontend/src/components/server/DownloadUrlPreview.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/types, axios, @/lib/api, @/lib/utils, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** timer, DownloadUrlPreview, ready, canRequestPreview, res
- **Interfaces/Types:** DownloadUrlPreviewProps

### `frontend/src/components/server/McVersionSelector.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, @/lib/api, react
- **Classes:** None
- **Functions/Components:** updateSnapshots, McVersionSelector, displayOptions, loadVersions, effectiveSnapshots
- **Interfaces/Types:** McVersionItem, Props

### `frontend/src/components/server/ModSearchModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, js-cookie, lucide-react, @/lib/api, @/contexts/I18nContext, @/components/LoadingSpinner, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** ModSearchModal, file, confirmInstall, toggleDep, fetchDetails, handleInstallClick, data
- **Interfaces/Types:** ModSearchModalProps

### `frontend/src/components/server/MotdEditorModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/motd, @/components/server/MotdPreview, lucide-react, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** result, insertBreak, copyEncoded, lineCount, encoded, MotdEditorModal, insertFormat, applyInsert, insertColor, handleSave, errors, formatIcon
- **Interfaces/Types:** MotdEditorModalProps

### `frontend/src/components/server/MotdField.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/motd, @/components/server/MotdEditorModal, @/components/server/MotdPreview, lucide-react, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** MotdField
- **Interfaces/Types:** MotdFieldProps

### `frontend/src/components/server/MotdPreview.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/motd, react
- **Classes:** None
- **Functions/Components:** MotdPreview, obfuscateChar, lines, segmentStyle
- **Interfaces/Types:** MotdPreviewProps

### `frontend/src/components/server/ServerBackupQuickPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/SettingsContext, lucide-react, @/types, next/link, @/lib/api, @/lib/utils, @/components/backup/BackupRunProfileModal, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** ServerBackupQuickPanel, openModal, hasProfiles, runProfile
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerCard.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/components/server/ServerIcon, @/contexts/AuthContext, lucide-react, @/types, next/link, @/components/TaskOverlay, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** runningTask, restart, start, stop, forceKill, ServerCard
- **Interfaces/Types:** Props, const, ではなく

### `frontend/src/components/server/ServerCategoryAppSelector.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/serverIcon, @/types, @/lib/serverTypes, @/lib/utils, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** handleCategoryChange, ServerCategoryAppSelector
- **Interfaces/Types:** ServerCategoryAppSelectorProps, 変更コールバック, が変化した場合に第1段階カテゴリを連動

### `frontend/src/components/server/ServerIcon.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/types, @/lib/serverIcon, react
- **Classes:** None
- **Functions/Components:** ServerIcon
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerMetricsPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/lib/metricsFormat, recharts, @/types, @/lib/designTokens
- **Classes:** None
- **Functions/Components:** hasTps, ServerMetricsPanel
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerQuickLinks.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, next/link, @/lib/utils, @/lib/permissions
- **Classes:** None
- **Functions/Components:** visibleLinks, href, ServerQuickLinks, label
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerTagManager.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** ./useServerTags, @/contexts/I18nContext, lucide-react, react
- **Classes:** None
- **Functions/Components:** handleAdd, handleConfirmEdit, ServerTagManager, handleStartEdit, handleCancelEdit
- **Interfaces/Types:** Props

### `frontend/src/components/server/useCreateServerVersions.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/server/useVersionBuildPair, @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** safeReleases, installers, visible, filtered, getDefaultVersionForType, fallback, initMc, firstStable, res, releases, useCreateServerVersions
- **Interfaces/Types:** BuildChannelItem, NeoForgeVersionItem, NeoForgeMeta

### `frontend/src/components/server/useServerTags.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/types, @/lib/api, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** remove, useServerTags, update, prev, err, validate, create, normalize, res, reload
- **Interfaces/Types:** UseServerTagsResult

### `frontend/src/components/server/useVersionBuildPair.ts`
**Summary:** Reusable React components
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** cancelled, useVersionBuildPair
- **Interfaces/Types:** UseVersionBuildPairOptions

### `frontend/src/components/server-scope/ServerScopeEditor.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** scope, save, ServerScopeEditor, alive, toggle, getPayload
- **Interfaces/Types:** ServerScopeEditorHandle, Props

### `frontend/src/components/users/CreateUserModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, ./UserPermissionPanel, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, ./UserRoleSelector, react
- **Classes:** None
- **Functions/Components:** toggleRole, submit, CreateUserModal, selectedPermKeys, alive
- **Interfaces/Types:** Props

### `frontend/src/components/users/PasswordChangeModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, lucide-react, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, @/components/security/MfaSetupCard, react
- **Classes:** None
- **Functions/Components:** PasswordChangeModal, submit
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserEditModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** framer-motion, @/contexts/AuthContext, ./UserPermissionPanel, lucide-react, @/types, ./UserMfaPanel, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, ./UserRoleSelector, react
- **Classes:** None
- **Functions/Components:** uroles, grantsSaveRef, toggleRole, submit, currentIds, alive, handleCancel, UserEditModal
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserMfaPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/AuthContext, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** UserMfaPanel, forceReset, load, res, savePolicy
- **Interfaces/Types:** MfaState

### `frontend/src/components/users/UserPermissionPanel.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/components/Tooltip, @/contexts/AuthContext, lucide-react, @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/lib/permissions, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** UserPermissionPanel, stageRemove, stageAdd, fmtDate, load, sourceBadge, globalDeny, combined, originalCount, dirty, master, scopeLabel, visibleGrants, FieldLabel, rel, persistChanges, remaining, unstageAdd, allowSids, permLabel, permLabelByKey, denySids, serverNameMap, mergedEffective, adds, globalAllow
- **Interfaces/Types:** ServerOption, Props, PendingGrant

### `frontend/src/components/users/UserRoleSelector.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** lucide-react, @/types, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** UserRoleSelector
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserSettingsModal.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/AuthContext, lucide-react, react-hot-toast, @/lib/api, @/lib/utils, @/contexts/I18nContext, @/components/LanguageSelector, react
- **Classes:** None
- **Functions/Components:** renderPw, savePassword, UserSettingsModal, applyLanguage
- **Interfaces/Types:** None

### `frontend/src/components/users/UserTable.tsx`
**Summary:** Reusable React components
- **Dependencies (Imports):** @/contexts/AuthContext, lucide-react, @/types, @/lib/utils, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** canEditTarget, isSuper, UserTable, fmt
- **Interfaces/Types:** Props

### `frontend/src/contexts/AuthContext.tsx`
**Summary:** State management using React Context
- **Dependencies (Imports):** @/types, @/lib/api, js-cookie, react
- **Classes:** None
- **Functions/Components:** useAuth, hasPermission, t, refreshUser, logout, loginWithMfa, AuthProvider, grants, res, login, hasServerPermission, hasGroupGrant
- **Interfaces/Types:** AuthContextType, PermissionGrantBrief, AuthUser

### `frontend/src/contexts/I18nContext.tsx`
**Summary:** State management using React Context
- **Dependencies (Imports):** react, @/lib/api, @/components/I18nLoadingSplash, react-hot-toast, ./i18nFallbacks
- **Classes:** None
- **Functions/Components:** t, onStorage, fetchLanguages, I18nProvider, match, data, useI18n, fetchLang, detectBrowserLang, applyLang, markReady, getFallback, watchdog, getNestedValue
- **Interfaces/Types:** I18nContextType

### `frontend/src/contexts/SettingsContext.tsx`
**Summary:** State management using React Context
- **Dependencies (Imports):** @/lib/api, @/lib/utils, react
- **Classes:** None
- **Functions/Components:** SettingsProvider, getToken, patchSettings, res, formatDateTZ, useAppSettings, reload
- **Interfaces/Types:** SettingsContextType, AppSettings

### `frontend/src/contexts/i18nFallbacks.ts`
**Summary:** State management using React Context
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** LangData

### `frontend/src/hooks/useAutoSave.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** timerRef, useAutoSave
- **Interfaces/Types:** None

### `frontend/src/hooks/useBackupHistory.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/types, @/lib/api, @/lib/utils, @/contexts/I18nContext, react-hot-toast, react
- **Classes:** None
- **Functions/Components:** useResolveProfileName, onCompleted, stopPolling, POLL_DURATION_AFTER_TASK_MS, scheduleNextPoll, computePollInterval, isOtherProfileName, onStarted, useBackupHistory
- **Interfaces/Types:** UseBackupHistoryResult

### `frontend/src/hooks/useEditorState.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/lib/logger, react
- **Classes:** None
- **Functions/Components:** next, useEditorState, updateContent, toggleReadOnly, parsedTabs, closeFile, draftKey, activeTab, existing, dirtyTabs, markSaved
- **Interfaces/Types:** EditorTab

### `frontend/src/hooks/useFileManager.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** react-hot-toast, @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** useFileManager, handleSort, sortedItems, loadDir
- **Interfaces/Types:** SortKey, SortDirection, ViewMode

### `frontend/src/hooks/useFileOperations.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** react-hot-toast, @/lib/api, react
- **Classes:** None
- **Functions/Components:** handleBatchMove, handleBatchCopy, handleBatchDelete, handleExtract, handleRename, handlePaste, handleDownload, handleUpload, handleBatchDownload, handleCompress, useFileOperations, handleBatchExtract
- **Interfaces/Types:** ClipboardState

### `frontend/src/hooks/useFileSelection.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/types, react
- **Classes:** None
- **Functions/Components:** toggleSelection, selectAll, clearSelection, useFileSelection
- **Interfaces/Types:** None

### `frontend/src/hooks/useFileTree.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/types, @/lib/api, react
- **Classes:** None
- **Functions/Components:** children, useFileTree, findNode, loadRoot, res, updateTree, toggleNode
- **Interfaces/Types:** TreeNode

### `frontend/src/hooks/useMonacoTheme.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/lib/designTokens, @/lib/logger, @monaco-editor/react, react
- **Classes:** None
- **Functions/Components:** active, useMonacoTheme, existingLangs, registerMonacoCustomThemes, isMonacoCancelation
- **Interfaces/Types:** Monaco

### `frontend/src/hooks/useServerPageTitle.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/appInfo, @/lib/api, react
- **Classes:** None
- **Functions/Components:** useServerPageTitle, cancelled, title
- **Interfaces/Types:** None

### `frontend/src/hooks/useVisualViewport.ts`
**Summary:** Custom React hooks
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** handleResize, useVisualViewport
- **Interfaces/Types:** None

### `frontend/src/lib/api.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** js-cookie, axios, @/lib/logger, @/lib/reauth, @/contexts/i18nFallbacks, react-hot-toast
- **Classes:** None
- **Functions/Components:** javaApi, delegationApi, playerApi, alertApi, res, transferApi, discordApi, serverScopeApi, groupApi, backupDestApi, pick, settingsApi, isDocumentHidden, getWsBase, sftpApi, form, reportsApi, roleApi, notificationApi, clearAuthCookie, isBackgroundNetworkError, getApiBase, consoleApi, discordCredentialsApi, serverApi, SERVER_ICON_PATH_RE, serverIconApi, setAuthCookie, api, serverTagApi, authApi, languageApi, securityApi, schedulerApi, resolveBuiltinMessage, viewsApi, cookieOptions, backupApi
- **Interfaces/Types:** LangData, MetricsQueryParams, AxiosRequestConfig

### `frontend/src/lib/appInfo.generated.json`
**Summary:** Frontend utilities and API clients
- **Type:** Other file

### `frontend/src/lib/appInfo.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./appInfo.generated.json
- **Classes:** None
- **Functions/Components:** resolveLocalizedText, sanitize, matchedKey
- **Interfaces/Types:** LicenseInfo, AppInfo, CopyrightInfo

### `frontend/src/lib/archiveUtils.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** areAllExtractable, isExtractableArchive
- **Interfaces/Types:** None

### `frontend/src/lib/authState.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/types
- **Classes:** None
- **Functions/Components:** missing, nextActionHint, nowSec, readCredentials, deriveAuthState, isOAuthType, canBrowseDestination, isSecretPresent, nextActionHintKey
- **Interfaces/Types:** None

### `frontend/src/lib/chartColors.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/createServerPayload.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/serverTypes, @/types, @/components/server/useCreateServerVersions
- **Classes:** None
- **Functions/Components:** buildCreateServerPayload
- **Interfaces/Types:** CreateServerFormState, const

### `frontend/src/lib/datetimeTz.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** formatEpochInTz, wallTimeToUtcIso, offsetAt, get
- **Interfaces/Types:** None

### `frontend/src/lib/designTokens.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/editorUtils.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** getLanguageFromPath, getWordCount, getCharCount, getLineCount, detectLineEnding
- **Interfaces/Types:** None

### `frontend/src/lib/importUpload.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/api
- **Classes:** UploadSourceChangedError
- **Functions/Components:** assertSourceUnchanged, buildFolderManifest, sha256Hex, collectDropEntries, files, queue, readBatch, uploadArchiveChunks, normalizeRelPath, uploadFolderFiles, collectDirectoryEntry, worker, digest, f, reader, collectDroppedFiles, collectPickerEntries
- **Interfaces/Types:** FolderUploadResult, ImportResumeState, FolderManifest, ArchiveUploadResult, FolderEntry

### `frontend/src/lib/logClassifier.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** FabricLogClassifier, BedrockLogClassifier, ForgeLogClassifier, PaperLogClassifier, CommonLogClassifier
- **Functions/Components:** getClassifier
- **Interfaces/Types:** ILogClassifier

### `frontend/src/lib/logger.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** getConfiguredLogLevel, shouldOutputToConsole, stringifyArg, shouldSendWithDebounce, isErrorLike, dispatchToBackend, logger, normalizeLogLevel, writeConsole, extractMessageAndStack, resolveApiBase
- **Interfaces/Types:** LogLevel, LogLevelInput, ClientLogPayload

### `frontend/src/lib/metricsAnomaly.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/components/metrics/AdvancedChart
- **Classes:** None
- **Functions/Components:** calculateBollingerBands, variance, mean, extractAnomalyEvents
- **Interfaces/Types:** BollingerBandData, SensitivityLevel

### `frontend/src/lib/metricsFormat.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** formatPercent, formatDuration, formatMs, formatKbps, formatTps, formatCount, formatByUnit, formatMb
- **Interfaces/Types:** MetricUnit

### `frontend/src/lib/motd.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** decodeMotdFromProperties, lines, escapeNonAscii, normalizeBedrockServerName, encodeMotdForProperties, requiresUnicodeEscape, insertCodeAt, insertNewlineAt, validateJavaMotd, parseMotdToLines, validateBedrockServerName
- **Interfaces/Types:** MotdStyle, MotdSegment, MotdColor, MotdFormat

### `frontend/src/lib/notificationStore.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/api, @/components/NotificationCenter, react-hot-toast
- **Classes:** None
- **Functions/Components:** subscribeNotifications, queuedImmediate, wasRunning, pollOnce, startNotificationPolling, dispatchCompletionEvents, scheduleNext, currentInterval, getNotificationsSnapshot, notificationsAreEqual, justCompleted, refreshNotificationsNow, listeners, emit
- **Interfaces/Types:** None

### `frontend/src/lib/permissions.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** isServerScopedPermission, isServerInScope
- **Interfaces/Types:** ServerPermissionKey

### `frontend/src/lib/reauth.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/api, axios
- **Classes:** None
- **Functions/Components:** setReauthToken, requestReauth, getReauthToken, onCompleted, onCancelled, completed, isReauthRequired, withReauth, cleanup
- **Interfaces/Types:** None

### `frontend/src/lib/schedulerUi.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/scheduler, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** schedulerTaskNeedsServer, buildSchedulerTriggerSummary, buildSchedulerLastRunLabel, schedulerTaskTypeOptions
- **Interfaces/Types:** Translator

### `frontend/src/lib/serverIcon.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/lib/api, axios, @/lib/logger
- **Classes:** None
- **Functions/Components:** getDefaultServerIcon, fetchServerIconUrl, revokeServerIconUrl
- **Interfaces/Types:** 用の汎用フォールバックアイコン, の場合, からデフォルトアイコンのパスを返す

### `frontend/src/lib/serverTypes.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** @/types
- **Classes:** None
- **Functions/Components:** getCategoryByServerType, getDefaultServerTypeForCategory, allowed, isProxyServerType, isServerType
- **Interfaces/Types:** None

### `frontend/src/lib/utils.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** clsx, tailwind-merge, @/contexts/i18nFallbacks
- **Classes:** None
- **Functions/Components:** builtinLookup, formatBytes, langToBcp47, tag, cn, formatDate, formatUptime, extractErrorMessage, fb, i, detail, formatDateShort
- **Interfaces/Types:** LangData, ClassValue

### `frontend/src/lib/scheduler/cron.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./types
- **Classes:** None
- **Functions/Components:** ok, values, parseField, parseCronToFields, fieldHumanText, buildField, dayName, validateCronSyntax, buildCronFromFields, parseToken
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/datetimeLocal.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** isoToDatetimeLocal, datetimeLocalToIso, getZonedParts, resolveEffectiveTimezone, formatIsoForDisplay, reencodeIsoForTimezone, formatOffset, pad2, getTimezoneOffsetMinutes
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/defaults.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./types
- **Classes:** None
- **Functions/Components:** defaultConditions, defaultCronField, defaultProfileConfig, newId, defaultCronFields, newConditionGroup, defaultTargets, newConditionLeaf, defaultSchedule, defaultExecutionControl
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/describe.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./types, ./datetimeLocal
- **Classes:** None
- **Functions/Components:** describeLeaf, isGroup, describeSchedule, describeConditions, describeExecution, humanWeekdays, isAny, weekdayIndex, tokens, pad2, formatValue, body, describeCronSchedule, applyModifiers
- **Interfaces/Types:** DescribeScheduleOptions, Translator, as

### `frontend/src/lib/scheduler/discordTemplates.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** applyDiscordTemplate, tryFill, list, findDiscordTemplate
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/index.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/migrate.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./cron, ./types, ./defaults
- **Classes:** None
- **Functions/Components:** serializeProfileConfig, migrateLeafShape, sanitizeConditionTree, migrateTriggerConfig, mergeWithDefaults, isObsoleteCondition
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/taskDefinitions.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** findTaskDefinition, newSchedulerTask, resolveTaskType, categoryOfTask, visibleFieldsForParams, prunedParamsForDefs, serializeTaskArray, normalizeHeaders, params, prunedParams, newTaskUid, isDisabledWhenSatisfied, migrateTaskArray, applyTaskTypeChange, splitBasicAdvanced, normalizeEmbedFields, isShowWhenSatisfied, findCategoryDef, tasksByCategory, visibleFields, normalizeWeekdays, migrateSingleTask
- **Interfaces/Types:** 名のエイリアス, 名

### `frontend/src/lib/scheduler/taskTypes.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** SchedulerTaskItem, TaskDefinition, DiscordCredentialSetSafe, SchedulerProfileLite, TaskFieldType, DiscordTemplateDef, EmbedFieldPair, HeaderPair, TaskContext, TaskFieldDef, TaskCommonMetaDefaults, ShowWhen, TaskCategoryDef, TaskDanger

### `frontend/src/lib/scheduler/types.ts`
**Summary:** Frontend utilities and API clients
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** SchedulerDefinitions, ConditionGroup, CronFieldSpec, CronFieldMode, TargetSelector, ConditionValueType, ExecutionControl, CronPreviewResult, ConditionKindDef, ScheduleKind, ConditionLeaf, ConditionNode, ScheduleSpec, CategoryDef, ScheduleKindDef, NormalizedProfileConfig, CronPresetDef, OperatorDef, CronFieldsState

### `frontend/src/types/index.ts`
**Summary:** TypeScript type definitions
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** RoleBrief, DataQuality, UserPermissionGrant, CompareNormalize, UptimeSummary, TokenResponse, GroupMemberBrief, BackupStorageType, Backup, SavedView, MetricBucketMetric, User, ServerScope, BrowseResult, MetricServerState, RestoreSource, HeatmapField, AuditLog, MetricTpsStatus, LaunchPreview, BackupCompressionPreset, OrganizationSummary, RestoreSourceUnavailableReason, BackupProfile, DownloadPreview, BackupStorageTarget, GroupRoleBrief, ServerStatus, MetricCollectionStatus, GroupPermissionGrant, MinecraftServer, JavaRuntime, ScheduledTask, EffectivePermission, BaselineWindow, FileItem, MetricAggregate, ServerStatusInfo, RestoreSourceKind, DailyUUTrendItem, Metric, SystemInfo, DelegationSummary, CompareSeries, Role, Group, DelegationRule, ServerTag, Heatmap, BaselineCompare, ServerSummaryItem, MetricsCapabilities, BackupDestinationAuthState, ForecastPrediction, ServerCategory, Permission, PlayerDetailSettings, MetricsResponse, MetricBucket, Forecast, MetricsCompareResponse, OrgSummaryItem, MetricsSummaryResponse, RemoteEntry, HeatmapCell, ConnectionTestResult, ServerType, BackupTaskItem, MetricCapability, PlayerAnalysis

### `scripts/check_app_info_sync.py`
**Summary:** Project configuration, documentation, or scripts
- **Docstring:** check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター
- **Dependencies (Imports):** __future__.annotations, json, sys, tomllib, pathlib.Path, typing.Any
- **Classes:** None
- **Functions:** main

### `scripts/check_design.py`
**Summary:** Project configuration, documentation, or scripts
- **Docstring:** check_design.py — Sector-Tail デザイン一貫性リンター
- **Dependencies (Imports):** __future__.annotations, re, sys, pathlib.Path
- **Classes:** None
- **Functions:** is_allowed_line, is_allowed_file, main

### `scripts/generate_code_tree.py`
**Summary:** Project configuration, documentation, or scripts
- **Dependencies (Imports):** os, ast, re
- **Classes:** None
- **Functions:** get_tree, parse_python_file, parse_ts_js_file, summarize_path, main
