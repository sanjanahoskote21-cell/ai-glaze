"""

ui_dashboard.py - AI-GLAZE Interactive Frontend Dashboard with Full Authentication

Lead: Teammate A (Member 2: Frontend & Interactive UI Lead)

Project: AI-GLAZE - Intelligent Home Planning & Interior Platform

"Plan it. Design it. Source it. Budget it!"

Features:

  - OG Authentication Portal: Login, Registration, and Role-Based Access (Homeowner vs. Architect)

  - 1-Click Demo Logins for immediate examiner/guide demonstration

  - Header & Brand styling with User Profile Bar

  - Sidebar Controls (Style Selector, Indian Rupee Budget Slider, Dynamic Tier Badge)

  - Room Photo Upload & Demo Preset

  - Showstopper #3: AI Vision Mode (Thermal Depth Heatmap, Canny Edges, HUD Metrics Card)

  - Showstopper #1: Interior Redesign & Magic Wand Localized Inpainting (Material Swap)

  - Showstopper #4: YOLOv8 Furniture Detection & Interactive Spatial Pins

  - Master Vision Pipeline Runner

  - Saved Projects Portfolio (Persistent SQLite storage)

"""

import os

import io

import time

from PIL import Image

import pandas as pd

import streamlit as st

# Directory Anchor for absolute asset resolution regardless of launch cwd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def resolve_path(rel_path):

    if not rel_path:

        return None

    if os.path.isabs(rel_path):

        return rel_path

    abs_p = os.path.join(BASE_DIR, rel_path)

    return abs_p if os.path.exists(abs_p) else os.path.join(BASE_DIR, rel_path)

# Safe import of vision_engine written by Tech Lead (Member 1)

try:

    import vision_engine

    import importlib

    importlib.reload(vision_engine)

    VISION_ENGINE_AVAILABLE = True

    VISION_ERROR_MSG = ""

except Exception as err:

    VISION_ENGINE_AVAILABLE = False

    VISION_ERROR_MSG = str(err)

# Safe import of auth_manager

try:

    import auth_manager

    AUTH_AVAILABLE = True

except Exception as err:

    AUTH_AVAILABLE = False

# Safe import of Pillars 4 & 6 (cost_engine & reasoning_engine)

try:

    import cost_engine

    import reasoning_engine

    import importlib as _importlib

    _importlib.reload(cost_engine)

    _importlib.reload(reasoning_engine)

    COST_ENGINE_AVAILABLE = True

    COST_ERROR_MSG = ""

except Exception as err:

    COST_ENGINE_AVAILABLE = False

    COST_ERROR_MSG = str(err)

# Safe import of Pillar 1 (layout_generator - Space Planning & Vastu CAD Engine)
try:
    import layout_generator
    import importlib as _layout_importlib
    _layout_importlib.reload(layout_generator)
    LAYOUT_AVAILABLE = True
    LAYOUT_ERROR_MSG = ""
except Exception as err:
    LAYOUT_AVAILABLE = False
    LAYOUT_ERROR_MSG = str(err)

# Safe import of Pillar 3 (catalog_manager - Indian Product Retrieval & SigLIP Engine)
try:
    from catalog_manager import CatalogManager
    CATALOG_AVAILABLE = True
    CATALOG_ERROR_MSG = ""
except Exception as err:
    CatalogManager = None
    CATALOG_AVAILABLE = False
    CATALOG_ERROR_MSG = str(err)


@st.cache_resource(show_spinner=False)
def _load_catalog_manager():
    """Loads CatalogManager (SQLite vector store / NPZ fallback) once per session."""
    if not CATALOG_AVAILABLE or CatalogManager is None:
        return None
    try:
        return CatalogManager()
    except Exception:
        return None


def _load_catalog_csv_fallback():
    """Reads catalog_manager/data/catalog.csv safely even if supplier contains commas."""
    csv_path = os.path.join(BASE_DIR, "catalog_manager", "data", "catalog.csv")
    if not os.path.exists(csv_path):
        return []
    items = []
    with open(csv_path, "r", encoding="utf-8") as f:
        lines = [ln.strip() for ln in f.readlines() if ln.strip()]
    for ln in lines[1:]:
        parts = ln.split(",")
        if len(parts) < 9:
            continue
        try:
            price_val = float(parts[4])
        except ValueError:
            price_val = 0.0
        items.append({
            "id": parts[0].strip(),
            "name": parts[1].strip(),
            "category": parts[2].strip().lower(),
            "tier": parts[3].strip().lower(),
            "price": price_val,
            "unit": parts[5].strip(),
            "url": parts[6].strip(),
            "supplier": ",".join(parts[7:-1]).strip(),
            "image_path": parts[-1].strip(),
        })
    return items


def get_catalog_records():
    """Returns `(catalog_mgr_or_None, product_list)` safely."""
    mgr = _load_catalog_manager()
    if mgr is not None and getattr(mgr, "metadata", None):
        return mgr, mgr.metadata
    return None, _load_catalog_csv_fallback()


