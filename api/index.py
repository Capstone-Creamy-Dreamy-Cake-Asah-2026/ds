import os
import time
from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
from dash import Dash, Input, Output, ctx, dcc, html
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(".env")

# ---------- Palet Creamy Dreamy ----------
MAROON = "#7E2F36"
MAROON_DEEP = "#581E24"
CORAL = "#D9525E"
GOLD = "#D99B52"
SAGE = "#4D8B6F"
PINK_BG = "#FDF2F2"
PINK_SOFT = "#FCE4E6"
BORDER = "#EBC4C7"
TEXT_MUTED = "#8C585D"
FONT = "'Plus Jakarta Sans', system-ui, sans-serif"

SB_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SB_KEY = os.environ.get("SUPABASE_KEY", "")
TTL = 300
_cache = {}

SEGMEN_UMKM = {
    "Loyal": (
        "Pelanggan Setia",
        "#7E2F36",
        "Sering pesan & belanja besar — beri prioritas slot saat hari besar",
    ),
    "Potensial": (
        "Mulai Sering Beli",
        "#4D8B6F",
        "Sudah pesan 2–3x — tawarkan paket hemat agar jadi langganan tetap",
    ),
    "At-risk": (
        "Pelanggan Lama (Lama Tidak Order)",
        "#D9525E",
        "Dulu sering beli tapi sudah lama tidak pesan — sapa lagi menjelang momen spesial",
    ),
    "Baru/sekali beli": (
        "Pembeli Baru (1x Pesan)",
        "#D99B52",
        "Baru pertama kali coba — ingatkan kembali saat ulang tahun atau hari raya",
    ),
}

TRIGGER_UMKM = {
    "promo_musiman": "Promo Hari Besar (Ibu / Natal / Tahun Baru)",
    "winback": "Sapaan Pelanggan Lama",
    "siklus_beli": "Pengingat Jadwal Repeat Order",
    "ulang_tahun": "Ucapan & Promo Ulang Tahun",
    "momen_tahun_lalu": "Pengingat Acara Tahun Lalu",
}


def short_cust_id(cid):
    s = str(cid)
    if len(s) > 20 and "-" in s:
        return f"LIVE-{s[:8].upper()}"
    return s


def _from_supabase(table, optional=False):
    if not (SB_URL and SB_KEY):
        raise RuntimeError("SUPABASE_URL / SUPABASE_KEY belum diatur di .env")
    headers = {"apikey": SB_KEY, "Authorization": f"Bearer {SB_KEY}"}
    rows, start, step = [], 0, 1000
    while True:
        r = requests.get(
            f"{SB_URL}/rest/v1/{table}",
            params={"select": "*"},
            headers={**headers, "Range": f"{start}-{start + step - 1}"},
            timeout=10,
        )
        if optional and r.status_code in (400, 404):
            return pd.DataFrame()
        r.raise_for_status()
        chunk = r.json()
        rows += chunk
        if len(chunk) < step:
            return pd.DataFrame(rows)
        start += step


def _load_price_ref_supabase():
    prods = _from_supabase("products", optional=True)
    vars_df = _from_supabase("product_variants", optional=True)
    if prods.empty or vars_df.empty:
        return pd.DataFrame(columns=["produk", "varian", "ukuran", "harga_dasar", "catatan"])

    if "is_active" in prods.columns:
        prods = prods[prods["is_active"].fillna(True).astype(bool)]
    if "is_active" in vars_df.columns:
        vars_df = vars_df[vars_df["is_active"].fillna(True).astype(bool)]

    merged = vars_df.merge(
        prods[["id", "name"]].rename(columns={"id": "product_id", "name": "produk"}),
        on="product_id",
        how="inner",
    )
    out = pd.DataFrame(
        {
            "produk": merged["produk"].astype(str),
            "varian": merged["variant_name"].fillna("Reguler").astype(str),
            "ukuran": merged["size_spec"].fillna("-").astype(str),
            "harga_dasar": pd.to_numeric(merged["base_price"], errors="coerce").fillna(0).astype(int),
            "catatan": merged["notes"].fillna("") if "notes" in merged.columns else "",
        }
    )
    return out.sort_values(["produk", "harga_dasar"]).reset_index(drop=True)


def _load_flavor_ref_supabase():
    opts = _from_supabase("customization_options", optional=True)
    if opts.empty:
        return pd.DataFrame(columns=["jenis", "rasa", "tambahan_harga", "komposisi", "catatan"])

    if "is_active" in opts.columns:
        opts = opts[opts["is_active"].fillna(True).astype(bool)]

    grp = opts["option_group"].astype(str).str.lower()
    jenis_mapped = grp.apply(
        lambda g: "base"
        if any(k in g for k in ["base", "sponge"])
        else ("flavour" if any(k in g for k in ["flavour", "flavor", "rasa", "filling"]) else g)
    )
    return pd.DataFrame(
        {
            "jenis": jenis_mapped,
            "rasa": opts["name"].astype(str),
            "tambahan_harga": pd.to_numeric(opts["additional_price"], errors="coerce").fillna(0).astype(int),
            "komposisi": opts["description"].fillna("-") if "description" in opts.columns else "-",
            "catatan": pd.NA,
        }
    )


def _extract_product_series(orders_df):
    candidate_cols = [
        c
        for c in [
            "cake_type",
            "product_name",
            "nama_produk",
            "produk",
            "menu",
            "item_name",
            "cake_name",
            "variant",
            "notes",
            "catatan",
        ]
        if c in orders_df.columns
    ]
    prod_series = pd.Series([pd.NA] * len(orders_df), index=orders_df.index, dtype="object")
    for col in candidate_cols:
        s = orders_df[col].astype("object").replace(r"^\s*$", pd.NA, regex=True)
        prod_series = prod_series.fillna(s)

    if prod_series.isna().all() and "id" in orders_df.columns:
        items_df = _from_supabase("order_items", optional=True)
        if not items_df.empty and "order_id" in items_df.columns:
            item_cols = [
                c
                for c in ["cake_type", "product_name", "nama_produk", "produk", "menu", "item_name", "name"]
                if c in items_df.columns
            ]
            if item_cols:
                item_name_s = pd.Series([pd.NA] * len(items_df), index=items_df.index, dtype="object")
                for col in item_cols:
                    item_name_s = item_name_s.fillna(items_df[col].astype("object").replace(r"^\s*$", pd.NA, regex=True))
                items_df["_item_label"] = item_name_s
                mapped = items_df.dropna(subset=["_item_label"]).groupby("order_id")["_item_label"].first()
                prod_series = orders_df["id"].map(mapped)

    return prod_series.fillna("Custom Cake")


def _compute_rfm(valid_df):
    if valid_df.empty:
        return pd.DataFrame(
            columns=["customer_id", "customer_name", "last_order", "frequency", "monetary", "fav_produk", "recency", "segmen"]
        )
    ref_date = valid_df["tanggal_pesan"].max()
    if pd.isna(ref_date):
        ref_date = pd.Timestamp.now(tz="Asia/Jakarta").tz_localize(None)

    rfm = (
        valid_df.groupby("customer_id")
        .agg(
            customer_name=("customer_name", lambda s: s.dropna().iloc[-1] if s.dropna().size else pd.NA),
            last_order=("tanggal_pesan", "max"),
            frequency=("tanggal_pesan", "count"),
            monetary=("amount", "sum"),
            fav_produk=("produk", lambda s: s.mode().iloc[0] if len(s.mode()) else "Custom Cake"),
        )
        .reset_index()
    )
    rfm["recency"] = (ref_date - rfm["last_order"]).dt.days.fillna(0).clip(lower=0)
    rfm["segmen"] = rfm.apply(
        lambda r: "At-risk"
        if r["recency"] > 180 and r["frequency"] >= 2
        else ("Loyal" if r["frequency"] >= 4 else ("Potensial" if r["frequency"] >= 2 else "Baru/sekali beli")),
        axis=1,
    )
    return rfm


