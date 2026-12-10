/** Whether the app runs inside a Tauri webview (vs plain browser/tests). */
export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}
