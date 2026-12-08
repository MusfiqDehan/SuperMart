/// Bundle identifier used before the SuperMart rebrand. The OS derives the app
/// data directory from this, so upgraded installs have their existing database
/// sitting in a sibling directory.
const LEGACY_BUNDLE_ID: &str = "com.geekssort.sortorium.pos";

/// Adopt the pre-rebrand database, if this install predates the rename.
///
/// The local SQLite cache is not disposable: `checkout_outbox` holds sales that
/// were rung up offline and have not yet been replayed to the server. The rebrand
/// changed both the file name (sortorium.db -> supermart.db) and the bundle
/// identifier (which moves the whole app data directory), so without this an
/// upgrade would silently strand those unsynced sales.
fn migrate_legacy_database(app: &tauri::App) {
    use tauri::Manager;

    let Ok(dir) = app.path().app_data_dir() else {
        return;
    };
    if let Err(err) = std::fs::create_dir_all(&dir) {
        eprintln!("could not create app data dir: {err}");
        return;
    }

    // Same directory (identifier unchanged) first, then the old identifier's
    // directory alongside it.
    let legacy_dir = dir.parent().map(|parent| parent.join(LEGACY_BUNDLE_ID));
    let sources = std::iter::once(dir.clone()).chain(legacy_dir.into_iter());

    for source in sources {
        for suffix in ["", "-wal", "-shm"] {
            let from = source.join(format!("sortorium.db{suffix}"));
            let to = dir.join(format!("supermart.db{suffix}"));
            // Never clobber a database that already exists under the new name.
            if from.exists() && !to.exists() {
                if let Err(err) = std::fs::rename(&from, &to) {
                    eprintln!("failed to migrate {}: {err}", from.display());
                }
            }
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    use tauri::{image::Image, Manager};

    // 128x128 is reliable for GTK/Wayland dock icons; 512x512 can fail silently on Linux.
    const APP_ICON: Image<'static> = tauri::include_image!("icons/128x128.png");

    tauri::Builder::default()
        .plugin(tauri_plugin_http::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_sql::Builder::default().build())
        .plugin(tauri_plugin_store::Builder::default().build())
        // Auth tokens live in an encrypted Stronghold vault instead of the
        // webview's localStorage. The vault key comes from the JS side, which
        // generates a random device secret once and keeps it in
        // settings.json (app-data dir, outside webview storage) — so tokens
        // are encrypted at rest and never readable as plain text from a
        // compromised page.
        .plugin(
            tauri_plugin_stronghold::Builder::new(|password| {
                Vec::from(password)
            })
            .build(),
        )
        .setup(|app| {
            // Must run before the webview asks the sql plugin to open the database.
            migrate_legacy_database(app);

            for window in app.webview_windows().values() {
                let _ = window.set_icon(APP_ICON.clone());
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