def _build_live_triggers(rfm_df):
    if rfm_df.empty:
        return pd.DataFrame()
    today = pd.Timestamp.now(tz="Asia/Jakarta").tz_localize(None).normalize()
    rows = []
    for idx, r in enumerate(rfm_df.sort_values(["recency", "monetary"], ascending=[False, False]).itertuples()):
        disp_id = short_cust_id(r.customer_id)
        nama = str(r.customer_name).strip() if pd.notna(r.customer_name) and str(r.customer_name).strip() else ""
        sapaan = f"Halo Kak {nama}" if nama else "Halo Kak"
        sapaan_hai = f"Hai Kak {nama}" if nama else "Hai Kak"

        if r.segmen == "At-risk":
            jenis = "winback"
            tgl = (today + timedelta(days=idx % 5)).strftime("%Y-%m-%d")
            msg = f"{sapaan}, sudah lama tidak pesan {r.fav_produk} di Creamy Dreamy. Ada promo spesial minggu ini buat kamu!"
        elif r.segmen == "Potensial":
            jenis = "siklus_beli"
            tgl = (today + timedelta(days=(idx % 7) + 1)).strftime("%Y-%m-%d")
            msg = f"{sapaan_hai}, terima kasih sudah sering order {r.fav_produk}. Yuk amankan slot pesanan berikutnya lebih awal!"
        elif r.segmen == "Baru/sekali beli":
            jenis = "promo_musiman"
            tgl = (today + timedelta(days=(idx % 7) + 2)).strftime("%Y-%m-%d")
            msg = f"{sapaan}, semoga suka dengan {r.fav_produk} kemarin! Dapatkan potongan khusus untuk pesanan keduamu di Creamy Dreamy."
        else:
            continue
        rows.append(
            {
                "customer_id": nama if nama else disp_id,
                "segmen": r.segmen,
                "jenis_trigger": jenis,
                "tanggal_trigger": tgl,
                "template_pesan": msg,
            }
        )
    return pd.DataFrame(rows)


def load_bundle(force=False):
    now = time.time()
    if not force and "bundle" in _cache and now - _cache["bundle"][0] < TTL:
        return _cache["bundle"][1]

    if not (SB_URL and SB_KEY):
        raise RuntimeError("SUPABASE_URL / SUPABASE_KEY belum diatur di .env")

    price_ref = _load_price_ref_supabase()
    flavor_ref = _load_flavor_ref_supabase()

    sb = _from_supabase("orders")
    if not sb.empty:
        status_col = "order_status" if "order_status" in sb.columns else ("status_pesanan" if "status_pesanan" in sb.columns else None)
        sb["raw_status"] = sb[status_col].astype(str).str.lower() if status_col else "completed"

        amt_col = "total_amount" if "total_amount" in sb.columns else ("harga_final" if "harga_final" in sb.columns else None)
        sb["amount"] = pd.to_numeric(sb[amt_col], errors="coerce").fillna(0) if amt_col else 0
        sb["harga_final"] = sb["amount"]

        date_col = "created_at" if "created_at" in sb.columns else ("tanggal_pesan" if "tanggal_pesan" in sb.columns else None)
        sb["tanggal_pesan"] = (
            pd.to_datetime(sb[date_col], utc=True, errors="coerce").dt.tz_convert("Asia/Jakarta").dt.tz_localize(None)
            if date_col
            else pd.NaT
        )
        sb["produk"] = _extract_product_series(sb)
        sb["ukuran"] = sb["ukuran"] if "ukuran" in sb.columns else ""
        sb["customer_name"] = (
            sb["customer_name"].astype("object").replace(r"^\s*$", pd.NA, regex=True)
            if "customer_name" in sb.columns
            else pd.NA
        )
        orders = sb[["customer_id", "customer_name", "produk", "ukuran", "tanggal_pesan", "amount", "harga_final", "raw_status"]].copy()
    else:
        orders = pd.DataFrame(
            columns=["customer_id", "customer_name", "produk", "ukuran", "tanggal_pesan", "amount", "harga_final", "raw_status"]
        )

    valid = orders[~orders["raw_status"].isin(["cancelled", "batal"])]
    rfm = _compute_rfm(valid)
    triggers = _build_live_triggers(rfm)

    source = f"Live Supabase •"

    bundle = {
        "source": source,
        "orders": orders,
        "rfm": rfm,
        "triggers": triggers,
        "price_ref": price_ref,
        "flavor_ref": flavor_ref,
    }
    _cache["bundle"] = (now, bundle)
    return bundle


def rp(v):
    return "Rp" + f"{v:,.0f}".replace(",", ".")


def rp_short(v):
    if v >= 1_000_000:
        return f"Rp{v / 1_000_000:.1f}jt".replace(".0jt", "jt")
    if v >= 1_000:
        return f"Rp{v / 1_000:.0f}rb"
    return rp(v)


