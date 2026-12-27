"""Branded email layout. The markup matches the existing receipts so emails look the same as before."""

import html as html_lib

FOOTER = "Cosmara Group · Nairobi, Kenya · cosmaragroup@gmail.com"


def _esc(value):
    return html_lib.escape("" if value is None else str(value))


def layout(title, rows, footer=FOOTER, intro=None):
    body_rows = "".join(
        f"<tr><td style='padding:6px 12px 6px 0;color:#6b7280;vertical-align:top'>{_esc(label)}</td>"
        f"<td style='padding:6px 0;color:#111827'>{_esc(value)}</td></tr>"
        for label, value in rows
        if value not in (None, "")
    )
    intro_html = f"<p style='margin:0 0 16px;color:#374151'>{_esc(intro)}</p>" if intro else ""
    return (
        "<!doctype html><html><body style='margin:0;background:#f5f1e8;font-family:Arial,sans-serif'>"
        "<div style='max-width:560px;margin:0 auto;padding:24px'>"
        "<div style='background:#ffffff;border-radius:12px;padding:28px'>"
        f"<h1 style='margin:0 0 12px;font-size:20px;color:#526A50'>{_esc(title)}</h1>"
        f"{intro_html}"
        f"<table style='width:100%;border-collapse:collapse;font-size:14px'>{body_rows}</table>"
        "</div>"
        f"<p style='font-size:12px;color:#6b7280;text-align:center'>{_esc(footer)}</p>"
        "</div></body></html>"
    )


def text_version(title, rows, intro=None):
    lines = [title]
    if intro:
        lines += ["", intro]
    lines.append("")
    lines += [f"{label}: {value}" for label, value in rows if value not in (None, "")]
    lines += ["", FOOTER]
    return "\n".join(lines)
