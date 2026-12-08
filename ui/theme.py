"""Visual theme and small presentation helpers for the Streamlit UI.

Native widgets are themed in ``.streamlit/config.toml``.  The CSS in this module
only styles author-defined ``.mv-*`` components (hero, cards, badges, status
panels, source boxes) so it never depends on Streamlit's private class names.
"""

from __future__ import annotations

import html
from string import Template

import streamlit as st

_LIGHT = {
    "surface": "#FFFFFF",
    "surface_alt": "#F7FBFC",
    "ink": "#0F172A",
    "muted": "#52646B",
    "border": "#D5E3E6",
    "soft": "#F2F8F8",
    "shadow": "rgba(15, 60, 68, 0.08)",
    "ok_bg": "#DCFCE7",
    "ok_text": "#166534",
    "ok_border": "#BBF7D0",
    "err_bg": "#FEE2E2",
    "err_text": "#991B1B",
    "err_border": "#FECACA",
    "warn_bg": "#FEF3C7",
    "warn_text": "#92400E",
    "warn_border": "#FDE68A",
    "info_bg": "#DBEAFE",
    "info_text": "#1E40AF",
    "info_border": "#BFDBFE",
    "neutral_bg": "#E2E8F0",
    "neutral_text": "#334155",
    "neutral_border": "#CBD5E1",
}

_DARK = {
    "surface": "#111C2B",
    "surface_alt": "#0F1A28",
    "ink": "#E6EEF3",
    "muted": "#A7BAC6",
    "border": "#243449",
    "soft": "#0F1A28",
    "shadow": "rgba(0, 0, 0, 0.35)",
    "ok_bg": "rgba(52, 211, 153, 0.14)",
    "ok_text": "#6EE7B7",
    "ok_border": "rgba(52, 211, 153, 0.32)",
    "err_bg": "rgba(248, 113, 113, 0.14)",
    "err_text": "#FCA5A5",
    "err_border": "rgba(248, 113, 113, 0.32)",
    "warn_bg": "rgba(251, 191, 36, 0.12)",
    "warn_text": "#FCD34D",
    "warn_border": "rgba(251, 191, 36, 0.30)",
    "info_bg": "rgba(125, 211, 252, 0.12)",
    "info_text": "#7DD3FC",
    "info_border": "rgba(125, 211, 252, 0.30)",
    "neutral_bg": "rgba(148, 163, 184, 0.16)",
    "neutral_text": "#CBD5E1",
    "neutral_border": "rgba(148, 163, 184, 0.30)",
}