CSS = f"""
@keyframes softFade{{
  from{{opacity:0}}
  to{{opacity:1}}
}}
@keyframes pulseDot{{
  0%{{box-shadow:0 0 0 0 rgba(126,232,166,.75)}}
  70%{{box-shadow:0 0 0 8px rgba(126,232,166,0)}}
  100%{{box-shadow:0 0 0 0 rgba(126,232,166,0)}}
}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:{PINK_BG};color:{MAROON};font-family:{FONT};overflow-x:hidden}}
.topbar{{background:linear-gradient(135deg,{MAROON_DEEP} 0%,{MAROON} 65%,{CORAL} 100%);color:white;padding:clamp(16px,3vw,26px) clamp(16px,4vw,36px);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;border-bottom:3px solid {GOLD};box-shadow:0 6px 22px rgba(88,30,36,.18)}}
.topbar h1{{font-family:'Caveat Brush',cursive;font-weight:400;font-size:clamp(28px,4.5vw,40px);margin:0;line-height:1.15;text-shadow:0 2px 8px rgba(0,0,0,.15)}}
.topbar p{{margin:4px 0 0;font-size:clamp(12px,1.8vw,13.5px);opacity:.92}}
.top-actions{{display:flex;align-items:center;gap:10px;flex-wrap:wrap}}
.pill-live{{display:inline-flex;align-items:center;gap:8px;background:rgba(255,255,255,.15);backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.35);padding:7px 14px;border-radius:999px;font-size:11.5px;font-weight:700;max-width:100%}}
.live-dot{{width:8px;height:8px;border-radius:50%;background:#7EE8A6;display:inline-block;flex-shrink:0;animation:pulseDot 2s infinite}}
.btn-refresh{{background:white;color:{MAROON};border:none;padding:8px 15px;border-radius:999px;font-size:11.5px;font-weight:800;cursor:pointer;font-family:{FONT};transition:background-color .18s ease,box-shadow .18s ease}}
.btn-refresh:hover{{background:#FFF5F5;box-shadow:0 0 0 2px rgba(255,255,255,.45)}}
.btn-refresh:active{{opacity:.88}}

.wrap{{max-width:1280px;margin:0 auto;padding:clamp(14px,2.5vw,22px) clamp(12px,3vw,28px) 48px}}

/* Tabs responsif */
.tabs-wrap .tab-container{{display:flex !important;flex-wrap:wrap !important;gap:10px !important;border-bottom:none !important;width:100% !important}}
.tabs-wrap .tab{{flex:1 1 220px !important;width:auto !important;background:white !important;color:{MAROON} !important;border:1.5px solid {BORDER} !important;border-radius:14px !important;font-weight:700 !important;font-size:13px !important;padding:12px 16px !important;text-align:center !important;line-height:1.35 !important;display:flex !important;align-items:center !important;justify-content:center !important;transition:background .18s ease,color .18s ease,border-color .18s ease,box-shadow .18s ease !important}}
.tabs-wrap .tab:hover{{border-color:{CORAL} !important;background:#FFF7F7 !important;box-shadow:0 0 0 3px rgba(217,82,94,.08) !important}}
.tabs-wrap .tab--selected{{background:linear-gradient(135deg,{MAROON} 0%,{CORAL} 100%) !important;color:white !important;border-color:{MAROON} !important;box-shadow:0 4px 12px rgba(126,47,54,.18) !important}}
.tab-body{{background:transparent;padding-top:16px;animation:softFade .18s ease both}}

/* Filter bar + Dropdown */
.filter-bar{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;background:white;border:1px solid {BORDER};border-radius:16px;padding:13px 18px;margin-bottom:16px;box-shadow:0 2px 10px rgba(126,47,54,.04)}}
.filter-dropdown,
.filter-dropdown > div,
.filter-dropdown .Select-control,
.filter-dropdown .dash-dropdown{{
  background:{PINK_BG} !important;
  border:1.5px solid {BORDER} !important;
  border-radius:999px !important;
  color:{MAROON} !important;
  font-weight:700 !important;
  font-size:12.5px !important;
  min-height:40px !important;
  box-shadow:none !important;
  transition:border-color .18s ease,box-shadow .18s ease,background-color .18s ease !important;
}}
.filter-dropdown:hover,
.filter-dropdown .Select-control:hover,
.filter-dropdown .dash-dropdown:hover{{
  border-color:{CORAL} !important;
  background:#FFF7F7 !important;
  box-shadow:0 0 0 3px rgba(217,82,94,.12) !important;
}}
.filter-dropdown > div > div{{
  border:none !important;
  background:transparent !important;
  box-shadow:none !important;
}}
.filter-dropdown span,
.filter-dropdown .Select-value-label{{
  color:{MAROON} !important;
  font-weight:700 !important;
}}
.filter-dropdown svg{{
  color:{CORAL} !important;
  fill:{CORAL} !important;
}}
.filter-dropdown .Select-arrow{{
  border-color:{CORAL} transparent transparent !important;
}}
.filter-dropdown.is-open .Select-arrow{{
  border-color:transparent transparent {CORAL} !important;
}}
.filter-dropdown .Select-menu-outer{{
  border:1.5px solid {BORDER} !important;
  border-radius:14px !important;
  margin-top:6px !important;
  overflow:hidden !important;
  box-shadow:0 10px 24px rgba(126,47,54,.12) !important;
}}
.filter-dropdown .Select-option{{
  font-size:12.5px !important;
  font-weight:600 !important;
  color:{MAROON} !important;
  padding:10px 14px !important;
}}
.filter-dropdown .Select-option.is-focused{{
  background:{PINK_SOFT} !important;
  color:{MAROON_DEEP} !important;
}}
.filter-dropdown .Select-option.is-selected{{
  background:{MAROON} !important;
  color:white !important;
}}

/* Popup dropdown Dash 3 */
[role="listbox"],
.dash-dropdown-content{{
  background:white !important;
  border:1.5px solid {BORDER} !important;
  border-radius:14px !important;
  box-shadow:0 10px 26px rgba(126,47,54,.14) !important;
  padding:6px !important;
  z-index:9999 !important;
}}
[role="option"],
.dash-dropdown-option{{
  color:{MAROON} !important;
  font-family:{FONT} !important;
  font-size:13px !important;
  font-weight:600 !important;
  border-radius:9px !important;
  padding:10px 12px !important;
  background:transparent !important;
  cursor:pointer !important;
}}
[role="option"]:hover,
[role="option"][data-highlighted],
.dash-dropdown-option:hover{{
  background:{PINK_SOFT} !important;
  color:{MAROON_DEEP} !important;
}}
[role="option"][aria-selected="true"],
.dash-dropdown-option[data-selected="true"]{{
  background:{MAROON} !important;
  color:white !important;
}}

/* KPI & Grid */
.kpi-grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}}
.kpi-card{{background:white;border-radius:16px;padding:16px 18px;border:1px solid {BORDER};border-top:4px solid {MAROON};box-shadow:0 2px 10px rgba(126,47,54,.04);min-width:0;transition:border-color .2s ease,background-color .2s ease,box-shadow .2s ease;animation:softFade .18s ease both}}
.kpi-card.accent-sage{{border-top-color:{SAGE}}}
.kpi-card.accent-gold{{border-top-color:{GOLD}}}
.kpi-card.accent-coral{{border-top-color:{CORAL}}}
.kpi-card:hover{{border-color:{CORAL};background-color:#FFF9F9;box-shadow:0 0 0 3px rgba(217,82,94,.08)}}
.kpi-lbl{{font-size:12px;font-weight:700;color:{TEXT_MUTED}}}
.kpi-num{{font-size:clamp(21px,2.6vw,28px);font-weight:800;margin:6px 0 4px;color:{MAROON};word-break:break-word}}
.kpi-note{{font-size:11.5px;color:{TEXT_MUTED};line-height:1.4}}

.insight-banner{{background:linear-gradient(90deg,#FFFFFF 0%,#FFF7F7 100%);border-left:5px solid {CORAL};border-radius:14px;padding:14px 18px;margin-bottom:18px;border-top:1px solid {BORDER};border-right:1px solid {BORDER};border-bottom:1px solid {BORDER};box-shadow:0 3px 12px rgba(126,47,54,.05)}}
.insight-banner h3{{margin:0 0 6px;font-size:14.5px;font-weight:800;color:{MAROON}}}
.insight-banner p{{margin:0;font-size:12.5px;color:{TEXT_MUTED};line-height:1.55}}

.grid-2{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:18px}}
.box{{background:white;border-radius:16px;padding:clamp(14px,2.2vw,20px) clamp(14px,2.4vw,22px);border:1px solid {BORDER};min-width:0;overflow:hidden;box-shadow:0 3px 12px rgba(126,47,54,.05);transition:border-color .2s ease,box-shadow .2s ease}}
.box:hover{{border-color:{BORDER};box-shadow:0 6px 18px rgba(126,47,54,.08)}}
.box h2{{margin:0 0 4px;font-size:clamp(15.5px,2vw,17px);font-weight:800}}
.box .desc{{font-size:12px;color:{TEXT_MUTED};margin-bottom:12px;line-height:1.4}}

.seg-card{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding:11px 14px;border-radius:12px;background:{PINK_BG};margin-bottom:9px;border:1px solid transparent;transition:border-color .2s ease,background-color .2s ease}}
.seg-card:hover{{border-color:{BORDER};background:#FCEBED}}
.chip{{padding:4px 11px;border-radius:999px;font-size:11px;font-weight:700;color:white;white-space:nowrap;display:inline-block}}

/* Tombol Copy Clipboard */
.copy-pill{{display:inline-flex;align-items:center;gap:5px;background:{PINK_SOFT};color:{MAROON};border:1px solid {BORDER};padding:5px 10px;border-radius:8px;font-size:11px;font-weight:700;cursor:pointer;transition:background-color .18s ease,color .18s ease,border-color .18s ease;white-space:nowrap}}
.copy-pill:hover{{background:{MAROON};color:white;border-color:{MAROON}}}
.copy-quote-btn{{display:inline-flex;align-items:center;justify-content:center;gap:6px;margin-top:12px;background:rgba(255,255,255,.22);color:white;border:1px solid rgba(255,255,255,.5);padding:9px 16px;border-radius:10px;font-size:12px;font-weight:700;cursor:pointer;transition:background-color .18s ease}}
.copy-quote-btn:hover{{background:rgba(255,255,255,.35)}}

/* Tabel dengan horizontal scroll */
.tbl-scroll{{width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.tbl{{width:100%;min-width:600px;border-collapse:collapse;font-size:12.5px}}
.tbl th{{text-align:left;font-size:11px;color:{TEXT_MUTED};padding:10px 8px;border-bottom:2px solid {PINK_SOFT};text-transform:uppercase;white-space:nowrap}}
.tbl td{{padding:11px 8px;border-bottom:1px solid {PINK_SOFT};vertical-align:top}}
.tbl tbody tr{{transition:background-color .15s ease}}
.tbl tbody tr:hover{{background:#FFF8F8}}

/* Kalkulator Harga */
.calc-grid{{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,0.9fr);gap:18px;align-items:start}}
.calc-grid .filter-dropdown,
.calc-grid .filter-dropdown > div,
.calc-grid .filter-dropdown .Select-control,
.calc-grid .filter-dropdown .dash-dropdown{{
  border-radius:12px !important;
  padding:2px 6px !important;
}}
.field-lbl{{font-size:12.5px;font-weight:700;margin:12px 0 6px;color:{MAROON}}}
.Select-value-label,.Select-option{{white-space:normal !important;line-height:1.35 !important}}
.price-result{{background:linear-gradient(135deg,{MAROON_DEEP} 0%,{MAROON} 55%,{CORAL} 100%);color:white;border-radius:18px;padding:clamp(18px,3vw,26px);text-align:center;box-shadow:0 10px 26px rgba(126,47,54,.25);animation:softFade .2s ease both}}
.price-result .big{{font-size:clamp(24px,3.6vw,36px);font-weight:800;margin:8px 0;line-height:1.2}}
.price-result .sub{{font-size:12.5px;opacity:.94;line-height:1.5}}
.breakdown-row{{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px dashed {BORDER};font-size:12.5px}}

/* Tablet */
@media(max-width:960px){{
  .kpi-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}
  .grid-2,.calc-grid{{grid-template-columns:1fr}}
}}

/* Mobile HP */
@media(max-width:540px){{
  .kpi-grid{{grid-template-columns:1fr}}
  .tabs-wrap .tab{{flex:1 1 100% !important;font-size:12.5px !important;padding:10px 12px !important}}
  .topbar{{flex-direction:column;align-items:flex-start}}
}}
"""

