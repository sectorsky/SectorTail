# SectorTail Code Tree and Specifications

## 1. Directory Tree

```text
./  # Config/Docs
    AGENTS.md  # Config/Docs
    CONTRIBUTING.md  # Config/Docs
    DESIGN.md  # Config/Docs
    LICENSE  # Config/Docs
    README.md  # Config/Docs
    fix_cloud.py  # Config/Docs
    fix_next_config.py  # Config/Docs
    prompt.md  # Config/Docs
    pyproject.toml  # Config/Docs
    setup-termux.sh  # Config/Docs
    setup-ubuntu.sh  # Config/Docs
    setup-windows.ps1  # Config/Docs
    start-termux-dev.sh  # Config/Docs
    start-termux-prod.sh  # Config/Docs
    start-termux.sh  # Config/Docs
    start-ubuntu-dev-concurrently.sh  # Config/Docs
    start-ubuntu-dev.sh  # Config/Docs
    start-ubuntu-prod.sh  # Config/Docs
    start-windows-dev.bat  # Config/Docs
    start-windows-prod.bat  # Config/Docs
    backend/  # Backend
        database.py  # Backend
        main.py  # Backend
        models.py  # DB Models
        requirements-dev.txt  # Backend
        requirements-termux.txt  # Backend
        requirements.txt  # Backend
        schemas.py  # Backend
        core/  # Core Utils
            __init__.py  # Core Utils
            config.py  # Core Utils
            crypto.py  # Core Utils
            dependencies.py  # Core Utils
            i18n_helper.py  # Core Utils
            ids.py  # Core Utils
            logging.py  # Core Utils
            platform_utils.py  # Core Utils
            rate_limiter.py  # Core Utils
            security.py  # Core Utils
        routers/  # API Routes
            __init__.py  # API Routes
            admin_logs.py  # API Routes
            alerts.py  # API Routes
            audit.py  # API Routes
            auth.py  # API Routes
            backup.py  # API Routes
            console.py  # API Routes
            delegation.py  # API Routes
            discord_bot.py  # API Routes
            discord_credentials.py  # API Routes
            files.py  # API Routes
            groups.py  # API Routes
            i18n.py  # API Routes
            import_local.py  # API Routes
            import_sessions.py  # API Routes
            java.py  # API Routes
            licenses.py  # API Routes
            metrics.py  # API Routes
            metrics_admin.py  # API Routes
            metrics_export.py  # API Routes
            metrics_views.py  # API Routes
            mods.py  # API Routes
            notifications.py  # API Routes
            players.py  # API Routes
            reports.py  # API Routes
            roles.py  # API Routes
            scheduler.py  # API Routes
            security.py  # API Routes
            server_mods.py  # API Routes
            server_mods_search.py  # API Routes
            server_mods_updates.py  # API Routes
            server_scope.py  # API Routes
            server_tags.py  # API Routes
            servers.py  # API Routes
            settings.py  # API Routes
            system.py  # API Routes
            tasks.py  # API Routes
            transfer.py  # API Routes
            users.py  # API Routes
            users_me.py  # API Routes
        services/  # Business Logic
            __init__.py  # Business Logic
            alert_engine.py  # Business Logic
            alert_events.py  # Business Logic
            alert_notify.py  # Business Logic
            alert_service.py  # Business Logic
            app_settings_helper.py  # Business Logic
            audit_service.py  # Business Logic
            backup_archiver.py  # Business Logic
            backup_destinations.py  # Business Logic
            backup_existence.py  # Business Logic
            backup_history.py  # Business Logic
            backup_restore.py  # Business Logic
            backup_runtime.py  # Business Logic
            backup_service.py  # Business Logic
            backup_staging.py  # Business Logic
            backup_state.py  # Business Logic
            delegation_service.py  # Business Logic
            discord_credentials.py  # Business Logic
            discord_service.py  # Business Logic
            download_ticket_service.py  # Business Logic
            export_limiter.py  # Business Logic
            file_service.py  # Business Logic
            grant_expiry_service.py  # Business Logic
            i18n_helper.py  # Business Logic
            import_phase4_worker.py  # Business Logic
            import_session_service.py  # Business Logic
            import_upload_service.py  # Business Logic
            java_manager.py  # Business Logic
            launch_command.py  # Business Logic
            metrics_aggregation.py  # Business Logic
            metrics_analysis.py  # Business Logic
            metrics_anomaly.py  # Business Logic
            metrics_baseline.py  # Business Logic
            metrics_downsample.py  # Business Logic
            metrics_export.py  # Business Logic
            metrics_forecast.py  # Business Logic
            metrics_heatmap.py  # Business Logic
            metrics_pdf_renderer.py  # Business Logic
            metrics_permissions.py  # Business Logic
            metrics_player_analysis.py  # Business Logic
            metrics_probe.py  # Business Logic
            metrics_report.py  # Business Logic
            metrics_retention.py  # Business Logic
            metrics_retention_policy.py  # Business Logic
            metrics_service.py  # Business Logic
            mfa_service.py  # Business Logic
            minecraft.py  # Business Logic
            minecraft_control.py  # Business Logic
            minecraft_save_control.py  # Business Logic
            modpack_worker.py  # Business Logic
            neoforge_version.py  # Business Logic
            notification_service.py  # Business Logic
            oauth_client_store.py  # Business Logic
            path_safety.py  # Business Logic
            permission_service.py  # Business Logic
            player_files_service.py  # Business Logic
            player_presence.py  # Business Logic
            privacy_service.py  # Business Logic
            scheduler_service.py  # Business Logic
            security_notification_service.py  # Business Logic
            server_download.py  # Business Logic
            server_import_service.py  # Business Logic
            server_notification_service.py  # Business Logic
            server_properties.py  # Business Logic
            session_registry.py  # Business Logic
            session_service.py  # Business Logic
            sevenzip.py  # Business Logic
            sftp_service.py  # Business Logic
            storage_adapters.py  # Business Logic
            storage_service.py  # Business Logic
            task_manager.py  # Business Logic
            transfer_service.py  # Business Logic
            user_service.py  # Business Logic
            webhook_guard.py  # Business Logic
            import_engine/  # Business Logic
                __init__.py  # Business Logic
                archives.py  # Business Logic
                flatten.py  # Business Logic
                minecraft_detect.py  # Business Logic
                os_fixups.py  # Business Logic
                safety.py  # Business Logic
            scheduler_engine/  # Business Logic
                __init__.py  # Business Logic
                comparison.py  # Business Logic
                condition_eval.py  # Business Logic
                cron_utils.py  # Business Logic
                definitions.py  # Business Logic
                describe.py  # Business Logic
                discord_templates.py  # Business Logic
                legacy_resource_monitor.py  # Business Logic
                log_event_bridge.py  # Business Logic
                models.py  # Business Logic
                normalize.py  # Business Logic
                runtime_resolver.py  # Business Logic
                server_status_bridge.py  # Business Logic
                state_tracker.py  # Business Logic
                task_definitions.py  # Business Logic
                task_executor.py  # Business Logic
                task_handler_discord.py  # Business Logic
                task_handler_io.py  # Business Logic
                task_handler_schedule.py  # Business Logic
                task_handler_wait.py  # Business Logic
                task_handlers.py  # Business Logic
                task_normalize.py  # Business Logic
                timezone_resolver.py  # Business Logic
                tz_utils.py  # Business Logic
            storage/  # Business Logic
                __init__.py  # Business Logic
                base.py  # Business Logic
                cloud.py  # Business Logic
                local.py  # Business Logic
                remote.py  # Business Logic
        tests/  # Backend
            conftest.py  # Backend
            test_alerts_phase2.py  # Backend
            test_app_info.py  # Backend
            test_final_hardening.py  # Backend
            test_import_commit_gc.py  # Backend
            test_import_foundation.py  # Backend
            test_import_legacy_removed.py  # Backend
            test_import_local.py  # Backend
            test_import_phase4.py  # Backend
            test_import_sessions_api.py  # Backend
            test_import_upload.py  # Backend
            test_licenses_api.py  # Backend
            test_logging.py  # Backend
            test_metrics_anomaly.py  # Backend
            test_metrics_dashboard.py  # Backend
            test_metrics_foundation.py  # Backend
            test_metrics_phase3.py  # Backend
            test_metrics_phase5.py  # Backend
            test_metrics_phase7.py  # Backend
            test_no_redirect_slashes.py  # Backend
            test_player_privacy_and_org_summary.py  # Backend
            test_server_control_types.py  # Backend
            test_server_download.py  # Backend
            test_server_import_api.py  # Backend
            test_server_java_version.py  # Backend
            test_server_mods.py  # Backend
            test_server_mods_modpack.py  # Backend
            test_server_mods_search.py  # Backend
            test_server_mods_updates.py  # Backend
            test_server_tags_routing.py  # Backend
    data/  # Config/Docs
        app-info.json  # Config/Docs
        config/  # Config/Docs
            executable_allowlist.default.json  # Config/Docs
        lang/  # Config/Docs
            en_US.json  # Config/Docs
            ja_JP.json  # Config/Docs
        license/  # Config/Docs
            node-licenses.json  # Config/Docs
            python-licenses.json  # Config/Docs
            validation-report.json  # Config/Docs
    deploy/  # Config/Docs
        sector-tail-backend.service  # Config/Docs
        sector-tail-frontend.service  # Config/Docs
    docs/  # Config/Docs
        CODE_TREE_en.md  # Config/Docs
        CODE_TREE_ja.md  # Config/Docs
        design-tokens.json  # Config/Docs
        licensing.en.md  # Config/Docs
        licensing.md  # Config/Docs
        logging.md  # Config/Docs
    frontend/  # Frontend
        eslint.config.mjs  # Frontend
        next-env.d.ts  # Frontend
        next.config.js  # Frontend
        package-lock.json  # Frontend
        package.json  # Frontend
        postcss.config.js  # Frontend
        tsconfig.json  # Frontend
        public/  # Frontend
            manifest.json  # Frontend
            images/  # Frontend
                README.md  # Frontend
        scripts/  # Frontend
            generate-licenses.js  # Frontend
            license-i18n.js  # Frontend
            run-next.js  # Frontend
            sync-app-info.js  # Frontend
            validate-licenses.js  # Frontend
        src/  # Frontend
            app/  # Pages/Layouts
                globals.css  # Pages/Layouts
                layout.tsx  # Pages/Layouts
                page.tsx  # Pages/Layouts
                sw.ts  # Pages/Layouts
                admin/  # Pages/Layouts
                    audit/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    delegation/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    groups/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    java/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    roles/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    scheduler/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    security/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    settings/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                    users/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                alerts/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                    incidents/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                        [id]/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                analytics/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                dashboard/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                files/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                mods/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                notifications/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                oauth/  # Pages/Layouts
                    callback/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                servers/  # Pages/Layouts
                    page.tsx  # Pages/Layouts
                    [id]/  # Pages/Layouts
                        page.tsx  # Pages/Layouts
                        backup/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        console/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        edit/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        files/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        mods/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        players/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        scheduler/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
                        settings/  # Pages/Layouts
                            page.tsx  # Pages/Layouts
            components/  # UI Components
                BackButton.tsx  # UI Components
                ClientErrorLogger.tsx  # UI Components
                DynamicManifest.tsx  # UI Components
                I18nLoadingSplash.tsx  # UI Components
                LanguageSelector.tsx  # UI Components
                LoadingSpinner.tsx  # UI Components
                NotificationCenter.tsx  # UI Components
                PermissionGate.tsx  # UI Components
                PwaHeaderColor.tsx  # UI Components
                ReauthModal.tsx  # UI Components
                SwCleanup.tsx  # UI Components
                TaskOverlay.tsx  # UI Components
                ThemeToggle.tsx  # UI Components
                TimezonePicker.tsx  # UI Components
                Tooltip.tsx  # UI Components
                about/  # UI Components
                    AboutAppModal.tsx  # UI Components
                alerts/  # UI Components
                    AlertRuleModal.tsx  # UI Components
                auth/  # UI Components
                    MfaStepForm.tsx  # UI Components
                backup/  # UI Components
                    BackupHistoryList.tsx  # UI Components
                    BackupPathTree.tsx  # UI Components
                    BackupProfileModal.tsx  # UI Components
                    BackupRunProfileModal.tsx  # UI Components
                    BackupStorageTargetsEditor.tsx  # UI Components
                    BackupTaskEditor.tsx  # UI Components
                    RestoreModal.tsx  # UI Components
                    destination/  # UI Components
                        AuthStateBadge.tsx  # UI Components
                        DestinationBrowserModal.tsx  # UI Components
                        DestinationForms.tsx  # UI Components
                console/  # UI Components
                    ConsoleFilter.tsx  # UI Components
                    ConsoleInput.tsx  # UI Components
                    ConsoleViewer.tsx  # UI Components
                discord/  # UI Components
                    DiscordCredentialEditor.tsx  # UI Components
                    DiscordCredentialInheritModal.tsx  # UI Components
                    DiscordCredentialsPanel.tsx  # UI Components
                editor/  # UI Components
                    BackupConfirmModal.tsx  # UI Components
                    EditorContainer.tsx  # UI Components
                    EditorSidebar.tsx  # UI Components
                    EditorStatusBar.tsx  # UI Components
                    EditorTabs.tsx  # UI Components
                    EditorToolbar.tsx  # UI Components
                    EncodingConfirmModal.tsx  # UI Components
                    MonacoDiffWrapper.tsx  # UI Components
                    MonacoEditorWrapper.tsx  # UI Components
                    UnsavedConfirmModal.tsx  # UI Components
                files/  # UI Components
                    FileActionBar.tsx  # UI Components
                    FileBreadcrumbs.tsx  # UI Components
                    FileContextMenu.tsx  # UI Components
                    FileEditorModal.tsx  # UI Components
                    FileList.tsx  # UI Components
                    FileManager.tsx  # UI Components
                    FileRow.tsx  # UI Components
                    FileToolbar.tsx  # UI Components
                    RenameModal.tsx  # UI Components
                    TransferModal.tsx  # UI Components
                icons/  # UI Components
                    JavaCupIcon.tsx  # UI Components
                import/  # UI Components
                    ImportModal.tsx  # UI Components
                    LocalServerDirectoryPicker.tsx  # UI Components
                    useImportSession.ts  # UI Components
                layout/  # UI Components
                    AppLayout.tsx  # UI Components
                    Header.tsx  # UI Components
                    Sidebar.tsx  # UI Components
                metrics/  # UI Components
                    AdvancedChart.tsx  # UI Components
                    AutoRefreshControl.tsx  # UI Components
                    BaselinePanel.tsx  # UI Components
                    ChangeEventForm.tsx  # UI Components
                    ComparePanel.tsx  # UI Components
                    CustomRangeForm.tsx  # UI Components
                    ExportPanel.tsx  # UI Components
                    ForecastCard.tsx  # UI Components
                    JvmWorldPanel.tsx  # UI Components
                    KpiCards.tsx  # UI Components
                    MetricsChart.tsx  # UI Components
                    MetricsHeatmap.tsx  # UI Components
                    MetricsSummaryTable.tsx  # UI Components
                    MissingDataDetailModal.tsx  # UI Components
                    PlayerAnalyticsCard.tsx  # UI Components
                    PlayerUniqueRepeatPanel.tsx  # UI Components
                    PrivacyConsentModal.tsx  # UI Components
                    ReportButton.tsx  # UI Components
                    SavedViewsBar.tsx  # UI Components
                roles/  # UI Components
                    RoleEditModal.tsx  # UI Components
                scheduler/  # UI Components
                    ExecutionControlEditor.tsx  # UI Components
                    NumberDraftInput.tsx  # UI Components
                    SchedulerPreviewPanel.tsx  # UI Components
                    SchedulerProfileModal.tsx  # UI Components
                    SchedulerScheduleTab.tsx  # UI Components
                    SchedulerTaskList.tsx  # UI Components
                    TargetsEditor.tsx  # UI Components
                    useNumberDraft.ts  # UI Components
                    useSchedulerProfileForm.ts  # UI Components
                    conditions/  # UI Components
                        ConditionGroupEditor.tsx  # UI Components
                        ConditionModifierPanel.tsx  # UI Components
                        ConditionRow.tsx  # UI Components
                        ConditionValueInput.tsx  # UI Components
                    cron/  # UI Components
                        CronAdvancedMode.tsx  # UI Components
                        CronBuilder.tsx  # UI Components
                        CronDirectInput.tsx  # UI Components
                        CronEasyMode.tsx  # UI Components
                        CronFieldEditor.tsx  # UI Components
                    execution/  # UI Components
                        ExclusiveGroupPicker.tsx  # UI Components
                        TagSelector.tsx  # UI Components
                        useExecutionCandidates.ts  # UI Components
                    tasks/  # UI Components
                        TaskCommonMetaEditor.tsx  # UI Components
                        TaskDynamicForm.tsx  # UI Components
                        TaskFieldInputs.tsx  # UI Components
                        TaskItemEditor.tsx  # UI Components
                security/  # UI Components
                    AdminSessionsCard.tsx  # UI Components
                    MfaSetupCard.tsx  # UI Components
                    QrCode.tsx  # UI Components
                server/  # UI Components
                    CreateServerModBedrockFields.tsx  # UI Components
                    CreateServerModal.tsx  # UI Components
                    CreateServerVersionFields.tsx  # UI Components
                    DownloadUrlPreview.tsx  # UI Components
                    McVersionSelector.tsx  # UI Components
                    ModSearchModal.tsx  # UI Components
                    MotdEditorModal.tsx  # UI Components
                    MotdField.tsx  # UI Components
                    MotdPreview.tsx  # UI Components
                    ServerBackupQuickPanel.tsx  # UI Components
                    ServerCard.tsx  # UI Components
                    ServerCategoryAppSelector.tsx  # UI Components
                    ServerIcon.tsx  # UI Components
                    ServerMetricsPanel.tsx  # UI Components
                    ServerQuickLinks.tsx  # UI Components
                    ServerTagManager.tsx  # UI Components
                    useCreateServerVersions.ts  # UI Components
                    useServerTags.ts  # UI Components
                    useVersionBuildPair.ts  # UI Components
                server-scope/  # UI Components
                    ServerScopeEditor.tsx  # UI Components
                users/  # UI Components
                    CreateUserModal.tsx  # UI Components
                    PasswordChangeModal.tsx  # UI Components
                    UserEditModal.tsx  # UI Components
                    UserMfaPanel.tsx  # UI Components
                    UserPermissionPanel.tsx  # UI Components
                    UserRoleSelector.tsx  # UI Components
                    UserSettingsModal.tsx  # UI Components
                    UserTable.tsx  # UI Components
            contexts/  # State Mgmt
                AuthContext.tsx  # State Mgmt
                I18nContext.tsx  # State Mgmt
                SettingsContext.tsx  # State Mgmt
                i18nFallbacks.ts  # State Mgmt
            hooks/  # React Hooks
                useAutoSave.ts  # React Hooks
                useBackupHistory.ts  # React Hooks
                useEditorState.ts  # React Hooks
                useFileManager.ts  # React Hooks
                useFileOperations.ts  # React Hooks
                useFileSelection.ts  # React Hooks
                useFileTree.ts  # React Hooks
                useMonacoTheme.ts  # React Hooks
                useServerPageTitle.ts  # React Hooks
                useVisualViewport.ts  # React Hooks
            lib/  # Utilities
                api.ts  # Utilities
                appInfo.generated.json  # Utilities
                appInfo.ts  # Utilities
                archiveUtils.ts  # Utilities
                authState.ts  # Utilities
                chartColors.ts  # Utilities
                createServerPayload.ts  # Utilities
                datetimeTz.ts  # Utilities
                designTokens.ts  # Utilities
                editorUtils.ts  # Utilities
                importUpload.ts  # Utilities
                logClassifier.ts  # Utilities
                logger.ts  # Utilities
                metricsAnomaly.ts  # Utilities
                metricsFormat.ts  # Utilities
                motd.ts  # Utilities
                notificationStore.ts  # Utilities
                permissions.ts  # Utilities
                reauth.ts  # Utilities
                schedulerUi.ts  # Utilities
                serverIcon.ts  # Utilities
                serverTypes.ts  # Utilities
                utils.ts  # Utilities
                scheduler/  # Utilities
                    cron.ts  # Utilities
                    datetimeLocal.ts  # Utilities
                    defaults.ts  # Utilities
                    describe.ts  # Utilities
                    discordTemplates.ts  # Utilities
                    index.ts  # Utilities
                    migrate.ts  # Utilities
                    taskDefinitions.ts  # Utilities
                    taskTypes.ts  # Utilities
                    types.ts  # Utilities
            types/  # Type Defs
                index.ts  # Type Defs
    scripts/  # Config/Docs
        check_app_info_sync.py  # Config/Docs
        check_design.py  # Config/Docs
        generate_code_tree.py  # Config/Docs
```

## 2. File Details

### `AGENTS.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `CONTRIBUTING.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `DESIGN.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `LICENSE`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `README.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `fix_cloud.py`
**Details:** This file is a module related to Config/Docs.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `fix_next_config.py`
**Details:** This file is a module related to Config/Docs. Main external dependencies are re.
- **Dependencies (Imports):** re
- **Classes:** None
- **Functions:** None

### `prompt.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `pyproject.toml`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `setup-termux.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `setup-ubuntu.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `setup-windows.ps1`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-termux-dev.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-termux-prod.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-termux.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-ubuntu-dev-concurrently.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-ubuntu-dev.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-ubuntu-prod.sh`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-windows-dev.bat`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `start-windows-prod.bat`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `backend/database.py`
**Details:** This file is a module related to Backend. It defines main classes such as Base. Key functions/components include init_db, create_default_admin, create_default_roles_and_permissions, get_db, migrate_metrics_retention_days. Main external dependencies are logging, os, core.config.settings など.
- **Dependencies (Imports):** logging, os, core.config.settings, sqlalchemy.event, sqlalchemy.text, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, sqlalchemy.orm.DeclarativeBase, models, core.security.hash_password, models.User, sqlalchemy.select, services.permission_service
- **Classes:** Base
- **Functions:** init_db, create_default_admin, create_default_roles_and_permissions, get_db, migrate_metrics_retention_days

### `backend/main.py`
**Details:** This file is a module related to Backend. Key functions/components include lifespan, health_check, global_exception_handler. Main external dependencies are warnings, asyncio, logging など.
- **Dependencies (Imports):** warnings, asyncio, logging, contextlib.asynccontextmanager, core.config.APP_VERSION, core.config.settings, core.logging.get_logger, core.logging.setup_logging, core.logging.unify_uvicorn_loggers, core.rate_limiter.limiter, database.create_default_admin, database.create_default_roles_and_permissions, database.init_db, database.migrate_metrics_retention_days, fastapi.FastAPI, fastapi.Request, fastapi.middleware.cors.CORSMiddleware, fastapi.responses.JSONResponse, routers.alerts, routers.audit, routers.auth, routers.backup, routers.console, routers.delegation, routers.discord_bot, routers.discord_credentials, routers.files, routers.groups, routers.import_local, routers.import_sessions, routers.java, routers.metrics, routers.metrics_admin, routers.metrics_export, routers.metrics_views, routers.notifications, routers.players, routers.reports, routers.roles, routers.scheduler, routers.security, routers.servers, routers.transfer, routers.users, routers.admin_logs.router, routers.i18n.router, routers.licenses.router, routers.mods.router, routers.server_mods.router, routers.server_mods_search.router, routers.server_mods_updates.router, routers.server_scope.router, routers.server_tags.router, routers.settings.router, routers.system.router, routers.tasks.router, routers.users_me.me_router, services.discord_service.DiscordService, services.metrics_retention.retention_cleanup_loop, services.metrics_service.MetricsCollector, services.scheduler_service.SchedulerService, services.sftp_service.sftp_router, slowapi._rate_limit_exceeded_handler, slowapi.errors.RateLimitExceeded, uvicorn.middleware.proxy_headers.ProxyHeadersMiddleware, database.AsyncSessionLocal, services.permission_service, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.update, services.alert_service.start_alert_engine, services.metrics_downsample.rollup_loop, services.grant_expiry_service.grant_expiry_loop, services.download_ticket_service, services.import_session_service, services.alert_service.stop_alert_engine, uvicorn, services.sftp_service.SFTPService, core.security.verify_password, database.AsyncSessionLocal, models.User, sqlalchemy.select, database.AsyncSessionLocal, models.User, services.mfa_service, sqlalchemy.select
- **Classes:** None
- **Functions:** lifespan, health_check, global_exception_handler

### `backend/models.py`
**Details:** This file is a module related to DB Models. It defines main classes such as User, Role, Permission など. Key functions/components include utcnow. Main external dependencies are uuid, datetime.datetime, datetime.timezone など.
- **Docstring:** SQLAlchemy データモデル定義。
- **Dependencies (Imports):** uuid, datetime.datetime, datetime.timezone, core.ids.new_uuid7, database.Base, sqlalchemy.BigInteger, sqlalchemy.Boolean, sqlalchemy.DateTime, sqlalchemy.Float, sqlalchemy.ForeignKey, sqlalchemy.Index, sqlalchemy.Integer, sqlalchemy.String, sqlalchemy.Text, sqlalchemy.UniqueConstraint, sqlalchemy.orm.Mapped, sqlalchemy.orm.mapped_column, sqlalchemy.orm.relationship
- **Classes:** User, Role, Permission, RolePermission, UserRole, MinecraftServer, ServerTag, DiscordCredentialSet, BackupProfile, Backup, SchedulerProfile, Notification, ScheduledTask, ServerMetric, AuditLog, RoleServerScope, UserPermissionGrant, AppSetting, Usergroup, GroupMember, GroupRole, GroupPermissionGrant, DelegationRule, OAuthClientSecret, UserSession, AlertRule, AlertIncident, AlertIncidentEntry, ServerMetricEvent, MetricRollup, SavedView, PlayerSessionHash, ImportSession, ImportTask
- **Functions:** utcnow

### `backend/requirements-dev.txt`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `backend/requirements-termux.txt`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `backend/requirements.txt`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `backend/schemas.py`
**Details:** This file is a module related to Backend. It defines main classes such as LoginRequest, TokenResponse, UserCreate など. Key functions/components include status. Main external dependencies are datetime.datetime, datetime.timezone, typing.Any など.
- **Docstring:** Pydantic スキーマ定義。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Literal, typing.Optional, pydantic.BaseModel, pydantic.ConfigDict, pydantic.Field, pydantic.computed_field, pydantic.field_serializer, pydantic.model_validator
- **Classes:** LoginRequest, TokenResponse, UserCreate, UserUpdate, RoleBrief, UserOut, PasswordChangeSelf, PasswordChangeAdmin, RoleServerScopeSet, RoleServerScopeOut, RoleCreate, RoleUpdate, RoleOut, PermissionOut, UserRoleAssign, ServerCreate, ServerUpdate, ServerOut, LaunchPreviewRequest, LaunchPreviewOut, DownloadPreviewRequest, DownloadPreviewOut, ServerTypeMetadataOut, ServerTypesCatalogOut, ServerTagCreate, ServerTagUpdate, ServerTagOut, ConsoleCommand, BackupCreate, BackupOut, BackupProfileCreate, BackupProfileOut, SchedulerProfileCreate, SchedulerProfileOut, SchedulerCronPreviewRequest, SchedulerProfilePreviewRequest, SchedulerExternalEvent, NotificationOut, TaskCreate, TaskOut, MetricOut, MetricsResponseOut, MetricAggregateOut, DataQualityOut, UptimeSummaryOut, MetricsSummaryOut, MetricCapability, MetricsCapabilitiesOut, ServerSummaryItemOut, DailyUUTrendItem, PlayerAnalysisOut, PlayerDetailSettingsIn, PlayerDetailSettingsOut, OrgSummaryItemOut, OrgSummaryOut, HeatmapCellOut, HeatmapOut, CompareSeriesOut, MetricsCompareOut, AuditLogOut, FileTransferRequest, TransferConflictCheckRequest, DiscordCredentialSetCreate, DiscordCredentialSetUpdate, DiscordCredentialSetInherit, DiscordCredentialSetOut, UserPermissionGrantSet, GroupCreate, GroupUpdate, GroupMemberBrief, GroupRoleBrief, GroupOut, GroupMembersSet, GroupRolesSet, GroupPermissionGrantSet, DelegationRuleCreate, DelegationRuleUpdate, DelegationRuleOut, UserPermissionGrantOut, MfaVerifyRequest, MfaBootstrapRequest, MfaConfirmRequest, MfaDismissRequest, MfaDisableRequest, MfaStatusOut, MfaSetupDismissedRequest, ReauthRequest, ReauthResponse, SessionOut, AdminSessionOut, MfaPolicySetRequest, MfaUserStateOut, AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertIncidentOut, AlertIncidentsResponse, AlertIncidentUpdateRequest, AlertIncidentEntryOut, AlertIncidentDetailOut, AlertCapabilitiesOut, AlertActionExecuteRequest, MetricEventOut, MetricsEventsResponse, MetricBucketMetricOut, MetricBucketOut, AggregateResponseOut, BaselineWindowOut, BaselineCompareOut, ForecastPredictionOut, ForecastOut, MetricChangeEventCreate, SavedViewCreate, SavedViewUpdate, SavedViewOut, AnomalyBandPointOut, AnomalyEventOut, AnomalyDetectionResponseOut, ImportErrorDetail, ImportSessionCreate, ImportSessionPatch, ImportSessionCommit, ImportLocalCreate, ImportLocalDirectoryItem, ImportLocalDirectoriesOut, ImportSessionOut
- **Functions:** status

### `backend/core/__init__.py`
**Details:** This file is a module related to Core Utils.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/core/config.py`
**Details:** This file is a module related to Core Utils. It defines main classes such as CopyrightConfig, LocalizedText, LicenseSummary など. Key functions/components include parse_cors, parse_database_url, parse_log_level, parse_log_dir, clamp_non_negative_log_ints など. Main external dependencies are json, warnings, pathlib.Path など.
- **Docstring:** Core configuration using pydantic-settings
- **Dependencies (Imports):** json, warnings, pathlib.Path, typing.Any, typing.ClassVar, typing.List, typing.Union, pydantic.BaseModel, pydantic.Field, pydantic.field_validator, pydantic_settings.BaseSettings, pydantic_settings.SettingsConfigDict
- **Classes:** CopyrightConfig, LocalizedText, LicenseSummary, LicenseConfig, AppInfoConfig, Settings
- **Functions:** parse_cors, parse_database_url, parse_log_level, parse_log_dir, clamp_non_negative_log_ints, is_default_secret

### `backend/core/crypto.py`
**Details:** This file is a module related to Core Utils. Key functions/components include encrypt_str, decrypt_str, encrypt_dict, decrypt_dict. Main external dependencies are __future__.annotations, base64, hashlib など.
- **Docstring:** 小さな対称暗号ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, base64, hashlib, json, logging, typing.Any, cryptography.fernet.Fernet, cryptography.fernet.InvalidToken, core.config.settings
- **Classes:** None
- **Functions:** encrypt_str, decrypt_str, encrypt_dict, decrypt_dict

### `backend/core/dependencies.py`
**Details:** This file is a module related to Core Utils. Main external dependencies are typing.Annotated, typing.Any, typing.Optional など.
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.Optional, database.get_db, fastapi.Depends, models.User, sqlalchemy.ext.asyncio.AsyncSession, core.security.get_current_user, core.security.oauth2_scheme, core.security.oauth2_scheme_optional, core.security.require_admin, core.security.require_reauth
- **Classes:** None
- **Functions:** None

### `backend/core/i18n_helper.py`
**Details:** This file is a module related to Core Utils. Main external dependencies are __future__.annotations, urllib.parse.quote.
- **Docstring:** [TSK-BUG-C] i18n パラメタエスケープユーティリティ。
- **Dependencies (Imports):** __future__.annotations, urllib.parse.quote
- **Classes:** None
- **Functions:** None

### `backend/core/ids.py`
**Details:** This file is a module related to Core Utils. Key functions/components include new_uuid7. Main external dependencies are os, time, uuid.
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。
- **Dependencies (Imports):** os, time, uuid
- **Classes:** None
- **Functions:** new_uuid7

### `backend/core/logging.py`
**Details:** This file is a module related to Core Utils. It defines main classes such as SensitiveDataFilter, CategoryFilter, MaskingFormatter など. Key functions/components include resolve_log_level, classify_logger_category, ensure_log_directories, get_category_log_path, get_instance_log_path など. Main external dependencies are __future__.annotations, logging, os など.
- **Docstring:** SectorTail バックエンド共通ロギング設定 (責務別ディレクトリ分割・自動zip圧縮アーカイブ対応)。
- **Dependencies (Imports):** __future__.annotations, logging, os, re, shutil, sys, time, zipfile, datetime.date, datetime.datetime, datetime.timedelta, logging.handlers.RotatingFileHandler, pathlib.Path, typing.Any, typing.Optional, typing.Union, .config, core.config
- **Classes:** SensitiveDataFilter, CategoryFilter, MaskingFormatter, SafeRotatingFileHandler, DailyCategoryFileHandler, SectorTailLogger
- **Functions:** resolve_log_level, classify_logger_category, ensure_log_directories, get_category_log_path, get_instance_log_path, mask_sensitive_text, archive_and_cleanup_logs, get_logger, log_fatal, fatal, unify_uvicorn_loggers, setup_logging, filter, __init__, filter, format, __init__, shouldRollover, doRollover, emit, __init__, emit

### `backend/core/platform_utils.py`
**Details:** This file is a module related to Core Utils. Key functions/components include is_termux, is_windows, is_linux, psutil_disk_root, clamp_cpu_percent など. Main external dependencies are __future__.annotations, os, platform など.
- **Docstring:** プラットフォーム検出ユーティリティ
- **Dependencies (Imports):** __future__.annotations, os, platform, time, psutil, psutil
- **Classes:** None
- **Functions:** is_termux, is_windows, is_linux, psutil_disk_root, clamp_cpu_percent, cpu_percent_safe, process_cpu_percent_safe, termux_cpu_percent, termux_memory_info, termux_disk_usage

### `backend/core/rate_limiter.py`
**Details:** This file is a module related to Core Utils. Main external dependencies are slowapi.Limiter, slowapi.util.get_remote_address.
- **Docstring:** [F-021] slowapi Limiter の共有インスタンス。
- **Dependencies (Imports):** slowapi.Limiter, slowapi.util.get_remote_address
- **Classes:** None
- **Functions:** None

### `backend/core/security.py`
**Details:** This file is a module related to Core Utils. Key functions/components include decode_access_token, hash_password, verify_password, create_access_token, authenticate_token など. Main external dependencies are uuid, datetime.datetime, datetime.timedelta など.
- **Docstring:** Security utilities: JWT, password hashing, RBAC.
- **Dependencies (Imports):** uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Callable, argon2.PasswordHasher, argon2.exceptions.InvalidHashError, argon2.exceptions.VerificationError, argon2.exceptions.VerifyMismatchError, fastapi.Depends, fastapi.Header, fastapi.HTTPException, fastapi.status, fastapi.security.OAuth2PasswordBearer, joserfc.jwt, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, joserfc.jwk.import_key, joserfc.jwt.JWTClaimsRegistry, core.config.settings, models.User, sqlalchemy.select, services.session_service, services.session_registry, database.get_db, services.mfa_service.REAUTH_SCOPE, database.get_db, services.permission_service, database.get_db, services.permission_service
- **Classes:** None
- **Functions:** decode_access_token, hash_password, verify_password, create_access_token, authenticate_token, get_current_user, require_admin, require_permission, require_reauth, require_server_permission

### `backend/routers/__init__.py`
**Details:** This file is a module related to API Routes.
- **Docstring:** ルーターパッケージ。
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/routers/admin_logs.py`
**Details:** This file is a module related to API Routes. Key functions/components include resolve_safe_log_path, list_admin_logs, download_admin_logs. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** Admin log download router — トラブルシューティング用の管理者限定ログ取得 API。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, re, shutil, tempfile, zipfile, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Iterator, typing.Literal, typing.Optional, core.config, core.dependencies.AdminUser, core.logging.get_category_log_path, core.logging.get_logger, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.status, fastapi.responses.StreamingResponse
- **Classes:** None
- **Functions:** resolve_safe_log_path, list_admin_logs, download_admin_logs

