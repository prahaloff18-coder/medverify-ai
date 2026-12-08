"""Visual theme and small presentation helpers for the Streamlit UI."""

from __future__ import annotations

import streamlit as st


def inject_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --mv-primary: #0f766e;
            --mv-primary-dark: #115e59;
            --mv-accent: #14b8a6;
            --mv-ink: #0f172a;
            --mv-muted: #475569;
            --mv-surface: #ffffff;
            --mv-soft: #f0fdfa;
            --mv-border: #dbe7e5;
            --mv-danger: #b91c1c;
            --mv-warn: #b45309;
            --mv-ok: #15803d;
        }
        .stApp {
            background: linear-gradient(180deg, #f8fbfa 0%, #eef7f5 100%);
        }
        section[data-testid="stSidebar"] {
            background: #ffffff;
            border-right: 1px solid var(--mv-border);
        }
        .mv-hero {
            background: linear-gradient(120deg, #0f766e 0%, #0d9488 55%, #14b8a6 100%);
            color: white;
            padding: 1.6rem 1.9rem;
            border-radius: 22px;
            margin-bottom: 1.2rem;
            box-shadow: 0 18px 40px rgba(15, 118, 110, 0.22);
        }
        .mv-hero h1 { color: white; margin: 0 0 .25rem 0; font-size: 2.05rem; }
        .mv-hero p { color: #e6fffb; margin: 0; font-size: 1rem; }
        .mv-card {
            background: var(--mv-surface);
            border: 1px solid var(--mv-border);
            border-radius: 18px;
            padding: 1.1rem 1.2rem;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05);
            height: 100%;
        }
        .mv-card h4 { margin: 0 0 .4rem 0; color: var(--mv-ink); }
        .mv-muted { color: var(--mv-muted); font-size: .9rem; }
        .mv-badge {
            display: inline-block;
            padding: .2rem .55rem;
            border-radius: 999px;
            font-size: .78rem;
            font-weight: 700;
            letter-spacing: .01em;
        }
        .mv-badge-match { background: #dcfce7; color: #166534; }
        .mv-badge-mismatch { background: #fee2e2; color: #991b1b; }
        .mv-badge-review { background: #fef3c7; color: #92400e; }
        .mv-badge-info { background: #dbeafe; color: #1e40af; }
        .mv-badge-neutral { background: #e2e8f0; color: #334155; }
        .mv-step {
            background: #ffffff;
            border-left: 4px solid var(--mv-accent);
            padding: .7rem .9rem;
            border-radius: 10px;
            margin-bottom: .5rem;
        }
        .mv-safety {
            background: #fff7ed;
            border: 1px solid #fed7aa;
            color: #7c2d12;
            padding: .85rem 1rem;
            border-radius: 14px;
            font-size: .92rem;
        }
        .mv-source {
            background: #f8fafc;
            border: 1px dashed #cbd5e1;
            padding: .55rem .7rem;
            border-radius: 10px;
            font-size: .82rem;
            word-break: break-word;
        }
        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid var(--mv-border);
            border-radius: 16px;
            padding: .65rem .9rem;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        }
        .stButton > button[kind="primary"] {
            background: var(--mv-primary);
            border-color: var(--mv-primary);
        }
        .stButton > button[kind="primary"]:hover {
            background: var(--mv-primary-dark);
            border-color: var(--mv-primary-dark);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="mv-hero">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge(text: str, kind: str = "neutral") -> str:
    return f'<span class="mv-badge mv-badge-{kind}">{text}</span>'


def result_badge(result: str | None) -> str:
    if result == "MATCH":
        return badge("MATCH", "match")
    if result == "MISMATCH":
        return badge("MISMATCH", "mismatch")
    if result == "NOT_APPLICABLE":
        return badge("NOT APPLICABLE", "neutral")
    return badge("NOT VERIFIED", "review")


def card(title: str, body_html: str) -> None:
    st.markdown(
        f'<div class="mv-card"><h4>{title}</h4>{body_html}</div>',
        unsafe_allow_html=True,
    )


def safety_notice(text: str) -> None:
    st.markdown(f'<div class="mv-safety">{text}</div>', unsafe_allow_html=True)