dash_app = Dash(
    __name__,
    title="Creamy Dreamy • Laporan Pelanggan & Harga",
    suppress_callback_exceptions=True,
    meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1.0"}],
)
dash_app.index_string = dash_app.index_string.replace(
    "</head>",
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Caveat+Brush&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap">'
    f"<style>{CSS}</style></head>",
)


def layout():
    b = load_bundle()
    return html.Div(
        [
            html.Header(
                [
                    html.Div(
                        [
                            html.H1("Creamy Dreamy • Laporan Pelanggan & Harga"),
                            html.P("Pantau perkembangan pemasukan, kenal lebih dekat kebiasaan pembeli, dan hitung perkiraan harga kue"),
                        ]
                    ),
                    html.Div(
                        [
                            html.Div(
                                [html.Span(className="live-dot"), html.Span(b["source"], id="live-source-text")],
                                className="pill-live",
                            ),
                            html.Button("🔄 Refresh Data Live", id="btn-refresh-data", n_clicks=0, className="btn-refresh"),
                        ],
                        className="top-actions",
                    ),
                ],
                className="topbar",
            ),
            html.Main(
                [
                    dcc.Tabs(
                        id="owner-tabs",
                        value="tab-ringkasan",
                        className="tabs-wrap",
                        children=[
                            dcc.Tab(label="Ringkasan Pelanggan & Pemasukan", value="tab-ringkasan", className="tab", selected_className="tab--selected"),
                            dcc.Tab(label="Daftar Pelanggan Perlu Disapa", value="tab-pengingat", className="tab", selected_className="tab--selected"),
                            dcc.Tab(label="Kalkulator Perkiraan Harga Kue", value="tab-harga", className="tab", selected_className="tab--selected"),
                        ],
                    ),
                    html.Div(id="tab-content", className="tab-body"),
                ],
                className="wrap",
            ),
        ]
    )


dash_app.layout = layout