_CSS = Template(
    """
<style>
:root {
    --mv-surface: $surface;
    --mv-surface-alt: $surface_alt;
    --mv-ink: $ink;
    --mv-muted: $muted;
    --mv-border: $border;
    --mv-soft: $soft;
    --mv-shadow: $shadow;
    --mv-primary: #0F766E;
    --mv-primary-dark: #0B5F59;
    --mv-accent: #14B8A6;
}

/* ---------------------------------------------------------------- brand ---- */
.mv-brand {
    display: flex;
    align-items: center;
    gap: .75rem;
    padding: .35rem 0 .15rem 0;
}
.mv-brand-mark {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 42px;
    height: 42px;
    flex: 0 0 auto;
    border-radius: 13px;
    color: #FFFFFF;
    background: linear-gradient(135deg, #0B5F59 0%, #0F766E 55%, #14B8A6 100%);
    box-shadow: 0 8px 18px rgba(15, 118, 110, 0.28);
}
.mv-brand-name {
    font-family: 'Manrope', sans-serif;
    font-weight: 800;
    font-size: 1.12rem;
    line-height: 1.15;
    color: var(--mv-ink);
    letter-spacing: -.01em;
}
.mv-brand-sub {
    font-size: .72rem;
    font-weight: 600;
    letter-spacing: .08em;
    text-transform: uppercase;
    color: var(--mv-muted);
}

/* ----------------------------------------------------------------- hero ---- */
.mv-hero {
    position: relative;
    display: flex;
    gap: 1.15rem;
    align-items: center;
    overflow: hidden;
    margin-bottom: 1.2rem;
    padding: 1.55rem 1.8rem;
    border-radius: 22px;
    color: #FFFFFF;
    background:
        radial-gradient(900px 260px at 108% -30%, rgba(45, 212, 191, 0.50), transparent 62%),
        radial-gradient(520px 220px at -8% 130%, rgba(125, 211, 252, 0.26), transparent 60%),
        linear-gradient(118deg, #0B3A44 0%, #115E59 58%, #0F766E 100%);
    box-shadow: 0 18px 40px rgba(11, 58, 68, 0.24);
}
.mv-hero::after {
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image:
        linear-gradient(rgba(255, 255, 255, 0.055) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.055) 1px, transparent 1px);
    background-size: 26px 26px;
    mask-image: linear-gradient(90deg, transparent 0%, rgba(0, 0, 0, 0.6) 100%);
    -webkit-mask-image: linear-gradient(90deg, transparent 0%, rgba(0, 0, 0, 0.6) 100%);
}
.mv-hero-icon {
    position: relative;
    z-index: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 58px;
    height: 58px;
    flex: 0 0 auto;
    border-radius: 17px;
    color: #FFFFFF;
    background: rgba(255, 255, 255, 0.13);
    border: 1px solid rgba(255, 255, 255, 0.26);
    backdrop-filter: blur(4px);
}
.mv-hero-copy { position: relative; z-index: 1; min-width: 0; }
.mv-eyebrow {
    margin-bottom: .3rem;
    font-size: .71rem;
    font-weight: 700;
    letter-spacing: .15em;
    text-transform: uppercase;
    color: #99F6E4;
}
.mv-hero h1 {
    margin: 0;
    font-family: 'Manrope', sans-serif;
    font-size: clamp(1.45rem, 2.4vw, 2rem);
    font-weight: 800;
    line-height: 1.15;
    letter-spacing: -.02em;
    color: #FFFFFF;
}
.mv-hero p {
    margin: .4rem 0 0 0;
    max-width: 78ch;
    font-size: .95rem;
    line-height: 1.55;
    color: #D5F2EF;
}
@media (max-width: 640px) {
    .mv-hero { padding: 1.2rem 1.15rem; }
    .mv-hero-icon { display: none; }
}

/* ----------------------------------------------------------------- cards ---- */
.mv-card {
    height: 100%;
    padding: 1.05rem 1.15rem;
    border: 1px solid var(--mv-border);
    border-radius: 16px;
    background: var(--mv-surface);
    box-shadow: 0 6px 18px var(--mv-shadow);
}
.mv-card h3,
.mv-card h4 {
    margin: .2rem 0 .45rem 0;
    color: var(--mv-ink);
    font-family: 'Manrope', sans-serif;
    font-weight: 700;
}
.mv-muted { color: var(--mv-muted); font-size: .9rem; line-height: 1.55; }
.mv-small { color: var(--mv-muted); font-size: .8rem; }

/* ---------------------------------------------------------------- badges ---- */
.mv-badge {
    display: inline-flex;
    align-items: center;
    gap: .3rem;
    padding: .18rem .56rem;
    border: 1px solid transparent;
    border-radius: 999px;
    font-size: .7rem;
    font-weight: 700;
    letter-spacing: .04em;
    text-transform: uppercase;
    white-space: nowrap;
}
.mv-badge-match   { background: $ok_bg;      color: $ok_text;      border-color: $ok_border; }
.mv-badge-mismatch{ background: $err_bg;     color: $err_text;     border-color: $err_border; }
.mv-badge-review  { background: $warn_bg;    color: $warn_text;    border-color: $warn_border; }
.mv-badge-info    { background: $info_bg;    color: $info_text;    border-color: $info_border; }
.mv-badge-neutral { background: $neutral_bg; color: $neutral_text; border-color: $neutral_border; }

/* ------------------------------------------------------------ status panel ---- */
.mv-status {
    display: flex;
    align-items: flex-start;
    gap: .8rem;
    margin-bottom: .95rem;
    padding: 1rem 1.1rem;
    border: 1px solid;
    border-radius: 15px;
}
.mv-status-dot {
    flex: 0 0 auto;
    width: 11px;
    height: 11px;
    margin-top: .32rem;
    border-radius: 999px;
    background: currentColor;
    box-shadow: 0 0 0 4px rgba(255, 255, 255, 0.10);
}
.mv-status-title {
    font-family: 'Manrope', sans-serif;
    font-size: .82rem;
    font-weight: 800;
    letter-spacing: .07em;
    text-transform: uppercase;
}
.mv-status-desc { margin-top: .2rem; font-size: .9rem; line-height: 1.5; }
.mv-status-ok      { background: $ok_bg;      color: $ok_text;      border-color: $ok_border; }
.mv-status-warn    { background: $warn_bg;    color: $warn_text;    border-color: $warn_border; }
.mv-status-danger  { background: $err_bg;     color: $err_text;     border-color: $err_border; }
.mv-status-info    { background: $info_bg;    color: $info_text;    border-color: $info_border; }
.mv-status-neutral { background: $neutral_bg; color: $neutral_text; border-color: $neutral_border; }

/* -------------------------------------------------------------- notices ---- */
.mv-safety {
    margin-top: .4rem;
    padding: .9rem 1rem;
    border: 1px solid $warn_border;
    border-left: 4px solid #D97706;
    border-radius: 12px;
    background: $warn_bg;
    color: $warn_text;
    font-size: .89rem;
    line-height: 1.55;
}
.mv-source {
    margin-top: .45rem;
    padding: .5rem .65rem;
    border: 1px dashed var(--mv-border);
    border-radius: 9px;
    background: var(--mv-soft);
    color: var(--mv-muted);
    font-size: .78rem;
    line-height: 1.45;
    word-break: break-word;
}
.mv-step {
    margin-bottom: .55rem;
    padding: .75rem .9rem;
    border-left: 4px solid var(--mv-accent);
    border-radius: 10px;
    background: var(--mv-surface);
}

/* ----------------------------------------------------------------- table ---- */
.mv-table-wrap {
    overflow-x: auto;
    padding: .35rem .45rem;
    border: 1px solid var(--mv-border);
    border-radius: 14px;
    background: var(--mv-surface);
}
table.mv-table {
    width: 100%;
    border-collapse: collapse;
    font-size: .9rem;
}
table.mv-table thead th {
    padding: .62rem .6rem;
    border-bottom: 1px solid var(--mv-border);
    color: var(--mv-muted);
    font-size: .72rem;
    font-weight: 700;
    letter-spacing: .07em;
    text-align: left;
    text-transform: uppercase;
    white-space: nowrap;
}
table.mv-table tbody td {
    padding: .58rem .6rem;
    border-bottom: 1px solid var(--mv-border);
    color: var(--mv-ink);
    vertical-align: top;
}
table.mv-table tbody tr:last-child td { border-bottom: none; }
table.mv-table tbody tr:hover td { background: var(--mv-soft); }
</style>
"""
)