### `backend/routers/alerts.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_alert_capabilities, list_rules, create_rule, update_rule, delete_rule など. Main external dependencies are __future__.annotations, json, datetime.datetime など.
- **Docstring:** [第4回追加: 監査 Phase2] アラートルール / インシデント / 通知能力 API。
- **Dependencies (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.AlertIncident, models.AlertIncidentEntry, models.AlertRule, models.AuditLog, models.MinecraftServer, models.User, schemas.AlertActionExecuteRequest, schemas.AlertCapabilitiesOut, schemas.AlertIncidentDetailOut, schemas.AlertIncidentEntryOut, schemas.AlertIncidentOut, schemas.AlertIncidentsResponse, schemas.AlertIncidentUpdateRequest, schemas.AlertRuleCreate, schemas.AlertRuleOut, schemas.AlertRuleUpdate, services.alert_engine, services.alert_notify, services.alert_service, services.audit_service, services.permission_service, services.audit_service.AuditAction, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** get_alert_capabilities, list_rules, create_rule, update_rule, delete_rule, toggle_rule, list_incidents, get_incident, update_incident, execute_incident_action

### `backend/routers/audit.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_audit_actions, list_audit_logs. Main external dependencies are typing.Annotated, typing.Optional, core.dependencies.DbSession など.
- **Docstring:** Audit log router
- **Dependencies (Imports):** typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, models.AuditLog, models.User, sqlalchemy.or_, sqlalchemy.select
- **Classes:** None
- **Functions:** list_audit_actions, list_audit_logs

### `backend/routers/auth.py`
**Details:** This file is a module related to API Routes. Key functions/components include login, mfa_bootstrap, mfa_skip, mfa_dismiss, mfa_verify など. Main external dependencies are datetime.datetime, datetime.timezone, core.dependencies.CurrentUser など.
- **Docstring:** Auth router
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, core.dependencies.CurrentUser, core.dependencies.DbSession, core.rate_limiter.limiter, core.security.create_access_token, core.security.decode_access_token, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, fastapi.status, fastapi.security.OAuth2PasswordRequestForm, models.User, schemas.MfaBootstrapRequest, schemas.MfaDismissRequest, schemas.MfaVerifyRequest, schemas.RoleBrief, schemas.TokenResponse, services.audit_service, services.mfa_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** login, mfa_bootstrap, mfa_skip, mfa_dismiss, mfa_verify, me, logout

### `backend/routers/backup.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_profiles, create_profile, update_profile, delete_profile, list_backups など. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** バックアップ API ルーター。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, shutil, tempfile, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Body, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.UploadFile, fastapi.responses.FileResponse, models.Backup, models.BackupProfile, models.MinecraftServer, models.Notification, models.User, schemas.BackupProfileCreate, services.backup_service, services.backup_archiver.calculate_hashes, services.backup_destinations.DESTINATION_TYPES, services.backup_destinations.SUPPORTED_TYPE_SET, services.backup_destinations.build_oauth_start, services.backup_destinations.exchange_oauth_callback, services.backup_destinations.find_target, services.backup_destinations.parse_targets_raw, services.backup_destinations.refresh_oauth, services.backup_destinations.reorder_targets, services.backup_state.is_job_running, services.backup_state.register_cancel_event, services.backup_state.request_cancel, services.notification_service.NotificationService, services.storage_service.StorageService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, services.alert_events, database.AsyncSessionLocal, models.BackupProfile, models.MinecraftServer, os, services.alert_events, database.AsyncSessionLocal, time
- **Classes:** None
- **Functions:** list_profiles, create_profile, update_profile, delete_profile, list_backups, check_backup_source, run_profile_backup, cancel_backup_job, get_server_status, preview_backup, restore_backup, delete_backup_endpoint, upload_backup, download_backup, list_destination_types, adhoc_test_connection, adhoc_browse, oauth_start, oauth_callback, oauth_refresh, list_destinations, reorder_destinations, test_destination, browse_destination, select_destination_root, upload_to_destination

### `backend/routers/console.py`
**Details:** This file is a module related to API Routes. Key functions/components include console_ws, send_command, get_logs, clear_logs, send_logs. Main external dependencies are asyncio, json, logging など.
- **Docstring:** Console router — WebSocket コンソール / コマンド送信 / ログ取得。
- **Dependencies (Imports):** asyncio, json, logging, typing.Annotated, core.security.decode_access_token, core.security.require_server_permission, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.WebSocket, fastapi.WebSocketDisconnect, joserfc.errors.ClaimError, joserfc.errors.DecodeError, joserfc.errors.InvalidPayloadError, models.User, schemas.ConsoleCommand, services.permission_service, services.minecraft.MinecraftManager, sqlalchemy.select, collections.deque, pathlib.Path, models.MinecraftServer
- **Classes:** None
- **Functions:** console_ws, send_command, get_logs, clear_logs, send_logs

### `backend/routers/delegation.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_rules, create_rule, update_rule, delete_rule, get_my_delegation. Main external dependencies are json, typing.Annotated, typing.Any など.
- **Docstring:** Delegation router — 中間管理者への限定委任ルール管理。
- **Dependencies (Imports):** json, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.DelegationRule, models.User, schemas.DelegationRuleCreate, schemas.DelegationRuleOut, schemas.DelegationRuleUpdate, services.audit_service, services.session_registry, services.delegation_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.MinecraftServer, models.Permission, models.Role
- **Classes:** None
- **Functions:** list_rules, create_rule, update_rule, delete_rule, get_my_delegation

### `backend/routers/discord_bot.py`
**Details:** This file is a module related to API Routes. Key functions/components include start_discord_bot, stop_discord_bot, send_notification, test_webhook, discord_status. Main external dependencies are typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission など.
- **Docstring:** Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化
- **Dependencies (Imports):** typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.AppSetting, models.MinecraftServer, models.User, services.i18n_helper, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** start_discord_bot, stop_discord_bot, send_notification, test_webhook, discord_status

### `backend/routers/discord_credentials.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_global_credentials, create_global_credential, update_global_credential, delete_global_credential, inherit_global_credential など. Main external dependencies are __future__.annotations, logging, typing.Annotated など.
- **Docstring:** Discord 資格情報セット API (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Annotated, typing.Any, typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, models.DiscordCredentialSet, schemas.DiscordCredentialSetCreate, schemas.DiscordCredentialSetInherit, schemas.DiscordCredentialSetUpdate, services.discord_credentials, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_global_credentials, create_global_credential, update_global_credential, delete_global_credential, inherit_global_credential, list_server_credentials, create_server_credential, update_server_credential, delete_server_credential, inherit_server_credential, list_for_task

### `backend/routers/files.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_files, read_file, write_file, delete_file, move_file など. Main external dependencies are os, typing.Annotated, typing.Optional など.
- **Docstring:** Files router - Web file manager
- **Dependencies (Imports):** os, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OptionalOauthToken, core.rate_limiter.limiter, core.security.authenticate_token, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.File, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.MinecraftServer, services.download_ticket_service, services.file_service, services.permission_service, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, fastapi.HTTPException
- **Classes:** None
- **Functions:** list_files, read_file, write_file, delete_file, move_file, copy_file, make_dir, upload_file, create_download_ticket, download_file, rename_file, compress_files, extract_file, batch_delete, batch_move, batch_copy, batch_download

### `backend/routers/groups.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_groups, get_group, create_group, update_group, delete_group など. Main external dependencies are typing.Annotated, typing.Any, typing.List など.
- **Docstring:** Groups router — グループ管理 CRUD + メンバー / ロール / 個別権限。
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.MinecraftServer, models.Permission, models.Role, models.RolePermission, models.User, models.Usergroup, schemas.GroupCreate, schemas.GroupMembersSet, schemas.GroupOut, schemas.GroupPermissionGrantSet, schemas.GroupRolesSet, schemas.GroupUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload
- **Classes:** None
- **Functions:** list_groups, get_group, create_group, update_group, delete_group, set_group_members, set_group_roles, list_group_permission_grants, upsert_group_permission_grant, delete_group_permission_grant, upsert_group_grant

### `backend/routers/i18n.py`
**Details:** This file is a module related to API Routes. Key functions/components include canonicalize_code, list_languages, get_language, download_language, upload_language など. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** 言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, re, tempfile, pathlib.Path, typing.Any, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.UploadFile, fastapi.responses.FileResponse, fastapi.responses.JSONResponse, services.i18n_helper
- **Classes:** None
- **Functions:** canonicalize_code, list_languages, get_language, download_language, upload_language, delete_language

### `backend/routers/import_local.py`
**Details:** This file is a module related to API Routes. Key functions/components include import_local, list_local_directories. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** [今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, pathlib.Path, typing.Annotated, typing.Optional, core.config.settings, core.dependencies.DbSession, core.ids.new_uuid7, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.ImportSession, models.MinecraftServer, models.User, schemas.ImportLocalDirectoriesOut, services.import_session_service, services.import_engine.minecraft_detect.ALLOWED_SERVER_TYPES, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** import_local, list_local_directories

### `backend/routers/import_sessions.py`
**Details:** This file is a module related to API Routes. Key functions/components include create_import_session, patch_import_session, get_import_session, list_import_sessions, delete_import_session など. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Optional, core.config.settings, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.Request, models.ImportSession, models.ImportTask, models.User, schemas.ImportSessionCommit, schemas.ImportSessionCreate, schemas.ImportSessionOut, schemas.ImportSessionPatch, services.import_session_service, services.import_upload_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** create_import_session, patch_import_session, get_import_session, list_import_sessions, delete_import_session, upload_import_chunk, commit_import_session

### `backend/routers/java.py`
**Details:** This file is a module related to API Routes. Key functions/components include installed_javas, download_java_version, remove_java_version, required_java. Main external dependencies are core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession など.
- **Docstring:** Java management router
- **Dependencies (Imports):** core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, services.java_manager.delete_java, services.java_manager.download_java, services.java_manager.get_java_major_from_identifier, services.java_manager.get_java_usage_counts, services.java_manager.get_required_java, services.java_manager.list_installed_javas, os, core.config.settings
- **Classes:** None
- **Functions:** installed_javas, download_java_version, remove_java_version, required_java

### `backend/routers/licenses.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_summary, get_meta, get_node_detail, get_python_detail. Main external dependencies are __future__.annotations, hashlib, json など.
- **Docstring:** サードパーティライセンス配信 API (公開・読み取り専用)。
- **Dependencies (Imports):** __future__.annotations, hashlib, json, logging, pathlib.Path, typing.Annotated, typing.Any, core.config.APP_INFO, fastapi.APIRouter, fastapi.HTTPException, fastapi.Query, fastapi.Response
- **Classes:** None
- **Functions:** get_summary, get_meta, get_node_detail, get_python_detail

### `backend/routers/metrics.py`
**Details:** This file is a module related to API Routes. Key functions/components include validate_metrics_query, validate_summary_query, validate_custom_range, get_all_server_summaries, get_organization_summary など. Main external dependencies are datetime.datetime, datetime.timedelta, datetime.timezone など.
- **Docstring:** Metrics router
- **Dependencies (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, typing.Annotated, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.ServerMetric, models.User, schemas.AnomalyBandPointOut, schemas.AnomalyDetectionResponseOut, schemas.AnomalyEventOut, schemas.CompareSeriesOut, schemas.HeatmapOut, schemas.MetricOut, schemas.MetricsCapabilitiesOut, schemas.MetricsCompareOut, schemas.MetricsEventsResponse, schemas.MetricsResponseOut, schemas.MetricsSummaryOut, schemas.OrgSummaryItemOut, schemas.OrgSummaryOut, schemas.PlayerAnalysisOut, schemas.PlayerDetailSettingsIn, schemas.PlayerDetailSettingsOut, schemas.ServerSummaryItemOut, services.audit_service, services.metrics_analysis, services.metrics_anomaly, services.metrics_heatmap, services.metrics_player_analysis, services.player_presence, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_int, services.metrics_permissions.filter_metrics_readable, services.metrics_probe.edition_capabilities, sqlalchemy.extract, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service, services.minecraft.MinecraftManager, services.metrics_service.resolve_jmx_url, services.metrics_service.resolve_rcon_config, services.metrics_probe.jcmd_local_available, services.minecraft.MinecraftManager, models.AuditLog, models.ServerMetricEvent, services.alert_events.EVT_AUDIT, services.alert_events.serialize_event, sqlalchemy.and_, sqlalchemy.or_, base64, base64
- **Classes:** None
- **Functions:** validate_metrics_query, validate_summary_query, validate_custom_range, get_all_server_summaries, get_organization_summary, get_platform_capabilities, get_metrics_summary, get_server_capabilities, compare_metrics, get_metrics_heatmap, get_player_analysis, get_player_analysis_settings, update_player_analysis_settings, rotate_player_salt, get_metric_events, get_metrics, get_server_anomalies

### `backend/routers/metrics_admin.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_org_summary, get_retention_policy, run_retention_now, get_privacy_policy. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** [第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Request, models.MetricRollup, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_retention, services.metrics_retention_policy, services.privacy_service, services.permission_service, services.app_settings_helper.get_app_setting_int, sqlalchemy.func, sqlalchemy.select
- **Classes:** None
- **Functions:** get_org_summary, get_retention_policy, run_retention_now, get_privacy_policy

### `backend/routers/metrics_export.py`
**Details:** This file is a module related to API Routes. Key functions/components include export_metrics, get_aggregate, get_baseline, get_forecast, create_change_event. Main external dependencies are __future__.annotations, json, datetime.datetime など.
- **Docstring:** [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8] メトリクス拡張 API。
- **Dependencies (Imports):** __future__.annotations, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.rate_limiter.limiter, core.security.require_server_permission, database.get_db, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.responses.StreamingResponse, models.MinecraftServer, models.ServerMetric, models.ServerMetricEvent, schemas.AggregateResponseOut, schemas.BaselineCompareOut, schemas.BaselineWindowOut, schemas.ForecastOut, schemas.ForecastPredictionOut, schemas.MetricAggregateOut, schemas.MetricBucketOut, schemas.MetricChangeEventCreate, schemas.MetricEventOut, services.alert_events, services.audit_service, services.metrics_forecast, services.app_settings_helper.get_app_setting_int, services.export_limiter.DEFAULT_MAX_CONCURRENT, services.export_limiter.export_concurrency, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.GRANULARITY_SECONDS, services.metrics_aggregation.MAX_BUCKETS, services.metrics_aggregation.TooManyBucketsError, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.validate_range_granularity, services.metrics_baseline.BASELINE_PRESETS, services.metrics_baseline.compare_windows, services.metrics_baseline.resolve_baseline_window, services.metrics_export.EXPORT_METRIC_FIELDS, services.metrics_export.ExportTracker, services.metrics_export.build_export_filename, services.metrics_export.generate_metrics_excel, services.metrics_export.iter_json_rows, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, starlette.background.BackgroundTask, services.alert_events.serialize_event, zoneinfo.ZoneInfo, database.AsyncSessionLocal, fastapi.Response, models.AlertIncident, models.ServerMetricEvent, services.metrics_report, csv, io, services.metrics_export.csv_columns, services.metrics_export.iter_csv_rows, csv, io, services.metrics_export.csv_columns
- **Classes:** None
- **Functions:** export_metrics, get_aggregate, get_baseline, get_forecast, create_change_event

### `backend/routers/metrics_views.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_views, create_view, update_view, delete_view. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** [第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, models.SavedView, schemas.SavedViewCreate, schemas.SavedViewOut, schemas.SavedViewUpdate, services.audit_service, services.permission_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.User
- **Classes:** None
- **Functions:** list_views, create_view, update_view, delete_view

### `backend/routers/mods.py`
**Details:** This file is a module related to API Routes. Key functions/components include modrinth_search, modrinth_versions, modrinth_install, curseforge_search, curseforge_install など. Main external dependencies are logging, os, typing.Annotated など.
- **Docstring:** Modrinth & CurseForge mod/plugin downloader router
- **Dependencies (Imports):** logging, os, typing.Annotated, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.path_safety.safe_join, sqlalchemy.select, services.alert_events, services.task_manager.TaskManager, services.task_manager.TaskManager, services.alert_events, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** modrinth_search, modrinth_versions, modrinth_install, curseforge_search, curseforge_install, curseforge_files

### `backend/routers/notifications.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_notifications, export_notifications. Main external dependencies are csv, io, typing.Annotated など.
- **Dependencies (Imports):** csv, io, typing.Annotated, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.Query, fastapi.responses.StreamingResponse, models.Notification, models.User, schemas.NotificationOut, services.i18n_helper.translate, sqlalchemy.desc, sqlalchemy.or_, sqlalchemy.select, models.ImportSession, services.import_session_service.compute_session_progress
- **Classes:** None
- **Functions:** list_notifications, export_notifications

### `backend/routers/players.py`
**Details:** This file is a module related to API Routes. Key functions/components include online_players, get_whitelist, whitelist_add, whitelist_remove, get_banned など. Main external dependencies are json, os, typing.Annotated など.
- **Docstring:** Players router - whitelist / ban / op / kick management
- **Dependencies (Imports):** json, os, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.MinecraftServer, models.User, services.player_files_service, services.minecraft.MinecraftManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** online_players, get_whitelist, whitelist_add, whitelist_remove, get_banned, ban_player, unban_player, op_player, deop_player, kick_player

### `backend/routers/reports.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_report, get_report_pdf, get_direct_daily_pdf, get_direct_weekly_pdf. Main external dependencies are __future__.annotations, typing.Annotated, typing.Optional など.
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。
- **Dependencies (Imports):** __future__.annotations, typing.Annotated, typing.Optional, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, fastapi.Response, fastapi.responses.HTMLResponse, models.AlertIncident, models.MinecraftServer, models.ServerMetric, models.User, services.audit_service, services.metrics_report, services.app_settings_helper.get_app_setting_int, services.metrics_export.sanitize_filename_part, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, zoneinfo.ZoneInfo
- **Classes:** None
- **Functions:** get_report, get_report_pdf, get_direct_daily_pdf, get_direct_weekly_pdf

### `backend/routers/roles.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_all_permissions, list_roles, get_role, create_role, update_role など. Main external dependencies are typing.Annotated, typing.Any, typing.List など.
- **Docstring:** Roles router — ロール管理 CRUD + permission key 一覧。
- **Dependencies (Imports):** typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.GroupMember, models.GroupRole, models.MinecraftServer, models.Role, models.User, models.UserRole, schemas.PermissionOut, schemas.RoleCreate, schemas.RoleOut, schemas.RoleServerScopeOut, schemas.RoleServerScopeSet, schemas.RoleUpdate, services.audit_service, services.session_registry, services.permission_service, services.security_notification_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission
- **Classes:** None
- **Functions:** list_all_permissions, list_roles, get_role, create_role, update_role, delete_role, get_role_server_scope, set_role_server_scope

### `backend/routers/scheduler.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_profiles, create_profile, update_profile, delete_profile, toggle_profile など. Main external dependencies are __future__.annotations, typing.Annotated, typing.Any など.
- **Docstring:** スケジューラ API ルーター。
- **Dependencies (Imports):** __future__.annotations, typing.Annotated, typing.Any, typing.List, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.SchedulerProfile, models.User, schemas.SchedulerCronPreviewRequest, schemas.SchedulerExternalEvent, schemas.SchedulerProfileCreate, schemas.SchedulerProfileOut, schemas.SchedulerProfilePreviewRequest, services.permission_service, services.scheduler_engine.build_cron_from_fields, services.scheduler_engine.describe_conditions, services.scheduler_engine.describe_execution_control, services.scheduler_engine.describe_schedule, services.scheduler_engine.next_runs_for_schedule, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.parse_cron_to_fields, services.scheduler_engine.validate_cron, services.scheduler_engine.definitions.get_definitions, services.scheduler_engine.discord_templates.DISCORD_TEMPLATES, services.scheduler_engine.models.ScheduleSpec, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.task_definitions.get_all_tasks, services.scheduler_engine.task_definitions.get_task_categories, services.scheduler_engine.task_normalize.DEFAULT_META, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_profiles, create_profile, update_profile, delete_profile, toggle_profile, run_now, get_scheduler_definitions, preview_cron, preview_profile, push_external_event

### `backend/routers/security.py`
**Details:** This file is a module related to API Routes. Key functions/components include mfa_status, mfa_setup_dismissed, mfa_setup, mfa_confirm, mfa_disable など. Main external dependencies are typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser など.
- **Docstring:** [今回追加] セキュリティ router — MFA / 再認証 / セッション管理。
- **Dependencies (Imports):** typing.Optional, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.OauthToken, core.security.decode_access_token, core.security.require_admin, core.security.verify_password, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Request, models.User, schemas.AdminSessionOut, schemas.MfaConfirmRequest, schemas.MfaDisableRequest, schemas.MfaSetupDismissedRequest, schemas.MfaStatusOut, schemas.ReauthRequest, schemas.ReauthResponse, schemas.SessionOut, services.audit_service, services.mfa_service, services.session_registry, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.security_notification_service
- **Classes:** None
- **Functions:** mfa_status, mfa_setup_dismissed, mfa_setup, mfa_confirm, mfa_disable, reauth, list_my_sessions, list_all_sessions, admin_revoke_user_session, revoke_my_session, revoke_other_sessions

### `backend/routers/server_mods.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_server_mods, enable_server_mod, disable_server_mod, delete_server_mod, upload_server_mod. Main external dependencies are logging, os, shutil など.
- **Dependencies (Imports):** logging, os, shutil, typing.Annotated, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.UploadFile, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select
- **Classes:** None
- **Functions:** list_server_mods, enable_server_mod, disable_server_mod, delete_server_mod, upload_server_mod

### `backend/routers/server_mods_search.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_modrinth_loaders, get_modrinth_project_type, get_curseforge_modloader_type, get_curseforge_class_id, search_mods など. Main external dependencies are logging, os, typing.Annotated など.
- **Dependencies (Imports):** logging, os, typing.Annotated, typing.List, httpx, core.config.settings, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.task_manager.TaskManager, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** get_modrinth_loaders, get_modrinth_project_type, get_curseforge_modloader_type, get_curseforge_class_id, search_mods, get_mod_details, resolve_dependencies, install_mod

### `backend/routers/server_mods_updates.py`
**Details:** This file is a module related to API Routes. Key functions/components include check_server_mods_updates, update_server_mod, install_server_modpack, rollback_server_mod, get_config_candidates など. Main external dependencies are hashlib, logging, os など.
- **Dependencies (Imports):** hashlib, logging, os, typing.Annotated, typing.Dict, httpx, core.dependencies.DbSession, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.HTTPException, fastapi.Query, models.MinecraftServer, models.User, services.alert_events, services.path_safety.safe_join, sqlalchemy.select, services.modpack_worker.run_modpack_install, services.task_manager.TaskManager, re
- **Classes:** None
- **Functions:** check_server_mods_updates, update_server_mod, install_server_modpack, rollback_server_mod, get_config_candidates, bulk_action_server_mods

### `backend/routers/server_scope.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_my_server_scope. Main external dependencies are core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter など.
- **Docstring:** Server scope router — サーバー単位アクセス制御の補助 API。
- **Dependencies (Imports):** core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, services.permission_service
- **Classes:** None
- **Functions:** get_my_server_scope

### `backend/routers/server_tags.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_all_user_tags, list_server_tags, create_server_tag, update_server_tag, delete_server_tag. Main external dependencies are __future__.annotations, logging, re など.
- **Docstring:** サーバー単位のユーザー定義タグ CRUD API。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.List, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.MinecraftServer, models.ServerTag, schemas.ServerTagCreate, schemas.ServerTagOut, schemas.ServerTagUpdate, sqlalchemy.select, sqlalchemy.exc.IntegrityError, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_all_user_tags, list_server_tags, create_server_tag, update_server_tag, delete_server_tag

### `backend/routers/servers.py`
**Details:** This file is a module related to API Routes. It defines main classes such as _ServerShim. Key functions/components include get_mc_versions, get_paper_versions, get_paper_builds, get_forge_versions, get_neoforge_versions など. Main external dependencies are asyncio, glob, os など.
- **Docstring:** Servers router — 全面修正版
- **Dependencies (Imports):** asyncio, glob, os, platform, re, shutil, stat, datetime.datetime, datetime.timezone, pathlib.Path, typing.Annotated, typing.Any, typing.Dict, typing.List, typing.Optional, httpx, psutil, core.config.settings, core.crypto.encrypt_str, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.i18n_helper._i18n_param, core.logging.get_logger, core.security.require_permission, core.security.require_server_permission, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.Depends, fastapi.File, fastapi.HTTPException, fastapi.Request, fastapi.UploadFile, fastapi.responses.FileResponse, models.AuditLog, models.MinecraftServer, models.User, schemas.DownloadPreviewOut, schemas.DownloadPreviewRequest, schemas.LaunchPreviewOut, schemas.LaunchPreviewRequest, schemas.ServerCreate, schemas.ServerOut, schemas.ServerTypeMetadataOut, schemas.ServerTypesCatalogOut, schemas.ServerUpdate, services.alert_events, services.permission_service, services.security_notification_service, services.server_notification_service, services.java_manager.ensure_java, services.java_manager.resolve_java_for_server, services.java_manager.resolve_java_path_for_version, services.launch_command._bedrock_default_exe, services.launch_command.build_launch_preview, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.neoforge_version.derive_mc_version, services.neoforge_version.mc_version_sort_key, services.server_download.ALLOWED_SERVER_TYPES, services.server_download.SERVER_CATEGORIES, services.server_download.SERVER_CATEGORY_MAP, services.server_download.SERVER_TYPE_LABELS, services.server_download.SERVER_TYPES_BY_CATEGORY, services.server_download.InvalidDownloadRequestError, services.server_download.VersionNotFoundError, services.server_download._download_jar_for_server, services.server_download._fetch_bedrock_latest_version, services.server_download.default_jar_filename_for_type, services.server_download.extract_filename_from_resolved_url, services.server_download.fetch_bungeecord_versions, services.server_download.fetch_folia_builds, services.server_download.fetch_folia_versions, services.server_download.fetch_paper_builds, services.server_download.fetch_paper_versions, services.server_download.fetch_purpur_builds, services.server_download.fetch_purpur_versions, services.server_download.fetch_velocity_builds, services.server_download.fetch_velocity_versions, services.server_download.fetch_youer_builds, services.server_download.fetch_youer_versions, services.server_download.get_server_category, services.server_download.resolve_download_url, services.server_properties.encode_java_motd_for_properties, services.server_properties.normalize_bedrock_server_name, services.server_properties.read_server_properties_max_players, services.server_properties.sync_properties_to_db, services.server_properties.sync_server_properties, services.task_manager.TaskManager, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, platform, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, models.ImportSession, models.MetricRollup, models.Notification, models.PlayerSessionHash, models.ServerMetric, models.ServerMetricEvent, sqlalchemy.delete, sqlalchemy.update, services.player_presence, secrets, core.platform_utils.is_termux, xml.etree.ElementTree, xml.etree.ElementTree, core.platform_utils.is_termux, io, PIL.Image, re, urllib.parse.quote, urllib.parse.quote, re
- **Classes:** _ServerShim
- **Functions:** get_mc_versions, get_paper_versions, get_paper_builds, get_forge_versions, get_neoforge_versions, get_fabric_versions, get_server_types_catalog, get_purpur_versions, get_purpur_builds, get_folia_versions, get_folia_builds, get_velocity_versions, get_velocity_builds, get_bungeecord_versions, get_youer_versions, get_youer_builds, get_bedrock_latest_version, get_download_preview, post_download_preview, system_info, list_servers, create_server, get_server, get_server_icon, upload_server_icon, delete_server_icon, update_server, launch_preview, delete_server, download_jar, start_server, stop_server, restart_server, regenerate_rcon_password, force_kill_server, accept_eula, server_status, broadcast, import_from_zip_legacy_removed, import_folder_start_legacy_removed, import_folder_upload_legacy_removed, import_folder_finalize_legacy_removed, import_from_directory_legacy_removed, import_from_orphan_legacy_removed, list_import_orphans_legacy_removed, __init__

### `backend/routers/settings.py`
**Details:** This file is a module related to API Routes. Key functions/components include get_all_settings, update_settings, list_oauth_clients, upsert_oauth_client, delete_oauth_client など. Main external dependencies are re, datetime.datetime, typing.Annotated など.
- **Docstring:** Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新
- **Dependencies (Imports):** re, datetime.datetime, typing.Annotated, pytz, core.config.settings, core.crypto.encrypt_str, core.dependencies.AdminUser, core.dependencies.CurrentUser, core.dependencies.DbSession, core.dependencies.ReauthDep, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, models.AppSetting, models.User, services.app_settings_helper.invalidate_app_settings_cache, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.oauth_client_store, services.oauth_client_store, services.oauth_client_store, services.webhook_guard
- **Classes:** None
- **Functions:** get_all_settings, update_settings, list_oauth_clients, upsert_oauth_client, delete_oauth_client, get_env_settings, list_timezones

### `backend/routers/system.py`
**Details:** This file is a module related to API Routes. It defines main classes such as ClientLogPayload. Key functions/components include ingest_client_log, validate_level, validate_message, truncate_stack, truncate_url など. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** System router — フロントエンドからのクライアントエラーログ集約 API。
- **Dependencies (Imports):** __future__.annotations, json, logging, re, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, typing.Union, core.logging.LOG_LEVEL_MAP, core.logging.get_logger, core.logging.resolve_log_level, core.rate_limiter.limiter, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, fastapi.status, pydantic.BaseModel, pydantic.Field, pydantic.ValidationError, pydantic.field_validator
- **Classes:** ClientLogPayload
- **Functions:** ingest_client_log, validate_level, validate_message, truncate_stack, truncate_url, normalize_timestamp

### `backend/routers/tasks.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_tasks. Main external dependencies are core.dependencies.CurrentUser, fastapi.APIRouter, services.task_manager.TaskManager.
- **Docstring:** タスク進捗 API
- **Dependencies (Imports):** core.dependencies.CurrentUser, fastapi.APIRouter, services.task_manager.TaskManager
- **Classes:** None
- **Functions:** list_tasks

### `backend/routers/transfer.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_eligible_destination_servers, check_conflicts, transfer_files. Main external dependencies are os, urllib.parse.quote, core.dependencies.CurrentUser など.
- **Docstring:** Server-to-Server file transfer router
- **Dependencies (Imports):** os, urllib.parse.quote, core.dependencies.CurrentUser, core.dependencies.DbSession, database.AsyncSessionLocal, fastapi.APIRouter, fastapi.BackgroundTasks, fastapi.HTTPException, models.MinecraftServer, models.User, schemas.FileTransferRequest, schemas.TransferConflictCheckRequest, services.file_service, services.transfer_service, services.permission_service, services.audit_service.AuditAction, services.audit_service.record, services.notification_service.NotificationService, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** list_eligible_destination_servers, check_conflicts, transfer_files

### `backend/routers/users.py`
**Details:** This file is a module related to API Routes. Key functions/components include list_users, create_user, update_user, admin_reset_password, delete_user など. Main external dependencies are typing.Any, typing.List, typing.Optional など.
- **Dependencies (Imports):** typing.Any, typing.List, typing.Optional, core.security.hash_password, core.security.require_permission, fastapi.APIRouter, fastapi.Depends, fastapi.HTTPException, fastapi.Query, fastapi.Request, models.MinecraftServer, models.Permission, models.Role, models.User, models.UserRole, schemas.MfaPolicySetRequest, schemas.MfaUserStateOut, schemas.PasswordChangeAdmin, schemas.RoleBrief, schemas.UserCreate, schemas.UserOut, schemas.UserPermissionGrantOut, schemas.UserPermissionGrantSet, schemas.UserRoleAssign, schemas.UserUpdate, services.audit_service, services.session_registry, services.delegation_service, services.permission_service, services.security_notification_service, services.session_service, services.user_service, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, re, typing.Annotated, core.dependencies.DbSession, core.dependencies.ReauthDep, services.privacy_service
- **Classes:** None
- **Functions:** list_users, create_user, update_user, admin_reset_password, delete_user, get_user_roles, set_user_roles, list_user_permission_grants, upsert_user_permission_grant, delete_user_permission_grant, get_user_mfa_state, set_user_mfa_policy, force_reset_user_mfa, get_user_effective_permissions

### `backend/routers/users_me.py`
**Details:** This file is a module related to API Routes. Key functions/components include update_my_language, list_my_permission_grants, get_my_effective_permissions, change_my_password, export_my_data. Main external dependencies are re, typing.Optional, core.dependencies.CurrentUser など.
- **Docstring:** [今回拡張] Users router — 実運用向けユーザー管理基盤。
- **Dependencies (Imports):** re, typing.Optional, core.dependencies.CurrentUser, core.dependencies.DbSession, core.security.hash_password, core.security.verify_password, fastapi.APIRouter, fastapi.HTTPException, fastapi.Request, models.AuditLog, models.User, schemas.PasswordChangeSelf, schemas.RoleBrief, schemas.UserOut, services.permission_service, services.session_service, services.user_service, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, pathlib.Path
- **Classes:** None
- **Functions:** update_my_language, list_my_permission_grants, get_my_effective_permissions, change_my_password, export_my_data

### `backend/services/__init__.py`
**Details:** This file is a module related to Business Logic.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/services/alert_engine.py`
**Details:** This file is a module related to Business Logic. Key functions/components include compare, default_direction, default_recover_threshold, evaluate_samples. Main external dependencies are __future__.annotations, typing.Any, typing.Dict など.
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1, 2, 3] アラート閾値評価の純粋関数群。
- **Dependencies (Imports):** __future__.annotations, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Tuple, services.metrics_anomaly.evaluate_statistical_anomalies
- **Classes:** None
- **Functions:** compare, default_direction, default_recover_threshold, evaluate_samples

### `backend/services/alert_events.py`
**Details:** This file is a module related to Business Logic. Key functions/components include emit_event, emit_event_bg, serialize_event. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, time, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, models.ServerMetricEvent, sqlalchemy.exc.IntegrityError, services.audit_service.sanitize_detail
- **Classes:** None
- **Functions:** emit_event, emit_event_bg, serialize_event

### `backend/services/alert_notify.py`
**Details:** This file is a module related to Business Logic. Key functions/components include mask_url, available_channels, build_notification_text, deliver. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, smtplib, email.message.EmailMessage, typing.Any, typing.Dict, typing.List, typing.Optional, urllib.parse.urlparse, httpx, services.app_settings_helper.get_app_setting, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, database.AsyncSessionLocal, models.DiscordCredentialSet, sqlalchemy.select, core.crypto.decrypt_str, pathlib.Path, database.AsyncSessionLocal, services.notification_service.NotificationService, services.webhook_guard
- **Classes:** None
- **Functions:** mask_url, available_channels, build_notification_text, deliver

### `backend/services/alert_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include is_valid_transition, parse_rule_channels, parse_rule_action, schedule_allows, run_evaluation_cycle など. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [第4回追加: 監査 Phase2 / 改修1-3, 5, 7, 8] アラート評価エンジン (常駐タスク)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, services.alert_notify.ALL_CHANNELS, models.ServerMetric, sqlalchemy.select, services.alert_notify, services.alert_engine.METRIC_DEFS, models.AlertIncidentEntry, services.minecraft.MinecraftManager, models.AlertIncident, sqlalchemy.select, services.alert_engine, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.minecraft.MinecraftManager, database.AsyncSessionLocal, models.AlertRule, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.app_settings_helper.get_app_setting_int, services.minecraft.MinecraftManager, database.AsyncSessionLocal, services.notification_service.NotificationService, models.MetricRollup, services.metrics_anomaly, database.AsyncSessionLocal, models.BackupProfile, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, services.alert_notify._fmt, services.alert_notify._load_templates
- **Classes:** None
- **Functions:** is_valid_transition, parse_rule_channels, parse_rule_action, schedule_allows, run_evaluation_cycle, start_alert_engine, stop_alert_engine, execute_approved_action

### `backend/services/app_settings_helper.py`
**Details:** This file is a module related to Business Logic. Key functions/components include invalidate_app_settings_cache, get_app_setting, get_app_setting_int, get_app_setting_bool. Main external dependencies are __future__.annotations, logging, time など.
- **Docstring:** [今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。
- **Dependencies (Imports):** __future__.annotations, logging, time, typing.Optional, core.config.settings, database.AsyncSessionLocal, models.AppSetting, sqlalchemy.select
- **Classes:** None
- **Functions:** invalidate_app_settings_cache, get_app_setting, get_app_setting_int, get_app_setting_bool

### `backend/services/audit_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as AuditAction, AuditLog. Key functions/components include client_ip, sanitize_detail, record, __init__. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** [今回追加] 監査ログ記録サービス (一元化)。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, fastapi.Request, sqlalchemy.ext.asyncio.AsyncSession, models.AuditLog, models.User, core.logging.get_logger
- **Classes:** AuditAction, AuditLog
- **Functions:** client_ip, sanitize_detail, record, __init__

### `backend/services/backup_archiver.py`
**Details:** This file is a module related to Business Logic. Key functions/components include preset_to_level, resolve_level, collect_backup_items, create_archive, calculate_hashes など. Main external dependencies are hashlib, os, tarfile など.
- **Docstring:** バックアップアーカイバ。
- **Dependencies (Imports):** hashlib, os, tarfile, zipfile, pathlib.Path, typing.Callable, typing.Iterable, typing.List, typing.Optional, typing.Tuple, services.sevenzip
- **Classes:** None
- **Functions:** preset_to_level, resolve_level, collect_backup_items, create_archive, calculate_hashes, verify_archive_integrity, verify_archive_contents

### `backend/services/backup_destinations.py`
**Details:** This file is a module related to Business Logic. Key functions/components include build_oauth_start, exchange_oauth_callback, refresh_oauth, parse_targets_raw, find_target など. Main external dependencies are __future__.annotations, json, secrets など.
- **Docstring:** バックアップ保存先に関するサービス関数。
- **Dependencies (Imports):** __future__.annotations, json, secrets, time, typing.Any, urllib.parse.urlencode, httpx, services.storage.SUPPORTED_TYPES, services.oauth_client_store, services.oauth_client_store
- **Classes:** None
- **Functions:** build_oauth_start, exchange_oauth_callback, refresh_oauth, parse_targets_raw, find_target, reorder_targets

### `backend/services/backup_existence.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ExistenceResult. Key functions/components include check_source_existence, check_sources_existence, to_dict. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** バックアップアーカイブの「保存先存在チェック」ヘルパー。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, stat, dataclasses.dataclass, typing.Any, typing.Optional, httpx, httpx, httpx, asyncssh, boto3, botocore.exceptions.ClientError, ftplib.FTP, ftplib.FTP_TLS, ftplib.error_perm, smbclient
- **Classes:** ExistenceResult
- **Functions:** check_source_existence, check_sources_existence, to_dict

### `backend/services/backup_history.py`
**Details:** This file is a module related to Business Logic. Key functions/components include list_backups, refresh_source_existence. Main external dependencies are __future__.annotations, logging, os など.
- **Docstring:** バックアップ履歴・リストア候補生成サービス。
- **Dependencies (Imports):** __future__.annotations, logging, os, datetime.datetime, datetime.timezone, typing.Any, sqlalchemy.select, services.backup_existence.ExistenceResult, services.backup_existence.check_source_existence, services.backup_existence.check_sources_existence, services.storage_service.StorageService, models.Backup, models.BackupProfile
- **Classes:** None
- **Functions:** list_backups, refresh_source_existence

### `backend/services/backup_restore.py`
**Details:** This file is a module related to Business Logic. Key functions/components include preview_backup, check_server_running, restore_backup. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** バックアップリストア処理。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, shutil, tempfile, typing.Any, typing.Optional, services.sevenzip, services.backup_state.get_lock, services.minecraft.MinecraftManager, services.notification_service.NotificationService, services.path_safety.validate_archive_members, boto3, httpx, httpx, json, httpx, ftplib.FTP, ftplib.FTP_TLS, asyncssh, smbclient, zipfile, tarfile, zipfile, tarfile, services.server_properties.read_server_properties_port, services.path_safety.resolve_within
- **Classes:** None
- **Functions:** preview_backup, check_server_running, restore_backup

### `backend/services/backup_runtime.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as _SubReporter. Key functions/components include parse_json_list, parse_tasks, encrypt_file, encrypt_file_with_progress, resolve_backup_dir など. Main external dependencies are asyncio, base64, hashlib など.
- **Docstring:** バックアップ実行ランタイム。
- **Dependencies (Imports):** asyncio, base64, hashlib, json, os, tempfile, time, datetime.datetime, datetime.timedelta, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.logging.get_logger, sqlalchemy.select, services.backup_archiver.calculate_hashes, services.backup_archiver.collect_backup_items, services.backup_archiver.create_archive, services.backup_archiver.resolve_level, services.backup_archiver.verify_archive_contents, services.backup_archiver.verify_archive_integrity, services.backup_staging.StagingIntegrityError, services.backup_staging.cleanup_staging, services.backup_staging.manifest_items_for_archive, services.backup_staging.stage_items, services.backup_state.BackupCancelled, services.backup_state.clear_cancel_event, services.backup_state.get_lock, services.backup_state.is_cancelled, services.backup_state.mark_job_running, services.backup_state.mark_job_terminated, services.backup_state.raise_if_cancelled, services.backup_state.register_cancel_event, services.minecraft.MinecraftManager, services.minecraft_save_control.freeze_world_writes, services.notification_service.NotificationService, services.scheduler_engine.timezone_resolver.resolve_tz, services.storage_service.StorageService, cryptography.fernet.Fernet, models.Backup, re, models.Backup, models.AppSetting, urllib.parse.urlencode, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.storage.resolve_adapter, time, services.storage_service.StorageService, services.app_settings_helper.get_app_setting_int, math, services.scheduler_engine.state_tracker.SchedulerStateTracker, time, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker, services.scheduler_engine.state_tracker.SchedulerStateTracker
- **Classes:** _SubReporter
- **Functions:** parse_json_list, parse_tasks, encrypt_file, encrypt_file_with_progress, resolve_backup_dir, execute_profile_backup, execute_tasks, run_shell_command, create_with_verification, cleanup_old_backups, prune_by_retention, archive_ext, __init__, start, emit, finish

### `backend/services/backup_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include delete_backup. Main external dependencies are __future__.annotations, os, core.logging.get_logger など.
- **Docstring:** バックアップサービスのファサード。
- **Dependencies (Imports):** __future__.annotations, os, core.logging.get_logger, sqlalchemy.select, services.backup_history.list_backups, services.backup_history.refresh_source_existence, services.backup_restore.check_server_running, services.backup_restore.preview_backup, services.backup_restore.restore_backup, services.backup_runtime.cleanup_old_backups, services.backup_runtime.execute_profile_backup, models.Backup
- **Classes:** None
- **Functions:** delete_backup

### `backend/services/backup_staging.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as StagingManifestEntry, StagingResult, StagingIntegrityError. Key functions/components include stage_items, cleanup_staging, manifest_items_for_archive, __init__. Main external dependencies are __future__.annotations, logging, os など.
- **Docstring:** バックアップ用ステージング (一時退避コピー) サービス。
- **Dependencies (Imports):** __future__.annotations, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, typing.Callable, typing.List, typing.Optional, typing.Tuple, services.backup_archiver.ALWAYS_SKIPPED_BASENAMES, services.backup_state.BackupCancelled
- **Classes:** StagingManifestEntry, StagingResult, StagingIntegrityError
- **Functions:** stage_items, cleanup_staging, manifest_items_for_archive, __init__

### `backend/services/backup_state.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as BackupCancelled. Key functions/components include get_lock, register_cancel_event, request_cancel, get_cancel_event, is_cancelled など. Main external dependencies are asyncio, logging, typing.Optional.
- **Docstring:** バックアップ状態管理。
- **Dependencies (Imports):** asyncio, logging, typing.Optional
- **Classes:** BackupCancelled
- **Functions:** get_lock, register_cancel_event, request_cancel, get_cancel_event, is_cancelled, clear_cancel_event, raise_if_cancelled, mark_job_running, mark_job_terminated, is_job_running, get_job_server_id

### `backend/services/delegation_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as DelegationLimits. Key functions/components include is_admin_user, rule_to_dict, list_rules, list_rules_for_delegatee, get_rule_or_none など. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** 委任管理サービス (中間管理者への限定委任)。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, models.DelegationRule, models.Role, models.User, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.Permission, services.permission_service, models.Permission, models.RolePermission, services.permission_service, services.permission_service
- **Classes:** DelegationLimits
- **Functions:** is_admin_user, rule_to_dict, list_rules, list_rules_for_delegatee, get_rule_or_none, get_rule_for_delegatee, effective_limits, server_allowed, can_manage_target, can_set_permission_level, validate_role_assignment, validate_permission_grant, delegatee_summary, __init__, merge_rule

### `backend/services/discord_credentials.py`
**Details:** This file is a module related to Business Logic. Key functions/components include to_safe_dict, decrypt_secret, list_credentials, list_for_task_selection, get_credential など. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** Discord 資格情報セット — サービス層 (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.DiscordCredentialSet, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** to_safe_dict, decrypt_secret, list_credentials, list_for_task_selection, get_credential, create_credential, update_credential, delete_credential, inherit_from

### `backend/services/discord_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as DiscordService. Key functions/components include __init__, start_bot, stop_bot, send_webhook, notify_server_event など. Main external dependencies are asyncio, logging, httpx など.
- **Docstring:** Discord Bot Service - FIXED & Enhanced
- **Dependencies (Imports):** asyncio, logging, httpx, discord, discord.ext.commands, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager, services.minecraft.MinecraftManager
- **Classes:** DiscordService
- **Functions:** __init__, start_bot, stop_bot, send_webhook, notify_server_event, send_embed, send_notification, close, on_ready, on_message, slash_status, slash_players

### `backend/services/download_ticket_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include create_ticket, consume_ticket, cleanup_loop. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** [F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, secrets, time, datetime.datetime, datetime.timezone, typing.Optional
- **Classes:** None
- **Functions:** create_ticket, consume_ticket, cleanup_loop

### `backend/services/export_limiter.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ExportConcurrencyLimiter. Key functions/components include __init__, active, try_acquire, release. Main external dependencies are __future__.annotations, logging.
- **Docstring:** [第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。
- **Dependencies (Imports):** __future__.annotations, logging
- **Classes:** ExportConcurrencyLimiter
- **Functions:** __init__, active, try_acquire, release

### `backend/services/file_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include safe_path, list_directory, read_file, write_file, delete_path など. Main external dependencies are asyncio, logging, os など.
- **Docstring:** File Service - directory listing, read, write, move, copy, delete, compress, extract
- **Dependencies (Imports):** asyncio, logging, os, shutil, tarfile, tempfile, zipfile, typing.List, aiofiles, services.path_safety.resolve_within, services.path_safety.validate_archive_members, codecs
- **Classes:** None
- **Functions:** safe_path, list_directory, read_file, write_file, delete_path, move_path, copy_path, create_directory, transfer_between_servers, rename_path, compress_paths, extract_archive, create_batch_download_zip

### `backend/services/grant_expiry_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include process_expiring_grants, grant_expiry_loop. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** [今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, datetime.timezone, core.config.settings, database.AsyncSessionLocal, models.GroupMember, models.GroupPermissionGrant, models.MinecraftServer, models.Permission, models.UserPermissionGrant, sqlalchemy.select, services.audit_service, services.security_notification_service
- **Classes:** None
- **Functions:** process_expiring_grants, grant_expiry_loop

### `backend/services/i18n_helper.py`
**Details:** This file is a module related to Business Logic. Key functions/components include translate. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** バックエンド側で言語リソースを直接解決する簡易 i18n ヘルパー。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, functools.lru_cache, typing.Optional
- **Classes:** None
- **Functions:** translate

### `backend/services/import_phase4_worker.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as _Phase4Failure, _Phase4Aborted. Key functions/components include run_import_phase4. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 ワーカー。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, os, platform, shutil, stat, pathlib.Path, typing.Any, core.config.settings, core.platform_utils.is_windows, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.select, services.import_session_service, services.server_properties, services.backup_state.get_lock, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.java_manager.get_required_java, services.notification_service.NotificationService, services.task_manager.TaskManager, core.i18n_helper._i18n_param, core.i18n_helper._i18n_param, database.AsyncSessionLocal
- **Classes:** _Phase4Failure, _Phase4Aborted
- **Functions:** run_import_phase4

### `backend/services/import_session_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include staging_dir_for, check_port_bindable, audit_import, reserve_port, release_port_reservation など. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, shutil, socket, datetime.datetime, datetime.timezone, pathlib.Path, typing.Any, typing.Optional, core.config.settings, core.ids.new_uuid7, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, fastapi.HTTPException, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, database.AsyncSessionLocal, services.import_phase4_worker, services.import_upload_service, database.AsyncSessionLocal, datetime.timedelta, os, platform, stat, database.AsyncSessionLocal, services.import_phase4_worker, datetime.timedelta, database.AsyncSessionLocal
- **Classes:** None
- **Functions:** staging_dir_for, check_port_bindable, audit_import, reserve_port, release_port_reservation, append_warning, transition, create_session, get_session_for_user, list_sessions, patch_session, cancel_session, maybe_dispatch_phase4, compute_session_progress, recover_sessions_on_startup, gc_import_sessions, gc_loop

### `backend/services/import_upload_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include handle_archive_chunk, handle_folder_file, get_resume_state, mark_upload_complete. Main external dependencies are __future__.annotations, asyncio, hashlib など.
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジン。
- **Dependencies (Imports):** __future__.annotations, asyncio, hashlib, json, logging, urllib.parse, pathlib.Path, typing.Any, typing.Optional, core.config.settings, fastapi.HTTPException, models.ImportSession, sqlalchemy.ext.asyncio.AsyncSession, services.import_session_service
- **Classes:** None
- **Functions:** handle_archive_chunk, handle_folder_file, get_resume_state, mark_upload_complete

### `backend/services/java_manager.py`
**Details:** This file is a module related to Business Logic. Key functions/components include get_required_java, get_os_arch, get_java_executable, ensure_java, download_java など. Main external dependencies are glob, os, platform など.
- **Docstring:** Java Version Auto-Manager
- **Dependencies (Imports):** glob, os, platform, shutil, stat, tarfile, zipfile, pathlib.Path, typing.Any, typing.Optional, httpx, core.config.settings, core.logging.get_logger, core.platform_utils.is_termux, re, re, models.MinecraftServer, sqlalchemy.select, subprocess
- **Classes:** None
- **Functions:** get_required_java, get_os_arch, get_java_executable, ensure_java, download_java, get_java_major_from_identifier, resolve_java_path_for_version, resolve_java_for_server, list_installed_javas, get_java_usage_counts, delete_java

### `backend/services/launch_command.py`
**Details:** This file is a module related to Business Logic. Key functions/components include find_modded_argfile, build_launch_argv, build_launch_preview, launch_file_exists. Main external dependencies are __future__.annotations, glob, os など.
- **Docstring:** 起動コマンド生成ロジック (表示用 / 実起動用の単一ソース)
- **Dependencies (Imports):** __future__.annotations, glob, os, platform, re, shlex, typing.Any, typing.Dict, typing.List, typing.Optional
- **Classes:** None
- **Functions:** find_modded_argfile, build_launch_argv, build_launch_preview, launch_file_exists

### `backend/services/metrics_aggregation.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as TooManyBucketsError. Key functions/components include resolve_tz, bucket_floor, bucket_range, validate_range_granularity, aggregate_buckets など. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timedelta など.
- **Docstring:** [第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, zoneinfo.ZoneInfo, services.metrics_analysis.percentile
- **Classes:** TooManyBucketsError
- **Functions:** resolve_tz, bucket_floor, bucket_range, validate_range_granularity, aggregate_buckets, __init__

### `backend/services/metrics_analysis.py`
**Details:** This file is a module related to Business Logic. Key functions/components include percentile, aggregate_field, aggregate_metrics, compute_data_quality, classify_state など. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timezone など.
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence
- **Classes:** None
- **Functions:** percentile, aggregate_field, aggregate_metrics, compute_data_quality, classify_state, compute_uptime

### `backend/services/metrics_anomaly.py`
**Details:** This file is a module related to Business Logic. Key functions/components include calculate_series_stats, calculate_pooled_stats_from_rollups, detect_zscore_anomaly, detect_spike_anomaly, detect_burst_missing など. Main external dependencies are __future__.annotations, math, datetime.datetime など.
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (純粋関数・計算モジュール)。
- **Dependencies (Imports):** __future__.annotations, math, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Tuple
- **Classes:** None
- **Functions:** calculate_series_stats, calculate_pooled_stats_from_rollups, detect_zscore_anomaly, detect_spike_anomaly, detect_burst_missing, evaluate_statistical_anomalies, compute_bollinger_bands

### `backend/services/metrics_baseline.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_baseline_window, compare_windows. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timedelta など.
- **Docstring:** [第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence, typing.Tuple
- **Classes:** None
- **Functions:** resolve_baseline_window, compare_windows

### `backend/services/metrics_downsample.py`
**Details:** This file is a module related to Business Logic. Key functions/components include rollup_server, run_rollup_once, rollup_loop. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** [第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, services.metrics_aggregation.AGGREGATABLE_FIELDS, services.metrics_aggregation.aggregate_buckets, services.metrics_aggregation.bucket_floor, models.MetricRollup, models.ServerMetric, database.AsyncSessionLocal, models.AppSetting, models.MinecraftServer, services.app_settings_helper.get_app_setting, models.MetricRollup
- **Classes:** None
- **Functions:** rollup_server, run_rollup_once, rollup_loop

### `backend/services/metrics_export.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ExportTracker. Key functions/components include sanitize_filename_part, build_export_filename, csv_columns, iter_csv_rows, iter_json_rows など. Main external dependencies are __future__.annotations, csv, io など.
- **Docstring:** [第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。
- **Dependencies (Imports):** __future__.annotations, csv, io, json, re, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterator, typing.List, typing.Optional, typing.Sequence, services.i18n_helper.translate, zipfile, time, time
- **Classes:** ExportTracker
- **Functions:** sanitize_filename_part, build_export_filename, csv_columns, iter_csv_rows, iter_json_rows, generate_metrics_excel, __init__, start, check

### `backend/services/metrics_forecast.py`
**Details:** This file is a module related to Business Logic. Key functions/components include forecast_trend, days_until_threshold. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timezone など.
- **Docstring:** [第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Optional, typing.Sequence
- **Classes:** None
- **Functions:** forecast_trend, days_until_threshold

### `backend/services/metrics_heatmap.py`
**Details:** This file is a module related to Business Logic. Key functions/components include compute_heatmap. Main external dependencies are __future__.annotations, datetime.datetime, typing.Any など.
- **Docstring:** [第3回追加: 改修2] 曜日 × 時間帯ヒートマップ集計の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, services.metrics_analysis._attr, datetime.timezone
- **Classes:** None
- **Functions:** compute_heatmap

### `backend/services/metrics_pdf_renderer.py`
**Details:** This file is a module related to Business Logic. Key functions/components include render_report_pdf, draw_chart. Main external dependencies are __future__.annotations, io, os など.
- **Docstring:** [F-35] ネイティブ PDF レポート生成エンジン。
- **Dependencies (Imports):** __future__.annotations, io, os, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, PIL.Image, PIL.ImageDraw, PIL.ImageFont, services.i18n_helper.translate
- **Classes:** None
- **Functions:** render_report_pdf, draw_chart

### `backend/services/metrics_permissions.py`
**Details:** This file is a module related to Business Logic. Key functions/components include filter_metrics_readable. Main external dependencies are __future__.annotations, typing.List, sqlalchemy.ext.asyncio.AsyncSession など.
- **Docstring:** [第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。
- **Dependencies (Imports):** __future__.annotations, typing.List, sqlalchemy.ext.asyncio.AsyncSession, services.permission_service
- **Classes:** None
- **Functions:** filter_metrics_readable

### `backend/services/metrics_player_analysis.py`
**Details:** This file is a module related to Business Logic. Key functions/components include compute_player_analysis, compute_player_detail_analytics. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timedelta など.
- **Docstring:** [第3回追加: 改修1] プレイヤー分析の純粋関数。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, typing.Sequence, typing.Set, sqlalchemy.distinct, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, services.metrics_analysis._attr, services.metrics_analysis._ts, models.PlayerSessionHash, services.player_presence
- **Classes:** None
- **Functions:** compute_player_analysis, compute_player_detail_analytics

### `backend/services/metrics_probe.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ProbeResult, HostMetrics, MetricsProbe など. Key functions/components include safe_error_message, running_on_termux, probe_host_metrics, probe_world_size_mb, rcon_execute_sync など. Main external dependencies are asyncio, json, os など.
- **Docstring:** [Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。
- **Dependencies (Imports):** asyncio, json, os, platform, re, shutil, socket, struct, time, urllib.error, urllib.parse, urllib.request, dataclasses.dataclass, typing.Callable, typing.Dict, typing.Optional, typing.Tuple, psutil
- **Classes:** ProbeResult, HostMetrics, MetricsProbe, VanillaMetricsProbe, PaperMetricsProbe, ForgeMetricsProbe, FabricMetricsProbe, BedrockMetricsProbe
- **Functions:** safe_error_message, running_on_termux, probe_host_metrics, probe_world_size_mb, rcon_execute_sync, rcon_execute, parse_advanced_metrics, parse_jolokia_memory, parse_jolokia_gc_time, parse_prometheus_jvm, probe_jvm_metrics_local, jcmd_local_available, probe_jvm_metrics, get_probe_for_server, edition_capabilities, probe_player_count_ex, probe_player_count, probe_player_names, probe_tps, probe_world_metrics, probe_world_metrics_ex, probe

### `backend/services/metrics_report.py`
**Details:** This file is a module related to Business Logic. Key functions/components include report_window, collect_report_data, build_report_html, build_report_pdf. Main external dependencies are __future__.annotations, html, logging など.
- **Docstring:** [第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。
- **Dependencies (Imports):** __future__.annotations, html, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional, zoneinfo.ZoneInfo, services.i18n_helper.translate, services.metrics_analysis.aggregate_field, services.metrics_analysis.compute_data_quality, services.metrics_analysis.compute_uptime, services.metrics_pdf_renderer.render_report_pdf
- **Classes:** None
- **Functions:** report_window, collect_report_data, build_report_html, build_report_pdf

### `backend/services/metrics_retention.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_retention_cutoff, run_retention_cleanup, retention_cleanup_loop. Main external dependencies are asyncio, datetime.datetime, datetime.timedelta など.
- **Docstring:** [今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。
- **Dependencies (Imports):** asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, core.logging.get_logger, sqlalchemy.delete, sqlalchemy.select, services.app_settings_helper.get_app_setting_int, database.AsyncSessionLocal, models.MinecraftServer, models.PlayerSessionHash, models.ServerMetric
- **Classes:** None
- **Functions:** resolve_retention_cutoff, run_retention_cleanup, retention_cleanup_loop

### `backend/services/metrics_retention_policy.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as RetentionTarget. Key functions/components include normalize_days, retention_cutoff, resolve_raw_retention_days, resolve_rollup_retention_days, plan_raw_retention など. Main external dependencies are __future__.annotations, dataclasses.dataclass, datetime.datetime など.
- **Docstring:** [第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。
- **Dependencies (Imports):** __future__.annotations, dataclasses.dataclass, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Dict, typing.List, typing.Optional
- **Classes:** RetentionTarget
- **Functions:** normalize_days, retention_cutoff, resolve_raw_retention_days, resolve_rollup_retention_days, plan_raw_retention, plan_rollup_retention, describe_targets

### `backend/services/metrics_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as MetricsCollector. Key functions/components include resolve_rcon_config, resolve_jmx_url, __init__, start, stop. Main external dependencies are asyncio, os, sqlite3 など.
- **Docstring:** Metrics Collector - periodically collects server metrics
- **Dependencies (Imports):** asyncio, os, sqlite3, datetime.datetime, datetime.timezone, core.logging.get_logger, sqlalchemy.exc.IntegrityError, services.app_settings_helper.get_app_setting, services.app_settings_helper.get_app_setting_bool, services.app_settings_helper.get_app_setting_int, services.metrics_probe.ERR_PROCESS_MISSING, services.metrics_probe.ERR_PROCESS_NOT_RUNNING, services.metrics_probe.STATUS_FAILED, services.metrics_probe.STATUS_NOT_RUNNING, services.metrics_probe.STATUS_OK, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.STATUS_UNREACHABLE, services.metrics_probe.TPS_NOT_MEASURED, services.metrics_probe.get_probe_for_server, services.metrics_probe.probe_host_metrics, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.probe_jvm_metrics_local, services.metrics_probe.probe_world_size_mb, services.metrics_probe.safe_error_message, services.minecraft.MinecraftManager, services.server_properties.read_rcon_config_from_server, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, models.ServerMetric, database.AsyncSessionLocal, services.player_presence, services.player_presence
- **Classes:** MetricsCollector
- **Functions:** resolve_rcon_config, resolve_jmx_url, __init__, start, stop

### `backend/services/mfa_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include generate_totp_secret, encrypt_secret, provisioning_uri, verify_totp, create_mfa_pending_token など. Main external dependencies are __future__.annotations, logging, datetime.timedelta など.
- **Docstring:** [今回追加] MFA (TOTP) / 再認証サービス。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.timedelta, pyotp, core.config.settings, core.crypto.decrypt_str, core.crypto.encrypt_str, core.security.create_access_token, core.security.create_access_token
- **Classes:** None
- **Functions:** generate_totp_secret, encrypt_secret, provisioning_uri, verify_totp, create_mfa_pending_token, create_reauth_token

### `backend/services/minecraft.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as MinecraftProcess, BedrockProcess, FabricProcess など. Key functions/components include __init__, subscribe, unsubscribe, start, send_command など. Main external dependencies are asyncio, glob, os など.
- **Docstring:** Minecraft Process Management Service
- **Dependencies (Imports):** asyncio, glob, os, platform, re, stat, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, psutil, core.config.settings, core.logging.get_instance_log_path, core.logging.get_logger, core.platform_utils.is_termux, core.platform_utils.process_cpu_percent_safe, services.java_manager.ensure_java, services.launch_command.build_launch_argv, services.launch_command.find_modded_argfile, services.neoforge_version.derive_mc_version, urllib.parse.quote, database.AsyncSessionLocal, models.MinecraftServer, sqlalchemy.select, services.app_settings_helper.get_app_setting_bool
- **Classes:** MinecraftProcess, BedrockProcess, FabricProcess, ForgeProcess, NeoForgeProcess, MinecraftManager
- **Functions:** __init__, subscribe, unsubscribe, start, send_command, get_online_player_names, get_online_player_count, stop, force_kill, get_resource_usage, __init__, start, send_command, stop, start, start, start, get, set, remove, all

### `backend/services/minecraft_control.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ServerControlResult, _ServerShim. Key functions/components include ensure_minecraft_process, perform_server_start, perform_server_stop, perform_server_restart, perform_server_force_stop など. Main external dependencies are __future__.annotations, os, dataclasses.dataclass など.
- **Docstring:** Minecraft サーバー制御の共通ヘルパー
- **Dependencies (Imports):** __future__.annotations, os, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, core.logging.get_logger, models.MinecraftServer, sqlalchemy.select, services.java_manager.resolve_java_for_server, services.launch_command._bedrock_default_exe, services.launch_command.launch_file_exists, services.minecraft.BedrockProcess, services.minecraft.FabricProcess, services.minecraft.ForgeProcess, services.minecraft.MinecraftManager, services.minecraft.MinecraftProcess, services.minecraft.NeoForgeProcess, services.server_properties.sync_server_properties, glob, platform, core.platform_utils.is_termux
- **Classes:** ServerControlResult, _ServerShim
- **Functions:** ensure_minecraft_process, perform_server_start, perform_server_stop, perform_server_restart, perform_server_force_stop, perform_server_force_restart, __init__

### `backend/services/minecraft_save_control.py`
**Details:** This file is a module related to Business Logic. Key functions/components include freeze_world_writes. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, time, contextlib.asynccontextmanager, typing.Any
- **Classes:** None
- **Functions:** freeze_world_writes

### `backend/services/modpack_worker.py`
**Details:** This file is a module related to Business Logic. Key functions/components include run_modpack_install. Main external dependencies are json, logging, os など.
- **Dependencies (Imports):** json, logging, os, shutil, tempfile, zipfile, httpx, database.async_session_maker, models.MinecraftServer, sqlalchemy.select, services.alert_events, services.path_safety.safe_join, services.task_manager.TaskManager, core.config.settings
- **Classes:** None
- **Functions:** run_modpack_install

### `backend/services/neoforge_version.py`
**Details:** This file is a module related to Business Logic. Key functions/components include is_new_scheme, derive_mc_version, mc_version_sort_key. Main external dependencies are __future__.annotations, typing.Optional, typing.Tuple.
- **Docstring:** NeoForge バージョン文字列ハンドリングの専用ヘルパー。
- **Dependencies (Imports):** __future__.annotations, typing.Optional, typing.Tuple
- **Classes:** None
- **Functions:** is_new_scheme, derive_mc_version, mc_version_sort_key

### `backend/services/notification_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as NotificationService. Key functions/components include create, update. Main external dependencies are json, logging, uuid など.
- **Docstring:** 通知サービス。
- **Dependencies (Imports):** json, logging, uuid, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, database.AsyncSessionLocal, models.Notification, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** NotificationService
- **Functions:** create, update

### `backend/services/oauth_client_store.py`
**Details:** This file is a module related to Business Logic. Key functions/components include get_secret, upsert_client, list_clients, delete_client. Main external dependencies are __future__.annotations, logging, typing.Any など.
- **Docstring:** [F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, core.crypto.decrypt_str, core.crypto.encrypt_str, models.OAuthClientSecret, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** get_secret, upsert_client, list_clients, delete_client

### `backend/services/path_safety.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_within, safe_join, validate_archive_members. Main external dependencies are __future__.annotations, pathlib.Path, typing.Iterable など.
- **Docstring:** [F-023] 共通パストラバーサル対策ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, pathlib.Path, typing.Iterable, typing.Union, fastapi.HTTPException
- **Classes:** None
- **Functions:** resolve_within, safe_join, validate_archive_members

### `backend/services/permission_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include is_server_scoped_permission, seed_initial_permissions, seed_system_roles, assign_admin_role_to_admin_users, role_permission_keys など. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** ロール・権限管理サービス。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, typing.Iterable, typing.List, typing.Optional, typing.Set, typing.Tuple, models.GroupMember, models.GroupPermissionGrant, models.GroupRole, models.Permission, models.Role, models.RolePermission, models.RoleServerScope, models.User, models.UserPermissionGrant, models.UserRole, sqlalchemy.delete, sqlalchemy.func, sqlalchemy.or_, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, sqlalchemy.orm.selectinload, models.MinecraftServer
- **Classes:** None
- **Functions:** is_server_scoped_permission, seed_initial_permissions, seed_system_roles, assign_admin_role_to_admin_users, role_permission_keys, group_permission_keys, user_permissions, user_has_permission, user_roles, get_role_or_none, list_roles_with_stats, role_to_dict, validate_permission_keys, replace_role_permissions, is_last_system_admin_role_assignment, role_allowed_server_ids, group_allowed_server_ids, allowed_server_ids, server_scope_allows, user_has_server_permission, role_server_scope_dict, set_role_server_scope, seed_role_server_scopes, seed_server_permissions, seed_feature_permissions, list_active_grants, list_active_group_grants, list_user_grants, get_user_grant_or_none, upsert_user_grant, user_effective_permissions, seed_metrics_read_compatibility, seed_metrics_export_permissions_compatibility, seed_alert_permissions_compatibility

### `backend/services/player_files_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_uuid, add_to_whitelist, remove_from_whitelist, add_ban, remove_ban など. Main external dependencies are __future__.annotations, json, os など.
- **Dependencies (Imports):** __future__.annotations, json, os, shutil, tempfile, pathlib.Path, typing.Any, typing.Optional, httpx
- **Classes:** None
- **Functions:** resolve_uuid, add_to_whitelist, remove_from_whitelist, add_ban, remove_ban, add_op, remove_op

### `backend/services/player_presence.py`
**Details:** This file is a module related to Business Logic. Key functions/components include record_names, unique_count, reset, is_detail_enabled, set_detail_enabled など. Main external dependencies are __future__.annotations, hashlib, logging など.
- **Docstring:** [第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。
- **Dependencies (Imports):** __future__.annotations, hashlib, logging, secrets, threading, time, collections.OrderedDict, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional, typing.Set, typing.Tuple, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession, models.AppSetting, models.AppSetting, models.AppSetting, models.AppSetting, models.PlayerSessionHash
- **Classes:** None
- **Functions:** record_names, unique_count, reset, is_detail_enabled, set_detail_enabled, get_or_create_salt, rotate_salt, get_salt_rotated_at, hash_player_name, record_names_persistent

### `backend/services/privacy_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include retention_policy_document, anonymize_user. Main external dependencies are __future__.annotations, datetime.datetime, datetime.timezone など.
- **Docstring:** [第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。
- **Dependencies (Imports):** __future__.annotations, datetime.datetime, datetime.timezone, typing.Any, typing.Dict, models.UserSession, sqlalchemy.update
- **Classes:** None
- **Functions:** retention_policy_document, anonymize_user

### `backend/services/scheduler_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as SchedulerService. Key functions/components include __init__, start, stop, reload_from_db, run_now など. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** スケジューラサービス本体 (新エンジン版)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, random, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, apscheduler.schedulers.asyncio.AsyncIOScheduler, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.date.DateTrigger, apscheduler.triggers.interval.IntervalTrigger, core.logging.get_logger, services.notification_service.NotificationService, services.scheduler_engine.SchedulerStateTracker, services.scheduler_engine.evaluate_conditions, services.scheduler_engine.normalize_profile_config, services.scheduler_engine.scan_logs_and_record, services.scheduler_engine.legacy_resource_monitor.monitor_legacy_resource_profiles, services.scheduler_engine.runtime_resolver.build_runtime_state, services.scheduler_engine.runtime_resolver.resolve_target_servers, services.scheduler_engine.server_status_bridge.check_server_tag_filter, services.scheduler_engine.server_status_bridge.emit_server_status_change, services.scheduler_engine.task_executor.run_profile_tasks, services.scheduler_engine.timezone_resolver.resolve_tz, database.AsyncSessionLocal, models.MinecraftServer, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select, database.AsyncSessionLocal, services.minecraft.MinecraftManager
- **Classes:** SchedulerService
- **Functions:** __init__, start, stop, reload_from_db, run_now, record_backup_event

### `backend/services/security_notification_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include record_security_event, notify_permission_changed, notify_high_risk_operation, notify_grant_expiring, notify_grant_expired など. Main external dependencies are __future__.annotations, logging, typing.Any など.
- **Docstring:** [今回改修] セキュリティ関連イベントの監査記録サービス。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, database.AsyncSessionLocal, services.audit_service
- **Classes:** None
- **Functions:** record_security_event, notify_permission_changed, notify_high_risk_operation, notify_grant_expiring, notify_grant_expired, notify_sessions_revoked

### `backend/services/server_download.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as InvalidDownloadRequestError, VersionNotFoundError, _ProgressReporter など. Key functions/components include get_server_category, default_jar_filename_for_type, fetch_purpur_versions, fetch_purpur_builds, fetch_papermc_fill_versions など. Main external dependencies are asyncio, io, os など.
- **Dependencies (Imports):** asyncio, io, os, platform, re, stat, xml.etree.ElementTree, zipfile, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, urllib.parse.urlparse, httpx, core.logging.get_logger, core.platform_utils.is_termux, database.AsyncSessionLocal, models.MinecraftServer, services.java_manager.ensure_java, services.neoforge_version.derive_mc_version, services.notification_service.NotificationService, services.path_safety.resolve_within, services.path_safety.validate_archive_members, services.task_manager.TaskManager, services.webhook_guard._check_host_literal_or_none, json, platform, subprocess, sqlalchemy.update, services.server_properties.sync_server_properties
- **Classes:** InvalidDownloadRequestError, VersionNotFoundError, _ProgressReporter, _FakeResp
- **Functions:** get_server_category, default_jar_filename_for_type, fetch_purpur_versions, fetch_purpur_builds, fetch_papermc_fill_versions, fetch_papermc_fill_builds, fetch_paper_versions, fetch_paper_builds, fetch_folia_versions, fetch_folia_builds, fetch_velocity_versions, fetch_velocity_builds, fetch_bungeecord_versions, fetch_youer_versions, fetch_youer_builds, resolve_download_url, extract_filename_from_resolved_url, __init__, emit

### `backend/services/server_import_service.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are __future__.annotations, services.import_engine.archives._normalize_member_name.
- **Docstring:** [インポート刷新 Part 06] 後方互換の再エクスポートモジュール。
- **Dependencies (Imports):** __future__.annotations, services.import_engine.archives._normalize_member_name
- **Classes:** None
- **Functions:** None

### `backend/services/server_notification_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include notify_server_event. Main external dependencies are __future__.annotations, logging, typing.Any など.
- **Docstring:** [今回追加] サーバー関連通知サービス (通知センター表示)。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Dict, typing.Optional, urllib.parse.urlencode, database.AsyncSessionLocal, services.notification_service.NotificationService
- **Classes:** None
- **Functions:** notify_server_event

### `backend/services/server_properties.py`
**Details:** This file is a module related to Business Logic. Key functions/components include read_rcon_config_from_server, motd_property_key, secondary_port_key, read_server_properties_max_players, mc_version_requires_unicode_escape など. Main external dependencies are __future__.annotations, logging, os など.
- **Docstring:** server.properties 同期ヘルパー
- **Dependencies (Imports):** __future__.annotations, logging, os, secrets, typing.Dict, typing.Optional, typing.Tuple, core.crypto.decrypt_str, core.crypto.encrypt_str, re
- **Classes:** None
- **Functions:** read_rcon_config_from_server, motd_property_key, secondary_port_key, read_server_properties_max_players, mc_version_requires_unicode_escape, encode_java_motd_for_properties, normalize_bedrock_server_name, read_server_properties_port, sync_properties_to_db, sync_server_properties, apply_import_properties

### `backend/services/session_registry.py`
**Details:** This file is a module related to Business Logic. Key functions/components include utcnow, register_session, purge_expired_sessions, list_active_sessions, get_session_by_jti など. Main external dependencies are __future__.annotations, ipaddress, logging など.
- **Docstring:** [今回追加] セッションレジストリ (アクティブセッション管理)。
- **Dependencies (Imports):** __future__.annotations, ipaddress, logging, uuid, datetime.datetime, datetime.timedelta, datetime.timezone, typing.List, typing.Optional, typing.Tuple, core.config.settings, models.User, models.UserSession, sqlalchemy.delete, sqlalchemy.select, sqlalchemy.update, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** utcnow, register_session, purge_expired_sessions, list_active_sessions, get_session_by_jti, touch_session, revoke_session, revoke_other_sessions, list_all_active_sessions, admin_revoke_session, revoke_all_sessions, is_session_active

### `backend/services/session_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include utcnow, invalidate_user_sessions, is_token_revoked. Main external dependencies are datetime.datetime, datetime.timezone, models.User など.
- **Docstring:** [今回追加] セッション失効管理サービス。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, models.User, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** utcnow, invalidate_user_sessions, is_token_revoked

### `backend/services/sevenzip.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as SevenZipUnavailable. Key functions/components include create, test, list_entries, extract. Main external dependencies are __future__.annotations, shutil, subprocess など.
- **Docstring:** 7z backend with a Termux-safe external-command implementation.
- **Dependencies (Imports):** __future__.annotations, shutil, subprocess, pathlib.Path, typing.Iterable, core.platform_utils.is_termux, services.path_safety.validate_archive_members, py7zr
- **Classes:** SevenZipUnavailable
- **Functions:** create, test, list_entries, extract

### `backend/services/sftp_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as SectorTailSFTPServer, SectorTailSSHServer, SFTPService など. Key functions/components include sftp_status, restart_sftp, __init__, __init__, connection_made など. Main external dependencies are fastapi.APIRouter, fastapi.Request, logging など.
- **Dependencies (Imports):** fastapi.APIRouter, fastapi.Request, logging, os, datetime.datetime, datetime.timezone, typing.Optional, asyncssh, core.config.settings, core.dependencies.AdminUser
- **Classes:** SectorTailSFTPServer, SectorTailSSHServer, SFTPService, _Handler
- **Functions:** sftp_status, restart_sftp, __init__, __init__, connection_made, connection_lost, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, session_requested, server_requested, __init__, start, restart, stop, status, __init__, connection_made, password_auth_supported, kbdint_auth_supported, validate_password, get_kbdint_challenge, validate_kbdint_response, sftp_factory

### `backend/services/storage_adapters.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BaseStorageAdapter など.
- **Docstring:** 後方互換のための再エクスポート。
- **Dependencies (Imports):** services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BaseStorageAdapter, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.RemoteEntry, services.storage.UploadResult, services.storage.ValidationResult, services.storage.resolve_adapter
- **Classes:** None
- **Functions:** None

### `backend/services/storage_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as StorageService. Key functions/components include normalize_targets, to_storage_json, public_view, search_entries, test_connection など. Main external dependencies are __future__.annotations, fnmatch, json など.
- **Docstring:** StorageService — 保存先設定の正規化、直列アップロード、UI 連携 API。
- **Dependencies (Imports):** __future__.annotations, fnmatch, json, logging, time, uuid, typing.Any, typing.Dict, typing.List, core.crypto.decrypt_dict, core.crypto.encrypt_dict, services.storage.ADAPTERS, services.storage.SUPPORTED_TYPES, services.storage.BrowseResult, services.storage.ConnectionTestResult, services.storage.UploadResult, services.storage.resolve_adapter
- **Classes:** StorageService
- **Functions:** normalize_targets, to_storage_json, public_view, search_entries, test_connection, browse, single_upload, upload_serial, upload

### `backend/services/task_manager.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as BgTask, TaskManager. Key functions/components include resolve_detail_key, create, update, done, error など. Main external dependencies are uuid, dataclasses.dataclass, dataclasses.field など.
- **Docstring:** バックグラウンドタスク進捗管理サービス
- **Dependencies (Imports):** uuid, dataclasses.dataclass, dataclasses.field, datetime.datetime, datetime.timezone, typing.Dict, typing.List, typing.Optional
- **Classes:** BgTask, TaskManager
- **Functions:** resolve_detail_key, create, update, done, error, get, list_all

### `backend/services/transfer_service.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as TransferItemResult, TransferJobResult. Key functions/components include format_bytes, detect_conflicts, execute_transfer_job, success. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** サーバー間転送エンジン (バックグラウンド実行用)。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, shutil, time, dataclasses.dataclass, dataclasses.field, urllib.parse.quote, sqlalchemy.ext.asyncio.AsyncSession, services.file_service, services.notification_service.NotificationService
- **Classes:** TransferItemResult, TransferJobResult
- **Functions:** format_bytes, detect_conflicts, execute_transfer_job, success

### `backend/services/user_service.py`
**Details:** This file is a module related to Business Logic. Key functions/components include effective_rank, is_admin, is_superuser_admin, can_edit, can_manage_lower_level など. Main external dependencies are re, models.User, sqlalchemy.func など.
- **Docstring:** [今回追加] ユーザー管理共通サービス。
- **Dependencies (Imports):** re, models.User, sqlalchemy.func, sqlalchemy.select, sqlalchemy.ext.asyncio.AsyncSession
- **Classes:** None
- **Functions:** effective_rank, is_admin, is_superuser_admin, can_edit, can_manage_lower_level, count_admins, is_last_active_admin, can_delete, can_disable, can_change_role, validate_permission_level, validate_password_strength

### `backend/services/webhook_guard.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_host_ips, validate_webhook_url. Main external dependencies are __future__.annotations, asyncio, ipaddress など.
- **Docstring:** [第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。
- **Dependencies (Imports):** __future__.annotations, asyncio, ipaddress, logging, socket, typing.Optional, typing.Tuple, urllib.parse.urlparse
- **Classes:** None
- **Functions:** resolve_host_ips, validate_webhook_url

### `backend/services/import_engine/__init__.py`
**Details:** This file is a module related to Business Logic.
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions:** None

### `backend/services/import_engine/archives.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ExtractLimits, ExtractReport, ExtractTooLarge など. Key functions/components include default_limits, detect_archive_format, extract_archive, __init__. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, os, stat, tarfile, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.config.settings, core.platform_utils.is_termux, services.sevenzip, services.import_engine.safety.classify_member, py7zr
- **Classes:** ExtractLimits, ExtractReport, ExtractTooLarge, ArchiveInvalid
- **Functions:** default_limits, detect_archive_format, extract_archive, __init__

### `backend/services/import_engine/flatten.py`
**Details:** This file is a module related to Business Logic. Key functions/components include maybe_flatten. Main external dependencies are __future__.annotations, logging, shutil など.
- **Docstring:** [今回追加: インポート刷新 Part 04] ルート平坦化。
- **Dependencies (Imports):** __future__.annotations, logging, shutil, pathlib.Path
- **Classes:** None
- **Functions:** maybe_flatten

### `backend/services/import_engine/minecraft_detect.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as DetectResult. Key functions/components include detect_server. Main external dependencies are __future__.annotations, json, re など.
- **Docstring:** [今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。
- **Dependencies (Imports):** __future__.annotations, json, re, zipfile, pathlib.Path, typing.NamedTuple, typing.Optional, core.logging.get_logger
- **Classes:** DetectResult
- **Functions:** detect_server

### `backend/services/import_engine/os_fixups.py`
**Details:** This file is a module related to Business Logic. Key functions/components include load_executable_allowlist, apply_os_fixups. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** [今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。
- **Dependencies (Imports):** __future__.annotations, json, logging, os, pathlib.Path, core.config.settings, core.platform_utils.is_windows, services.import_engine.safety.sanitize_windows_name
- **Classes:** None
- **Functions:** load_executable_allowlist, apply_os_fixups

### `backend/services/import_engine/safety.py`
**Details:** This file is a module related to Business Logic. Key functions/components include classify_member, is_safe_link_target, sanitize_windows_name. Main external dependencies are __future__.annotations, posixpath, re.
- **Docstring:** [今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。
- **Dependencies (Imports):** __future__.annotations, posixpath, re
- **Classes:** None
- **Functions:** classify_member, is_safe_link_target, sanitize_windows_name

### `backend/services/scheduler_engine/__init__.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are condition_eval.evaluate_conditions, cron_utils.build_cron_from_fields, cron_utils.next_runs_for_schedule など.
- **Docstring:** Sector-Tail スケジューラ拡張エンジン
- **Dependencies (Imports):** .task_handler_discord, .task_handler_io, .task_handler_schedule, .task_handler_wait, condition_eval.evaluate_conditions, cron_utils.build_cron_from_fields, cron_utils.next_runs_for_schedule, cron_utils.parse_cron_to_fields, cron_utils.validate_cron, describe.describe_conditions, describe.describe_execution_control, describe.describe_schedule, discord_templates.DISCORD_TEMPLATES, discord_templates.get_discord_template, log_event_bridge.reset_log_index, log_event_bridge.scan_logs_and_record, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, normalize.normalize_profile_config, normalize.serialize_profile_config, state_tracker.SchedulerStateTracker, task_definitions.ALL_TASKS, task_definitions.TASK_CATEGORIES, task_definitions.get_all_tasks, task_definitions.get_task_categories, task_definitions.get_task_definition, task_definitions.is_task_dangerous, task_definitions.secret_fields_for, task_definitions.task_handler_id, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_handlers.get_handler, task_handlers.register, task_normalize.DEFAULT_META, task_normalize.TASK_TYPE_ALIASES, task_normalize.is_sensitive_key, task_normalize.mask_task_for_log, task_normalize.mask_tasks_for_log, task_normalize.normalize_task, task_normalize.normalize_task_list, task_normalize.parse_tasks_field, task_normalize.validate_task, task_normalize.visible_params, tz_utils.DEFAULT_TIMEZONE, tz_utils.get_app_timezone, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/comparison.py`
**Details:** This file is a module related to Business Logic. Key functions/components include to_number, compare. Main external dependencies are __future__.annotations, logging, re など.
- **Docstring:** 比較演算子の実装。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any
- **Classes:** None
- **Functions:** to_number, compare

### `backend/services/scheduler_engine/condition_eval.py`
**Details:** This file is a module related to Business Logic. Key functions/components include evaluate_conditions. Main external dependencies are __future__.annotations, logging, re など.
- **Docstring:** 条件評価エンジン本体。
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any, comparison.compare, comparison.to_number, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, state_tracker.SchedulerStateTracker, datetime.datetime, datetime.timezone, datetime.datetime, datetime.timezone
- **Classes:** None
- **Functions:** evaluate_conditions

### `backend/services/scheduler_engine/cron_utils.py`
**Details:** This file is a module related to Business Logic. Key functions/components include validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** Cron 式の検証 / 解析 / 次回実行予定算出。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timedelta, datetime.timezone, typing.Any, typing.Optional, croniter.croniter, apscheduler.triggers.cron.CronTrigger, apscheduler.triggers.cron.CronTrigger
- **Classes:** None
- **Functions:** validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields

### `backend/services/scheduler_engine/definitions.py`
**Details:** This file is a module related to Business Logic. Key functions/components include is_obsolete_condition, get_definitions. Main external dependencies are __future__.annotations.
- **Docstring:** トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。
- **Dependencies (Imports):** __future__.annotations
- **Classes:** None
- **Functions:** is_obsolete_condition, get_definitions

### `backend/services/scheduler_engine/describe.py`
**Details:** This file is a module related to Business Logic. Key functions/components include describe_schedule, describe_conditions, describe_execution_control. Main external dependencies are __future__.annotations, typing.Any, models.ConditionGroup など.
- **Docstring:** スケジュール / 条件 / 実行制御 を自然言語化するロジック。
- **Dependencies (Imports):** __future__.annotations, typing.Any, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.ScheduleSpec
- **Classes:** None
- **Functions:** describe_schedule, describe_conditions, describe_execution_control

### `backend/services/scheduler_engine/discord_templates.py`
**Details:** This file is a module related to Business Logic. Key functions/components include get_discord_template. Main external dependencies are __future__.annotations, typing.Any.
- **Docstring:** Discord 送信テンプレート (第3回追加)。
- **Dependencies (Imports):** __future__.annotations, typing.Any
- **Classes:** None
- **Functions:** get_discord_template

### `backend/services/scheduler_engine/legacy_resource_monitor.py`
**Details:** This file is a module related to Business Logic. Key functions/components include monitor_legacy_resource_profiles. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** 条件駆動プロファイルの発火ループ。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Awaitable, typing.Callable, condition_eval.evaluate_conditions, normalize.normalize_profile_config, runtime_resolver.build_runtime_state, state_tracker.SchedulerStateTracker, database.AsyncSessionLocal, models.SchedulerProfile, sqlalchemy.select
- **Classes:** None
- **Functions:** monitor_legacy_resource_profiles

### `backend/services/scheduler_engine/log_event_bridge.py`
**Details:** This file is a module related to Business Logic. Key functions/components include scan_logs_and_record, reset_log_index, get_external_event_kind. Main external dependencies are __future__.annotations, logging, re など.
- **Docstring:** Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして
- **Dependencies (Imports):** __future__.annotations, logging, re, typing.Any, state_tracker.SchedulerStateTracker
- **Classes:** None
- **Functions:** scan_logs_and_record, reset_log_index, get_external_event_kind

### `backend/services/scheduler_engine/models.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as ScheduleSpec, ConditionLeaf, ConditionGroup など. Key functions/components include to_dict, to_dict, to_dict, to_dict, to_dict など. Main external dependencies are __future__.annotations, dataclasses.dataclass, dataclasses.field など.
- **Docstring:** スケジューラ拡張のデータモデル。
- **Dependencies (Imports):** __future__.annotations, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Optional
- **Classes:** ScheduleSpec, ConditionLeaf, ConditionGroup, ExecutionControl, TargetSelector, NormalizedProfile
- **Functions:** to_dict, to_dict, to_dict, to_dict, to_dict, to_dict

### `backend/services/scheduler_engine/normalize.py`
**Details:** This file is a module related to Business Logic. Key functions/components include normalize_profile_config, serialize_profile_config. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** 旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, definitions.is_obsolete_condition, models.ConditionGroup, models.ConditionLeaf, models.ExecutionControl, models.NormalizedProfile, models.ScheduleSpec, models.TargetSelector
- **Classes:** None
- **Functions:** normalize_profile_config, serialize_profile_config

### `backend/services/scheduler_engine/runtime_resolver.py`
**Details:** This file is a module related to Business Logic. Key functions/components include build_runtime_state, resolve_target_servers. Main external dependencies are __future__.annotations, logging, os など.
- **Docstring:** 評価エンジンに渡す runtime 情報を組み立てるヘルパー。
- **Dependencies (Imports):** __future__.annotations, logging, os, re, time, typing.Any, typing.Optional, core.platform_utils.cpu_percent_safe, core.platform_utils.is_termux, core.platform_utils.psutil_disk_root, core.platform_utils.termux_disk_usage, core.platform_utils.termux_memory_info, core.platform_utils.is_termux, core.platform_utils.is_termux, psutil, time, psutil, psutil, psutil, server_status_bridge.server_tags, psutil, services.minecraft.MinecraftManager
- **Classes:** None
- **Functions:** build_runtime_state, resolve_target_servers

### `backend/services/scheduler_engine/server_status_bridge.py`
**Details:** This file is a module related to Business Logic. Key functions/components include emit_server_status_change, server_tags, check_server_tag_filter, collect_all_known_tags. Main external dependencies are __future__.annotations, logging, typing.Iterable など.
- **Docstring:** SchedulerService から呼び出される、サーバープロセスの状態遷移検出と
- **Dependencies (Imports):** __future__.annotations, logging, typing.Iterable, typing.Optional, state_tracker.SchedulerStateTracker
- **Classes:** None
- **Functions:** emit_server_status_change, server_tags, check_server_tag_filter, collect_all_known_tags

### `backend/services/scheduler_engine/state_tracker.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as SchedulerStateTracker. Key functions/components include __init__, instance, update_continuous, get_continuous, record_event など. Main external dependencies are __future__.annotations, collections.defaultdict, collections.deque など.
- **Docstring:** スケジューラの単発イベント / 継続状態を覚えるインメモリトラッカー。
- **Dependencies (Imports):** __future__.annotations, collections.defaultdict, collections.deque, datetime.datetime, datetime.timezone, typing.Any, typing.Deque, typing.Optional
- **Classes:** SchedulerStateTracker
- **Functions:** __init__, instance, update_continuous, get_continuous, record_event, event_count_within, last_event_at, mark_run, runs_within, cooldown_active, acquire_exclusive, release_exclusive, push_external_event, list_external_events

### `backend/services/scheduler_engine/task_definitions.py`
**Details:** This file is a module related to Business Logic. Key functions/components include get_task_definition, get_task_categories, get_all_tasks, secret_fields_for, is_task_dangerous など. Main external dependencies are __future__.annotations, typing.Any.
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク分類 / タスク定義の中央データ。
- **Dependencies (Imports):** __future__.annotations, typing.Any
- **Classes:** None
- **Functions:** get_task_definition, get_task_categories, get_all_tasks, secret_fields_for, is_task_dangerous, task_handler_id

### `backend/services/scheduler_engine/task_executor.py`
**Details:** This file is a module related to Business Logic. Key functions/components include run_profile_tasks. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** スケジューラの「タスク」実行パイプライン (第2回拡張版)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, typing.Any, typing.Optional, services.notification_service.NotificationService, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.run_task, task_normalize.mask_task_for_log, task_normalize.parse_tasks_field, task_normalize.task_summary_for_log, task_normalize.validate_task, task_normalize.visible_params, task_normalize._DISCORD_WEBHOOK_URL_RE, task_normalize.is_sensitive_key
- **Classes:** None
- **Functions:** run_profile_tasks

### `backend/services/scheduler_engine/task_handler_discord.py`
**Details:** This file is a module related to Business Logic. Key functions/components include on_ready. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — Discord 送信タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, json, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, httpx, core.crypto.decrypt_str, models.DiscordCredentialSet, sqlalchemy.select, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, asyncio, discord, discord.Embed
- **Classes:** None
- **Functions:** on_ready

### `backend/services/scheduler_engine/task_handler_io.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, json, logging, typing.Any, typing.Optional, httpx, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, task_normalize.MASK, task_normalize.is_sensitive_key, services.notification_service.NotificationService
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handler_schedule.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are __future__.annotations, logging, typing.Any など.
- **Docstring:** スケジューラ「タスク」タブ拡張 第3回 — スケジュール制御タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, logging, typing.Any, typing.Optional, models.SchedulerProfile, sqlalchemy.select, sqlalchemy.update, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, main.app, services.scheduler_service
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handler_wait.py`
**Details:** This file is a module related to Business Logic. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — 待機 (wait) タスクの実行ハンドラ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, datetime.datetime, datetime.timedelta, typing.Any, task_handlers.TaskExecContext, task_handlers.TaskExecResult, task_handlers.register, tz_utils.now_in, tz_utils.parse_local_datetime, tz_utils.resolve_task_timezone, tz_utils.resolve_zoneinfo
- **Classes:** None
- **Functions:** None

### `backend/services/scheduler_engine/task_handlers.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as TaskExecContext, TaskExecResult. Key functions/components include register, get_handler, run_task, task_type, params など. Main external dependencies are __future__.annotations, asyncio, logging など.
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク実行ハンドラのレジストリ。
- **Dependencies (Imports):** __future__.annotations, asyncio, logging, shlex, dataclasses.dataclass, dataclasses.field, typing.Any, typing.Awaitable, typing.Callable, typing.Optional, services.minecraft.MinecraftManager, services.minecraft_control.perform_server_start, services.minecraft_control.perform_server_stop, services.minecraft_control.perform_server_restart, services.minecraft_control.perform_server_force_stop, services.minecraft_control.perform_server_force_restart, models.BackupProfile, models.MinecraftServer, sqlalchemy.select, services.backup_service, services.notification_service.NotificationService, models.MinecraftServer, sqlalchemy.select
- **Classes:** TaskExecContext, TaskExecResult
- **Functions:** register, get_handler, run_task, task_type, params, server_id, deco

### `backend/services/scheduler_engine/task_normalize.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_task_type, normalize_task, normalize_task_list, parse_tasks_field, is_sensitive_key など. Main external dependencies are __future__.annotations, json, logging など.
- **Docstring:** スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。
- **Dependencies (Imports):** __future__.annotations, json, logging, re, typing.Any, typing.Iterable, task_definitions.get_task_definition, task_definitions.secret_fields_for
- **Classes:** None
- **Functions:** resolve_task_type, normalize_task, normalize_task_list, parse_tasks_field, is_sensitive_key, mask_task_for_log, mask_tasks_for_log, task_summary_for_log, visible_params, validate_task

### `backend/services/scheduler_engine/timezone_resolver.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_tz, localize_tz, now_in_tz. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, zoneinfo.ZoneInfo, pytz
- **Classes:** None
- **Functions:** resolve_tz, localize_tz, now_in_tz

### `backend/services/scheduler_engine/tz_utils.py`
**Details:** This file is a module related to Business Logic. Key functions/components include get_app_timezone, resolve_zoneinfo, now_in, parse_local_datetime, resolve_task_timezone. Main external dependencies are __future__.annotations, logging, datetime.datetime など.
- **Docstring:** スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。
- **Dependencies (Imports):** __future__.annotations, logging, datetime.datetime, datetime.timezone, typing.Any, typing.Optional, services.scheduler_engine.timezone_resolver.localize_tz, services.scheduler_engine.timezone_resolver.now_in_tz, services.scheduler_engine.timezone_resolver.resolve_tz, models.AppSetting, sqlalchemy.select
- **Classes:** None
- **Functions:** get_app_timezone, resolve_zoneinfo, now_in, parse_local_datetime, resolve_task_timezone

### `backend/services/storage/__init__.py`
**Details:** This file is a module related to Business Logic. Key functions/components include resolve_adapter. Main external dependencies are services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult など.
- **Docstring:** 保存先アダプタレジストリ。
- **Dependencies (Imports):** services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult, services.storage.cloud.DriveStorageAdapter, services.storage.cloud.DropboxStorageAdapter, services.storage.cloud.OneDriveStorageAdapter, services.storage.cloud.S3StorageAdapter, services.storage.local.LocalStorageAdapter, services.storage.remote.FtpsStorageAdapter, services.storage.remote.FtpStorageAdapter, services.storage.remote.SftpStorageAdapter, services.storage.remote.SmbStorageAdapter
- **Classes:** None
- **Functions:** resolve_adapter

### `backend/services/storage/base.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as UploadResult, ConnectionTestResult, RemoteEntry など. Key functions/components include to_dict, to_dict, to_dict, to_dict, __init__ など. Main external dependencies are __future__.annotations, json, tempfile など.
- **Docstring:** 保存先アダプタの共通基底と共通データ構造。
- **Dependencies (Imports):** __future__.annotations, json, tempfile, abc.ABC, abc.abstractmethod, dataclasses.asdict, dataclasses.dataclass, dataclasses.field, pathlib.Path, typing.Any, time, services.storage_service._decrypt_credentials
- **Classes:** UploadResult, ConnectionTestResult, RemoteEntry, BrowseResult, ValidationResult, BaseStorageAdapter
- **Functions:** to_dict, to_dict, to_dict, to_dict, __init__, upload_file, upload_temp_file, list_directory, test_connection, refresh_auth, validate_config, copy_checksum_manifest

### `backend/services/storage/cloud.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as S3StorageAdapter, DriveStorageAdapter, OneDriveStorageAdapter など. Key functions/components include test_connection, list_directory, upload_file, upload_temp_file, refresh_auth など. Main external dependencies are __future__.annotations, asyncio, json など.
- **Docstring:** クラウド系の保存先アダプタ (S3 互換 / Google Drive / OneDrive / Dropbox)。
- **Dependencies (Imports):** __future__.annotations, asyncio, json, logging, mimetypes, os, posixpath, re, time, pathlib.Path, typing.Any, urllib.parse.quote, httpx, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, boto3, boto3.s3.transfer.TransferConfig, datetime.datetime
- **Classes:** S3StorageAdapter, DriveStorageAdapter, OneDriveStorageAdapter, DropboxStorageAdapter
- **Functions:** test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file, refresh_auth, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/local.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as LocalStorageAdapter. Key functions/components include validate_config, test_connection, list_directory, upload_file, upload_temp_file. Main external dependencies are __future__.annotations, os, shutil など.
- **Docstring:** Local Disk 保存先アダプタ。
- **Dependencies (Imports):** __future__.annotations, os, shutil, time, pathlib.Path, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, services.storage.base.ValidationResult
- **Classes:** LocalStorageAdapter
- **Functions:** validate_config, test_connection, list_directory, upload_file, upload_temp_file

### `backend/services/storage/remote.py`
**Details:** This file is a module related to Business Logic. It defines main classes such as FtpStorageAdapter, _ImplicitFTPTLS, FtpsStorageAdapter など. Key functions/components include connect, test_connection, list_directory, store_binary, upload_file など. Main external dependencies are __future__.annotations, asyncio, os など.
- **Docstring:** ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。
- **Dependencies (Imports):** __future__.annotations, asyncio, os, ssl, stat, time, ftplib.FTP, ftplib.FTP_TLS, typing.Any, services.storage.base.BaseStorageAdapter, services.storage.base.BrowseResult, services.storage.base.ConnectionTestResult, services.storage.base.RemoteEntry, services.storage.base.UploadResult, asyncssh, smbclient, smbclient, asyncssh, smbclient, smbclient
- **Classes:** FtpStorageAdapter, _ImplicitFTPTLS, FtpsStorageAdapter, SftpStorageAdapter, SmbStorageAdapter
- **Functions:** connect, test_connection, list_directory, store_binary, upload_file, upload_temp_file, __init__, sock, sock, test_connection, list_directory, upload_file, upload_temp_file, test_connection, list_directory, write_remote, upload_file, upload_temp_file

### `backend/tests/conftest.py`
**Details:** This file is a module related to Backend. Main external dependencies are os, sys.
- **Docstring:** [今回追加] バックエンドテスト共通設定。
- **Dependencies (Imports):** os, sys
- **Classes:** None
- **Functions:** None

### `backend/tests/test_alerts_phase2.py`
**Details:** This file is a module related to Backend. Key functions/components include test_compare_boundaries, test_threshold_boundary_exact_fires, test_missing_sample_is_not_normal, test_last_sample_missing_does_not_fire_or_recover, test_stopped_server_is_not_evaluated_as_normal など. Main external dependencies are datetime.datetime, datetime.timezone, types.SimpleNamespace など.
- **Docstring:** [第4回追加: 監査 Phase2 / 改修10] アラート基盤の回帰テスト。
- **Dependencies (Imports):** datetime.datetime, datetime.timezone, types.SimpleNamespace, services.alert_engine.EVAL_MISSING, services.alert_engine.EVAL_NO_DATA, services.alert_engine.EVAL_NOT_MEASURED, services.alert_engine.EVAL_NOT_RUNNING, services.alert_engine.EVAL_OK, services.alert_engine.compare, services.alert_engine.default_recover_threshold, services.alert_engine.evaluate_samples, services.alert_events._is_duplicate, services.alert_events._last_emitted, services.alert_notify._FALLBACK_TEMPLATES, services.alert_notify.mask_url, services.alert_service.is_valid_transition, services.alert_service.parse_rule_action, services.alert_service.parse_rule_channels, services.alert_service.schedule_allows, services.audit_service.sanitize_detail, json
- **Classes:** None
- **Functions:** test_compare_boundaries, test_threshold_boundary_exact_fires, test_missing_sample_is_not_normal, test_last_sample_missing_does_not_fire_or_recover, test_stopped_server_is_not_evaluated_as_normal, test_not_measured_tps_is_explicit, test_no_data_is_explicit, test_duration_requires_continuous_breach, test_normal_value_breaks_breach_chain, test_hysteresis_separates_fire_and_recover, test_schedule_window_utc_minutes, test_schedule_overnight_window, test_schedule_weekday_filter, test_schedule_disabled_or_invalid_is_open, test_incident_status_transitions, test_event_dedup_window, test_mask_url_hides_credentials_and_path, test_audit_sanitize_masks_secrets, test_notification_templates_contain_no_secrets, test_parse_rule_channels_drops_unknown, test_parse_rule_action_whitelist, test_collection_delay_maps_to_duration_ms, test_statistical_anomaly_zscore_evaluation, test_statistical_anomaly_spike_evaluation, test_statistical_anomaly_missing_and_stopped_handling, is_nav_item_active, test_sidebar_active_path_matching

### `backend/tests/test_app_info.py`
**Details:** This file is a module related to Backend. Key functions/components include test_app_info_constants, test_app_info_pydantic_schema_validation, test_load_app_info_utf8_bom, test_load_app_info_missing_file, test_load_app_info_invalid_json など. Main external dependencies are json, pathlib.Path, pytest など.
- **Docstring:** [SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。
- **Dependencies (Imports):** json, pathlib.Path, pytest, backend.core.config, backend.core.config.APP_INFO, backend.core.config.APP_NAME, backend.core.config.APP_VERSION, backend.core.config.AppInfoConfig, backend.core.config._load_app_info
- **Classes:** None
- **Functions:** test_app_info_constants, test_app_info_pydantic_schema_validation, test_load_app_info_utf8_bom, test_load_app_info_missing_file, test_load_app_info_invalid_json, test_load_app_info_missing_required_key

### `backend/tests/test_final_hardening.py`
**Details:** This file is a module related to Backend. It defines main classes such as _StubUser, _StubDB, _U. Key functions/components include test_zero_days_means_keep_forever, test_retention_cutoff_boundary, test_normalize_days_invalid_and_negative, test_resolve_raw_retention_prefers_server, test_resolve_rollup_retention_defaults など. Main external dependencies are __future__.annotations, asyncio, datetime.datetime など.
- **Docstring:** [第6回追加: 指示6] 最終品質仕上げの回帰テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, datetime.datetime, datetime.timedelta, datetime.timezone, services.metrics_retention_policy, services.privacy_service, services.webhook_guard, services.export_limiter.ExportConcurrencyLimiter, services.metrics_permissions.filter_metrics_readable
- **Classes:** _StubUser, _StubDB, _U
- **Functions:** test_zero_days_means_keep_forever, test_retention_cutoff_boundary, test_normalize_days_invalid_and_negative, test_resolve_raw_retention_prefers_server, test_resolve_rollup_retention_defaults, test_describe_targets_unlimited, test_webhook_rejects_private_ips, test_webhook_rejects_bad_scheme_and_userinfo, test_webhook_accepts_public_ip_literal, test_webhook_dns_name_allowed_without_resolution, test_export_limiter_enforces_cap, test_export_limiter_no_negative_on_double_release, test_export_limiter_min_limit_is_one, test_privacy_policy_document_values, test_anonymize_user_is_idempotent, test_filter_metrics_readable_admin_passthrough, execute

### `backend/tests/test_import_commit_gc.py`
**Details:** This file is a module related to Backend. Key functions/components include svc_ctx, app_ctx, test_commit_after_complete_dispatches_once, test_commit_during_upload_auto_dispatches_on_complete, test_commit_before_any_upload_waits_then_dispatches など. Main external dependencies are asyncio, hashlib, json など.
- **Docstring:** [今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。
- **Dependencies (Imports):** asyncio, hashlib, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, core.ids.new_uuid7, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.ImportTask, models.Notification, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_phase4_worker, services.import_session_service, sqlalchemy.select, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **Classes:** None
- **Functions:** svc_ctx, app_ctx, test_commit_after_complete_dispatches_once, test_commit_during_upload_auto_dispatches_on_complete, test_commit_before_any_upload_waits_then_dispatches, test_commit_waits_when_not_requested, test_commit_rejected_in_terminal_state, test_commit_other_user_404, test_recover_resumes_only_persisted_phase4, test_recover_completes_interrupted_cancelling, test_recover_is_idempotent, test_gc_marks_stale_upload_interrupted, test_gc_skips_session_with_active_heartbeat, test_gc_expires_old_interrupted_and_deletes_staging, test_gc_completed_retention_logical_delete, test_gc_cleans_failed_and_cancelled_staging, test_gc_is_idempotent, test_progress_upload_weight_and_phase_percent, test_progress_completed_is_100, test_progress_terminal_states_are_zero, test_progress_phase4_uses_import_task, test_progress_local_weights, test_progress_speed_eta_moving_average, test_progress_speed_none_for_phase4, test_notify_completed_and_failed

### `backend/tests/test_import_foundation.py`
**Details:** This file is a module related to Backend. Key functions/components include test_new_uuid7_format_and_version, test_new_uuid7_monotonic, test_new_uuid7_timestamp_is_unix_ms, test_import_tables_created_and_pragma, test_verify_import_tables_missing_columns_raise など. Main external dependencies are asyncio, os, sys など.
- **Docstring:** [今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。
- **Dependencies (Imports):** asyncio, os, sys, uuid, core.ids.new_uuid7, core.ids.new_uuid7, time, core.ids.new_uuid7, models, database._IMPORT_REQUIRED_COLUMNS, database.Base, database._set_sqlite_pragma, database._verify_import_tables, sqlalchemy.event, sqlalchemy.ext.asyncio.create_async_engine, database._verify_import_tables, sqlalchemy.ext.asyncio.create_async_engine, core.config.settings, core.config.Settings
- **Classes:** None
- **Functions:** test_new_uuid7_format_and_version, test_new_uuid7_monotonic, test_new_uuid7_timestamp_is_unix_ms, test_import_tables_created_and_pragma, test_verify_import_tables_missing_columns_raise, test_settings_import_defaults, test_settings_import_env_override

### `backend/tests/test_import_legacy_removed.py`
**Details:** This file is a module related to Backend. Key functions/components include client, test_legacy_import_endpoints_return_410, test_legacy_removed_i18n_key_exists_in_both_languages. Main external dependencies are os, sys, pytest など.
- **Docstring:** [インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。
- **Dependencies (Imports):** os, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, json
- **Classes:** None
- **Functions:** client, test_legacy_import_endpoints_return_410, test_legacy_removed_i18n_key_exists_in_both_languages

### `backend/tests/test_import_local.py`
**Details:** This file is a module related to Backend. Key functions/components include app_ctx, test_list_local_directories_returns_unmanaged_dirs_sorted, test_list_local_directories_excludes_registered_servers, test_list_local_directories_includes_orphaned_directory_after_db_delete, test_list_local_directories_excludes_symlinks_pointing_outside など. Main external dependencies are asyncio, os, sys など.
- **Docstring:** [今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。
- **Dependencies (Imports):** asyncio, os, sys, pathlib.Path, pytest, fastapi.FastAPI, fastapi.HTTPException, httpx.ASGITransport, httpx.AsyncClient, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, models, core.config.settings, database.Base, database.get_db, models.AuditLog, models.ImportSession, models.ImportTask, models.MinecraftServer, models.User, routers.import_local, routers.import_local._REQUIRE_CREATE
- **Classes:** None
- **Functions:** app_ctx, test_list_local_directories_returns_unmanaged_dirs_sorted, test_list_local_directories_excludes_registered_servers, test_list_local_directories_includes_orphaned_directory_after_db_delete, test_list_local_directories_excludes_symlinks_pointing_outside, test_list_local_directories_requires_permission, test_import_local_rejects_path_traversal

### `backend/tests/test_import_phase4.py`
**Details:** This file is a module related to Backend. Key functions/components include app_ctx, test_classify_member_skip_rules, test_sanitize_windows_name, test_maybe_flatten, test_apply_import_properties など. Main external dependencies are asyncio, hashlib, io など.
- **Docstring:** [今回追加: インポート刷新 Part 04] Phase 4 コア + ローカル登録のテスト。
- **Dependencies (Imports):** asyncio, hashlib, io, json, os, stat, sys, tarfile, zipfile, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.MinecraftServer, models.User, routers.import_local, routers.import_sessions, services.import_session_service, services.import_engine.archives, services.import_engine.flatten, services.import_engine.minecraft_detect, services.import_engine.os_fixups, services.import_engine.safety, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, services.server_properties, io, zipfile, sqlalchemy.select, sqlalchemy.select
- **Classes:** None
- **Functions:** app_ctx, test_classify_member_skip_rules, test_sanitize_windows_name, test_maybe_flatten, test_apply_import_properties, test_os_fixups_unix, test_os_fixups_windows, test_load_executable_allowlist, test_detect_archive_format, test_extract_all_formats, test_zip_skip_unsafe_entries, test_tar_skip_special_and_symlink, test_extract_limits_enforced, test_detect_server, test_phase4_archive_end_to_end, test_phase4_eula_not_accepted, test_phase4_unsafe_zip_skips_and_warns, test_phase4_unsupported_archive_fails, test_local_directory_register, test_local_orphan_register, test_local_orphan_out_of_root_rejected, test_local_running_directory_rejected, test_local_name_in_use_rejected

### `backend/tests/test_import_sessions_api.py`
**Details:** This file is a module related to Backend. Key functions/components include app_ctx, test_create_archive_session, test_create_folder_session_suggested_name, test_create_persists_row_and_audit, test_create_rejects_invalid_type など. Main external dependencies are asyncio, os, sys など.
- **Docstring:** [今回追加: インポート刷新 Part 02] セッション管理 API テスト。
- **Dependencies (Imports):** asyncio, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine, uuid, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select, sqlalchemy.select
- **Classes:** None
- **Functions:** app_ctx, test_create_archive_session, test_create_folder_session_suggested_name, test_create_persists_row_and_audit, test_create_rejects_invalid_type, test_create_storage_exhausted, test_get_owner_ok, test_get_other_user_404, test_get_admin_ok, test_patch_rename_ok_and_audit, test_patch_name_conflict_409, test_patch_port_conflict_409, test_patch_port_ok_and_audit, test_patch_rejected_in_terminal_state, test_list_paging, test_list_only_own_for_non_admin, test_delete_idempotent_and_releases, test_delete_releases_port_for_reuse, test_create_session_duplicate_archive_autonumbers

### `backend/tests/test_import_upload.py`
**Details:** This file is a module related to Backend. Key functions/components include app_ctx, test_archive_chunk_order_rejected, test_archive_chunk_idempotent_resend_and_complete, test_archive_chunk_hash_mismatch, test_archive_declare_exceeded など. Main external dependencies are asyncio, hashlib, os など.
- **Docstring:** [今回追加: インポート刷新 Part 03] アップロードエンジンのテスト。
- **Dependencies (Imports):** asyncio, hashlib, os, sys, pytest, httpx.ASGITransport, httpx.AsyncClient, models, core.config.settings, database.Base, database.get_db, fastapi.FastAPI, models.AuditLog, models.ImportSession, models.User, routers.import_sessions, routers.import_sessions._REQUIRE_CREATE, services.import_session_service, sqlalchemy.ext.asyncio.async_sessionmaker, sqlalchemy.ext.asyncio.create_async_engine
- **Classes:** None
- **Functions:** app_ctx, test_archive_chunk_order_rejected, test_archive_chunk_idempotent_resend_and_complete, test_archive_chunk_hash_mismatch, test_archive_declare_exceeded, test_archive_resume_state, test_folder_manifest_mismatch_path, test_folder_path_traversal_rejected, test_folder_source_changed_size, test_folder_source_changed_mtime, test_folder_upload_complete_resume_and_empty_dirs, test_folder_idempotent_resend_before_complete, test_folder_upload_concurrent_files_success, test_corrupt_archive_commit_fails_with_archive_invalid

### `backend/tests/test_licenses_api.py`
**Details:** This file is a module related to Backend. Key functions/components include test_summary_shape_and_etag, test_summary_rows_exclude_license_text, test_node_detail_returns_license_text, test_node_detail_unknown_id_returns_404, test_python_detail_unknown_id_returns_404 など. Main external dependencies are asyncio, urllib.parse.quote, pytest など.
- **Docstring:** [TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。
- **Dependencies (Imports):** asyncio, urllib.parse.quote, pytest, main.app
- **Classes:** None
- **Functions:** test_summary_shape_and_etag, test_summary_rows_exclude_license_text, test_node_detail_returns_license_text, test_node_detail_unknown_id_returns_404, test_python_detail_unknown_id_returns_404, test_meta_returns_etag_only

### `backend/tests/test_logging.py`
**Details:** This file is a module related to Backend. It defines main classes such as _FakeStdout. Key functions/components include test_five_log_levels_normalization, test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema, test_console_vs_file_filtering_and_fatal_helpers, test_responsibility_based_namespace_routing_and_audit_sync, test_sensitive_strings_are_masked_in_log_file など. Main external dependencies are __future__.annotations, asyncio, io など.
- **Docstring:** SectorTail ロギング基盤・責務別ディレクトリ分割・自動zip圧縮・エラー集約・管理者取得APIの自動テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, io, json, logging, os, sys, zipfile, datetime.datetime, logging.handlers.RotatingFileHandler, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Optional, urllib.parse.quote, pytest, pydantic.ValidationError, core.config.Settings, core.config.settings, core.logging.LOG_SUBDIRS, core.logging.MASK_TOKEN, core.logging.SafeRotatingFileHandler, core.logging.archive_and_cleanup_logs, core.logging.get_category_log_path, core.logging.get_instance_log_path, core.logging.get_logger, core.logging.log_fatal, core.logging.resolve_log_level, core.logging.setup_logging, core.rate_limiter.limiter, core.security.get_current_user, main.app, routers.system.MAX_CLIENT_LOG_BODY_BYTES, routers.system.MAX_STACK_LENGTH, routers.system.ClientLogPayload, services.audit_service, services.minecraft.MinecraftProcess
- **Classes:** _FakeStdout
- **Functions:** test_five_log_levels_normalization, test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema, test_console_vs_file_filtering_and_fatal_helpers, test_responsibility_based_namespace_routing_and_audit_sync, test_sensitive_strings_are_masked_in_log_file, test_archive_past_logs_retention_cleanup_and_active_exclusion, test_daily_category_handler_midnight_rollover_archives_previous_day, test_safe_rotating_handler_and_windows_permission_error_resilience, test_minecraft_process_streams_stdout_to_instances_log_isolated_from_system_log, test_client_logs_ingest_routes_to_client_dir_truncates_stack_and_masks_secrets, test_client_logs_rejects_invalid_payloads, test_client_logs_rejects_payload_exceeding_64kb, test_client_logs_rate_limiter_enforces_limit, test_admin_logs_download_auth_and_safe_delivery, __init__, readline

### `backend/tests/test_metrics_anomaly.py`
**Details:** This file is a module related to Backend. It defines main classes such as TestMetricsAnomaly. Key functions/components include test_series_stats_insufficient_samples, test_series_stats_zero_variance_protection, test_series_stats_normal_calculation, test_detect_zscore_normal_and_anomaly, test_detect_zscore_low_direction_tps など. Main external dependencies are json, unittest, datetime.datetime など.
- **Docstring:** [第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。
- **Dependencies (Imports):** json, unittest, datetime.datetime, datetime.timezone, types.SimpleNamespace, services.metrics_anomaly, services.metrics_anomaly.calculate_pooled_stats_from_rollups, services.metrics_anomaly.calculate_series_stats, services.metrics_anomaly.compute_bollinger_bands, services.metrics_anomaly.detect_burst_missing, services.metrics_anomaly.detect_spike_anomaly, services.metrics_anomaly.detect_zscore_anomaly, services.metrics_anomaly.evaluate_statistical_anomalies
- **Classes:** TestMetricsAnomaly
- **Functions:** test_series_stats_insufficient_samples, test_series_stats_zero_variance_protection, test_series_stats_normal_calculation, test_detect_zscore_normal_and_anomaly, test_detect_zscore_low_direction_tps, test_detect_spike_anomaly, test_detect_burst_missing, test_evaluate_statistical_anomalies_excludes_stopped_and_null, test_pooled_stats_from_rollups, test_compute_bollinger_bands

### `backend/tests/test_metrics_dashboard.py`
**Details:** This file is a module related to Backend. It defines main classes such as _FakeProc. Key functions/components include test_aggregate_basic_stats, test_aggregate_all_missing_returns_nulls_not_zero, test_aggregate_p95_linear_interpolation, test_aggregate_latest_skips_trailing_nulls, test_data_quality_counts_and_rate など. Main external dependencies are datetime.datetime, datetime.timedelta, datetime.timezone など.
- **Docstring:** [今回追加: 監査 Phase1 / ダッシュボード改修13] ダッシュボード機能の回帰テスト。
- **Dependencies (Imports):** datetime.datetime, datetime.timedelta, datetime.timezone, pytest, services.metrics_analysis, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_OK, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.edition_capabilities, services.metrics_probe.probe_host_metrics, services.metrics_probe, services.metrics_probe
- **Classes:** _FakeProc
- **Functions:** test_aggregate_basic_stats, test_aggregate_all_missing_returns_nulls_not_zero, test_aggregate_p95_linear_interpolation, test_aggregate_latest_skips_trailing_nulls, test_data_quality_counts_and_rate, test_data_quality_empty, test_uptime_uses_sample_intervals_not_sample_counts, test_uptime_marks_unobserved_head_and_tail, test_uptime_no_samples_returns_reason, test_uptime_failed_sample_counts_as_error, test_capabilities_forge_supports_tps_and_entities, test_capabilities_vanilla_reasons_are_explanatory, test_capabilities_fabric_notes_carpet_requirement, test_capabilities_platform_flags_present, test_world_probe_forge_parses_entity_total, test_world_probe_unsupported_editions_do_not_fabricate, test_world_probe_unknown_command_is_not_supported, test_world_probe_timeout_returns_no_value, test_probe_host_metrics_never_raises, test_probe_host_metrics_real_sample_smoke, __init__, send_command

### `backend/tests/test_metrics_foundation.py`
**Details:** This file is a module related to Backend. It defines main classes such as _FakeProc. Key functions/components include test_paper_tps_parsed_from_log, test_forge_tps_and_mspt_parsed_from_log, test_tick_lag_is_mspt_over_50ms, test_vanilla_tps_is_not_supported_never_fabricated, test_bedrock_tps_is_not_supported など. Main external dependencies are schemas.MetricOut, asyncio, importlib.util など.
- **Dependencies (Imports):** schemas.MetricOut, asyncio, importlib.util, pathlib, datetime.datetime, datetime.timezone, types.SimpleNamespace, pytest, fastapi.HTTPException, services.metrics_probe.ERR_NOT_SUPPORTED, services.metrics_probe.ERR_TIMEOUT, services.metrics_probe.SAFE_ERROR_MESSAGES, services.metrics_probe.TPS_MEASURED, services.metrics_probe.TPS_NOT_SUPPORTED, services.metrics_probe.BedrockMetricsProbe, services.metrics_probe.FabricMetricsProbe, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.PaperMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe.get_probe_for_server, services.metrics_probe.safe_error_message, services.metrics_retention.resolve_retention_cutoff
- **Classes:** _FakeProc
- **Functions:** test_paper_tps_parsed_from_log, test_forge_tps_and_mspt_parsed_from_log, test_tick_lag_is_mspt_over_50ms, test_vanilla_tps_is_not_supported_never_fabricated, test_bedrock_tps_is_not_supported, test_unknown_command_maps_to_not_supported, test_tps_timeout_returns_no_value, test_player_count_zero_is_real_zero_not_failure, test_player_count_bedrock_format, test_player_count_timeout_is_failure_not_zero, test_player_count_send_failure_is_failure_not_zero, test_safe_error_messages_contain_no_secrets, test_probe_selection_by_server_type, test_retention_zero_days_means_keep_forever, test_retention_positive_days_returns_cutoff, test_query_validation_accepts_defaults_and_valid_values, test_query_validation_rejects_invalid_values, test_metric_out_serializes_utc_iso_and_nullable_fields, __init__, send_command

### `backend/tests/test_metrics_phase3.py`
**Details:** This file is a module related to Backend. Key functions/components include test_player_analysis_basic, test_player_analysis_no_data, test_heatmap_buckets_utc, test_heatmap_missing_excluded, test_custom_range_rejects_inverted_and_future など. Main external dependencies are importlib.util, pathlib, datetime.datetime など.
- **Docstring:** [第3回追加: 改修1,2,3,4,12] プレイヤー分析・ヒートマップ・比較・期間検証のテスト。
- **Dependencies (Imports):** importlib.util, pathlib, datetime.datetime, datetime.timedelta, datetime.timezone, pytest, fastapi.HTTPException, services.metrics_heatmap, services.metrics_player_analysis, services.metrics_analysis.compute_data_quality, types.SimpleNamespace
- **Classes:** None
- **Functions:** test_player_analysis_basic, test_player_analysis_no_data, test_heatmap_buckets_utc, test_heatmap_missing_excluded, test_custom_range_rejects_inverted_and_future, test_data_quality_counts

### `backend/tests/test_metrics_phase5.py`
**Details:** This file is a module related to Backend. It defines main classes such as _MockPytest, HTTPException. Key functions/components include test_aggregate_excludes_missing, test_aggregate_quality_states, test_too_many_buckets, test_daily_bucket_dst_aware, test_invalid_tz_falls_back_utc など. Main external dependencies are csv, io, json など.
- **Docstring:** [第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。
- **Dependencies (Imports):** csv, io, json, os, sys, datetime.datetime, datetime.timedelta, datetime.timezone, types.SimpleNamespace, services.metrics_aggregation, services.metrics_baseline, services.metrics_export, services.metrics_forecast, pytest, fastapi.HTTPException, random, importlib.util, pathlib, zipfile, services.metrics_report, services.audit_service, models.AuditLog, models.ServerMetricEvent, contextlib
- **Classes:** _MockPytest, HTTPException
- **Functions:** test_aggregate_excludes_missing, test_aggregate_quality_states, test_too_many_buckets, test_daily_bucket_dst_aware, test_invalid_tz_falls_back_utc, test_csv_unicode_and_escaping, test_csv_injection_escaped, test_csv_missing_is_empty_not_zero, test_json_lines_unicode_and_null, test_export_tracker_limits, test_baseline_insufficient_data, test_baseline_ok, test_baseline_zero_division, test_baseline_window_presets, test_forecast_insufficient_points, test_forecast_unstable, test_forecast_ok_linear, test_forecast_invalid_metric, test_view_config_validation, test_excel_multisheet_generation_and_i18n, test_pdf_report_generation_font_independent, test_event_correlation_server_id_fk_strictness, raises, skip, __init__

### `backend/tests/test_metrics_phase7.py`
**Details:** This file is a module related to Backend. It defines main classes such as _FakeRconServer, _FakeProc. Key functions/components include test_rcon_packet_layout, test_rcon_execute_success, test_rcon_execute_auth_failed, test_rcon_execute_connection_failed, test_rcon_error_messages_do_not_leak_secret など. Main external dependencies are asyncio, json, socket など.
- **Docstring:** [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。
- **Dependencies (Imports):** asyncio, json, socket, struct, threading, services.metrics_probe.ERR_AUTH_FAILED, services.metrics_probe.ERR_CONNECTION_FAILED, services.metrics_probe.ERR_JMX_HOST_NOT_ALLOWED, services.metrics_probe.ERR_JMX_NOT_CONFIGURED, services.metrics_probe.ERR_RCON_NOT_CONFIGURED, services.metrics_probe.STATUS_NOT_SUPPORTED, services.metrics_probe.STATUS_PARTIAL, services.metrics_probe.ForgeMetricsProbe, services.metrics_probe.VanillaMetricsProbe, services.metrics_probe._rcon_packet, services.metrics_probe.edition_capabilities, services.metrics_probe.parse_advanced_metrics, services.metrics_probe.parse_jolokia_gc_time, services.metrics_probe.parse_jolokia_memory, services.metrics_probe.parse_prometheus_jvm, services.metrics_probe.probe_jvm_metrics, services.metrics_probe.rcon_execute_sync, services.metrics_probe.safe_error_message
- **Classes:** _FakeRconServer, _FakeProc
- **Functions:** test_rcon_packet_layout, test_rcon_execute_success, test_rcon_execute_auth_failed, test_rcon_execute_connection_failed, test_rcon_error_messages_do_not_leak_secret, test_parse_advanced_metrics_spark_format, test_parse_advanced_metrics_forge_chunks_sum, test_parse_advanced_metrics_empty, test_parse_jolokia_memory, test_parse_jolokia_gc_time, test_parse_prometheus_jvm, test_probe_jvm_metrics_not_configured, test_probe_jvm_metrics_rejects_non_loopback, test_capabilities_default_not_configured, test_capabilities_with_integrations_configured, test_probe_world_metrics_ex_forge_without_rcon, test_probe_world_metrics_ex_vanilla_without_rcon, __init__, close, __init__, send_command

### `backend/tests/test_no_redirect_slashes.py`
**Details:** This file is a module related to Backend. Key functions/components include test_no_trailing_slash_redirect, test_unauthenticated_detail_is_i18n_key, test_create_server_post_no_redirect, test_notification_csv_headers_i18n. Main external dependencies are asyncio, pytest, main.app など.
- **Docstring:** [F-101/F-103/F-204] トレーリングスラッシュ 307 根絶・401 i18n 化・CSV ヘッダー i18n のテスト。
- **Dependencies (Imports):** asyncio, pytest, main.app, services.i18n_helper.translate
- **Classes:** None
- **Functions:** test_no_trailing_slash_redirect, test_unauthenticated_detail_is_i18n_key, test_create_server_post_no_redirect, test_notification_csv_headers_i18n

### `backend/tests/test_player_privacy_and_org_summary.py`
**Details:** This file is a module related to Backend. It defines main classes such as TestPlayerPrivacyAndHashing, TestDetailConsentAndPersistence, TestMetricsPlayerDetailAnalytics など. Key functions/components include test_salted_hash_irreversibility, test_different_salts_produce_different_hashes, test_salt_rotation_severs_correlation, test_whitespace_normalization, test_in_memory_presence_reset など. Main external dependencies are hashlib, unittest, datetime.datetime など.
- **Docstring:** [今回追加: 監査 F-17/F-41/F-42] プライバシー配慮型プレイヤー詳細分析および
- **Dependencies (Imports):** hashlib, unittest, datetime.datetime, datetime.timedelta, datetime.timezone, unittest.mock.AsyncMock, unittest.mock.MagicMock, unittest.mock.patch, services.player_presence, sqlalchemy.column, services.metrics_player_analysis, services.metrics_player_analysis, services.metrics_permissions.filter_metrics_readable, services.metrics_permissions.filter_metrics_readable, services.metrics_retention.resolve_retention_cutoff
- **Classes:** TestPlayerPrivacyAndHashing, TestDetailConsentAndPersistence, TestMetricsPlayerDetailAnalytics, TestMultiTenantOrgSummary, TestRetentionCleanupPlayerHash, DummyPlayerSessionHash, MockPlayerSessionHash, MockPlayerSessionHash
- **Functions:** test_salted_hash_irreversibility, test_different_salts_produce_different_hashes, test_salt_rotation_severs_correlation, test_whitespace_normalization, test_in_memory_presence_reset, test_detail_disabled_by_default_does_not_persist, test_detail_enabled_persists_hashes_only, test_always_enabled_returns_detail_schema, test_is_detail_enabled_is_always_true, test_new_vs_returning_ratio_calculation, test_filter_metrics_readable_hides_unauthorized_servers, test_admin_has_full_access, test_cutoff_resolution, mock_allowed_server_ids, mock_has_server_perm, __init__

### `backend/tests/test_server_control_types.py`
**Details:** This file is a module related to Backend. Key functions/components include test_stop_command_selection, test_proxy_eula_not_required. Main external dependencies are unittest.mock.AsyncMock, unittest.mock.MagicMock, pytest など.
- **Docstring:** Minecraft サーバー各種別 (Velocity, BungeeCord, Purpur, Folia, Youer 等) の制御テスト。
- **Dependencies (Imports):** unittest.mock.AsyncMock, unittest.mock.MagicMock, pytest, models.MinecraftServer, services.minecraft.MinecraftProcess, services.minecraft_control.ensure_minecraft_process
- **Classes:** None
- **Functions:** test_stop_command_selection, test_proxy_eula_not_required

### `backend/tests/test_server_download.py`
**Details:** This file is a module related to Backend. Key functions/components include auth_override, test_categories_and_allowed_server_types_mapping, test_server_out_schema_populates_category, test_fetch_purpur_versions_and_builds_reversed, test_fetch_folia_versions_and_builds など. Main external dependencies are __future__.annotations, asyncio, platform など.
- **Docstring:** SectorTail サーバー種別 (Category)・11種サーバーアプリ・バージョン取得・統一ダウンロードURLプレビューの単体テスト。
- **Dependencies (Imports):** __future__.annotations, asyncio, platform, pathlib.Path, types.SimpleNamespace, typing.Any, typing.Callable, typing.Optional, httpx, pytest, core.security.get_current_user, main.app, models.MinecraftServer, schemas.ServerOut, services.server_download, services.import_engine.minecraft_detect, services.java_manager.get_required_java, services.launch_command.build_launch_preview, datetime.datetime, datetime.timezone, routers.servers
- **Classes:** None
- **Functions:** auth_override, test_categories_and_allowed_server_types_mapping, test_server_out_schema_populates_category, test_fetch_purpur_versions_and_builds_reversed, test_fetch_folia_versions_and_builds, test_fetch_velocity_versions_and_builds, test_fetch_bungeecord_versions_success_and_fallback, test_fetch_youer_versions_formats, test_fetch_youer_versions_error_raises, test_fetch_youer_builds, test_resolve_download_url_all_11_server_types, test_resolve_download_url_fallbacks_for_purpur_bungeecord_paper_youer, test_download_jar_reuses_resolve_download_url_and_follows_redirects, test_youer_preview_and_download_url_identical_and_no_legacy_fallback, test_resolve_download_url_blocks_traversal_and_ssrf, test_jenkins_unsafe_relative_path_is_sanitized, test_server_types_catalog_endpoint, test_new_version_endpoints_and_download_preview_endpoints, test_proxy_launch_args_java_version_and_import_detection, test_papermc_fill_v3_folia_and_velocity_spec, test_extract_embedded_build_from_jar_ignores_keywords_and_non_numeric, test_resolve_youer_url_ignores_server_and_non_numeric_build, handler, handler, handler, ok_handler, fail_handler, handler, handler, handler, handler, handler, handler, fake_emit_notif, patched_async_client, handler, patched_async_client, handler, fake_purpur_versions, fake_folia_versions, fake_velocity_versions, fake_bungeecord_versions, fake_youer_versions, fake_youer_builds, fake_resolve, handler

### `backend/tests/test_server_import_api.py`
**Details:** This file is a module related to Backend. Key functions/components include test_i18n_param_escapes_query_breakers, test_normalize_member_name_ascii_passthrough, test_normalize_member_name_cp932_restore, test_normalize_member_name_utf8_flagged_untouched, test_normalize_member_name_reexport_backward_compat など. Main external dependencies are json, os, re など.
- **Docstring:** [インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。
- **Dependencies (Imports):** json, os, re, sys, pytest, fastapi.FastAPI, fastapi.testclient.TestClient, routers.servers, core.i18n_helper._i18n_param, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.import_engine.archives._normalize_member_name, services.server_import_service, services.import_engine.archives, services.path_safety.validate_archive_members, services.path_safety.validate_archive_members, routers.servers._import_memory_values
- **Classes:** None
- **Functions:** test_i18n_param_escapes_query_breakers, test_normalize_member_name_ascii_passthrough, test_normalize_member_name_cp932_restore, test_normalize_member_name_utf8_flagged_untouched, test_normalize_member_name_reexport_backward_compat, test_validate_archive_members_blocks_zip_slip, test_validate_archive_members_allows_normal_entries, test_import_memory_values_bedrock_blank, legacy_client, test_legacy_import_api_returns_410_gone, test_new_i18n_keys_symmetric_ja_en

### `backend/tests/test_server_java_version.py`
**Details:** This file is a module related to Backend. Key functions/components include test_resolve_java_for_server_default, test_resolve_java_for_server_specified, test_resolve_java_for_server_fallback_when_missing, test_minecraft_control_does_not_overwrite_java_version, test_java_usage_counts など. Main external dependencies are unittest.mock.AsyncMock, unittest.mock.patch, pytest など.
- **Docstring:** サーバー単位の Java バージョン選択・起動解決・上書き防止・Java管理連携のテスト。
- **Dependencies (Imports):** unittest.mock.AsyncMock, unittest.mock.patch, pytest, fastapi.HTTPException, models.MinecraftServer, models.User, routers.java.remove_java_version, routers.servers.launch_preview, routers.servers.update_server, schemas.LaunchPreviewRequest, schemas.ServerUpdate, services.java_manager.delete_java, services.java_manager.get_java_usage_counts, services.java_manager.resolve_java_for_server, services.minecraft_control._build_process_for, unittest.mock.MagicMock, unittest.mock.MagicMock, unittest.mock.MagicMock, datetime.datetime, datetime.timezone, unittest.mock.MagicMock
- **Classes:** None
- **Functions:** test_resolve_java_for_server_default, test_resolve_java_for_server_specified, test_resolve_java_for_server_fallback_when_missing, test_minecraft_control_does_not_overwrite_java_version, test_java_usage_counts, test_delete_java_validation, test_delete_installed_java_endpoint_blocks_when_in_use, test_launch_preview_with_java_version, test_update_server_java_version

### `backend/tests/test_server_mods.py`
**Details:** This file is a module related to Backend. Key functions/components include test_server_mods_lifecycle, test_server_mods_youer_hybrid, test_server_mods_search_loaders_mappings. Main external dependencies are pathlib.Path, pytest, httpx.AsyncClient など.
- **Dependencies (Imports):** pathlib.Path, pytest, httpx.AsyncClient, models.MinecraftServer, routers.server_mods._find_mod_file, routers.server_mods._get_mods_dir, routers.server_mods._get_mods_dirs, routers.server_mods_search.get_curseforge_class_id, routers.server_mods_search.get_curseforge_modloader_type, routers.server_mods_search.get_modrinth_loaders, routers.server_mods_search.get_modrinth_project_type
- **Classes:** None
- **Functions:** test_server_mods_lifecycle, test_server_mods_youer_hybrid, test_server_mods_search_loaders_mappings

### `backend/tests/test_server_mods_modpack.py`
**Details:** This file is a module related to Backend. Key functions/components include test_server_mods_modpack_endpoint. Main external dependencies are pytest, httpx.AsyncClient, models.MinecraftServer.
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_modpack_endpoint

### `backend/tests/test_server_mods_search.py`
**Details:** This file is a module related to Backend. Key functions/components include test_server_mods_search_modrinth, test_server_mods_install_validation. Main external dependencies are pytest, httpx.AsyncClient, models.MinecraftServer.
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_search_modrinth, test_server_mods_install_validation

### `backend/tests/test_server_mods_updates.py`
**Details:** This file is a module related to Backend. Key functions/components include test_server_mods_updates_bulk_action, test_server_mods_config_candidates. Main external dependencies are pytest, httpx.AsyncClient, models.MinecraftServer.
- **Dependencies (Imports):** pytest, httpx.AsyncClient, models.MinecraftServer
- **Classes:** None
- **Functions:** test_server_mods_updates_bulk_action, test_server_mods_config_candidates

### `backend/tests/test_server_tags_routing.py`
**Details:** This file is a module related to Backend. Key functions/components include test_servers_tags_endpoint_not_captured_by_server_id. Main external dependencies are pytest, core.security.get_current_user, httpx.ASGITransport など.
- **Docstring:** /api/servers/tags のルーティング先勝ちマッチ回避テスト。
- **Dependencies (Imports):** pytest, core.security.get_current_user, httpx.ASGITransport, httpx.AsyncClient, main.app, models.User
- **Classes:** None
- **Functions:** test_servers_tags_endpoint_not_captured_by_server_id

### `data/app-info.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/config/executable_allowlist.default.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/lang/en_US.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/lang/ja_JP.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/license/node-licenses.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/license/python-licenses.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `data/license/validation-report.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `deploy/sector-tail-backend.service`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `deploy/sector-tail-frontend.service`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/CODE_TREE_en.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/CODE_TREE_ja.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/design-tokens.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/licensing.en.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/licensing.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `docs/logging.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/eslint.config.mjs`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/next-env.d.ts`
**Details:** This file is a module related to Frontend.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/next.config.js`
**Details:** This file is a module related to Frontend. Key functions/components include origins. Main external dependencies are next.
- **Dependencies (Imports):** next
- **Classes:** None
- **Functions/Components:** origins
- **Interfaces/Types:** None

### `frontend/package-lock.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/package.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/postcss.config.js`
**Details:** This file is a module related to Frontend.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/tsconfig.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/public/manifest.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/public/images/README.md`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/scripts/generate-licenses.js`
**Details:** This file is a module related to Frontend. It defines main classes such as of, defined, name. Key functions/components include resolvePythonPackageDirs, main, joinLicenseTexts, or, pyResult など.
- **Dependencies (Imports):** None
- **Classes:** of, defined, name
- **Functions/Components:** resolvePythonPackageDirs, main, joinLicenseTexts, or, pyResult, missing, pushFile, add, readTextFile, listDirEntries, ensureComponentCoverage, fillHolderPlaceholders, normalizeLicenseExpression, isLikelyLicenseText, collectLicenseFiles, coverage, names, getPackageJson, execWithFallback, parts, readPythonCopyrightHolder, isDistInfoDir, resolveNodeCopyrightHolder, guessBundledNameFromText, ensureCopyrightHolder, collectBundledLicenses, scanDistInfoLicenses, resolveBackendPython, aliasForLicenseToken, buildComponentLicenseText, locateDistInfoDir, isSymlink, packageCopyrightHolder
- **Interfaces/Types:** displays, provided, that, presents, definition

### `frontend/scripts/license-i18n.js`
**Details:** This file is a module related to Frontend. Key functions/components include loadDict, t, createTranslator, argIdx, detectLang.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** loadDict, t, createTranslator, argIdx, detectLang
- **Interfaces/Types:** None

### `frontend/scripts/run-next.js`
**Details:** This file is a module related to Frontend. Key functions/components include closeNextLogStream, resolveNextBin, resolveHost, errLine, resolveNextLogPath など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** closeNextLogStream, resolveNextBin, resolveHost, errLine, resolveNextLogPath, openNextLogStream, writeNextLogLine, stream, resolvePort
- **Interfaces/Types:** None

### `frontend/scripts/sync-app-info.js`
**Details:** This file is a module related to Frontend. Key functions/components include syncAppInfo.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** syncAppInfo
- **Interfaces/Types:** None

### `frontend/scripts/validate-licenses.js`
**Details:** This file is a module related to Frontend. Key functions/components include rules, loadTargets, isTrustedTextSource, missingComponents, isSuspectedTruncated など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** rules, loadTargets, isTrustedTextSource, missingComponents, isSuspectedTruncated, validateEntry
- **Interfaces/Types:** None

### `frontend/src/app/globals.css`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/src/app/layout.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include RootLayout, PageSkeleton. Main external dependencies are next, next/font/google, react など.
- **Dependencies (Imports):** next, next/font/google, react, react-hot-toast, @/contexts/I18nContext, @/components/ClientErrorLogger, @/components/PwaHeaderColor, @/components/SwCleanup, @/contexts/AuthContext, @/components/DynamicManifest, @/lib/appInfo, @/contexts/SettingsContext
- **Classes:** None
- **Functions/Components:** RootLayout, PageSkeleton
- **Interfaces/Types:** None

### `frontend/src/app/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include handleMfaSkip, routerRef, LoginPage, handleMfaSubmit, handleSubmit. Main external dependencies are @/lib/api, framer-motion, @/components/LanguageSelector など.
- **Dependencies (Imports):** @/lib/api, framer-motion, @/components/LanguageSelector, lucide-react, @/components/about/AboutAppModal, next/navigation, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/appInfo, @/components/ThemeToggle, @/components/auth/MfaStepForm, @/lib/utils
- **Classes:** None
- **Functions/Components:** handleMfaSkip, routerRef, LoginPage, handleMfaSubmit, handleSubmit
- **Interfaces/Types:** None

### `frontend/src/app/sw.ts`
**Details:** This file is a module related to Pages/Layouts. Main external dependencies are serwist, @serwist/next/worker.
- **Dependencies (Imports):** serwist, @serwist/next/worker
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** WorkerGlobalScope

### `frontend/src/app/admin/audit/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include getActionLabel, values, res, load, AuditPage. Main external dependencies are @/components/layout/AppLayout, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/api, lucide-react, @/contexts/I18nContext, react, @/contexts/SettingsContext
- **Classes:** None
- **Functions/Components:** getActionLabel, values, res, load, AuditPage
- **Interfaces/Types:** None

### `frontend/src/app/admin/delegation/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include serverNameMap, DelegationPage, submit, renderServers, usernameMap など. Main external dependencies are @/components/layout/AppLayout, @/types, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/types, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** serverNameMap, DelegationPage, submit, renderServers, usernameMap, load, del, DelegationEditModal
- **Interfaces/Types:** None

### `frontend/src/app/admin/groups/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include stageRemove, visibleGrants, dirty, handleCancel, curRoles など. Main external dependencies are @/components/layout/AppLayout, @/types, @/lib/permissions など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/types, @/lib/permissions, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** stageRemove, visibleGrants, dirty, handleCancel, curRoles, permLabelInline, unstageAdd, GroupEditModal, effectivePreview, master, submitAll, FieldLabel, serverNameMap, openEdit, curMembers, res, load, stageAdd, GroupsPage, del, fmtDate
- **Interfaces/Types:** ServerOption, GroupTab, PendingGroupGrant

### `frontend/src/app/admin/java/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include checkRequiredJava, download, handleDelete, response, JavaManagementPage など. Main external dependencies are @/components/layout/AppLayout, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/api, lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/lib/utils
- **Classes:** None
- **Functions/Components:** checkRequiredJava, download, handleDelete, response, JavaManagementPage, loadInstalled
- **Interfaces/Types:** SystemInfo, JavaRuntime

### `frontend/src/app/admin/roles/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include res, RolesPage, names, load, del. Main external dependencies are @/components/layout/AppLayout, @/types, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/types, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/components/roles/RoleEditModal, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** res, RolesPage, names, load, del
- **Interfaces/Types:** None

### `frontend/src/app/admin/scheduler/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include toggleProfile, backupProfileResults, handleDeleteProfile, handleSaveProfile, runNowProfile など. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/components/scheduler/SchedulerProfileModal, @/lib/schedulerUi, @/lib/utils
- **Classes:** None
- **Functions/Components:** toggleProfile, backupProfileResults, handleDeleteProfile, handleSaveProfile, runNowProfile, AdminSchedulerPage, load
- **Interfaces/Types:** None

### `frontend/src/app/admin/security/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include revoke, revokeOthers, res, load, SecurityPage. Main external dependencies are @/components/layout/AppLayout, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/api, lucide-react, @/components/security/AdminSessionsCard, react, react-hot-toast, @/contexts/I18nContext, @/components/security/MfaSetupCard, @/contexts/AuthContext, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** revoke, revokeOthers, res, load, SecurityPage
- **Interfaces/Types:** SessionInfo

### `frontend/src/app/admin/settings/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include filtered, registered, saveOauthClient, reloadLanguageFiles, ENV_ROWS など. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/permissions など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/permissions, @/lib/api, lucide-react, framer-motion, @/components/discord/DiscordCredentialsPanel, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** filtered, registered, saveOauthClient, reloadLanguageFiles, ENV_ROWS, SftpHost, refreshSftpStatus, q, restartSftp, currentTzEntry, TzSearchModal, selectedLangLabel, draft, downloadLanguageFile, set, LangSearchModal, timer, deleteOauthClient, save, res, uploadLanguageFile, clients, load, response, applyLanguage, sortedFiltered, langToFlag, PrivacyRetentionCard, handleLangSelect, AdminSettingsPage, deleteLanguageFile
- **Interfaces/Types:** TzEntry, Settings, EnvEntry

### `frontend/src/app/admin/users/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include UsersPage, del, load. Main external dependencies are @/components/layout/AppLayout, @/types, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/types, @/lib/api, lucide-react, framer-motion, @/components/users/CreateUserModal, @/components/users/UserEditModal, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/components/users/UserTable, @/lib/utils
- **Classes:** None
- **Functions/Components:** UsersPage, del, load
- **Interfaces/Types:** を優先する

### `frontend/src/app/alerts/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include toggleRule, AlertsPage, saveChannelSettings, removeRule, load など. Main external dependencies are @/components/layout/AppLayout, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/permissions, @/lib/api, lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, next/link, @/lib/utils, @/components/alerts/AlertRuleModal
- **Classes:** None
- **Functions/Components:** toggleRule, AlertsPage, saveChannelSettings, removeRule, load, saveRule
- **Interfaces/Types:** Rule, AlertRuleFormData

### `frontend/src/app/alerts/incidents/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include AlertIncidentsPage, fmt, load. Main external dependencies are @/components/layout/AppLayout, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/api, lucide-react, @/contexts/I18nContext, react, next/link, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** AlertIncidentsPage, fmt, load
- **Interfaces/Types:** None

### `frontend/src/app/alerts/incidents/[id]/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include res, fmt, doUpdate, load, doExecute など. Main external dependencies are @/components/layout/AppLayout, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/permissions, @/lib/api, lucide-react, next/navigation, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, next/link, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** res, fmt, doUpdate, load, doExecute, AlertIncidentDetailPage
- **Interfaces/Types:** None

### `frontend/src/app/analytics/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include fmtEpoch, seriesDefs, AnalyticsPage, timer, vis など. Main external dependencies are @/components/metrics/ChangeEventForm, @/lib/datetimeTz, @/components/metrics/JvmWorldPanel など.
- **Dependencies (Imports):** @/components/metrics/ChangeEventForm, @/lib/datetimeTz, @/components/metrics/JvmWorldPanel, lucide-react, @/components/metrics/KpiCards, @/components/metrics/ExportPanel, @/components/metrics/ComparePanel, @/components/metrics/AdvancedChart, @/contexts/I18nContext, @/components/metrics/CustomRangeForm, @/contexts/SettingsContext, @/lib/metricsFormat, @/components/layout/AppLayout, @/components/metrics/ForecastCard, @/types, @/components/metrics/MetricsHeatmap, @/components/metrics/ReportButton, @/components/metrics/AutoRefreshControl, @/lib/designTokens, @/lib/api, @/components/metrics/PlayerAnalyticsCard, react, @/components/metrics/MissingDataDetailModal, @/components/metrics/MetricsSummaryTable, @/components/metrics/PlayerUniqueRepeatPanel, @/components/metrics/BaselinePanel, @/lib/utils, @/components/metrics/SavedViewsBar
- **Classes:** None
- **Functions/Components:** fmtEpoch, seriesDefs, AnalyticsPage, timer, vis, urlInitRef, formatMetricTime, kpiFields, fmtHour, fmtTime, keys, eventLabel, onVis, missingCount, initial
- **Interfaces/Types:** AdvancedPoint, MetricsQueryParams, ChartEvent, AnalyticsTab, SeriesDef, ViewState

### `frontend/src/app/dashboard/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include DashboardPage, running, StatCard, timer. Main external dependencies are @/components/layout/AppLayout, @/types, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/types, @/lib/api, framer-motion, lucide-react, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** DashboardPage, running, StatCard, timer
- **Interfaces/Types:** None

### `frontend/src/app/files/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include FileManager, selectServer, FilesPage, FilesPageInner, s. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/api, framer-motion, lucide-react, next/navigation, @/contexts/I18nContext, react, @/components/server/ServerIcon, next/dynamic, @/components/files/FileManager
- **Classes:** None
- **Functions/Components:** FileManager, selectServer, FilesPage, FilesPageInner, s
- **Interfaces/Types:** None

### `frontend/src/app/mods/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include ModsPage, search, openVersions, install, formatNumber など. Main external dependencies are @/components/layout/AppLayout, js-cookie, @/types など.
- **Dependencies (Imports):** @/components/layout/AppLayout, js-cookie, @/types, @/lib/permissions, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, axios
- **Classes:** None
- **Functions/Components:** ModsPage, search, openVersions, install, formatNumber, api, primaryFile, loadServers
- **Interfaces/Types:** ModHit, ModVersion

### `frontend/src/app/notifications/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include handleExport, formatEta, sp, isOther, NotificationsPage など. Main external dependencies are @/components/layout/AppLayout, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/components/NotificationCenter, @/contexts/SettingsContext
- **Classes:** None
- **Functions/Components:** handleExport, formatEta, sp, isOther, NotificationsPage, parseDetail, res, useTranslateNotifText, getIcon, loadServers
- **Interfaces/Types:** SubProgressShape

### `frontend/src/app/oauth/callback/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include onUnload, OAuthCallbackPage, closeTimer, OAuthCallbackInner, copyCode など. Main external dependencies are next/navigation, @/contexts/I18nContext, react.
- **Dependencies (Imports):** next/navigation, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** onUnload, OAuthCallbackPage, closeTimer, OAuthCallbackInner, copyCode, retryTimer, OAuthCallbackFallback, tryPost
- **Interfaces/Types:** None

### `frontend/src/app/servers/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include ServersPage, handleVisibilityChange, timer, handleDelete, ghostCount など. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, @/components/import/ImportModal など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, @/components/import/ImportModal, @/lib/permissions, @/lib/api, framer-motion, @/types, lucide-react, next/navigation, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/components/server/CreateServerModal, @/components/server/ServerCard, @/lib/utils
- **Classes:** None
- **Functions/Components:** ServersPage, handleVisibilityChange, timer, handleDelete, ghostCount, DeleteModal
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include get, loadLiveStatus, decodeStoredMotd, formatUptime, handleAcceptEula など. Main external dependencies are @/components/metrics/JvmWorldPanel, lucide-react, @/components/server/ServerQuickLinks など.
- **Dependencies (Imports):** @/components/metrics/JvmWorldPanel, lucide-react, @/components/server/ServerQuickLinks, @/components/server/ServerMetricsPanel, @/components/server/ServerBackupQuickPanel, @/lib/serverTypes, @/contexts/I18nContext, react-hot-toast, @/contexts/AuthContext, next/link, @/components/server/MotdPreview, @/contexts/SettingsContext, @/components/layout/AppLayout, @/types, next/navigation, @/components/server/ServerIcon, @/components/LoadingSpinner, @/lib/permissions, @/lib/api, framer-motion, react, @/lib/utils
- **Classes:** None
- **Functions/Components:** get, loadLiveStatus, decodeStoredMotd, formatUptime, handleAcceptEula, tick, value, loadBackups, uptimeNow, handleDownloadJar, parseJvmMemoryToMb, ServerDetailPage, pollTasks, toTzLabel, timer, res, handleForceKill, timeStr, prevStatus, serverAction, InfoCard, toFullDateTimeLabel, ActionButton, splitLastStartedLabel, formatMemoryValue, restoreBackup
- **Interfaces/Types:** InfoIconName

### `frontend/src/app/servers/[id]/backup/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include set, runProfile, found, handleUpload, availableStorageTypes など. Main external dependencies are @/components/backup/BackupHistoryList, lucide-react, @/components/backup/RestoreModal など.
- **Dependencies (Imports):** @/components/backup/BackupHistoryList, lucide-react, @/components/backup/RestoreModal, @/lib/notificationStore, @/components/BackButton, react-hot-toast, @/contexts/I18nContext, @/contexts/AuthContext, @/components/layout/AppLayout, @/types, next/navigation, @/hooks/useBackupHistory, @/lib/permissions, @/lib/api, framer-motion, react, @/hooks/useServerPageTitle, @/lib/utils, @/components/backup/BackupProfileModal
- **Classes:** None
- **Functions/Components:** set, runProfile, found, handleUpload, availableStorageTypes, downloadBackup, BackupPage, openRestoreModal, handleDeleteProfile, handleSaveProfile, handleRestore, deleteBackup, storageLabelKey, filteredBackups, normalizePreset
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/console/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include handleStop, pollStatus, onVisibilityChange, resetWsFallback, downloadLogs など. Main external dependencies are @/components/layout/AppLayout, js-cookie, @/components/console/ConsoleViewer など.
- **Dependencies (Imports):** @/components/layout/AppLayout, js-cookie, @/components/console/ConsoleViewer, @/lib/permissions, @/lib/api, lucide-react, @/components/console/ConsoleInput, next/navigation, @/components/BackButton, react, @/contexts/I18nContext, react-hot-toast, @/contexts/AuthContext, @/hooks/useServerPageTitle, @/lib/utils
- **Classes:** None
- **Functions/Components:** handleStop, pollStatus, onVisibilityChange, resetWsFallback, downloadLogs, clearLogs, handleSendCommand, handleStart, tryReconnectWs, tryReconnectWsRef, ConsolePage, enterHttpFallback, handleForceStop, onOnline, stopLogPolling, handleRestart, stopWsRetry, connect, refreshLogsHttp
- **Interfaces/Types:** ServerStatus

### `frontend/src/app/servers/[id]/edit/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include EditorContainer, EditorPage, detail, handleThemeChange, toggleTheme. Main external dependencies are @/components/LoadingSpinner, @/lib/permissions, @/components/PermissionGate など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/lib/permissions, @/components/PermissionGate, next/navigation, react, @/components/editor/EditorContainer, next/dynamic
- **Classes:** None
- **Functions/Components:** EditorContainer, EditorPage, detail, handleThemeChange, toggleTheme
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/files/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include FileManager, FilesPage. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, next/navigation など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, next/navigation, @/components/BackButton, @/contexts/I18nContext, @/hooks/useServerPageTitle, next/dynamic, @/components/files/FileManager
- **Classes:** None
- **Functions/Components:** FileManager, FilesPage
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/mods/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include toggleAll, openConfig, handleTaskStarted, ServerModsPage, checkUpdates など. Main external dependencies are @/components/layout/AppLayout, js-cookie, @/components/LoadingSpinner など.
- **Dependencies (Imports):** @/components/layout/AppLayout, js-cookie, @/components/LoadingSpinner, @/components/server/ModSearchModal, @/lib/permissions, lucide-react, framer-motion, @/lib/api, next/navigation, @/components/BackButton, react, react-hot-toast, @/contexts/I18nContext, @/contexts/AuthContext, @/hooks/useServerPageTitle, axios, @/lib/utils
- **Classes:** None
- **Functions/Components:** toggleAll, openConfig, handleTaskStarted, ServerModsPage, checkUpdates, currentNames, formData, bulkUpdate, relevant, data, previousTasksCount, rollbackMod, fetchTasks, bulkAction, fetchMods, toUpdate, toggleSelection, filenames, handleFileUpload, performSingleUpdate
- **Interfaces/Types:** InstalledMod, UpdateInfo

### `frontend/src/app/servers/[id]/players/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include PlayersPage, act. Main external dependencies are @/components/layout/AppLayout, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/lib/permissions, @/lib/api, lucide-react, next/navigation, @/components/BackButton, react, react-hot-toast, @/contexts/I18nContext, @/contexts/AuthContext, @/hooks/useServerPageTitle
- **Classes:** None
- **Functions/Components:** PlayersPage, act
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/scheduler/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include ServerSchedulerPage, load, handleDeleteProfile, handleSaveProfile, runNowProfile など. Main external dependencies are @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/permissions など.
- **Dependencies (Imports):** @/components/layout/AppLayout, @/components/LoadingSpinner, @/lib/permissions, @/lib/api, lucide-react, framer-motion, next/navigation, @/components/BackButton, react, react-hot-toast, @/contexts/I18nContext, @/components/scheduler/SchedulerProfileModal, @/contexts/AuthContext, @/hooks/useServerPageTitle, @/lib/schedulerUi, @/lib/utils
- **Classes:** None
- **Functions/Components:** ServerSchedulerPage, load, handleDeleteProfile, handleSaveProfile, runNowProfile, toggleProfile
- **Interfaces/Types:** None

### `frontend/src/app/servers/[id]/settings/page.tsx`
**Details:** This file is a module related to Pages/Layouts. Key functions/components include testWebhook, timer, recommendedMajor, regenerateRcon, save など. Main external dependencies are lucide-react, @/components/server/MotdField, @/lib/serverTypes など.
- **Dependencies (Imports):** lucide-react, @/components/server/MotdField, @/lib/serverTypes, @/components/discord/DiscordCredentialsPanel, @/components/BackButton, react-hot-toast, @/contexts/I18nContext, @/contexts/AuthContext, next/link, @/components/server/ServerCategoryAppSelector, @/components/layout/AppLayout, @/types, next/navigation, @/components/server/ServerTagManager, @/components/LoadingSpinner, @/lib/permissions, @/lib/api, react, @/lib/motd, @/lib/utils
- **Classes:** None
- **Functions/Components:** testWebhook, timer, recommendedMajor, regenerateRcon, save, handleDelete, ServerSettingsPage, getRecommendedJava, load, isCustomJavaMissing, parts, autoTags
- **Interfaces/Types:** None

### `frontend/src/components/BackButton.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include BackButton. Main external dependencies are @/contexts/I18nContext, lucide-react, next/link.
- **Dependencies (Imports):** @/contexts/I18nContext, lucide-react, next/link
- **Classes:** None
- **Functions/Components:** BackButton
- **Interfaces/Types:** Props

### `frontend/src/components/ClientErrorLogger.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include isBenignBrowserError, serializeRejectionReason, handleUnhandledRejection, obj, errorMsg など. Main external dependencies are @/lib/api, @/hooks/useMonacoTheme, react など.
- **Dependencies (Imports):** @/lib/api, @/hooks/useMonacoTheme, react, @/lib/logger
- **Classes:** None
- **Functions/Components:** isBenignBrowserError, serializeRejectionReason, handleUnhandledRejection, obj, errorMsg, handleWindowError, IGNORED_ERROR_PATTERNS, ClientErrorLogger
- **Interfaces/Types:** None

### `frontend/src/components/DynamicManifest.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include lastDefaultTitleRef, build, DynamicManifest, onTheme. Main external dependencies are @/contexts/I18nContext, react, @/lib/appInfo など.
- **Dependencies (Imports):** @/contexts/I18nContext, react, @/lib/appInfo, @/lib/utils
- **Classes:** None
- **Functions/Components:** lastDefaultTitleRef, build, DynamicManifest, onTheme
- **Interfaces/Types:** None

### `frontend/src/components/I18nLoadingSplash.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include resolveSplashLang, I18nLoadingSplash. Main external dependencies are react, @/lib/appInfo, @/contexts/i18nFallbacks.
- **Dependencies (Imports):** react, @/lib/appInfo, @/contexts/i18nFallbacks
- **Classes:** None
- **Functions/Components:** resolveSplashLang, I18nLoadingSplash
- **Interfaces/Types:** SplashLang

### `frontend/src/components/LanguageSelector.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include filtered, handleSelect, langToFlag, LanguageSelector, offset など. Main external dependencies are lucide-react, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, react, framer-motion
- **Classes:** None
- **Functions/Components:** filtered, handleSelect, langToFlag, LanguageSelector, offset, currentLabel, q
- **Interfaces/Types:** LanguageSelectorProps

### `frontend/src/components/LoadingSpinner.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include PuffySpinnerVisual, Spinner, LoadingSpinner, PuffySpinner. Main external dependencies are @/contexts/I18nContext, framer-motion.
- **Dependencies (Imports):** @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** PuffySpinnerVisual, Spinner, LoadingSpinner, PuffySpinner
- **Interfaces/Types:** Props

### `frontend/src/components/NotificationCenter.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include translateApiDetail, formatEta, sp, notifications, detail など. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, next/navigation, @/contexts/I18nContext, react, react-hot-toast, @/lib/notificationStore, next/link
- **Classes:** None
- **Functions/Components:** translateApiDetail, formatEta, sp, notifications, detail, handleCancel, toggleDetail, grouped, running, parseDetail, isOtherKey, toggleGroup, ProgressBar, getIcon, translateNotifText, statusBadgeLabel, NotificationCenter, useNotificationPoller
- **Interfaces/Types:** Props, の表示は変更しない, NotificationItem, SubProgressShape

### `frontend/src/components/PermissionGate.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include PermissionGate. Main external dependencies are @/contexts/AuthContext, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** @/contexts/AuthContext, @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** PermissionGate
- **Interfaces/Types:** Props

### `frontend/src/components/PwaHeaderColor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include apply, PwaHeaderColor, onMq, readPageBg, onTheme など. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** apply, PwaHeaderColor, onMq, readPageBg, onTheme, mo
- **Interfaces/Types:** None

### `frontend/src/components/ReauthModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include cancel, submit, handler, ReauthModal. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/reauth, @/lib/utils
- **Classes:** None
- **Functions/Components:** cancel, submit, handler, ReauthModal
- **Interfaces/Types:** None

### `frontend/src/components/SwCleanup.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include keys, SwCleanup, PURGE_VERSION, regs. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** keys, SwCleanup, PURGE_VERSION, regs
- **Interfaces/Types:** None

### `frontend/src/components/TaskOverlay.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include sp, shortenUrl, handleVisibilityChange, formatDetail, translateI18nText など. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** sp, shortenUrl, handleVisibilityChange, formatDetail, translateI18nText, handleTaskStarted, isUrl, running, useTaskPoller, poll, TaskPopup, ProgressBar, TaskOverlay, filename
- **Interfaces/Types:** BgTask, Props

### `frontend/src/components/ThemeToggle.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include toggleTheme, onThemeChange, ThemeToggle. Main external dependencies are @/contexts/I18nContext, react, lucide-react.
- **Dependencies (Imports):** @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** toggleTheme, onThemeChange, ThemeToggle
- **Interfaces/Types:** None

### `frontend/src/components/TimezonePicker.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include filtered, currentEntry, q, cancelled, formatOffsetBadge など. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, @/contexts/SettingsContext
- **Classes:** None
- **Functions/Components:** filtered, currentEntry, q, cancelled, formatOffsetBadge, TimezonePicker, TzSearchModal
- **Interfaces/Types:** TzEntry, Props

### `frontend/src/components/Tooltip.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include onDoc, onTriggerKeyDown, onKey, onTriggerClick, tipId など. Main external dependencies are react-dom, react, lucide-react.
- **Dependencies (Imports):** react-dom, react, lucide-react
- **Classes:** None
- **Functions/Components:** onDoc, onTriggerKeyDown, onKey, onTriggerClick, tipId, Tooltip, normalizeText, onScroll
- **Interfaces/Types:** Props, PositionState

### `frontend/src/components/about/AboutAppModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include fetchWithTimeout, tRef, toggleRow, throwHttpError, renderExternalLink など. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/lib/appInfo, @/lib/utils
- **Classes:** None
- **Functions/Components:** fetchWithTimeout, tRef, toggleRow, throwHttpError, renderExternalLink, onKey, AboutAppModal, pythonItems, loadDetail, renderLicenseText, nodeItems, data, renderNodeDetail, renderPythonDetail, loadMoreRef, retrySummary, renderOssTab, update, renderAppTab, intervalId, cacheKey, renderBundled, renderDetailRow, classifyLicenseError, renderRow
- **Interfaces/Types:** Ecosystem, LicenseSummary, DetailState, ReactNode, TabKey

### `frontend/src/components/alerts/AlertRuleModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include set, next, timeToMinute, submit, minuteToTime など. Main external dependencies are @/contexts/I18nContext, react, lucide-react.
- **Dependencies (Imports):** @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** set, next, timeToMinute, submit, minuteToTime, AlertRuleModal, m, emptyForm
- **Interfaces/Types:** Props, AlertRuleFormData

### `frontend/src/components/auth/MfaStepForm.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include MfaStepForm. Main external dependencies are @/components/security/QrCode, framer-motion.
- **Dependencies (Imports):** @/components/security/QrCode, framer-motion
- **Classes:** None
- **Functions/Components:** MfaStepForm
- **Interfaces/Types:** MfaStepFormProps

### `frontend/src/components/backup/BackupHistoryList.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include backupCardKey, BackupHistoryList. Main external dependencies are @/components/LoadingSpinner, @/types, lucide-react など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/types, lucide-react, @/contexts/I18nContext, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** backupCardKey, BackupHistoryList
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupPathTree.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include expandAncestorExcluding, filtered, checkboxRef, useTreeCtx, cancelled など. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** expandAncestorExcluding, filtered, checkboxRef, useTreeCtx, cancelled, ctxValue, result, PathNode, isHiddenForBackupTree, visibleItems, toggleNode, BackupPathTree, ancestor, hasDescendant, HIDDEN_FILE_NAMES, computeState, next, expand, registerLoaded, isDescendantOf, coveredByAncestor
- **Interfaces/Types:** Props, SelState, TreeCtxValue, NodeProps

### `frontend/src/components/backup/BackupProfileModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include NumberField, persistDraft, tabs, submit, handleChange など. Main external dependencies are @/components/backup/BackupStorageTargetsEditor, @/types, lucide-react など.
- **Dependencies (Imports):** @/components/backup/BackupStorageTargetsEditor, @/types, lucide-react, framer-motion, @/components/backup/BackupPathTree, @/contexts/I18nContext, react, @/components/backup/BackupTaskEditor
- **Classes:** None
- **Functions/Components:** NumberField, persistDraft, tabs, submit, handleChange, handleTargetModeChange, parseJson, handleOAuthCompleted, initializedRef, handleBackdropMouseDown, onCurrentChange, BackupProfileModal, handleBlur, normalizePreset, handleBackdropMouseUp
- **Interfaces/Types:** Props, Tab, TargetMode

### `frontend/src/components/backup/BackupRunProfileModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include BackupRunProfileModal, normalizePreset. Main external dependencies are lucide-react, @/contexts/I18nContext, framer-motion など.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, framer-motion, @/types
- **Classes:** None
- **Functions/Components:** BackupRunProfileModal, normalizePreset
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupStorageTargetsEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include remove, consumeBridge, accept, popupTimer, openFolderPicker など. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, @/components/backup/destination/DestinationBrowserModal, @/contexts/I18nContext, react, react-hot-toast, uuid, @/lib/authState, @/components/backup/destination/AuthStateBadge, @/components/backup/destination/DestinationForms
- **Classes:** None
- **Functions/Components:** remove, consumeBridge, accept, popupTimer, openFolderPicker, normalized, derived, commit, timeoutTimer, waitForOAuthMessage, emptyTarget, parseCredentials, move, refreshOAuth, cleanup, stripMaskedSecrets, add, sorted, startOAuth, testConnection, onStorage, onMessage, next, index, BackupStorageTargetsEditor
- **Interfaces/Types:** Props

### `frontend/src/components/backup/BackupTaskEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include optionLabel, BackupTaskEditor, firstAction, updateKind, lines など. Main external dependencies are @/types, @/contexts/I18nContext, lucide-react.
- **Dependencies (Imports):** @/types, @/contexts/I18nContext, lucide-react
- **Classes:** None
- **Functions/Components:** optionLabel, BackupTaskEditor, firstAction, updateKind, lines, hasCommandEntry, commandLines, deriveSelected, updateCommandText
- **Interfaces/Types:** Props, SelectedKind

### `frontend/src/components/backup/RestoreModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include computeNodeState, decorated, ref, sortRec, results など. Main external dependencies are @/components/LoadingSpinner, @/types, @/lib/api など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/types, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/lib/utils
- **Classes:** None
- **Functions/Components:** computeNodeState, decorated, ref, sortRec, results, deriveSourceUi, buildTree, arr, toggleNode, collapseAll, submit, selectionSummary, StopConfirmDialog, dfs, buildTargetPaths, RestoreModal, data, toggleExpand, expandAll, sorted, tree, blocked, res, TriStateCheckbox, detectPreviewErrorKey, filterTree, TreeRow, visibleTree, formatBytes, collectLeaves, visible
- **Interfaces/Types:** PreviewItem, SourceUiState, return, TreeRowProps, NodeState, PreviewResponse, Props, TreeNode

### `frontend/src/components/backup/destination/AuthStateBadge.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ConnectionResultBadge, AuthStateBadge. Main external dependencies are @/types, @/contexts/I18nContext, lucide-react.
- **Dependencies (Imports):** @/types, @/contexts/I18nContext, lucide-react
- **Classes:** None
- **Functions/Components:** ConnectionResultBadge, AuthStateBadge
- **Interfaces/Types:** Entry

### `frontend/src/components/backup/destination/DestinationBrowserModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include preflightError, key, handleUp, handleConfirm, humanizeBackendErrorKey など. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/lib/authState, @/components/backup/destination/DestinationForms
- **Classes:** None
- **Functions/Components:** preflightError, key, handleUp, handleConfirm, humanizeBackendErrorKey, buildOverrideTarget, stripMaskedSecrets, handleSearchSubmit, cursor, buildBreadcrumbs, handleEnter, handleRefresh, breadcrumbs, DestinationBrowserModal
- **Interfaces/Types:** Props

### `frontend/src/components/backup/destination/DestinationForms.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include DropboxForm, DestinationAuthFooter, FtpsForm, SftpForm, OneDriveForm など. Main external dependencies are @/types, lucide-react, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/types, lucide-react, @/contexts/I18nContext, @/lib/authState, @/components/backup/destination/AuthStateBadge
- **Classes:** None
- **Functions/Components:** DropboxForm, DestinationAuthFooter, FtpsForm, SftpForm, OneDriveForm, FtpForm, FtpCommonFields, Label, helperLabelByType, RootPathField, GoogleDriveForm, S3Form, Field, useStorageTypeLabel, LocalForm, file, SmbForm, maskPlaceholder, OAuthCommonFields, READONLY_INPUT, DestinationForm
- **Interfaces/Types:** FormProps

### `frontend/src/components/console/ConsoleFilter.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include handleClickOutside, toggleCategory, ConsoleFilter, ref, clearFilters. Main external dependencies are @/contexts/I18nContext, react, lucide-react.
- **Dependencies (Imports):** @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** handleClickOutside, toggleCategory, ConsoleFilter, ref, clearFilters
- **Interfaces/Types:** Props

### `frontend/src/components/console/ConsoleInput.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include trimmed, handleKeyDown, sendCommand, navigateHistory, ConsoleInput. Main external dependencies are @/contexts/I18nContext, react, lucide-react.
- **Dependencies (Imports):** @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** trimmed, handleKeyDown, sendCommand, navigateHistory, ConsoleInput
- **Interfaces/Types:** Props

### `frontend/src/components/console/ConsoleViewer.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include parts, ConsoleViewer, prevMatch, scrollToTop, indices など. Main external dependencies are lucide-react, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** lucide-react, ./ConsoleFilter, @/contexts/I18nContext, react, @/lib/logClassifier
- **Classes:** None
- **Functions/Components:** parts, ConsoleViewer, prevMatch, scrollToTop, indices, filteredLogs, classifier, scrollToLine, scrollToBottom, handleScroll, lineColor, nextMatch, parseI18nLine, HighlightedLine, cats
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include DiscordCredentialEditor, handleSubmit. Main external dependencies are lucide-react, framer-motion, @/contexts/I18nContext など.
- **Dependencies (Imports):** lucide-react, framer-motion, @/contexts/I18nContext, react, @/lib/scheduler/taskTypes, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** DiscordCredentialEditor, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialInheritModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include source, src, DiscordCredentialInheritModal, handleSelectSource, handleSubmit. Main external dependencies are lucide-react, framer-motion, @/contexts/I18nContext など.
- **Dependencies (Imports):** lucide-react, framer-motion, @/contexts/I18nContext, react, @/lib/scheduler/taskTypes, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** source, src, DiscordCredentialInheritModal, handleSelectSource, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/discord/DiscordCredentialsPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include filtered, gres, openEdit, DiscordCredentialsPanel, handleDelete など. Main external dependencies are @/components/LoadingSpinner, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/lib/api, lucide-react, framer-motion, ./DiscordCredentialInheritModal, @/contexts/I18nContext, react, react-hot-toast, ./DiscordCredentialEditor, @/lib/scheduler/taskTypes, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** filtered, gres, openEdit, DiscordCredentialsPanel, handleDelete, openCreate, handleSubmit, load, toggleEnabled, handleInheritSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/editor/BackupConfirmModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include BackupConfirmModal. Main external dependencies are lucide-react, @/contexts/I18nContext, framer-motion.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** BackupConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorContainer.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include safeStringify, handleKeyDown, performSave, handleSearch, handleExitRequest など. Main external dependencies are @/lib/logger, @/hooks/useEditorState, @/hooks/useVisualViewport など.
- **Dependencies (Imports):** @/lib/logger, @/hooks/useEditorState, ./EditorTabs, ./EditorStatusBar, ../LoadingSpinner, @/hooks/useVisualViewport, @/hooks/useFileTree, @/contexts/I18nContext, react-hot-toast, ./EditorToolbar, ./BackupConfirmModal, @/hooks/useMonacoTheme, ./UnsavedConfirmModal, ./EncodingConfirmModal, next/navigation, ./MonacoDiffWrapper, @/lib/api, framer-motion, react, @/hooks/useAutoSave, ./MonacoEditorWrapper, ./EditorSidebar
- **Classes:** None
- **Functions/Components:** safeStringify, handleKeyDown, performSave, handleSearch, handleExitRequest, handleCloseRequest, hasDirty, handleGotoLine, exists, handleError, tab, handleUnhandledRejection, safeRunAction, handleOpenFile, content, handleConfirmSaveAndClose, EditorContainer, handleEncodingConvert, handleFormat, handleConfirmCloseWithoutSaving, editorRef, isMonacoNoise, target, handleSaveRequest
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorSidebar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include renderTree, EditorSidebar. Main external dependencies are @/hooks/useFileTree, lucide-react, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/hooks/useFileTree, lucide-react, @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** renderTree, EditorSidebar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorStatusBar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include EditorStatusBar. Main external dependencies are @/lib/editorUtils, @/contexts/I18nContext.
- **Dependencies (Imports):** @/lib/editorUtils, @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** EditorStatusBar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorTabs.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include EditorTabs. Main external dependencies are @/contexts/I18nContext, @/hooks/useEditorState, lucide-react.
- **Dependencies (Imports):** @/contexts/I18nContext, @/hooks/useEditorState, lucide-react
- **Classes:** None
- **Functions/Components:** EditorTabs
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EditorToolbar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include EditorToolbar. Main external dependencies are lucide-react, @/contexts/I18nContext, framer-motion.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** EditorToolbar
- **Interfaces/Types:** Props

### `frontend/src/components/editor/EncodingConfirmModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include EncodingConfirmModal. Main external dependencies are lucide-react, @/contexts/I18nContext, framer-motion.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** EncodingConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/editor/MonacoDiffWrapper.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include MonacoDiffWrapper, handleBeforeMount. Main external dependencies are @/lib/editorUtils, @monaco-editor/react, @/components/LoadingSpinner など.
- **Dependencies (Imports):** @/lib/editorUtils, @monaco-editor/react, @/components/LoadingSpinner, @/hooks/useMonacoTheme
- **Classes:** None
- **Functions/Components:** MonacoDiffWrapper, handleBeforeMount
- **Interfaces/Types:** Props

### `frontend/src/components/editor/MonacoEditorWrapper.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include MonacoEditorWrapper, handleEditorBeforeMount, handleEditorDidMount. Main external dependencies are @monaco-editor/react, @/components/LoadingSpinner, @/hooks/useMonacoTheme など.
- **Dependencies (Imports):** @monaco-editor/react, @/components/LoadingSpinner, @/hooks/useMonacoTheme, react, @/lib/editorUtils
- **Classes:** None
- **Functions/Components:** MonacoEditorWrapper, handleEditorBeforeMount, handleEditorDidMount
- **Interfaces/Types:** Props

### `frontend/src/components/editor/UnsavedConfirmModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include UnsavedConfirmModal. Main external dependencies are lucide-react, @/contexts/I18nContext, framer-motion.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, framer-motion
- **Classes:** None
- **Functions/Components:** UnsavedConfirmModal
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileActionBar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ActionButton, FileActionBar. Main external dependencies are lucide-react, framer-motion, @/lib/archiveUtils.
- **Dependencies (Imports):** lucide-react, framer-motion, @/lib/archiveUtils
- **Classes:** None
- **Functions/Components:** ActionButton, FileActionBar
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileBreadcrumbs.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include FileBreadcrumbs. Main external dependencies are lucide-react, framer-motion.
- **Dependencies (Imports):** lucide-react, framer-motion
- **Classes:** None
- **Functions/Components:** FileBreadcrumbs
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileContextMenu.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include handleEsc, handleClickOutside, handleReflow, MenuItem, handle など. Main external dependencies are @/types, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/types, lucide-react, framer-motion, react, @/lib/archiveUtils
- **Classes:** None
- **Functions/Components:** handleEsc, handleClickOutside, handleReflow, MenuItem, handle, raf, FileContextMenu
- **Interfaces/Types:** ContextMenuState, Props

### `frontend/src/components/files/FileEditorModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include FileEditorModal, handleKeyDown, handleSave. Main external dependencies are lucide-react, react, framer-motion.
- **Dependencies (Imports):** lucide-react, react, framer-motion
- **Classes:** None
- **Functions/Components:** FileEditorModal, handleKeyDown, handleSave
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileList.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include SortIcon, handleDragEnter, handleDrop, FileList, handleDragOver など. Main external dependencies are @/types, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/types, lucide-react, framer-motion, react, ./FileRow, @/hooks/useFileManager
- **Classes:** None
- **Functions/Components:** SortIcon, handleDragEnter, handleDrop, FileList, handleDragOver, handleDragLeave
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileManager.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include FileManager, isEditable, openEditor, handleItemClick, handleContextMenuAction など. Main external dependencies are @/hooks/useFileOperations, @/hooks/useFileSelection, react-hot-toast など.
- **Dependencies (Imports):** @/hooks/useFileOperations, @/hooks/useFileSelection, ./FileToolbar, react-hot-toast, ./FileActionBar, @/contexts/AuthContext, @/contexts/SettingsContext, @/types, next/navigation, ./FileBreadcrumbs, ./TransferModal, ./FileList, @/lib/permissions, @/lib/api, framer-motion, react, ./FileContextMenu, ./RenameModal, @/hooks/useFileManager
- **Classes:** None
- **Functions/Components:** FileManager, isEditable, openEditor, handleItemClick, handleContextMenuAction, handleNewFolder
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileRow.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include handleContextMenu, handleTouchEnd, handleTouchMove, isEditable, FileRow など. Main external dependencies are @/types, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/types, lucide-react, framer-motion, react, @/lib/utils
- **Classes:** None
- **Functions/Components:** handleContextMenu, handleTouchEnd, handleTouchMove, isEditable, FileRow, handleCheckboxClick, handleTouchStart
- **Interfaces/Types:** Props

### `frontend/src/components/files/FileToolbar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include FileToolbar. Main external dependencies are @/hooks/useFileManager, lucide-react, @/hooks/useFileOperations など.
- **Dependencies (Imports):** @/hooks/useFileManager, lucide-react, @/hooks/useFileOperations, framer-motion
- **Classes:** None
- **Functions/Components:** FileToolbar
- **Interfaces/Types:** Props

### `frontend/src/components/files/RenameModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include handleEsc, RenameModal, submit. Main external dependencies are lucide-react, react, framer-motion.
- **Dependencies (Imports):** lucide-react, react, framer-motion
- **Classes:** None
- **Functions/Components:** handleEsc, RenameModal, submit
- **Interfaces/Types:** Props

### `frontend/src/components/files/TransferModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include res, TransferModal, names, destServer, handleExecute など. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, react, react-hot-toast
- **Classes:** None
- **Functions/Components:** res, TransferModal, names, destServer, handleExecute, breadcrumbs, loadDestDir, handleStart, destDirs
- **Interfaces/Types:** Operation, Props, ConflictStrategy, EligibleServer

### `frontend/src/components/icons/JavaCupIcon.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include JavaCupIcon.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** JavaCupIcon
- **Interfaces/Types:** JavaCupIconProps

### `frontend/src/components/import/ImportModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include startUpload, handleError, ImportModal, onDrop, handleLocalSubmit など. Main external dependencies are @/lib/serverTypes, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/lib/serverTypes, @/lib/api, lucide-react, framer-motion, @/lib/logger, @/lib/importUpload, @/contexts/I18nContext, react, react-hot-toast, @/components/server/McVersionSelector, @/lib/notificationStore, ./useImportSession, @/components/server/ServerCategoryAppSelector, ./LocalServerDirectoryPicker, @/lib/utils
- **Classes:** None
- **Functions/Components:** startUpload, handleError, ImportModal, onDrop, handleLocalSubmit, applyCreateResponse, handleCommit, active, selectSource, t, v, entries, handler, patchField, CompletedMessage, data
- **Interfaces/Types:** が返った場合は, が判明した際にも連動, const, FolderEntry, Props

### `frontend/src/components/import/LocalServerDirectoryPicker.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include LocalServerDirectoryPicker, fetchDirectories, found, res. Main external dependencies are @/lib/api, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** @/lib/api, @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** LocalServerDirectoryPicker, fetchDirectories, found, res
- **Interfaces/Types:** Props, LocalDirectoryItem

### `frontend/src/components/import/useImportSession.ts`
**Details:** This file is a module related to UI Components. Key functions/components include commitSession, flushPatch, patchSession, refresh, clearPatchError など. Main external dependencies are @/lib/api, react, @/lib/logger.
- **Dependencies (Imports):** @/lib/api, react, @/lib/logger
- **Classes:** None
- **Functions/Components:** commitSession, flushPatch, patchSession, refresh, clearPatchError, useImportSession, cancelSession, tick, sendPatch, data
- **Interfaces/Types:** UseImportSessionResult, ImportSessionState

### `frontend/src/components/layout/AppLayout.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include routerRef, AppLayout. Main external dependencies are @/components/LoadingSpinner, @/components/PermissionGate, next/navigation など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/components/PermissionGate, next/navigation, @/contexts/I18nContext, react, @/components/layout/Header, @/components/layout/Sidebar, @/contexts/AuthContext, @/components/ReauthModal
- **Classes:** None
- **Functions/Components:** routerRef, AppLayout
- **Interfaces/Types:** AppLayoutProps

### `frontend/src/components/layout/Header.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include Header, toggleTheme. Main external dependencies are lucide-react, framer-motion, @/contexts/I18nContext など.
- **Dependencies (Imports):** lucide-react, framer-motion, @/contexts/I18nContext, react, @/components/NotificationCenter, @/components/users/UserSettingsModal, @/lib/appInfo
- **Classes:** None
- **Functions/Components:** Header, toggleTheme
- **Interfaces/Types:** HeaderProps

### `frontend/src/components/layout/Sidebar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include renderSidebarContent, isNavItemActive, visibleNavItems, next, detail など. Main external dependencies are @/components/LoadingSpinner, @/components/about/AboutAppModal, lucide-react など.
- **Dependencies (Imports):** @/components/LoadingSpinner, @/components/about/AboutAppModal, lucide-react, framer-motion, @/components/icons/JavaCupIcon, next/navigation, @/contexts/I18nContext, react, @/components/NotificationCenter, @/contexts/AuthContext, @/lib/appInfo, next/link
- **Classes:** None
- **Functions/Components:** renderSidebarContent, isNavItemActive, visibleNavItems, next, detail, NavigationOverlay, allHrefs, handleThemeChange, NavLink, handleNavStart, toggleDark, timerRef, handler, handleClick, TaskBadge, hasLongerMatch, visibleAdminItems, Sidebar
- **Interfaces/Types:** NavItem

### `frontend/src/components/metrics/AdvancedChart.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include label, onUp, groups, chartData, AdvancedChart など. Main external dependencies are @/lib/designTokens, @/types, @/lib/chartColors など.
- **Dependencies (Imports):** @/lib/designTokens, @/types, @/lib/chartColors, @/lib/metricsAnomaly, react, recharts, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** label, onUp, groups, chartData, AdvancedChart, g, active, def, axisOf, bandsMap, allEvents
- **Interfaces/Types:** AdvancedPoint, ChartEvent, SeriesDef, MetricUnit, Props, をそのまま表示

### `frontend/src/components/metrics/AutoRefreshControl.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include AutoRefreshControl, delaySec, timer. Main external dependencies are react, @/lib/metricsFormat.
- **Dependencies (Imports):** react, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** AutoRefreshControl, delaySec, timer
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/BaselinePanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include cancelled, BaselinePanel, fmt. Main external dependencies are @/lib/api, @/types, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/types, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** cancelled, BaselinePanel, fmt
- **Interfaces/Types:** None

### `frontend/src/components/metrics/ChangeEventForm.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ChangeEventForm, submit, TYPES. Main external dependencies are @/lib/api, @/contexts/I18nContext, react.
- **Dependencies (Imports):** @/lib/api, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** ChangeEventForm, submit, TYPES
- **Interfaces/Types:** None

### `frontend/src/components/metrics/ComparePanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include fmtVal, toggle, rows, ComparePanel, id など. Main external dependencies are @/lib/designTokens, @/types, @/lib/api など.
- **Dependencies (Imports):** @/lib/designTokens, @/types, @/lib/api, react, recharts, @/lib/utils, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** fmtVal, toggle, rows, ComparePanel, id, epochs
- **Interfaces/Types:** MetricKey, Props, MetricUnit

### `frontend/src/components/metrics/CustomRangeForm.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include FUTURE_SKEW_MS, CustomRangeForm, apply. Main external dependencies are react, @/lib/datetimeTz.
- **Dependencies (Imports):** react, @/lib/datetimeTz
- **Classes:** None
- **Functions/Components:** FUTURE_SKEW_MS, CustomRangeForm, apply
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/ExportPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ExportPanel, run. Main external dependencies are @/lib/api, @/components/LoadingSpinner, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/components/LoadingSpinner, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** ExportPanel, run
- **Interfaces/Types:** ExportFormat, ExportState

### `frontend/src/components/metrics/ForecastCard.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include cancelled, ForecastCard. Main external dependencies are @/lib/api, @/types, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/types, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** cancelled, ForecastCard
- **Interfaces/Types:** None

### `frontend/src/components/metrics/JvmWorldPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include hasWorld, hasGc, JvmWorldPanel, hasJvm, noteBox など. Main external dependencies are recharts, @/lib/designTokens, @/types など.
- **Dependencies (Imports):** recharts, @/lib/designTokens, @/types, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** hasWorld, hasGc, JvmWorldPanel, hasJvm, noteBox, capOf, reasonText
- **Interfaces/Types:** Cap, Props

### `frontend/src/components/metrics/KpiCards.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include stat, KpiCards. Main external dependencies are @/types, @/lib/metricsFormat.
- **Dependencies (Imports):** @/types, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** stat, KpiCards
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/MetricsChart.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include hasData, MetricsChart. Main external dependencies are recharts, @/lib/designTokens, @/types.
- **Dependencies (Imports):** recharts, @/lib/designTokens, @/types
- **Classes:** None
- **Functions/Components:** hasData, MetricsChart
- **Interfaces/Types:** Props, ChartPoint

### `frontend/src/components/metrics/MetricsHeatmap.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include grid, cellColor, MetricsHeatmap, hours, c. Main external dependencies are @/lib/designTokens, @/types, react など.
- **Dependencies (Imports):** @/lib/designTokens, @/types, react, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** grid, cellColor, MetricsHeatmap, hours, c
- **Interfaces/Types:** Props, MetricUnit

### `frontend/src/components/metrics/MetricsSummaryTable.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include stateLabel, cell, missingLabel, MetricsSummaryTable. Main external dependencies are @/types, @/lib/metricsFormat.
- **Dependencies (Imports):** @/types, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** stateLabel, cell, missingLabel, MetricsSummaryTable
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/MissingDataDetailModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include missingTimes, statusCounts, MissingDataDetailModal, tpsNotMeasured, fieldRows など. Main external dependencies are lucide-react, @/types, react など.
- **Dependencies (Imports):** lucide-react, @/types, react, framer-motion
- **Classes:** None
- **Functions/Components:** missingTimes, statusCounts, MissingDataDetailModal, tpsNotMeasured, fieldRows, errorRows
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PlayerAnalyticsCard.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include item, PlayerAnalyticsCard. Main external dependencies are @/types, @/lib/metricsFormat.
- **Dependencies (Imports):** @/types, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** item, PlayerAnalyticsCard
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include kpiBox, res, fetchSettings, PlayerUniqueRepeatPanel, handleRotateSalt. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, react, react-hot-toast, @/lib/utils, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** kpiBox, res, fetchSettings, PlayerUniqueRepeatPanel, handleRotateSalt
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/PrivacyConsentModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include PrivacyConsentModal, handleSubmit. Main external dependencies are lucide-react, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, react, framer-motion
- **Classes:** None
- **Functions/Components:** PrivacyConsentModal, handleSubmit
- **Interfaces/Types:** Props

### `frontend/src/components/metrics/ReportButton.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include downloadPdf, openHtml, ReportButton. Main external dependencies are @/lib/api, js-cookie, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, js-cookie, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** downloadPdf, openHtml, ReportButton
- **Interfaces/Types:** None

### `frontend/src/components/metrics/SavedViewsBar.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include SavedViewsBar, save, remove, res. Main external dependencies are @/lib/api, @/types, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/types, @/contexts/I18nContext, react
- **Classes:** None
- **Functions/Components:** SavedViewsBar, save, remove, res
- **Interfaces/Types:** None

### `frontend/src/components/roles/RoleEditModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include toggle, submit, renderSection, alive, sortEntries など. Main external dependencies are @/types, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/types, @/lib/permissions, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/components/server-scope/ServerScopeEditor, @/lib/utils
- **Classes:** None
- **Functions/Components:** toggle, submit, renderSection, alive, sortEntries, grouped, RoleEditModal
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/ExecutionControlEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ExecutionControlEditor, set, FieldLabel. Main external dependencies are @/lib/scheduler, @/contexts/I18nContext, @/components/Tooltip.
- **Dependencies (Imports):** ./execution/ExclusiveGroupPicker, @/lib/scheduler, @/contexts/I18nContext, @/components/Tooltip, ./execution/TagSelector, ./execution/useExecutionCandidates, ./NumberDraftInput
- **Classes:** None
- **Functions/Components:** ExecutionControlEditor, set, FieldLabel
- **Interfaces/Types:** FlagDef, Props

### `frontend/src/components/scheduler/NumberDraftInput.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include NumberDraftInput.
- **Dependencies (Imports):** ./useNumberDraft
- **Classes:** None
- **Functions/Components:** NumberDraftInput
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/SchedulerPreviewPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include SchedulerPreviewPanel, res, run. Main external dependencies are @/lib/api, @/lib/scheduler, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/lib/scheduler, @/contexts/I18nContext, react, @/contexts/SettingsContext
- **Classes:** None
- **Functions/Components:** SchedulerPreviewPanel, res, run
- **Interfaces/Types:** SchedulerDefinitions, NormalizedProfileConfig, Props

### `frontend/src/components/scheduler/SchedulerProfileModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include submit, SchedulerProfileModal, validateForSubmit, isBlank. Main external dependencies are @/components/LoadingSpinner, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/components/LoadingSpinner, ./SchedulerTaskList, lucide-react, framer-motion, @/lib/scheduler/taskDefinitions, ./ExecutionControlEditor, ./SchedulerScheduleTab, ./useSchedulerProfileForm, @/contexts/I18nContext, react, react-hot-toast, ./SchedulerPreviewPanel, ./conditions/ConditionGroupEditor, ./TargetsEditor
- **Classes:** None
- **Functions/Components:** submit, SchedulerProfileModal, validateForSubmit, isBlank
- **Interfaces/Types:** が空のままなら未選択エラー, Tab, が未選択, Props

### `frontend/src/components/scheduler/SchedulerScheduleTab.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include setSched, currentKindDef, handleTimezoneChange, jitterDraft, intervalDraft など. Main external dependencies are @/lib/scheduler, @/contexts/I18nContext, @/components/TimezonePicker など.
- **Dependencies (Imports):** @/lib/scheduler, @/contexts/I18nContext, ./useNumberDraft, @/components/TimezonePicker, @/contexts/SettingsContext, ./cron/CronBuilder, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** setSched, currentKindDef, handleTimezoneChange, jitterDraft, intervalDraft, handleRunAtChange, SchedulerScheduleTab, delayDraft, FieldLabel
- **Interfaces/Types:** Props, CronPresetDef, ScheduleKindDef, NormalizedProfileConfig

### `frontend/src/components/scheduler/SchedulerTaskList.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include move, SchedulerTaskList, remove, showEmptyHint, add など. Main external dependencies are lucide-react, @/lib/scheduler/discordTemplates, @/lib/scheduler/taskDefinitions など.
- **Dependencies (Imports):** lucide-react, @/lib/scheduler/discordTemplates, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext, react, ./tasks/TaskItemEditor, @/lib/scheduler/taskTypes, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** move, SchedulerTaskList, remove, showEmptyHint, add, replace, update
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/TargetsEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include TargetsEditor, set, toggleServer. Main external dependencies are @/contexts/I18nContext, @/lib/scheduler.
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** TargetsEditor, set, toggleServer
- **Interfaces/Types:** 等を簡易タグとして扱う, Props

### `frontend/src/components/scheduler/useNumberDraft.ts`
**Details:** This file is a module related to UI Components. Key functions/components include parseNumber, normalized, useNumberDraft, setText, commit. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** parseNumber, normalized, useNumberDraft, setText, commit
- **Interfaces/Types:** UseNumberDraftOptions

### `frontend/src/components/scheduler/useSchedulerProfileForm.ts`
**Details:** This file is a module related to UI Components. Key functions/components include safeJsonArray, presetOptions, arr, run, discordTemplates など. Main external dependencies are @/lib/api, react, @/lib/scheduler.
- **Dependencies (Imports):** @/lib/api, react, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** safeJsonArray, presetOptions, arr, run, discordTemplates, useSchedulerProfileForm, taskDefs, res, buildSubmitPayload, update, taskCategories, taskMeta, data, updateConfig
- **Interfaces/Types:** NormalizedProfileConfig, SchedulerTaskItem, DiscordTemplateDef, SchedulerDefinitions, DiscordCredentialSetSafe, TaskCommonMetaDefaults, SchedulerProfileLite, SchedulerFormState

### `frontend/src/components/scheduler/conditions/ConditionGroupEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include updateChild, ConditionGroupEditor, addLeaf, children, addGroup など. Main external dependencies are @/contexts/I18nContext, lucide-react, @/lib/scheduler.
- **Dependencies (Imports):** ./ConditionRow, @/contexts/I18nContext, lucide-react, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** updateChild, ConditionGroupEditor, addLeaf, children, addGroup, removeChild
- **Interfaces/Types:** Props, ConditionNode, SchedulerDefinitions, ConditionLeaf, ConditionGroup

### `frontend/src/components/scheduler/conditions/ConditionModifierPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ConditionModifierPanel. Main external dependencies are @/components/Tooltip, @/lib/scheduler.
- **Dependencies (Imports):** ../NumberDraftInput, @/components/Tooltip, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** ConditionModifierPanel
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/conditions/ConditionRow.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include currentKindDef, filteredOperators, categoryKinds, ConditionRow, INPUT_CLS など. Main external dependencies are lucide-react, @/lib/scheduler, @/contexts/I18nContext など.
- **Dependencies (Imports):** lucide-react, @/lib/scheduler, @/contexts/I18nContext, react, ./ConditionModifierPanel, ./ConditionValueInput, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** currentKindDef, filteredOperators, categoryKinds, ConditionRow, INPUT_CLS, operators, currentCatDef, tOrEmpty, firstKind, onKindChange, k, update
- **Interfaces/Types:** Props, as

### `frontend/src/components/scheduler/conditions/ConditionValueInput.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include tOrEmpty, ConditionValueInput. Main external dependencies are @/components/Tooltip, @/lib/scheduler.
- **Dependencies (Imports):** @/components/Tooltip, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** tOrEmpty, ConditionValueInput
- **Interfaces/Types:** ごとに, as, Props

### `frontend/src/components/scheduler/cron/CronAdvancedMode.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include CronAdvancedMode, set. Main external dependencies are @/contexts/I18nContext, @/lib/scheduler.
- **Dependencies (Imports):** @/contexts/I18nContext, ./CronFieldEditor, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** CronAdvancedMode, set
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronBuilder.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include updateFromEasy, run, updateFromFields, CronBuilder, validation など. Main external dependencies are @/lib/api, @/lib/scheduler, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, @/lib/scheduler, @/contexts/I18nContext, react, ./CronDirectInput, ./CronAdvancedMode, ./CronEasyMode
- **Classes:** None
- **Functions/Components:** updateFromEasy, run, updateFromFields, CronBuilder, validation, updateFromRaw
- **Interfaces/Types:** CronFieldsState, Props, CronPresetDef

### `frontend/src/components/scheduler/cron/CronDirectInput.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include CronDirectInput. Main external dependencies are @/contexts/I18nContext.
- **Dependencies (Imports):** @/contexts/I18nContext
- **Classes:** None
- **Functions/Components:** CronDirectInput
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronEasyMode.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include apply, CronEasyMode, applyWeekly, applyMonthly, applyDaily など. Main external dependencies are @/contexts/I18nContext, react, @/lib/scheduler.
- **Dependencies (Imports):** @/contexts/I18nContext, react, ../NumberDraftInput, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** apply, CronEasyMode, applyWeekly, applyMonthly, applyDaily, preset
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/cron/CronFieldEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include initialFor, CronFieldEditor, labelOf, items, cur. Main external dependencies are @/contexts/I18nContext, react, @/lib/scheduler.
- **Dependencies (Imports):** @/contexts/I18nContext, react, ../NumberDraftInput, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** initialFor, CronFieldEditor, labelOf, items, cur
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/execution/ExclusiveGroupPicker.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include merged, handleSelect, ExclusiveGroupPicker. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** merged, handleSelect, ExclusiveGroupPicker
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/execution/TagSelector.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include toggle, list, savedOnly, commitFreeInput, selected など. Main external dependencies are react.
- **Dependencies (Imports):** ./useExecutionCandidates, react
- **Classes:** None
- **Functions/Components:** toggle, list, savedOnly, commitFreeInput, selected, knownSet, TagSelector
- **Interfaces/Types:** Props, GroupRow

### `frontend/src/components/scheduler/execution/useExecutionCandidates.ts`
**Details:** This file is a module related to UI Components. Key functions/components include results, ids, serverTags, run, serverTagGroups など. Main external dependencies are @/lib/api, react.
- **Dependencies (Imports):** @/lib/api, react
- **Classes:** None
- **Functions/Components:** results, ids, serverTags, run, serverTagGroups, extractGroups, useExecutionCandidates, data
- **Interfaces/Types:** ExecutionCandidates, ServerTagGroups, 由来, から自動収集, ServerLite

### `frontend/src/components/scheduler/tasks/TaskCommonMetaEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include TaskCommonMetaEditor. Main external dependencies are @/contexts/I18nContext, @/components/Tooltip, @/lib/scheduler/taskTypes.
- **Dependencies (Imports):** @/contexts/I18nContext, ../NumberDraftInput, @/components/Tooltip, @/lib/scheduler/taskTypes
- **Classes:** None
- **Functions/Components:** TaskCommonMetaEditor
- **Interfaces/Types:** Props

### `frontend/src/components/scheduler/tasks/TaskDynamicForm.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include effectiveBackups, channelIdHelper, visibleFields, FieldRow, lastInheritedRef など. Main external dependencies are lucide-react, @/lib/scheduler/discordTemplates, @/lib/scheduler/taskDefinitions など.
- **Dependencies (Imports):** lucide-react, @/lib/scheduler/discordTemplates, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext, react, @/lib/scheduler/taskTypes, ./TaskFieldInputs, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** effectiveBackups, channelIdHelper, visibleFields, FieldRow, lastInheritedRef, prevTemplateRef, cred, renderField, computeChannelIdHelper, TaskDynamicForm
- **Interfaces/Types:** ChannelIdHelper, Props, FieldRowProps

### `frontend/src/components/scheduler/tasks/TaskFieldInputs.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include HeadersInput, filtered, remove, tryTranslate, has など. Main external dependencies are lucide-react, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext など.
- **Dependencies (Imports):** lucide-react, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext, @/lib/scheduler/taskTypes, ../useNumberDraft
- **Classes:** None
- **Functions/Components:** HeadersInput, filtered, remove, tryTranslate, has, ServerSelectInput, DateTimeInput, WeekdaysInput, TextareaInput, SecretInput, setPair, SchedulerProfileSelectInput, INPUT_CLS, add, DiscordCredentialSelectInput, ColorInput, IntInput, TimeInput, srv, EnumInput, EmbedFieldsInput, normalizeHex, setOne, toggle, next, BoolInput, StringInput, isSensitive, BackupProfileSelectInput, s
- **Interfaces/Types:** BaseProps, SchedulerProfileSelectProps, ServerSelectProps, BackupSelectProps, DiscordCredSelectProps

### `frontend/src/components/scheduler/tasks/TaskItemEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include TaskItemEditor, tasksForCat. Main external dependencies are lucide-react, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext など.
- **Dependencies (Imports):** ./TaskCommonMetaEditor, lucide-react, @/lib/scheduler/taskDefinitions, @/contexts/I18nContext, react, @/lib/scheduler/taskTypes, ./TaskDynamicForm, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** TaskItemEditor, tasksForCat
- **Interfaces/Types:** が反映されたとき, Props, が解決できているなら, が空のままカテゴリだけ選んでも値が保存されず, が変わった場合, から派生, が変わった場合に追従する, が選ばれていればそちらを優先, と, が空, から派生したカテゴリ, は無効になり得るので

### `frontend/src/components/security/AdminSessionsCard.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include revoke, res, alive, load, regionLabel など. Main external dependencies are @/lib/api, lucide-react, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/lib/api, lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** revoke, res, alive, load, regionLabel, AdminSessionsCard
- **Interfaces/Types:** UserOption, AdminSessionInfo

### `frontend/src/components/security/MfaSetupCard.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include MfaSetupCard, startSetup, toggleDismissed, confirm, disable. Main external dependencies are @/lib/api, lucide-react, @/components/security/QrCode など.
- **Dependencies (Imports):** @/lib/api, lucide-react, @/components/security/QrCode, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** MfaSetupCard, startSetup, toggleDismissed, confirm, disable
- **Interfaces/Types:** None

### `frontend/src/components/security/QrCode.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include cancelled, QrCode. Main external dependencies are qrcode, react.
- **Dependencies (Imports):** qrcode, react
- **Classes:** None
- **Functions/Components:** cancelled, QrCode
- **Interfaces/Types:** None

### `frontend/src/components/server/CreateServerModBedrockFields.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include CreateServerModBedrockFields, visible. Main external dependencies are @/components/server/useCreateServerVersions, @/types, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/components/server/useCreateServerVersions, @/types, @/contexts/I18nContext, lucide-react
- **Classes:** None
- **Functions/Components:** CreateServerModBedrockFields, visible
- **Interfaces/Types:** Props

### `frontend/src/components/server/CreateServerModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include CreateServerModal, handleServerTypeChange, submit, INPUT_CLS, defaultVer など. Main external dependencies are @/lib/serverTypes, @/types, @/lib/api など.
- **Dependencies (Imports):** @/lib/serverTypes, @/types, @/lib/api, lucide-react, framer-motion, @/components/server/useCreateServerVersions, @/contexts/I18nContext, react, react-hot-toast, @/lib/createServerPayload, @/lib/notificationStore, @/components/server/ServerCategoryAppSelector, @/components/server/CreateServerVersionFields, @/lib/utils
- **Classes:** None
- **Functions/Components:** CreateServerModal, handleServerTypeChange, submit, INPUT_CLS, defaultVer, cancelled, isProxy, setMcVersion
- **Interfaces/Types:** CreateServerFormState, CreateServerModalProps

### `frontend/src/components/server/CreateServerVersionFields.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include renderSimpleVersionSelect, CreateServerVersionFields. Main external dependencies are @/types, @/components/server/CreateServerModBedrockFields, @/components/server/useCreateServerVersions など.
- **Dependencies (Imports):** @/types, @/components/server/CreateServerModBedrockFields, @/components/server/useCreateServerVersions, @/contexts/I18nContext, @/components/server/DownloadUrlPreview
- **Classes:** None
- **Functions/Components:** renderSimpleVersionSelect, CreateServerVersionFields
- **Interfaces/Types:** Props

### `frontend/src/components/server/DownloadUrlPreview.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include canRequestPreview, timer, ready, res, DownloadUrlPreview. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, @/contexts/I18nContext, react, axios, @/lib/utils
- **Classes:** None
- **Functions/Components:** canRequestPreview, timer, ready, res, DownloadUrlPreview
- **Interfaces/Types:** DownloadUrlPreviewProps

### `frontend/src/components/server/McVersionSelector.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include displayOptions, effectiveSnapshots, updateSnapshots, McVersionSelector, loadVersions. Main external dependencies are @/lib/api, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** @/lib/api, @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** displayOptions, effectiveSnapshots, updateSnapshots, McVersionSelector, loadVersions
- **Interfaces/Types:** Props, McVersionItem

### `frontend/src/components/server/ModSearchModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include confirmInstall, handleInstallClick, ModSearchModal, toggleDep, file など. Main external dependencies are js-cookie, @/components/LoadingSpinner, @/lib/api など.
- **Dependencies (Imports):** js-cookie, @/components/LoadingSpinner, @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast
- **Classes:** None
- **Functions/Components:** confirmInstall, handleInstallClick, ModSearchModal, toggleDep, file, data, fetchDetails
- **Interfaces/Types:** ModSearchModalProps

### `frontend/src/components/server/MotdEditorModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include formatIcon, insertFormat, insertBreak, copyEncoded, insertColor など. Main external dependencies are lucide-react, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/lib/motd, @/components/server/MotdPreview
- **Classes:** None
- **Functions/Components:** formatIcon, insertFormat, insertBreak, copyEncoded, insertColor, encoded, result, MotdEditorModal, lineCount, applyInsert, errors, handleSave
- **Interfaces/Types:** MotdEditorModalProps

### `frontend/src/components/server/MotdField.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include MotdField. Main external dependencies are lucide-react, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** lucide-react, @/contexts/I18nContext, react, @/lib/motd, @/components/server/MotdPreview, @/components/server/MotdEditorModal
- **Classes:** None
- **Functions/Components:** MotdField
- **Interfaces/Types:** MotdFieldProps

### `frontend/src/components/server/MotdPreview.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include segmentStyle, obfuscateChar, MotdPreview, lines. Main external dependencies are react, @/lib/motd.
- **Dependencies (Imports):** react, @/lib/motd
- **Classes:** None
- **Functions/Components:** segmentStyle, obfuscateChar, MotdPreview, lines
- **Interfaces/Types:** MotdPreviewProps

### `frontend/src/components/server/ServerBackupQuickPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ServerBackupQuickPanel, runProfile, hasProfiles, openModal. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, react-hot-toast, react, next/link, @/components/backup/BackupRunProfileModal, @/contexts/SettingsContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** ServerBackupQuickPanel, runProfile, hasProfiles, openModal
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerCard.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include runningTask, ServerCard, forceKill, start, restart など. Main external dependencies are @/types, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/types, @/lib/permissions, @/lib/api, lucide-react, framer-motion, @/components/TaskOverlay, @/contexts/I18nContext, react-hot-toast, react, @/contexts/AuthContext, next/link, @/components/server/ServerIcon, @/lib/utils
- **Classes:** None
- **Functions/Components:** runningTask, ServerCard, forceKill, start, restart, stop
- **Interfaces/Types:** Props, const, ではなく

### `frontend/src/components/server/ServerCategoryAppSelector.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ServerCategoryAppSelector, handleCategoryChange. Main external dependencies are @/lib/serverTypes, @/types, @/lib/serverIcon など.
- **Dependencies (Imports):** @/lib/serverTypes, @/types, @/lib/serverIcon, @/contexts/I18nContext, react, @/lib/utils
- **Classes:** None
- **Functions/Components:** ServerCategoryAppSelector, handleCategoryChange
- **Interfaces/Types:** が変化した場合に第1段階カテゴリを連動, ServerCategoryAppSelectorProps, 変更コールバック

### `frontend/src/components/server/ServerIcon.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ServerIcon. Main external dependencies are @/types, @/lib/serverIcon, react.
- **Dependencies (Imports):** @/types, @/lib/serverIcon, react
- **Classes:** None
- **Functions/Components:** ServerIcon
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerMetricsPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include ServerMetricsPanel, hasTps. Main external dependencies are recharts, @/lib/designTokens, @/types など.
- **Dependencies (Imports):** recharts, @/lib/designTokens, @/types, @/lib/metricsFormat
- **Classes:** None
- **Functions/Components:** ServerMetricsPanel, hasTps
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerQuickLinks.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include visibleLinks, label, href, ServerQuickLinks. Main external dependencies are @/lib/permissions, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/permissions, lucide-react, framer-motion, @/contexts/AuthContext, next/link, @/lib/utils
- **Classes:** None
- **Functions/Components:** visibleLinks, label, href, ServerQuickLinks
- **Interfaces/Types:** Props

### `frontend/src/components/server/ServerTagManager.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include handleAdd, handleCancelEdit, ServerTagManager, handleStartEdit, handleConfirmEdit. Main external dependencies are @/contexts/I18nContext, react, lucide-react.
- **Dependencies (Imports):** ./useServerTags, @/contexts/I18nContext, react, lucide-react
- **Classes:** None
- **Functions/Components:** handleAdd, handleCancelEdit, ServerTagManager, handleStartEdit, handleConfirmEdit
- **Interfaces/Types:** Props

### `frontend/src/components/server/useCreateServerVersions.ts`
**Details:** This file is a module related to UI Components. Key functions/components include filtered, useCreateServerVersions, res, fallback, releases など. Main external dependencies are @/lib/api, @/types, react など.
- **Dependencies (Imports):** @/lib/api, @/types, react, @/components/server/useVersionBuildPair
- **Classes:** None
- **Functions/Components:** filtered, useCreateServerVersions, res, fallback, releases, visible, getDefaultVersionForType, safeReleases, installers, firstStable, initMc
- **Interfaces/Types:** NeoForgeVersionItem, BuildChannelItem, NeoForgeMeta

### `frontend/src/components/server/useServerTags.ts`
**Details:** This file is a module related to UI Components. Key functions/components include err, remove, validate, useServerTags, create など. Main external dependencies are @/types, @/lib/api, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/types, @/lib/api, @/contexts/I18nContext, react, react-hot-toast
- **Classes:** None
- **Functions/Components:** err, remove, validate, useServerTags, create, res, reload, normalize, update, prev
- **Interfaces/Types:** UseServerTagsResult

### `frontend/src/components/server/useVersionBuildPair.ts`
**Details:** This file is a module related to UI Components. Key functions/components include cancelled, useVersionBuildPair. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** cancelled, useVersionBuildPair
- **Interfaces/Types:** UseVersionBuildPairOptions

### `frontend/src/components/server-scope/ServerScopeEditor.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include toggle, ServerScopeEditor, scope, save, alive など. Main external dependencies are @/types, @/lib/api, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/types, @/lib/api, @/contexts/I18nContext, react, react-hot-toast, @/lib/utils
- **Classes:** None
- **Functions/Components:** toggle, ServerScopeEditor, scope, save, alive, getPayload
- **Interfaces/Types:** ServerScopeEditorHandle, Props

### `frontend/src/components/users/CreateUserModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include CreateUserModal, submit, selectedPermKeys, alive, toggleRole. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, ./UserRoleSelector, @/contexts/I18nContext, react, react-hot-toast, ./UserPermissionPanel, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** CreateUserModal, submit, selectedPermKeys, alive, toggleRole
- **Interfaces/Types:** Props

### `frontend/src/components/users/PasswordChangeModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include submit, PasswordChangeModal. Main external dependencies are @/lib/api, lucide-react, framer-motion など.
- **Dependencies (Imports):** @/lib/api, lucide-react, framer-motion, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/components/security/MfaSetupCard, @/lib/utils
- **Classes:** None
- **Functions/Components:** submit, PasswordChangeModal
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserEditModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include UserEditModal, grantsSaveRef, handleCancel, uroles, submit など. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, framer-motion, ./UserRoleSelector, @/contexts/I18nContext, react, react-hot-toast, ./UserPermissionPanel, @/contexts/AuthContext, @/lib/utils, ./UserMfaPanel
- **Classes:** None
- **Functions/Components:** UserEditModal, grantsSaveRef, handleCancel, uroles, submit, alive, toggleRole, currentIds
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserMfaPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include savePolicy, UserMfaPanel, res, forceReset, load. Main external dependencies are @/types, @/lib/api, lucide-react など.
- **Dependencies (Imports):** @/types, @/lib/api, lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** savePolicy, UserMfaPanel, res, forceReset, load
- **Interfaces/Types:** MfaState

### `frontend/src/components/users/UserPermissionPanel.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include stageRemove, dirty, visibleGrants, globalAllow, mergedEffective など. Main external dependencies are @/types, @/lib/permissions, @/lib/api など.
- **Dependencies (Imports):** @/types, @/lib/permissions, @/lib/api, lucide-react, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils, @/components/Tooltip
- **Classes:** None
- **Functions/Components:** stageRemove, dirty, visibleGrants, globalAllow, mergedEffective, unstageAdd, combined, remaining, UserPermissionPanel, master, sourceBadge, globalDeny, allowSids, FieldLabel, adds, permLabel, denySids, serverNameMap, load, rel, stageAdd, fmtDate, scopeLabel, persistChanges, originalCount, permLabelByKey
- **Interfaces/Types:** ServerOption, Props, PendingGrant

### `frontend/src/components/users/UserRoleSelector.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include UserRoleSelector. Main external dependencies are @/types, @/contexts/I18nContext, lucide-react.
- **Dependencies (Imports):** @/types, @/contexts/I18nContext, lucide-react
- **Classes:** None
- **Functions/Components:** UserRoleSelector
- **Interfaces/Types:** Props

### `frontend/src/components/users/UserSettingsModal.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include renderPw, applyLanguage, UserSettingsModal, savePassword. Main external dependencies are @/lib/api, lucide-react, @/components/LanguageSelector など.
- **Dependencies (Imports):** @/lib/api, lucide-react, @/components/LanguageSelector, @/contexts/I18nContext, react, react-hot-toast, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** renderPw, applyLanguage, UserSettingsModal, savePassword
- **Interfaces/Types:** None

### `frontend/src/components/users/UserTable.tsx`
**Details:** This file is a module related to UI Components. Key functions/components include canEditTarget, UserTable, isSuper, fmt. Main external dependencies are @/types, lucide-react, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/types, lucide-react, @/contexts/I18nContext, @/contexts/AuthContext, @/lib/utils
- **Classes:** None
- **Functions/Components:** canEditTarget, UserTable, isSuper, fmt
- **Interfaces/Types:** Props

### `frontend/src/contexts/AuthContext.tsx`
**Details:** This file is a module related to State Mgmt. Key functions/components include refreshUser, loginWithMfa, logout, hasGroupGrant, useAuth など. Main external dependencies are @/lib/api, js-cookie, @/types など.
- **Dependencies (Imports):** @/lib/api, js-cookie, @/types, react
- **Classes:** None
- **Functions/Components:** refreshUser, loginWithMfa, logout, hasGroupGrant, useAuth, AuthProvider, hasServerPermission, t, res, login, grants, hasPermission
- **Interfaces/Types:** AuthContextType, AuthUser, PermissionGrantBrief

### `frontend/src/contexts/I18nContext.tsx`
**Details:** This file is a module related to State Mgmt. Key functions/components include useI18n, I18nProvider, detectBrowserLang, getFallback, match など. Main external dependencies are @/components/I18nLoadingSplash, @/lib/api, react など.
- **Dependencies (Imports):** @/components/I18nLoadingSplash, @/lib/api, react, react-hot-toast, ./i18nFallbacks
- **Classes:** None
- **Functions/Components:** useI18n, I18nProvider, detectBrowserLang, getFallback, match, fetchLang, applyLang, onStorage, t, watchdog, markReady, getNestedValue, fetchLanguages, data
- **Interfaces/Types:** I18nContextType

### `frontend/src/contexts/SettingsContext.tsx`
**Details:** This file is a module related to State Mgmt. Key functions/components include formatDateTZ, patchSettings, res, useAppSettings, reload など. Main external dependencies are @/lib/api, @/lib/utils, react.
- **Dependencies (Imports):** @/lib/api, @/lib/utils, react
- **Classes:** None
- **Functions/Components:** formatDateTZ, patchSettings, res, useAppSettings, reload, getToken, SettingsProvider
- **Interfaces/Types:** AppSettings, SettingsContextType

### `frontend/src/contexts/i18nFallbacks.ts`
**Details:** This file is a module related to State Mgmt.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** LangData

### `frontend/src/hooks/useAutoSave.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include useAutoSave, timerRef. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** useAutoSave, timerRef
- **Interfaces/Types:** None

### `frontend/src/hooks/useBackupHistory.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include useBackupHistory, onStarted, scheduleNextPoll, useResolveProfileName, onCompleted など. Main external dependencies are @/types, @/lib/api, @/contexts/I18nContext など.
- **Dependencies (Imports):** @/types, @/lib/api, @/contexts/I18nContext, react, react-hot-toast, @/lib/utils
- **Classes:** None
- **Functions/Components:** useBackupHistory, onStarted, scheduleNextPoll, useResolveProfileName, onCompleted, stopPolling, computePollInterval, POLL_DURATION_AFTER_TASK_MS, isOtherProfileName
- **Interfaces/Types:** UseBackupHistoryResult

### `frontend/src/hooks/useEditorState.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include next, existing, toggleReadOnly, markSaved, draftKey など. Main external dependencies are react, @/lib/logger.
- **Dependencies (Imports):** react, @/lib/logger
- **Classes:** None
- **Functions/Components:** next, existing, toggleReadOnly, markSaved, draftKey, activeTab, closeFile, dirtyTabs, parsedTabs, updateContent, useEditorState
- **Interfaces/Types:** EditorTab

### `frontend/src/hooks/useFileManager.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include useFileManager, loadDir, sortedItems, handleSort. Main external dependencies are @/lib/api, @/types, react など.
- **Dependencies (Imports):** @/lib/api, @/types, react, react-hot-toast
- **Classes:** None
- **Functions/Components:** useFileManager, loadDir, sortedItems, handleSort
- **Interfaces/Types:** SortDirection, ViewMode, SortKey

### `frontend/src/hooks/useFileOperations.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include useFileOperations, handleUpload, handleRename, handleDownload, handleBatchCopy など. Main external dependencies are @/lib/api, react, react-hot-toast.
- **Dependencies (Imports):** @/lib/api, react, react-hot-toast
- **Classes:** None
- **Functions/Components:** useFileOperations, handleUpload, handleRename, handleDownload, handleBatchCopy, handlePaste, handleCompress, handleBatchMove, handleBatchDelete, handleBatchDownload, handleExtract, handleBatchExtract
- **Interfaces/Types:** ClipboardState

### `frontend/src/hooks/useFileSelection.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include toggleSelection, clearSelection, useFileSelection, selectAll. Main external dependencies are @/types, react.
- **Dependencies (Imports):** @/types, react
- **Classes:** None
- **Functions/Components:** toggleSelection, clearSelection, useFileSelection, selectAll
- **Interfaces/Types:** None

### `frontend/src/hooks/useFileTree.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include findNode, toggleNode, loadRoot, useFileTree, updateTree など. Main external dependencies are @/lib/api, @/types, react.
- **Dependencies (Imports):** @/lib/api, @/types, react
- **Classes:** None
- **Functions/Components:** findNode, toggleNode, loadRoot, useFileTree, updateTree, res, children
- **Interfaces/Types:** TreeNode

### `frontend/src/hooks/useMonacoTheme.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include active, useMonacoTheme, existingLangs, isMonacoCancelation, registerMonacoCustomThemes. Main external dependencies are @monaco-editor/react, react, @/lib/designTokens など.
- **Dependencies (Imports):** @monaco-editor/react, react, @/lib/designTokens, @/lib/logger
- **Classes:** None
- **Functions/Components:** active, useMonacoTheme, existingLangs, isMonacoCancelation, registerMonacoCustomThemes
- **Interfaces/Types:** Monaco

### `frontend/src/hooks/useServerPageTitle.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include useServerPageTitle, cancelled, title. Main external dependencies are @/lib/api, @/contexts/I18nContext, react など.
- **Dependencies (Imports):** @/lib/api, @/contexts/I18nContext, react, @/lib/appInfo
- **Classes:** None
- **Functions/Components:** useServerPageTitle, cancelled, title
- **Interfaces/Types:** None

### `frontend/src/hooks/useVisualViewport.ts`
**Details:** This file is a module related to React Hooks. Key functions/components include handleResize, useVisualViewport. Main external dependencies are react.
- **Dependencies (Imports):** react
- **Classes:** None
- **Functions/Components:** handleResize, useVisualViewport
- **Interfaces/Types:** None

### `frontend/src/lib/api.ts`
**Details:** This file is a module related to Utilities. Key functions/components include playerApi, settingsApi, authApi, cookieOptions, groupApi など. Main external dependencies are js-cookie, @/lib/logger, react-hot-toast など.
- **Dependencies (Imports):** js-cookie, @/lib/logger, react-hot-toast, @/contexts/i18nFallbacks, @/lib/reauth, axios
- **Classes:** None
- **Functions/Components:** playerApi, settingsApi, authApi, cookieOptions, groupApi, reportsApi, discordApi, schedulerApi, pick, sftpApi, form, SERVER_ICON_PATH_RE, notificationApi, roleApi, clearAuthCookie, getWsBase, getApiBase, backupApi, discordCredentialsApi, transferApi, securityApi, serverIconApi, serverScopeApi, resolveBuiltinMessage, serverApi, res, viewsApi, javaApi, isBackgroundNetworkError, delegationApi, setAuthCookie, backupDestApi, isDocumentHidden, serverTagApi, languageApi, api, consoleApi, alertApi
- **Interfaces/Types:** LangData, AxiosRequestConfig, MetricsQueryParams

### `frontend/src/lib/appInfo.generated.json`
**Details:** Other configuration or documentation file.
- **Type:** Other file

### `frontend/src/lib/appInfo.ts`
**Details:** This file is a module related to Utilities. Key functions/components include matchedKey, resolveLocalizedText, sanitize.
- **Dependencies (Imports):** ./appInfo.generated.json
- **Classes:** None
- **Functions/Components:** matchedKey, resolveLocalizedText, sanitize
- **Interfaces/Types:** LicenseInfo, CopyrightInfo, AppInfo

### `frontend/src/lib/archiveUtils.ts`
**Details:** This file is a module related to Utilities. Key functions/components include areAllExtractable, isExtractableArchive.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** areAllExtractable, isExtractableArchive
- **Interfaces/Types:** None

### `frontend/src/lib/authState.ts`
**Details:** This file is a module related to Utilities. Key functions/components include nextActionHintKey, nowSec, nextActionHint, missing, isSecretPresent など. Main external dependencies are @/types.
- **Dependencies (Imports):** @/types
- **Classes:** None
- **Functions/Components:** nextActionHintKey, nowSec, nextActionHint, missing, isSecretPresent, readCredentials, isOAuthType, deriveAuthState, canBrowseDestination
- **Interfaces/Types:** None

### `frontend/src/lib/chartColors.ts`
**Details:** This file is a module related to Utilities.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/createServerPayload.ts`
**Details:** This file is a module related to Utilities. Key functions/components include buildCreateServerPayload. Main external dependencies are @/components/server/useCreateServerVersions, @/lib/serverTypes, @/types.
- **Dependencies (Imports):** @/components/server/useCreateServerVersions, @/lib/serverTypes, @/types
- **Classes:** None
- **Functions/Components:** buildCreateServerPayload
- **Interfaces/Types:** CreateServerFormState, const

### `frontend/src/lib/datetimeTz.ts`
**Details:** This file is a module related to Utilities. Key functions/components include offsetAt, wallTimeToUtcIso, formatEpochInTz, get.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** offsetAt, wallTimeToUtcIso, formatEpochInTz, get
- **Interfaces/Types:** None

### `frontend/src/lib/designTokens.ts`
**Details:** This file is a module related to Utilities.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/editorUtils.ts`
**Details:** This file is a module related to Utilities. Key functions/components include getWordCount, getLineCount, getLanguageFromPath, getCharCount, detectLineEnding.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** getWordCount, getLineCount, getLanguageFromPath, getCharCount, detectLineEnding
- **Interfaces/Types:** None

### `frontend/src/lib/importUpload.ts`
**Details:** This file is a module related to Utilities. It defines main classes such as UploadSourceChangedError. Key functions/components include collectDroppedFiles, collectDirectoryEntry, uploadFolderFiles, worker, files など. Main external dependencies are @/lib/api.
- **Dependencies (Imports):** @/lib/api
- **Classes:** UploadSourceChangedError
- **Functions/Components:** collectDroppedFiles, collectDirectoryEntry, uploadFolderFiles, worker, files, reader, digest, buildFolderManifest, readBatch, collectDropEntries, normalizeRelPath, assertSourceUnchanged, queue, uploadArchiveChunks, sha256Hex, collectPickerEntries, f
- **Interfaces/Types:** FolderManifest, FolderUploadResult, ImportResumeState, ArchiveUploadResult, FolderEntry

### `frontend/src/lib/logClassifier.ts`
**Details:** This file is a module related to Utilities. It defines main classes such as PaperLogClassifier, FabricLogClassifier, ForgeLogClassifier など. Key functions/components include getClassifier.
- **Dependencies (Imports):** None
- **Classes:** PaperLogClassifier, FabricLogClassifier, ForgeLogClassifier, CommonLogClassifier, BedrockLogClassifier
- **Functions/Components:** getClassifier
- **Interfaces/Types:** ILogClassifier

### `frontend/src/lib/logger.ts`
**Details:** This file is a module related to Utilities. Key functions/components include stringifyArg, shouldSendWithDebounce, writeConsole, getConfiguredLogLevel, resolveApiBase など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** stringifyArg, shouldSendWithDebounce, writeConsole, getConfiguredLogLevel, resolveApiBase, normalizeLogLevel, extractMessageAndStack, logger, shouldOutputToConsole, dispatchToBackend, isErrorLike
- **Interfaces/Types:** LogLevel, ClientLogPayload, LogLevelInput

### `frontend/src/lib/metricsAnomaly.ts`
**Details:** This file is a module related to Utilities. Key functions/components include extractAnomalyEvents, variance, mean, calculateBollingerBands. Main external dependencies are @/components/metrics/AdvancedChart.
- **Dependencies (Imports):** @/components/metrics/AdvancedChart
- **Classes:** None
- **Functions/Components:** extractAnomalyEvents, variance, mean, calculateBollingerBands
- **Interfaces/Types:** SensitivityLevel, BollingerBandData

### `frontend/src/lib/metricsFormat.ts`
**Details:** This file is a module related to Utilities. Key functions/components include formatMb, formatByUnit, formatTps, formatPercent, formatCount など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** formatMb, formatByUnit, formatTps, formatPercent, formatCount, formatMs, formatKbps, formatDuration
- **Interfaces/Types:** MetricUnit

### `frontend/src/lib/motd.ts`
**Details:** This file is a module related to Utilities. Key functions/components include requiresUnicodeEscape, insertCodeAt, escapeNonAscii, insertNewlineAt, decodeMotdFromProperties など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** requiresUnicodeEscape, insertCodeAt, escapeNonAscii, insertNewlineAt, decodeMotdFromProperties, validateJavaMotd, parseMotdToLines, encodeMotdForProperties, lines, validateBedrockServerName, normalizeBedrockServerName
- **Interfaces/Types:** MotdFormat, MotdColor, MotdStyle, MotdSegment

### `frontend/src/lib/notificationStore.ts`
**Details:** This file is a module related to Utilities. Key functions/components include notificationsAreEqual, dispatchCompletionEvents, currentInterval, pollOnce, wasRunning など. Main external dependencies are @/lib/api, react-hot-toast, @/components/NotificationCenter.
- **Dependencies (Imports):** @/lib/api, react-hot-toast, @/components/NotificationCenter
- **Classes:** None
- **Functions/Components:** notificationsAreEqual, dispatchCompletionEvents, currentInterval, pollOnce, wasRunning, justCompleted, queuedImmediate, startNotificationPolling, refreshNotificationsNow, emit, subscribeNotifications, getNotificationsSnapshot, listeners, scheduleNext
- **Interfaces/Types:** None

### `frontend/src/lib/permissions.ts`
**Details:** This file is a module related to Utilities. Key functions/components include isServerScopedPermission, isServerInScope.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** isServerScopedPermission, isServerInScope
- **Interfaces/Types:** ServerPermissionKey

### `frontend/src/lib/reauth.ts`
**Details:** This file is a module related to Utilities. Key functions/components include requestReauth, cleanup, withReauth, getReauthToken, onCompleted など. Main external dependencies are @/lib/api, axios.
- **Dependencies (Imports):** @/lib/api, axios
- **Classes:** None
- **Functions/Components:** requestReauth, cleanup, withReauth, getReauthToken, onCompleted, onCancelled, setReauthToken, completed, isReauthRequired
- **Interfaces/Types:** None

### `frontend/src/lib/schedulerUi.ts`
**Details:** This file is a module related to Utilities. Key functions/components include schedulerTaskNeedsServer, buildSchedulerTriggerSummary, buildSchedulerLastRunLabel, schedulerTaskTypeOptions. Main external dependencies are @/contexts/I18nContext, @/lib/scheduler.
- **Dependencies (Imports):** @/contexts/I18nContext, @/lib/scheduler
- **Classes:** None
- **Functions/Components:** schedulerTaskNeedsServer, buildSchedulerTriggerSummary, buildSchedulerLastRunLabel, schedulerTaskTypeOptions
- **Interfaces/Types:** Translator

### `frontend/src/lib/serverIcon.ts`
**Details:** This file is a module related to Utilities. Key functions/components include revokeServerIconUrl, fetchServerIconUrl, getDefaultServerIcon. Main external dependencies are @/lib/api, axios, @/lib/logger.
- **Dependencies (Imports):** @/lib/api, axios, @/lib/logger
- **Classes:** None
- **Functions/Components:** revokeServerIconUrl, fetchServerIconUrl, getDefaultServerIcon
- **Interfaces/Types:** の場合, 用の汎用フォールバックアイコン, からデフォルトアイコンのパスを返す

### `frontend/src/lib/serverTypes.ts`
**Details:** This file is a module related to Utilities. Key functions/components include isProxyServerType, getCategoryByServerType, isServerType, getDefaultServerTypeForCategory, allowed. Main external dependencies are @/types.
- **Dependencies (Imports):** @/types
- **Classes:** None
- **Functions/Components:** isProxyServerType, getCategoryByServerType, isServerType, getDefaultServerTypeForCategory, allowed
- **Interfaces/Types:** None

### `frontend/src/lib/utils.ts`
**Details:** This file is a module related to Utilities. Key functions/components include extractErrorMessage, detail, formatBytes, tag, builtinLookup など. Main external dependencies are tailwind-merge, clsx, @/contexts/i18nFallbacks.
- **Dependencies (Imports):** tailwind-merge, clsx, @/contexts/i18nFallbacks
- **Classes:** None
- **Functions/Components:** extractErrorMessage, detail, formatBytes, tag, builtinLookup, formatDate, fb, formatUptime, i, langToBcp47, formatDateShort, cn
- **Interfaces/Types:** LangData, ClassValue

### `frontend/src/lib/scheduler/cron.ts`
**Details:** This file is a module related to Utilities. Key functions/components include buildField, ok, parseToken, validateCronSyntax, parseCronToFields など.
- **Dependencies (Imports):** ./types
- **Classes:** None
- **Functions/Components:** buildField, ok, parseToken, validateCronSyntax, parseCronToFields, parseField, values, buildCronFromFields, fieldHumanText, dayName
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/datetimeLocal.ts`
**Details:** This file is a module related to Utilities. Key functions/components include reencodeIsoForTimezone, formatIsoForDisplay, datetimeLocalToIso, pad2, isoToDatetimeLocal など.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** reencodeIsoForTimezone, formatIsoForDisplay, datetimeLocalToIso, pad2, isoToDatetimeLocal, formatOffset, getTimezoneOffsetMinutes, getZonedParts, resolveEffectiveTimezone
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/defaults.ts`
**Details:** This file is a module related to Utilities. Key functions/components include defaultTargets, defaultCronField, defaultExecutionControl, defaultCronFields, newConditionLeaf など.
- **Dependencies (Imports):** ./types
- **Classes:** None
- **Functions/Components:** defaultTargets, defaultCronField, defaultExecutionControl, defaultCronFields, newConditionLeaf, defaultConditions, defaultProfileConfig, newId, newConditionGroup, defaultSchedule
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/describe.ts`
**Details:** This file is a module related to Utilities. Key functions/components include describeSchedule, tokens, body, weekdayIndex, describeConditions など.
- **Dependencies (Imports):** ./datetimeLocal, ./types
- **Classes:** None
- **Functions/Components:** describeSchedule, tokens, body, weekdayIndex, describeConditions, pad2, isAny, describeExecution, describeLeaf, humanWeekdays, applyModifiers, isGroup, describeCronSchedule, formatValue
- **Interfaces/Types:** DescribeScheduleOptions, as, Translator

### `frontend/src/lib/scheduler/discordTemplates.ts`
**Details:** This file is a module related to Utilities. Key functions/components include applyDiscordTemplate, tryFill, list, findDiscordTemplate.
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** applyDiscordTemplate, tryFill, list, findDiscordTemplate
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/index.ts`
**Details:** This file is a module related to Utilities.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/migrate.ts`
**Details:** This file is a module related to Utilities. Key functions/components include migrateTriggerConfig, mergeWithDefaults, sanitizeConditionTree, isObsoleteCondition, migrateLeafShape など.
- **Dependencies (Imports):** ./defaults, ./cron, ./types
- **Classes:** None
- **Functions/Components:** migrateTriggerConfig, mergeWithDefaults, sanitizeConditionTree, isObsoleteCondition, migrateLeafShape, serializeProfileConfig
- **Interfaces/Types:** None

### `frontend/src/lib/scheduler/taskDefinitions.ts`
**Details:** This file is a module related to Utilities. Key functions/components include visibleFields, resolveTaskType, isDisabledWhenSatisfied, newSchedulerTask, serializeTaskArray など.
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** visibleFields, resolveTaskType, isDisabledWhenSatisfied, newSchedulerTask, serializeTaskArray, splitBasicAdvanced, tasksByCategory, visibleFieldsForParams, categoryOfTask, findTaskDefinition, isShowWhenSatisfied, newTaskUid, normalizeWeekdays, prunedParamsForDefs, normalizeHeaders, migrateSingleTask, migrateTaskArray, prunedParams, applyTaskTypeChange, findCategoryDef, params, normalizeEmbedFields
- **Interfaces/Types:** 名のエイリアス, 名

### `frontend/src/lib/scheduler/taskTypes.ts`
**Details:** This file is a module related to Utilities.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** TaskFieldType, SchedulerTaskItem, ShowWhen, TaskContext, TaskCategoryDef, TaskDanger, EmbedFieldPair, TaskDefinition, HeaderPair, DiscordTemplateDef, DiscordCredentialSetSafe, TaskFieldDef, TaskCommonMetaDefaults, SchedulerProfileLite

### `frontend/src/lib/scheduler/types.ts`
**Details:** This file is a module related to Utilities.
- **Dependencies (Imports):** ./taskTypes
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** NormalizedProfileConfig, CategoryDef, CronPresetDef, ConditionKindDef, ScheduleKind, SchedulerDefinitions, TargetSelector, CronPreviewResult, ScheduleSpec, ConditionValueType, CronFieldSpec, ConditionGroup, ExecutionControl, OperatorDef, ConditionNode, ScheduleKindDef, CronFieldMode, ConditionLeaf, CronFieldsState

### `frontend/src/types/index.ts`
**Details:** This file is a module related to Type Defs.
- **Dependencies (Imports):** None
- **Classes:** None
- **Functions/Components:** None
- **Interfaces/Types:** Heatmap, HeatmapCell, PlayerAnalysis, Role, TokenResponse, SavedView, BackupStorageTarget, GroupPermissionGrant, ConnectionTestResult, DailyUUTrendItem, ServerStatusInfo, BackupCompressionPreset, GroupMemberBrief, MetricsCapabilities, ForecastPrediction, Group, Forecast, UptimeSummary, PlayerDetailSettings, HeatmapField, RestoreSourceUnavailableReason, LaunchPreview, ScheduledTask, ServerSummaryItem, SystemInfo, ServerType, DelegationRule, DataQuality, BrowseResult, BackupStorageType, BackupDestinationAuthState, UserPermissionGrant, AuditLog, MetricBucket, EffectivePermission, BackupTaskItem, MetricBucketMetric, CompareNormalize, ServerStatus, RoleBrief, Metric, MetricsResponse, JavaRuntime, RestoreSourceKind, ServerTag, BaselineCompare, DelegationSummary, OrganizationSummary, FileItem, MinecraftServer, MetricServerState, MetricCapability, Permission, RestoreSource, MetricCollectionStatus, BaselineWindow, MetricsSummaryResponse, BackupProfile, RemoteEntry, OrgSummaryItem, MetricsCompareResponse, DownloadPreview, MetricTpsStatus, ServerScope, MetricAggregate, GroupRoleBrief, Backup, CompareSeries, ServerCategory, User

### `scripts/check_app_info_sync.py`
**Details:** This file is a module related to Config/Docs. Key functions/components include main. Main external dependencies are __future__.annotations, json, sys など.
- **Docstring:** check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター
- **Dependencies (Imports):** __future__.annotations, json, sys, tomllib, pathlib.Path, typing.Any
- **Classes:** None
- **Functions:** main

### `scripts/check_design.py`
**Details:** This file is a module related to Config/Docs. Key functions/components include is_allowed_line, is_allowed_file, main. Main external dependencies are __future__.annotations, re, sys など.
- **Docstring:** check_design.py — Sector-Tail デザイン一貫性リンター
- **Dependencies (Imports):** __future__.annotations, re, sys, pathlib.Path
- **Classes:** None
- **Functions:** is_allowed_line, is_allowed_file, main

### `scripts/generate_code_tree.py`
**Details:** This file is a module related to Config/Docs. Key functions/components include summarize_path, generate_detailed_summary, get_tree, parse_python_file, parse_ts_js_file など. Main external dependencies are os, ast, re.
- **Dependencies (Imports):** os, ast, re
- **Classes:** None
- **Functions:** summarize_path, generate_detailed_summary, get_tree, parse_python_file, parse_ts_js_file, main