@dash_app.callback(
    Output("tab-content", "children"),
    Output("live-source-text", "children"),
    Input("owner-tabs", "value"),
    Input("btn-refresh-data", "n_clicks"),
)
def render_tab(tab, _n_clicks):
    force_reload = ctx.triggered_id == "btn-refresh-data"
    b = load_bundle(force=force_reload)
    orders = b["orders"]
    triggers = b["triggers"]
    price_ref = b["price_ref"]
    flavor_ref = b["flavor_ref"]
    source_txt = b["source"]

    # ---------- TAB 1: Ringkasan Pelanggan & Pemasukan ----------
    if tab == "tab-ringkasan":
        years = sorted(orders["tanggal_pesan"].dropna().dt.year.unique().tolist(), reverse=True)
        periode_opts = [
            {"label": "Semua Riwayat Transaksi", "value": "ALL"},
            {"label": "6 Bulan Terakhir (180 Hari)", "value": "180D"},
            {"label": "90 Hari Terakhir", "value": "90D"},
            {"label": "30 Hari Terakhir", "value": "30D"},
        ] + [{"label": f"Khusus Tahun {int(y)}", "value": f"Y_{int(y)}"} for y in years]

        content = html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span("📅 Periode Laporan", style={"fontWeight": "800", "fontSize": "13.5px"}),
                                html.Div("Default menampilkan seluruh riwayat; pilih rentang waktu tertentu jika ingin menyaring", style={"fontSize": "11.5px", "color": TEXT_MUTED}),
                            ]
                        ),
                        html.Div(
                            dcc.Dropdown(
                                id="filter-periode-ringkasan",
                                className="filter-dropdown",
                                options=periode_opts,
                                value="ALL",
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                            style={"minWidth": "240px", "flex": "0 1 280px"},
                        ),
                    ],
                    className="filter-bar",
                ),
                html.Div(id="ringkasan-dynamic-body"),
            ]
        )
        return content, source_txt

    # ---------- TAB 2: Daftar Pelanggan Perlu Disapa ----------
    if tab == "tab-pengingat":
        if triggers.empty:
            return html.Div("Belum ada daftar pelanggan yang perlu disapa saat ini.", className="box"), source_txt

        seg_filter_opts = [{"label": "Semua Kelompok Pelanggan", "value": "ALL"}] + [
            {"label": SEGMEN_UMKM[k][0], "value": k}
            for k in ["At-risk", "Potensial", "Baru/sekali beli", "Loyal"]
            if k in triggers["segmen"].unique()
        ]

        content = html.Div(
            [
                html.Div(
                    [
                        html.H3("📲 Daftar Pelanggan yang Pas Disapa"),
                        html.P(
                            "Sistem merangkum siapa saja pembeli yang sudah waktunya diingatkan lagi berdasarkan riwayat belanjanya. "
                            "Klik tombol Salin lalu tempel langsung ke WhatsApp kalau ingin menyapa secara manual."
                        ),
                    ],
                    className="insight-banner",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.H2(f"Jadwal Sapaan ({len(triggers)} Pelanggan)"),
                                        html.Div("Saring berdasarkan kelompok pelanggan lalu klik Salin untuk mengirim pesan", className="desc"),
                                    ],
                                    style={"flex": "1 1 260px"},
                                ),
                                html.Div(
                                    dcc.Dropdown(
                                        id="filter-segmen-trigger",
                                        className="filter-dropdown",
                                        options=seg_filter_opts,
                                        value="ALL",
                                        clearable=False,
                                        searchable=False,
                                        style={"border": "none", "background": "transparent"},
                                    ),
                                    style={"minWidth": "240px", "flex": "0 1 280px"},
                                ),
                            ],
                            style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "12px", "marginBottom": "8px"},
                        ),
                        html.Div(id="trigger-table-wrap"),
                    ],
                    className="box",
                ),
            ]
        )
        return content, source_txt

    # ---------- TAB 3: Kalkulator Perkiraan Harga Kue ----------
    if price_ref.empty:
        return html.Div("Data produk & varian di Supabase (products / product_variants) masih kosong.", className="box"), source_txt

    prod_opts = list(dict.fromkeys(price_ref["produk"].dropna().astype(str)))
    default_prod = "Bento Cake" if "Bento Cake" in prod_opts else prod_opts[0]
    sub_p = price_ref[price_ref["produk"] == default_prod]
    var_opts = [
        {"label": f"{r.varian} ({r.ukuran}) — {rp(r.harga_dasar)}", "value": f"{r.varian}|||{r.ukuran}"}
        for r in sub_p.itertuples()
    ]

    bases = flavor_ref[flavor_ref["jenis"] == "base"] if not flavor_ref.empty else pd.DataFrame()
    flavours = flavor_ref[flavor_ref["jenis"] == "flavour"] if not flavor_ref.empty else pd.DataFrame()

    base_opts = [
        {"label": f"{r.rasa}" + (f" (+{rp(r.tambahan_harga)})" if r.tambahan_harga > 0 else " (Termasuk)"), "value": r.rasa}
        for r in bases.itertuples()
    ] or [{"label": "Vanilla (Termasuk)", "value": "Vanilla"}]

    flav_opts = [
        {"label": f"{r.rasa}" + (f" (+{rp(r.tambahan_harga)})" if r.tambahan_harga > 0 else " (Termasuk)"), "value": r.rasa}
        for r in flavours.itertuples()
    ] or [{"label": "Vanilla Chocolate (Termasuk)", "value": "Vanilla Chocolate"}]

    content = html.Div(
        [
            html.Div(
                [
                    html.H3("🧮 Hitung Perkiraan Harga Jual Otomatis"),
                    html.P(
                        "Seluruh produk, varian, ukuran, base sponge, dan rasa ditarik langsung dari daftar harga terbaru. "
                        "Sistem otomatis menghitung perkiraan harga jual dan menyiapkan teks penawaran siap kirim ke pembeli."
                    ),
                ],
                className="insight-banner",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H2("Pilih Pesanan Kue"),
                            html.Div("Pilihan varian & ukuran menyesuaikan jenis produk yang dipilih", className="desc"),
                            html.Div("1. Jenis Produk", className="field-lbl"),
                            dcc.Dropdown(
                                id="calc-produk",
                                className="filter-dropdown",
                                options=prod_opts,
                                value=default_prod,
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                            html.Div("2. Varian & Ukuran", className="field-lbl"),
                            dcc.Dropdown(
                                id="calc-var-uk",
                                className="filter-dropdown",
                                options=var_opts,
                                value=var_opts[0]["value"],
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                            html.Div("3. Base Sponge", className="field-lbl"),
                            dcc.Dropdown(
                                id="calc-base",
                                className="filter-dropdown",
                                options=base_opts,
                                value=base_opts[0]["value"],
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                            html.Div("4. Flavour", className="field-lbl"),
                            dcc.Dropdown(
                                id="calc-flavour",
                                className="filter-dropdown",
                                options=flav_opts,
                                value=flav_opts[0]["value"],
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                            html.Div("5. Tambahan Topper / Custom", className="field-lbl"),
                            dcc.Dropdown(
                                id="calc-extra",
                                className="filter-dropdown",
                                options=[
                                    {"label": "Tanpa Topper (Rp0)", "value": "0|0|Tanpa Topper"},
                                    {"label": "Topper Simpel — Tulisan/Stiker (+Rp15.000 – Rp30.000)", "value": "15000|30000|Topper Simpel"},
                                    {"label": "Topper Standar — Akrilik/Karakter 2D (+Rp35.000 – Rp55.000)", "value": "35000|55000|Topper Standar"},
                                    {"label": "Topper Premium — Figur 3D/Set Lengkap (+Rp60.000 – Rp75.000)", "value": "60000|75000|Topper Premium"},
                                ],
                                value="0|0|Tanpa Topper",
                                clearable=False,
                                searchable=False,
                                style={"border": "none", "background": "transparent"},
                            ),
                        ],
                        className="box",
                    ),
                    html.Div(id="calc-output-box"),
                ],
                className="calc-grid",
            ),
        ]
    )
    return content, source_txt


@dash_app.callback(
    Output("ringkasan-dynamic-body", "children"),
    Input("filter-periode-ringkasan", "value"),
)
def render_ringkasan_body(periode):
    b = load_bundle()
    orders = b["orders"]
    triggers = b["triggers"]

    valid = orders[~orders["raw_status"].isin(["cancelled", "batal"])].copy()
    if periode and periode != "ALL" and not valid.empty and valid["tanggal_pesan"].notna().any():
        if periode.startswith("Y_"):
            yr = int(periode.split("_")[1])
            valid = valid[valid["tanggal_pesan"].dt.year == yr]
        elif periode.endswith("D"):
            days = int(periode[:-1])
            max_dt = valid["tanggal_pesan"].max()
            valid = valid[valid["tanggal_pesan"] >= (max_dt - pd.Timedelta(days=days))]

    rfm = _compute_rfm(valid)

    total_omzet = valid["amount"].sum()
    avg_belanja = rfm["monetary"].mean() if len(rfm) else 0
    avg_freq = rfm["frequency"].mean() if len(rfm) else 0
    total_cust = len(rfm)
    at_risk_cnt = int((rfm["segmen"] == "At-risk").sum()) if len(rfm) else 0

    kpis = html.Div(
        [
            html.Div(
                [
                    html.Div("Total Pemasukan Tercatat", className="kpi-lbl"),
                    html.Div(rp(total_omzet), className="kpi-num"),
                    html.Div(f"Dari {len(valid)} pesanan sukses (non-batal)", className="kpi-note"),
                ],
                className="kpi-card",
            ),
            html.Div(
                [
                    html.Div("Total Pembeli Unik", className="kpi-lbl"),
                    html.Div(f"{total_cust} orang", className="kpi-num"),
                    html.Div("Jumlah pembeli berbeda yang pernah order", className="kpi-note"),
                ],
                className="kpi-card accent-sage",
            ),
            html.Div(
                [
                    html.Div("Rata-rata Belanja per Orang", className="kpi-lbl"),
                    html.Div(rp(avg_belanja), className="kpi-num"),
                    html.Div("Total belanja rata-rata tiap pelanggan", className="kpi-note"),
                ],
                className="kpi-card accent-gold",
            ),
            html.Div(
                [
                    html.Div("Rata-rata Pesan per Orang", className="kpi-lbl"),
                    html.Div(f"{avg_freq:.1f}x / orang", className="kpi-num"),
                    html.Div("Rata-rata berapa kali satu orang memesan", className="kpi-note"),
                ],
                className="kpi-card accent-coral",
            ),
        ],
        className="kpi-grid",
    )

    saran = html.Div(
        [
            html.H3("💡 Ringkasan Cepat untuk Minggu Ini"),
            html.P(
                f"Dari {total_cust} pembeli, rata-rata tiap orang belanja {rp(avg_belanja)} dengan frekuensi {avg_freq:.1f}x pesan. "
                f"Saat ini ada {at_risk_cnt} pelanggan lama yang sudah lama tidak memesan dan "
                f"{len(triggers)} pelanggan yang masuk daftar siap disapa ulang."
            ),
        ],
        className="insight-banner",
    )

    # Grafik 1: Tren Pemasukan (Otomatis Harian jika data baru 1 bulan -> Bulanan saat >= 2 bulan)
    valid_dated = valid.dropna(subset=["tanggal_pesan"]).copy()
    if not valid_dated.empty:
        n_months = valid_dated["tanggal_pesan"].dt.to_period("M").nunique()
        if n_months <= 1:
            valid_dated["periode_dt"] = valid_dated["tanggal_pesan"].dt.normalize()
            monthly = (
                valid_dated.groupby("periode_dt", as_index=False)
                .agg(omzet=("amount", "sum"), trx=("amount", "count"))
                .sort_values("periode_dt")
            )
            x_fmt, x_dtick, pad_days = "%d %b", "D1", 1
            trend_title = "Tren Pemasukan Harian"
            trend_sub = "Data baru 1 bulan — otomatis menampilkan tren harian agar kurva terlihat"
            hover_fmt = "%d %B %Y"
        else:
            valid_dated["periode_dt"] = valid_dated["tanggal_pesan"].dt.to_period("M").dt.to_timestamp()
            monthly = (
                valid_dated.groupby("periode_dt", as_index=False)
                .agg(omzet=("amount", "sum"), trx=("amount", "count"))
                .sort_values("periode_dt")
            )
            x_fmt, x_dtick, pad_days = "%b %Y", "M1", 18
            trend_title = "Tren Pemasukan Bulanan"
            trend_sub = "Klik dan geser grafik ke kiri/kanan untuk melihat bulan lainnya"
            hover_fmt = "%B %Y"
    else:
        monthly = pd.DataFrame({"periode_dt": [pd.Timestamp.now().normalize()], "omzet": [0], "trx": [0]})
        x_fmt, x_dtick, pad_days = "%d %b", "D1", 1
        trend_title = "Tren Pemasukan Harian"
        trend_sub = "Belum ada data transaksi"
        hover_fmt = "%d %B %Y"

    fig_trend = go.Figure(
        go.Scatter(
            x=monthly["periode_dt"],
            y=monthly["omzet"],
            mode="lines+markers+text",
            cliponaxis=False,
            line=dict(color=MAROON, width=3.5, shape="spline", smoothing=0.85),
            marker=dict(size=9, color=CORAL, line=dict(color="white", width=2)),
            fill="tozeroy",
            fillcolor="rgba(217, 82, 94, 0.14)",
            text=[rp_short(v) for v in monthly["omzet"]],
            textposition="top center",
            textfont=dict(size=10.5, color=MAROON),
            customdata=monthly["trx"],
            hovertemplate=f"<b>%{{x|{hover_fmt}}}</b><br>Omzet: Rp%{{y:,.0f}}<br>Jumlah Order: %{{customdata}}x<extra></extra>",
        )
    )
    max_omzet_m = max(float(monthly["omzet"].max()), 1.0)
    x_end = monthly["periode_dt"].max() + pd.Timedelta(days=pad_days)
    x_start = (
        (monthly["periode_dt"].iloc[-7] - pd.Timedelta(days=pad_days))
        if len(monthly) > 7
        else (monthly["periode_dt"].min() - pd.Timedelta(days=pad_days))
    )

    fig_trend.update_layout(
        height=295,
        margin=dict(l=28, r=32, t=28, b=24),
        dragmode="pan",
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family=FONT, color=MAROON, size=11.5),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=MAROON_DEEP, font_color="white", font_family=FONT),
        xaxis=dict(
            type="date",
            range=[x_start, x_end],
            tickformat=x_fmt,
            dtick=x_dtick,
            showgrid=False,
            showspikes=True,
            spikemode="across",
            spikethickness=1,
            spikedash="dot",
            spikecolor=CORAL,
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#F9E5E7",
            showticklabels=False,
            fixedrange=True,
            range=[0, max_omzet_m * 1.32],
        ),
        transition=dict(duration=450, easing="cubic-in-out"),
    )

    # Grafik 2: Donut Chart Kelompok Pelanggan (0% disembunyikan, 7.7% tampil, lurus horizontal)
    seg_order = ["Loyal", "Potensial", "At-risk", "Baru/sekali beli"]
    seg_counts = rfm["segmen"].value_counts() if len(rfm) else pd.Series(dtype=int)
    donut_labels = [SEGMEN_UMKM[k][0] for k in seg_order]
    donut_vals = [int(seg_counts.get(k, 0)) for k in seg_order]
    donut_cols = [SEGMEN_UMKM[k][1] for k in seg_order]
    donut_text = [f"{v / total_cust * 100:.1f}%" if (total_cust > 0 and v > 0) else "" for v in donut_vals]

    fig_donut = go.Figure(
        go.Pie(
            labels=donut_labels,
            values=donut_vals,
            hole=0.55,
            pull=[0.04, 0, 0.05, 0],
            domain=dict(x=[0, 1], y=[0.22, 1]),
            marker=dict(colors=donut_cols, line=dict(color="white", width=2.5)),
            text=donut_text,
            textinfo="text",
            textposition="inside",
            insidetextorientation="horizontal",
            textfont=dict(size=10.5, color="white", family=FONT),
            hovertemplate="<b>%{label}</b><br>Jumlah: %{value} orang (%{percent})<extra></extra>",
        )
    )
    fig_donut.update_layout(
        height=295,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="white",
        font=dict(family=FONT, color=MAROON, size=11.5),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=0.18,
            xanchor="center",
            x=0.5,
            font=dict(size=10.5),
        ),
        annotations=[
            dict(
                text=f"<b>{total_cust}</b><br><span style='font-size:11px;color:{TEXT_MUTED}'>Pelanggan</span>",
                x=0.5,
                y=0.61,
                font=dict(size=20, color=MAROON, family=FONT),
                showarrow=False,
            )
        ],
    )

    # Grafik 3 (BARU): Peta Kedekatan Pelanggan (Ramah UMKM)
    fig_map = go.Figure()
    if not rfm.empty:
        for seg_k in seg_order:
            sub_s = rfm[rfm["segmen"] == seg_k]
            if sub_s.empty:
                continue
            lbl_s, col_s, _ = SEGMEN_UMKM[seg_k]
            names_s = [
                str(r.customer_name).strip() if pd.notna(r.customer_name) and str(r.customer_name).strip() else short_cust_id(r.customer_id)
                for r in sub_s.itertuples()
            ]
            fig_map.add_trace(
                go.Scatter(
                    x=sub_s["recency"],
                    y=sub_s["monetary"],
                    mode="markers",
                    name=lbl_s,
                    marker=dict(
                        size=(sub_s["frequency"] * 6 + 10).clip(upper=38),
                        color=col_s,
                        opacity=0.88,
                        line=dict(color="white", width=1.8),
                    ),
                    text=names_s,
                    customdata=sub_s["frequency"],
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        "Terakhir pesan: %{x} hari lalu<br>"
                        "Total belanja: Rp%{y:,.0f}<br>"
                        "Sudah pesan: %{customdata}x<extra></extra>"
                    ),
                )
            )
    fig_map.update_layout(
        height=285,
        margin=dict(l=72, r=18, t=14, b=42),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family=FONT, color=MAROON, size=11),
        hoverlabel=dict(bgcolor=MAROON_DEEP, font_color="white", font_family=FONT),
        xaxis=dict(
            title=dict(text="Berapa hari sejak pesan terakhir (kiri = baru pesan)", font=dict(size=10.5, color=TEXT_MUTED)),
            showgrid=True,
            gridcolor="#F9E5E7",
            zeroline=False,
        ),
        yaxis=dict(
            title=dict(text="Total Belanja", font=dict(size=10.5, color=TEXT_MUTED)),
            tickprefix="Rp",
            tickformat=",.0f",
            showgrid=True,
            gridcolor="#F9E5E7",
            zeroline=False,
        ),
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="center", x=0.5, font=dict(size=10)),
    )

    # Grafik 4 (BARU): Kisaran Harga Favorit Pembeli
    bins = [0, 100_000, 250_000, 500_000, 1_000_000, float("inf")]
    bin_labels = ["< Rp100rb", "Rp100–250rb", "Rp250–500rb", "Rp500rb–1jt", "> Rp1jt"]
    if not valid.empty:
        valid_amt = valid[valid["amount"] > 0]["amount"]
        bucket_counts = pd.cut(valid_amt, bins=bins, labels=bin_labels, include_lowest=True).value_counts().reindex(bin_labels, fill_value=0)
    else:
        bucket_counts = pd.Series([0] * len(bin_labels), index=bin_labels)

    top_bucket = bucket_counts.idxmax() if bucket_counts.sum() > 0 else bin_labels[0]
    bar_cols = [MAROON if b == top_bucket else "#F3A8AF" for b in bucket_counts.index]
    max_b = max(int(bucket_counts.max()), 1)

    fig_price = go.Figure(
        go.Bar(
            x=bucket_counts.index,
            y=bucket_counts.values,
            marker=dict(color=bar_cols, cornerradius=8),
            text=[f"{int(v)}x" for v in bucket_counts.values],
            textposition="outside",
            hovertemplate="<b>Kisaran %{x}</b><br>Jumlah pesanan: %{y}x<extra></extra>",
        )
    )
    fig_price.update_layout(
        height=285,
        margin=dict(l=12, r=12, t=24, b=28),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family=FONT, color=MAROON, size=11.5),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=False, showticklabels=False, range=[0, max_b * 1.28]),
        transition=dict(duration=450, easing="cubic-in-out"),
    )

    seg_cards = []
    for raw_k, (label_umkm, col, saran_aksi) in SEGMEN_UMKM.items():
        jml = int(seg_counts.get(raw_k, 0))
        seg_cards.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.Div(label_umkm, style={"fontWeight": "800", "fontSize": "13.5px"}),
                            html.Div(saran_aksi, style={"fontSize": "12px", "color": TEXT_MUTED, "marginTop": "2px"}),
                        ],
                        style={"flex": "1 1 200px"},
                    ),
                    html.Span(f"{jml} orang", className="chip", style={"background": col}),
                ],
                className="seg-card",
            )
        )

    top_cust = rfm.sort_values(["monetary", "frequency"], ascending=False).head(5) if len(rfm) else pd.DataFrame()
    top_rows = []
    for r in top_cust.itertuples():
        lbl_s, col_s, _ = SEGMEN_UMKM.get(r.segmen, (r.segmen, MAROON, ""))
        disp_nama = str(r.customer_name).strip() if pd.notna(r.customer_name) and str(r.customer_name).strip() else short_cust_id(r.customer_id)
        top_rows.append(
            html.Tr(
                [
                    html.Td(html.B(disp_nama)),
                    html.Td(html.Span(lbl_s, className="chip", style={"background": col_s})),
                    html.Td(f"{int(r.frequency)}x pesan"),
                    html.Td(html.B(rp(r.monetary))),
                    html.Td(r.fav_produk),
                ]
            )
        )

    return html.Div(
        [
            kpis,
            saran,
            html.Div(
                [
                    html.Div(
                        [
                            html.H2(trend_title),
                            html.Div(trend_sub, className="desc"),
                            dcc.Graph(
                                figure=fig_trend,
                                config={"displayModeBar": False, "scrollZoom": True},
                                style={"height": "295px", "width": "100%"},
                            ),
                        ],
                        className="box",
                    ),
                    html.Div(
                        [
                            html.H2("Pembagian Kelompok Pelanggan"),
                            html.Div("Perbandingan jumlah pelanggan berdasarkan seringnya memesan & kunjungan terakhir", className="desc"),
                            dcc.Graph(
                                figure=fig_donut,
                                config={"displayModeBar": False},
                                style={"height": "295px", "width": "100%"},
                            ),
                        ],
                        className="box",
                    ),
                ],
                className="grid-2",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H2("Peta Kedekatan Pelanggan"),
                            html.Div("Makin ke atas = makin besar belanjanya; makin ke kanan = makin lama tidak order", className="desc"),
                            dcc.Graph(
                                figure=fig_map,
                                config={"displayModeBar": False},
                                style={"height": "285px", "width": "100%"},
                            ),
                        ],
                        className="box",
                    ),
                    html.Div(
                        [
                            html.H2("Kisaran Harga Favorit Pembeli"),
                            html.Div("Membantu menentukan harga paket atau promo yang paling pas di kantong pembeli", className="desc"),
                            dcc.Graph(
                                figure=fig_price,
                                config={"displayModeBar": False},
                                style={"height": "285px", "width": "100%"},
                            ),
                        ],
                        className="box",
                    ),
                ],
                className="grid-2",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H2("Panduan Aksi per Kelompok Pelanggan"),
                            html.Div("Saran promosi sederhana yang paling cocok untuk tiap kelompok pembeli", className="desc"),
                            *seg_cards,
                        ],
                        className="box",
                    ),
                    html.Div(
                        [
                            html.H2("5 Pelanggan dengan Belanja Terbesar"),
                            html.Div("Geser tabel ke samping jika dibuka dari layar HP", className="desc"),
                            html.Div(
                                html.Table(
                                    [
                                        html.Thead(html.Tr([html.Th("Pelanggan"), html.Th("Kelompok"), html.Th("Order"), html.Th("Total Belanja"), html.Th("Menu Favorit")])),
                                        html.Tbody(top_rows),
                                    ],
                                    className="tbl",
                                ),
                                className="tbl-scroll",
                            ),
                        ],
                        className="box",
                    ),
                ],
                className="grid-2",
            ),
        ]
    )


