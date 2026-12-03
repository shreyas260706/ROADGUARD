"""Shared Streamlit UI theme, styling, and header components for ROADGUARD AI."""

from __future__ import annotations

from pathlib import Path
import streamlit as st

from utils.helpers import load_config, resolve_project_path


def apply_page_theme(page_title: str, page_icon: str = "🛣️") -> None:
    """Configure Streamlit page settings and inject clean infrastructure-monitoring CSS."""
    st.set_page_config(
        page_title=f"{page_title} | ROADGUARD AI",
        page_icon=page_icon,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.2rem;
            max-width: 1320px;
        }
        .rg-hero {
            background: #0F172A;
            color: #F8FAFC;
            border: 1px solid #1E293B;
            border-left: 5px solid #2563EB;
            border-radius: 10px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.2rem;
        }
        .rg-hero h1 {
            margin: 0;
            font-size: 1.75rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #F8FAFC;
        }
        .rg-hero p {
            margin: 0.35rem 0 0 0;
            font-size: 0.96rem;
            color: #CBD5E1;
        }
        .rg-card {
            background: rgba(148, 163, 184, 0.08);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 10px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.9rem;
        }
        .rg-badge-good {
            display: inline-block;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-weight: 600;
            font-size: 0.85rem;
            background: rgba(22, 163, 74, 0.16);
            color: #16A34A;
            border: 1px solid rgba(22, 163, 74, 0.4);
        }
        .rg-badge-moderate {
            display: inline-block;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-weight: 600;
            font-size: 0.85rem;
            background: rgba(217, 119, 6, 0.16);
            color: #D97706;
            border: 1px solid rgba(217, 119, 6, 0.4);
        }
        .rg-badge-poor {
            display: inline-block;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-weight: 600;
            font-size: 0.85rem;
            background: rgba(220, 38, 38, 0.16);
            color: #DC2626;
            border: 1px solid rgba(220, 38, 38, 0.4);
        }
        .rg-disclaimer {
            font-size: 0.84rem;
            color: #64748B;
            border-top: 1px solid rgba(148, 163, 184, 0.22);
            padding-top: 0.75rem;
            margin-top: 1.5rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str) -> None:
    """Render a consistent top banner."""
    st.markdown(
        f"""
        <div class="rg-hero">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_status() -> None:
    """Render consistent sidebar system status and academic disclaimer."""
    cfg = load_config()
    logo_path = resolve_project_path("assets/logo.png")
    with st.sidebar:
        if logo_path.exists():
            st.image(str(logo_path), width=64)
        st.markdown("### ROADGUARD AI")
        st.caption(cfg.get("app", {}).get("subtitle", "Infrastructure Monitoring"))
        st.divider()
        st.markdown("**Target Classes (RDD2022)**")
        for _, info in cfg.get("model", {}).get("classes", {}).items():
            st.markdown(f"- `{info['code']}` {info['name']} (w={int(info['weight'])})")
        st.divider()
        st.caption(cfg.get("app", {}).get("disclaimer", ""))


def condition_badge_html(label: str) -> str:
    """Return HTML pill badge for Good / Moderate / Poor condition labels."""
    cls = {
        "Good": "rg-badge-good",
        "Moderate": "rg-badge-moderate",
        "Poor": "rg-badge-poor",
    }.get(label, "rg-badge-moderate")
    return f'<span class="{cls}">{label}</span>'
