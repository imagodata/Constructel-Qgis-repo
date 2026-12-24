# -*- coding: utf-8 -*-
"""
Constructel Bridge — Dictionnaires de traduction fr / en / pt.

Convention des cles:  section.sous_section.element
Substitutions:       {variable} dans les valeurs
"""

from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    # =====================================================================
    # ENGLISH
    # =====================================================================
    "en": {
        'perf.incomplete': 'Memory detection incomplete: a cautious Light profile is recommended. You can choose a profile manually.',
        'perf.hardware': 'Detected: {ram} RAM; {cpus} logical CPUs. Recommended: {recommended}.\nSelected: {selected}; row cache up to {cache}; up to {threads} QGIS threads (existing lower limits kept).',
        'perf.unknown': 'unknown',
        'perf.comfort': 'Comfort · 32 GB or more',
        'perf.balanced': 'Balanced · around 16 GB',
        'perf.light': 'Light · around 8 GB',
        'perf.recommended': 'Recommended for this computer',
        'perf.choice': 'Profile (manual override available)',
        'perf.apply_manual': 'Apply selected profile',
        "perf.editing": 'Finish or cancel editing {layer} before applying the profile. No computer setting changed.',
        'perf.title': 'Performance profile',
        'perf.description': 'Choose a performance profile based on the physical RAM and logical CPUs detected on this computer.',
        'perf.settings_detail': 'Tables: visible features, bounded row cache and threads. Reopen existing tables after applying. The thread limit also affects Processing.',
        'perf.project_detail': 'Light/Balanced limit detail rendering. Comfort restores the initial display and keeps originally unchecked layers off. A profile change replaces later scale/visibility adjustments.',
        'perf.scope': 'Only this click applies changes. Computer settings persist; display changes concern the open project. Save it to retain its restore state. Server trigger work at layer commit is unaffected.',
        'perf.apply': 'Apply recommended profile',
        'perf.restore': 'Restore previous settings',
        'perf.close': 'Close',
        'perf.status': 'Computer: {profile}. Current project: {layers} tracked layers.\nAttribute table: {mode}; row cache: {cache}; QGIS threads: {threads}.',
        'perf.active': 'optimization profile saved',
        'perf.previous': 'custom / previous settings',
        'perf.visible': 'visible features',
        'perf.selected': 'selected features',
        'perf.all': 'all',
        'perf.automatic': 'automatic',
        'perf.applied': 'Profile applied to this computer and {layers} layers of the open project. No project file was saved.',
        'perf.restored': 'Previous computer settings and {layers} layers of the open project restored. Other saved projects are unchanged.',
        'perf.error': 'Unable to change the profile: {error}',
        # -- Menu / Actions --
        "menu.connect": "Database connection",
        "menu.status": "Status and diagnostics",
        "menu.onboarding": "Initial setup",
        "menu.load_project": "Load project",
        "menu.init_project": "Home · load layers",
        "menu.language": "Language",

        # -- Bridge 2.5 : filtre OSIRIS sur l'emprise du projet --
        "osiris_filter.action": "Filter OSIRIS on the project footprint",
        "osiris_filter.action_no_operator": "Filter OSIRIS on the project footprint (project without operator)",
        "osiris_filter.action_no_footprint": "Filter OSIRIS on the project footprint ({operators}: no footprint in the database)",
        "osiris_filter.tooltip": "Shows only the OSIRIS objects that concern {operators} (footprint computed by Farois). A filter set by hand is never changed.",
        "osiris_filter.tooltip_no_operator": "No operator in this project: all of OSIRIS stays displayed.",
        "osiris_filter.tooltip_no_footprint": "{operators}: no footprint in the database, all of OSIRIS stays displayed.",
        "osiris_filter.enabled": "OSIRIS filter on ({operators}): {count} layer(s) filtered.",
        "osiris_filter.enabled_none": "OSIRIS filter on ({operators}): no filterable OSIRIS layer in the project yet, it will apply to OSIRIS layers loaded later.",
        "osiris_filter.without_footprint": "{operators}: no footprint in the database, not taken into account.",
        "osiris_filter.disabled": "OSIRIS filter off: all of OSIRIS is displayed again ({count} layer(s)).",
        "osiris_filter.user_filter": "OSIRIS layer(s) with a filter of your own, left as they are: {names}.",
        "osiris_filter.editing": "OSIRIS layer(s) being edited: {names}. Their filter will be adjusted as soon as editing stops.",
        "osiris_filter.action_unavailable": "Filter OSIRIS on the project footprint (footprint unavailable: untick to show everything)",
        "osiris_filter.tooltip_uncheck": "A Bridge OSIRIS filter is still set on this project: untick to remove it and show all of OSIRIS.",
        "osiris_filter.unavailable": "OSIRIS footprint unreadable in this database: filter not turned on, all of OSIRIS stays displayed.",
        "osiris_filter.repaired": "OSIRIS filter removed: this database does not provide the precomputed footprint ({names}).",
        "osiris_filter.no_column": "OSIRIS layer(s) without a precomputed footprint, shown in full: {names}.",
        "osiris_filter.refused": "OSIRIS filter refused by QGIS: {names} (details in the Constructel Bridge log).",

        # -- Connection dialog --
        "dialog.title": "Constructel Bridge - Connection",
        "dialog.header": "<b>Connection to Farois FTTH database</b><br>"
                         "<small>Personal login: your Windows (AD) account</small>",
        "dialog.server": "Server:",
        "dialog.port": "Port:",
        "dialog.database": "Database:",
        "dialog.role": "Role:",
        "dialog.password": "Password:",
        "dialog.password_placeholder": "Windows (AD) password",
        "dialog.show_password": "Show password",
        "dialog.hide_password": "Hide password",
        "dialog.save_password": "Remember password",

        # -- Connection messages --
        "conn.failed": "Connection failed:\n{error}",
        "conn.lost_failed": "The connection to the database was lost (sleep, lock or network outage) and could not be reopened: {error}. Lists stay unavailable: use Constructel Bridge > Database connection to sign in again.",
        "conn.established": "Connection established (ftth_editor)",
        "conn.connected_as": "Connected as {user}",

        # -- Status --
        "status.not_connected": "Not connected.\nUse Constructel Bridge > Database connection.",
        "status.connected_to": "Connected to: {host}:{port}/{dbname}\n"
                               "Role: {user}\n"
                               "User: {bridge_user}\n"
                               "User ID: {bridge_user_id}\n"
                               "Hooks active: {hooks}",

        # -- User registration --
        "user.existing": "Existing user: {username} (id={user_id})",
        "user.created": "User created: {username} (id={user_id})",
        "user.error": "User registration error: {error}",

        # -- Hooks --
        "hook.installed": "Hook installed: {layer}",
        "hook.all_installed": "Edit hooks installed on layers",
        "hook.commit_tagged": "app.current_user={user} for commit on {layer}",
        "hook.exec_error": "Commit tagging failed ({error})",

        # -- QGIS PG connection --
        "pg.configured": "QGIS connection '{name}' configured",
        "pg.already_configured": "QGIS connection 'constructel_bridge' already set up — skipped",

        # -- External services --
        "services.registered": "{count} external service(s) added (WMTS / XYZ / WFS). "
                               "Check the Browser panel.",

        # -- Layer datasource check --
        "layers.bad_host": "{count} layer(s) still point to localhost ({names}). "
                           "Re-save the project with the correct server ({host}).",

        # -- Language dialog --
        "lang.restart": "Language changed to {lang}. Restart QGIS or reconnect for full effect.",
        "lang.applied": "Language switched to {lang}. Forms, aliases and dropdowns updated.",

        # -- Load project from DB --
        "project.title": "Constructel Bridge - Load project",
        "project.none_found": "No QGIS projects found in the database.",
        "project.no_table": "No QGIS project storage found in the database.\n"
                            "Save a project first via Project > Save to > PostgreSQL.",
        "project.loaded": "Project '{name}' loaded successfully.",
        "project.load_error": "Error loading project '{name}':\n{error}",
        "project.list_error": "Error listing projects:\n{error}",

        # -- Init project --
        "init.group_basemaps": "Basemaps",
        "init.basemap_group_auto": "Automatic",
        "init.basemap_auto": "Automatic basemap (NGI gray, then UrbIS gray)",
        "init.basemap_auto_tip": "NGI Topo gray (whole country) at every scale; UrbIS FR gray (Brussels only) "
                                 "on top from 1:5,000 and closer.",
        "init.apply_styles": "Apply styles from database",
        "init.already_loaded": "Already loaded in project",
        "init.confirm_title": "Constructel Bridge - Initialize project",
        "init.confirm": "Initialize the current project with all Farois FTTH layers?\n\n"
                        "This will add layers, styles, relations and set CRS to EPSG:31370.",
        "init.success": "Project initialized: {count} layers, styles and relations configured.",
        "init.success_basemaps": "Basemaps added: {count}.",
        "init.nothing_added": "No layer added: already in the project or invalid (see the Constructel Bridge log).",
        "init.error": "Initialization error:\n{error}",
        "home.reorganized": "Project reorganized by operator (groups {operators} and Common): save it to keep this organization.",
        "home.reorganized_common": "Project reorganized (Common group): save it to keep this organization.",
        "home.load_partial": "Loading incomplete: failed for {operators} (see the log).",
        # -- Bridge 1.9: home screen (main click of the button) --
        "home.not_connected": "not connected",
        "home.connect": "Connect",
        "home.connect_to_see": "Connect to see the operators you have access to",
        "home.common_only": "No operator available: only the common layers can be loaded.",
        "home.suffix_checkbox": "Add the operator name to the layers",
        "home.loaded_title": "Already in the project:",
        "home.loaded_operator": "✓ {operator} · {count} layers",
        "home.loaded_common": "{count} common layers",
        "home.loaded_basemaps": "{count} basemaps",
        "home.tile_layers": "{count} layers",
        "home.tile_layer_one": "1 layer",
        "home.loaded_operator_one": "✓ {operator} · 1 layer",
        "home.loaded_common_one": "1 common layer",
        "home.loaded_basemaps_one": "1 basemap",
        "home.tile_done": "already loaded",
        "home.group_loaded": "already loaded",
        "home.row_operator": "By operator",
        "home.row_common": "Common",
        "home.row_all": "all",
        "home.row_none": "none",
        "home.show_expert": "Show all layers",
        "home.none_operator": "None — common layers only",
        "home.step_perimeter": "Scope",
        "home.step_presets": "Presets",
        "home.step_layers": "Layers",
        "home.my_presets": "My presets",
        "home.save_preset": "Save my selection…",
        "home.save_preset_prompt": "Preset name:",
        "home.options": "Options",
        "home.load_summary": "{layers} layers · {basemaps} basemaps",
        "home.btn_load": "Load",
        "home.tile.zones": "Zones",
        "home.tile.genie_civil": "Civil works",
        "home.tile.cables": "Cables",
        "home.tile.demand_points": "Demand points",
        "home.checkin_title": "Check-in",
        "home.checkin_profile": "Profile: {login}",
        "home.checkin_profile_offline": "Profile: available once connected",
        "home.checkin_plugins": "Recommended extensions",
        "home.checkin_sharing": "Constructel resources",
        "home.rs_configured": "Resource Sharing: Constructel repository configured",
        "home.rs_missing": "Resource Sharing: Constructel repository not configured",
        "home.fm_configured": "FilterMate: Constructel favorites repository configured",
        "home.fm_missing": "FilterMate: Constructel favorites repository not configured",
        "home.sharing_na": "extension not installed",
        "home.configure": "Configure",
        "home.checkin_full": "Redo the full check-in",
        "home.projects_title": "QGIS projects",
        "home.projects_search": "Search a project…",
        "home.projects_open": "Open",
        "home.projects_common": "Common",
        "home.projects_col_name": "Name",
        "home.projects_col_description": "Description",
        "home.projects_offline": "Connect to list the saved projects.",
        "home.projects_error": "The project list could not be read (details in the message log, Constructel Bridge tab).",
        "home.projects_refresh": "Refresh",
        "home.projects_refresh_tip": "Check the connection and reload the lists",
        "home.nav_load": "Load layers",
        "home.nav_projects": "QGIS projects",
        "home.nav_checkin": "Check-in",
        "home.nav_diagnostic": "Diagnostics",
        "home.tile.chantier": "Worksite",
        "home.tile.osiris": "OSIRIS",
        "home.tile.cadastre": "UrbIS cadastre",
        "home.tile.urbanisme": "Urban planning",

        # -- Bridge 1.9: Diagnostics (status menu entry, usable offline) --
        "diag.title": "Constructel Bridge - Diagnostics",
        "diag.running": "Checking…",
        "diag.section_connection": "Connection",
        "diag.version_ok": "Constructel Bridge plugin {installed}: up to date",
        "diag.version_update": "Constructel Bridge plugin {installed}: version {latest} is available",
        "diag.version_unknown": "Constructel Bridge plugin {installed}: Constructel repository unreachable or unreadable ({error})",
        "diag.plugin_ok": "Plugin {name}: installed and enabled",
        "diag.plugin_update": "Plugin {name}: update available",
        "diag.plugin_inactive": "Plugin {name}: installed but disabled",
        "diag.plugin_missing": "Plugin {name}: not installed",
        "diag.server_ok": "Farois server {host}:{port}: reachable, valid certificate",
        "diag.server_unreachable": "Farois server {host}:{port}: unreachable or not responding ({error})",
        "diag.server_tls_refused": "Farois server {host}:{port}: encrypted connection (TLS) refused",
        "diag.server_cert_invalid": "Farois server {host}:{port}: certificate rejected ({error})",
        "diag.identity_ok": "Personal login {login}: memorized, password stored in QGIS",
        "diag.identity_no_password": "Personal login {login}: password not stored on this workstation (Database connection)",
        "diag.identity_derived": "Personal login {login}: derived from the workstation user name, not yet confirmed by a connection",
        "diag.identity_none": "No usable personal login on this workstation: enter your Windows login in Database connection",
        "diag.action_install": "Install",
        "diag.action_update": "Update",
        "diag.action_activate": "Enable",
        "diag.action_plugin_manager": "Plugin manager",
        "diag.restart": "Run again",

        # -- Onboarding: Page 1 - User profile --
        "onboard.user.title": "User profile",
        "onboard.user.subtitle": "Your identity will be associated with every layer modification.",
        "onboard.user.welcome_new": "<b>Welcome!</b> You are a new user.<br>"
                                    "Your account has been created automatically in the Farois database.",
        "onboard.user.welcome_back": "<b>Welcome back!</b> Your account already exists in the Farois database.",
        "onboard.user.field_id": "Username:",
        "onboard.user.field_firstname": "First name:",
        "onboard.user.field_firstname_hint": "First name (optional)",
        "onboard.user.field_lastname": "Last name:",
        "onboard.user.field_lastname_hint": "Last name",
        "onboard.user.field_email": "Email:",
        "onboard.user.field_email_hint": "Email",
        "onboard.user.note": "<small>This information is stored in <code>ref.users</code> "
                             "and used to trace modifications.</small>",

        # -- Onboarding: Page 2 - Plugins --
        "onboard.plugins.title": "Recommended plugins",
        "home.rs_qgis4": (
            "Resource Sharing is not compatible with QGIS 4. Processing collections "
            "are available in Bridge > Resources; SVG symbols, QML styles and layout "
            "templates can be imported manually."
        ),
        "onboard.plugins.note_qgis4": (
            "<small>These plugins are installed from the official QGIS repository. "
            "Processing collections are available in Bridge > Resources. "
            "Resource Sharing is not compatible with QGIS 4: import SVG symbols, "
            "QML styles and layout templates manually. FTTH layer styles are loaded "
            "from the database by Bridge.</small>"
        ),
        "plugin.geocoding.desc": (
            "Search for an address or place with Nominatim (OpenStreetMap), "
            "or find an address from a point on the map."
        ),
        "plugin.streetview_qgis4.desc": (
            "Open Google Street View in a browser. Click two points on the map "
            "to choose the position and viewing direction."
        ),
        "onboard.plugins.subtitle": "These plugins are optional but improve the FTTH experience in QGIS.",
        "onboard.plugins.already_active": "{name}  [already installed and active]",
        "onboard.plugins.installed_inactive": "{name}  [installed, not active]",
        "onboard.plugins.note": "<small>Plugins will be installed from the official QGIS repository. "
                                "You can also install them manually via "
                                "<i>Extensions > Install/Manage Extensions</i>.</small>",

        # -- Plugin descriptions --
        "plugin.nominatim.desc": (
            "Address locator based on Nominatim (OpenStreetMap). "
            "Search for an address or place directly from the QGIS search bar and zoom to it."
        ),
        "plugin.filtermate.desc": (
            "Advanced multi-layer filtering. Quickly filter visible features "
            "across multiple layers simultaneously, ideal for isolating a POP zone or cable section."
        ),
        "plugin.qfieldsync.desc": (
            "Synchronization with QField (field application). "
            "Prepare a QGIS project for fieldwork, package PostGIS layers "
            "and synchronize modifications."
        ),
        "plugin.resource_sharing.desc": (
            "Resource sharing (QML styles, SVG symbols, layout templates). "
            "Download Constructel resources (FTTH layer styles) from the internal server. "
            "Essential for up-to-date styles."
        ),
        "plugin.streetview.desc": (
            "Google Street View integration in QGIS. "
            "Click on the map to open a Street View panorama at that location."
        ),
        "plugin.reloader.desc": (
            "Reloads a chosen plugin in one click. "
            "Useful for developers to quickly test changes without restarting QGIS."
        ),

        # -- Onboarding: Page 3 - Resource Sharing --
        "onboard.rs.title": "QGIS Resource Sharing",
        "onboard.rs.subtitle": "Constructel resource repository (QML styles, symbols, templates).",
        "onboard.rs.installed": "<b>QGIS Resource Sharing is installed.</b><br>"
                                "The Constructel repository will be configured automatically.",
        "onboard.rs.not_installed": "<b>QGIS Resource Sharing is not installed.</b><br>"
                                    "Install it via the previous page or manually, "
                                    "then re-run onboarding to configure the repository.",
        "onboard.rs.repo_name": "Repository name:",
        "onboard.rs.repo_url": "URL:",
        "onboard.rs.auto_configure": "Configure this repository automatically",
        "onboard.rs.note": "<small>This repository contains layer styles, SVG symbols "
                           "and layout templates specific to the Farois FTTH project.<br>"
                           "Internal server URL: <code>http://192.168.160.31:9080/</code></small>",

        # -- Onboarding: Page 4 - FilterMate Sharing --
        "onboard.fm.title": "FilterMate — Shared favorites",
        "onboard.fm.subtitle": "Constructel git server (push/pull of FilterMate filter favorites).",
        "onboard.fm.installed": "<b>FilterMate is installed.</b><br>"
                                "The Constructel git remote will be added to FilterMate's "
                                "favorites_sharing extension.",
        "onboard.fm.not_installed": "<b>FilterMate is not installed.</b><br>"
                                    "Install it on the previous page or via "
                                    "<i>Plugins > Manage and Install Plugins</i>, "
                                    "then re-run onboarding.",
        "onboard.fm.repo_name": "Repo name:",
        "onboard.fm.repo_url": "Git URL:",
        "onboard.fm.branch": "Branch:",
        "onboard.fm.collection": "Target collection:",
        "onboard.fm.auto_configure": "Configure this repo automatically",
        "onboard.fm.note": "<small>Adds an entry under "
                           "<code>EXTENSIONS.favorites_sharing.remote_repos</code> "
                           "in <code>FilterMate/config.json</code>. Bundles will be pushed to "
                           "<code>collections/filtermate/filter_mate/favorites/</code> "
                           "in the bare repo. Authentication is left empty — set it via "
                           "FilterMate's repo manager dialog if the server requires it.</small>",

        # -- Onboarding: Page 5 - External services --
        "onboard.services.title": "External map services",
        "onboard.services.subtitle": "WMTS, XYZ and WFS connections added automatically to QGIS.",
        "onboard.services.note": "<small>These connections are registered in QGIS settings at plugin startup. "
                                 "They are available in the <b>Browser</b> panel under "
                                 "<i>WMS/WMTS</i>, <i>XYZ Tiles</i> and <i>WFS/OGC API - Features</i>.</small>",

        # -- Service descriptions --
        "service.streetview.desc": (
            "Google Streetview coverage layer. Shows areas where Street View "
            "imagery is available as a semi-transparent overlay."
        ),
        "service.urbis_wmts.desc": (
            "UrbIS regional base map for the Brussels-Capital Region (WMTS). "
            "Provides orthophotos, topographic maps and thematic layers from CIRB/CIBG."
        ),
        "service.cartoweb.desc": (
            "NGI/IGN CartoWeb topographic base map covering all of Belgium (WMTS). "
            "Multi-scale cartographic tiles from the National Geographic Institute."
        ),
        "service.urbis_wfs.desc": (
            "UrbIS cadastral vector data for the Brussels-Capital Region (WFS). "
            "Parcels, buildings and address points from the regional geoportal."
        ),

        # -- Onboarding: Page 6 - Summary --
        "onboard.summary.title": "Configuration complete",
        "onboard.summary.subtitle": "Summary of actions performed.",
        "onboard.summary.header": "<b>Actions performed:</b><ul>",
        "onboard.summary.footer": "</ul><br><i>You can re-run this wizard at any time via "
                                  "Database menu > Constructel Bridge > Initial setup.</i>",

        # -- Onboarding: Actions --
        "onboard.action.profile_updated": "Profile updated: {first_name} {last_name} ({email})",
        "onboard.action.profile_error": "Profile update error: {error}",
        "onboard.action.profile_offline": "Profile: available once connected",
        "onboard.action.no_plugins": "No additional plugins selected",
        "onboard.action.installer_unavailable": "Plugin installer unavailable ({error}). "
                                                "Install plugins manually via Extensions > Install.",
        "onboard.action.plugin_activated": "Plugin activated: {pid}",
        "onboard.action.plugin_installed": "Plugin installed: {pid}",
        "onboard.action.plugin_error": "Plugin error {pid}: {error}",
        "onboard.action.rs_not_installed": "QGIS Resource Sharing not installed — repository not configured",
        "onboard.action.rs_updated": "Repository '{name}' updated: {url}",
        "onboard.action.rs_exists": "Repository '{name}' already configured",
        "onboard.action.rs_added": "Repository '{name}' added: {url}",
        "onboard.action.fm_not_installed": "FilterMate not installed — favorites sharing not configured",
        "onboard.action.fm_added": "FilterMate remote 'Constructel' added: {url}",
        "onboard.action.fm_updated": "FilterMate remote 'Constructel' updated: {url}",
        "onboard.action.fm_read_error": "FilterMate config read error: {error}",
        "onboard.action.fm_write_error": "FilterMate config write error: {error}",
        "onboard.action.fm_git_system": "Using system git: {path}",
        "onboard.action.fm_git_portable_existing": "Using existing portable git: {path}",
        "onboard.action.fm_git_missing_unix": "git not found in PATH — install via your package manager (e.g. apt install git)",
        "onboard.action.fm_git_installer_missing": "FilterMate portable git installer not importable ({error})",
        "onboard.action.fm_git_unsupported": "Portable git auto-install only supported on Windows",
        "onboard.action.fm_git_downloading": "Downloading portable Git for FilterMate…",
        "onboard.action.fm_git_downloading_pct": "Downloading portable Git for FilterMate… {pct}%",
        "onboard.action.fm_git_installed": "Portable git installed: {path}",
        "onboard.action.fm_git_install_failed": "Portable git install failed: {error}",
        "onboard.action.fm_restart_needed": "Note: FilterMate must be reloaded (or QGIS restarted) for the new repo to appear in the repo manager.",
        "onboard.action.onboarding_done": "Onboarding marked as complete",

        # -- Wizard --
        "wizard.title": "Constructel Bridge - Initial setup",

        # -- mTLS diagnostics --
        "mtls.cert_missing": "Client certificate file not found.",
        "mtls.key_missing": "Client certificate private key file not found.",
        "mtls.chain_invalid": "Client certificate is not signed by the configured CA.",
        "mtls.expired": "Client certificate has expired.",
        "mtls.not_yet_valid": "Client certificate is not yet valid.",
        "mtls.missing_client_auth_eku": "Client certificate lacks the clientAuth extended key usage.",
        "mtls.not_configured": "mTLS is not configured (no client certificate).",
        "mtls.cert_required_by_server": "The server requires a valid client certificate, but ours was refused or is not configured.",
        "mtls.pgpass_unwritable": "Cannot write the password file ({path}) - mTLS setup aborted.",
        "mtls.activation_failed": "mTLS activation failed (PKI configuration not stored).",

        # -- Bridge 1.8: personal (nominative) PostgreSQL login via AD --
        "menu.retry_nominal": "Retry my personal access",
        "menu.retry_nominal_shared": "Retry my personal access (shared login in use)",
        "dialog.login": "Login:",
        "dialog.login_placeholder": "Windows login (e.g. jdupont)",
        "dialog.login_invalid": "Invalid login: lowercase letters, digits, . _ - (e.g. jdupont; DOMAIN\\jdupont and jdupont@domain are accepted).",
        "dialog.reprompt": "Access refused for {login}: wrong password, or QGIS access not yet activated by a Farois administrator. Enter your Windows password again (asked only once).",
        "conn.established_nominal": "Connection established as {login} (personal login)",
        "conn.connected_nominal": "Connected as {login} - {scope}",
        "nominal.banner": "{reason}. Shared login in use meanwhile - Constructel Bridge > Retry my personal access.",
        "nominal.reason_login_disabled": "Your personal QGIS access is not active: ask a Farois admin for it",
        "nominal.reason_auth_refused": "Personal access refused for {login} (password, or access not yet activated by a Farois administrator)",
        "nominal.reason_unavailable": "Personal access could not be checked (server, network or AD directory unavailable, see the log)",
        "nominal.reason_local_setup": "Personal access impossible on this workstation (QGIS authentication manager or server certificate unavailable, see the log)",
        "nominal.reason_no_password": "Personal access not tried (Windows password not entered)",
        "nominal.retry_failed": "{reason}. The current session is kept.",
        "nominal.no_fallback": "{reason}. No shared login is available: QGIS is not connected to Farois.\n{error}",
        "nominal.login_unusable": "Workstation user name '{user}' cannot be a PostgreSQL login: personal access skipped.",
        "nominal.ca_import_failed": "Cannot import the Farois server certificate authority into the QGIS authentication database: personal access impossible (verify-full is mandatory).",
        "nominal.retry_ok": "Personal access active: {login}",
        "nominal.mode_shared": "shared login ({user})",
        "nominal.mode_nominal": "personal login ({login})",
        "scope.all": "full network",
        "scope.none": "no MRO/POP perimeter: network layers are empty",
        "scope.mro": "{count} MRO: {names}",
        "scope.pop": "{count} POP: {names}",
        "scope.sep": "; ",
        "scope.readonly": "read only",
        "scope.unknown": "perimeter unknown",
        "scope.layers_locked": "{count} network layer(s) set read-only: your account is read-only (Farois role without network write). Ask an administrator (Farois, Admin › Users).",
        "scope.layers_lock_busy": "Layer(s) being edited, not set read-only: {names} (the server will refuse the write).",
        "scope.write_refused": "Write refused by the server on {layer} (perimeter or rights, see the log).",
        "scope.write_refused_perimeter": "Write not allowed on this perimeter ({layer}): ask an administrator to tick “write” on your MRO/POP (Farois, Admin › Users › Perimeter).",
        "scope.write_refused_right": "Write refused by the server on {layer}: missing write right.",
        "scope.write_none": "Write not allowed on this perimeter: ask an administrator to tick “write” on your MRO/POP (Farois, Admin › Users › Perimeter).",
        "scope.write_none_short": "write: no MRO/POP ticked",
        "scope.write_scoped": "write on {dims}",
        "scope.write_all": "write on the whole perimeter",
        "home.projets_row": "Business projects",
        "home.projets_no_operator": "No operator",
        "home.projet_tooltip": "Linked for information to {operator} · {count} layers",
        "home.projet_tooltip_none": "{count} layers",
        "home.loaded_projets": "{count} business project layers",
        "home.loaded_projets_one": "1 business project layer",
        "project.neutralized": "{count} embedded code items neutralised (macros, actions, functions, forms, passwords)",
        "project.unsafe_refused": "The QGIS project “{name}” was not opened: its content is unreadable or unsafe.",
        "project.qgis_not_found": "The QGIS project “{name}” cannot be found: it was deleted, or you no longer have access to it.",
        "project.crs_restored": "Project CRS restored ({crs}): the project was saved with a newer QGIS ({version}), which this QGIS does not fully read. Save shared projects with the oldest QGIS version used by the team.",
        "save.done": "QGIS project “{name}” saved (version {version})",
        "people.placeholder": "Search for a person (3 characters minimum)",
        "people.min_chars": "3 characters minimum",
        "people.search_error": "Search unavailable",
        "people.max_reached": "{count} people at most",
        "people.right_open": "can open",
        "people.right_edit": "can edit",
        "people.remove": "Remove",
        "save.title": "Save the current project",
        "save.name": "QGIS project name",
        "save.description": "Description",
        "save.projet": "Business project",
        "save.projet_none": "None",
        "save.visibility": "Visibility",
        "save.private": "Only me",
        "save.projet_members": "Everyone with access to the business project {projet}",
        "save.projet_members_any": "Everyone with access to the business project",
        "save.people": "Selected people",
        "save.visibility_unchanged": "Updating an existing QGIS project: its visibility does not change (use “Share…” to change it).",
        "save.button": "Save",
        "save.cancel": "Cancel",
        "save.name_taken": "This name is already used by a QGIS project you cannot edit.",
        "save.gone": "This QGIS project was deleted, or you can no longer edit it. Save it under another name.",
        "save.nominative": "Saving requires your personal login (nominative connection).",
        "save.projet_denied": "Link refused: you do not (or no longer) have access to this business project.",
        "save.invalid": "Save refused: {message}",
        "save.too_large": "Project too large (256 MiB at most).",
        "save.error": "Save failed: {message}",
        "save.unsafe_intro": "Save refused: the project embeds code or a secret. Remove:",
        "save.finding_layer": "layer “{layer}”:",
        "save.finding_macros": "project Python macros (Project > Properties > Macros)",
        "save.finding_expression_functions": "embedded Python expression functions",
        "save.finding_action": "action {detail} (Python code or system command)",
        "save.finding_form_init": "Python form init code ({detail})",
        "save.finding_password": "clear-text password in the data source",
        "save.finding_python_file": "Python file in the archive ({detail})",
        "save.name_empty": "Give the QGIS project a name.",
        "save.name_too_long": "200 characters at most.",
        "save.name_control": "Control characters (tab, line break) are not allowed.",
        "save.name_spaces": "No space at the start or end of the name.",
        "save.empty_project": "The current project is empty.",
        "conflict.title": "Version conflict",
        "conflict.changed": "The QGIS project “{name}” was changed since you opened it.",
        "conflict.exists": "A QGIS project “{name}” already exists and you can edit it.",
        "conflict.rename": "Save under another name…",
        "conflict.overwrite": "Overwrite",
        "conflict.cancel": "Cancel",
        "share.title": "Share the QGIS project “{name}”",
        "share.projet_members": "Everyone with access to the business project {projet}",
        "share.who": "Who has access",
        "share.add": "Add people",
        "share.inoperant": "No effect: this person no longer has access to the business project or no active login",
        "share.apply": "Apply",
        "share.close": "Close",
        "share.restore": "Restore",
        "share.list_error": "The share list could not be read.",
        "share.ineligible_one": "Sharing refused: 1 person cannot receive this project (no access to the business project or inactive login).",
        "share.ineligible": "Sharing refused: {count} people cannot receive this project (no access to the business project or inactive login).",
        "share.denied": "Sharing is reserved to the owner, who must still have access to the business project.",
        "share.error": "Sharing failed: {message}",
        "share.partial": "{done} steps applied before the error; the following ones were not.",
        "share.done": "Sharing updated.",
        "delete.title": "Delete the QGIS project",
        "delete.confirm": "Permanently delete the QGIS project “{name}” and its shares? This cannot be undone.",
        "delete.done": "QGIS project deleted.",
        "delete.missing": "QGIS project not found (already deleted?).",
        "delete.denied": "Deletion is reserved to the owner.",
        "delete.error": "Deletion failed: {message}",
        "qgis.section_mine": "My projects ({count})",
        "qgis.section_shared": "Shared with me ({count})",
        "qgis.section_published": "Published ({count})",
        "qgis.published_unattached": "No business project",
        "qgis.col_projet": "Business project",
        "qgis.col_detail": "Details",
        "qgis.badge_private": "private",
        "qgis.badge_shared_one": "shared with 1 person",
        "qgis.badge_shared": "shared with {count} people",
        "qgis.badge_projet": "everyone with access to {projet}",
        "qgis.badge_published": "published",
        "qgis.from_owner": "from {owner}",
        "qgis.can_edit": "can edit",
        "qgis.can_open": "can open",
        "qgis.nominative_required": "Your QGIS projects are available with your personal login (nominative connection).",
        "qgis.legacy_projet_group": "QGIS projects (projet schema)",
        "qgis.save_current": "Save the current project…",
        "qgis.share": "Share…",
        "qgis.delete": "Delete",
        "save.share_refused_one": "QGIS project saved; sharing refused for 1 person",
        "save.share_refused": "QGIS project saved; sharing refused for {count} people",
        "save.share_failed": "The visibility could not be applied ({message}); use “Share…” to set it.",
        "save.finding_embedded_project": "layer or group embedded from another project file ({detail})",
        "disquette.conflict": "The QGIS project “{name}” was changed elsewhere since you opened or last saved it: nothing was overwritten and your changes are still in QGIS. To keep them, use the Bridge's “Save the current project…” (overwrite or another name) or “Save As…” (local copy).",
        "disquette.read_only": "You can open the QGIS project “{name}” but not edit it: nothing was saved. Use “Save As…” (local copy) or the Bridge's “Save the current project…” under another name.",
        "disquette.detached": "The current project is no longer linked to the QGIS project “{name}” in the database: nothing was saved. Reopen it from the Bridge, or use “Save As…” or the Bridge's “Save the current project…”.",
        "disquette.refused": "{reason}\nNothing was saved in the database; your changes are still in QGIS.",
        "disquette.open_via_bridge": "This QGIS project is stored in the database: open it from Constructel Bridge (QGIS projects page).",
        "disquette.open_offline": "Connect to the Bridge with your personal login, then reopen the QGIS project “{name}” from the QGIS projects page.",
        "disquette.unavailable": "Constructel Bridge is not loaded: nothing was saved. Use “Save As…” for a local copy.",
        # -- Ressources Constructel (2.3) --
        "res.group_catalogue": "Constructel catalogue",
        "res.status_read": "Catalogue read on {date}",
        "res.status_offline": "Offline · copy from {date}",
        "res.status_syncing": "Reading the catalogue…",
        "res.status_never": "Catalogue never read: check your access to the Constructel network, then re-read.",
        "res.state_ok": "Up to date",
        "res.state_kept_hash": "Update refused (fingerprint mismatch): version {version} kept",
        "res.state_kept_download": "Update not downloaded: version {version} kept",
        "res.state_unavailable_hash": "Unavailable: fingerprint mismatch",
        "res.state_unavailable_download": "Unavailable: not downloaded",
        "res.state_unavailable_altered": "Unavailable: local copy modified, re-read the catalogue",
        "res.state_load_error": "Unavailable: loading error (see the Constructel Bridge log)",
        "res.duplicate_help_rs": "This tool is also installed by Resource Sharing (script:{name}) and appears twice in the Processing Toolbox. To remove the duplicate: Plugins › Resource Sharing › Installed, uninstall the collection. A model that calls script:{name} must then call constructel:{name}. The Bridge deletes nothing by itself.",
        "res.duplicate_help_folder": "This tool is also in the Processing scripts folder of your QGIS profile (script:{name}) and appears twice in the Processing Toolbox. To remove the duplicate, delete that file from the scripts folder (Settings › Options › Processing › Scripts). A model that calls script:{name} must then call constructel:{name}. The Bridge deletes nothing by itself.",
        "res.details_title": "{name} — details",
        "res.details_version": "Version",
        "res.details_sha": "Fingerprint (sha256)",
        "res.details_source": "Source",
        "res.details_author": "Author of this version",
        "res.details_copy": "Local copy",
        "res.details_algorithms": "Algorithms",
        "res.details_files": "Files",
        "res.details_binary": "Binary file: not shown.",
        "menu.resources": "Constructel resources",
        "res.state_qgis_version": "Unavailable: requires QGIS {version}",
        # -- Bridge 2.4 : dock par collection --
        "res.group_mine": "My resources outside collections",
        "res.state_offline_missing": "Unavailable: content not retrieved, re-read",
        "res.add_file": "Publish a file…",
        "res.add_to_title": "Add to Bridge collection",
        "res.added_to": "“{name}” added to the collection “{collection}”.",
        "res.delete_title": "Delete the resource",
        "res.delete_confirm": "Delete “{name}”? It will disappear from: {collections}. This cannot be undone.",
        "res.delete_confirm_private": "Delete “{name}”? This cannot be undone.",
        "res.deleted": "Resource “{name}” deleted.",
        "res.trust_title": "Trust “{name}”?",
        "res.trust_warning": "This script was written by {author}. It will only run after you agree to this version.",
        "res.trust_accept": "Trust this version",
        "res.trust_cancel": "Cancel",
        "res.trust_version_changed": "This resource changed while you were reading it: nothing was accepted. Check the new version.",
        "res.details_date": "Version date",
        "res.menu_refresh": "Refresh resources",
        "res.menu_review": "Resources to approve…",
        "res.menu_review_count": "Resources to approve ({count})…",
        "res.menu_log": "Resources log",
        "res.pending_notice": "Shared resources awaiting your approval: {count}. They will only be loaded into Processing once you trust their version.",
        "res.review_button": "Review…",
        "res.review_none": "No resource awaiting your approval.",
        "res.review_done": "Resources approved and available in Processing (Constructel provider): {count}.",
        "res.widened_notice": "A collection owner widened the visibility after you added your resources ({count} concerned): remove them from the collection or click « Seen ».",

        # -- Bridge 2.4 : collections, visibilite --
        "coll.vis_projet_all": "{code} entitled users",
        "coll.vis_projet_restricted": "business project {code}, chosen people",
        "coll.vis_qgis": "QGIS project {name}",
        "coll.vis_readers": "{count} reader(s)",
        "coll.vis_contributors": "{count} contributor(s)",
        "coll.vis_members_unknown": "people chosen by the owner",
        "coll.vis_private": "only me",

        # -- Bridge 2.4 : collections, dialogues --
        "coll.add_title": "Add “{name}” to a collection",
        "coll.update_title": "Update “{name}”",
        "coll.collection": "Collection:",
        "coll.also_add_to": "Also add to:",
        "coll.none": "(none)",
        "coll.new_inline": "+ New collection…",
        "coll.resource_name": "Resource name:",
        "coll.description": "Description:",
        "coll.attachments": "Attached files:",
        "coll.attach": "+ Attach",
        "coll.attach_remove": "Remove selected file",
        "coll.attach_title": "Files to attach",
        "coll.attach_filter": "Attachments (*.svg *.qml *.png *.txt *.md *.json *.csv)",
        "coll.visible_from": "Visible to: {parts}",
        "coll.visible_unchanged": "Visibility unchanged (same collections)",
        "coll.no_collection": "You have no collection yet: create one with “+ New collection…”.",
        "coll.present_in": "Present in: {names}",
        "coll.present_none": "no collection (only you see it)",
        "coll.cancel": "Cancel",
        "coll.add_button": "Add",
        "coll.update_button": "Update",
        "coll.new_title": "New Bridge collection",
        "coll.collection_name": "Collection name:",
        "coll.projet": "Business project:",
        "coll.projet_none": "(none)",
        "coll.projet_fixed": "Set at creation: the collection is then restricted to the entitled users of this project.",
        "coll.share_project": "Share with all entitled users",
        "coll.qgis_project": "QGIS project:",
        "coll.qgis_none": "(none)",
        "coll.people": "Readers and contributors:",
        "coll.role_reader": "reader",
        "coll.role_contributor": "contributor",
        "coll.create_button": "Create",
        "coll.conflict_title": "Resource already published",
        "coll.conflict_exists": "You already published a resource named “{name}”.",
        "coll.conflict_changed": "The resource “{name}” was updated from another computer since it was read.",
        "coll.conflict_update_existing": "Update the existing resource",
        "coll.conflict_other_name": "Choose another name",
        "coll.conflict_overwrite": "Overwrite",
        "coll.conflict_save_as": "Save under another name",

        # -- Bridge 2.4 : collections, messages --
        "coll.offline": "Bridge collections need a database connection: use Constructel Bridge › Database connection.",
        "coll.nominative_required": "Publishing to a Bridge collection requires your personal login (Windows account): you are connected with the shared login. Sign in again with your personal login via Constructel Bridge › Database connection.",
        "coll.published": "“{name}” published in the collection “{collection}”.",
        "coll.updated": "“{name}” updated in Bridge.",
        "coll.updated_added": "“{name}” updated and added to the collection “{collection}”.",
        "coll.choose_other_name": "Choose another name for the resource, then confirm again.",
        "coll.created_partially": "The collection was created, but its {step} could not all be set:",
        "coll.step_contributors": "contributors",
        "coll.step_readers": "readers",
        "coll.step_qgis": "QGIS project",
        "coll.err_conflict": "This element was changed from another computer: read it again, then retry.",
        "coll.err_name_taken": "You already have a resource with this name.",
        "coll.err_collection_name_taken": "You already have a collection with this name: choose another one.",
        "coll.err_gone": "This element no longer exists or is no longer visible to you.",
        "coll.err_coll_not_found": "This collection no longer exists or is no longer visible to you.",
        "coll.err_resource_not_found": "This resource no longer exists or is no longer visible to you.",
        "coll.err_coll_not_owner": "Only the owner of the collection can do this.",
        "coll.err_not_owner": "Only the author of the resource can do this.",
        "coll.err_denied": "The database refused this operation for your account.",
        "coll.publication_suspended": "Script sharing is suspended; approved scripts are distributed by IT.",
        "coll.err_not_contributor": "You are neither the owner nor a contributor of this collection.",
        "coll.err_projet_denied": "You have no access to this business project.",
        "coll.err_qgis_denied": "You cannot edit this QGIS project.",
        "coll.err_ineligible": "{count} person(s) are not entitled users of the business project of this collection.",
        "coll.err_successor_ineligible": "The successor is not an entitled user of the business project of one of the collections.",
        "coll.err_bad_path": "An attached file name is not accepted by the database.",
        "coll.err_bad_content": "The content of the file is not accepted by the database (UTF-8 text, model in XML).",
        "coll.err_kind_fixed": "The type of a resource is set at creation: publish it under another name.",
        "coll.err_not_attached": "Sharing with all entitled users requires a business project.",
        "coll.err_bad_name": "Invalid name: 1 to 100 characters, without control characters or leading/trailing spaces.",
        "coll.err_bad_kind": "Only scripts and models can be published.",
        "coll.err_projet_fixed": "The business project is set at creation.",
        "coll.err_invalid": "The database refused these values.",
        "coll.err_too_large": "A file is too large (1 MB at most).",
        "coll.err_too_many_files": "Too many attached files (20 at most).",
        "coll.err_error": "Unexpected database error: details are in the Constructel Bridge log.",
        "coll.err_main_unreadable": "The file can no longer be read (moved, deleted or larger than 1 MB).",
        "coll.err_main_empty": "The file is empty.",
        "coll.err_main_too_large": "The file is larger than 1 MB.",
        "coll.err_main_not_utf8": "The file is not UTF-8 text.",
        "coll.err_main_not_model": "This file is not a Processing model (.model3).",
        "coll.err_att_too_many": "{count} attached files at most.",
        "coll.err_att_bad_path": "Attached file not accepted: {path} (svg, qml, png, txt, md, json or csv; letters, digits, - and _; 3 sub-folders at most).",
        "coll.err_att_too_large": "Attached file larger than 1 MB: {path}",
        "coll.err_att_duplicate": "Two attached files have the same name: {path}",
        "coll.err_att_clash": "An attached file has the name of a folder: {path}",
        "coll.err_att_unreadable": "Attached file unreadable: {path}",

        # -- Bridge 2.4 : collections, menus contextuels --
        "menu.coll_add": "Add to Bridge collection…",
        "menu.coll_update": "Update in Bridge…",
        "menu.coll_new": "New Bridge collection…",
        "menu.coll_manage": "Manage Bridge collections…",
        "menu.coll_delete": "Delete from Bridge…",
        "menu.coll_add_other": "Add to another Bridge collection…",
        "coll.err_unexpected": "Bridge collections: unexpected error, details are in the Constructel Bridge log.",
        "coll.err_source_unreadable": "This script or model cannot be published: file not found, unreadable, larger than 1 MB or without a Processing algorithm.",
        "coll.manage_title": "Manage Bridge collections",
        "coll.settings": "Settings",
        "coll.members": "Readers and contributors",
        "coll.members_error": "The list of readers and contributors could not be read: reopen this dialog later (details in the Constructel Bridge log).",
        "coll.members_add": "Add people:",
        "coll.member_inoperant": "no access to the business project",
        "coll.member_remove": "Remove",
        "coll.resources": "Resources",
        "coll.res_empty": "No resource in this collection.",
        "coll.res_unknown": "(unreadable resource)",
        "coll.res_version": "v{version} · {date} · {sha}",
        "coll.res_widened": "wider visibility",
        "coll.res_update": "Update…",
        "coll.res_remove": "Remove from collection",
        "coll.res_ack": "Seen",
        "coll.save": "Save",
        "coll.delete": "Delete collection",
        "coll.leave": "Leave collection",
        "coll.close": "Close",
        "coll.none_visible": "No visible collection: create one with “New Bridge collection…”.",
        "coll.widen_title": "Widen the collection's visibility",
        "coll.widen_confirm": "This collection contains resources by other authors: {authors}. They will be visible to a wider audience; each author will see the “wider visibility” badge and can remove their resource. Continue?",
        "coll.delete_title": "Delete the collection",
        "coll.delete_confirm": "Delete the collection “{name}”? Its readers and contributors will lose access to it. The resources are not deleted: they stay in their authors' “My resources”.",
        "coll.leave_title": "Leave the collection",
        "coll.leave_confirm": "Leave the collection “{name}”? Your resources will be removed from this collection (they stay in “My resources”).",
        "coll.saved": "Collection “{name}” saved.",
        "coll.deleted": "Collection “{name}” deleted; its resources stay in “My resources”.",
        "coll.left": "You left the collection “{name}”.",
        "coll.err_read": "Bridge collections could not be read: try again (details in the Constructel Bridge log).",
        "coll.update_pick_title": "Script or model file to publish",
        "coll.update_pick_filter": "Processing scripts and models (*.py *.model3)",
        "coll.none_visible_ask": "No visible collection. Create a new Bridge collection now?",
        "coll.saved_partially": "Part of the settings was saved (your input is kept);",

        # -- Bridge 2.4 : collections, revue --
        "coll.err_remote_unreadable": "The files already attached to this resource could not be read again (they would be lost): retry, or attach them again.",
    },

    # =====================================================================
    # FRANCAIS
    # =====================================================================
    "fr": {
        'perf.incomplete': 'Détection mémoire incomplète : le profil prudent Léger est recommandé. Vous pouvez choisir un profil manuellement.',
        'perf.hardware': 'Détection : {ram} de RAM ; {cpus} processeurs logiques. Recommandé : {recommended}.\nChoix : {selected} ; cache jusqu’à {cache} lignes ; jusqu’à {threads} threads QGIS (plafonds existants plus bas conservés).',
        'perf.unknown': 'inconnu',
        'perf.comfort': 'Confort · 32 Go et plus',
        'perf.balanced': 'Équilibré · environ 16 Go',
        'perf.light': 'Léger · environ 8 Go',
        'perf.recommended': 'Recommandé pour ce poste',
        'perf.choice': 'Profil (choix manuel possible)',
        'perf.apply_manual': 'Appliquer le profil choisi',
        "perf.editing": 'Terminez ou annulez l’édition de {layer} avant d’activer le profil. Aucun réglage du poste n’a changé.',
        'perf.title': 'Profil de performance',
        'perf.description': 'Choisissez un profil de performance adapté à la RAM physique et aux processeurs logiques détectés sur ce poste.',
        'perf.settings_detail': 'Tables : objets visibles, cache et threads plafonnés. Rouvrez les tables après application. Le plafond de threads concerne aussi Processing.',
        'perf.project_detail': 'Léger/Équilibré limitent le rendu détaillé. Confort retrouve l’affichage initial sans activer les couches initialement décochées. Changer de profil remplace les ajustements d’échelle/visibilité ultérieurs.',
        'perf.scope': 'Seul ce clic applique les changements. Les réglages du poste persistent ; l’affichage concerne le projet ouvert. Enregistrez-le pour garder sa restauration. Les triggers serveur lors de l’enregistrement d’une couche restent inchangés.',
        'perf.apply': 'Appliquer le profil recommandé',
        'perf.restore': 'Restaurer les réglages précédents',
        'perf.close': 'Fermer',
        'perf.status': 'Poste : {profile}. Projet ouvert : {layers} couches suivies.\nTable attributaire : {mode} ; cache : {cache} lignes ; threads QGIS : {threads}.',
        'perf.active': 'profil d’optimisation mémorisé',
        'perf.previous': 'réglages personnalisés / précédents',
        'perf.visible': 'objets visibles',
        'perf.selected': 'objets sélectionnés',
        'perf.all': 'tous',
        'perf.automatic': 'automatique',
        'perf.applied': 'Profil appliqué au poste et à {layers} couches du projet ouvert. Aucun fichier de projet n’a été enregistré.',
        'perf.restored': 'Réglages précédents du poste et de {layers} couches du projet ouvert restaurés. Les autres projets enregistrés sont inchangés.',
        'perf.error': 'Impossible de modifier le profil : {error}',
        # -- Menu / Actions --
        "menu.connect": "Connexion base de donnees",
        "menu.status": "Statut et diagnostic",
        "menu.onboarding": "Configuration initiale",
        "menu.load_project": "Charger un projet",
        "menu.init_project": "Accueil · charger les couches",
        "menu.language": "Langue",

        # -- Bridge 2.5 : filtre OSIRIS sur l'emprise du projet --
        "osiris_filter.action": "Filtrer OSIRIS sur l'emprise du projet",
        "osiris_filter.action_no_operator": "Filtrer OSIRIS sur l'emprise du projet (projet sans opérateur)",
        "osiris_filter.action_no_footprint": "Filtrer OSIRIS sur l'emprise du projet ({operators} : aucune emprise en base)",
        "osiris_filter.tooltip": "N'affiche que les objets OSIRIS qui concernent {operators} (emprise calculée par Farois). Un filtre posé à la main n'est jamais modifié.",
        "osiris_filter.tooltip_no_operator": "Aucun opérateur dans ce projet : tout OSIRIS reste affiché.",
        "osiris_filter.tooltip_no_footprint": "{operators} : aucune emprise en base, tout OSIRIS reste affiché.",
        "osiris_filter.enabled": "Filtre OSIRIS activé ({operators}) : {count} couche(s) filtrée(s).",
        "osiris_filter.enabled_none": "Filtre OSIRIS activé ({operators}) : aucune couche OSIRIS filtrable dans le projet pour l'instant, il s'appliquera aux couches OSIRIS chargées ensuite.",
        "osiris_filter.without_footprint": "{operators} : aucune emprise en base, non pris en compte.",
        "osiris_filter.disabled": "Filtre OSIRIS désactivé : tout OSIRIS est de nouveau affiché ({count} couche(s)).",
        "osiris_filter.user_filter": "Couche(s) OSIRIS avec un filtre personnel, laissée(s) telle(s) quelle(s) : {names}.",
        "osiris_filter.editing": "Couche(s) OSIRIS en cours d'édition : {names}. Leur filtre sera ajusté dès la fin de l'édition.",
        "osiris_filter.action_unavailable": "Filtrer OSIRIS sur l'emprise du projet (emprise indisponible : décocher pour tout afficher)",
        "osiris_filter.tooltip_uncheck": "Un filtre OSIRIS du Bridge est encore posé sur ce projet : décochez pour le retirer et tout afficher.",
        "osiris_filter.unavailable": "Emprise OSIRIS illisible dans cette base : filtre non activé, tout OSIRIS reste affiché.",
        "osiris_filter.repaired": "Filtre OSIRIS retiré : cette base ne fournit pas l'emprise précalculée ({names}).",
        "osiris_filter.no_column": "Couche(s) OSIRIS sans emprise précalculée, affichée(s) en entier : {names}.",
        "osiris_filter.refused": "Filtre OSIRIS refusé par QGIS : {names} (détail dans le journal Constructel Bridge).",

        # -- Connection dialog --
        "dialog.title": "Constructel Bridge - Connexion",
        "dialog.header": "<b>Connexion a la base Farois FTTH</b><br>"
                         "<small>Login nominatif : ton compte Windows (AD)</small>",
        "dialog.server": "Serveur:",
        "dialog.port": "Port:",
        "dialog.database": "Base:",
        "dialog.role": "Role:",
        "dialog.password": "Mot de passe:",
        "dialog.password_placeholder": "Mot de passe Windows (AD)",
        "dialog.show_password": "Afficher le mot de passe",
        "dialog.hide_password": "Masquer le mot de passe",
        "dialog.save_password": "Retenir le mot de passe",

        # -- Connection messages --
        "conn.failed": "Connexion impossible:\n{error}",
        "conn.lost_failed": "La connexion à la base a été perdue (veille, verrouillage ou coupure réseau) et n'a pas pu être rouverte : {error}. Les listes restent indisponibles : utilisez Constructel Bridge > Connexion base de donnees pour vous reconnecter.",
        "conn.established": "Connexion etablie (ftth_editor)",
        "conn.connected_as": "Connecte en tant que {user}",

        # -- Status --
        "status.not_connected": "Non connecte.\nUtilisez Constructel Bridge > Connexion base de donnees.",
        "status.connected_to": "Connecte a: {host}:{port}/{dbname}\n"
                               "Role: {user}\n"
                               "Utilisateur: {bridge_user}\n"
                               "User ID: {bridge_user_id}\n"
                               "Hooks actifs: {hooks}",

        # -- User registration --
        "user.existing": "Utilisateur existant: {username} (id={user_id})",
        "user.created": "Utilisateur cree: {username} (id={user_id})",
        "user.error": "Erreur registration user: {error}",

        # -- Hooks --
        "hook.installed": "Hook installe: {layer}",
        "hook.all_installed": "Hooks d'edition installes sur les couches",
        "hook.commit_tagged": "app.current_user={user} pour commit sur {layer}",
        "hook.exec_error": "Marquage du commit impossible ({error})",

        # -- QGIS PG connection --
        "pg.configured": "Connexion QGIS '{name}' configuree",
        "pg.already_configured": "Connexion QGIS 'constructel_bridge' deja en place — ignoree",

        # -- External services --
        "services.registered": "{count} service(s) externe(s) ajoute(s) (WMTS / XYZ / WFS). "
                               "Consultez le panneau Sketcher.",

        # -- Layer datasource check --
        "layers.bad_host": "{count} couche(s) pointent encore vers localhost ({names}). "
                           "Re-sauvegardez le projet avec le bon serveur ({host}).",

        # -- Language dialog --
        "lang.restart": "Langue changee en {lang}. Redemarrez QGIS ou reconnectez-vous pour un effet complet.",
        "lang.applied": "Langue basculee en {lang}. Formulaires, alias et listes deroulantes mis a jour.",

        # -- Load project from DB --
        "project.title": "Constructel Bridge - Charger un projet",
        "project.none_found": "Aucun projet QGIS trouve dans la base de donnees.",
        "project.no_table": "Aucun stockage de projet QGIS trouve dans la base.\n"
                            "Sauvegardez d'abord un projet via Projet > Enregistrer sous > PostgreSQL.",
        "project.loaded": "Projet '{name}' charge avec succes.",
        "project.load_error": "Erreur au chargement du projet '{name}':\n{error}",
        "project.list_error": "Erreur lors du listage des projets:\n{error}",

        # -- Init projet --
        "init.group_basemaps": "Fonds de carte",
        "init.basemap_group_auto": "Automatique",
        "init.basemap_auto": "Fond automatique (NGI gris, puis UrbIS gris)",
        "init.basemap_auto_tip": "NGI Topo gris (tout le pays) à toutes les échelles ; UrbIS FR gris (Bruxelles "
                                 "seulement) par-dessus à partir du 1:5 000 et plus près.",
        "init.apply_styles": "Appliquer les styles depuis la base de donnees",
        "init.already_loaded": "Deja charge dans le projet",
        "init.confirm_title": "Constructel Bridge - Initialiser projet",
        "init.confirm": "Initialiser le projet courant avec toutes les couches Farois FTTH ?\n\n"
                        "Cela ajoutera les couches, styles, relations et definira le CRS a EPSG:31370.",
        "init.success": "Projet initialise : {count} couches, styles et relations configures.",
        "init.success_basemaps": "Fonds de plan ajoutés : {count}.",
        "init.nothing_added": "Aucune couche ajoutée : déjà dans le projet ou invalide (voir le journal Constructel Bridge).",
        "init.error": "Erreur d'initialisation :\n{error}",
        "home.reorganized": "Projet réorganisé par opérateur (groupes {operators} et Commun) : enregistre-le pour garder cette organisation.",
        "home.reorganized_common": "Projet réorganisé (groupe Commun) : enregistre-le pour garder cette organisation.",
        "home.load_partial": "Chargement incomplet : échec pour {operators} (voir le journal).",
        # -- Bridge 1.9 : écran d'accueil (clic principal du bouton) --
        "home.not_connected": "non connecté",
        "home.connect": "Se connecter",
        "home.connect_to_see": "Connecte-toi pour voir les opérateurs auxquels tu as accès",
        "home.common_only": "Aucun opérateur disponible : seules les couches communes peuvent être chargées.",
        "home.suffix_checkbox": "Ajouter le nom de l'opérateur aux couches",
        "home.loaded_title": "Déjà dans le projet :",
        "home.loaded_operator": "✓ {operator} · {count} couches",
        "home.loaded_common": "{count} couches communes",
        "home.loaded_basemaps": "{count} fonds de plan",
        "home.tile_layers": "{count} couches",
        "home.tile_layer_one": "1 couche",
        "home.loaded_operator_one": "✓ {operator} · 1 couche",
        "home.loaded_common_one": "1 couche commune",
        "home.loaded_basemaps_one": "1 fond de plan",
        "home.tile_done": "déjà chargé",
        "home.group_loaded": "déjà chargé",
        "home.row_operator": "Par opérateur",
        "home.row_common": "Commun",
        "home.row_all": "tout",
        "home.row_none": "rien",
        "home.show_expert": "Afficher toutes les couches",
        "home.none_operator": "Aucun — couches communes",
        "home.step_perimeter": "Périmètre",
        "home.step_presets": "Presets",
        "home.step_layers": "Couches",
        "home.my_presets": "Mes presets",
        "home.save_preset": "Enregistrer ma sélection…",
        "home.save_preset_prompt": "Nom du preset :",
        "home.options": "Options",
        "home.load_summary": "{layers} couches · {basemaps} fonds de plan",
        "home.btn_load": "Charger",
        "home.tile.zones": "Zones",
        "home.tile.genie_civil": "Génie civil",
        "home.tile.cables": "Câbles",
        "home.tile.demand_points": "Points de demande",
        "home.checkin_title": "Check-in",
        "home.checkin_profile": "Profil : {login}",
        "home.checkin_profile_offline": "Profil : disponible une fois connecté",
        "home.checkin_plugins": "Extensions recommandées",
        "home.checkin_sharing": "Ressources Constructel",
        "home.rs_configured": "Resource Sharing : dépôt Constructel configuré",
        "home.rs_missing": "Resource Sharing : dépôt Constructel non configuré",
        "home.fm_configured": "FilterMate : dépôt de favoris Constructel configuré",
        "home.fm_missing": "FilterMate : dépôt de favoris Constructel non configuré",
        "home.sharing_na": "extension non installée",
        "home.configure": "Configurer",
        "home.checkin_full": "Refaire le check-in complet",
        "home.projects_title": "Projets QGIS",
        "home.projects_search": "Rechercher un projet…",
        "home.projects_open": "Ouvrir",
        "home.projects_common": "Commun",
        "home.projects_col_name": "Nom",
        "home.projects_col_description": "Description",
        "home.projects_offline": "Connectez-vous pour lister les projets enregistrés.",
        "home.projects_error": "La liste des projets n'a pas pu être lue (détail dans le journal des messages, onglet Constructel Bridge).",
        "home.projects_refresh": "Actualiser",
        "home.projects_refresh_tip": "Vérifier la connexion et relire les listes",
        "home.nav_load": "Charger les couches",
        "home.nav_projects": "Projets QGIS",
        "home.nav_checkin": "Check-in",
        "home.nav_diagnostic": "Diagnostic",
        "home.tile.chantier": "Chantier",
        "home.tile.osiris": "OSIRIS",
        "home.tile.cadastre": "Cadastre UrbIS",
        "home.tile.urbanisme": "Urbanisme",

        # -- Bridge 1.9 : Diagnostic (entree Statut, utilisable hors connexion) --
        "diag.title": "Constructel Bridge - Diagnostic",
        "diag.running": "Vérification en cours…",
        "diag.section_connection": "Connexion",
        "diag.version_ok": "Plugin Constructel Bridge {installed} : à jour",
        "diag.version_update": "Plugin Constructel Bridge {installed} : la version {latest} est disponible",
        "diag.version_unknown": "Plugin Constructel Bridge {installed} : dépôt Constructel injoignable ou illisible ({error})",
        "diag.plugin_ok": "Extension {name} : installée et activée",
        "diag.plugin_update": "Extension {name} : mise à jour disponible",
        "diag.plugin_inactive": "Extension {name} : installée mais désactivée",
        "diag.plugin_missing": "Extension {name} : non installée",
        "diag.server_ok": "Serveur Farois {host}:{port} : joignable, certificat valide",
        "diag.server_unreachable": "Serveur Farois {host}:{port} : injoignable ou sans réponse ({error})",
        "diag.server_tls_refused": "Serveur Farois {host}:{port} : connexion chiffrée (TLS) refusée",
        "diag.server_cert_invalid": "Serveur Farois {host}:{port} : certificat refusé ({error})",
        "diag.identity_ok": "Identifiant nominatif {login} : mémorisé, mot de passe enregistré dans QGIS",
        "diag.identity_no_password": "Identifiant nominatif {login} : mot de passe non enregistré sur ce poste (Connexion base de données)",
        "diag.identity_derived": "Identifiant nominatif {login} : déduit du nom d'utilisateur du poste, pas encore validé par une connexion",
        "diag.identity_none": "Aucun identifiant nominatif utilisable sur ce poste : saisis ton login Windows dans Connexion base de données",
        "diag.action_install": "Installer",
        "diag.action_update": "Mettre à jour",
        "diag.action_activate": "Activer",
        "diag.action_plugin_manager": "Gestionnaire d'extensions",
        "diag.restart": "Relancer",

        # -- Onboarding: Page 1 - User profile --
        "onboard.user.title": "Profil utilisateur",
        "onboard.user.subtitle": "Votre identite sera associee a chaque modification de couche.",
        "onboard.user.welcome_new": "<b>Bienvenue !</b> Vous etes un nouvel utilisateur.<br>"
                                    "Votre compte a ete cree automatiquement dans la base Farois.",
        "onboard.user.welcome_back": "<b>Bon retour !</b> Votre compte existe deja dans la base Farois.",
        "onboard.user.field_id": "Identifiant:",
        "onboard.user.field_firstname": "Prenom:",
        "onboard.user.field_firstname_hint": "Prenom (facultatif)",
        "onboard.user.field_lastname": "Nom:",
        "onboard.user.field_lastname_hint": "Nom de famille",
        "onboard.user.field_email": "Email:",
        "onboard.user.field_email_hint": "Email",
        "onboard.user.note": "<small>Ces informations sont stockees dans <code>ref.users</code> "
                             "et utilisees pour tracer les modifications.</small>",

        # -- Onboarding: Page 2 - Plugins --
        "onboard.plugins.title": "Plugins recommandes",
        "home.rs_qgis4": (
            "Resource Sharing n'est pas compatible QGIS 4. Les collections Processing "
            "sont disponibles dans Bridge > Ressources ; les symboles SVG, styles QML "
            "et modeles de mise en page peuvent etre importes manuellement."
        ),
        "onboard.plugins.note_qgis4": (
            "<small>Ces plugins sont installes depuis le depot officiel QGIS. "
            "Les collections Processing sont disponibles dans Bridge > Ressources. "
            "Resource Sharing n'est pas compatible QGIS 4 : importez manuellement "
            "les symboles SVG, styles QML et modeles de mise en page. Les styles "
            "des couches FTTH sont charges par le Bridge depuis la base.</small>"
        ),
        "plugin.geocoding.desc": (
            "Recherchez une adresse ou un lieu avec Nominatim (OpenStreetMap), "
            "ou retrouvez une adresse depuis un point sur la carte."
        ),
        "plugin.streetview_qgis4.desc": (
            "Ouvre Google Street View dans le navigateur. Cliquez deux points "
            "sur la carte pour choisir la position et la direction du regard."
        ),
        "onboard.plugins.subtitle": "Ces plugins sont facultatifs mais ameliorent l'experience FTTH dans QGIS.",
        "onboard.plugins.already_active": "{name}  [deja installe et actif]",
        "onboard.plugins.installed_inactive": "{name}  [installe, non actif]",
        "onboard.plugins.note": "<small>Les plugins seront installes depuis le depot officiel QGIS. "
                                "Vous pouvez aussi les installer manuellement via "
                                "<i>Extensions > Installer/Gerer les extensions</i>.</small>",

        # -- Plugin descriptions --
        "plugin.nominatim.desc": (
            "Localisateur d'adresses base sur Nominatim (OpenStreetMap). "
            "Permet de rechercher une adresse ou un lieu directement depuis "
            "la barre de recherche de QGIS et de zoomer dessus."
        ),
        "plugin.filtermate.desc": (
            "Filtrage avance multi-couches. Permet de filtrer rapidement "
            "les entites visibles sur plusieurs couches simultanement, "
            "ideal pour isoler une zone POP ou un troncon de cable."
        ),
        "plugin.qfieldsync.desc": (
            "Synchronisation avec QField (application terrain). "
            "Permet de preparer un projet QGIS pour le terrain, de packager "
            "les couches PostGIS et de synchroniser les modifications."
        ),
        "plugin.resource_sharing.desc": (
            "Partage de ressources (styles QML, symboles SVG, modeles de mise en page). "
            "Permet de telecharger les ressources Constructel (styles de couches FTTH) "
            "depuis le serveur interne. Indispensable pour avoir les styles a jour."
        ),
        "plugin.streetview.desc": (
            "Integration Google Street View dans QGIS. "
            "Cliquez sur la carte pour ouvrir un panorama Street View a cet emplacement."
        ),
        "plugin.reloader.desc": (
            "Recharge un plugin choisi en un clic. "
            "Utile pour les developpeurs afin de tester rapidement les modifications sans redemarrer QGIS."
        ),

        # -- Onboarding: Page 3 - Resource Sharing --
        "onboard.rs.title": "QGIS Resource Sharing",
        "onboard.rs.subtitle": "Depot de ressources Constructel (styles QML, symboles, modeles).",
        "onboard.rs.installed": "<b>QGIS Resource Sharing est installe.</b><br>"
                                "Le depot Constructel sera configure automatiquement.",
        "onboard.rs.not_installed": "<b>QGIS Resource Sharing n'est pas installe.</b><br>"
                                    "Installez-le via la page precedente ou manuellement, "
                                    "puis relancez l'onboarding pour configurer le depot.",
        "onboard.rs.repo_name": "Nom du depot:",
        "onboard.rs.repo_url": "URL:",
        "onboard.rs.auto_configure": "Configurer ce depot automatiquement",
        "onboard.rs.note": "<small>Ce depot contient les styles de couches, les symboles SVG "
                           "et les modeles de mise en page specifiques au projet Farois FTTH.<br>"
                           "URL du serveur interne: <code>http://192.168.160.31:9080/</code></small>",

        # -- Onboarding: Page 4 - Partage FilterMate --
        "onboard.fm.title": "FilterMate — Favoris partages",
        "onboard.fm.subtitle": "Serveur git Constructel (push/pull des favoris de filtre FilterMate).",
        "onboard.fm.installed": "<b>FilterMate est installe.</b><br>"
                                "Le depot git Constructel sera ajoute a l'extension "
                                "favorites_sharing de FilterMate.",
        "onboard.fm.not_installed": "<b>FilterMate n'est pas installe.</b><br>"
                                    "Installez-le via la page precedente ou "
                                    "<i>Extensions > Installer/Gerer les extensions</i>, "
                                    "puis relancez l'onboarding.",
        "onboard.fm.repo_name": "Nom du depot:",
        "onboard.fm.repo_url": "URL git:",
        "onboard.fm.branch": "Branche:",
        "onboard.fm.collection": "Collection cible:",
        "onboard.fm.auto_configure": "Configurer ce depot automatiquement",
        "onboard.fm.note": "<small>Ajoute une entree sous "
                           "<code>EXTENSIONS.favorites_sharing.remote_repos</code> "
                           "dans <code>FilterMate/config.json</code>. Les bundles seront pousses dans "
                           "<code>collections/filtermate/filter_mate/favorites/</code> "
                           "du depot bare. L'authentification est laissee vide — configurez-la "
                           "via le gestionnaire de depots de FilterMate si le serveur l'exige.</small>",

        # -- Onboarding: Page 5 - Services externes --
        "onboard.services.title": "Services cartographiques externes",
        "onboard.services.subtitle": "Connexions WMTS, XYZ et WFS ajoutees automatiquement a QGIS.",
        "onboard.services.note": "<small>Ces connexions sont enregistrees dans les parametres QGIS au demarrage du plugin. "
                                 "Elles sont disponibles dans le panneau <b>Sketcher</b> sous "
                                 "<i>WMS/WMTS</i>, <i>Tuiles XYZ</i> et <i>WFS/OGC API - Features</i>.</small>",

        # -- Descriptions des services --
        "service.streetview.desc": (
            "Couche de couverture Google Streetview. Affiche les zones ou l'imagerie "
            "Street View est disponible sous forme de surcouche semi-transparente."
        ),
        "service.urbis_wmts.desc": (
            "Fond de plan regional UrbIS pour la Region de Bruxelles-Capitale (WMTS). "
            "Orthophotos, cartes topographiques et couches thematiques du CIRB/CIBG."
        ),
        "service.cartoweb.desc": (
            "Fond de plan topographique NGI/IGN CartoWeb couvrant toute la Belgique (WMTS). "
            "Tuiles cartographiques multi-echelles de l'Institut Geographique National."
        ),
        "service.urbis_wfs.desc": (
            "Donnees vectorielles cadastrales UrbIS pour la Region de Bruxelles-Capitale (WFS). "
            "Parcelles, batiments et points d'adresse du geoportail regional."
        ),

        # -- Onboarding: Page 6 - Resume --
        "onboard.summary.title": "Configuration terminee",
        "onboard.summary.subtitle": "Resume des actions effectuees.",
        "onboard.summary.header": "<b>Actions effectuees:</b><ul>",
        "onboard.summary.footer": "</ul><br><i>Vous pouvez relancer cet assistant a tout moment via "
                                  "le menu Base de donnees > Constructel Bridge > Configuration initiale.</i>",

        # -- Onboarding: Actions --
        "onboard.action.profile_updated": "Profil mis a jour: {first_name} {last_name} ({email})",
        "onboard.action.profile_error": "Erreur mise a jour profil: {error}",
        "onboard.action.profile_offline": "Profil : disponible une fois connecté",
        "onboard.action.no_plugins": "Aucun plugin supplementaire selectionne",
        "onboard.action.installer_unavailable": "Installeur de plugins indisponible ({error}). "
                                                "Installez les plugins manuellement via Extensions > Installer.",
        "onboard.action.plugin_activated": "Plugin active: {pid}",
        "onboard.action.plugin_installed": "Plugin installe: {pid}",
        "onboard.action.plugin_error": "Erreur plugin {pid}: {error}",
        "onboard.action.rs_not_installed": "QGIS Resource Sharing non installe — depot non configure",
        "onboard.action.rs_updated": "Depot '{name}' mis a jour: {url}",
        "onboard.action.rs_exists": "Depot '{name}' deja configure",
        "onboard.action.rs_added": "Depot '{name}' ajoute: {url}",
        "onboard.action.fm_not_installed": "FilterMate non installe — partage de favoris non configure",
        "onboard.action.fm_added": "Depot git FilterMate 'Constructel' ajoute: {url}",
        "onboard.action.fm_updated": "Depot git FilterMate 'Constructel' mis a jour: {url}",
        "onboard.action.fm_read_error": "Erreur lecture config FilterMate: {error}",
        "onboard.action.fm_write_error": "Erreur ecriture config FilterMate: {error}",
        "onboard.action.fm_git_system": "Git systeme detecte: {path}",
        "onboard.action.fm_git_portable_existing": "Git portable deja installe: {path}",
        "onboard.action.fm_git_missing_unix": "git introuvable dans le PATH — installez-le via votre gestionnaire de paquets (ex. apt install git)",
        "onboard.action.fm_git_installer_missing": "Installeur git portable FilterMate non importable ({error})",
        "onboard.action.fm_git_unsupported": "Installation auto de git portable disponible uniquement sous Windows",
        "onboard.action.fm_git_downloading": "Telechargement de Git portable pour FilterMate…",
        "onboard.action.fm_git_downloading_pct": "Telechargement de Git portable pour FilterMate… {pct}%",
        "onboard.action.fm_git_installed": "Git portable installe: {path}",
        "onboard.action.fm_git_install_failed": "Echec installation git portable: {error}",
        "onboard.action.fm_restart_needed": "Note: FilterMate doit etre recharge (ou QGIS redemarre) pour que le nouveau depot apparaisse dans le gestionnaire.",
        "onboard.action.onboarding_done": "Onboarding marque comme termine",

        # -- Wizard --
        "wizard.title": "Constructel Bridge - Configuration initiale",

        # -- Diagnostics mTLS --
        "mtls.cert_missing": "Fichier du certificat client introuvable.",
        "mtls.key_missing": "Fichier de la cle privee du certificat client introuvable.",
        "mtls.chain_invalid": "Le certificat client n'est pas signe par l'autorite configuree.",
        "mtls.expired": "Le certificat client a expire.",
        "mtls.not_yet_valid": "Le certificat client n'est pas encore valide.",
        "mtls.missing_client_auth_eku": "Le certificat client ne contient pas l'usage etendu clientAuth.",
        "mtls.not_configured": "mTLS non configure (aucun certificat client).",
        "mtls.cert_required_by_server": "Le serveur exige un certificat client valide, mais le notre a ete refuse ou n'est pas configure.",
        "mtls.pgpass_unwritable": "Impossible d'ecrire le fichier de mots de passe ({path}) - configuration mTLS abandonnee.",
        "mtls.activation_failed": "Echec de l'activation mTLS (configuration PKI non enregistree).",

        # -- Bridge 1.8 : login PostgreSQL nominatif via l'AD --
        "menu.retry_nominal": "Réessayer mon accès nominatif",
        "menu.retry_nominal_shared": "Réessayer mon accès nominatif (identifiant partagé en cours)",
        "dialog.login": "Identifiant :",
        "dialog.login_placeholder": "Identifiant Windows (ex. jdupont)",
        "dialog.login_invalid": "Identifiant invalide : lettres minuscules, chiffres, . _ - (ex. jdupont ; DOMAINE\\jdupont et jdupont@domaine sont acceptés).",
        "dialog.reprompt": "Accès refusé pour {login} : mot de passe incorrect, ou accès QGIS pas encore activé par un administrateur Farois. Saisis à nouveau ton mot de passe Windows (demandé une seule fois).",
        "conn.established_nominal": "Connexion établie en tant que {login} (login nominatif)",
        "conn.connected_nominal": "Connecté en tant que {login} - {scope}",
        "nominal.banner": "{reason}. Identifiant partagé utilisé en attendant - Constructel Bridge > Réessayer mon accès nominatif.",
        "nominal.reason_login_disabled": "Ton accès QGIS nominatif n'est pas actif : demande-le à un admin Farois",
        "nominal.reason_auth_refused": "Accès nominatif refusé pour {login} (mot de passe, ou accès pas encore activé par un administrateur Farois)",
        "nominal.reason_unavailable": "Accès nominatif non vérifiable (serveur, réseau ou annuaire AD indisponible, voir le journal)",
        "nominal.reason_local_setup": "Accès nominatif impossible sur ce poste (gestionnaire d'authentification QGIS ou certificat du serveur indisponible, voir le journal)",
        "nominal.reason_no_password": "Accès nominatif non tenté (mot de passe Windows non saisi)",
        "nominal.retry_failed": "{reason}. La session en cours est conservée.",
        "nominal.no_fallback": "{reason}. Aucun identifiant partagé disponible : QGIS n'est pas connecté à Farois.\n{error}",
        "nominal.login_unusable": "Le nom d'utilisateur du poste '{user}' ne peut pas servir de login PostgreSQL : accès nominatif ignoré.",
        "nominal.ca_import_failed": "Impossible d'importer l'autorité de certification du serveur Farois dans la base d'authentification QGIS : accès nominatif impossible (verify-full obligatoire).",
        "nominal.retry_ok": "Accès nominatif actif : {login}",
        "nominal.mode_shared": "identifiant partagé ({user})",
        "nominal.mode_nominal": "login nominatif ({login})",
        "scope.all": "tout le réseau",
        "scope.none": "aucun périmètre MRO/POP : couches réseau vides",
        "scope.mro": "{count} MRO : {names}",
        "scope.pop": "{count} POP : {names}",
        "scope.sep": " ; ",
        "scope.readonly": "lecture seule",
        "scope.unknown": "périmètre inconnu",
        "scope.layers_locked": "{count} couche(s) réseau en lecture seule : votre compte est en lecture seule (rôle Farois sans écriture réseau). Demandez à un administrateur (Farois, Admin › Utilisateurs).",
        "scope.layers_lock_busy": "Couche(s) en cours d'édition, non passée(s) en lecture seule : {names} (le serveur refusera l'écriture).",
        "scope.write_refused": "Écriture refusée par le serveur sur {layer} (périmètre ou droits, voir le journal).",
        "scope.write_refused_perimeter": "Écriture non autorisée sur ce périmètre ({layer}) : demandez à un administrateur de cocher « écriture » sur votre MRO/POP (Farois, Admin › Utilisateurs › Périmètre).",
        "scope.write_refused_right": "Écriture refusée par le serveur sur {layer} : droit d'écriture manquant.",
        "scope.write_none": "Écriture non autorisée sur ce périmètre : demandez à un administrateur de cocher « écriture » sur votre MRO/POP (Farois, Admin › Utilisateurs › Périmètre).",
        "scope.write_none_short": "écriture : aucun MRO/POP coché",
        "scope.write_scoped": "écriture sur {dims}",
        "scope.write_all": "écriture sur tout le périmètre",
        "home.projets_row": "Projets métier",
        "home.projets_no_operator": "Sans opérateur",
        "home.projet_tooltip": "Rattaché pour information à {operator} · {count} couches",
        "home.projet_tooltip_none": "{count} couches",
        "home.loaded_projets": "{count} couches de projets métier",
        "home.loaded_projets_one": "1 couche de projet métier",
        "project.neutralized": "{count} éléments de code embarqué neutralisés (macros, actions, fonctions, formulaires, mots de passe)",
        "project.unsafe_refused": "Le projet QGIS « {name} » n'a pas été ouvert : son contenu est illisible ou dangereux.",
        "project.qgis_not_found": "Le projet QGIS « {name} » est introuvable : il a été supprimé, ou vous n'y avez plus accès.",
        "project.crs_restored": "SCR du projet rétabli ({crs}) : le projet a été enregistré avec un QGIS plus récent ({version}), que ce QGIS ne relit pas entièrement. Enregistrez les projets partagés avec la plus ancienne version de QGIS de l'équipe.",
        "save.done": "Projet QGIS « {name} » enregistré (version {version})",
        "people.placeholder": "Rechercher une personne (3 caractères minimum)",
        "people.min_chars": "3 caractères minimum",
        "people.search_error": "Recherche impossible",
        "people.max_reached": "{count} personnes au plus",
        "people.right_open": "peut ouvrir",
        "people.right_edit": "peut modifier",
        "people.remove": "Retirer",
        "save.title": "Enregistrer le projet courant",
        "save.name": "Nom du projet QGIS",
        "save.description": "Description",
        "save.projet": "Projet métier",
        "save.projet_none": "Aucun",
        "save.visibility": "Visibilité",
        "save.private": "Moi seul",
        "save.projet_members": "Tous ceux qui ont accès au projet métier {projet}",
        "save.projet_members_any": "Tous ceux qui ont accès au projet métier",
        "save.people": "Personnes choisies",
        "save.visibility_unchanged": "Mise à jour d'un projet QGIS existant : sa visibilité ne change pas (« Partager… » pour la modifier).",
        "save.button": "Enregistrer",
        "save.cancel": "Annuler",
        "save.name_taken": "Ce nom est déjà pris par un projet QGIS que vous ne pouvez pas modifier.",
        "save.gone": "Ce projet QGIS a été supprimé, ou vous ne pouvez plus le modifier. Enregistrez-le sous un autre nom.",
        "save.nominative": "Enregistrement réservé au login personnel (connexion nominative).",
        "save.projet_denied": "Rattachement refusé : vous n'avez pas (ou plus) accès à ce projet métier.",
        "save.invalid": "Enregistrement refusé : {message}",
        "save.too_large": "Projet trop volumineux (256 Mio au plus).",
        "save.error": "Enregistrement impossible : {message}",
        "save.unsafe_intro": "Enregistrement refusé : le projet embarque du code ou un secret. Retirez :",
        "save.finding_layer": "couche « {layer} » :",
        "save.finding_macros": "macros Python du projet (Projet > Propriétés > Macros)",
        "save.finding_expression_functions": "fonctions d'expression Python embarquées",
        "save.finding_action": "action {detail} (code Python ou commande système)",
        "save.finding_form_init": "code Python d'initialisation de formulaire ({detail})",
        "save.finding_password": "mot de passe en clair dans la source de données",
        "save.finding_python_file": "fichier Python dans l'archive ({detail})",
        "save.name_empty": "Donnez un nom au projet QGIS.",
        "save.name_too_long": "200 caractères au plus.",
        "save.name_control": "Caractère de contrôle (tabulation, retour à la ligne) interdit.",
        "save.name_spaces": "Pas d'espace en début ni en fin de nom.",
        "save.empty_project": "Le projet courant est vide.",
        "conflict.title": "Conflit de version",
        "conflict.changed": "Le projet QGIS « {name} » a été modifié depuis son ouverture.",
        "conflict.exists": "Un projet QGIS « {name} » existe déjà et vous pouvez le modifier.",
        "conflict.rename": "Enregistrer sous un autre nom…",
        "conflict.overwrite": "Écraser",
        "conflict.cancel": "Annuler",
        "share.title": "Partager le projet QGIS « {name} »",
        "share.projet_members": "Tous ceux qui ont accès au projet métier {projet}",
        "share.who": "Qui a accès",
        "share.add": "Ajouter des personnes",
        "share.inoperant": "Sans effet : cette personne n'a plus accès au projet métier ou plus de login actif",
        "share.apply": "Appliquer",
        "share.close": "Fermer",
        "share.restore": "Rétablir",
        "share.list_error": "Liste des partages illisible.",
        "share.ineligible_one": "Partage refusé : 1 personne ne peut pas recevoir ce projet (pas d'accès au projet métier ou login inactif).",
        "share.ineligible": "Partage refusé : {count} personnes ne peuvent pas recevoir ce projet (pas d'accès au projet métier ou login inactif).",
        "share.denied": "Partage réservé au propriétaire, qui doit avoir encore accès au projet métier.",
        "share.error": "Partage impossible : {message}",
        "share.partial": "{done} étapes appliquées avant l'erreur ; les suivantes ne l'ont pas été.",
        "share.done": "Partage mis à jour.",
        "delete.title": "Supprimer le projet QGIS",
        "delete.confirm": "Supprimer définitivement le projet QGIS « {name} » et ses partages ? Cette action est irréversible.",
        "delete.done": "Projet QGIS supprimé.",
        "delete.missing": "Projet QGIS introuvable (déjà supprimé ?).",
        "delete.denied": "Suppression réservée au propriétaire.",
        "delete.error": "Suppression impossible : {message}",
        "qgis.section_mine": "Mes projets ({count})",
        "qgis.section_shared": "Partagés avec moi ({count})",
        "qgis.section_published": "Publiés ({count})",
        "qgis.published_unattached": "Sans projet métier",
        "qgis.col_projet": "Projet métier",
        "qgis.col_detail": "Détail",
        "qgis.badge_private": "privé",
        "qgis.badge_shared_one": "partagé avec 1 personne",
        "qgis.badge_shared": "partagé avec {count} personnes",
        "qgis.badge_projet": "tous ceux qui ont accès à {projet}",
        "qgis.badge_published": "publié",
        "qgis.from_owner": "de {owner}",
        "qgis.can_edit": "peut modifier",
        "qgis.can_open": "peut ouvrir",
        "qgis.nominative_required": "Vos projets QGIS sont disponibles avec votre login personnel (connexion nominative).",
        "qgis.legacy_projet_group": "Projets QGIS (schéma projet)",
        "qgis.save_current": "Enregistrer le projet courant…",
        "qgis.share": "Partager…",
        "qgis.delete": "Supprimer",
        "save.share_refused_one": "Projet QGIS enregistré ; partage refusé pour 1 personne",
        "save.share_refused": "Projet QGIS enregistré ; partage refusé pour {count} personnes",
        "save.share_failed": "La visibilité n'a pas pu être appliquée ({message}) ; « Partager… » pour la régler.",
        "save.finding_embedded_project": "couche ou groupe embarqué d'un autre fichier projet ({detail})",
        "disquette.conflict": "Le projet QGIS « {name} » a été modifié ailleurs depuis que vous l'avez ouvert ou enregistré : rien n'a été écrasé et vos modifications restent dans QGIS. Pour les garder, utilisez « Enregistrer le projet courant… » du Bridge (écraser ou autre nom) ou « Enregistrer sous… » (copie locale).",
        "disquette.read_only": "Vous pouvez ouvrir le projet QGIS « {name} » mais pas le modifier : rien n'a été enregistré. Utilisez « Enregistrer sous… » (copie locale) ou « Enregistrer le projet courant… » du Bridge sous un autre nom.",
        "disquette.detached": "Le projet courant n'est plus rattaché au projet QGIS « {name} » en base : rien n'a été enregistré. Rouvrez-le depuis le Bridge, ou utilisez « Enregistrer sous… » ou « Enregistrer le projet courant… » du Bridge.",
        "disquette.refused": "{reason}\nRien n'a été enregistré en base ; vos modifications restent dans QGIS.",
        "disquette.open_via_bridge": "Ce projet QGIS est enregistré en base : ouvrez-le depuis Constructel Bridge (page Projets QGIS).",
        "disquette.open_offline": "Connectez-vous au Bridge avec votre login personnel, puis rouvrez le projet QGIS « {name} » depuis la page Projets QGIS.",
        "disquette.unavailable": "Constructel Bridge n'est pas chargé : rien n'a été enregistré. Utilisez « Enregistrer sous… » pour une copie locale.",
        # -- Ressources Constructel (2.3) --
        "res.group_catalogue": "Catalogue Constructel",
        "res.status_read": "Catalogue lu le {date}",
        "res.status_offline": "Hors connexion · copie du {date}",
        "res.status_syncing": "Lecture du catalogue…",
        "res.status_never": "Catalogue jamais lu : vérifiez l'accès au réseau Constructel puis relisez.",
        "res.state_ok": "À jour",
        "res.state_kept_hash": "Mise à jour refusée (empreinte non conforme) : version {version} conservée",
        "res.state_kept_download": "Mise à jour non téléchargée : version {version} conservée",
        "res.state_unavailable_hash": "Indisponible : empreinte non conforme",
        "res.state_unavailable_download": "Indisponible : non téléchargée",
        "res.state_unavailable_altered": "Indisponible : copie locale modifiée, relisez le catalogue",
        "res.state_load_error": "Indisponible : erreur au chargement (voir le journal Constructel Bridge)",
        "res.duplicate_help_rs": "Cet outil est aussi installé par Resource Sharing (script:{name}) et apparaît deux fois dans la boîte à outils Traitements. Pour retirer le doublon : Extensions › Resource Sharing › Installées, désinstallez la collection. Un modèle qui appelle script:{name} devra alors appeler constructel:{name}. Le Bridge ne supprime rien de lui-même.",
        "res.duplicate_help_folder": "Cet outil est aussi dans le dossier des scripts Processing de votre profil QGIS (script:{name}) et apparaît deux fois dans la boîte à outils Traitements. Pour retirer le doublon, supprimez ce fichier du dossier des scripts (Préférences › Options › Traitements › Scripts). Un modèle qui appelle script:{name} devra alors appeler constructel:{name}. Le Bridge ne supprime rien de lui-même.",
        "res.details_title": "{name} — détails",
        "res.details_version": "Version",
        "res.details_sha": "Empreinte (sha256)",
        "res.details_source": "Source",
        "res.details_author": "Auteur de cette version",
        "res.details_copy": "Copie locale",
        "res.details_algorithms": "Algorithmes",
        "res.details_files": "Fichiers",
        "res.details_binary": "Fichier binaire : non affiché.",
        "menu.resources": "Ressources Constructel",
        "res.state_qgis_version": "Indisponible : requiert QGIS {version}",
        # -- Bridge 2.4 : dock par collection --
        "res.group_mine": "Mes ressources hors collection",
        "res.state_offline_missing": "Indisponible : contenu non récupéré, relisez",
        "res.add_file": "Publier un fichier…",
        "res.add_to_title": "Ajouter à la collection Bridge",
        "res.added_to": "« {name} » ajoutée à la collection « {collection} ».",
        "res.delete_title": "Supprimer la ressource",
        "res.delete_confirm": "Supprimer « {name} » ? Elle disparaîtra de : {collections}. Cette action est définitive.",
        "res.delete_confirm_private": "Supprimer « {name} » ? Cette action est définitive.",
        "res.deleted": "Ressource « {name} » supprimée.",
        "res.trust_title": "Faire confiance à « {name} » ?",
        "res.trust_warning": "Ce script a été écrit par {author}. Il ne s'exécutera qu'après votre accord pour cette version.",
        "res.trust_accept": "Faire confiance à cette version",
        "res.trust_cancel": "Annuler",
        "res.trust_version_changed": "Cette ressource a changé pendant votre lecture : rien n'a été accepté. Vérifiez la nouvelle version.",
        "res.details_date": "Date de la version",
        "res.menu_refresh": "Actualiser les ressources",
        "res.menu_review": "Ressources à approuver…",
        "res.menu_review_count": "Ressources à approuver ({count})…",
        "res.menu_log": "Journal des ressources",
        "res.pending_notice": "Ressources partagées en attente de votre accord : {count}. Elles ne seront chargées dans Processing qu'après confiance dans leur version.",
        "res.review_button": "Examiner…",
        "res.review_none": "Aucune ressource n'attend votre accord.",
        "res.review_done": "Ressources approuvées et disponibles dans Processing (fournisseur Constructel) : {count}.",
        "res.widened_notice": "Le propriétaire d'une collection en a élargi la visibilité après l'ajout de vos ressources ({count} concernées) : retirez-les de la collection ou cliquez « J'ai vu ».",

        # -- Bridge 2.4 : collections, visibilite --
        "coll.vis_projet_all": "ayants droit {code}",
        "coll.vis_projet_restricted": "projet métier {code}, personnes choisies",
        "coll.vis_qgis": "projet QGIS {name}",
        "coll.vis_readers": "{count} lecteur(s)",
        "coll.vis_contributors": "{count} contributeur(s)",
        "coll.vis_members_unknown": "personnes choisies par le propriétaire",
        "coll.vis_private": "moi seul",

        # -- Bridge 2.4 : collections, dialogues --
        "coll.add_title": "Ajouter « {name} » à une collection",
        "coll.update_title": "Mettre à jour « {name} »",
        "coll.collection": "Collection :",
        "coll.also_add_to": "Ajouter aussi à :",
        "coll.none": "(aucune)",
        "coll.new_inline": "+ Nouvelle collection…",
        "coll.resource_name": "Nom de la ressource :",
        "coll.description": "Description :",
        "coll.attachments": "Fichiers joints :",
        "coll.attach": "+ Joindre",
        "coll.attach_remove": "Retirer le fichier choisi",
        "coll.attach_title": "Fichiers à joindre",
        "coll.attach_filter": "Fichiers joints (*.svg *.qml *.png *.txt *.md *.json *.csv)",
        "coll.visible_from": "Visible de : {parts}",
        "coll.visible_unchanged": "Visibilité inchangée (mêmes collections)",
        "coll.no_collection": "Vous n'avez pas encore de collection : créez-en une avec « + Nouvelle collection… ».",
        "coll.present_in": "Présente dans : {names}",
        "coll.present_none": "aucune collection (vous seul la voyez)",
        "coll.cancel": "Annuler",
        "coll.add_button": "Ajouter",
        "coll.update_button": "Mettre à jour",
        "coll.new_title": "Nouvelle collection Bridge",
        "coll.collection_name": "Nom de la collection :",
        "coll.projet": "Projet métier :",
        "coll.projet_none": "(aucun)",
        "coll.projet_fixed": "Fixé à la création : la collection est alors réservée aux ayants droit de ce projet.",
        "coll.share_project": "Partager avec tous les ayants droit",
        "coll.qgis_project": "Projet QGIS :",
        "coll.qgis_none": "(aucun)",
        "coll.people": "Lecteurs et contributeurs :",
        "coll.role_reader": "lecteur",
        "coll.role_contributor": "contributeur",
        "coll.create_button": "Créer",
        "coll.conflict_title": "Ressource déjà publiée",
        "coll.conflict_exists": "Vous avez déjà publié une ressource nommée « {name} ».",
        "coll.conflict_changed": "La ressource « {name} » a été mise à jour depuis un autre poste depuis sa lecture.",
        "coll.conflict_update_existing": "Mettre à jour la ressource existante",
        "coll.conflict_other_name": "Choisir un autre nom",
        "coll.conflict_overwrite": "Écraser",
        "coll.conflict_save_as": "Enregistrer sous un autre nom",

        # -- Bridge 2.4 : collections, messages --
        "coll.offline": "Les collections Bridge demandent une connexion à la base : utilisez Constructel Bridge › Connexion base de données.",
        "coll.nominative_required": "Publier dans une collection Bridge demande votre login nominatif (compte Windows) : vous êtes connecté avec le login partagé. Reconnectez-vous avec votre login nominatif par Constructel Bridge › Connexion base de données.",
        "coll.published": "« {name} » publiée dans la collection « {collection} ».",
        "coll.updated": "« {name} » mise à jour dans Bridge.",
        "coll.updated_added": "« {name} » mise à jour et ajoutée à la collection « {collection} ».",
        "coll.choose_other_name": "Choisissez un autre nom pour la ressource, puis validez de nouveau.",
        "coll.created_partially": "La collection est créée, mais ses {step} n'ont pas pu être tous posés :",
        "coll.step_contributors": "contributeurs",
        "coll.step_readers": "lecteurs",
        "coll.step_qgis": "projet QGIS",
        "coll.err_conflict": "Cet élément a été modifié depuis un autre poste : relisez-le puis réessayez.",
        "coll.err_name_taken": "Vous avez déjà une ressource de ce nom.",
        "coll.err_collection_name_taken": "Vous avez déjà une collection de ce nom : choisissez-en un autre.",
        "coll.err_gone": "Cet élément n'existe plus ou ne vous est plus visible.",
        "coll.err_coll_not_found": "Cette collection n'existe plus ou ne vous est plus visible.",
        "coll.err_resource_not_found": "Cette ressource n'existe plus ou ne vous est plus visible.",
        "coll.err_coll_not_owner": "Seul le propriétaire de la collection peut faire cela.",
        "coll.err_not_owner": "Seul l'auteur de la ressource peut faire cela.",
        "coll.err_denied": "La base a refusé cette opération pour votre compte.",
        "coll.publication_suspended": "Le partage de scripts est suspendu ; les scripts validés sont distribués par l'IT.",
        "coll.err_not_contributor": "Vous n'êtes ni propriétaire ni contributeur de cette collection.",
        "coll.err_projet_denied": "Vous n'avez pas accès à ce projet métier.",
        "coll.err_qgis_denied": "Vous ne pouvez pas modifier ce projet QGIS.",
        "coll.err_ineligible": "{count} personne(s) ne sont pas ayants droit du projet métier de cette collection.",
        "coll.err_successor_ineligible": "Le successeur n'est pas ayant droit du projet métier d'une des collections.",
        "coll.err_bad_path": "Un nom de fichier joint n'est pas accepté par la base.",
        "coll.err_bad_content": "Le contenu du fichier n'est pas accepté par la base (texte UTF-8, modèle en XML).",
        "coll.err_kind_fixed": "Le type d'une ressource est fixé à la création : publiez-la sous un autre nom.",
        "coll.err_not_attached": "Le partage avec tous les ayants droit demande un projet métier.",
        "coll.err_bad_name": "Nom invalide : 1 à 100 caractères, sans caractère de contrôle ni blanc en tête ou en fin.",
        "coll.err_bad_kind": "Seuls les scripts et les modèles peuvent être publiés.",
        "coll.err_projet_fixed": "Le projet métier est fixé à la création.",
        "coll.err_invalid": "La base a refusé ces valeurs.",
        "coll.err_too_large": "Un fichier est trop gros (1 Mo au plus).",
        "coll.err_too_many_files": "Trop de fichiers joints (20 au plus).",
        "coll.err_error": "Erreur inattendue de la base : le détail est dans le journal Constructel Bridge.",
        "coll.err_main_unreadable": "Le fichier ne peut plus être lu (déplacé, supprimé ou plus gros qu'1 Mo).",
        "coll.err_main_empty": "Le fichier est vide.",
        "coll.err_main_too_large": "Le fichier dépasse 1 Mo.",
        "coll.err_main_not_utf8": "Le fichier n'est pas du texte UTF-8.",
        "coll.err_main_not_model": "Ce fichier n'est pas un modèle Processing (.model3).",
        "coll.err_att_too_many": "{count} fichiers joints au plus.",
        "coll.err_att_bad_path": "Fichier joint refusé : {path} (svg, qml, png, txt, md, json ou csv ; lettres, chiffres, - et _ ; 3 sous-dossiers au plus).",
        "coll.err_att_too_large": "Fichier joint de plus d'1 Mo : {path}",
        "coll.err_att_duplicate": "Deux fichiers joints portent le même nom : {path}",
        "coll.err_att_clash": "Un fichier joint porte le nom d'un dossier : {path}",
        "coll.err_att_unreadable": "Fichier joint illisible : {path}",

        # -- Bridge 2.4 : collections, menus contextuels --
        "menu.coll_add": "Ajouter à la collection Bridge…",
        "menu.coll_update": "Mettre à jour dans Bridge…",
        "menu.coll_new": "Nouvelle collection Bridge…",
        "menu.coll_manage": "Gérer les collections Bridge…",
        "menu.coll_delete": "Supprimer de Bridge…",
        "menu.coll_add_other": "Ajouter à une autre collection Bridge…",
        "coll.err_unexpected": "Collections Bridge : erreur inattendue, le détail est dans le journal Constructel Bridge.",
        "coll.err_source_unreadable": "Ce script ou ce modèle ne peut pas être publié : fichier introuvable, illisible, de plus d'1 Mo ou sans algorithme Processing.",
        "coll.manage_title": "Gérer les collections Bridge",
        "coll.settings": "Réglages",
        "coll.members": "Lecteurs et contributeurs",
        "coll.members_error": "La liste des lecteurs et contributeurs n'a pas pu être lue : rouvrez ce dialogue plus tard (détail dans le journal Constructel Bridge).",
        "coll.members_add": "Ajouter des personnes :",
        "coll.member_inoperant": "sans droit sur le projet métier",
        "coll.member_remove": "Retirer",
        "coll.resources": "Ressources",
        "coll.res_empty": "Aucune ressource dans cette collection.",
        "coll.res_unknown": "(ressource illisible)",
        "coll.res_version": "v{version} · {date} · {sha}",
        "coll.res_widened": "visibilité élargie",
        "coll.res_update": "Mettre à jour…",
        "coll.res_remove": "Retirer de la collection",
        "coll.res_ack": "J'ai vu",
        "coll.save": "Enregistrer",
        "coll.delete": "Supprimer la collection",
        "coll.leave": "Quitter la collection",
        "coll.close": "Fermer",
        "coll.none_visible": "Aucune collection visible : créez-en une avec « Nouvelle collection Bridge… ».",
        "coll.widen_title": "Élargir la visibilité de la collection",
        "coll.widen_confirm": "Cette collection contient des ressources d'autres auteurs : {authors}. Elles seront visibles d'un public plus large ; chaque auteur verra le badge « visibilité élargie » et pourra retirer sa ressource. Continuer ?",
        "coll.delete_title": "Supprimer la collection",
        "coll.delete_confirm": "Supprimer la collection « {name} » ? Ses lecteurs et contributeurs n'y auront plus accès. Les ressources ne sont pas supprimées : elles restent dans « Mes ressources » de leurs auteurs.",
        "coll.leave_title": "Quitter la collection",
        "coll.leave_confirm": "Quitter la collection « {name} » ? Vos ressources seront retirées de cette collection (elles restent dans « Mes ressources »).",
        "coll.saved": "Collection « {name} » enregistrée.",
        "coll.deleted": "Collection « {name} » supprimée ; ses ressources restent dans « Mes ressources ».",
        "coll.left": "Vous avez quitté la collection « {name} ».",
        "coll.err_read": "Les collections Bridge n'ont pas pu être lues : réessayez (détail dans le journal Constructel Bridge).",
        "coll.update_pick_title": "Fichier du script ou du modèle à publier",
        "coll.update_pick_filter": "Scripts et modèles Processing (*.py *.model3)",
        "coll.none_visible_ask": "Aucune collection visible. Créer une nouvelle collection Bridge maintenant ?",
        "coll.saved_partially": "Une partie des réglages a été enregistrée (votre saisie est gardée) ;",

        # -- Bridge 2.4 : collections, revue --
        "coll.err_remote_unreadable": "Les fichiers déjà joints à cette ressource n'ont pas pu être relus (ils seraient perdus) : réessayez, ou joignez-les de nouveau.",
    },

    # =====================================================================
    # PORTUGUES
    # =====================================================================
    "pt": {
        'perf.incomplete': 'Deteção de memória incompleta: recomenda-se o perfil prudente Leve. Pode escolher um perfil manualmente.',
        'perf.hardware': 'Detetado: {ram} de RAM; {cpus} processadores lógicos. Recomendado: {recommended}.\nEscolha: {selected}; cache até {cache} linhas; até {threads} threads QGIS (limites existentes inferiores mantidos).',
        'perf.unknown': 'desconhecido',
        'perf.comfort': 'Conforto · 32 GB ou mais',
        'perf.balanced': 'Equilibrado · cerca de 16 GB',
        'perf.light': 'Leve · cerca de 8 GB',
        'perf.recommended': 'Recomendado para este computador',
        'perf.choice': 'Perfil (escolha manual disponível)',
        'perf.apply_manual': 'Aplicar perfil escolhido',
        "perf.editing": 'Termine ou cancele a edição de {layer} antes de aplicar o perfil. Nenhuma definição do computador mudou.',
        'perf.title': 'Perfil de desempenho',
        'perf.description': 'Escolha um perfil de desempenho adaptado à RAM física e aos processadores lógicos detetados neste computador.',
        'perf.settings_detail': 'Tabelas: elementos visíveis, cache e threads limitadas. Reabra as tabelas após aplicar. O limite de threads também afeta o Processing.',
        'perf.project_detail': 'Leve/Equilibrado limitam o desenho detalhado. Conforto restaura o desenho inicial, mantendo desligadas as camadas inicialmente desmarcadas. Mudar de perfil substitui ajustes posteriores de escala/visibilidade.',
        'perf.scope': 'Só este clique aplica alterações. As definições do computador persistem; o desenho afeta o projeto aberto. Guarde-o para manter o restauro. Os triggers do servidor ao guardar uma camada não mudam.',
        'perf.apply': 'Aplicar perfil recomendado',
        'perf.restore': 'Restaurar definições anteriores',
        'perf.close': 'Fechar',
        'perf.status': 'Computador: {profile}. Projeto aberto: {layers} camadas acompanhadas.\nTabela: {mode}; cache de linhas: {cache}; threads QGIS: {threads}.',
        'perf.active': 'perfil de otimização guardado',
        'perf.previous': 'definições personalizadas / anteriores',
        'perf.visible': 'elementos visíveis',
        'perf.selected': 'elementos selecionados',
        'perf.all': 'todos',
        'perf.automatic': 'automático',
        'perf.applied': 'Perfil aplicado ao computador e a {layers} camadas do projeto aberto. Nenhum ficheiro de projeto foi guardado.',
        'perf.restored': 'Definições anteriores do computador e de {layers} camadas do projeto aberto restauradas. Os outros projetos guardados não mudaram.',
        'perf.error': 'Não foi possível alterar o perfil: {error}',
        # -- Menu / Actions --
        "menu.connect": "Ligacao a base de dados",
        "menu.status": "Estado e diagnóstico",
        "menu.onboarding": "Configuracao inicial",
        "menu.load_project": "Carregar projeto",
        "menu.init_project": "Início · carregar camadas",
        "menu.language": "Idioma",

        # -- Bridge 2.5 : filtre OSIRIS sur l'emprise du projet --
        "osiris_filter.action": "Filtrar o OSIRIS pela área do projeto",
        "osiris_filter.action_no_operator": "Filtrar o OSIRIS pela área do projeto (projeto sem operador)",
        "osiris_filter.action_no_footprint": "Filtrar o OSIRIS pela área do projeto ({operators}: nenhuma área na base)",
        "osiris_filter.tooltip": "Mostra apenas os objetos OSIRIS que dizem respeito a {operators} (área calculada pelo Farois). Um filtro definido à mão nunca é alterado.",
        "osiris_filter.tooltip_no_operator": "Nenhum operador neste projeto: todo o OSIRIS continua visível.",
        "osiris_filter.tooltip_no_footprint": "{operators}: nenhuma área na base, todo o OSIRIS continua visível.",
        "osiris_filter.enabled": "Filtro OSIRIS ativado ({operators}): {count} camada(s) filtrada(s).",
        "osiris_filter.enabled_none": "Filtro OSIRIS ativado ({operators}): ainda nenhuma camada OSIRIS filtrável no projeto, aplicar-se-á às camadas OSIRIS carregadas depois.",
        "osiris_filter.without_footprint": "{operators}: nenhuma área na base, não considerado.",
        "osiris_filter.disabled": "Filtro OSIRIS desativado: todo o OSIRIS volta a estar visível ({count} camada(s)).",
        "osiris_filter.user_filter": "Camada(s) OSIRIS com um filtro próprio, deixada(s) como está(ão): {names}.",
        "osiris_filter.editing": "Camada(s) OSIRIS em edição: {names}. O filtro será ajustado assim que a edição terminar.",
        "osiris_filter.action_unavailable": "Filtrar o OSIRIS pela área do projeto (área indisponível: desmarcar para mostrar tudo)",
        "osiris_filter.tooltip_uncheck": "Ainda há um filtro OSIRIS do Bridge neste projeto: desmarque para o retirar e mostrar todo o OSIRIS.",
        "osiris_filter.unavailable": "Área OSIRIS ilegível nesta base: filtro não ativado, todo o OSIRIS continua visível.",
        "osiris_filter.repaired": "Filtro OSIRIS retirado: esta base não fornece a área pré-calculada ({names}).",
        "osiris_filter.no_column": "Camada(s) OSIRIS sem área pré-calculada, mostrada(s) por inteiro: {names}.",
        "osiris_filter.refused": "Filtro OSIRIS recusado pelo QGIS: {names} (detalhes no registo do Constructel Bridge).",

        # -- Connection dialog --
        "dialog.title": "Constructel Bridge - Ligacao",
        "dialog.header": "<b>Ligacao a base de dados Farois FTTH</b><br>"
                         "<small>Login nominativo: a sua conta Windows (AD)</small>",
        "dialog.server": "Servidor:",
        "dialog.port": "Porta:",
        "dialog.database": "Base de dados:",
        "dialog.role": "Papel:",
        "dialog.password": "Palavra-passe:",
        "dialog.password_placeholder": "Palavra-passe Windows (AD)",
        "dialog.show_password": "Mostrar palavra-passe",
        "dialog.hide_password": "Ocultar palavra-passe",
        "dialog.save_password": "Guardar palavra-passe",

        # -- Connection messages --
        "conn.failed": "Ligacao impossivel:\n{error}",
        "conn.lost_failed": "A ligação à base de dados perdeu-se (suspensão, bloqueio ou falha de rede) e não foi possível reabri-la: {error}. As listas ficam indisponíveis: use Constructel Bridge > Ligacao a base de dados para voltar a ligar-se.",
        "conn.established": "Ligacao estabelecida (ftth_editor)",
        "conn.connected_as": "Ligado como {user}",

        # -- Status --
        "status.not_connected": "Nao ligado.\nUse Constructel Bridge > Ligacao a base de dados.",
        "status.connected_to": "Ligado a: {host}:{port}/{dbname}\n"
                               "Papel: {user}\n"
                               "Utilizador: {bridge_user}\n"
                               "User ID: {bridge_user_id}\n"
                               "Hooks ativos: {hooks}",

        # -- User registration --
        "user.existing": "Utilizador existente: {username} (id={user_id})",
        "user.created": "Utilizador criado: {username} (id={user_id})",
        "user.error": "Erro no registo do utilizador: {error}",

        # -- Hooks --
        "hook.installed": "Hook instalado: {layer}",
        "hook.all_installed": "Hooks de edicao instalados nas camadas",
        "hook.commit_tagged": "app.current_user={user} para commit em {layer}",
        "hook.exec_error": "Marcacao do commit impossivel ({error})",

        # -- QGIS PG connection --
        "pg.configured": "Ligacao QGIS '{name}' configurada",
        "pg.already_configured": "Ligacao QGIS 'constructel_bridge' ja configurada — ignorada",

        # -- External services --
        "services.registered": "{count} servico(s) externo(s) adicionado(s) (WMTS / XYZ / WFS). "
                               "Consulte o painel do navegador.",

        # -- Layer datasource check --
        "layers.bad_host": "{count} camada(s) ainda apontam para localhost ({names}). "
                           "Guarde novamente o projeto com o servidor correto ({host}).",

        # -- Language dialog --
        "lang.restart": "Idioma alterado para {lang}. Reinicie o QGIS ou volte a ligar para efeito completo.",
        "lang.applied": "Idioma alterado para {lang}. Formularios, alias e listas atualizados.",

        # -- Load project from DB --
        "project.title": "Constructel Bridge - Carregar projeto",
        "project.none_found": "Nenhum projeto QGIS encontrado na base de dados.",
        "project.no_table": "Nenhum armazenamento de projetos QGIS encontrado na base.\n"
                            "Guarde primeiro um projeto via Projeto > Guardar como > PostgreSQL.",
        "project.loaded": "Projeto '{name}' carregado com sucesso.",
        "project.load_error": "Erro ao carregar o projeto '{name}':\n{error}",
        "project.list_error": "Erro ao listar os projetos:\n{error}",

        # -- Init projeto --
        "init.group_basemaps": "Mapas base",
        "init.basemap_group_auto": "Automático",
        "init.basemap_auto": "Mapa base automático (NGI cinzento, depois UrbIS cinzento)",
        "init.basemap_auto_tip": "NGI Topo cinzento (todo o país) a todas as escalas; UrbIS FR cinzento (apenas "
                                 "Bruxelas) por cima a partir de 1:5 000 e mais perto.",
        "init.apply_styles": "Aplicar estilos da base de dados",
        "init.already_loaded": "Ja carregado no projeto",
        "init.confirm_title": "Constructel Bridge - Inicializar projeto",
        "init.confirm": "Inicializar o projeto atual com todas as camadas Farois FTTH?\n\n"
                        "Isto ira adicionar camadas, estilos, relacoes e definir o CRS para EPSG:31370.",
        "init.success": "Projeto inicializado: {count} camadas, estilos e relacoes configurados.",
        "init.success_basemaps": "Mapas base adicionados: {count}.",
        "init.nothing_added": "Nenhuma camada adicionada: já no projeto ou inválida (ver o registo Constructel Bridge).",
        "init.error": "Erro de inicializacao:\n{error}",
        "home.reorganized": "Projeto reorganizado por operador (grupos {operators} e Comum): guarde-o para manter esta organizacao.",
        "home.reorganized_common": "Projeto reorganizado (grupo Comum): guarde-o para manter esta organizacao.",
        "home.load_partial": "Carregamento incompleto: falha para {operators} (ver o registo).",
        # -- Bridge 1.9: ecrã inicial (clique principal do botão) --
        "home.not_connected": "não ligado",
        "home.connect": "Ligar",
        "home.connect_to_see": "Liga-te para ver os operadores a que tens acesso",
        "home.common_only": "Nenhum operador disponível: só as camadas comuns podem ser carregadas.",
        "home.suffix_checkbox": "Adicionar o nome do operador às camadas",
        "home.loaded_title": "Já no projeto:",
        "home.loaded_operator": "✓ {operator} · {count} camadas",
        "home.loaded_common": "{count} camadas comuns",
        "home.loaded_basemaps": "{count} mapas base",
        "home.tile_layers": "{count} camadas",
        "home.tile_layer_one": "1 camada",
        "home.loaded_operator_one": "✓ {operator} · 1 camada",
        "home.loaded_common_one": "1 camada comum",
        "home.loaded_basemaps_one": "1 mapa base",
        "home.tile_done": "já carregado",
        "home.group_loaded": "já carregado",
        "home.row_operator": "Por operador",
        "home.row_common": "Comum",
        "home.row_all": "tudo",
        "home.row_none": "nada",
        "home.show_expert": "Mostrar todas as camadas",
        "home.none_operator": "Nenhum — camadas comuns",
        "home.step_perimeter": "Âmbito",
        "home.step_presets": "Presets",
        "home.step_layers": "Camadas",
        "home.my_presets": "Os meus presets",
        "home.save_preset": "Guardar a minha seleção…",
        "home.save_preset_prompt": "Nome do preset:",
        "home.options": "Opções",
        "home.load_summary": "{layers} camadas · {basemaps} mapas base",
        "home.btn_load": "Carregar",
        "home.tile.zones": "Zonas",
        "home.tile.genie_civil": "Obras civis",
        "home.tile.cables": "Cabos",
        "home.tile.demand_points": "Pontos de procura",
        "home.checkin_title": "Check-in",
        "home.checkin_profile": "Perfil: {login}",
        "home.checkin_profile_offline": "Perfil: disponível depois de ligado",
        "home.checkin_plugins": "Extensões recomendadas",
        "home.checkin_sharing": "Recursos Constructel",
        "home.rs_configured": "Resource Sharing: repositório Constructel configurado",
        "home.rs_missing": "Resource Sharing: repositório Constructel não configurado",
        "home.fm_configured": "FilterMate: repositório de favoritos Constructel configurado",
        "home.fm_missing": "FilterMate: repositório de favoritos Constructel não configurado",
        "home.sharing_na": "extensão não instalada",
        "home.configure": "Configurar",
        "home.checkin_full": "Refazer o check-in completo",
        "home.projects_title": "Projetos QGIS",
        "home.projects_search": "Pesquisar um projeto…",
        "home.projects_open": "Abrir",
        "home.projects_common": "Comum",
        "home.projects_col_name": "Nome",
        "home.projects_col_description": "Descrição",
        "home.projects_offline": "Ligue-se para listar os projetos guardados.",
        "home.projects_error": "Não foi possível ler a lista de projetos (detalhe no registo de mensagens, separador Constructel Bridge).",
        "home.projects_refresh": "Atualizar",
        "home.projects_refresh_tip": "Verificar a ligação e reler as listas",
        "home.nav_load": "Carregar camadas",
        "home.nav_projects": "Projetos QGIS",
        "home.nav_checkin": "Check-in",
        "home.nav_diagnostic": "Diagnóstico",
        "home.tile.chantier": "Obra",
        "home.tile.osiris": "OSIRIS",
        "home.tile.cadastre": "Cadastro UrbIS",
        "home.tile.urbanisme": "Urbanismo",

        # -- Bridge 1.9: Diagnostico (entrada Estado, utilizavel sem ligacao) --
        "diag.title": "Constructel Bridge - Diagnóstico",
        "diag.running": "Verificação em curso…",
        "diag.section_connection": "Ligação",
        "diag.version_ok": "Plugin Constructel Bridge {installed}: atualizado",
        "diag.version_update": "Plugin Constructel Bridge {installed}: a versão {latest} está disponível",
        "diag.version_unknown": "Plugin Constructel Bridge {installed}: repositório Constructel inacessível ou ilegível ({error})",
        "diag.plugin_ok": "Extensão {name}: instalada e ativada",
        "diag.plugin_update": "Extensão {name}: atualização disponível",
        "diag.plugin_inactive": "Extensão {name}: instalada mas desativada",
        "diag.plugin_missing": "Extensão {name}: não instalada",
        "diag.server_ok": "Servidor Farois {host}:{port}: acessível, certificado válido",
        "diag.server_unreachable": "Servidor Farois {host}:{port}: inacessível ou sem resposta ({error})",
        "diag.server_tls_refused": "Servidor Farois {host}:{port}: ligação cifrada (TLS) recusada",
        "diag.server_cert_invalid": "Servidor Farois {host}:{port}: certificado recusado ({error})",
        "diag.identity_ok": "Identificador nominativo {login}: memorizado, palavra-passe guardada no QGIS",
        "diag.identity_no_password": "Identificador nominativo {login}: palavra-passe não guardada neste posto (Ligação à base de dados)",
        "diag.identity_derived": "Identificador nominativo {login}: deduzido do nome de utilizador do posto, ainda não confirmado por uma ligação",
        "diag.identity_none": "Nenhum identificador nominativo utilizável neste posto: introduza o seu login Windows em Ligação à base de dados",
        "diag.action_install": "Instalar",
        "diag.action_update": "Atualizar",
        "diag.action_activate": "Ativar",
        "diag.action_plugin_manager": "Gestor de extensões",
        "diag.restart": "Executar novamente",

        # -- Onboarding: Page 1 - User profile --
        "onboard.user.title": "Perfil do utilizador",
        "onboard.user.subtitle": "A sua identidade sera associada a cada modificacao de camada.",
        "onboard.user.welcome_new": "<b>Bem-vindo!</b> E um novo utilizador.<br>"
                                    "A sua conta foi criada automaticamente na base de dados Farois.",
        "onboard.user.welcome_back": "<b>Bem-vindo de volta!</b> A sua conta ja existe na base de dados Farois.",
        "onboard.user.field_id": "Identificador:",
        "onboard.user.field_firstname": "Nome:",
        "onboard.user.field_firstname_hint": "Nome (opcional)",
        "onboard.user.field_lastname": "Apelido:",
        "onboard.user.field_lastname_hint": "Apelido",
        "onboard.user.field_email": "Email:",
        "onboard.user.field_email_hint": "Email",
        "onboard.user.note": "<small>Estas informacoes sao armazenadas em <code>ref.users</code> "
                             "e utilizadas para rastrear modificacoes.</small>",

        # -- Onboarding: Page 2 - Plugins --
        "onboard.plugins.title": "Plugins recomendados",
        "home.rs_qgis4": (
            "Resource Sharing nao e compativel com QGIS 4. As colecoes Processing "
            "estao disponiveis em Bridge > Recursos; os simbolos SVG, estilos QML "
            "e modelos de layout podem ser importados manualmente."
        ),
        "onboard.plugins.note_qgis4": (
            "<small>Estes plugins sao instalados a partir do repositorio oficial do QGIS. "
            "As colecoes Processing estao disponiveis em Bridge > Recursos. "
            "Resource Sharing nao e compativel com QGIS 4: importe manualmente "
            "os simbolos SVG, estilos QML e modelos de layout. O Bridge carrega "
            "os estilos das camadas FTTH a partir da base de dados.</small>"
        ),
        "plugin.geocoding.desc": (
            "Pesquise um endereco ou local com Nominatim (OpenStreetMap), "
            "ou encontre um endereco a partir de um ponto no mapa."
        ),
        "plugin.streetview_qgis4.desc": (
            "Abre o Google Street View no navegador. Clique em dois pontos "
            "no mapa para escolher a posicao e a direcao de visualizacao."
        ),
        "onboard.plugins.subtitle": "Estes plugins sao opcionais mas melhoram a experiencia FTTH no QGIS.",
        "onboard.plugins.already_active": "{name}  [ja instalado e ativo]",
        "onboard.plugins.installed_inactive": "{name}  [instalado, nao ativo]",
        "onboard.plugins.note": "<small>Os plugins serao instalados a partir do repositorio oficial do QGIS. "
                                "Tambem pode instala-los manualmente via "
                                "<i>Extensoes > Instalar/Gerir Extensoes</i>.</small>",

        # -- Plugin descriptions --
        "plugin.nominatim.desc": (
            "Localizador de enderecos baseado no Nominatim (OpenStreetMap). "
            "Permite pesquisar um endereco ou local diretamente na barra de pesquisa "
            "do QGIS e fazer zoom ate ele."
        ),
        "plugin.filtermate.desc": (
            "Filtragem avancada multi-camadas. Permite filtrar rapidamente "
            "as entidades visiveis em varias camadas simultaneamente, "
            "ideal para isolar uma zona POP ou seccao de cabo."
        ),
        "plugin.qfieldsync.desc": (
            "Sincronizacao com QField (aplicacao de campo). "
            "Permite preparar um projeto QGIS para o terreno, empacotar "
            "as camadas PostGIS e sincronizar as modificacoes."
        ),
        "plugin.resource_sharing.desc": (
            "Partilha de recursos (estilos QML, simbolos SVG, modelos de layout). "
            "Permite descarregar os recursos Constructel (estilos de camadas FTTH) "
            "a partir do servidor interno. Indispensavel para ter os estilos atualizados."
        ),
        "plugin.streetview.desc": (
            "Integracao do Google Street View no QGIS. "
            "Clique no mapa para abrir um panorama Street View nesse local."
        ),
        "plugin.reloader.desc": (
            "Recarrega um plugin escolhido com um clique. "
            "Util para desenvolvedores testarem rapidamente alteracoes sem reiniciar o QGIS."
        ),

        # -- Onboarding: Page 3 - Resource Sharing --
        "onboard.rs.title": "QGIS Resource Sharing",
        "onboard.rs.subtitle": "Repositorio de recursos Constructel (estilos QML, simbolos, modelos).",
        "onboard.rs.installed": "<b>QGIS Resource Sharing esta instalado.</b><br>"
                                "O repositorio Constructel sera configurado automaticamente.",
        "onboard.rs.not_installed": "<b>QGIS Resource Sharing nao esta instalado.</b><br>"
                                    "Instale-o na pagina anterior ou manualmente, "
                                    "depois volte a executar a configuracao inicial.",
        "onboard.rs.repo_name": "Nome do repositorio:",
        "onboard.rs.repo_url": "URL:",
        "onboard.rs.auto_configure": "Configurar este repositorio automaticamente",
        "onboard.rs.note": "<small>Este repositorio contem os estilos de camadas, simbolos SVG "
                           "e modelos de layout especificos do projeto Farois FTTH.<br>"
                           "URL do servidor interno: <code>http://192.168.160.31:9080/</code></small>",

        # -- Onboarding: Page 4 - Partilha FilterMate --
        "onboard.fm.title": "FilterMate — Favoritos partilhados",
        "onboard.fm.subtitle": "Servidor git Constructel (push/pull dos favoritos de filtro FilterMate).",
        "onboard.fm.installed": "<b>FilterMate esta instalado.</b><br>"
                                "O repositorio git Constructel sera adicionado a extensao "
                                "favorites_sharing do FilterMate.",
        "onboard.fm.not_installed": "<b>FilterMate nao esta instalado.</b><br>"
                                    "Instale-o na pagina anterior ou via "
                                    "<i>Extensoes > Instalar/Gerir Extensoes</i>, "
                                    "depois volte a executar a configuracao inicial.",
        "onboard.fm.repo_name": "Nome do repositorio:",
        "onboard.fm.repo_url": "URL git:",
        "onboard.fm.branch": "Ramo:",
        "onboard.fm.collection": "Colecao alvo:",
        "onboard.fm.auto_configure": "Configurar este repositorio automaticamente",
        "onboard.fm.note": "<small>Adiciona uma entrada em "
                           "<code>EXTENSIONS.favorites_sharing.remote_repos</code> "
                           "no ficheiro <code>FilterMate/config.json</code>. Os bundles serao publicados em "
                           "<code>collections/filtermate/filter_mate/favorites/</code> "
                           "no repositorio bare. A autenticacao fica vazia — configure-a "
                           "via o gestor de repositorios do FilterMate se o servidor exigir.</small>",

        # -- Onboarding: Page 5 - Servicos externos --
        "onboard.services.title": "Servicos cartograficos externos",
        "onboard.services.subtitle": "Ligacoes WMTS, XYZ e WFS adicionadas automaticamente ao QGIS.",
        "onboard.services.note": "<small>Estas ligacoes sao registadas nas definicoes do QGIS no arranque do plugin. "
                                 "Estao disponiveis no painel <b>Sketcher</b> em "
                                 "<i>WMS/WMTS</i>, <i>Mosaicos XYZ</i> e <i>WFS/OGC API - Features</i>.</small>",

        # -- Descricoes dos servicos --
        "service.streetview.desc": (
            "Camada de cobertura Google Streetview. Mostra as areas onde a imagem "
            "Street View esta disponivel como sobreposicao semi-transparente."
        ),
        "service.urbis_wmts.desc": (
            "Mapa base regional UrbIS para a Regiao de Bruxelas-Capital (WMTS). "
            "Ortofotos, mapas topograficos e camadas tematicas do CIRB/CIBG."
        ),
        "service.cartoweb.desc": (
            "Mapa base topografico NGI/IGN CartoWeb cobrindo toda a Belgica (WMTS). "
            "Mosaicos cartograficos multi-escala do Instituto Geografico Nacional."
        ),
        "service.urbis_wfs.desc": (
            "Dados vetoriais cadastrais UrbIS para a Regiao de Bruxelas-Capital (WFS). "
            "Parcelas, edificios e pontos de endereco do geoportal regional."
        ),

        # -- Onboarding: Page 6 - Resumo --
        "onboard.summary.title": "Configuracao concluida",
        "onboard.summary.subtitle": "Resumo das acoes realizadas.",
        "onboard.summary.header": "<b>Acoes realizadas:</b><ul>",
        "onboard.summary.footer": "</ul><br><i>Pode voltar a executar este assistente a qualquer momento via "
                                  "menu Base de dados > Constructel Bridge > Configuracao inicial.</i>",

        # -- Onboarding: Actions --
        "onboard.action.profile_updated": "Perfil atualizado: {first_name} {last_name} ({email})",
        "onboard.action.profile_error": "Erro na atualizacao do perfil: {error}",
        "onboard.action.profile_offline": "Perfil: disponível depois de ligar",
        "onboard.action.no_plugins": "Nenhum plugin adicional selecionado",
        "onboard.action.installer_unavailable": "Instalador de plugins indisponivel ({error}). "
                                                "Instale os plugins manualmente via Extensoes > Instalar.",
        "onboard.action.plugin_activated": "Plugin ativado: {pid}",
        "onboard.action.plugin_installed": "Plugin instalado: {pid}",
        "onboard.action.plugin_error": "Erro no plugin {pid}: {error}",
        "onboard.action.rs_not_installed": "QGIS Resource Sharing nao instalado — repositorio nao configurado",
        "onboard.action.rs_updated": "Repositorio '{name}' atualizado: {url}",
        "onboard.action.rs_exists": "Repositorio '{name}' ja configurado",
        "onboard.action.rs_added": "Repositorio '{name}' adicionado: {url}",
        "onboard.action.fm_not_installed": "FilterMate nao instalado — partilha de favoritos nao configurada",
        "onboard.action.fm_added": "Repositorio git FilterMate 'Constructel' adicionado: {url}",
        "onboard.action.fm_updated": "Repositorio git FilterMate 'Constructel' atualizado: {url}",
        "onboard.action.fm_read_error": "Erro de leitura da config FilterMate: {error}",
        "onboard.action.fm_write_error": "Erro de escrita da config FilterMate: {error}",
        "onboard.action.fm_git_system": "Git de sistema detetado: {path}",
        "onboard.action.fm_git_portable_existing": "Git portatil ja instalado: {path}",
        "onboard.action.fm_git_missing_unix": "git nao encontrado no PATH — instale via o gestor de pacotes (ex. apt install git)",
        "onboard.action.fm_git_installer_missing": "Instalador git portatil do FilterMate nao importavel ({error})",
        "onboard.action.fm_git_unsupported": "Instalacao automatica do git portatil disponivel apenas em Windows",
        "onboard.action.fm_git_downloading": "A descarregar Git portatil para o FilterMate…",
        "onboard.action.fm_git_downloading_pct": "A descarregar Git portatil para o FilterMate… {pct}%",
        "onboard.action.fm_git_installed": "Git portatil instalado: {path}",
        "onboard.action.fm_git_install_failed": "Falha na instalacao do git portatil: {error}",
        "onboard.action.fm_restart_needed": "Nota: o FilterMate deve ser recarregado (ou o QGIS reiniciado) para o novo repositorio aparecer no gestor.",
        "onboard.action.onboarding_done": "Configuracao inicial marcada como concluida",

        # -- Wizard --
        "wizard.title": "Constructel Bridge - Configuracao inicial",

        # -- Diagnosticos mTLS --
        "mtls.cert_missing": "Ficheiro do certificado de cliente nao encontrado.",
        "mtls.key_missing": "Ficheiro da chave privada do certificado de cliente nao encontrado.",
        "mtls.chain_invalid": "O certificado de cliente nao foi assinado pela autoridade configurada.",
        "mtls.expired": "O certificado de cliente expirou.",
        "mtls.not_yet_valid": "O certificado de cliente ainda nao e valido.",
        "mtls.missing_client_auth_eku": "O certificado de cliente nao contem o uso estendido clientAuth.",
        "mtls.not_configured": "mTLS nao configurado (nenhum certificado de cliente).",
        "mtls.cert_required_by_server": "O servidor exige um certificado de cliente valido, mas o nosso foi recusado ou nao esta configurado.",
        "mtls.pgpass_unwritable": "Nao foi possivel escrever o ficheiro de palavras-passe ({path}) - configuracao mTLS abortada.",
        "mtls.activation_failed": "Falha na ativacao mTLS (configuracao PKI nao guardada).",

        # -- Bridge 1.8: login PostgreSQL nominativo via AD --
        "menu.retry_nominal": "Tentar novamente o meu acesso nominativo",
        "menu.retry_nominal_shared": "Tentar novamente o meu acesso nominativo (identificador partilhado em uso)",
        "dialog.login": "Utilizador:",
        "dialog.login_placeholder": "Utilizador Windows (ex. jdupont)",
        "dialog.login_invalid": "Utilizador invalido: letras minusculas, algarismos, . _ - (ex. jdupont; DOMINIO\\jdupont e jdupont@dominio sao aceites).",
        "dialog.reprompt": "Acesso recusado para {login}: palavra-passe errada, ou acesso QGIS ainda nao ativado por um administrador Farois. Introduza novamente a palavra-passe Windows (pedida uma unica vez).",
        "conn.established_nominal": "Ligacao estabelecida como {login} (login nominativo)",
        "conn.connected_nominal": "Ligado como {login} - {scope}",
        "nominal.banner": "{reason}. Identificador partilhado em uso entretanto - Constructel Bridge > Tentar novamente o meu acesso nominativo.",
        "nominal.reason_login_disabled": "O seu acesso QGIS nominativo nao esta ativo: peca-o a um administrador Farois",
        "nominal.reason_auth_refused": "Acesso nominativo recusado para {login} (palavra-passe, ou acesso ainda nao ativado por um administrador Farois)",
        "nominal.reason_unavailable": "Acesso nominativo nao verificavel (servidor, rede ou diretorio AD indisponivel, ver o registo)",
        "nominal.reason_local_setup": "Acesso nominativo impossivel neste posto (gestor de autenticacao QGIS ou certificado do servidor indisponivel, ver o registo)",
        "nominal.reason_no_password": "Acesso nominativo nao tentado (palavra-passe Windows nao introduzida)",
        "nominal.retry_failed": "{reason}. A sessao em curso e mantida.",
        "nominal.no_fallback": "{reason}. Nenhum identificador partilhado disponivel: o QGIS nao esta ligado ao Farois.\n{error}",
        "nominal.login_unusable": "O nome de utilizador do posto '{user}' nao pode servir de login PostgreSQL: acesso nominativo ignorado.",
        "nominal.ca_import_failed": "Nao foi possivel importar a autoridade de certificacao do servidor Farois na base de autenticacao QGIS: acesso nominativo impossivel (verify-full obrigatorio).",
        "nominal.retry_ok": "Acesso nominativo ativo: {login}",
        "nominal.mode_shared": "identificador partilhado ({user})",
        "nominal.mode_nominal": "login nominativo ({login})",
        "scope.all": "toda a rede",
        "scope.none": "nenhum perimetro MRO/POP: camadas de rede vazias",
        "scope.mro": "{count} MRO: {names}",
        "scope.pop": "{count} POP: {names}",
        "scope.sep": "; ",
        "scope.readonly": "so leitura",
        "scope.unknown": "perimetro desconhecido",
        "scope.layers_locked": "{count} camada(s) de rede em so leitura: a sua conta esta em so leitura (funcao Farois sem escrita na rede). Peca a um administrador (Farois, Admin › Utilizadores).",
        "scope.layers_lock_busy": "Camada(s) em edicao, nao passada(s) a so leitura: {names} (o servidor recusara a escrita).",
        "scope.write_refused": "Escrita recusada pelo servidor em {layer} (perimetro ou direitos, ver o registo).",
        "scope.write_refused_perimeter": "Escrita nao autorizada neste perimetro ({layer}): peca a um administrador que marque «escrita» no seu MRO/POP (Farois, Admin › Utilizadores › Perimetro).",
        "scope.write_refused_right": "Escrita recusada pelo servidor em {layer}: falta o direito de escrita.",
        "scope.write_none": "Escrita nao autorizada neste perimetro: peca a um administrador que marque «escrita» no seu MRO/POP (Farois, Admin › Utilizadores › Perimetro).",
        "scope.write_none_short": "escrita: nenhum MRO/POP marcado",
        "scope.write_scoped": "escrita em {dims}",
        "scope.write_all": "escrita em todo o perimetro",
        "home.projets_row": "Projetos de negócio",
        "home.projets_no_operator": "Sem operador",
        "home.projet_tooltip": "Associado, para informação, a {operator} · {count} camadas",
        "home.projet_tooltip_none": "{count} camadas",
        "home.loaded_projets": "{count} camadas de projetos de negócio",
        "home.loaded_projets_one": "1 camada de projeto de negócio",
        "project.neutralized": "{count} elementos de código incorporado neutralizados (macros, ações, funções, formulários, palavras-passe)",
        "project.unsafe_refused": "O projeto QGIS «{name}» não foi aberto: o seu conteúdo é ilegível ou perigoso.",
        "project.qgis_not_found": "O projeto QGIS «{name}» não foi encontrado: foi eliminado ou já não tem acesso a ele.",
        "project.crs_restored": "SRC do projeto restabelecido ({crs}): o projeto foi guardado com um QGIS mais recente ({version}), que este QGIS não lê por completo. Guarde os projetos partilhados com a versão de QGIS mais antiga da equipa.",
        "save.done": "Projeto QGIS «{name}» guardado (versão {version})",
        "people.placeholder": "Procurar uma pessoa (mínimo 3 caracteres)",
        "people.min_chars": "Mínimo 3 caracteres",
        "people.search_error": "Pesquisa impossível",
        "people.max_reached": "{count} pessoas no máximo",
        "people.right_open": "pode abrir",
        "people.right_edit": "pode modificar",
        "people.remove": "Retirar",
        "save.title": "Guardar o projeto atual",
        "save.name": "Nome do projeto QGIS",
        "save.description": "Descrição",
        "save.projet": "Projeto de negócio",
        "save.projet_none": "Nenhum",
        "save.visibility": "Visibilidade",
        "save.private": "Só eu",
        "save.projet_members": "Todos os que têm acesso ao projeto de negócio {projet}",
        "save.projet_members_any": "Todos os que têm acesso ao projeto de negócio",
        "save.people": "Pessoas escolhidas",
        "save.visibility_unchanged": "Atualização de um projeto QGIS existente: a visibilidade não muda (use «Partilhar…» para a alterar).",
        "save.button": "Guardar",
        "save.cancel": "Cancelar",
        "save.name_taken": "Este nome já é usado por um projeto QGIS que não pode modificar.",
        "save.gone": "Este projeto QGIS foi eliminado ou já não o pode modificar. Guarde-o com outro nome.",
        "save.nominative": "Guardar exige o seu login pessoal (ligação nominativa).",
        "save.projet_denied": "Associação recusada: não tem (ou já não tem) acesso a este projeto de negócio.",
        "save.invalid": "Gravação recusada: {message}",
        "save.too_large": "Projeto demasiado grande (256 MiB no máximo).",
        "save.error": "Gravação impossível: {message}",
        "save.unsafe_intro": "Gravação recusada: o projeto incorpora código ou um segredo. Retire:",
        "save.finding_layer": "camada «{layer}»:",
        "save.finding_macros": "macros Python do projeto (Projeto > Propriedades > Macros)",
        "save.finding_expression_functions": "funções de expressão Python incorporadas",
        "save.finding_action": "ação {detail} (código Python ou comando do sistema)",
        "save.finding_form_init": "código Python de inicialização do formulário ({detail})",
        "save.finding_password": "palavra-passe em claro na fonte de dados",
        "save.finding_python_file": "ficheiro Python no arquivo ({detail})",
        "save.name_empty": "Dê um nome ao projeto QGIS.",
        "save.name_too_long": "200 caracteres no máximo.",
        "save.name_control": "Caracteres de controlo (tabulação, quebra de linha) não são permitidos.",
        "save.name_spaces": "Sem espaço no início nem no fim do nome.",
        "save.empty_project": "O projeto atual está vazio.",
        "conflict.title": "Conflito de versão",
        "conflict.changed": "O projeto QGIS «{name}» foi modificado desde que o abriu.",
        "conflict.exists": "Já existe um projeto QGIS «{name}» e pode modificá-lo.",
        "conflict.rename": "Guardar com outro nome…",
        "conflict.overwrite": "Substituir",
        "conflict.cancel": "Cancelar",
        "share.title": "Partilhar o projeto QGIS «{name}»",
        "share.projet_members": "Todos os que têm acesso ao projeto de negócio {projet}",
        "share.who": "Quem tem acesso",
        "share.add": "Adicionar pessoas",
        "share.inoperant": "Sem efeito: esta pessoa já não tem acesso ao projeto de negócio ou um login ativo",
        "share.apply": "Aplicar",
        "share.close": "Fechar",
        "share.restore": "Repor",
        "share.list_error": "Não foi possível ler a lista de partilhas.",
        "share.ineligible_one": "Partilha recusada: 1 pessoa não pode receber este projeto (sem acesso ao projeto de negócio ou login inativo).",
        "share.ineligible": "Partilha recusada: {count} pessoas não podem receber este projeto (sem acesso ao projeto de negócio ou login inativo).",
        "share.denied": "A partilha está reservada ao proprietário, que tem de ter ainda acesso ao projeto de negócio.",
        "share.error": "Partilha impossível: {message}",
        "share.partial": "{done} passos aplicados antes do erro; os seguintes não foram.",
        "share.done": "Partilha atualizada.",
        "delete.title": "Eliminar o projeto QGIS",
        "delete.confirm": "Eliminar definitivamente o projeto QGIS «{name}» e as suas partilhas? Esta ação é irreversível.",
        "delete.done": "Projeto QGIS eliminado.",
        "delete.missing": "Projeto QGIS não encontrado (já eliminado?).",
        "delete.denied": "A eliminação está reservada ao proprietário.",
        "delete.error": "Eliminação impossível: {message}",
        "qgis.section_mine": "Os meus projetos ({count})",
        "qgis.section_shared": "Partilhados comigo ({count})",
        "qgis.section_published": "Publicados ({count})",
        "qgis.published_unattached": "Sem projeto de negócio",
        "qgis.col_projet": "Projeto de negócio",
        "qgis.col_detail": "Detalhe",
        "qgis.badge_private": "privado",
        "qgis.badge_shared_one": "partilhado com 1 pessoa",
        "qgis.badge_shared": "partilhado com {count} pessoas",
        "qgis.badge_projet": "todos os que têm acesso a {projet}",
        "qgis.badge_published": "publicado",
        "qgis.from_owner": "de {owner}",
        "qgis.can_edit": "pode modificar",
        "qgis.can_open": "pode abrir",
        "qgis.nominative_required": "Os seus projetos QGIS estão disponíveis com o seu login pessoal (ligação nominativa).",
        "qgis.legacy_projet_group": "Projetos QGIS (esquema projet)",
        "qgis.save_current": "Guardar o projeto atual…",
        "qgis.share": "Partilhar…",
        "qgis.delete": "Eliminar",
        "save.share_refused_one": "Projeto QGIS guardado; partilha recusada para 1 pessoa",
        "save.share_refused": "Projeto QGIS guardado; partilha recusada para {count} pessoas",
        "save.share_failed": "Não foi possível aplicar a visibilidade ({message}); use «Partilhar…» para a definir.",
        "save.finding_embedded_project": "camada ou grupo incorporado de outro ficheiro de projeto ({detail})",
        "disquette.conflict": "O projeto QGIS «{name}» foi modificado noutro lado desde que o abriu ou guardou: nada foi substituído e as suas alterações continuam no QGIS. Para as manter, use «Guardar o projeto atual…» do Bridge (substituir ou outro nome) ou «Guardar como…» (cópia local).",
        "disquette.read_only": "Pode abrir o projeto QGIS «{name}» mas não o pode modificar: nada foi guardado. Use «Guardar como…» (cópia local) ou «Guardar o projeto atual…» do Bridge com outro nome.",
        "disquette.detached": "O projeto atual já não está ligado ao projeto QGIS «{name}» na base de dados: nada foi guardado. Volte a abri-lo a partir do Bridge, ou use «Guardar como…» ou «Guardar o projeto atual…» do Bridge.",
        "disquette.refused": "{reason}\nNada foi guardado na base de dados; as suas alterações continuam no QGIS.",
        "disquette.open_via_bridge": "Este projeto QGIS está guardado na base de dados: abra-o a partir do Constructel Bridge (página Projetos QGIS).",
        "disquette.open_offline": "Ligue-se ao Bridge com o seu login pessoal e volte a abrir o projeto QGIS «{name}» a partir da página Projetos QGIS.",
        "disquette.unavailable": "O Constructel Bridge não está carregado: nada foi guardado. Use «Guardar como…» para uma cópia local.",
        # -- Ressources Constructel (2.3) --
        "res.group_catalogue": "Catálogo Constructel",
        "res.status_read": "Catálogo lido em {date}",
        "res.status_offline": "Sem ligação · cópia de {date}",
        "res.status_syncing": "A ler o catálogo…",
        "res.status_never": "Catálogo nunca lido: verifique o acesso à rede Constructel e volte a ler.",
        "res.state_ok": "Atualizado",
        "res.state_kept_hash": "Atualização recusada (impressão digital não conforme): versão {version} mantida",
        "res.state_kept_download": "Atualização não transferida: versão {version} mantida",
        "res.state_unavailable_hash": "Indisponível: impressão digital não conforme",
        "res.state_unavailable_download": "Indisponível: não transferido",
        "res.state_unavailable_altered": "Indisponível: cópia local modificada, volte a ler o catálogo",
        "res.state_load_error": "Indisponível: erro ao carregar (ver o registo Constructel Bridge)",
        "res.duplicate_help_rs": "Esta ferramenta também está instalada pelo Resource Sharing (script:{name}) e aparece duas vezes na caixa de ferramentas Processamento. Para retirar o duplicado: Módulos › Resource Sharing › Instalados, desinstale a coleção. Um modelo que chama script:{name} deverá então chamar constructel:{name}. O Bridge não apaga nada por si.",
        "res.duplicate_help_folder": "Esta ferramenta também está na pasta de scripts Processamento do seu perfil QGIS (script:{name}) e aparece duas vezes na caixa de ferramentas Processamento. Para retirar o duplicado, apague esse ficheiro da pasta de scripts (Configurações › Opções › Processamento › Scripts). Um modelo que chama script:{name} deverá então chamar constructel:{name}. O Bridge não apaga nada por si.",
        "res.details_title": "{name} — detalhes",
        "res.details_version": "Versão",
        "res.details_sha": "Impressão digital (sha256)",
        "res.details_source": "Origem",
        "res.details_author": "Autor desta versão",
        "res.details_copy": "Cópia local",
        "res.details_algorithms": "Algoritmos",
        "res.details_files": "Ficheiros",
        "res.details_binary": "Ficheiro binário: não apresentado.",
        "menu.resources": "Recursos Constructel",
        "res.state_qgis_version": "Indisponível: requer o QGIS {version}",
        # -- Bridge 2.4 : dock par collection --
        "res.group_mine": "Os meus recursos fora de coleções",
        "res.state_offline_missing": "Indisponível: conteúdo não obtido, volte a ler",
        "res.add_file": "Publicar um ficheiro…",
        "res.add_to_title": "Adicionar à coleção Bridge",
        "res.added_to": "«{name}» adicionado à coleção «{collection}».",
        "res.delete_title": "Eliminar o recurso",
        "res.delete_confirm": "Eliminar «{name}»? Vai desaparecer de: {collections}. Esta ação é definitiva.",
        "res.delete_confirm_private": "Eliminar «{name}»? Esta ação é definitiva.",
        "res.deleted": "Recurso «{name}» eliminado.",
        "res.trust_title": "Confiar em «{name}»?",
        "res.trust_warning": "Este script foi escrito por {author}. Só será executado depois de aceitar esta versão.",
        "res.trust_accept": "Confiar nesta versão",
        "res.trust_cancel": "Cancelar",
        "res.trust_version_changed": "Este recurso mudou enquanto o lia: nada foi aceite. Verifique a nova versão.",
        "res.details_date": "Data da versão",
        "res.menu_refresh": "Atualizar os recursos",
        "res.menu_review": "Recursos a aprovar…",
        "res.menu_review_count": "Recursos a aprovar ({count})…",
        "res.menu_log": "Registo dos recursos",
        "res.pending_notice": "Recursos partilhados a aguardar a sua aprovação: {count}. Só serão carregados no Processamento depois de confiar na sua versão.",
        "res.review_button": "Examinar…",
        "res.review_none": "Nenhum recurso aguarda a sua aprovação.",
        "res.review_done": "Recursos aprovados e disponíveis no Processamento (fornecedor Constructel): {count}.",
        "res.widened_notice": "O proprietário de uma coleção alargou a visibilidade depois de adicionar os seus recursos ({count} em causa): retire-os da coleção ou clique em « Visto ».",

        # -- Bridge 2.4 : collections, visibilite --
        "coll.vis_projet_all": "titulares de direitos {code}",
        "coll.vis_projet_restricted": "projeto de negócio {code}, pessoas escolhidas",
        "coll.vis_qgis": "projeto QGIS {name}",
        "coll.vis_readers": "{count} leitor(es)",
        "coll.vis_contributors": "{count} contribuidor(es)",
        "coll.vis_members_unknown": "pessoas escolhidas pelo proprietário",
        "coll.vis_private": "só eu",

        # -- Bridge 2.4 : collections, dialogues --
        "coll.add_title": "Adicionar «{name}» a uma coleção",
        "coll.update_title": "Atualizar «{name}»",
        "coll.collection": "Coleção:",
        "coll.also_add_to": "Adicionar também a:",
        "coll.none": "(nenhuma)",
        "coll.new_inline": "+ Nova coleção…",
        "coll.resource_name": "Nome do recurso:",
        "coll.description": "Descrição:",
        "coll.attachments": "Ficheiros anexos:",
        "coll.attach": "+ Anexar",
        "coll.attach_remove": "Retirar o ficheiro escolhido",
        "coll.attach_title": "Ficheiros a anexar",
        "coll.attach_filter": "Anexos (*.svg *.qml *.png *.txt *.md *.json *.csv)",
        "coll.visible_from": "Visível para: {parts}",
        "coll.visible_unchanged": "Visibilidade inalterada (mesmas coleções)",
        "coll.no_collection": "Ainda não tem nenhuma coleção: crie uma com «+ Nova coleção…».",
        "coll.present_in": "Presente em: {names}",
        "coll.present_none": "nenhuma coleção (só você a vê)",
        "coll.cancel": "Cancelar",
        "coll.add_button": "Adicionar",
        "coll.update_button": "Atualizar",
        "coll.new_title": "Nova coleção Bridge",
        "coll.collection_name": "Nome da coleção:",
        "coll.projet": "Projeto de negócio:",
        "coll.projet_none": "(nenhum)",
        "coll.projet_fixed": "Definido na criação: a coleção fica reservada aos titulares de direitos deste projeto.",
        "coll.share_project": "Partilhar com todos os titulares de direitos",
        "coll.qgis_project": "Projeto QGIS:",
        "coll.qgis_none": "(nenhum)",
        "coll.people": "Leitores e contribuidores:",
        "coll.role_reader": "leitor",
        "coll.role_contributor": "contribuidor",
        "coll.create_button": "Criar",
        "coll.conflict_title": "Recurso já publicado",
        "coll.conflict_exists": "Já publicou um recurso chamado «{name}».",
        "coll.conflict_changed": "O recurso «{name}» foi atualizado noutro computador desde a leitura.",
        "coll.conflict_update_existing": "Atualizar o recurso existente",
        "coll.conflict_other_name": "Escolher outro nome",
        "coll.conflict_overwrite": "Substituir",
        "coll.conflict_save_as": "Guardar com outro nome",

        # -- Bridge 2.4 : collections, messages --
        "coll.offline": "As coleções Bridge exigem uma ligação à base de dados: use Constructel Bridge › Ligação à base de dados.",
        "coll.nominative_required": "Publicar numa coleção Bridge exige o seu login nominativo (conta Windows): está ligado com o login partilhado. Volte a ligar-se com o seu login nominativo em Constructel Bridge › Ligação à base de dados.",
        "coll.published": "«{name}» publicado na coleção «{collection}».",
        "coll.updated": "«{name}» atualizado no Bridge.",
        "coll.updated_added": "«{name}» atualizado e adicionado à coleção «{collection}».",
        "coll.choose_other_name": "Escolha outro nome para o recurso e confirme de novo.",
        "coll.created_partially": "A coleção foi criada, mas os seus {step} não puderam ser todos definidos:",
        "coll.step_contributors": "contribuidores",
        "coll.step_readers": "leitores",
        "coll.step_qgis": "projeto QGIS",
        "coll.err_conflict": "Este elemento foi alterado noutro computador: volte a lê-lo e tente de novo.",
        "coll.err_name_taken": "Já tem um recurso com este nome.",
        "coll.err_collection_name_taken": "Já tem uma coleção com este nome: escolha outro.",
        "coll.err_gone": "Este elemento já não existe ou já não lhe é visível.",
        "coll.err_coll_not_found": "Esta coleção já não existe ou já não lhe é visível.",
        "coll.err_resource_not_found": "Este recurso já não existe ou já não lhe é visível.",
        "coll.err_coll_not_owner": "Só o proprietário da coleção pode fazer isto.",
        "coll.err_not_owner": "Só o autor do recurso pode fazer isto.",
        "coll.err_denied": "A base de dados recusou esta operação para a sua conta.",
        "coll.publication_suspended": "A partilha de scripts está suspensa; os scripts validados são distribuídos pela TI.",
        "coll.err_not_contributor": "Não é proprietário nem contribuidor desta coleção.",
        "coll.err_projet_denied": "Não tem acesso a este projeto de negócio.",
        "coll.err_qgis_denied": "Não pode editar este projeto QGIS.",
        "coll.err_ineligible": "{count} pessoa(s) não são titulares de direitos do projeto de negócio desta coleção.",
        "coll.err_successor_ineligible": "O sucessor não é titular de direitos do projeto de negócio de uma das coleções.",
        "coll.err_bad_path": "Um nome de ficheiro anexo não é aceite pela base de dados.",
        "coll.err_bad_content": "O conteúdo do ficheiro não é aceite pela base de dados (texto UTF-8, modelo em XML).",
        "coll.err_kind_fixed": "O tipo de um recurso é definido na criação: publique-o com outro nome.",
        "coll.err_not_attached": "A partilha com todos os titulares de direitos exige um projeto de negócio.",
        "coll.err_bad_name": "Nome inválido: 1 a 100 caracteres, sem caracteres de controlo nem espaços no início ou no fim.",
        "coll.err_bad_kind": "Só scripts e modelos podem ser publicados.",
        "coll.err_projet_fixed": "O projeto de negócio é definido na criação.",
        "coll.err_invalid": "A base de dados recusou estes valores.",
        "coll.err_too_large": "Um ficheiro é demasiado grande (1 MB no máximo).",
        "coll.err_too_many_files": "Demasiados ficheiros anexos (20 no máximo).",
        "coll.err_error": "Erro inesperado da base de dados: os detalhes estão no registo do Constructel Bridge.",
        "coll.err_main_unreadable": "O ficheiro já não pode ser lido (movido, apagado ou maior que 1 MB).",
        "coll.err_main_empty": "O ficheiro está vazio.",
        "coll.err_main_too_large": "O ficheiro excede 1 MB.",
        "coll.err_main_not_utf8": "O ficheiro não é texto UTF-8.",
        "coll.err_main_not_model": "Este ficheiro não é um modelo do Processamento (.model3).",
        "coll.err_att_too_many": "{count} ficheiros anexos no máximo.",
        "coll.err_att_bad_path": "Ficheiro anexo recusado: {path} (svg, qml, png, txt, md, json ou csv; letras, dígitos, - e _; 3 subpastas no máximo).",
        "coll.err_att_too_large": "Ficheiro anexo com mais de 1 MB: {path}",
        "coll.err_att_duplicate": "Dois ficheiros anexos têm o mesmo nome: {path}",
        "coll.err_att_clash": "Um ficheiro anexo tem o nome de uma pasta: {path}",
        "coll.err_att_unreadable": "Ficheiro anexo ilegível: {path}",

        # -- Bridge 2.4 : collections, menus contextuels --
        "menu.coll_add": "Adicionar à coleção Bridge…",
        "menu.coll_update": "Atualizar no Bridge…",
        "menu.coll_new": "Nova coleção Bridge…",
        "menu.coll_manage": "Gerir coleções Bridge…",
        "menu.coll_delete": "Eliminar do Bridge…",
        "menu.coll_add_other": "Adicionar a outra coleção Bridge…",
        "coll.err_unexpected": "Coleções Bridge: erro inesperado, os detalhes estão no registo do Constructel Bridge.",
        "coll.err_source_unreadable": "Este script ou modelo não pode ser publicado: ficheiro não encontrado, ilegível, com mais de 1 MB ou sem algoritmo do Processamento.",
        "coll.manage_title": "Gerir coleções Bridge",
        "coll.settings": "Definições",
        "coll.members": "Leitores e contribuidores",
        "coll.members_error": "Não foi possível ler a lista de leitores e contribuidores: volte a abrir esta janela mais tarde (detalhes no registo do Constructel Bridge).",
        "coll.members_add": "Adicionar pessoas:",
        "coll.member_inoperant": "sem acesso ao projeto de negócio",
        "coll.member_remove": "Retirar",
        "coll.resources": "Recursos",
        "coll.res_empty": "Nenhum recurso nesta coleção.",
        "coll.res_unknown": "(recurso ilegível)",
        "coll.res_version": "v{version} · {date} · {sha}",
        "coll.res_widened": "visibilidade alargada",
        "coll.res_update": "Atualizar…",
        "coll.res_remove": "Retirar da coleção",
        "coll.res_ack": "Visto",
        "coll.save": "Guardar",
        "coll.delete": "Eliminar a coleção",
        "coll.leave": "Sair da coleção",
        "coll.close": "Fechar",
        "coll.none_visible": "Nenhuma coleção visível: crie uma com «Nova coleção Bridge…».",
        "coll.widen_title": "Alargar a visibilidade da coleção",
        "coll.widen_confirm": "Esta coleção contém recursos de outros autores: {authors}. Ficarão visíveis para um público mais alargado; cada autor verá o distintivo «visibilidade alargada» e poderá retirar o seu recurso. Continuar?",
        "coll.delete_title": "Eliminar a coleção",
        "coll.delete_confirm": "Eliminar a coleção «{name}»? Os seus leitores e contribuidores deixarão de ter acesso. Os recursos não são eliminados: ficam em «Os meus recursos» dos seus autores.",
        "coll.leave_title": "Sair da coleção",
        "coll.leave_confirm": "Sair da coleção «{name}»? Os seus recursos serão retirados desta coleção (ficam em «Os meus recursos»).",
        "coll.saved": "Coleção «{name}» guardada.",
        "coll.deleted": "Coleção «{name}» eliminada; os seus recursos ficam em «Os meus recursos».",
        "coll.left": "Saiu da coleção «{name}».",
        "coll.err_read": "Não foi possível ler as coleções Bridge: tente de novo (detalhes no registo do Constructel Bridge).",
        "coll.update_pick_title": "Ficheiro do script ou do modelo a publicar",
        "coll.update_pick_filter": "Scripts e modelos do Processamento (*.py *.model3)",
        "coll.none_visible_ask": "Nenhuma coleção visível. Criar já uma nova coleção Bridge?",
        "coll.saved_partially": "Parte das definições foi guardada (o que escreveu é mantido);",

        # -- Bridge 2.4 : collections, revue --
        "coll.err_remote_unreadable": "Os ficheiros já anexados a este recurso não puderam ser relidos (perder-se-iam): tente de novo ou anexe-os outra vez.",
    },
}