@dash_app.callback(
    Output("trigger-table-wrap", "children"),
    Input("filter-segmen-trigger", "value"),
)
def render_trigger_table(seg_val):
    b = load_bundle()
    triggers = b["triggers"]
    if triggers.empty:
        return html.Div("Belum ada daftar pelanggan yang perlu disapa.")

    df_f = triggers if (not seg_val or seg_val == "ALL") else triggers[triggers["segmen"] == seg_val]
    t_sorted = df_f.sort_values("tanggal_trigger").head(25)

    rows = []
    for idx, r in enumerate(t_sorted.itertuples()):
        lbl_s, col_s, _ = SEGMEN_UMKM.get(r.segmen, (r.segmen, MAROON, ""))
        alasan = TRIGGER_UMKM.get(r.jenis_trigger, r.jenis_trigger)
        rows.append(
            html.Tr(
                [
                    html.Td(html.B(short_cust_id(r.customer_id))),
                    html.Td(html.Span(lbl_s, className="chip", style={"background": col_s})),
                    html.Td(alasan),
                    html.Td(html.B(str(r.tanggal_trigger)), style={"whiteSpace": "nowrap"}),
                    html.Td(r.template_pesan, style={"color": MAROON, "lineHeight": "1.45", "minWidth": "230px"}),
                    html.Td(
                        dcc.Clipboard(
                            id=f"clip-trg-{idx}",
                            content=str(r.template_pesan),
                            title="Salin pesan ke clipboard",
                            className="copy-pill",
                            children="📋 Salin",
                        )
                    ),
                ]
            )
        )

    return html.Div(
        html.Table(
            [
                html.Thead(
                    html.Tr(
                        [
                            html.Th("Pelanggan"),
                            html.Th("Kelompok"),
                            html.Th("Alasan Disapa"),
                            html.Th("Tanggal Saran"),
                            html.Th("Contoh Pesan Siap Kirim"),
                            html.Th("Aksi"),
                        ]
                    )
                ),
                html.Tbody(rows),
            ],
            className="tbl",
        ),
        className="tbl-scroll",
    )


