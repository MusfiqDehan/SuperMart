import DOMPurify from "dompurify";

/**
 * Sanitizes server-rendered receipt HTML before it is injected into the DOM
 * (receipt preview or print window). Receipt markup comes from tenant-controlled
 * store settings via the backend; in the Tauri webview an injected script could
 * read tokens from storage and rewrite pending offline sales, so this must never
 * be trusted raw.
 *
 * Only formatting tags/attributes survive: no scripts, event handlers, or
 * remote resources.
 */
const ALLOWED_TAGS = [
  "p",
  "br",
  "hr",
  "span",
  "div",
  "b",
  "strong",
  "i",
  "em",
  "u",
  "s",
  "small",
  "sub",
  "sup",
  "h1",
  "h2",
  "h3",
  "h4",
  "h5",
  "h6",
  "ul",
  "ol",
  "li",
  "table",
  "thead",
  "tbody",
  "tr",
  "td",
  "th",
];

const ALLOWED_ATTR = ["class", "style", "colspan", "rowspan", "align"];

export function sanitizeReceiptHtml(html: string): string {
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    FORBID_ATTR: ["srcset"],
    ALLOW_DATA_ATTR: false,
  });
}