def _palette() -> dict[str, str]:
    try:
        theme_type = st.context.theme.type
    except Exception:  # pragma: no cover - older Streamlit fallback
        theme_type = "light"
    return _DARK if theme_type == "dark" else _LIGHT


def inject_theme() -> None:
    """Apply the author-component palette for the active light/dark appearance."""
    st.html(_CSS.substitute(**_palette()))


def sidebar_brand(name: str, version: str) -> None:
    st.sidebar.markdown(
        f"""
        <div class="mv-brand">
            <div class="mv-brand-mark">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none"
                     stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                     stroke-linejoin="round" aria-hidden="true">
                    <path d="M12 3l7 3v5.2c0 4.3-2.9 7.9-7 9.8-4.1-1.9-7-5.5-7-9.8V6l7-3z"/>
                    <path d="M9.2 11.9h5.6M12 9.1v5.6"/>
                </svg>
            </div>
            <div>
                <div class="mv-brand-name">{html.escape(name)}</div>
                <div class="mv-brand-sub">Clinical screening aid</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.caption(f"Version {version}")


def hero(title: str, subtitle: str, eyebrow: str = "MedVerify AI") -> None:
    st.markdown(
        f"""
        <div class="mv-hero">
            <div class="mv-hero-icon">
                <svg viewBox="0 0 24 24" width="28" height="28" fill="none"
                     stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
                     stroke-linejoin="round" aria-hidden="true">
                    <path d="M12 3l7 3v5.2c0 4.3-2.9 7.9-7 9.8-4.1-1.9-7-5.5-7-9.8V6l7-3z"/>
                    <path d="M9.2 11.9h5.6M12 9.1v5.6"/>
                </svg>
            </div>
            <div class="mv-hero-copy">
                <div class="mv-eyebrow">{html.escape(eyebrow)}</div>
                <h1>{html.escape(title)}</h1>
                <p>{html.escape(subtitle)}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge(text: str, kind: str = "neutral") -> str:
    safe_kind = kind if kind in {"match", "mismatch", "review", "info", "neutral"} else "neutral"
    return f'<span class="mv-badge mv-badge-{safe_kind}">{html.escape(str(text))}</span>'


def result_badge(result: str | None) -> str:
    if result == "MATCH":
        return badge("Match", "match")
    if result == "MISMATCH":
        return badge("Mismatch", "mismatch")
    if result == "NOT_APPLICABLE":
        return badge("Not applicable", "neutral")
    return badge("Not verified", "review")


def status_panel(title: str, description: str, kind: str = "neutral") -> str:
    safe_kind = kind if kind in {"ok", "warn", "danger", "info", "neutral"} else "neutral"
    return (
        f'<div class="mv-status mv-status-{safe_kind}">'
        f'<span class="mv-status-dot"></span>'
        f"<div><div class=\"mv-status-title\">{html.escape(str(title))}</div>"
        f'<div class="mv-status-desc">{html.escape(str(description))}</div></div></div>'
    )


def card(title: str, body_html: str) -> None:
    st.markdown(
        f'<div class="mv-card"><h4>{html.escape(title)}</h4>{body_html}</div>',
        unsafe_allow_html=True,
    )


def safety_notice(text: str) -> None:
    st.markdown(
        f'<div class="mv-safety">{html.escape(str(text))}</div>',
        unsafe_allow_html=True,
    )