@dash_app.callback(
    Output("calc-var-uk", "options"),
    Output("calc-var-uk", "value"),
    Input("calc-produk", "value"),
)
def sync_varian_options(produk):
    b = load_bundle()
    price_ref = b["price_ref"]
    if price_ref.empty or not produk:
        return [], None
    sub = price_ref[price_ref["produk"] == produk]
    opts = [
        {"label": f"{r.varian} ({r.ukuran}) — {rp(r.harga_dasar)}", "value": f"{r.varian}|||{r.ukuran}"}
        for r in sub.itertuples()
    ]
    return opts, (opts[0]["value"] if opts else None)


@dash_app.callback(
    Output("calc-output-box", "children"),
    Input("calc-produk", "value"),
    Input("calc-var-uk", "value"),
    Input("calc-base", "value"),
    Input("calc-flavour", "value"),
    Input("calc-extra", "value"),
)
def calculate_estimate(produk, var_uk, base_name, flav_name, extra_str):
    b = load_bundle()
    price_ref = b["price_ref"]
    flavor_ref = b["flavor_ref"]
    orders = b["orders"]

    if price_ref.empty or not produk or not var_uk:
        return html.Div("Pilih spesifikasi kue di sebelah kiri.", className="box")

    varian, ukuran = var_uk.split("|||")
    row_p = price_ref[(price_ref["produk"] == produk) & (price_ref["varian"] == varian) & (price_ref["ukuran"] == ukuran)]
    if row_p.empty:
        return html.Div("Kombinasi produk tidak ditemukan di daftar harga.", className="box")

    base_price = int(row_p.iloc[0]["harga_dasar"])
    catatan_produk = str(row_p.iloc[0]["catatan"]) if pd.notna(row_p.iloc[0]["catatan"]) else ""
    is_non_cake = "dimsum" in str(produk).lower()

    add_base = 0
    add_flav = 0
    komposisi_txt = "-"
    catatan_rasa = []

    if not is_non_cake and not flavor_ref.empty:
        r_base = flavor_ref[(flavor_ref["jenis"] == "base") & (flavor_ref["rasa"] == base_name)]
        if not r_base.empty:
            add_base = int(r_base.iloc[0]["tambahan_harga"])
            if pd.notna(r_base.iloc[0]["catatan"]):
                catatan_rasa.append(str(r_base.iloc[0]["catatan"]))

        r_flav = flavor_ref[(flavor_ref["jenis"] == "flavour") & (flavor_ref["rasa"] == flav_name)]
        if not r_flav.empty:
            add_flav = int(r_flav.iloc[0]["tambahan_harga"])
            komposisi_txt = str(r_flav.iloc[0]["komposisi"])
            if pd.notna(r_flav.iloc[0]["catatan"]):
                catatan_rasa.append(str(r_flav.iloc[0]["catatan"]))

    parts = (extra_str or "0|0|Tanpa Topper").split("|")
    top_min, top_max, top_label = int(parts[0]), int(parts[1]), parts[2]

    subtotal_kue = base_price + add_base + add_flav
    total_min = subtotal_kue + top_min
    total_max = subtotal_kue + top_max

    if total_min == total_max:
        headline_price = rp(total_min)
        topper_disp = "Rp0"
        sub_range = "Harga pasti sesuai daftar harga dasar & rasa"
    else:
        headline_price = f"{rp(total_min)} – {rp(total_max)}"
        topper_disp = f"{rp(top_min)} – {rp(top_max)}"
        sub_range = f"Tergantung kerumitan {top_label.lower()} yang diminta pembeli"

    hist_note = "Dihitung langsung dari daftar harga terbaru di database Creamy Dreamy."
    if not orders.empty and {"produk", "ukuran", "harga_final"}.issubset(orders.columns):
        sim = orders[(orders["produk"] == produk) & (orders["ukuran"] == ukuran) & (orders["harga_final"] > 0)]
        if not sim.empty:
            hist_note = (
                f"Riwayat {len(sim)} pesanan {produk} ({ukuran}) sebelumnya tercatat di rentang "
                f"{rp(sim['harga_final'].min())} – {rp(sim['harga_final'].max())}."
            )

    notes_ui = []
    if catatan_produk:
        notes_ui.append(html.Li(f"Catatan produk: {catatan_produk}"))
    for cr in catatan_rasa:
        notes_ui.append(html.Li(f"Info harga rasa: {cr}"))

    spec_line = f"{produk} • {varian} ({ukuran})" + ("" if is_non_cake else f" • {base_name} / {flav_name}")
    quote_wa = (
        f"Halo Kak! Berikut perkiraan harga pesanan di Creamy Dreamy:\n"
        f"• Pesanan: {spec_line}\n"
        f"• Tambahan: {top_label}\n"
        f"• Estimasi Total: {headline_price}\n"
        f"Untuk konfirmasi desain & slot tanggal pengiriman, silakan balas pesan ini ya Kak 🎂"
    )

    return html.Div(
        [
            html.Div(
                [
                    html.Div("Perkiraan Harga Jual", style={"fontSize": "12.5px", "fontWeight": "700", "textTransform": "uppercase", "letterSpacing": ".05em"}),
                    html.Div(headline_price, className="big"),
                    html.Div(spec_line, className="sub"),
                    html.Div(sub_range, style={"fontSize": "12px", "marginTop": "6px", "opacity": "0.88"}),
                    dcc.Clipboard(
                        id="clip-quote-wa",
                        content=quote_wa,
                        className="copy-quote-btn",
                        children="📋 Salin Info Harga untuk WhatsApp Pembeli",
                    ),
                ],
                className="price-result",
            ),
            html.Div(
                [
                    html.H3("Rincian Perhitungan Harga", style={"margin": "0 0 8px", "fontSize": "14.5px"}),
                    html.Div([html.Span(f"Harga dasar ({produk} - {varian})"), html.B(rp(base_price))], className="breakdown-row"),
                    html.Div([html.Span(f"Base sponge ({base_name})"), html.B(rp(add_base) if not is_non_cake else "Rp0")], className="breakdown-row"),
                    html.Div([html.Span(f"Flavour ({flav_name})"), html.B(rp(add_flav) if not is_non_cake else "Rp0")], className="breakdown-row"),
                    html.Div([html.Span(f"Topper ({top_label})"), html.B(topper_disp)], className="breakdown-row"),
                    html.Div(
                        [html.Span("Total Perkiraan", style={"fontWeight": "800"}), html.B(headline_price, style={"color": CORAL, "fontSize": "14.5px"})],
                        style={"display": "flex", "justifyContent": "space-between", "gap": "12px", "paddingTop": "10px"},
                    ),
                    html.P(f"Komposisi: {komposisi_txt}", style={"margin": "12px 0 6px", "fontSize": "12px", "color": TEXT_MUTED}) if not is_non_cake else None,
                    html.P(hist_note, style={"margin": "6px 0", "fontSize": "12px", "color": TEXT_MUTED, "lineHeight": "1.5"}),
                    html.Ul(notes_ui, style={"margin": "8px 0 0", "paddingLeft": "18px", "fontSize": "12px", "color": MAROON}) if notes_ui else None,
                ],
                className="box",
                style={"marginTop": "14px"},
            ),
        ]
    )


# Vercel WSGI entrypoint
app = dash_app.server

if __name__ == "__main__":
    dash_app.run(debug=False, host="127.0.0.1", port=8051)