def resolve_catalog_image(rel_path: str):
    """Resolves relative image paths inside `catalog_manager/`."""
    if not rel_path:
        return None
    for candidate in (
        os.path.join(BASE_DIR, "catalog_manager", rel_path),
        os.path.join(BASE_DIR, rel_path),
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def map_yolo_label_to_category(label: str):
    """Maps YOLOv8 / interior object labels to Indian catalog categories."""
    lbl = str(label).strip().lower()
    if any(k in lbl for k in ("couch", "sofa", "settee")):
        return "sofa"
    if "bed" in lbl:
        return "bed"
    if any(k in lbl for k in ("table", "desk", "nightstand")):
        return "table"
    if any(k in lbl for k in ("lamp", "light", "chandelier", "pendant")):
        return "lighting"
    if "chair" in lbl:
        return "sofa"
    if any(k in lbl for k in ("floor", "tile", "marble", "wood")):
        return "flooring"
    if any(k in lbl for k in ("wall", "paint")):
        return "paint"
    return None


def match_catalog_for_label(label: str, tier_key: str, records: list, top_k: int = 3):
    """Finds best matching catalog products for a detected object label and budget tier."""
    cat = map_yolo_label_to_category(label)
    pool = [p for p in records if not cat or str(p.get("category", "")).lower() == cat]
    if not pool:
        pool = list(records)
    tier_rank = {"budget": 0, "mid": 1, "luxury": 2}
    target_rank = tier_rank.get(tier_key, 1)
    sorted_pool = sorted(
        pool,
        key=lambda p: (
            abs(tier_rank.get(str(p.get("tier", "mid")).lower(), 1) - target_rank),
            float(p.get("price", 0.0)),
        ),
    )
    return sorted_pool[:top_k]


def match_material_catalog_item(material_name: str, records: list):
    """Finds the Indian catalog SKU matching a Magic Wand surface material."""
    mat = str(material_name).lower()
    for p in records:
        pname = str(p.get("name", "")).lower()
        if "carrara" in mat and "carrara" in pname:
            return p
        if "kajaria" in mat and "kajaria" in pname:
            return p
        if "tesa" in mat and "tesa" in pname:
            return p
        if "royale" in mat and "royale" in pname:
            return p
    return None


def render_catalog_card(prod: dict, mgr=None, show_alternatives: bool = True, key_prefix: str = "cat"):
    """Renders a high-contrast Indian market product card with photo, price, supplier & alternatives."""
    img_path = resolve_catalog_image(prod.get("image_path", ""))
    tier_txt = str(prod.get("tier", "mid")).upper()
    price_val = float(prod.get("price", 0.0))
    unit_txt = prod.get("unit", "piece")
    supplier_txt = prod.get("supplier", "Verified Indian Supplier")
    prod_url = prod.get("url", "")

    with st.container(border=True):
        if img_path:
            st.image(img_path, use_container_width=True)
        st.markdown(f"""
<div style="margin-top: 4px; margin-bottom: 6px;">
<span style="font-size: 0.72rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: #FDF2F5; color: #9D3B59; border: 1px solid rgba(222, 110, 141, 0.3);">{tier_txt}</span>
<span style="font-size: 0.72rem; font-weight: 600; color: #475569; margin-left: 6px; text-transform: uppercase;">{prod.get('category', '')}</span>
</div>
<div style="font-weight: 700; font-size: 0.96rem; color: #132248; line-height: 1.3; margin-bottom: 4px;">{prod.get('name', 'Product')}</div>
<div style="font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 1.02rem; color: #C65575; margin-bottom: 4px;">₹{price_val:,.0f} <span style="font-size: 0.78rem; color: #475569; font-weight: 500;">/ {unit_txt}</span></div>
<div style="font-size: 0.78rem; color: #475569; margin-bottom: 10px;">🏪 {supplier_txt}</div>
""", unsafe_allow_html=True)

        if prod_url:
            st.link_button("🛒 Visit Supplier", prod_url, use_container_width=True)

        if show_alternatives and mgr is not None:
            try:
                alts = mgr.get_alternatives(item_id=str(prod.get("id")), cheaper_than=True, top_k=2)
            except Exception:
                alts = []
            if alts:
                if st.checkbox(f"💸 {len(alts)} Cheaper Alternative(s)", value=False, key=f"{key_prefix}_alt_{prod.get('id')}"):
                    for alt in alts:
                        alt_price = float(alt.get("price", 0.0))
                        savings = float(alt.get("price_savings", max(0.0, price_val - alt_price)))
                        pct = float(alt.get("savings_percent", 0.0))
                        st.markdown(f"**{alt.get('name')}** — `₹{alt_price:,.0f}` *(Save ₹{savings:,.0f} / {pct:.0f}%)*")
                        st.caption(f"🏪 {alt.get('supplier', '')}")
                        if alt.get("url"):
                            st.link_button("View Option", alt["url"], use_container_width=True)

# =====================================================================

# 1. STREAMLIT PAGE CONFIGURATION & CUSTOM STYLING

# =====================================================================

st.set_page_config(

    page_title="AI-GLAZE | Intelligent Home Planning & Interior Architecture",

    page_icon="🏡",

    layout="wide",

    initial_sidebar_state="expanded"

)

# Custom CSS for Editorial Luxury Architectural Studio (Havenly / Aura Studios / DreamHome Aesthetic)
st.markdown("""

<style>
    @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,500;0,600;0,700;1,400;1,600&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&family=Cormorant+Garamond:ital,wght@0,400;0,600;1,400;1,600&family=JetBrains+Mono:wght@400;500;600&display=swap');

    /* Global Pure White Architectural Canvas */
    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background-color: #FFFFFF !important;
        color: #132248 !important;
    }

    /* Editorial Serif Headings */
    h1, h2, h3, .hero-headline, .brand-title, .main-header-title, .collection-title {
        font-family: 'Playfair Display', Georgia, serif !important;
        color: #132248 !important;
        letter-spacing: -0.02em;
    }

    /* Subheadings and Eyebrows */
    .eyebrow-tag {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 2px;
        color: #132248;
        margin-bottom: 8px;
        display: inline-block;
    }

    /* Studio Header Navigation Bar */
    .studio-header {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 20px;
        padding: 20px 32px;
        margin-bottom: 24px;
        box-shadow: 0 8px 24px -10px rgba(28, 25, 23, 0.05);
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 16px;
    }

    .studio-brand-group {
        display: flex;
        align-items: center;
        gap: 16px;
    }

    .brand-icon-box {
        width: 52px;
        height: 52px;
        border-radius: 16px;
        background: linear-gradient(135deg, #1C1917 0%, #292524 100%);
        color: #FBF9F5;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.6rem;
        box-shadow: 0 6px 18px rgba(28, 25, 23, 0.15);
        border: 1px solid rgba(28, 25, 23, 0.1);
    }

    .brand-title {
        font-size: 2.1rem;
        font-weight: 700;
        color: #1C1917 !important;
        margin: 0;
        line-height: 1.1;
    }

    .brand-badge {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.70rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        padding: 4px 12px;
        border-radius: 20px;
        background: #FDF2F5;
        color: #9D3B59;
        border: 1px solid rgba(222, 110, 141, 0.3);
        margin-left: 10px;
        vertical-align: middle;
        white-space: nowrap !important;
        display: inline-block;
    }

    .brand-tagline {
        font-size: 0.92rem;
        color: #78716C;
        margin-top: 4px;
        font-weight: 400;
    }

    .studio-meta-badges {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
    }

    .meta-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #F5F2EB;
        border: 1px solid rgba(28, 25, 23, 0.08);
        padding: 6px 14px;
        border-radius: 30px;
        font-size: 0.8rem;
        font-weight: 600;
        color: #44403C;
        transition: all 0.2s ease;
    }
    .meta-pill:hover {
        background: #EFECE6;
        border-color: rgba(28, 25, 23, 0.15);
    }

    .pulse-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: #15803D;
        box-shadow: 0 0 8px rgba(21, 128, 61, 0.5);
        animation: pulseAnimation 2s infinite;
    }

    @keyframes pulseAnimation {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.4; transform: scale(0.85); }
    }

    /* Editorial Hero Section (Havenly / Aura Studios) */
    .editorial-hero {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 28px;
        padding: 40px 48px;
        margin-bottom: 28px;
        box-shadow: 0 16px 40px -15px rgba(28, 25, 23, 0.06);
    }

    .hero-headline {
        font-size: 2.85rem;
        font-weight: 700;
        line-height: 1.18;
        color: #1C1917;
        margin-top: 6px;
        margin-bottom: 14px;
    }
    .hero-headline i {
        font-family: 'Playfair Display', Georgia, serif;
        font-style: italic;
        color: #B45309;
    }

    .hero-subtitle {
        font-size: 1.05rem;
        line-height: 1.6;
        color: #57534E;
        max-width: 650px;
        margin-bottom: 24px;
    }

    /* Floating Architectural Filter Dock */
    .hero-filter-dock {
        background: #FAF8F5;
        border: 1px solid rgba(28, 25, 23, 0.1);
        border-radius: 20px;
        padding: 14px 22px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 16px;
        box-shadow: 0 6px 20px -8px rgba(28, 25, 23, 0.06);
        margin-top: 20px;
    }

    .filter-item {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }
    .filter-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 1px;
        color: #78716C;
        font-weight: 600;
    }
    .filter-value {
        font-size: 0.90rem;
        font-weight: 700;
        color: #1C1917;
    }

    /* Arched Image Container (from Aura Studios & Havenly) */
    .arched-image-card {
        border-radius: 120px 120px 24px 24px;
        overflow: hidden;
        border: 1px solid rgba(28, 25, 23, 0.08);
        box-shadow: 0 20px 40px -15px rgba(28, 25, 23, 0.12);
        height: 100%;
        min-height: 340px;
        background-size: cover;
        background-position: center;
    }

    /* Trust & Provenance Strip (from DreamHome) */
    .trust-strip {
        background: #F5F2EB;
        border: 1px solid rgba(28, 25, 23, 0.06);
        border-radius: 16px;
        padding: 14px 24px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-around;
        gap: 12px;
        margin-top: 20px;
    }
    .trust-strip-item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-size: 0.85rem;
        font-weight: 600;
        color: #44403C;
    }

    /* Aura Studios Curated Collection Cards */
    .collection-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 16px;
        margin: 20px 0 28px 0;
    }
    .collection-card {
        border-radius: 20px;
        padding: 24px 20px;
        color: #FFFFFF;
        box-shadow: 0 10px 24px -8px rgba(0, 0, 0, 0.12);
        transition: transform 0.25s ease, box-shadow 0.25s ease;
        position: relative;
        overflow: hidden;
    }
    .collection-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 16px 32px -10px rgba(0, 0, 0, 0.2);
    }
    .collection-card-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.15rem;
        font-weight: 700;
        margin-bottom: 4px;
    }
    .collection-card-rate {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.85rem;
        opacity: 0.9;
        font-weight: 600;
    }
    .collection-card-desc {
        font-size: 0.78rem;
        opacity: 0.8;
        margin-top: 8px;
        line-height: 1.4;
    }

    /* Auth Portal Main Header Card */
    .main-header-card {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 24px;
        box-shadow: 0 20px 48px -15px rgba(28, 25, 23, 0.08);
        margin-bottom: 28px;
    }
    .main-header-title {
        font-size: 3rem;
        font-weight: 700;
        color: #1C1917 !important;
        margin-bottom: 6px;
    }
    .main-header-subtitle {
        font-size: 1.05rem;
        color: #78716C;
        max-width: 680px;
        margin: 0 auto 16px auto;
        line-height: 1.5;
    }

    .tag-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #F5F2EB;
        border: 1px solid rgba(28, 25, 23, 0.08);
        color: #44403C;
        padding: 6px 14px;
        border-radius: 9999px;
        font-size: 0.82rem;
        font-weight: 600;
        margin: 4px;
        transition: all 0.2s ease;
    }
    .tag-pill:hover {
        background: #EFECE6;
        color: #1C1917;
        transform: translateY(-1px);
    }

    /* Floating Logged-in User Profile Bar */
    .user-profile-bar {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 16px;
        padding: 12px 24px;
        margin-bottom: 20px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        box-shadow: 0 6px 18px -6px rgba(28, 25, 23, 0.05);
    }

    /* Studio Glass Cards (Warm Alabaster) */
    .glass-card {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 20px;
        padding: 26px;
        box-shadow: 0 10px 30px -10px rgba(28, 25, 23, 0.05);
        margin-bottom: 20px;
        transition: all 0.25s ease;
    }
    .glass-card:hover {
        border-color: rgba(222, 110, 141, 0.45);
        box-shadow: 0 14px 36px -10px rgba(19, 34, 72, 0.08);
    }

    /* Section Subheaders */
    .section-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.45rem;
        font-weight: 700;
        margin-top: 14px;
        margin-bottom: 12px;
        color: #132248;
        display: flex;
        align-items: center;
        gap: 12px;
        border-left: 4px solid #DE6E8D;
        padding-left: 14px;
        letter-spacing: -0.01em;
    }

    .step-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 30px;
        padding: 0 8px;
        height: 30px;
        border-radius: 10px;
        background: #132248;
        color: #FFFFFF;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.85rem;
        font-weight: 800;
        box-shadow: 0 4px 10px rgba(19, 34, 72, 0.2);
    }

    
    /* Primary & Secondary Buttons - Dusty Rose Pink Primary & Deep Navy / Clean White Secondary */
    div.stButton > button,
    div.stButton > button[kind="primary"],
    div.stButton > button[data-testid="baseButton-primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"] {
        background: #DE6E8D !important;
        color: #FFFFFF !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        border: 1px solid #DE6E8D !important;
        border-radius: 12px !important;
        padding: 10px 22px !important;
        box-shadow: 0 4px 14px rgba(222, 110, 141, 0.25) !important;
        transition: all 0.2s ease !important;
    }
    div.stButton > button *,
    div.stButton > button span,
    div.stButton > button p,
    [data-testid="stFormSubmitButton"] button[kind="primary"] * {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }
    div.stButton > button:hover,
    div.stButton > button[kind="primary"]:hover,
    div.stButton > button[data-testid="baseButton-primary"]:hover,
    [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
        background: #C65575 !important;
        border-color: #C65575 !important;
        color: #FFFFFF !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 20px rgba(198, 85, 117, 0.35) !important;
    }
    div.stButton > button[kind="secondary"],
    div.stButton > button[data-testid="baseButton-secondary"] {
        background: #132248 !important;
        color: #FFFFFF !important;
        border: 1px solid #132248 !important;
        box-shadow: 0 4px 12px rgba(19, 34, 72, 0.16) !important;
    }
    div.stButton > button[kind="secondary"] *,
    div.stButton > button[kind="secondary"] p,
    div.stButton > button[kind="secondary"] span,
    div.stButton > button[data-testid="baseButton-secondary"] *,
    div.stButton > button[data-testid="baseButton-secondary"] p,
    div.stButton > button[data-testid="baseButton-secondary"] span {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }
    div.stButton > button[kind="secondary"]:hover,
    div.stButton > button[data-testid="baseButton-secondary"]:hover {
        background: #1E3A6E !important;
        border-color: #1E3A6E !important;
        color: #FFFFFF !important;
        box-shadow: 0 6px 16px rgba(19, 34, 72, 0.24) !important;
    }
    section[data-testid="stSidebar"] div.stButton > button[kind="secondary"],
    section[data-testid="stSidebar"] div.stButton > button[data-testid="baseButton-secondary"] {
        background: #FFFFFF !important;
        color: #132248 !important;
        border: 1px solid #E2E8F0 !important;
        box-shadow: 0 2px 6px rgba(19, 34, 72, 0.04) !important;
    }
    section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] *,
    section[data-testid="stSidebar"] div.stButton > button[data-testid="baseButton-secondary"] * {
        color: #132248 !important;
    }
    section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover,
    section[data-testid="stSidebar"] div.stButton > button[data-testid="baseButton-secondary"]:hover {
        background: #FDF2F5 !important;
        border-color: #DE6E8D !important;
    }

    /* Streamlit Forms */
    [data-testid="stForm"] {
        background: #FFFFFF !important;
        border: 1px solid #E5E7EB !important;
        border-radius: 20px !important;
        padding: 26px !important;
        box-shadow: 0 12px 32px rgba(19, 34, 72, 0.05) !important;
    }

    /* Input Fields & Select Boxes */
    div[data-baseweb="input"] > div, div[data-baseweb="select"] > div {
        background-color: #F8FAFC !important;
        border: 1px solid #D1D5DB !important;
        border-radius: 12px !important;
        color: #132248 !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    div[data-baseweb="input"]:focus-within > div, div[data-baseweb="select"]:focus-within > div {
        border-color: #DE6E8D !important;
        box-shadow: 0 0 0 3px rgba(222, 110, 141, 0.18) !important;
    }

    /* File Uploader Dropzone */
    section[data-testid="stFileUploadDropzone"] {
        background: #F8FAFC !important;
        border: 2px dashed #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 28px !important;
        transition: all 0.25s ease !important;
    }
    section[data-testid="stFileUploadDropzone"]:hover {
        border-color: #DE6E8D !important;
        background: #FDF2F5 !important;
    }

    /* Tabs Overrides */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: #F3F4F6;
        padding: 6px 8px;
        border-radius: 9999px;
        border: 1px solid #E5E7EB;
        display: inline-flex;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 9999px;
        padding: 9px 24px;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-weight: 600;
        font-size: 0.90rem;
        color: #78716C;
        border: none !important;
        transition: all 0.2s ease;
    }
    .stTabs [aria-selected="true"] {
        background: #1C1917 !important;
        color: #FFFFFF !important;
        box-shadow: 0 4px 12px rgba(28, 25, 23, 0.15) !important;
    }

    /* Material Swatch Preview Card */
    .material-swatch-card {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.1);
        border-radius: 16px;
        padding: 18px 22px;
        margin-top: 10px;
        margin-bottom: 14px;
        display: flex;
        align-items: center;
        gap: 16px;
        box-shadow: 0 4px 16px rgba(28, 25, 23, 0.04);
        transition: all 0.25s ease;
    }
    .material-swatch-card:hover {
        border-color: #DE6E8D;
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(19, 34, 72, 0.08);
    }
    .material-icon-bubble {
        width: 50px;
        height: 50px;
        border-radius: 14px;
        background: #FDF2F5;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.7rem;
        flex-shrink: 0;
        border: 1px solid rgba(222, 110, 141, 0.22);
    }
    .material-details-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-weight: 700;
        font-size: 1.05rem;
        color: #132248;
    }
    .material-details-price {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.92rem;
        color: #C65575;
    }
    .material-details-desc {
        font-size: 0.82rem;
        color: #78716C;
        margin-top: 3px;
        line-height: 1.4;
    }

    /* HUD Metrics Card */
    .hud-card {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.1);
        border-radius: 18px;
        padding: 24px;
        color: #1C1917;
        box-shadow: 0 10px 28px rgba(28, 25, 23, 0.05);
        margin-top: 14px;
        margin-bottom: 18px;
    }
    .hud-header {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.12rem;
        font-weight: 700;
        color: #1C1917;
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 16px;
    }
    .hud-stat-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
        gap: 12px;
    }
    .hud-stat-box {
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 16px 12px;
        text-align: center;
        transition: all 0.2s ease;
    }
    .hud-stat-box:hover {
        background: #FDF2F5;
        border-color: #DE6E8D;
    }
    .hud-stat-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.45rem;
        font-weight: 700;
        color: #1C1917;
    }
    .hud-stat-lbl {
        font-size: 0.72rem;
        color: #78716C;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-top: 4px;
        font-weight: 600;
    }

    /* Tier Badges */
    .tier-badge-budget {
        background: #ECFDF5;
        border: 1px solid #10B981;
        color: #065F46;
        padding: 6px 16px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.90rem;
        display: inline-block;
    }
    .tier-badge-mid {
        background: #EFF6FF;
        border: 1px solid #3B82F6;
        color: #1E40AF;
        padding: 6px 16px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.90rem;
        display: inline-block;
    }
    .tier-badge-luxury {
        background: #FEF3C7;
        border: 1px solid #F59E0B;
        color: #92400E;
        padding: 6px 16px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.90rem;
        display: inline-block;
    }

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC !important;
        border-right: 1px solid #E5E7EB !important;
    }

    /* Universal High-Contrast Legibility Overrides */
    p, span, label, div, [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] span {
        color: #132248 !important;
    }

    /* Form labels & widget titles */
    [data-testid="stWidgetLabel"] label, 
    [data-testid="stWidgetLabel"] p, 
    [data-testid="stWidgetLabel"] span {
        color: #132248 !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
    }

    /* Captions & descriptions */
    .stCaption, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .stCaption p {
        color: #475569 !important;
        font-weight: 500 !important;
        font-size: 0.84rem !important;
    }

    /* Sidebar High Contrast */
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC !important;
        border-right: 1px solid #E5E7EB !important;
    }
    section[data-testid="stSidebar"] h1, 
    section[data-testid="stSidebar"] h2, 
    section[data-testid="stSidebar"] h3, 
    section[data-testid="stSidebar"] h4, 
    section[data-testid="stSidebar"] p, 
    section[data-testid="stSidebar"] span, 
    section[data-testid="stSidebar"] label, 
    section[data-testid="stSidebar"] div {
        color: #132248 !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"] *,
    section[data-testid="stSidebar"] button[data-testid="baseButton-primary"] * {
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] .stCaption, 
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #475569 !important;
        font-weight: 500 !important;
    }

    /* Tabs Styling: High Contrast Pill Bar */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px !important;
        background: #F1F5F9 !important;
        padding: 6px 10px !important;
        border-radius: 9999px !important;
        border: 1px solid #E2E8F0 !important;
        display: inline-flex !important;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 9999px !important;
        padding: 10px 22px !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        color: #475569 !important;
        background-color: transparent !important;
        border: none !important;
    }
    .stTabs [data-baseweb="tab"] p, 
    .stTabs [data-baseweb="tab"] span, 
    .stTabs [data-baseweb="tab"] div {
        color: #475569 !important;
        font-weight: 600 !important;
    }
    .stTabs [aria-selected="true"] {
        background: #132248 !important;
        border-radius: 9999px !important;
        box-shadow: 0 4px 14px rgba(19, 34, 72, 0.22) !important;
    }
    .stTabs [aria-selected="true"] p, 
    .stTabs [aria-selected="true"] span, 
    .stTabs [aria-selected="true"] div {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    /* Slider Thumb & Track */
    div[data-baseweb="slider"] div[role="slider"] {
        background-color: #DE6E8D !important;
        box-shadow: 0 0 10px rgba(222, 110, 141, 0.45) !important;
        border: 2px solid #FFFFFF !important;
    }
    div[data-baseweb="slider"] [data-testid="stSliderTickBar"] {
        background-color: #CBD5E1 !important;
    }
    div[data-baseweb="slider"] div[data-testid="stThumbValue"] {
        color: #C65575 !important;
        font-weight: 700 !important;
        font-family: 'JetBrains Mono', monospace !important;
    }

    /* Selectbox & Dropdown menus */
    div[data-baseweb="select"] span {
        color: #1C1917 !important;
        font-weight: 600 !important;
    }

    /* Restore light text on all dark buttons, badges, pills & dark cards */
    button[kind="primary"],
    button[kind="primary"] p,
    button[kind="primary"] span,
    button[kind="primary"] div,
    button[data-testid="baseButton-primary"],
    button[data-testid="baseButton-primary"] p,
    button[data-testid="baseButton-primary"] span,
    button[data-testid="baseButton-primary"] div,
    [data-testid="stFormSubmitButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"] p,
    [data-testid="stFormSubmitButton"] button[kind="primary"] span,
    [data-testid="stFormSubmitButton"] button[kind="primary"] div,
    .collection-card,
    .collection-card div,
    .collection-card span,
    .liv-pill-card,
    .liv-pill-card span,
    .liv-pill-card div,
    .liv-nav-btn,
    .liv-node-circle,
    .step-badge,
    .brand-icon-box,
    .liv-hero-art-overlay,
    .liv-hero-art-overlay span,
    .liv-footer-wrap,
    .liv-footer-wrap div,
    .liv-footer-wrap span,
    .liv-footer-wrap strong {
        color: #FAF8F5 !important;
    }
    .liv-footer-brand-sub {
        color: #A8A29E !important;
    }
    .liv-footer-credits {
        color: #D6D3D1 !important;
    }
    .liv-footer-bottom-bar,
    .liv-footer-bottom-bar span {
        color: #A8A29E !important;
    }

    /* ================================================================= */
    /* LIVSPACE-GRADE START PAGE DESIGN SYSTEM                          */
    /* ================================================================= */
    .liv-navbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 16px 28px;
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 18px;
        margin-bottom: 24px;
        box-shadow: 0 4px 16px rgba(28, 25, 23, 0.04);
    }
    .liv-brand {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.85rem;
        font-weight: 800;
        letter-spacing: 2.5px;
        color: #1C1917 !important;
        text-transform: uppercase;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .liv-brand-badge {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.70rem;
        font-weight: 700;
        letter-spacing: 1.5px;
        padding: 4px 10px;
        background: #FDF2F5;
        color: #9D3B59;
        border-radius: 6px;
        border: 1px solid rgba(222, 110, 141, 0.3);
    }
    .liv-nav-btn {
        background: #132248;
        color: #FFFFFF !important;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.82rem;
        font-weight: 700;
        letter-spacing: 1px;
        text-transform: uppercase;
        padding: 10px 22px;
        border-radius: 9999px;
        text-decoration: none;
        display: inline-block;
        transition: all 0.2s ease;
    }
    .liv-nav-btn:hover {
        background: #DE6E8D;
        transform: translateY(-1px);
    }

    /* Hero Left Card */
    .liv-hero-left {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 24px;
        padding: 36px 36px;
        box-shadow: 0 12px 32px rgba(28, 25, 23, 0.05);
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .liv-hero-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.75rem;
        font-weight: 700;
        line-height: 1.18;
        color: #132248;
        margin-top: 10px;
        margin-bottom: 16px;
        letter-spacing: -0.02em;
    }
    .liv-hero-title i {
        font-style: italic;
        color: #DE6E8D;
        font-weight: 400;
    }
    .liv-hero-desc {
        font-size: 1.02rem;
        line-height: 1.6;
        color: #4B5563;
        margin-bottom: 22px;
    }
    .liv-hero-badges {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 20px;
    }
    .liv-badge {
        font-size: 0.80rem;
        font-weight: 600;
        color: #111827;
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        padding: 6px 14px;
        border-radius: 20px;
    }
    .liv-hero-art {
        border-radius: 18px;
        overflow: hidden;
        height: 200px;
        background-size: cover;
        background-position: center;
        position: relative;
        box-shadow: 0 8px 24px rgba(28, 25, 23, 0.1);
        display: flex;
        align-items: flex-end;
    }
    .liv-hero-art-overlay {
        background: linear-gradient(transparent, rgba(28, 25, 23, 0.85));
        padding: 14px 18px;
        width: 100%;
        color: #FAF8F5;
        font-size: 0.82rem;
        font-weight: 600;
        display: flex;
        gap: 12px;
        align-items: center;
    }

    /* Hero Right Intake Card */
    .liv-intake-header {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 24px 24px 0 0;
        padding: 26px 28px 18px 28px;
        box-shadow: 0 12px 32px rgba(28, 25, 23, 0.05);
    }
    .liv-intake-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.7rem;
        font-weight: 700;
        color: #1C1917;
        margin: 0;
    }
    .liv-intake-sub {
        font-size: 0.85rem;
        color: #78716C;
        margin-top: 4px;
        margin-bottom: 14px;
    }
    .liv-step-badge {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        border: 2px solid #DE6E8D;
        color: #DE6E8D;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .liv-trust-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        padding-top: 10px;
        border-top: 1px solid #E5E7EB;
    }
    .liv-trust-chip {
        font-size: 0.76rem;
        font-weight: 600;
        color: #374151;
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 4px 10px;
    }

    /* Room Navigation Pills Row */
    .liv-pills-row {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 14px;
        margin-top: 28px;
        margin-bottom: 10px;
    }
    .liv-pill-card {
        background: #1C1917;
        color: #FAF8F5 !important;
        border-radius: 16px;
        padding: 16px 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        text-decoration: none;
        transition: all 0.25s ease;
        box-shadow: 0 6px 18px rgba(28, 25, 23, 0.12);
        border: 1px solid rgba(28, 25, 23, 0.2);
    }
    .liv-pill-card:hover {
        background: #B45309;
        transform: translateY(-2px);
        box-shadow: 0 10px 24px rgba(180, 83, 9, 0.25);
    }
    .liv-pill-label {
        font-weight: 700;
        font-size: 0.92rem;
        letter-spacing: 0.2px;
    }
    .liv-pill-arrow {
        font-size: 1.1rem;
        font-weight: 700;
        color: #FAF8F5;
    }
    .liv-pills-note {
        font-size: 0.78rem;
        color: #78716C;
        margin-bottom: 36px;
        margin-top: 6px;
    }

    /* Offerings Section */
    .liv-section-header-box {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        margin-bottom: 20px;
    }
    .liv-main-section-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.1rem;
        font-weight: 700;
        color: #1C1917;
        margin: 0;
    }
    .liv-offerings-container {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 20px;
        margin-bottom: 44px;
    }
    .liv-offering-box {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 20px;
        padding: 28px 26px;
        box-shadow: 0 8px 24px rgba(28, 25, 23, 0.04);
        transition: all 0.25s ease;
    }
    .liv-offering-box:hover {
        border-color: rgba(180, 83, 9, 0.3);
        box-shadow: 0 12px 32px rgba(28, 25, 23, 0.08);
    }
    .liv-offering-heading {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.35rem;
        font-weight: 700;
        color: #1C1917;
        margin-bottom: 18px;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .liv-bullet-list {
        list-style: none;
        padding: 0;
        margin: 0;
    }
    .liv-bullet-list li {
        font-size: 0.88rem;
        line-height: 1.6;
        color: #44403C;
        margin-bottom: 12px;
        padding-left: 20px;
        position: relative;
    }
    .liv-bullet-list li::before {
        content: "•";
        color: #B45309;
        font-size: 1.3rem;
        position: absolute;
        left: 0;
        top: -2px;
    }

    /* 5-Step Journey Section */
    .liv-journey-box {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 24px;
        padding: 38px 32px;
        margin-bottom: 40px;
        box-shadow: 0 10px 30px rgba(28, 25, 23, 0.04);
        text-align: center;
    }
    .liv-journey-head {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.1rem;
        font-weight: 700;
        color: #1C1917;
        margin-bottom: 32px;
    }
    .liv-journey-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: center;
        gap: 18px;
        margin-bottom: 28px;
    }
    .liv-journey-node {
        display: flex;
        flex-direction: column;
        align-items: center;
        width: 140px;
    }
    .liv-node-circle {
        width: 58px;
        height: 58px;
        border-radius: 50%;
        background: #B45309;
        color: #FAF8F5;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.4rem;
        box-shadow: 0 6px 18px rgba(180, 83, 9, 0.25);
        margin-bottom: 12px;
    }
    .liv-node-title {
        font-size: 0.88rem;
        font-weight: 700;
        color: #1C1917;
        margin-bottom: 2px;
    }
    .liv-node-sub {
        font-size: 0.74rem;
        color: #78716C;
    }
    .liv-node-arrow {
        color: #D6D3D1;
        font-size: 1.2rem;
        font-weight: 700;
    }

    /* Download Guide Split Banner */
    .liv-download-banner {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.08);
        border-radius: 24px;
        overflow: hidden;
        margin-bottom: 44px;
        box-shadow: 0 14px 36px rgba(28, 25, 23, 0.06);
    }
    .liv-guide-image-col {
        height: 100%;
        min-height: 260px;
        background-size: cover;
        background-position: center;
        border-radius: 20px;
    }
    .liv-guide-content-col {
        padding: 36px 36px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .liv-guide-h2 {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.1rem;
        font-weight: 700;
        color: #1C1917;
        margin-top: 6px;
        margin-bottom: 12px;
        line-height: 1.2;
    }
    .liv-guide-p {
        font-size: 0.95rem;
        color: #57534E;
        line-height: 1.6;
        margin-bottom: 20px;
    }

    /* Studio Footer */
    .liv-footer-wrap {
        background: #132248;
        border-radius: 24px;
        padding: 44px 40px 30px 40px;
        color: #FFFFFF;
        margin-top: 30px;
        margin-bottom: 20px;
    }
    .liv-footer-top {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 32px;
        padding-bottom: 30px;
        border-bottom: 1px solid rgba(250, 248, 245, 0.12);
    }
    .liv-footer-brand-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.7rem;
        font-weight: 700;
        letter-spacing: 2px;
        color: #FAF8F5;
        margin-bottom: 8px;
    }
    .liv-footer-brand-sub {
        font-size: 0.86rem;
        color: #A8A29E;
        max-width: 480px;
        line-height: 1.5;
    }
    .liv-footer-credits {
        font-size: 0.84rem;
        color: #D6D3D1;
        line-height: 1.6;
    }
    .liv-footer-bottom-bar {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        font-size: 0.78rem;
        color: #78716C;
        padding-top: 20px;
    }

    /* Feature Hub Cards (Clean Modular Navigation) */
    .feature-hub-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 20px;
        padding: 24px 24px 18px 24px;
        box-shadow: 0 6px 20px -10px rgba(19, 34, 72, 0.07);
        min-height: 210px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        margin-bottom: 10px;
        transition: all 0.2s ease;
    }
    .feature-hub-card:hover {
        border-color: #DE6E8D;
        box-shadow: 0 14px 32px -12px rgba(222, 110, 141, 0.18);
    }
    .feature-hub-icon {
        width: 48px;
        height: 48px;
        border-radius: 14px;
        background: #FDF2F5;
        border: 1px solid rgba(222, 110, 141, 0.22);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.5rem;
        margin-bottom: 14px;
    }
    .feature-hub-pill {
        font-size: 0.70rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.2px;
        padding: 3px 10px;
        border-radius: 999px;
        background: #FDF2F5;
        color: #9D3B59 !important;
        border: 1px solid rgba(222, 110, 141, 0.28);
        display: inline-block;
        margin-bottom: 10px;
    }
    .feature-hub-title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.25rem;
        font-weight: 700;
        color: #132248 !important;
        margin-bottom: 8px;
        line-height: 1.25;
    }
    .feature-hub-desc {
        font-size: 0.87rem;
        color: #475569 !important;
        line-height: 1.5;
    }

</style>
""", unsafe_allow_html=True)

# =====================================================================

# 2. AUTHENTICATION & SESSION STATE MANAGEMENT

# =====================================================================

if "logged_in" not in st.session_state:

    st.session_state.logged_in = False

if "user" not in st.session_state:

    st.session_state.user = None

if "active_feature" not in st.session_state:

    st.session_state.active_feature = "hub"

# If not authenticated, display the Livspace-Grade Luxury Architectural Studio Landing Page
if not st.session_state.logged_in:
    # -------------------------------------------------------------
    # 1. LIVSPACE-GRADE ARCHITECTURAL NAVBAR
    # -------------------------------------------------------------
    st.markdown("""
<div class="liv-navbar">
<div class="liv-brand">
<span>AI-GLAZE</span>
<span class="liv-brand-badge">STUDIO</span>
</div>
<div style="display: flex; align-items: center; gap: 16px;">
<a href="#intake-card" class="liv-nav-btn">ENTER STUDIO</a>
</div>
</div>
""", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 2. FULL EDITORIAL HERO SECTION & FLOATING INTAKE CARD
    # -------------------------------------------------------------
    hero_col_left, hero_col_right = st.columns([1.25, 1], gap="large")

    with hero_col_left:
        st.markdown("""
<div class="liv-hero-left">
<div>
<div class="eyebrow-tag" style="color: #132248; letter-spacing: 2px;">⚡ SPATIAL AI & ARCHITECTURAL INTELLIGENCE</div>
<div class="liv-hero-title">Bring home intelligent interiors <i>that fit your budget</i></div>
<div class="liv-hero-desc">
End-to-End Home Planning with Spatial AI, Monocular Geometry Locking & Certified Indian Market BoQ (INR ₹). Trusted by Licensed Architects, Faculty Reviewers & Homeowners.
</div>
<div class="liv-hero-badges">
<span class="liv-badge">⭐ 4.9 Architect Rating</span>
<span class="liv-badge">🏠 10,000+ Sq.Ft Planned</span>
<span class="liv-badge">🛡️ 10% Waste Margin Guarantee</span>
<span class="liv-badge">🏛️ VTU / MVJCE Capstone</span>
</div>
</div>
<div class="liv-hero-art" style="background-image: url('https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1200&q=80');">
<div class="liv-hero-art-overlay">
<span>📐 ControlNet Geometry Locking</span>
<span style="opacity: 0.6;">•</span>
<span>💰 Kajaria & Asian Paints BoQ</span>
<span style="opacity: 0.6;">•</span>
<span>⚡ Real-Time Synthesis</span>
</div>
</div>
</div>
""", unsafe_allow_html=True)

    with hero_col_right:
        st.markdown("""
<div id="intake-card" class="liv-intake-header">
<div style="display: flex; justify-content: space-between; align-items: flex-start;">
<div>
<h3 class="liv-intake-title">Let's get you started</h3>
<div class="liv-intake-sub">Share your details or launch instant reviewer access</div>
</div>
<div class="liv-step-badge">1/2</div>
</div>
<div class="liv-trust-chips">
<span class="liv-trust-chip">🛡️ Lifetime warranty*</span>
<span class="liv-trust-chip">🏠 100,000+ homes</span>
<span class="liv-trust-chip">⭐ 4.7 rating</span>
</div>
</div>
""", unsafe_allow_html=True)

        tab_review, tab_login, tab_reg = st.tabs(["⚡ Instant Demo", "🔐 Sign In", "📝 Register"])

        with tab_review:
            st.markdown("<p style='font-size: 0.84rem; color: #57534E; margin: 8px 0 14px 0;'><strong>One-Click Reviewer Access:</strong> Explore the complete live AI pipeline without typing credentials.</p>", unsafe_allow_html=True)
            if st.button("📐 Demo: Professional Architect Portal", type="primary", use_container_width=True):
                if AUTH_AVAILABLE:
                    _, _, user_data = auth_manager.authenticate_user("architect_demo", "demo123")
                else:
                    user_data = {"full_name": "Ar. K M Sanjana", "role": "Professional Architect", "city": "Bangalore", "id": 1}
                st.session_state.logged_in = True
                st.session_state.user = user_data
                st.session_state.active_feature = "hub"
                st.rerun()

            if st.button("🏠 Demo: Homeowner Portal", use_container_width=True):
                if AUTH_AVAILABLE:
                    _, _, user_data = auth_manager.authenticate_user("homeowner_demo", "demo123")
                else:
                    user_data = {"full_name": "K M Sanjana (Client)", "role": "Homeowner", "city": "Bangalore", "id": 2}
                st.session_state.logged_in = True
                st.session_state.user = user_data
                st.session_state.active_feature = "hub"
                st.rerun()

        with tab_login:
            with st.form("liv_login_form"):
                login_user = st.text_input("Username or Email", placeholder="e.g. sanjana or architect@aiglaze.com")
                login_pwd = st.text_input("Password", type="password", placeholder="••••••••")
                login_sub = st.form_submit_button("Sign In to Studio Workspace", type="primary", use_container_width=True)
            if login_sub:
                if AUTH_AVAILABLE:
                    success, msg, user_data = auth_manager.authenticate_user(login_user, login_pwd)
                    if success:
                        st.session_state.logged_in = True
                        st.session_state.user = user_data
                        st.session_state.active_feature = "hub"
                        st.success(f"Welcome back, {user_data['full_name']}!")
                        time.sleep(0.4)
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.session_state.logged_in = True
                    st.session_state.user = {"full_name": login_user, "role": "Professional Architect", "city": "Bangalore", "id": 1}
                    st.session_state.active_feature = "hub"
                    st.rerun()

        with tab_reg:
            with st.form("liv_register_form"):
                reg_name = st.text_input("Name*", placeholder="Enter your name (e.g. Ar. K M Sanjana)")
                reg_phone = st.text_input("Phone Number*", placeholder="+91 Enter phone number", value="+91 ")
                reg_col_1, reg_col_2 = st.columns(2)
                with reg_col_1:
                    reg_city = st.selectbox("Select City*", ["Bangalore", "Mumbai", "Delhi NCR", "Hyderabad", "Chennai", "Pune"])
                with reg_col_2:
                    reg_role = st.selectbox("Role*", ["Professional Architect", "Homeowner", "Interior Designer", "Contractor"])
                reg_user = st.text_input("Username*", placeholder="e.g. sanjana_arch")
                reg_pwd = st.text_input("Password*", type="password", placeholder="••••••••")
                st.markdown("""
<div style="font-size: 0.8rem; color: #57534E; margin: 6px 0 12px 0;">
<label style="display: flex; align-items: center; gap: 8px; cursor: pointer;">
<input type="checkbox" checked style="accent-color: #DE6E8D;"> Send me project updates on WhatsApp
</label>
</div>
""", unsafe_allow_html=True)
                reg_sub = st.form_submit_button("NEXT → LAUNCH STUDIO", type="primary", use_container_width=True)
            if reg_sub:
                if not reg_name or not reg_user or len(reg_pwd) < 4:
                    st.error("Please fill all required fields (password min 4 chars).")
                elif AUTH_AVAILABLE:
                    success, msg, user_data = auth_manager.register_user(
                        username=reg_user, email=f"{reg_user}@example.com", password=reg_pwd,
                        full_name=reg_name, role=reg_role, city=reg_city
                    )
                    if success:
                        st.session_state.logged_in = True
                        st.session_state.user = user_data
                        st.session_state.active_feature = "hub"
                        st.success("Account created! Launching studio...")
                        time.sleep(0.4)
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.session_state.logged_in = True
                    st.session_state.user = {"full_name": reg_name, "role": reg_role, "city": reg_city, "id": 1}
                    st.session_state.active_feature = "hub"
                    st.rerun()

        st.markdown("""
<div style="background: #FFFFFF; border: 1px solid rgba(28, 25, 23, 0.08); border-top: none; border-radius: 0 0 24px 24px; padding: 14px 24px 20px 24px; box-shadow: 0 12px 32px rgba(28, 25, 23, 0.05); text-align: center;">
<p style="font-size: 0.74rem; color: #78716C; margin: 0; line-height: 1.4;">
By submitting this form, you agree to the <span style="text-decoration: underline; color: #C65575; font-weight: 600;">privacy policy</span> & <span style="text-decoration: underline; color: #C65575; font-weight: 600;">terms and conditions</span>
</p>
</div>
""", unsafe_allow_html=True)

    # Compact Studio Footer on Login Page
    st.markdown("""
<div class="liv-footer-wrap">
<div class="liv-footer-top">
<div>
<div class="liv-footer-brand-title">AI-GLAZE STUDIO</div>
<div class="liv-footer-brand-sub">
Autonomous Spatial Perception, Generative Interior Architecture & Real Material Intelligence Platform.<br>
Department of AI & Machine Learning • MVJ College of Engineering, Bangalore.
</div>
</div>
<div>
<div style="font-size: 0.88rem; font-weight: 700; color: #FAF8F5; margin-bottom: 6px;">ACADEMIC SUPERVISION & TEAM</div>
<div class="liv-footer-credits">
<strong>Guide:</strong> Prof. Ankita Mishra &nbsp;|&nbsp; <strong>Team:</strong> K M Sanjana, Akshata A Kalmud, C Yuvashree, Anjana R
</div>
</div>
</div>
<div class="liv-footer-bottom-bar">
<span>© 2026 AI-GLAZE Studio. VTU Capstone Project.</span>
<span>Sign in above to open the Features Hub</span>
</div>
</div>
""", unsafe_allow_html=True)

    # Stop rendering the protected dashboard until authenticated
    st.stop()

# =====================================================================

# 3. LOGGED-IN USER SESSION & NAVIGATION BAR

# =====================================================================

user = st.session_state.user or {

    "full_name": "Ar. K M Sanjana", "role": "Professional Architect", "city": "Bangalore", "id": 1

}

# User Status Header Bar (Luxury Floating Dock)

st.markdown(f"""

<div class="user-profile-bar">
<div style="display: flex; align-items: center; gap: 14px;">
<div style="width: 40px; height: 40px; border-radius: 12px; background: #1C1917; color: #FAF8F5; display: flex; align-items: center; justify-content: center; font-size: 1.2rem; box-shadow: 0 4px 12px rgba(28, 25, 23, 0.15);">👤</div>
<div>
<div style="font-weight: 700; font-size: 1.02rem; color: #1C1917;">
{user['full_name']} &nbsp;
<span style="font-size: 0.74rem; font-weight: 600; padding: 3px 10px; border-radius: 20px; background: #FDF2F5; color: #9D3B59; border: 1px solid rgba(222, 110, 141, 0.3);">
🏷️ {user['role']}
</span>
</div>
<div style="font-size: 0.8rem; color: #57534E; margin-top: 2px;">
📍 {user.get('city', 'Bangalore')} • Department of AI & ML, MVJCE
</div>
</div>
</div>
<div style="display: flex; align-items: center; gap: 10px;">
<span class="meta-pill"><span class="pulse-dot"></span> Studio Online</span>
<span class="meta-pill">v2.4 Pro</span>
</div>
</div>
""", unsafe_allow_html=True)

# Preset demo images if present (resolved against BASE_DIR without duplicates)

DEMO_IMAGE_CANDIDATES = []

for fname in ["real_room.jpeg", "test_room.jpg"]:

    resolved_candidate = resolve_path(fname)

    if os.path.exists(resolved_candidate) and resolved_candidate not in DEMO_IMAGE_CANDIDATES:

        DEMO_IMAGE_CANDIDATES.append(resolved_candidate)

DEFAULT_IMAGE = DEMO_IMAGE_CANDIDATES[0] if DEMO_IMAGE_CANDIDATES else None

if "current_image_path" not in st.session_state or not st.session_state.current_image_path:

    st.session_state.current_image_path = DEFAULT_IMAGE

if "depth_heatmap_path" not in st.session_state:

    d_cand = resolve_path("depth_heatmap.png")

    st.session_state.depth_heatmap_path = d_cand if os.path.exists(d_cand) else None

if "structural_edges_path" not in st.session_state:

    e_cand = resolve_path("structural_edges.png")

    st.session_state.structural_edges_path = e_cand if os.path.exists(e_cand) else None

if "spatial_metrics" not in st.session_state:

    st.session_state.spatial_metrics = None

if "redesign_path" not in st.session_state:

    r_cand = resolve_path("redesign_output.png")

    st.session_state.redesign_path = r_cand if os.path.exists(r_cand) else None

if "inpaint_path" not in st.session_state:

    i_cand = resolve_path("inpaint_output.png")

    st.session_state.inpaint_path = i_cand if os.path.exists(i_cand) else None

if "detected_objects" not in st.session_state:

    st.session_state.detected_objects = None

if "detected_objects_path" not in st.session_state:

    do_cand = resolve_path("detected_objects.png")

    st.session_state.detected_objects_path = do_cand if os.path.exists(do_cand) else None

if "active_preview_mode" not in st.session_state:

    st.session_state.active_preview_mode = "✨ Style Redesign"

if "last_action_msg" not in st.session_state:

    st.session_state.last_action_msg = None

# Pillar 1 (Plot-to-Floorplan Generator) session states
if "floorplan_data" not in st.session_state:
    st.session_state.floorplan_data = None

if "floorplan_image_path" not in st.session_state:
    fp_cand = resolve_path("floorplan_output.png")
    st.session_state.floorplan_image_path = fp_cand if os.path.exists(fp_cand) else None

if "fp_plot_w" not in st.session_state:
    st.session_state.fp_plot_w = 30.0

if "fp_plot_l" not in st.session_state:
    st.session_state.fp_plot_l = 40.0

if "fp_facing" not in st.session_state:
    st.session_state.fp_facing = "North"

if "fp_typology" not in st.session_state:
    st.session_state.fp_typology = "2BHK"

if "selected_style" not in st.session_state:
    st.session_state.selected_style = "Scandinavian Minimalist"

if "budget_inr" not in st.session_state:
    st.session_state.budget_inr = 150000

if "ceiling_height" not in st.session_state:
    st.session_state.ceiling_height = 9.5

selected_style = st.session_state.selected_style
budget_inr = st.session_state.budget_inr
ceiling_height = st.session_state.ceiling_height

# =====================================================================

# 4. CLEAN APP NAVIGATION SIDEBAR & ACTIVE WORKSPACE STATUS

# =====================================================================

with st.sidebar:

    st.markdown(f"""
<div style="display: flex; align-items: center; gap: 12px; margin-bottom: 10px;">
<div style="width: 42px; height: 42px; border-radius: 12px; background: #1C1917; color: #FAF8F5; display: flex; align-items: center; justify-content: center; font-size: 1.3rem;">🏡</div>
<div>
<div style="font-family: 'Playfair Display', Georgia, serif; font-weight: 700; font-size: 1.25rem; color: #1C1917; line-height: 1.1;">AI-GLAZE</div>
<div style="font-size: 0.72rem; font-weight: 600; color: #78716C; text-transform: uppercase; letter-spacing: 1px;">Architecture Studio</div>
</div>
</div>
<div style="background: #FFFFFF; border: 1px solid rgba(28, 25, 23, 0.08); border-radius: 12px; padding: 10px 12px; margin-bottom: 12px;">
<div style="font-weight: 700; font-size: 0.90rem; color: #1C1917;">{user['full_name']}</div>
<div style="font-size: 0.76rem; color: #57534E;">🏷️ {user['role']} • 📍 {user.get('city', 'Bangalore')}</div>
</div>
""", unsafe_allow_html=True)

    st.markdown("#### 🧭 Navigation")

    nav_items = [
        ("hub", "🏠 Features Hub"),
        ("floorplan", "📐 Floorplan & Vastu CAD"),
        ("vision", "🔬 AI Vision & Spatial HUD"),
        ("redesign", "🛋️ Redesign & Material Swap"),
        ("sourcing", "🛒 Furniture & Sourcing"),
        ("boq", "📄 Contractor BoQ & Advisor"),
        ("portfolio", "📁 My Saved Portfolio"),
    ]
    curr_nav = st.session_state.get("active_feature", "hub")
    for nav_key, nav_label in nav_items:
        btn_type = "primary" if curr_nav == nav_key else "secondary"
        if st.button(nav_label, type=btn_type, use_container_width=True, key=f"nav_sb_{nav_key}"):
            st.session_state.active_feature = nav_key
            st.rerun()

    st.markdown("---")
    st.markdown("#### 📊 Active Workspace Status")

    _room_path = st.session_state.get("current_image_path")
    _room_lbl = os.path.basename(_room_path) if _room_path and os.path.exists(_room_path) else "None selected"

    _fp_obj = st.session_state.get("floorplan_data")
    if _fp_obj:
        _fp_sb = _fp_obj.get("setbacks_data", {})
        _fp_w = int(float(_fp_obj.get("plot_width", _fp_sb.get("plot_width", st.session_state.fp_plot_w))))
        _fp_l = int(float(_fp_obj.get("plot_length", _fp_sb.get("plot_length", st.session_state.fp_plot_l))))
        _fp_lbl = f"{_fp_obj.get('typology', st.session_state.fp_typology)} ({_fp_w}×{_fp_l} ft)"
    else:
        _fp_lbl = "Not generated yet"

    _saved_cnt = 0
    if AUTH_AVAILABLE:
        try:
            _saved_cnt = len(auth_manager.get_user_projects(user["id"]) or [])
        except Exception:
            _saved_cnt = 0

    st.markdown(f"""
<div style="background: #FFFFFF; border: 1px solid rgba(28, 25, 23, 0.08); border-radius: 12px; padding: 10px 12px; font-size: 0.80rem; line-height: 1.6; color: #1C1917; margin-bottom: 12px;">
<div>📷 <strong>Room:</strong> <span style="color: #57534E;">{_room_lbl}</span></div>
<div>📐 <strong>Floorplan:</strong> <span style="color: #57534E;">{_fp_lbl}</span></div>
<div>📁 <strong>Saved Projects:</strong> <span style="color: #C65575; font-weight: 700;">{_saved_cnt}</span></div>
</div>
""", unsafe_allow_html=True)

    if st.button("🚪 Sign Out", use_container_width=True, key="sb_sign_out"):

        st.session_state.logged_in = False

        st.session_state.user = None

        st.session_state.active_feature = "hub"

        st.rerun()

# =====================================================================

# 5. NAVIGATION HELPERS, FEATURES HUB & DEDICATED FEATURE PAGES

# =====================================================================


def render_feature_topbar(title: str, subtitle: str = ""):
    """Renders a clean Back-to-Features button and feature header at the top of each tool page."""
    top_col1, top_col2 = st.columns([1.15, 4.85], vertical_alignment="center")
    with top_col1:
        if st.button("← Back to Features", type="secondary", use_container_width=True, key="top_back_to_hub"):
            st.session_state.active_feature = "hub"
            st.rerun()
    with top_col2:
        st.markdown(f"""
<div style="padding-left: 8px;">
<div style="font-family: 'Playfair Display', Georgia, serif; font-size: 1.65rem; font-weight: 700; color: #132248; line-height: 1.15;">{title}</div>
<div style="font-size: 0.88rem; color: #57534E; margin-top: 2px;">{subtitle}</div>
</div>
""", unsafe_allow_html=True)
    st.markdown("---")


def render_room_intake_bar(key_ns: str):
    """Shared room photograph uploader & preset picker for Vision, Redesign, and Sourcing pages."""
    with st.expander("📷 Active Room Photo (Upload or Switch Preset)", expanded=not bool(st.session_state.current_image_path)):
        col_upload, col_preset = st.columns([2, 1])
        with col_upload:
            uploaded_file = st.file_uploader(
                "Upload Room Photograph (JPG, PNG, JPEG)",
                type=["jpg", "png", "jpeg"],
                key=f"uploader_{key_ns}",
                help="High-resolution monocular room photo taken from eye level"
            )
            if uploaded_file is not None:
                uploaded_save_path = resolve_path("uploaded_room_temp.jpg")
                img_bytes = uploaded_file.read()
                with open(uploaded_save_path, "wb") as f:
                    f.write(img_bytes)
                st.session_state.current_image_path = uploaded_save_path
        with col_preset:
            st.markdown("**Quick Preset Spaces:**")
            preset_labels = {
                "real_room.jpeg": "🛋️ Scandinavian Lounge",
                "test_room.jpg": "🏡 Modern Living Room"
            }
            for idx, resolved_p in enumerate(DEMO_IMAGE_CANDIDATES):
                base_fname = os.path.basename(resolved_p)
                btn_lbl = preset_labels.get(base_fname, f"🛋️ Preset Space ({base_fname})")
                if st.button(btn_lbl, key=f"btn_preset_{key_ns}_{idx}", use_container_width=True):
                    st.session_state.current_image_path = resolved_p
                    st.rerun()

    curr = st.session_state.current_image_path
    if not curr or not os.path.exists(curr):
        st.warning("Please upload a room photograph or select a preset demo above to continue.")
        return None
    return curr


def render_save_portfolio_box(key_ns: str, current_img: str):
    """Renders a compact Save-to-Portfolio card on design and sourcing pages."""
    st.markdown("---")
    st.markdown('<div class="section-title"><span class="step-badge">Save</span> Store Session in Client Portfolio</div>', unsafe_allow_html=True)
    save_col_name, save_col_btn = st.columns([3, 1])
    with save_col_name:
        save_p_name = st.text_input("Project Name:", value=f"Living Room Design - {selected_style}", key=f"save_name_{key_ns}")
    with save_col_btn:
        st.write("")
        st.write("")
        if st.button("💾 Save to Portfolio", type="primary", use_container_width=True, key=f"btn_save_port_{key_ns}"):
            if AUTH_AVAILABLE:
                saved_boq = st.session_state.get("active_boq") or {}
                saved_fin = saved_boq.get("financial_summary", {})
                saved_dims = saved_boq.get("dimensions", {})
                pid = auth_manager.save_user_project(
                    user_id=user["id"],
                    project_name=save_p_name,
                    style=selected_style,
                    budget=float(saved_fin.get("budget_cap", budget_inr)),
                    grand_total=float(saved_fin.get("grand_total", 119342.20)),
                    floor_sqft=float(saved_dims.get("floor_sqft", 140.3)),
                    wall_sqft=float(saved_dims.get("wall_sqft", 405.3)),
                    boq_data=saved_boq or {"status": "Within Budget"},
                    image_path=st.session_state.redesign_path or current_img
                )
                st.success(f"Project '{save_p_name}' saved to SQLite portfolio (Project ID: #{pid})!")
            else:
                st.error("Database connection unavailable.")


active_page = st.session_state.get("active_feature", "hub")

if active_page == "hub":
    st.markdown("""
<div style="margin: 6px 0 22px 0;">
<div class="eyebrow-tag" style="margin-bottom: 4px;">✨ WORKSPACE DIRECTORY</div>
<h2 style="font-family: 'Playfair Display', Georgia, serif; font-size: 2.05rem; font-weight: 700; color: #132248; margin: 0;">Select a Feature to Get Started</h2>
<p style="font-size: 0.96rem; color: #57534E; margin-top: 6px; margin-bottom: 0;">Each tool opens in its own dedicated workspace. Use <strong>← Back to Features</strong> anytime to return here.</p>
</div>
""", unsafe_allow_html=True)

    feature_cards = [
        ("floorplan", "📐", "Pillar 1 • Floorplan & Vastu", "Plot-to-Floorplan & Vastu CAD", "Generate BBMP/NBC setback-compliant, Vastu-scored 2D CAD blueprints from plot dimensions.", "Open Floorplan Planner →"),
        ("vision", "🔬", "Pillar 2 • Neural Perception", "AI Vision & Spatial HUD", "Inspect Depth Anything V2 heatmaps, Canny structural wireframes, and floor/wall area metrics.", "Open Vision HUD →"),
        ("redesign", "🛋️", "Pillar 2 • Generative Synthesis", "Room Redesign & Material Swap", "Restyle full rooms or inpaint floors and walls with Carrara Marble, Kajaria Tiles, Oak & Royale.", "Open Redesign Studio →"),
        ("sourcing", "🛒", "Pillars 2 & 3 • Catalog Search", "Furniture Detection & Sourcing", "Detect furniture with YOLOv8, run SigLIP visual search, and view Indian supplier links & savings.", "Open Product Sourcing →"),
        ("boq", "📄", "Pillars 4 & 6 • Cost & AI", "Contractor BoQ & Budget Advisor", "Compute itemized INR estimates with 18% GST, engineering rationale, and smart budget cuts.", "Open BoQ & Advisor →"),
        ("portfolio", "📁", "SQLite History", "My Saved Portfolio", "Browse your saved floorplans, interior redesign concepts, area specs, and cost estimates.", "Open Saved Portfolio →"),
    ]

    for row_idx in range(0, len(feature_cards), 3):
        cols = st.columns(3, gap="medium")
        for col_offset, (f_key, f_icon, f_pill, f_title, f_desc, f_btn) in enumerate(feature_cards[row_idx:row_idx + 3]):
            with cols[col_offset]:
                st.markdown(f"""
<div class="feature-hub-card">
<div>
<div class="feature-hub-icon">{f_icon}</div>
<span class="feature-hub-pill">{f_pill}</span>
<div class="feature-hub-title">{f_title}</div>
<div class="feature-hub-desc">{f_desc}</div>
</div>
</div>
""", unsafe_allow_html=True)
                if st.button(f_btn, type="primary", use_container_width=True, key=f"hub_open_{f_key}"):
                    st.session_state.active_feature = f_key
                    st.rerun()
        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

# =====================================================================
# PAGE 1: CLIENT-DRIVEN PLOT-TO-FLOORPLAN & VASTU CAD BLUEPRINT (PILLAR 1)
# =====================================================================
elif active_page == "floorplan":
    render_feature_topbar("📐 Plot-to-Floorplan & Vastu CAD", "Generate municipal setback-compliant, Vastu-optimized 2D architectural blueprints.")
    st.markdown('<div class="section-title"><span class="step-badge">Pillar 1</span> Client-Driven Plot-to-Floorplan Generator & Vastu CAD Engine</div>', unsafe_allow_html=True)
    st.caption("Enter empty plot dimensions, road orientation, and client room wishlist to generate a municipal-compliant, Vastu-optimized 2D architectural blueprint with real dimensions & door swings.")

    if not LAYOUT_AVAILABLE:
        st.error(f"⚠️ Floorplan engine not loaded: {LAYOUT_ERROR_MSG}")
    else:
        # Standard Indian Plot Size Presets (Quick-select chips)
        st.markdown("**⚡ Quick Indian Standard Plot Presets:**")
        preset_c1, preset_c2, preset_c3, preset_c4 = st.columns(4)
        if preset_c1.button("📐 30 × 40 ft (1,200 sq.ft)", use_container_width=True, key="preset_30x40"):
            st.session_state.fp_plot_w = 30.0
            st.session_state.fp_plot_l = 40.0
            st.rerun()
        if preset_c2.button("📐 30 × 50 ft (1,500 sq.ft)", use_container_width=True, key="preset_30x50"):
            st.session_state.fp_plot_w = 30.0
            st.session_state.fp_plot_l = 50.0
            st.rerun()
        if preset_c3.button("📐 40 × 60 ft (2,400 sq.ft)", use_container_width=True, key="preset_40x60"):
            st.session_state.fp_plot_w = 40.0
            st.session_state.fp_plot_l = 60.0
            st.rerun()
        if preset_c4.button("📐 50 × 80 ft (4,000 sq.ft)", use_container_width=True, key="preset_50x80"):
            st.session_state.fp_plot_w = 50.0
            st.session_state.fp_plot_l = 80.0
            st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)

        col_fp_input, col_fp_output = st.columns([1, 1.25], gap="large")

        with col_fp_input:
            st.markdown("#### 🏡 1. Plot Dimensions & Road Orientation")
            
            c_w, c_l = st.columns(2)
            cur_w = float(st.session_state.get("fp_plot_w", 30.0))
            cur_l = float(st.session_state.get("fp_plot_l", 40.0))
            
            plot_w_input = c_w.slider("Plot Width (feet):", min_value=20.0, max_value=100.0, value=cur_w, step=1.0, key="slider_fp_w")
            plot_l_input = c_l.slider("Plot Length (feet):", min_value=25.0, max_value=120.0, value=cur_l, step=1.0, key="slider_fp_l")
            
            facing_options = ["North", "East", "South", "West"]
            cur_facing = st.session_state.get("fp_facing", "North")
            facing_idx = facing_options.index(cur_facing) if cur_facing in facing_options else 0
            road_facing_input = st.selectbox("Road Facing (Main Access):", facing_options, index=facing_idx, help="Determines front municipal setback and main entrance positioning.", key="select_fp_facing")

            st.markdown("#### 🛋️ 2. Custom Room Wishlist")
            
            c_typo, c_beds = st.columns(2)
            typo_options = ["1BHK", "2BHK", "3BHK", "4BHK"]
            cur_typo = st.session_state.get("fp_typology", "2BHK")
            typo_idx = typo_options.index(cur_typo) if cur_typo in typo_options else 1
            typology_input = c_typo.selectbox("Typology:", typo_options, index=typo_idx, key="select_fp_typo")
            
            def_beds = {"1BHK": 1, "2BHK": 2, "3BHK": 3, "4BHK": 4}.get(typology_input, 2)
            beds_input = c_beds.slider("Number of Bedrooms:", min_value=1, max_value=4, value=def_beds, key="slider_fp_beds")

            c_baths, c_theme = st.columns(2)
            baths_input = c_baths.slider("Number of Bathrooms:", min_value=1, max_value=4, value=max(1, min(beds_input, 3)), key="slider_fp_baths")
            theme_choice = c_theme.selectbox("CAD Visual Theme:", ["Architectural Blueprint (Classic Blue)", "Modern Clean (Light Minimal)", "Dark Tech (Cyber CAD)"], key="select_fp_theme")

            theme_map = {
                "Architectural Blueprint (Classic Blue)": "Blueprint Navy",
                "Modern Clean (Light Minimal)": "Architectural White Paper",
                "Dark Tech (Cyber CAD)": "Blueprint Navy"
            }
            selected_theme = theme_map.get(theme_choice, "Blueprint Navy")

            st.markdown("**Add-on Spaces:**")
            has_pooja = st.checkbox("🛕 Pooja Room (Northeast Vastu - Divine Energy)", value=True, help="Vastu Ishanya quadrant holy room")
            has_parking = st.checkbox("🚗 Covered Car Parking / Portico", value=True, help="Front portico / vehicle bay")
            has_balcony = st.checkbox("🌿 Balcony / Verandah Sitout", value=True, help="Verandah / sitout area")

            with st.expander("🏛️ Municipal Setback Parameters (BBMP / NBC Standards)", expanded=False):
                st.caption("Standard Indian building bylaws automatically applied to calculate net buildable plinth envelope.")
                sb_c1, sb_c2, sb_c3 = st.columns(3)
                front_sb = sb_c1.number_input("Front Setback (ft)", min_value=1.0, max_value=15.0, value=4.0, step=0.5)
                rear_sb = sb_c2.number_input("Rear Setback (ft)", min_value=1.0, max_value=10.0, value=3.0, step=0.5)
                side_sb = sb_c3.number_input("Side Setbacks (ft)", min_value=1.0, max_value=10.0, value=3.0, step=0.5)

            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("🚀 Generate 2D CAD Blueprint & Vastu Plan", type="primary", use_container_width=True, key="btn_generate_blueprint"):
                with st.spinner("📐 Calculating municipal setbacks, running Vastu optimization & rendering high-res CAD blueprint..."):
                    try:
                        fp_result = layout_generator.plan_room_layout(
                            plot_width=plot_w_input,
                            plot_length=plot_l_input,
                            road_facing=road_facing_input,
                            typology=typology_input,
                            num_bedrooms=beds_input,
                            num_bathrooms=baths_input,
                            has_pooja=has_pooja,
                            has_parking=has_parking,
                            has_balcony=has_balcony
                        )
                        blueprint_out = resolve_path("floorplan_output.png")
                        layout_generator.render_cad_blueprint(fp_result, output_path=blueprint_out, theme=selected_theme)
                        
                        st.session_state.floorplan_data = fp_result
                        st.session_state.floorplan_image_path = blueprint_out
                        st.session_state.fp_plot_w = plot_w_input
                        st.session_state.fp_plot_l = plot_l_input
                        st.session_state.fp_facing = road_facing_input
                        st.session_state.fp_typology = typology_input
                        st.success("✅ 2D CAD Blueprint and Vastu space plan generated successfully!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"❌ Error during layout generation: {str(exc)}")

        with col_fp_output:
            fp_data = st.session_state.get("floorplan_data")
            fp_img_path = st.session_state.get("floorplan_image_path")

            if fp_data and fp_img_path and os.path.exists(fp_img_path):
                # Safely normalize keys from layout_generator output
                sb_data = fp_data.get("setbacks_data", {})
                bbox_data = sb_data.get("buildable_box", {})
                fp_plot_w = float(fp_data.get("plot_width", sb_data.get("plot_width", st.session_state.get("fp_plot_w", 30.0))))
                fp_plot_l = float(fp_data.get("plot_length", sb_data.get("plot_length", st.session_state.get("fp_plot_l", 40.0))))
                fp_facing = fp_data.get("road_facing", sb_data.get("road_facing", st.session_state.get("fp_facing", "North")))
                fp_typology = fp_data.get("typology", st.session_state.get("fp_typology", "2BHK"))
                fp_plot_area = float(fp_data.get("plot_area_sqft", sb_data.get("plot_area_sqft", fp_plot_w * fp_plot_l)))
                fp_buildable = float(
                    fp_data.get(
                        "buildable_area_sqft",
                        fp_data.get(
                            "plinth_area_sqft",
                            sb_data.get(
                                "buildable_area_sqft",
                                sb_data.get("buildable_area", bbox_data.get("width", 0.0) * bbox_data.get("length", 0.0))
                            )
                        )
                    )
                )
                fp_rooms = fp_data.get("rooms", [])
                computed_carpet = sum(
                    float(rm.get("area_sqft", rm.get("area", float(rm.get("width", rm.get("w", 0.0))) * float(rm.get("length", rm.get("h", 0.0))))))
                    for rm in fp_rooms
                )
                fp_carpet = float(fp_data.get("carpet_area_sqft", fp_data.get("total_carpet_sqft", computed_carpet)))
                if fp_buildable <= 0:
                    fp_buildable = round(fp_carpet * 1.15, 1) if fp_carpet > 0 else round(fp_plot_area * 0.65, 1)

                # Telemetry Metric Cards
                m_c1, m_c2, m_c3, m_c4 = st.columns(4)
                m_c1.metric("Plot Area", f"{fp_plot_area:,.0f} sq.ft")
                m_c2.metric("Plinth Built-up", f"{fp_buildable:,.0f} sq.ft")
                m_c3.metric("Carpet Area", f"{fp_carpet:,.0f} sq.ft")
                vastu_sc = fp_data.get("vastu_score", 92)
                vastu_badge = f"{vastu_sc}%" + (" 🌟 Excellent" if vastu_sc >= 90 else " ✅ Compliant")
                m_c4.metric("Vastu Score", vastu_badge)

                # Blueprint Image Display
                st.image(fp_img_path, caption=f"AI-GLAZE Architectural CAD Blueprint — {fp_typology} ({int(fp_plot_w)}' × {int(fp_plot_l)}')", use_container_width=True)

                # Action row: Download & Save to Portfolio
                act_c1, act_c2 = st.columns(2)
                with open(fp_img_path, "rb") as bf:
                    blueprint_bytes = bf.read()
                act_c1.download_button(
                    "📥 Download Blueprint (High-Res PNG)",
                    data=blueprint_bytes,
                    file_name=f"AIGLAZE_Floorplan_{int(fp_plot_w)}x{int(fp_plot_l)}_{fp_typology}.png",
                    mime="image/png",
                    use_container_width=True,
                    key="btn_dl_fp"
                )

                if act_c2.button("💾 Save Blueprint to Portfolio", use_container_width=True, key="btn_save_fp"):
                    if AUTH_AVAILABLE:
                        proj_name = f"{fp_typology} Vastu Plan ({int(fp_plot_w)}×{int(fp_plot_l)} ft)"
                        save_res = auth_manager.save_user_project(
                            user_id=user["id"],
                            project_name=proj_name,
                            style=f"Vastu {vastu_sc}% Compliant",
                            budget=float(st.session_state.get("target_budget", 500000.0)),
                            floor_sqft=fp_carpet,
                            wall_sqft=float(fp_buildable * 2.8),
                            grand_total=float(fp_carpet * 1850.0),
                            image_path=fp_img_path,
                            metadata={"plot_width": fp_plot_w, "plot_length": fp_plot_l, "facing": fp_facing, "typology": fp_typology}
                        )
                        if save_res.get("success"):
                            st.success("✅ Saved to client portfolio database!")
                        else:
                            st.error("Failed to save: " + str(save_res.get("error")))
                    else:
                        st.warning("Database unavailable.")

                # Vastu Shastra Compliance Breakdown
                with st.expander("🧭 Vastu Shastra Spatial Compliance Audit", expanded=True):
                    st.markdown(f"**Overall Vastu Score:** `{vastu_sc}%` (Weighted by Quadrant Energy & Direction)")
                    st.caption("Traditional Indian Vedic architecture guidelines mapped to cardinal quadrants:")
                    vastu_points = [
                        "🛡️ **Master Bedroom in Southwest (SW - Nairutya):** High stability, earth element, optimal master suite positioning.",
                        "🔥 **Kitchen in Southeast (SE - Agneya):** Lord Agni (Fire) direction, natural morning sunlight and ventilation.",
                        "✨ **Pooja Room in Northeast (NE - Ishanya):** Maximum positive cosmic energy and serene morning prayer orientation.",
                        "🛋️ **Living Room & Foyer in Northeast / North (Ishanya / Kuber):** Welcome wealth, open welcoming circulation.",
                        "💨 **Second Bedroom & Toilets in Northwest (NW - Vayavya):** Air element, ideal for guests and plumbing exhaust."
                    ]
                    for vp in vastu_points:
                        st.markdown(f"- {vp}")

                # Room Schedule & Dimensional Breakdown
                with st.expander("📐 Room Schedule & Dimensional Breakdown", expanded=False):
                    room_rows = []
                    for rm in fp_rooms:
                        rm_w = float(rm.get("width", rm.get("w", 0.0)))
                        rm_l = float(rm.get("length", rm.get("h", 0.0)))
                        rm_area = float(rm.get("area_sqft", rm.get("area", rm_w * rm_l)))
                        room_rows.append({
                            "Room Name": rm.get("name", rm.get("label", "Room")),
                            "Quadrant": rm.get("quadrant", "Core"),
                            "Width (ft)": f"{rm_w:.1f}'",
                            "Length (ft)": f"{rm_l:.1f}'",
                            "Carpet Area (sq.ft)": f"{rm_area:.1f}",
                            "Vastu Zone": rm.get("vastu_zone", "Auspicious")
                        })
                    st.dataframe(room_rows, use_container_width=True)
            else:
                st.info("👈 Select your plot size, road facing, and room wishlist on the left, then click **'Generate 2D CAD Blueprint & Vastu Plan'** to generate the architectural blueprint.")
                default_demo = resolve_path("sample_floorplan.png")
                if os.path.exists(default_demo):
                    st.image(default_demo, caption="AI-GLAZE Sample 30×40 ft 2BHK Vastu Blueprint Preview", use_container_width=True)

# =====================================================================

# PAGE 6: MY SAVED PORTFOLIO (PERSISTENT SQLITE STORAGE)

# =====================================================================

elif active_page == "portfolio":

    render_feature_topbar("📁 My Saved Portfolio", "Browse saved blueprints, room concepts, and cost estimates stored in SQLite.")

    st.markdown('<div class="section-title">📁 Client Design Portfolio & Project History</div>', unsafe_allow_html=True)

    st.caption(f"Stored projects in local SQLite database (`users.db`) for **{user['full_name']}**.")

    if AUTH_AVAILABLE:

        user_projects = auth_manager.get_user_projects(user["id"])

        if user_projects and len(user_projects) > 0:

            for p in user_projects:

                with st.expander(f"📌 {p['project_name']} ({p['style']}) - Saved on {p['created_at'][:10]}", expanded=False):

                    col_p1, col_p2 = st.columns([1, 2])

                    with col_p1:

                        if p.get("image_path") and os.path.exists(p["image_path"]):

                            st.image(p["image_path"], caption="Design Concept", use_container_width=True)

                        else:

                            st.info("Render file path: " + str(p.get("image_path", "N/A")))

                    with col_p2:

                        st.markdown(f"**Room Floor Area:** `{p.get('floor_sqft', 0)} sq.ft` &nbsp;|&nbsp; **Wall Area:** `{p.get('wall_sqft', 0)} sq.ft`")

                        st.markdown(f"**Target Budget Cap:** `₹{p.get('budget', 0):,.2f}`")

                        st.markdown(f"**Estimated Grand Total:** `₹{p.get('grand_total', 0):,.2f}`")

                        st.caption("Full specification stored in SQLite `projects` table.")

        else:

            st.info("No saved projects in your portfolio yet. Run a design in the 'Spatial Design Studio' and click 'Save to Portfolio'!")

    else:

        st.warning("Database module offline.")

# =====================================================================

# PAGE 5: CONTRACTOR BOQ DOCUMENT PREVIEW & DOWNLOAD

# =====================================================================

elif active_page == "boq":

    render_feature_topbar("📄 Contractor BoQ & Budget Advisor", "Indian market itemized Bills of Quantities (INR ₹ + 18% GST), climate reasoning, and smart cost cuts.")

    st.markdown('<div class="section-title">📄 Contractor Specification Sheet, 18% GST BoQ & Architectural Reasoning</div>', unsafe_allow_html=True)

    st.caption("Connects generated floorplan / scanned room areas to Indian construction & finishing costs (INR + 18% GST), engineering rationale, and smart budget trade-offs.")

    report_path = resolve_path("contractor_boq_report.html")

    if COST_ENGINE_AVAILABLE:

        default_city = user.get("city", "Bangalore") or "Bangalore"

        city_choices = ["Bangalore", "Mumbai", "Delhi", "Chennai", "Hyderabad"]

        city_idx = city_choices.index(default_city) if default_city in city_choices else 0

        with st.expander("📐 Floorplan & Material Parameters (Pillars 4 & 6)", expanded=True):

            cfg_c1, cfg_c2, cfg_c3, cfg_c4 = st.columns(4)

            area_source = cfg_c1.selectbox(

                "Area Source:",

                ["Generated Floorplan (30×40 Plot / Carpet)", "Scanned Room (AI Vision Metrics)"],

                key="boq_area_source"

            )

            boq_city = cfg_c2.selectbox("City (Climate Context):", city_choices, index=city_idx, key="boq_city")

            boq_scope = cfg_c3.selectbox("Work Scope:", ["renovation", "full_construction"], key="boq_scope")

            if area_source.startswith("Generated Floorplan"):

                plot_w = cfg_c4.number_input("Plot Width (ft)", min_value=15.0, value=30.0, step=5.0, key="boq_plot_w")

                dim_c1, dim_c2, dim_c3 = st.columns(3)

                plot_l = dim_c1.number_input("Plot Length (ft)", min_value=20.0, value=40.0, step=5.0, key="boq_plot_l")

                suggested_carpet = round(plot_w * plot_l * 0.66, 1)

                carpet_sqft = dim_c2.number_input("Floorplan Carpet Area (sq.ft)", min_value=100.0, value=suggested_carpet, step=10.0, key="boq_carpet_sqft")

                boq_budget_cap = dim_c3.number_input("Floorplan Budget Ceiling (₹)", min_value=50000.0, value=1200000.0, step=25000.0, key="boq_budget_cap")

            else:

                metrics_src = st.session_state.spatial_metrics or {

                    "floor_area_sqft": 140.3,

                    "wall_surface_area_sqft": 405.3

                }

                carpet_sqft = float(metrics_src.get("floor_area_sqft", 140.3))

                cfg_c4.metric("Scanned Floor Area", f"{carpet_sqft:,.1f} sq.ft")

                budget_inr = st.slider(
                    "Target Renovation Cap (₹):",
                    min_value=50000,
                    max_value=600000,
                    value=int(st.session_state.budget_inr),
                    step=10000,
                    key="boq_budget_slider",
                )
                st.session_state.budget_inr = budget_inr
                boq_budget_cap = float(budget_inr)

            mat_c1, mat_c2, mat_c3, mat_c4 = st.columns(4)

            floor_tiers = [m["tier"] for m in cost_engine.MATERIAL_CATALOGUE["flooring"]]

            paint_tiers = [m["tier"] for m in cost_engine.MATERIAL_CATALOGUE["painting"]]

            furn_tiers = [m["tier"] for m in cost_engine.MATERIAL_CATALOGUE["furniture"]]

            sel_floor_tier = mat_c1.selectbox("Flooring Tier:", floor_tiers, index=0, key="boq_floor_tier")

            sel_paint_tier = mat_c2.selectbox("Wall Finish Tier:", paint_tiers, index=1, key="boq_paint_tier")

            sel_furn_tier = mat_c3.selectbox("Joinery Tier:", furn_tiers, index=2, key="boq_furn_tier")

            mat_c4.write("")

            if mat_c4.button("🔄 Reset BoQ to Selected Specs", use_container_width=True):

                st.session_state.pop("boq_override_data", None)

                st.session_state.pop("boq_applied_cuts", None)

                st.rerun()

        if area_source.startswith("Generated Floorplan"):

            base_boq = cost_engine.generate_floorplan_boq(

                carpet_area_sqft=carpet_sqft,

                plot_width_ft=plot_w,

                plot_length_ft=plot_l,

                scope=boq_scope,

                flooring_tier=sel_floor_tier,

                painting_tier=sel_paint_tier,

                furniture_tier=sel_furn_tier,

                budget_cap=boq_budget_cap,

                city=boq_city,

                gst_pct=0.18,

                include_reasoning=True,

            )

        else:

            f_spec = cost_engine._find_catalogue_tier("flooring", sel_floor_tier)

            p_spec = cost_engine._find_catalogue_tier("painting", sel_paint_tier)

            fn_spec = cost_engine._find_catalogue_tier("furniture", sel_furn_tier)

            metrics_src = st.session_state.spatial_metrics or {

                "floor_area_sqft": 140.3,

                "wall_surface_area_sqft": 405.3

            }

            billable_floor = round(float(metrics_src["floor_area_sqft"]) * 1.10, 2)

            net_wall = float(metrics_src["wall_surface_area_sqft"])

            base_boq = cost_engine.generate_full_boq(

                floor_sqft=billable_floor,

                floor_rate=f_spec["rate_per_sqft"],

                wall_sqft=net_wall,

                paint_rate=p_spec["rate_per_sqft"],

                furniture_price=round(85000.0 * fn_spec["multiplier"], 2),

                budget_cap=boq_budget_cap,

                room_name=f"Scanned Space ({selected_style})",

                selected_specs={

                    "flooring": f_spec["name"],

                    "painting": p_spec["name"],

                    "furniture": fn_spec["name"],

                },

                gst_pct=0.18,

                carpet_area_sqft=float(metrics_src["floor_area_sqft"]),

                city=boq_city,

            )

        active_boq = st.session_state.get("boq_override_data", base_boq)

        reasoning_notes = reasoning_engine.generate_boq_reasoning_notes(active_boq, city=boq_city)

        active_boq["reasoning_notes"] = reasoning_notes

        st.session_state["active_boq"] = active_boq

        fin = active_boq["financial_summary"]

        dims = active_boq["dimensions"]

        k1, k2, k3, k4, k5 = st.columns(5)

        k1.metric("Carpet Area", f"{dims.get('carpet_area_sqft', 0):,.1f} sq.ft")

        k2.metric("Pre-GST Subtotal", f"₹{fin.get('pre_gst_total', 0):,.0f}")

        k3.metric(f"GST ({fin.get('gst_percentage', 18):.0f}%)", f"₹{fin.get('gst_amount', 0):,.0f}")

        k4.metric("Grand Total (Incl. GST)", f"₹{fin.get('grand_total', 0):,.0f}")

        delta_txt = (

            f"₹{fin.get('delta', 0):,.0f} under cap"

            if fin.get("is_within_budget", True)

            else f"-₹{fin.get('delta', 0):,.0f} over cap"

        )

        k5.metric("Budget Status", fin.get("status", "Analyzed"), delta_txt)

        st.dataframe(

            pd.DataFrame([

                {

                    "Item ID": it["id"],

                    "Category": it["category"],

                    "Specification": it["description"],

                    "Qty": f"{it['quantity']:,.1f} {it['unit']}",

                    "Unit Rate (₹)": f"₹{it['unit_rate']:,.2f}",

                    "Subtotal (₹)": f"₹{it['subtotal']:,.2f}",

                }

                for it in active_boq["line_items"]

            ]),

            use_container_width=True,

            hide_index=True,

        )

        # Architectural & Material Reasoning Notes

        st.markdown("### 🧠 Material Intelligence & Architectural Reasoning Notes")

        st.info(reasoning_notes["executive_summary"])

        for note in reasoning_notes["material_notes"]:

            with st.expander(f"{note['category']}: {note['material_name']} (Durability {note['durability_score']}/100)", expanded=True):

                st.markdown(f"**Why Chosen:** {note['why_chosen']}")

                st.markdown(f"**Climate Fit ({reasoning_notes['city']}):** {note['climate_fit']}")

                st.caption(f"**Cost Comparison:** {note['cost_comparison']} • **Standard:** {note['is_code']}")

        # Budget Trade-Off Advisor

        st.markdown("### 💡 Budget Trade-Off Advisor")

        adv_c1, adv_c2 = st.columns([2, 1])

        advisor_query = adv_c1.text_input("Ask Budget Advisor:", value="How can I cut ₹25,000?", key="boq_advisor_prompt")

        advisor_target = adv_c2.number_input("Or Target Cut (₹):", min_value=0.0, value=25000.0, step=5000.0, key="boq_advisor_inr")

        btn_c1, btn_c2 = st.columns(2)

        run_adv = btn_c1.button("🔍 Analyze Budget Cuts", use_container_width=True)

        apply_adv = btn_c2.button("✅ Apply Suggested Cuts to BoQ", type="primary", use_container_width=True)

        if run_adv:

            qa = reasoning_engine.answer_budget_question(advisor_query, active_boq, city=boq_city)

            advice = qa["details"] if qa["intent"] == "budget_cut" else reasoning_engine.suggest_budget_cuts(active_boq, advisor_target, city=boq_city)

            st.session_state["boq_last_advice"] = advice

        else:

            advice = st.session_state.get("boq_last_advice") or reasoning_engine.suggest_budget_cuts(active_boq, advisor_target, city=boq_city)

        if advice.get("recommendations"):

            st.success(advice["client_explanation"])

            if apply_adv:

                st.session_state["boq_override_data"] = advice["updated_boq"]

                st.session_state["boq_applied_cuts"] = advice

                st.session_state["boq_last_advice"] = advice

                st.rerun()

        else:

            st.warning(advice["client_explanation"])

        # Export updated HTML report with reasoning notes & 18% GST

        cost_engine.export_boq_report(

            active_boq,

            output_file=report_path,

            reasoning_notes=reasoning_notes,

            budget_cuts=st.session_state.get("boq_applied_cuts") or advice,

        )

    if os.path.exists(report_path):

        with open(report_path, "r", encoding="utf-8") as f:

            html_content = f.read()

        col_rep1, col_rep2 = st.columns([3, 1])

        with col_rep1:

            st.markdown("""


<div style="background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 12px; padding: 12px 18px; margin-bottom: 14px;">

<span style="color: #34D399; font-weight: 700;">✅ Certified BoQ Specification Document</span> &nbsp;|&nbsp;

<span style="color: #57534E; font-size: 0.88rem;">18% GST &amp; Architectural Reasoning Notes Included</span>

</div>


""", unsafe_allow_html=True)

        with col_rep2:

            st.download_button(

                "⬇️ Download Official BoQ Report (HTML)",

                data=html_content,

                file_name="AI_GLAZE_Contractor_BoQ_Report.html",

                mime="text/html",

                type="primary",

                use_container_width=True

            )

        st.components.v1.html(html_content, height=700, scrolling=True)

    else:

        st.info("Contractor report is generating. Run the design pipeline to view the full document.")

# =====================================================================

# PAGE 2: AI VISION & SPATIAL PERCEPTION HUD

# =====================================================================

elif active_page == "vision":

    render_feature_topbar("🔬 AI Vision & Spatial Perception", "Expose Depth Anything V2 heatmaps, Canny structural wireframes, and room area metrics.")

    current_img = render_room_intake_bar("vision")

    if not current_img:

        st.stop()

    # -------------------------------------------------------------

    # 5.2 Showstopper #3: AI Vision Mode Toggle

    # -------------------------------------------------------------

    st.markdown('<div class="section-title"><span class="step-badge">Vision</span> Spatial Perception & Neural Vision HUD</div>', unsafe_allow_html=True)

    vision_toggle_col, ceil_col = st.columns([1.2, 1])

    with vision_toggle_col:

        ai_vision_mode = st.toggle(

            "🔬 Enable AI Vision Mode (Expose CV Brain)", 

            value=True,

            help="Toggles between normal photography and internal computer vision neural heatmaps + structural edge lines."

        )

    with ceil_col:

        new_ceil = st.slider(
            "Ceiling Height Calibration (Feet):",
            8.0,
            14.0,
            float(st.session_state.ceiling_height),
            0.5,
            key="vision_ceiling_slider",
        )
        if new_ceil != st.session_state.ceiling_height:
            st.session_state.ceiling_height = new_ceil
            st.session_state.spatial_metrics = None
        ceiling_height = st.session_state.ceiling_height

    if ai_vision_mode:

        st.info("💡 **AI Vision Mode Active:** Displaying Metric Depth Anything V2 thermal map and Canny structural edge locking.")

        vis_col1, vis_col2, vis_col3 = st.columns(3)

        with vis_col1:

            st.image(current_img, caption="Input Room Photo", use_container_width=True)

        with vis_col2:

            if st.session_state.depth_heatmap_path and os.path.exists(st.session_state.depth_heatmap_path):

                st.image(st.session_state.depth_heatmap_path, caption="Depth Anything V2 Heatmap (Blue=Near, Red=Far)", use_container_width=True)

            elif VISION_ENGINE_AVAILABLE:

                with st.spinner("Generating Depth Heatmap..."):

                    d_path = vision_engine.generate_depth_heatmap(current_img)

                    st.session_state.depth_heatmap_path = d_path

                    st.image(d_path, caption="Depth Anything V2 Heatmap", use_container_width=True)

        with vis_col3:

            if st.session_state.structural_edges_path and os.path.exists(st.session_state.structural_edges_path):

                st.image(st.session_state.structural_edges_path, caption="Canny Structural Wireframe (Locked Edges)", use_container_width=True)

            elif VISION_ENGINE_AVAILABLE:

                with st.spinner("Tracing Structural Edges..."):

                    e_path = vision_engine.detect_structural_edges(current_img)

                    st.session_state.structural_edges_path = e_path

                    st.image(e_path, caption="Canny Structural Wireframe", use_container_width=True)

        # HUD Spatial Metrics

        if st.session_state.spatial_metrics is None and VISION_ENGINE_AVAILABLE:

            st.session_state.spatial_metrics = vision_engine.estimate_spatial_metrics(current_img, ceiling_height)

        metrics = st.session_state.spatial_metrics or {

            "floor_area_sqft": 140.3, "wall_surface_area_sqft": 405.3,

            "estimated_length_ft": 12.2, "estimated_width_ft": 11.5,

            "detected_structural_openings": "2 Windows, 1 Doorway"

        }

        st.markdown(f"""


<div class="hud-card">

<div class="hud-header">📐 Spatial Dimension & Boundary HUD</div>

<div class="hud-stat-grid">

<div class="hud-stat-box">

<div class="hud-stat-val">{metrics['floor_area_sqft']}</div>

<div class="hud-stat-lbl">Floor Area (Sq.Ft)</div>

</div>

<div class="hud-stat-box">

<div class="hud-stat-val">{metrics['wall_surface_area_sqft']}</div>

<div class="hud-stat-lbl">Wall Surface (Sq.Ft)</div>

</div>

<div class="hud-stat-box">

<div class="hud-stat-val">{metrics['estimated_length_ft']}' × {metrics['estimated_width_ft']}'</div>

<div class="hud-stat-lbl">Est. L × W</div>

</div>

<div class="hud-stat-box">

<div class="hud-stat-val">Locked</div>

<div class="hud-stat-lbl">{metrics['detected_structural_openings']}</div>

</div>

</div>

</div>


""", unsafe_allow_html=True)

    else:

        st.image(current_img, caption="Input Room Photo (Flip 'AI Vision Mode' toggle above to reveal depth & edge maps)", use_container_width=True)

# =====================================================================

# PAGE 3: ROOM REDESIGN & MAGIC WAND MATERIAL SWAP

# =====================================================================

elif active_page == "redesign":

    render_feature_topbar("🛋️ Room Redesign & Material Swap", "Restyle your interior theme or swap wall & floor surfaces while locking room geometry.")

    current_img = render_room_intake_bar("redesign")

    if not current_img:

        st.stop()

    st.markdown('<div class="section-title"><span class="step-badge">Design</span> Architecture-Conditioned Redesign & Magic Wand Inpainting</div>', unsafe_allow_html=True)

    st.caption("ControlNet locks the room geometry while localized inpainting swaps target surface materials on demand.")

    redesign_col_controls, redesign_col_view = st.columns([1, 1])

    with redesign_col_controls:

        st.markdown("#### Full Theme Synthesis")

        style_options = [
            "Scandinavian Minimalist",
            "Modern Luxury",
            "Industrial Warm",
            "Traditional Heritage",
        ]
        style_descriptions = {
            "Scandinavian Minimalist": "Light oak, airy spaces, clean lines & natural sunlight.",
            "Modern Luxury": "Polished marble, brass accents, ambient lighting & sleek velvet.",
            "Industrial Warm": "Exposed brick, iron finishes, warm Edison glows & reclaimed wood.",
            "Traditional Heritage": "Intricate craftsmanship, rich teak wood & timeless royal warmth.",
        }
        curr_style_idx = style_options.index(st.session_state.selected_style) if st.session_state.selected_style in style_options else 0
        selected_style = st.selectbox(
            "Select Theme Aesthetic:",
            options=style_options,
            index=curr_style_idx,
            key="redesign_style_select",
            help="Defines the tone mapping and generative diffusion prompt in vision_engine.py",
        )
        st.session_state.selected_style = selected_style
        st.caption(f"_{style_descriptions[selected_style]}_")

        if st.button("🪄 Generate Interior Redesign", type="primary", use_container_width=True):

            if VISION_ENGINE_AVAILABLE:

                with st.spinner(f"Synthesizing {selected_style} design with geometric invariance..."):

                    r_path = vision_engine.generate_interior_redesign(current_img, style=selected_style)

                    st.session_state.redesign_path = r_path

                    st.session_state.active_preview_mode = "✨ Style Redesign"

                    st.session_state.last_action_msg = f"✨ Synthesized '{selected_style}' redesign!"

                    st.rerun()

        st.markdown("---")

        st.markdown("#### 🪄 Magic Wand: Selective Surface Inpainting")

        target_surface = st.selectbox("Target Surface to Modify:", ["floor", "wall"])

        new_material = st.selectbox("Swap Material To (Indian Catalog):", [

            "Italian Carrara Marble",

            "Kajaria Double-Charged Vitrified Tile",

            "Action TESA Engineered Oak Wood",

            "Asian Paints Royale Velvet Texture"

        ])

        material_specs = {

            "Italian Carrara Marble": ("🏛️", "Italian Carrara Marble", "₹380 / sq.ft", "Polished luxury pearl-white surface with organic grey-blue veining."),

            "Kajaria Double-Charged Vitrified Tile": ("🧱", "Kajaria Vitrified Tiles", "₹75 / sq.ft", "High-gloss porcelain finish with laser-cut 2mm grout grid."),

            "Action TESA Engineered Oak Wood": ("🪵", "Action TESA Oak Wood", "₹175 / sq.ft", "Warm golden-honey oak planks with micro-beveled seams."),

            "Asian Paints Royale Velvet Texture": ("🎨", "Asian Paints Royale Velvet", "₹28 / sq.ft", "Luxury velvet sheen with low-VOC Teflon surface protection.")

        }

        m_icon, m_title, m_price, m_desc = material_specs.get(new_material, ("✨", new_material, "Catalog Rate", "Verified Indian supplier SKU."))

        st.markdown(f"""


<div class="material-swatch-card">

<div class="material-icon-bubble">{m_icon}</div>

<div>

<div class="material-details-title">{m_title} &nbsp;<span class="material-details-price">{m_price}</span></div>

<div class="material-details-desc">{m_desc}</div>

</div>

</div>


""", unsafe_allow_html=True)

        _mat_mgr, _mat_records = get_catalog_records()
        _matched_mat = match_material_catalog_item(new_material, _mat_records)
        if _matched_mat:
            st.caption(f"🏪 **Verified Catalog Supplier:** {_matched_mat.get('supplier', 'Bangalore Dealer')} (`{_matched_mat.get('id')}`)")
            if _matched_mat.get("url"):
                st.link_button(f"🛒 Open {_matched_mat.get('name')} Supplier", _matched_mat["url"], use_container_width=True)

        if st.button("✨ Inpaint Surface Only", use_container_width=True):

            if VISION_ENGINE_AVAILABLE:

                with st.spinner(f"Inpainting {target_surface} with {new_material}..."):

                    inp_path = vision_engine.inpaint_surface_material(

                        current_img, target_surface=target_surface, new_material=new_material

                    )

                    st.session_state.inpaint_path = inp_path

                    st.session_state.active_preview_mode = "🪄 Localized Inpaint"

                    st.session_state.last_action_msg = f"🪄 Inpainted {target_surface.capitalize()} with '{new_material}'!"

                    st.rerun()

    with redesign_col_view:

        if st.session_state.last_action_msg:

            st.success(st.session_state.last_action_msg)

        preview_modes = ["✨ Style Redesign", "🪄 Localized Inpaint", "🔄 Before vs After Side-by-Side"]

        curr_mode = st.session_state.active_preview_mode

        curr_idx = preview_modes.index(curr_mode) if curr_mode in preview_modes else 0

        chosen_view = st.radio(

            "Live Output View:",

            preview_modes,

            index=curr_idx,

            horizontal=True

        )

        st.session_state.active_preview_mode = chosen_view

        if chosen_view == "✨ Style Redesign":

            if st.session_state.redesign_path and os.path.exists(st.session_state.redesign_path):

                img_obj = Image.open(st.session_state.redesign_path)

                st.image(img_obj, caption=f"Redesigned ({selected_style})", use_container_width=True)

            else:

                st.image(Image.open(current_img), caption="Original Room Preview", use_container_width=True)

        elif chosen_view == "🪄 Localized Inpaint":

            if st.session_state.inpaint_path and os.path.exists(st.session_state.inpaint_path):

                img_obj = Image.open(st.session_state.inpaint_path)

                st.image(img_obj, caption=f"Inpainted: {new_material} on {target_surface.capitalize()}", use_container_width=True)

            else:

                st.image(Image.open(current_img), caption="Original Room Preview (Click 'Inpaint Surface Only' to generate)", use_container_width=True)

        elif chosen_view == "🔄 Before vs After Side-by-Side":

            b_col, a_col = st.columns(2)

            with b_col:

                st.image(Image.open(current_img), caption="Before: Original Room", use_container_width=True)

            with a_col:

                if st.session_state.inpaint_path and os.path.exists(st.session_state.inpaint_path) and curr_mode == "🪄 Localized Inpaint":

                    st.image(Image.open(st.session_state.inpaint_path), caption=f"After: Inpainted ({new_material})", use_container_width=True)

                elif st.session_state.redesign_path and os.path.exists(st.session_state.redesign_path):

                    st.image(Image.open(st.session_state.redesign_path), caption=f"After: Redesigned ({selected_style})", use_container_width=True)

                elif st.session_state.inpaint_path and os.path.exists(st.session_state.inpaint_path):

                    st.image(Image.open(st.session_state.inpaint_path), caption=f"After: Inpainted ({new_material})", use_container_width=True)

                else:

                    st.info("Click 'Generate Redesign' or 'Inpaint Surface' to see comparison.")

    render_save_portfolio_box("redesign", current_img)

# =====================================================================

# PAGE 4: FURNITURE DETECTION & INDIAN PRODUCT SOURCING

# =====================================================================

elif active_page == "sourcing":

    render_feature_topbar("🛒 Furniture Detection & Indian Sourcing", "Detect furniture with YOLOv8, search Indian supplier catalogs via SigLIP, and compare cheaper swaps.")

    current_img = render_room_intake_bar("sourcing")

    if not current_img:

        st.stop()

    st.markdown('<div class="section-title"><span class="step-badge">YOLO</span> YOLOv8 Furniture Localization & Spatial Pins</div>', unsafe_allow_html=True)

    src_b_col1, src_b_col2 = st.columns([2, 1], vertical_alignment="center")
    with src_b_col1:
        budget_inr = st.slider(
            "Target Budget Tier Filter (₹):",
            min_value=50000,
            max_value=600000,
            value=int(st.session_state.budget_inr),
            step=10000,
            key="sourcing_budget_slider",
        )
        st.session_state.budget_inr = budget_inr
    with src_b_col2:
        _t_badge = ("Economy / Budget Tier", "tier-badge-budget") if budget_inr < 100000 else (("Mid-Range / Premium Tier", "tier-badge-mid") if budget_inr <= 250000 else ("Luxury Contemporary Tier", "tier-badge-luxury"))
        st.markdown(f'<div class="{_t_badge[1]}" style="margin-top: 12px;">{_t_badge[0]}</div>', unsafe_allow_html=True)

    if st.button("📍 Detect Furniture Objects & Interactive Pins", use_container_width=True):

        if VISION_ENGINE_AVAILABLE:

            with st.spinner("Running YOLOv8 neural network inference for furniture localization..."):

                items = vision_engine.detect_furniture_objects(current_img)

                st.session_state.detected_objects = items

                st.session_state.detected_objects_path = resolve_path("detected_objects.png")

                st.rerun()

    det_col_img, det_col_table = st.columns([1, 1])

    with det_col_img:

        if st.session_state.detected_objects_path and os.path.exists(st.session_state.detected_objects_path):

            st.image(Image.open(st.session_state.detected_objects_path), caption="YOLOv8 Localized Furniture & Interactive Pins", use_container_width=True)

        else:

            st.image(Image.open(current_img), caption="Original Room", use_container_width=True)

    with det_col_table:

        st.markdown("#### 📋 Detected Spatial Inventory & Sourcing")

        items = st.session_state.detected_objects
        cat_mgr, cat_records = get_catalog_records()
        active_tier_key = "budget" if budget_inr < 100000 else ("mid" if budget_inr <= 250000 else "luxury")

        if items and len(items) > 0:

            table_rows = []

            for i, obj in enumerate(items, 1):

                pin_x, pin_y = obj.get("pin", (0, 0))

                conf = obj.get("confidence", 0.0)
                lbl = obj.get("label", "Unknown")
                top_matches = match_catalog_for_label(lbl, active_tier_key, cat_records, top_k=1)
                if top_matches:
                    m_prod = top_matches[0]
                    source_str = f"{m_prod['name']} (₹{float(m_prod['price']):,.0f})"
                else:
                    source_str = "Catalog Match Ready"

                table_rows.append({

                    "Pin": f"📍 {i}",

                    "Item": lbl,

                    "Confidence": f"{int(conf * 100)}%",

                    "Pin Coordinates": f"({pin_x}, {pin_y})",

                    "Matched Indian SKU": source_str

                })

            st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

        else:

            st.info("Click 'Detect Furniture Objects' above to run YOLOv8 on this space.")

    # -------------------------------------------------------------
    # 5.4b Pillar 3: Indian Product Catalog & Visual Sourcing
    # -------------------------------------------------------------
    st.markdown("---")
    st.markdown('<div class="section-title"><span class="step-badge">Pillar 3</span> Indian Product Sourcing & Visual Catalog Search</div>', unsafe_allow_html=True)
    st.caption("Matches detected room objects and surface materials to verified Bangalore suppliers (`catalog_manager`) with SigLIP cheaper-alternative optimization.")

    cat_mgr, cat_records = get_catalog_records()
    active_tier_key = "budget" if budget_inr < 100000 else ("mid" if budget_inr <= 250000 else "luxury")

    if not cat_records:
        st.warning("Catalog records unavailable. Ensure `catalog_manager/data/catalog.csv` or `catalog.db` exists.")
    else:
        items = st.session_state.detected_objects
        p3_tab_match, p3_tab_siglip, p3_tab_browse = st.tabs([
            "🎯 Matched Room Products",
            "🔍 SigLIP Visual Crop Search",
            f"🛒 Full Indian Catalog ({len(cat_records)} SKUs)",
        ])

        with p3_tab_match:
            if items and len(items) > 0:
                st.markdown(f"**Recommended Sourcing Matches (Aligned to `{active_tier_key.upper()}` Tier):**")
                seen_ids = set()
                matched_cards = []
                for obj in items:
                    for cand in match_catalog_for_label(obj.get("label", ""), active_tier_key, cat_records, top_k=2):
                        if cand["id"] not in seen_ids:
                            seen_ids.add(cand["id"])
                            matched_cards.append(cand)
                matched_cards = matched_cards[:3]
                if matched_cards:
                    m_cols = st.columns(len(matched_cards))
                    for idx, prod in enumerate(matched_cards):
                        with m_cols[idx]:
                            render_catalog_card(prod, mgr=cat_mgr, show_alternatives=True, key_prefix=f"det_{idx}")
            else:
                st.info("Click **📍 Detect Furniture Objects & Interactive Pins** above to automatically match detected items to Indian suppliers.")

        with p3_tab_siglip:
            if cat_mgr is None:
                st.info("SigLIP vector index (`catalog.db`) is offline; browse the Full Indian Catalog tab instead.")
            elif not items or len(items) == 0:
                st.info("Run **📍 Detect Furniture Objects & Interactive Pins** above first so you can pick a detected item to visually search.")
            else:
                st.caption("Crops the exact detected bounding box from your uploaded photo and runs cosine-similarity search against `catalog.db` embeddings.")
                obj_labels = [f"📍 {idx + 1}: {o.get('label', 'Item')} ({int(o.get('confidence', 0) * 100)}%)" for idx, o in enumerate(items)]
                sel_obj_idx = st.selectbox("Select Detected Furniture Pin:", range(len(items)), format_func=lambda idx: obj_labels[idx], key="siglip_obj_idx")
                if st.button("✨ Find Visually Similar Catalog Products", use_container_width=True, key="btn_siglip_crop_search"):
                    chosen_obj = items[sel_obj_idx]
                    bx, by, bw, bh = chosen_obj.get("box", (0, 0, 100, 100))
                    with Image.open(current_img) as src_pil:
                        crop_box = (
                            max(0, int(bx)),
                            max(0, int(by)),
                            min(src_pil.width, int(bx + bw)),
                            min(src_pil.height, int(by + bh)),
                        )
                        crop_img = src_pil.crop(crop_box) if (crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]) else src_pil.copy()
                    mapped_cat = map_yolo_label_to_category(chosen_obj.get("label", ""))
                    with st.spinner("Running SigLIP visual similarity search..."):
                        try:
                            vis_hits = cat_mgr.search(crop_image=crop_img, category=mapped_cat, top_k=3)
                            if not vis_hits:
                                vis_hits = cat_mgr.search(crop_image=crop_img, category=None, top_k=3)
                            st.session_state["siglip_crop_results"] = vis_hits
                        except Exception as sig_err:
                            st.error(f"Visual search error: {sig_err}")
                vis_results = st.session_state.get("siglip_crop_results")
                if vis_results:
                    v_cols = st.columns(len(vis_results))
                    for v_i, v_prod in enumerate(vis_results):
                        with v_cols[v_i]:
                            st.caption(f"Match Similarity: `{v_prod.get('similarity', 0.0):.2f}`")
                            render_catalog_card(v_prod, mgr=cat_mgr, show_alternatives=True, key_prefix=f"vis_{v_i}")

        with p3_tab_browse:
            f_col1, f_col2 = st.columns(2)
            all_cats = ["All"] + sorted({str(p.get("category", "")).lower() for p in cat_records if p.get("category")})
            all_tiers = ["All", "budget", "mid", "luxury"]
            sel_cat = f_col1.selectbox("Filter Category:", all_cats, key="cat_filter_category")
            sel_tier = f_col2.selectbox("Filter Budget Tier:", all_tiers, key="cat_filter_tier")

            filtered = [
                p for p in cat_records
                if (sel_cat == "All" or str(p.get("category", "")).lower() == sel_cat)
                and (sel_tier == "All" or str(p.get("tier", "")).lower() == sel_tier)
            ]
            if not filtered:
                st.info("No products match those filters.")
            else:
                for row_start in range(0, len(filtered), 3):
                    row_items = filtered[row_start:row_start + 3]
                    grid_cols = st.columns(3)
                    for c_i, prod in enumerate(row_items):
                        with grid_cols[c_i]:
                            render_catalog_card(prod, mgr=cat_mgr, show_alternatives=True, key_prefix=f"grid_{row_start + c_i}")

    render_save_portfolio_box("sourcing", current_img)

# =====================================================================

# 6. FOOTER

# =====================================================================

st.markdown("---")

st.markdown(f"""


<div style="text-align: center; color: #78716C; font-size: 0.85rem; padding: 16px;">

<strong>AI-GLAZE</strong> • College Capstone Project • MVJ College of Engineering • Indian Market Edition (INR ₹)

</div>

""", unsafe_allow_html=True)
