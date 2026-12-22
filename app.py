import json
import math
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

# =============================================================================
# CONFIGURATION DE LA PAGE
# =============================================================================
st.set_page_config(
    page_title="Deep-Sea Enablers — Investment Dashboard",
    page_icon="🌊",
    layout="wide",
)

DATA_DIR = Path("data")
CACHE_TTL_SECONDS = 900  # Actualisation automatique toutes les 15 minutes
PILLAR_COLORS = {
    "Robots & drones": "#00B4D8",
    "Capteurs & données": "#FFB703",
    "Infrastructures marines": "#2EC4B6",
    "Extraction minière (Mining)": "#F43F5E",
}
DEFENSE_TICKERS = ["KOG.OL", "SAAB-B.ST", "HO.PA"]
MINING_TICKERS = ["TMC", "OMEX", "GEM.OL"]
NORTH_AMERICA_TICKERS = ["OII", "TDY", "PNG.V", "TMC", "OMEX"]
JP_TICKERS = ["6701.T"]

# Régimes de marché pour stress-tests historiques (Onglet 2)
MARKET_REGIMES = [
    ("Choc Inflation & Hausse des taux (2022)", "2022-01-01", "2022-12-31"),
    ("Réarmement & Électrification (2023–2024)", "2023-01-01", "2024-12-31"),
    ("Correction / Choc droits de douane (Printemps 2025)", "2025-02-15", "2025-04-30"),
    ("Reprise & Cycle récent (depuis mai 2025)", "2025-05-01", "2030-01-01"),
]

# Goulets d'étranglement stratégiques européens
STRATEGIC_ZONES = [
    {
        "name": "1. Mer Baltique — Laboratoire européen de la défense sous-marine",
        "lat": 57.5,
        "lon": 19.5,
        "short_hover": "Fonds peu profonds (<100 m), forte densité de câbles et sabotages répétés : premier terrain d'expérimentation européen des drones de surveillance.",
        "why_critical": (
            "Mer quasi fermée et très peu profonde (55 m en moyenne), la Baltique concentre des liaisons vitales "
            "(câbles télécoms, interconnexions électriques comme EstLink, gazoducs) à proximité directe de zones "
            "de tensions géopolitiques. Les incidents et soupçons de sabotages répétés (traînage d'ancres, "
            "sectionnements de câbles depuis 2022–2025) ont démontré la vulnérabilité extrême d'actifs non surveillés."
        ),
        "future_role": (
            "La Baltique devient le **pilote industriel de l'OTAN et de l'UE** pour la protection des infrastructures "
            "sous-marines : déploiement permanent de réseaux de capteurs acoustiques fixes sur le fond, patrouilles "
            "de drones autonomes (AUV) et navires sans équipage (USV). C'est le premier débouché concret pour des "
            "acteurs comme *Saab*, *Kongsberg*, *Norbit* et *NKT*."
        ),
    },
    {
        "name": "2. Mer du Nord — Cœur énergétique et électrique de l'Europe",
        "lat": 56.0,
        "lon": 3.5,
        "short_hover": "Hub mondial de l'éolien offshore et des câbles HVDC (Norvège, UK, Danemark, Pays-Bas) : capex massif et maintenance robotisée sur 25 ans.",
        "why_critical": (
            "C'est la plus forte concentration mondiale d'infrastructures énergétiques en mer : parcs éoliens offshore "
            "géants, interconnexions haute tension (HVDC) reliant la Norvège, le Royaume-Uni, l'Allemagne, le Danemark "
            "et les Pays-Bas, ainsi que pipelines gaziers critiques (approvisionnement énergétique européen)."
        ),
        "future_role": (
            "L'Europe vise plus de **100 GW d'éolien offshore** dans ce bassin à l'horizon 2030–2040, avec des "
            "« îles énergétiques » artificielles et des projets de stockage de CO₂ sous-marin (CCS). Cela crée un "
            "carnet de commandes pluriannuel pour les câbliers (*Prysmian*, *Nexans*, *NKT*), les levés géotechniques "
            "(*Fugro*, *XOCEAN*) et la maintenance par ROV résidents (*DOF Group*, *Oceaneering*)."
        ),
    },
    {
        "name": "3. Manche & Pointe Bretagne — Porte transatlantique des données & Pôle tech français",
        "lat": 48.8,
        "lon": -4.5,
        "short_hover": "Point d'atterrage critique des câbles Europe–États-Unis + trafic maritime dense + cluster industriel français (Brest, Lorient).",
        "why_critical": (
            "Une part majeure du trafic internet et des flux financiers entre l'Europe et l'Amérique du Nord atterrit "
            "entre la Cornouailles britannique et la Bretagne (Penmarch, Lannion, Saint-Hilaire-de-Riez). La Manche "
            "est aussi l'un des détroits les plus fréquentés au monde (risque permanent de pêche au chalut et d'ancres "
            "sur des câbles posés par faible profondeur)."
        ),
        "future_role": (
            "Avec l'explosion des flux IA/cloud transatlantiques, de nouveaux câbles privés (Google, Meta, consortiums) "
            "renforcent ce corridor. Surtout, la Bretagne (Brest, Lorient) héberge le **cœur de la stratégie française "
            "de maîtrise des grands fonds marins** (jusqu'à 6 000 m), soutenant directement un écosystème de pointe "
            "(*Thales*, *Exail*, *Forssea Robotics*, *RTSYS*, *Seaber*, *Alcatel Submarine Networks*)."
        ),
    },
    {
        "name": "4. Détroit de Gibraltar — Goulet d'étranglement Europe–Afrique–Asie",
        "lat": 35.9,
        "lon": -5.6,
        "short_hover": "Passage obligatoire de 14 km de large concentrant les câbles Europe–Asie–Afrique : enjeu majeur de redondance et de cartographie.",
        "why_critical": (
            "Large de seulement 14 km à son point le plus étroit, avec des courants sous-marins violents et un relief "
            "accidenté, Gibraltar concentre des dizaines de câbles télécoms reliant l'Europe au Moyen-Orient, à l'Inde, "
            "à l'Asie et à l'Afrique de l'Ouest. Une rupture coordonnée ou un incident géologique dans ce goulet "
            "perturberait simultanément plusieurs continents."
        ),
        "future_role": (
            "L'enjeu de demain est double : **sécuriser et diversifier les routes** (nouvelles liaisons méditerranéennes "
            "et contournements autour de l'Afrique, avec Marseille comme hub majeur) et développer les futures "
            "**interconnexions électriques Europe–Afrique du Nord** (énergie solaire/éolienne). Cela exige une "
            "cartographie haute précision des reliefs profonds et des capteurs capables d'opérer dans de forts courants."
        ),
    },
]


# =============================================================================
# OUTILS GÉOMÉTRIQUES ZEE, FINANCIERS, VEILLE RSS & EXPORT FACTSHEET
# =============================================================================
def ensure_clockwise(coords: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = list(coords)
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    signed_area = sum(
        (pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1])
        for i in range(len(pts) - 1)
    )
    if signed_area > 0:
        pts.reverse()
    return pts


def make_eez_zone(lon: float, lat: float, r_lon: float, r_lat: float, n_pts: int = 24) -> list[tuple[float, float]]:
    angles = np.linspace(0, -2 * math.pi, n_pts, endpoint=True)
    pts = [
        (max(-179.0, min(179.0, lon + r_lon * math.cos(a))), lat + r_lat * math.sin(a))
        for a in angles
    ]
    return ensure_clockwise(pts)


def infer_currency(ticker: str) -> str:
    if ticker.endswith((".PA", ".AS", ".MI", ".DE")):
        return "EUR"
    if ticker.endswith(".OL"):
        return "NOK"
    if ticker.endswith(".ST"):
        return "SEK"
    if ticker.endswith(".CO"):
        return "DKK"
    if ticker.endswith(".T"):
        return "JPY"
    if ticker.endswith(".V") or ticker.endswith(".TO"):
        return "CAD"
    if ticker.endswith(".L"):
        return "GBP"
    return "USD"


def compute_exact_irr(cashflows: list[float]) -> float:
    def npv(rate: float) -> float:
        return sum(cf / ((1.0 + rate) ** t) for t, cf in enumerate(cashflows))

    low, high = -0.95, 5.0
    for _ in range(100):
        mid = (low + high) / 2.0
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def build_weight_matrix(stock_rets: pd.DataFrame, base_weights: pd.Series, rebal_freq: str) -> pd.DataFrame:
    """
    Construit la matrice de poids quotidiens selon la fréquence de rebalancement :
    - Quotidien : rebalancement implicite chaque jour sur les titres disponibles.
    - Trimestriel : dérive naturelle des poids au fil des séances, rebalancement au 1er jour de chaque trimestre
      (et lors de l'entrée d'un nouveau titre coté, ex. DOF Group en juin 2023).
    """
    avail = stock_rets.notna().astype(float)
    if rebal_freq.startswith("Quotidien"):
        w_matrix = avail.mul(base_weights, axis=1)
        row_sums = w_matrix.sum(axis=1).replace(0, np.nan)
        return w_matrix.div(row_sums, axis=0).fillna(0)

    # Rebalancement trimestriel réaliste avec dérive des positions
    cols = stock_rets.columns.tolist()
    bw = base_weights.reindex(cols).fillna(0).values
    rets_arr = stock_rets.values
    avail_arr = stock_rets.notna().values
    dates = stock_rets.index
    n_days, n_assets = rets_arr.shape

    w_out = np.zeros((n_days, n_assets), dtype=float)
    pos = np.zeros(n_assets, dtype=float)
    prev_quarter = None
    prev_avail_count = 0

    for i in range(n_days):
        curr_avail = avail_arr[i]
        curr_count = int(curr_avail.sum())
        if curr_count == 0:
            continue

        q_key = (dates[i].year, (dates[i].month - 1) // 3)
        need_rebal = (
            pos.sum() <= 0
            or q_key != prev_quarter
            or curr_count > prev_avail_count
        )
        if need_rebal:
            target = np.where(curr_avail, bw, 0.0)
            s = target.sum()
            if s > 0:
                total_val = pos.sum() if pos.sum() > 0 else 1.0
                pos = total_val * (target / s)
            prev_quarter = q_key
            prev_avail_count = curr_count

        total_val = pos.sum()
        if total_val > 0:
            w_out[i] = pos / total_val
            # Dérive des poids pour la séance suivante
            r_day = np.where(curr_avail, rets_arr[i], 0.0)
            pos = pos * (1.0 + r_day)

    return pd.DataFrame(w_out, index=dates, columns=cols)


def compute_relative_metrics(port_ret: pd.Series, bench_ret: pd.Series, rf_annual: float = 0.03) -> dict:
    """Calcule Bêta, Alpha (Jensen), Tracking Error, Information Ratio et Capture Ratios (mensuels)."""
    df = pd.concat([port_ret.rename("p"), bench_ret.rename("b")], axis=1).dropna()
    if len(df) < 20:
        return {}

    p, b = df["p"], df["b"]
    var_b = b.var()
    beta = p.cov(b) / var_b if var_b > 0 else 0.0

    m_p = compute_metrics_raw(p, rf_annual)
    m_b = compute_metrics_raw(b, rf_annual)
    alpha = (m_p["cagr"] - rf_annual) - beta * (m_b["cagr"] - rf_annual)

    active = p - b
    te = active.std() * np.sqrt(252)
    ir = (m_p["cagr"] - m_b["cagr"]) / te if te > 0 else 0.0

    # Capture Ratios basés sur les rendements mensuels composés
    ym = [df.index.year, df.index.month]
    p_m = (1 + p).groupby(ym).prod() - 1
    b_m = (1 + b).groupby(ym).prod() - 1

    up_mask = b_m > 0
    down_mask = b_m < 0
    up_cap = (p_m[up_mask].mean() / b_m[up_mask].mean()) * 100 if up_mask.any() and b_m[up_mask].mean() != 0 else np.nan
    down_cap = (p_m[down_mask].mean() / b_m[down_mask].mean()) * 100 if down_mask.any() and b_m[down_mask].mean() != 0 else np.nan

    return {
        "Bêta": f"{beta:.2f}",
        "Alpha annualisé (Jensen)": f"{alpha:+.1%}",
        "Tracking Error (Ann.)": f"{te:.1%}",
        "Ratio d'Information": f"{ir:+.2f}",
        "Upside Capture": f"{up_cap:.0f} %" if not pd.isna(up_cap) else "N/A",
        "Downside Capture": f"{down_cap:.0f} %" if not pd.isna(down_cap) else "N/A",
    }


@st.cache_data(ttl=3600)
def fetch_live_news(max_items: int = 6) -> list[dict]:
    query = '"câbles sous-marins" OR "grands fonds marins" OR "Seabed 2030" OR "Exail" OR "Prysmian" OR "Nexans"'
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=fr&gl=FR&ceid=FR:fr"
    try:
        resp = requests.get(url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        items = []
        for item in root.findall(".//item")[:max_items]:
            raw_title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            source = (item.findtext("source") or "").strip()
            title = raw_title.rsplit(" - ", 1)[0] if " - " in raw_title else raw_title
            try:
                dt_str = parsedate_to_datetime(pub_raw).strftime("%d/%m/%Y")
            except Exception:
                dt_str = pub_raw[:16]
            items.append({"title": title, "link": link, "date": dt_str, "source": source})
        return items
    except Exception:
        return []


def build_factsheet_html(
    index_label: str,
    period_label: str,
    weighting: str,
    rebal_freq: str,
    ter_pct: float,
    sync_ts: str,
    active_filters: list[str],
    metrics_df: pd.DataFrame,
    rel_df: pd.DataFrame,
    attr_df: pd.DataFrame,
    core_choice: str,
    sat_weight_pct: int,
    m_core: dict,
    m_combo: dict,
) -> str:
    css = """
    <style>
      body { font-family: 'Segoe UI', Arial, sans-serif; color: #0F172A; max-width: 900px; margin: 24px auto; padding: 0 20px; line-height: 1.45; }
      header { border-bottom: 3px solid #0B132B; padding-bottom: 12px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: flex-end; }
      h1 { margin: 0; font-size: 22px; color: #0B132B; }
      .sub { font-size: 12px; color: #475569; margin-top: 4px; }
      .badge { background: #E0F2FE; color: #0369A1; padding: 4px 10px; border-radius: 4px; font-size: 11px; font-weight: 600; }
      h2 { font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #0B132B; border-left: 4px solid #00B4D8; padding-left: 8px; margin-top: 22px; }
      .thesis { background: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px 14px; border-radius: 6px; font-size: 13px; }
      table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }
      th { background: #0B132B; color: white; text-align: left; padding: 7px 8px; }
      td { border-bottom: 1px solid #E2E8F0; padding: 6px 8px; }
      tr:nth-child(even) { background: #F8FAFC; }
      .delta-row { font-weight: 600; background: #E0F2FE !important; color: #0369A1; }
      .footer { margin-top: 26px; font-size: 10.5px; color: #64748B; border-top: 1px solid #CBD5E1; padding-top: 10px; }
      @media print { body { margin: 0; } }
    </style>
    """
    filters_str = " | ".join(active_filters) if active_filters else "Univers complet"
    fee_str = f"Net de frais ({ter_pct:.2f} %/an)" if ter_pct > 0 else "Brut de frais (0,00 %)"

    metrics_html = metrics_df.to_html(border=0)
    rel_html = rel_df.to_html(border=0) if not rel_df.empty else ""

    core_pct = 100 - sat_weight_pct
    cs_html = f"""
    <table>
      <thead>
        <tr>
          <th>Allocation testée (Base 100 % EUR)</th>
          <th>Perf. Cumulée</th>
          <th>CAGR (Annualisé)</th>
          <th>Volatilité (Ann.)</th>
          <th>Ratio de Sharpe</th>
          <th>Max Drawdown</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>100 % {core_choice}</td>
          <td>{m_core['total_ret']:.1%}</td>
          <td>{m_core['cagr']:.1%}</td>
          <td>{m_core['vol']:.1%}</td>
          <td>{m_core['sharpe']:.2f}</td>
          <td>{m_core['max_dd']:.1%}</td>
        </tr>
        <tr>
          <td><b>{core_pct} % {core_choice} + {sat_weight_pct} % {index_label}</b></td>
          <td><b>{m_combo['total_ret']:.1%}</b></td>
          <td><b>{m_combo['cagr']:.1%}</b></td>
          <td><b>{m_combo['vol']:.1%}</b></td>
          <td><b>{m_combo['sharpe']:.2f}</b></td>
          <td><b>{m_combo['max_dd']:.1%}</b></td>
        </tr>
        <tr class="delta-row">
          <td>Impact de la poche satellite (Delta vs 100 % Core)</td>
          <td>{(m_combo['total_ret'] - m_core['total_ret'])*100:+.1f} pts</td>
          <td>{(m_combo['cagr'] - m_core['cagr'])*100:+.2f} pts</td>
          <td>{(m_combo['vol'] - m_core['vol'])*100:+.2f} pts</td>
          <td>{(m_combo['sharpe'] - m_core['sharpe']):+.2f}</td>
          <td>{(m_combo['max_dd'] - m_core['max_dd'])*100:+.2f} pts</td>
        </tr>
      </tbody>
    </table>
    """

    comp_cols = ["company_name", "ticker_yf", "pillar", "country", "Poids moyen (%)", "Perf. titre EUR (%)", "Contribution (pts %)"]
    comp_view = attr_df[comp_cols].copy()
    comp_view["Poids moyen (%)"] = comp_view["Poids moyen (%)"].map(lambda x: f"{x:.1f}%")
    comp_view["Perf. titre EUR (%)"] = comp_view["Perf. titre EUR (%)"].map(lambda x: f"{x:+.1f}%")
    comp_view["Contribution (pts %)"] = comp_view["Contribution (pts %)"].map(lambda x: f"{x:+.1f} pts")
    comp_view.columns = ["Entreprise", "Ticker", "Pilier", "Pays", "Poids moyen", "Perf. EUR", "Contribution"]
    comp_html = comp_view.to_html(index=False, border=0)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8"><title>Factsheet — {index_label}</title>{css}</head>
<body>
  <header>
    <div>
      <h1>{index_label} — Factsheet Thématique</h1>
      <div class="sub">Horizon : <b>{period_label}</b> | Pondération : <b>{weighting}</b> | Rebalancement : <b>{rebal_freq}</b> | <b>{fee_str}</b></div>
      <div class="sub">Filtres actifs : {filters_str}</div>
    </div>
    <div class="badge">Synchronisé le {sync_ts}</div>
  </header>

  <div class="thesis">
    <b>Thèse d'investissement :</b> Avec seulement <b>28,7 %</b> des fonds marins cartographiés (Seabed 2030) et plus de <b>99 %</b>
    du trafic internet intercontinental transitant par 607 systèmes de câbles sous-marins, la stratégie cible par défaut les
    <b>« Enablers »</b> (robotique autonome AUV/ROV, capteurs/cartographie, défense sous-marine et câbles HVDC/télécoms),
    avec un filtre d'exclusion ESG activable sur les acteurs d'extraction minière sous-marine.
  </div>

  <h2>1. Statistiques Risque / Rendement (Base 100 % EUR, Rf = 3 %)</h2>
  {metrics_html}

  <h2>2. Mesures relatives institutionnelles (Alpha, Bêta & Ratios de Capture)</h2>
  {rel_html}

  <h2>3. Simulation d'Allocation Core + Satellite ({core_pct} % {core_choice} / {sat_weight_pct} % Satellite)</h2>
  {cs_html}

  <h2>4. Composition & Attribution de Performance Brute en EUR (Méthode Carino)</h2>
  {comp_html}

  <div class="footer">
    <b>Méthodologie & Avertissement :</b> Données de marché et taux de change historiques issus de Yahoo Finance (cours ajustés des dividendes, convertis quotidiennement en EUR).
    Document généré à des fins d'analyse et de recherche académique/professionnelle ; les performances passées ne préjugent pas des performances futures.
  </div>
</body>
</html>"""


EEZ_POLYGONS = {
    "Europe": [
        {
            "label": "ZEE Europe — Atlantique, Mer du Nord & Mer de Norvège",
            "coords": ensure_clockwise([
                (-6.0, 35.8), (-12.5, 36.5), (-13.0, 42.5), (-9.5, 46.5),
                (-14.5, 50.5), (-14.5, 56.0), (-9.0, 61.5), (0.0, 65.5),
                (8.0, 69.5), (20.0, 72.5), (30.5, 71.0), (28.0, 70.0),
                (18.0, 69.0), (10.0, 63.5), (5.0, 60.0), (8.0, 58.0),
                (11.0, 57.5), (8.5, 55.5), (4.5, 52.5), (1.5, 51.0),
                (-4.5, 48.4), (-1.5, 43.5), (-9.0, 43.0), (-9.0, 37.0), (-6.0, 35.8),
            ]),
        },
        {
            "label": "ZEE Europe — Mer Baltique",
            "coords": ensure_clockwise([
                (10.5, 54.5), (12.5, 56.0), (16.5, 56.5), (19.0, 59.5),
                (21.0, 63.5), (24.5, 65.5), (21.5, 61.0), (24.5, 59.8),
                (23.5, 57.5), (20.5, 54.8), (14.5, 54.0), (10.5, 54.5),
            ]),
        },
        {
            "label": "ZEE Europe — Méditerranée (France, Espagne, Italie, Grèce)",
            "coords": ensure_clockwise([
                (-5.5, 36.0), (-1.0, 37.5), (3.0, 41.5), (5.5, 43.2),
                (9.0, 44.3), (12.5, 42.0), (15.5, 38.0), (18.5, 40.0),
                (20.0, 39.5), (23.0, 36.5), (26.0, 35.5), (22.0, 34.5),
                (15.0, 35.5), (10.5, 37.5), (6.0, 38.0), (0.5, 36.5), (-5.5, 36.0),
            ]),
        },
        {"label": "ZEE France (Outre-mer) — Guadeloupe & Martinique (Antilles)", "coords": make_eez_zone(-61.2, 15.4, 3.2, 2.8)},
        {"label": "ZEE France (Outre-mer) — Guyane française", "coords": make_eez_zone(-52.5, 5.8, 3.0, 2.8)},
        {"label": "ZEE France (Outre-mer) — La Réunion & Îles Éparses (Océan Indien)", "coords": make_eez_zone(55.5, -21.1, 3.6, 3.3)},
        {"label": "ZEE France (Outre-mer) — Mayotte (Canal du Mozambique)", "coords": make_eez_zone(45.2, -12.8, 2.5, 2.5)},
        {"label": "ZEE France (Outre-mer) — Terres Australes (Kerguelen & Crozet)", "coords": make_eez_zone(69.5, -49.3, 5.5, 3.8)},
        {"label": "ZEE France (Outre-mer) — Nouvelle-Calédonie (~1,4 M km²)", "coords": make_eez_zone(165.5, -21.3, 5.5, 4.2)},
        {"label": "ZEE France (Outre-mer) — Polynésie française (~4,8 M km²)", "coords": make_eez_zone(-146.0, -17.5, 11.5, 8.0)},
        {"label": "ZEE Portugal / Espagne — Açores, Madère & Canaries", "coords": make_eez_zone(-22.0, 34.0, 9.0, 6.5)},
    ],
    "États-Unis": [
        {
            "label": "ZEE États-Unis — Côte Est Atlantique & Golfe du Mexique",
            "coords": ensure_clockwise([
                (-67.0, 44.5), (-65.5, 41.0), (-69.5, 37.0), (-73.0, 32.0),
                (-76.5, 25.0), (-82.5, 23.5), (-90.0, 25.5), (-96.5, 26.0),
                (-97.2, 26.0), (-95.0, 29.5), (-89.0, 29.5), (-83.0, 29.5),
                (-80.2, 25.8), (-81.0, 31.5), (-75.5, 35.2), (-74.0, 40.5),
                (-70.0, 42.0), (-67.0, 44.5),
            ]),
        },
        {
            "label": "ZEE États-Unis — Côte Ouest Pacifique",
            "coords": ensure_clockwise([
                (-124.7, 48.4), (-129.0, 48.0), (-129.0, 42.0), (-127.0, 36.0),
                (-122.0, 31.5), (-117.1, 32.5), (-120.5, 34.5), (-122.5, 37.8),
                (-124.4, 40.5), (-124.1, 46.2), (-124.7, 48.4),
            ]),
        },
        {"label": "ZEE États-Unis — Hawaï (Pacifique)", "coords": make_eez_zone(-157.5, 20.5, 7.0, 4.2)},
        {"label": "ZEE États-Unis — Alaska (Golfe d'Alaska & Mer de Béring)", "coords": make_eez_zone(-156.0, 58.0, 14.0, 5.5)},
    ],
    "Chine": [
        {
            "label": "ZEE Chine — Mer Jaune, Mer de Chine orientale & Mer de Chine méridionale (~0,88 M km² CNUDM + zones contestées)",
            "coords": ensure_clockwise([
                (121.0, 40.5), (124.2, 39.8), (124.0, 36.0), (125.0, 32.0),
                (126.2, 29.0), (123.5, 25.5), (120.5, 23.5), (118.0, 20.5),
                (113.5, 17.8), (109.5, 17.0), (107.8, 19.8), (108.5, 21.5),
                (111.0, 21.5), (114.2, 22.3), (117.5, 23.8), (119.8, 26.0),
                (121.8, 30.0), (120.2, 35.5), (122.5, 37.4), (119.5, 37.5),
                (118.0, 39.0), (121.0, 40.5),
            ]),
        },
    ],
}

COMPANY_PROFILES = {
    "KOG.OL": {
        "founded": "1814 (Kongsberg Våpenfabrikk, État norvégien)",
        "activity": "Technologie maritime, systèmes autonomes, défense et aérospatiale.",
        "deep_sea_role": "Référence mondiale des drones sous-marins autonomes profonds (gamme AUV HUGIN capables de descendre à 6 000 m), sonars multifaisceaux et cartographie des fonds.",
        "outlook": "Carnet de commandes record porté par la surveillance des infrastructures critiques (câbles, gazoducs) et la modernisation navale européenne.",
    },
    "OII": {
        "founded": "1964 (fusion de sociétés de plongée offshore — Lad Handelman, Mike Hughes, Johnny Johnson)",
        "activity": "Robotique offshore, services subsea et ingénierie pour environnements extrêmes.",
        "deep_sea_role": "Plus grande flotte mondiale de ROV de travail (robots téléopérés) utilisés pour l'inspection, la maintenance et la réparation d'infrastructures sous-marines.",
        "outlook": "Amélioration des taux journaliers des flottes ROV et diversification progressive de l'offshore pétrolier vers l'éolien en mer et la défense.",
    },
    "SAAB-B.ST": {
        "founded": "1937 en Suède (Svenska Aeroplan AB, soutenue par la famille Wallenberg)",
        "activity": "Défense, aéronautique, systèmes navals et robotique sous-marine.",
        "deep_sea_role": "Propriétaire de Saab Seaeye, l'un des leaders mondiaux des ROV électriques d'inspection et de déminage/surveillance des fonds marins.",
        "outlook": "Visibilité pluriannuelle très forte grâce aux budgets de défense européens et à la protection des câbles en mer Baltique et mer du Nord.",
    },
    "EXA.PA": {
        "founded": "1990 (Groupe Gorgé, fondé par Jean-Pierre Gorgé) — fusion ECA Group + iXblue en 2022",
        "activity": "Robotique autonome (maritime/terrestre), navigation inertielle et photonique.",
        "deep_sea_role": "Acteur français clé des drones sous-marins (AUV), sonars de cartographie et centrales inertielles ultra-précises (indispensables sans GPS sous l'eau).",
        "outlook": "Forte montée en puissance attendue des marges avec les contrats de lutte anti-mines (Belgique/Pays-Bas, France) et la surveillance des grands fonds.",
    },
    "DOFG.OL": {
        "founded": "1981 en Norvège (District Offshore, famille Møgster)",
        "activity": "Armateur de navires spécialisés subsea et opérations offshore intégrées.",
        "deep_sea_role": "Opère une flotte moderne de navires d'intervention équipés de ROV pour installer, inspecter et entretenir câbles et infrastructures en eaux profondes.",
        "outlook": "Forte génération de cash-flow portée par la pénurie mondiale de navires subsea et l'allongement de la durée des contrats.",
    },
    "FUR.AS": {
        "founded": "1962 aux Pays-Bas par Kornelis « Kees » Joustra",
        "activity": "Pure player mondial des données géospatiales (Geo-data) marines et terrestres.",
        "deep_sea_role": "Cartographie haute résolution des fonds marins, études géotechniques préalables à la pose de câbles et de parcs éoliens offshore, navires sans équipage (USV).",
        "outlook": "Bénéficiaire direct du retard mondial de cartographie (Seabed 2030) et de la transition vers des levés robotisés à plus forte marge.",
    },
    "NORBT.OL": {
        "founded": "1995 à Trondheim (Norvège) par Steffen Kirknes et Per Jørgen Weisethaunet",
        "activity": "Technologies sur mesure en électronique, connectivité et acoustique marine.",
        "deep_sea_role": "Sa division Oceans conçoit des sonars multifaisceaux compacts et haute précision montés sur drones (USV/AUV) pour cartographier les fonds marins.",
        "outlook": "Croissance organique rapide et rentable tirée par l'adoption de sonars légers pour l'inspection d'infrastructures et la sécurité maritime.",
    },
    "HO.PA": {
        "founded": "Origine 1893 (Thomson-Houston), devenue Thales en 2000",
        "activity": "Aérospatial, défense, cybersécurité et systèmes navals.",
        "deep_sea_role": "Leader mondial des sonars sous-marins (détection, guerre des mines autonome) et des systèmes de surveillance acoustique des grands fonds.",
        "outlook": "Croissance régulière soutenue par les programmes de souveraineté maritime européens (dont la stratégie française de maîtrise des fonds marins).",
    },
    "TDY": {
        "founded": "1960 aux États-Unis par Henry Singleton et George Kozmetsky",
        "activity": "Instrumentation scientifique, imagerie numérique, capteurs et électronique.",
        "deep_sea_role": "Via Teledyne Marine, guichet unique mondial de capteurs océanographiques, sonars bathymétriques, connecteurs haute pression et planeurs sous-marins (gliders).",
        "outlook": "Profil résilient à marges élevées, porté par la demande récurrente en capteurs environnementaux, défense navale et océanographie.",
    },
    "TGS.OL": {
        "founded": "1981 (Tomlinson Geophysical Services)",
        "activity": "Données géophysiques et imagerie sismique du sous-sol marin.",
        "deep_sea_role": "Possède l'une des plus grandes bibliothèques mondiales de données du sous-sol océanique (nodes de fond de mer), utilisée en énergie offshore et stockage CO2 (CCS).",
        "outlook": "Consolidation du secteur (fusion avec PGS) améliorant le pricing power, mais exposition encore majoritaire au cycle pétrolier offshore.",
    },
    "PNG.V": {
        "founded": "2012 au Canada par Karl Kenny (St. John's, Terre-Neuve)",
        "activity": "Pure player de la technologie sous-marine : sonars haute résolution, batteries subsea et robotique.",
        "deep_sea_role": "Leader du **sonar à ouverture synthétique (SAS)**, qui cartographie les fonds marins avec une résolution jusqu'à 10x supérieure aux sonars classiques, et fournisseur clé de batteries haute pression pour AUV (ex. Anduril, marines OTAN).",
        "outlook": "Très forte croissance portée par l'équipement massif des nouvelles flottes de drones sous-marins autonomes (défense et cartographie Seabed 2030).",
    },
    "HEXA-B.ST": {
        "founded": "1992 en Suède (consolidation de leaders de la métrologie et géomatique, dont Leica Geosystems)",
        "activity": "Solutions de mesure de précision, capteurs géospatiaux, jumeaux numériques et autonomie.",
        "deep_sea_role": "Via **Leica Geosystems**, référence mondiale du **LiDAR bathymétrique aéroporté**, permettant de cartographier rapidement les zones côtières peu profondes (inaccessibles aux gros navires) et de modéliser les fonds en 3D.",
        "outlook": "Profil de croissance régulière à fortes marges logicielles, soutenu par la digitalisation des infrastructures maritimes et côtières.",
    },
    "PRY.MI": {
        "founded": "Origine 1872 (division câbles de Pirelli, par Giovanni Battista Pirelli) — Prysmian en 2005",
        "activity": "N°1 mondial des câbles d'énergie et de télécommunications.",
        "deep_sea_role": "Fabrication et pose (flotte de navires câbliers dédiés) de câbles sous-marins haute tension (HVDC) reliant parcs offshore et réseaux électriques.",
        "outlook": "Visibilité exceptionnelle avec un carnet de commandes multi-milliards sur 5 à 10 ans grâce à l'électrification et aux interconnexions européennes.",
    },
    "NEX.PA": {
        "founded": "2000 (scission de la branche câbles d'Alcatel ; racines industrielles dès 1897)",
        "activity": "Pure player de l'électrification : câbles haute tension, distribution et offshore.",
        "deep_sea_role": "Conception, fabrication et pose de câbles sous-marins HVDC (interconnexions internationales et raccordement de parcs éoliens en mer).",
        "outlook": "Recentré sur les segments les plus rentables (haute tension subsea), avec une forte amélioration attendue de l'EBITDA et du free cash-flow.",
    },
    "NKT.CO": {
        "founded": "1891 au Danemark par Hans Peter Prior (Nordiske Kabel- og Traadfabriker)",
        "activity": "Câbles électriques haute et moyenne tension, solutions de raccordement.",
        "deep_sea_role": "Acteur européen majeur des câbles sous-marins haute tension en mer du Nord et mer Baltique, avec des investissements massifs dans de nouvelles usines.",
        "outlook": "Carnet de commandes historique offrant une visibilité élevée jusqu'à la fin de la décennie, soutenu par les objectifs européens d'éolien offshore.",
    },
    "ORSTED.CO": {
        "founded": "1972 (État danois — ex-DONG Energy, pivotée 100 % renouvelables en 2017)",
        "activity": "Développeur et opérateur mondial d'énergie éolienne offshore.",
        "deep_sea_role": "Maître d'ouvrage clé des parcs éoliens en mer et des fondations/câbles associés, principal donneur d'ordre pour l'écosystème subsea européen.",
        "outlook": "Phase de redressement et de discipline financière après la hausse des taux ; recentrage sur les projets offshore européens les plus rentables.",
    },
    "6701.T": {
        "founded": "1899 au Japon par Kunihiko Iwadare (Nippon Electric Company)",
        "activity": "Services IT, infrastructures télécoms, réseaux et défense.",
        "deep_sea_role": "L'un des 3 grands fournisseurs mondiaux de systèmes de câbles sous-marins télécoms en fibre optique (avec SubCom et Alcatel Submarine Networks).",
        "outlook": "Porté par l'explosion du trafic IA/cloud intercontinental nécessitant de nouveaux câbles transpacifiques et transatlantiques.",
    },
    "TMC": {
        "founded": "2011 au Canada (DeepGreen Metals, fondée par Gerard Barron — cotée au NASDAQ en 2021)",
        "activity": "Pure player de l'extraction minière en eaux profondes (Deep-Sea Mining).",
        "deep_sea_role": "Développe la collecte de nodules polymétalliques (nickel, cobalt, cuivre, manganèse) dans la zone Clarion-Clipperton (Pacifique, ~4 000 m de profondeur) en partenariat avec Allseas.",
        "outlook": "Profil binaire et très volatil : dépend entièrement des autorisations réglementaires (ISA / NOAA) et fait face à une forte opposition ESG (exclu par défaut de notre thèse).",
    },
    "OMEX": {
        "founded": "1994 aux États-Unis (Tampa, Floride)",
        "activity": "Exploration et développement de ressources minérales sous-marines.",
        "deep_sea_role": "Identifie et développe des projets de phosphates sous-marins et de nodules polymétalliques (notamment dans le Pacifique).",
        "outlook": "Micro-cap hautement spéculative, sans revenus industriels récurrents, très sensible aux litiges réglementaires et aux levées de fonds (exclue par défaut par notre filtre ESG).",
    },
    "GEM.OL": {
        "founded": "2020 à Oslo (Norvège)",
        "activity": "Exploration minière offshore de minéraux critiques et terres rares.",
        "deep_sea_role": "Cible les sulfures massifs et croûtes riches en métaux sur le plateau continental norvégien.",
        "outlook": "Société très early-stage et illiquide, directement exposée aux reports politiques des licences minières en Norvège (exclue par défaut par notre filtre ESG).",
    },
}


# =============================================================================
# CHARGEMENT DES DONNÉES (100 % CONVERTI EN EUR AU FX HISTORIQUE QUOTIDIEN)
# =============================================================================
@st.cache_data
def load_static_data():
    listed = pd.read_csv(DATA_DIR / "listed_universe.csv", sep=";")
    ecosystem = pd.read_csv(DATA_DIR / "european_ecosystem.csv", sep=";")
    with open(DATA_DIR / "simulator_params.json", encoding="utf-8") as f:
        sim_params = json.load(f)
    return listed, ecosystem, sim_params


@st.cache_data
def load_cables_coords():
    path = DATA_DIR / "cables.geojson"
    if not path.exists():
        return [], [], []
    with open(path, encoding="utf-8") as f:
        geo = json.load(f)

    lons, lats, names = [], [], []
    for feature in geo.get("features", []):
        cable_name = (feature.get("properties") or {}).get("name", "Câble sous-marin")
        geom = feature.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        lines = coords if gtype == "MultiLineString" else [coords] if gtype == "LineString" else []
        for line in lines:
            step = 2 if len(line) > 30 else 1
            for pt in line[::step]:
                lons.append(pt[0])
                lats.append(pt[1])
                names.append(cable_name)
            lons.append(None)
            lats.append(None)
            names.append(None)
    return lons, lats, names


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def fetch_spot_fx_to_eur(currency: str) -> tuple[float, bool]:
    cur = (currency or "EUR").upper()
    if cur == "EUR":
        return 1.0, True
    fallback_fx = {
        "USD": 1.08, "CAD": 1.48, "NOK": 11.6, "SEK": 11.4,
        "DKK": 7.46, "JPY": 165.0, "GBP": 0.85, "CHF": 0.94,
    }
    try:
        hist = yf.Ticker(f"EUR{cur}=X").history(period="5d")["Close"].dropna()
        if not hist.empty:
            return float(hist.iloc[-1]), True
    except Exception:
        pass
    return fallback_fx.get(cur, 1.0), False


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def fetch_prices_in_eur(tickers: list[str], period: str) -> tuple[pd.DataFrame, str]:
    non_eur_curs = sorted({infer_currency(tk) for tk in tickers if infer_currency(tk) != "EUR"})
    fx_tickers = [f"EUR{cur}=X" for cur in non_eur_curs]

    raw = yf.download(tickers + fx_tickers, period=period, auto_adjust=True, progress=False)
    prices_all = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw
    if isinstance(prices_all, pd.Series):
        prices_all = prices_all.to_frame(name=tickers[0])
    prices_all = prices_all.dropna(how="all")

    eur_prices = pd.DataFrame(index=prices_all.index)
    for tk in tickers:
        if tk not in prices_all.columns:
            continue
        cur = infer_currency(tk)
        if cur == "EUR":
            eur_prices[tk] = prices_all[tk]
        else:
            fx_col = f"EUR{cur}=X"
            if fx_col in prices_all.columns and prices_all[fx_col].notna().any():
                fx_series = prices_all[fx_col].ffill().bfill()
                eur_prices[tk] = prices_all[tk] / fx_series
            else:
                fx_spot, _ = fetch_spot_fx_to_eur(cur)
                eur_prices[tk] = prices_all[tk] / fx_spot

    ts = datetime.now().strftime("%d/%m/%Y à %H:%M")
    return eur_prices.dropna(how="all"), ts


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def fetch_market_caps_eur(tickers: list[str]) -> pd.Series:
    caps = {}
    for tk in tickers:
        try:
            info = yf.Ticker(tk).info or {}
            mcap = info.get("marketCap")
            cur = info.get("currency", infer_currency(tk))
            if mcap and mcap > 0:
                fx_rate, _ = fetch_spot_fx_to_eur(cur)
                caps[tk] = mcap / fx_rate
        except Exception:
            pass
    s = pd.Series(caps, dtype=float)
    if not s.empty:
        med = s.median()
        for tk in tickers:
            if tk not in s:
                s[tk] = med
    return s


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def fetch_company_fundamentals(ticker: str) -> dict:
    try:
        info = yf.Ticker(ticker).info or {}
        cur = info.get("currency") or infer_currency(ticker)
        fx_rate, fx_live = fetch_spot_fx_to_eur(cur)

        price_local = info.get("currentPrice") or info.get("regularMarketPrice")
        target_local = info.get("targetMeanPrice")
        mcap_local = info.get("marketCap")

        return {
            "currency_local": cur,
            "fx_rate": fx_rate,
            "fx_live": fx_live,
            "price_local": price_local,
            "price_eur": price_local / fx_rate if price_local else None,
            "target_local": target_local,
            "target_eur": target_local / fx_rate if target_local else None,
            "market_cap_local": mcap_local,
            "market_cap_eur": mcap_local / fx_rate if mcap_local else None,
            "forward_pe": info.get("forwardPE"),
            "rev_growth": info.get("revenueGrowth"),
            "earn_growth": info.get("earningsGrowth"),
            "ebitda_margin": info.get("ebitdaMargins"),
            "recommendation": info.get("recommendationKey"),
            "analysts": info.get("numberOfAnalystOpinions"),
            "website": info.get("website"),
            "updated_at": datetime.now().strftime("%d/%m/%Y à %H:%M"),
        }
    except Exception:
        return {}


def fmt_mcap_eur(val):
    if not val or pd.isna(val):
        return "N/A"
    if val >= 1e9:
        return f"{val / 1e9:.1f} Md €"
    return f"{val / 1e6:.0f} M €"


def fmt_pct(val):
    if val is None or pd.isna(val):
        return "N/A"
    return f"{val:+.1%}"


def compute_metrics_raw(returns: pd.Series, rf_annual: float = 0.03) -> dict:
    r = returns.dropna()
    if r.empty:
        return {"total_ret": 0.0, "cagr": 0.0, "vol": 0.0, "sharpe": 0.0, "max_dd": 0.0}
    cum = (1 + r).cumprod()
    n_years = len(r) / 252
    total_ret = cum.iloc[-1] - 1
    cagr = (1 + total_ret) ** (1 / n_years) - 1 if n_years > 0 else 0.0
    vol = r.std() * np.sqrt(252)
    sharpe = (cagr - rf_annual) / vol if vol > 0 else 0.0
    max_dd = (cum / cum.cummax() - 1).min()
    return {"total_ret": total_ret, "cagr": cagr, "vol": vol, "sharpe": sharpe, "max_dd": max_dd}


def compute_metrics(returns: pd.Series, rf_annual: float = 0.03) -> dict:
    m = compute_metrics_raw(returns, rf_annual)
    return {
        "Perf. Cumulée (EUR)": f"{m['total_ret']:.1%}",
        "CAGR (Annualisé)": f"{m['cagr']:.1%}",
        "Volatilité (Ann.)": f"{m['vol']:.1%}",
        "Ratio de Sharpe": f"{m['sharpe']:.2f}",
        "Max Drawdown": f"{m['max_dd']:.1%}",
    }


def compute_carino_attribution(stock_rets: pd.DataFrame, w_matrix: pd.DataFrame, port_ret: pd.Series) -> pd.Series:
    daily_contrib = stock_rets.fillna(0) * w_matrix
    r_p = port_ret.fillna(0)
    total_ret = (1 + r_p).prod() - 1
    k_t = np.where(np.abs(r_p) > 1e-8, np.log1p(r_p) / r_p, 1.0)
    K = np.log1p(total_ret) / total_ret if abs(total_ret) > 1e-8 else 1.0
    linked_contrib = daily_contrib.mul(k_t / K, axis=0)
    return linked_contrib.sum()


listed_df, ecosystem_df, sim_params = load_static_data()

# =============================================================================
# EN-TÊTE PRINCIPAL + BOUTON D'ACTUALISATION LIVE
# =============================================================================
head_l, head_r = st.columns([4, 1.2])
with head_l:
    st.title("🌊 Deep-Sea Enablers — Thèse d'Investissement & Marchés Privés")
    st.caption(
        "Robotique, cartographie Seabed 2030, défense sous-marine et infrastructures | "
        "Filtre ESG Deep-Sea Mining activable | Base 100 % EUR (cours & FX historiques live Yahoo Finance)"
    )
with head_r:
    st.write("")
    if st.button("🔄 Actualiser les données live", use_container_width=True, help="Force le téléchargement des derniers cours, taux de change spot et actualités."):
        st.cache_data.clear()
        st.rerun()

tab0, tab1, tab2, tab3 = st.tabs([
    "⚡ 0. Synthèse (60 sec)",
    "🗺️ 1. Thèse, Création de Valeur & Carte",
    "📈 2. Indice Coté (EUR), Risque & Fiches",
    "🏛️ 3. Écosystème Européen & Private Markets",
])

# =============================================================================
# ONGLET 0 : SYNTHÈSE EXÉCUTIVE (60 SECONDES), CONTRE-THÈSE & VEILLE LIVE
# =============================================================================
with tab0:
    st.subheader("L'essentiel de la thèse en 60 secondes")

    enablers_tickers = listed_df[~listed_df["ticker_yf"].isin(MINING_TICKERS)]["ticker_yf"].tolist()
    default_benchmarks = ["IWDA.AS", "EXSA.DE"]
    with st.spinner("Chargement des indicateurs clés live en EUR..."):
        p5y, sync_5y = fetch_prices_in_eur(enablers_tickers + default_benchmarks, "5y")

    valid_5y = [t for t in enablers_tickers if t in p5y.columns and p5y[t].notna().sum() > 20]
    rets_5y = p5y[valid_5y].pct_change()
    idx_5y = rets_5y.mean(axis=1, skipna=True).dropna()
    m_idx_5y = compute_metrics_raw(idx_5y)
    m_msci_5y = compute_metrics_raw(p5y["IWDA.AS"].pct_change().reindex(idx_5y.index)) if "IWDA.AS" in p5y.columns else {"total_ret": 0.0}

    k0_1, k0_2, k0_3, k0_4 = st.columns(4)
    k0_1.metric("Fonds marins cartographiés", "28,7 %", "+71 % encore méconnus (Seabed 2030)")
    k0_2.metric("Trafic internet intercontinental", "> 99 %", "via 607 systèmes de câbles actifs")
    k0_3.metric("ZEE européenne cumulée", "~25 M km²", "1ère au monde (portée par la France)")
    k0_4.metric(
        "Indice Deep-Sea Enablers (5 ans, EUR)",
        f"{m_idx_5y['total_ret']:+.1%}",
        f"{(m_idx_5y['total_ret'] - m_msci_5y['total_ret'])*100:+.1f} pts vs MSCI World",
        help=f"Panier équipondéré des 17 valeurs Enablers (ex-Mining) converti en EUR (actualisé le {sync_5y}).",
    )

    t0_1, t0_2, t0_3 = st.columns(3)

    with t0_1:
        with st.container(border=True):
            st.markdown("#### 1️⃣ Constat & Création de valeur")
            st.markdown(
                "L'économie mondiale dépend d'**infrastructures sous-marines critiques** "
                "(câbles internet, interconnexions HVDC, éolien offshore) posées sur des fonds "
                "à **plus de 70 % non cartographiés**. Dans les années à venir, la valeur se "
                "concentrera sur la **robotique autonome (AUV/ROV)**, la **sécurisation contre "
                "les sabotages**, la **maintenance prédictive** et la **donnée océanique** "
                "(IA, cartographie haute résolution)."
            )

    with t0_2:
        with st.container(border=True):
            st.markdown("#### 2️⃣ Le Filtre ESG")
            st.markdown(
                "**Exclusion par défaut du Deep-Sea Mining** (*TMC, OMEX, Green Minerals* — "
                "risque environnemental et réglementaire majeur, désactivable dans l'onglet 2 "
                "pour comparer). Focus sur les « **vendeurs de pelles et de pioches** » : "
                "drones, capteurs, défense navale et câbles, portés par des carnets de "
                "commandes pluriannuels."
            )

    with t0_3:
        with st.container(border=True):
            st.markdown("#### 3️⃣ Rôle de l'Europe & Exécution")
            st.markdown(
                "Forte du **1er domaine maritime mondial** (ZEE + Outre-mer) et d'un leadership "
                "industriel sur les câbles et la robotique, l'Europe joue sa **souveraineté "
                "numérique, énergétique et de défense**. L'approche combine **actions cotées** "
                "(17 *Enablers* + 3 *Mining* optionnels) et **marchés privés européens** "
                "(PE, OCA, Dette Infra) pour financer 22 PME/ETI."
            )

    st.markdown("#### 🧭 Architecture de l'univers d'investissement")
    summary_pillars = pd.DataFrame(
        [
            {
                "Pilier": "🤖 Robots & drones (AUV / ROV)",
                "Création de valeur": "Remplace les navires lourds par des drones autonomes pour inspecter câbles et parcs offshore",
                "Leaders cotés (ex.)": "Kongsberg, Exail, Saab, Oceaneering",
                "Pépites européennes non cotées": "Ocean Infinity, Hydromea, Forssea, Seaber",
                "Financement Private Markets": "Private Equity & OCA privées (Mezzanine)",
            },
            {
                "Pilier": "📡 Capteurs, Cartographie & Défense",
                "Création de valeur": "Comble le retard Seabed 2030 (sonars SAS, USV, LiDAR) et sécurise les fonds (anti-sabotage)",
                "Leaders cotés (ex.)": "Fugro, Kraken Robotics, Norbit, Thales, Hexagon",
                "Pépites européennes non cotées": "XOCEAN, EOMAP, Alseamar, Nortek, RTSYS",
                "Financement Private Markets": "Growth Equity & OCA privées (Mezzanine)",
            },
            {
                "Pilier": "⚡ Infrastructures & Câbles marins",
                "Création de valeur": "Pose et raccordement des câbles HVDC (éolien offshore) et fibres optiques intercontinentales",
                "Leaders cotés (ex.)": "Prysmian, Nexans, NKT, Ørsted, NEC",
                "Pépites européennes non cotées": "Alcatel Submarine Networks, JDR Cables, XLCC",
                "Financement Private Markets": "Fonds d'Infrastructures & Dette Privée",
            },
            {
                "Pilier": "⛏️ Extraction minière (Exclue ESG par défaut)",
                "Création de valeur": "Extraction de nodules polymétalliques / terres rares (risque réglementaire & ESG extrême)",
                "Pure players cotés (testables onglet 2)": "The Metals Co (TMC), Odyssey (OMEX), Green Minerals",
                "Pépites européennes non cotées": "Exclus de la thèse institutionnelle",
                "Financement Private Markets": "Non éligible (profil spéculatif)",
            },
        ]
    )
    st.table(summary_pillars)
    st.caption(
        "*Note sur les OCA privées :* En non coté, les **Obligations Convertibles en Actions (OCA)** sont des instruments privés "
        "de capital-développement/mezzanine (sans marché secondaire quotidien, conversion liée à une future cession ou IPO), "
        "distincts des obligations convertibles cotées."
    )

    st.markdown("#### ⚠️ Contre-thèse & Risques clés (Bear Case — ce qui peut faire dérailler la thèse)")
    bc1, bc2 = st.columns(2)
    with bc1:
        with st.container(border=True):
            st.markdown(
                """
                * **Sensibilité aux taux d'intérêt & au capex :** Les projets offshore (éolien en mer, usines de câbles HVDC) sont très capitalistiques. Une remontée durable des taux pèse sur les valorisations et peut geler des projets *(comme illustré par le parcours récent d'Ørsted)*.
                * **Normalisation des budgets de défense :** Une partie importante de la surperformance 2022–2026 provient du réarmement européen (*Saab*, *Kongsberg*, *Thales*). Une détente géopolitique réduirait les multiples de ce segment *(testable via le filtre Ex-Défense dans l'onglet 2)*.
                """
            )
    with bc2:
        with st.container(border=True):
            st.markdown(
                """
                * **Inertie réglementaire :** Si les États européens tardent à clarifier le cadre d'usage des grands fonds et à financer des plans de cartographie souverains, la croissance des PME technologiques restera plus lente qu'anticipé *(scénario Statu quo dans l'onglet 3)*.
                * **Risque de liquidité & de valorisation :** Le cœur de l'innovation européenne se situe dans des **Small Caps volatiles** (*Exail*, *Kraken*, *Norbit*) ou des **PME non cotées** (horizon bloqué de 5 à 7 ans en PE/OCA, risque technologique élevé).
                """
            )

    st.markdown("#### 📰 Veille sectorielle en direct (Actualités Câbles, Fonds Marins & Acteurs clés)")
    news_items = fetch_live_news(6)
    if news_items:
        n_cols = st.columns(2)
        for i, item in enumerate(news_items):
            with n_cols[i % 2]:
                src_badge = f" — *{item['source']}*" if item["source"] else ""
                st.markdown(f"• **[{item['title']}]({item['link']})**  \n  `{item['date']}`{src_badge}")
    else:
        st.caption("Flux d'actualités temporairement indisponible (vérifie la connexion internet).")

    st.info(
        "**Explorer le dashboard :** "
        "**Onglet 1** : Carte interactive (câbles TeleGeography + ZEE Europe/Outre-mer, US & Chine + zones critiques) | "
        "**Onglet 2** : Backtest 100 % EUR (net de frais), Alpha/Bêta/Capture, stress-tests, carte Risque/Rendement & Factsheet | "
        "**Onglet 3** : Screener des 22 PME européennes, simulateur PE / OCA privées / Dette Privée & heatmaps de sensibilité TRI."
    )

# =============================================================================
# ONGLET 1 : THÈSE, CRÉATION DE VALEUR & CARTE STRATÉGIQUE (EUROPE + US + CHINE)
# =============================================================================
with tab1:
    st.subheader("Où se crée la valeur dans les grands fonds marins ?")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Fonds marins cartographiés",
        "28,7 %",
        "+1,4 pt en 1 an (vs 27,3 % en 2025)",
        help="Progression annuelle mesurée par GEBCO / Seabed 2030 : à ce rythme, plus de 70 % des fonds restent à cartographier finement.",
    )
    c2.metric("Trafic internet intercontinental", "> 99 %", "via câbles sous-marins")
    c3.metric("Systèmes de câbles actifs", "607", "+102 planifiés (2026)")
    c4.metric("Nouveaux câbles (2025–2027)", "> 14 Md$", "TeleGeography")

    with st.container(border=True):
        st.markdown("#### 💡 Synthèse : Les 4 moteurs de création de valeur autour des fonds marins")
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            st.markdown(
                """
                **1. Robots autonomes (AUV / ROV) : la rupture de coût**
                * Aujourd'hui, inspecter un câble mobilise un navire spécialisé avec équipage (plusieurs dizaines de milliers d'euros/jour). Les drones autonomes et résidents (stationnés au fond) réduisent drastiquement les coûts et les émissions.
                * **Création de valeur :** Transition vers des contrats récurrents pluriannuels (*Robotics-as-a-Service*).
                """
            )
        with r1c2:
            st.markdown(
                """
                **2. Accélération de la cartographie (Seabed 2030) & Capteurs**
                * Pour passer de 28,7 % à 100 %, l'industrie s'appuie sur un **triptyque technologique** : **Satellite & LiDAR** pour les zones côtières (*EOMAP*, *Hexagon*), **drones de surface USV** pour le plateau continental (*XOCEAN*, *Fugro*) et **AUV + sonars SAS/multifaisceaux** pour les grands fonds (*Kraken Robotics*, *Kongsberg*, *Norbit*, *Exail*, *Alseamar*).
                * **Création de valeur :** Modèles *Data-as-a-Service* et composants critiques à forte marge.
                """
            )

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            st.markdown(
                """
                **3. Défense sous-marine & Anti-sabotage : le nouveau catalyseur**
                * La multiplication des incidents et menaces de **sabotage de câbles sous-marins** (Mer Baltique, Mer du Nord, Asie-Pacifique) fait des fonds marins un **nouvel espace de conflictualité** au même titre que le cyber ou le spatial.
                * **Création de valeur :** Hausse structurelle des budgets de défense navale européens dédiés à la surveillance permanente des fonds, la lutte anti-mines autonome et la dissuasion (*Thales*, *Saab*, *Kongsberg*, *Exail*), qui financent la R&D duale (militaire + civile).
                """
            )
        with r2c2:
            st.markdown(
                """
                **4. Lien direct avec les câbles (Existants & Futurs)**
                * **Câbles existants (607 systèmes) :** Infrastructures critiques d'une durée de vie de 20–25 ans → génèrent une demande **récurrente (Opex)** en surveillance acoustique, inspection robotisée et réparation rapide.
                * **Câbles futurs (+102 planifiés, >14 Md$ + éolien offshore) :** Chaque nouveau projet exige d'abord une cartographie précise du tracé (**Capex initial**), puis ouvre un nouveau cycle de maintenance et de sécurisation sur 25 ans.
                """
            )

    st.divider()
    st.subheader("Carte stratégique : ZEE (Europe + Outre-mer, US & Chine), Câbles et Écosystème")

    col_opt1, col_opt2, col_opt3 = st.columns([1.2, 1.4, 1.4])
    with col_opt1:
        map_scope = st.radio(
            "Vue de la carte",
            ["Europe (métropole)", "Monde (ZEE Europe + US + Chine)"],
            index=1,
            horizontal=True,
        )
    with col_opt2:
        show_cables = st.checkbox("Afficher les câbles (survol interactif)", value=True)
        show_eez = st.checkbox("Délimiter les ZEE (Europe, États-Unis & Chine)", value=True)
        show_chokepoints = st.checkbox("Afficher les 4 zones critiques européennes", value=True)
    with col_opt3:
        eco_pillars = [p for p in PILLAR_COLORS.keys() if p != "Extraction minière (Mining)"]
        map_pillars = st.multiselect(
            "Filtrer l'écosystème européen affiché",
            options=eco_pillars,
            default=eco_pillars,
            key="map_pillars",
        )
        map_only_mapping = st.checkbox(
            "🗺️ Focus Cartographie uniquement (acteurs Seabed 2030)",
            value=False,
        )

    fig_map = go.Figure()

    if show_eez:
        eez_styles = {
            "Europe": {"fill": "rgba(56, 189, 248, 0.22)", "line": "#38BDF8", "name": "ZEE Europe & Outre-mer (~25 M km²)"},
            "États-Unis": {"fill": "rgba(251, 146, 60, 0.22)", "line": "#FB923C", "name": "ZEE États-Unis (~11,3 M km²)"},
            "Chine": {"fill": "rgba(244, 63, 94, 0.22)", "line": "#F43F5E", "name": "ZEE Chine (~0,88 M km² + zones contestées)"},
        }
        for region, polys in EEZ_POLYGONS.items():
            style = eez_styles[region]
            for idx, poly in enumerate(polys):
                p_lons = [pt[0] for pt in poly["coords"]]
                p_lats = [pt[1] for pt in poly["coords"]]
                fig_map.add_trace(
                    go.Scattergeo(
                        lon=p_lons,
                        lat=p_lats,
                        mode="lines",
                        fill="toself",
                        fillcolor=style["fill"],
                        line=dict(width=1.4, color=style["line"], dash="dot"),
                        name=style["name"],
                        legendgroup=f"eez_{region}",
                        showlegend=(idx == 0),
                        text=poly["label"],
                        hovertemplate="<b>%{text}</b><extra></extra>",
                    )
                )

    if show_cables:
        c_lons, c_lats, c_names = load_cables_coords()
        fig_map.add_trace(
            go.Scattergeo(
                lon=c_lons,
                lat=c_lats,
                text=c_names,
                mode="lines",
                line=dict(width=0.9, color="rgba(0, 180, 216, 0.48)"),
                name="Câbles sous-marins (TeleGeography)",
                hovertemplate="<b>Câble :</b> %{text}<extra></extra>",
            )
        )

    if show_chokepoints:
        fig_map.add_trace(
            go.Scattergeo(
                lon=[z["lon"] for z in STRATEGIC_ZONES],
                lat=[z["lat"] for z in STRATEGIC_ZONES],
                text=[f"<b>⚠️ {z['name']}</b><br>{z['short_hover']}" for z in STRATEGIC_ZONES],
                hovertemplate="%{text}<extra></extra>",
                mode="markers",
                marker=dict(size=14, symbol="diamond", color="#EF4444", line=dict(width=1.5, color="white")),
                name="Zones critiques européennes",
            )
        )

    eco_map_df = ecosystem_df.copy()
    if map_only_mapping and "seabed_mapping" in eco_map_df.columns:
        eco_map_df = eco_map_df[eco_map_df["seabed_mapping"] == "Oui"]

    for pillar in map_pillars:
        color = PILLAR_COLORS[pillar]
        sub = eco_map_df[eco_map_df["pillar"] == pillar]
        if sub.empty:
            continue
        fig_map.add_trace(
            go.Scattergeo(
                lon=sub["longitude"],
                lat=sub["latitude"],
                text=(
                    "<b>" + sub["company_name"] + "</b> (" + sub["city"] + ", " + sub["country"] + ")<br>"
                    + "Statut : " + sub["status"] + " | Maturité : " + sub["maturity_stage"] + "<br>"
                    + "Tech : " + sub["key_technology"] + "<br>"
                    + "<i>Financement adapté : " + sub["adapted_financing"] + "</i>"
                ),
                hovertemplate="%{text}<extra></extra>",
                mode="markers",
                marker=dict(size=10, color=color, line=dict(width=1, color="white")),
                name=pillar,
            )
        )

    geo_layout = dict(
        showland=True,
        landcolor="#1E293B",
        showocean=True,
        oceancolor="#0B132B",
        showcountries=True,
        countrycolor="#334155",
        bgcolor="rgba(0,0,0,0)",
    )
    if map_scope.startswith("Europe"):
        geo_layout.update(scope="europe", lonaxis_range=[-16, 30], lataxis_range=[33, 73])
    else:
        geo_layout.update(projection_type="natural earth")

    fig_map.update_layout(
        geo=geo_layout,
        height=580,
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0),
    )
    st.plotly_chart(fig_map, use_container_width=True)

    with st.expander("📌 Analyse détaillée des 4 zones critiques de la ZEE européenne (Enjeux actuels & Rôle demain)", expanded=True):
        z_cols = st.columns(2)
        for i, z in enumerate(STRATEGIC_ZONES):
            with z_cols[i % 2]:
                with st.container(border=True):
                    st.markdown(f"##### ⚠️ {z['name']}")
                    st.markdown(f"**Pourquoi c'est critique aujourd'hui :** {z['why_critical']}")
                    st.markdown(f"**Rôle stratégique à l'avenir :** {z['future_role']}")

    st.caption(
        "Sources : Câbles TeleGeography (CC BY-NC-SA 3.0) ; ZEE représentées de façon schématique à 200 milles nautiques "
        "(Europe + Outre-mer français, États-Unis et façade maritime de la Chine ; contours SIG officiels publiés par Marine Regions / VLIZ)."
    )

# =============================================================================
# ONGLET 2 : INDICE COTÉ (100 % EUR), ALPHA/BÊTA, STRESS-TESTS & FICHES
# =============================================================================
with tab2:
    st.subheader("Backtest & Audit de l'indice « Deep-Sea Enablers » (100 % converti en EUR)")

    # Paramètres principaux de construction
    f1, f2, f3, f4 = st.columns([0.85, 1.35, 1.0, 1.0])
    with f1:
        period_label = st.selectbox("Horizon", ["5 ans", "3 ans", "1 an"], index=0)
        period_map = {"5 ans": "5y", "3 ans": "3y", "1 an": "1y"}
    with f2:
        weighting = st.selectbox(
            "Pondération",
            [
                "Équipondérée (1/N)",
                "Capitalisation boursière (Cap-Weighted)",
                "Inverse Volatilité (Risk Parity)",
            ],
        )
    with f3:
        rebal_freq = st.selectbox(
            "Rebalancement",
            ["Trimestriel (réaliste)", "Quotidien"],
            index=0,
            help="Trimestriel laisse les poids dériver entre deux dates de rebalancement, comme un vrai indice thématique.",
        )
    with f4:
        ter_pct = st.slider(
            "Frais simulés (TER %/an)",
            0.0, 2.0, 0.0, step=0.05,
            help="0,00 % = brut de frais | ~0,65 % = ETF thématique | ~1,50 % = fonds actif.",
        )

    selected_pillars = st.multiselect(
        "Piliers inclus",
        options=list(PILLAR_COLORS.keys()),
        default=list(PILLAR_COLORS.keys()),
    )

    st_r1_1, st_r1_2, st_r1_3 = st.columns(3)
    with st_r1_1:
        exclude_mining = st.checkbox(
            "🚫 Exclure Deep-Sea Mining — Filtre ESG (TMC, OMEX, GEM)",
            value=True,
            help="Activé par défaut selon notre conviction ESG. Décoche cette case pour inclure les 3 extracteurs miniers.",
        )
    with st_r1_2:
        exclude_defense = st.checkbox(
            "🛡️ Exclure Défense (Kongsberg, Saab, Thales)",
            value=False,
            help="Stress-test pour vérifier la performance sans l'effet réarmement européen.",
        )
    with st_r1_3:
        exclude_og = st.checkbox(
            "🛢️ Exclure TGS (forte part Oil & Gas)",
            value=False,
            help="Filtre ESG renforcé excluant l'exposition pétrolière offshore.",
        )

    st_r2_1, st_r2_2, st_r2_3 = st.columns(3)
    with st_r2_1:
        only_mapping = st.checkbox(
            "🗺️ Focus Cartographie uniquement (Seabed 2030)",
            value=False,
            help="Isole les entreprises qui accélèrent directement la cartographie des fonds marins.",
        )
    with st_r2_2:
        exclude_na = st.checkbox(
            "🌎 Exclure Amérique du Nord (US / Canada)",
            value=False,
            help="Exclut Oceaneering, Teledyne, Kraken, TMC et OMEX.",
        )
    with st_r2_3:
        exclude_jp = st.checkbox(
            "🇯🇵 Exclure Japon (NEC)",
            value=False,
            help="Combiné avec 'Exclure Amérique du Nord', permet un portefeuille 100 % européen.",
        )

    filtered_listed = listed_df[listed_df["pillar"].isin(selected_pillars)].copy()
    active_filters = []
    if exclude_mining:
        filtered_listed = filtered_listed[~filtered_listed["ticker_yf"].isin(MINING_TICKERS)]
        active_filters.append("Ex-Deep-Sea Mining (ESG)")
    else:
        active_filters.append("Deep-Sea Mining INCLUS")
    if only_mapping and "seabed_mapping" in filtered_listed.columns:
        filtered_listed = filtered_listed[filtered_listed["seabed_mapping"] == "Oui"]
        active_filters.append("Focus Cartographie Seabed 2030")
    if exclude_defense:
        filtered_listed = filtered_listed[~filtered_listed["ticker_yf"].isin(DEFENSE_TICKERS)]
        active_filters.append("Ex-Défense")
    if exclude_og:
        filtered_listed = filtered_listed[filtered_listed["ticker_yf"] != "TGS.OL"]
        active_filters.append("Ex-Oil & Gas (TGS)")
    if exclude_na:
        filtered_listed = filtered_listed[~filtered_listed["ticker_yf"].isin(NORTH_AMERICA_TICKERS)]
        active_filters.append("Ex-Amérique du Nord")
    if exclude_jp:
        filtered_listed = filtered_listed[~filtered_listed["ticker_yf"].isin(JP_TICKERS)]
        active_filters.append("Ex-Japon")

    if filtered_listed.empty:
        st.warning("Aucune entreprise sélectionnée avec ces filtres.")
    else:
        tickers = filtered_listed["ticker_yf"].tolist()
        benchmarks = {"MSCI World (IWDA.AS)": "IWDA.AS", "Stoxx Europe 600 (EXSA.DE)": "EXSA.DE"}
        all_tickers = tickers + list(benchmarks.values())

        with st.spinner("Téléchargement des cours & taux de change historiques en EUR (Yahoo Finance)..."):
            prices_eur, sync_ts = fetch_prices_in_eur(all_tickers, period_map[period_label])

        last_market_date = prices_eur.index.max().strftime("%d/%m/%Y") if not prices_eur.empty else "N/A"
        mining_status = "Filtre ESG actif (Mining exclu)" if exclude_mining else "⚠️ Extracteurs miniers inclus (TMC, OMEX, GEM)"
        fee_tag = f"Net de {ter_pct:.2f} % TER/an" if ter_pct > 0 else "Brut de frais"
        st.caption(
            f"🟢 **Base 100 % EUR (FX historique quotidien)** | Rebalancement **{rebal_freq.split(' ')[0]}** | "
            f"**{fee_tag}** | Synchronisé le **{sync_ts}** (dernier cours : **{last_market_date}**) — "
            f"**{len(filtered_listed)} entreprises** | {mining_status}."
        )

        valid_tickers = [t for t in tickers if t in prices_eur.columns and prices_eur[t].notna().sum() > 20]
        stock_rets = prices_eur[valid_tickers].pct_change()

        mcaps_eur = None
        if weighting.startswith("Équipondérée"):
            base_weights = pd.Series(1.0 / len(valid_tickers), index=valid_tickers)
        elif weighting.startswith("Capitalisation"):
            with st.spinner("Récupération des capitalisations boursières (converties en EUR au spot live)..."):
                mcaps_eur = fetch_market_caps_eur(valid_tickers)
            base_weights = (mcaps_eur / mcaps_eur.sum()).reindex(valid_tickers).fillna(0)
        else:
            vols = stock_rets.std() * np.sqrt(252)
            inv_vol = 1.0 / vols.replace(0, np.nan)
            base_weights = (inv_vol / inv_vol.sum()).fillna(0)

        w_matrix = build_weight_matrix(stock_rets, base_weights, rebal_freq)
        active_days = w_matrix.sum(axis=1) > 0
        w_matrix = w_matrix.loc[active_days]
        stock_rets = stock_rets.loc[active_days]

        port_ret_gross = (stock_rets.fillna(0) * w_matrix).sum(axis=1)
        daily_fee = (ter_pct / 100.0) / 252.0
        port_ret = port_ret_gross - daily_fee

        bench_rets = {name: prices_eur[tk].pct_change() for name, tk in benchmarks.items() if tk in prices_eur.columns}

        if only_mapping:
            index_label = "Sous-indice Cartographie Seabed 2030"
        elif not exclude_mining:
            index_label = "Indice Deep-Sea Global (incl. Mining)"
        else:
            index_label = "Indice Deep-Sea Enablers"

        perf_df = pd.DataFrame({index_label: port_ret})
        for name, s in bench_rets.items():
            perf_df[name] = s.reindex(perf_df.index)
        cum_df = (1 + perf_df.fillna(0)).cumprod() * 100

        # 1. Courbe de performance cumulée (EUR)
        fig_perf = px.line(
            cum_df,
            labels={"value": "Base 100 (EUR)", "Date": ""},
            title=f"Performance cumulée en EUR (Base 100) — {period_label} | {weighting} | {fee_tag}",
            color_discrete_map={
                index_label: "#00B4D8",
                "MSCI World (IWDA.AS)": "#94A3B8",
                "Stoxx Europe 600 (EXSA.DE)": "#F59E0B",
            },
        )
        fig_perf.update_layout(height=400, legend_title_text="", legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig_perf, use_container_width=True)

        # 2. Métriques Risque / Rendement + Mesures relatives institutionnelles (Alpha, Bêta, Capture)
        metrics_rows = {col: compute_metrics(perf_df[col]) for col in perf_df.columns}
        metrics_df = pd.DataFrame(metrics_rows).T
        st.markdown("#### Statistiques Risque / Rendement en EUR *(taux sans risque = 3 %)*")
        st.dataframe(metrics_df, use_container_width=True)

        rel_rows = {}
        for b_name in bench_rets.keys():
            if b_name in perf_df.columns:
                rel_rows[f"vs {b_name}"] = compute_relative_metrics(perf_df[index_label], perf_df[b_name])
        rel_df = pd.DataFrame(rel_rows).T
        if not rel_df.empty:
            st.markdown("#### 🏆 Mesures relatives institutionnelles : Alpha, Bêta & Ratios de Capture")
            st.dataframe(rel_df, use_container_width=True)
            st.caption(
                "**Lecture :** Un **Upside Capture > 100 %** combiné à un **Downside Capture < 100 %** indique un profil asymétrique favorable "
                "(capte davantage les mois de hausse du marché que les mois de baisse). L'**Alpha de Jensen** mesure la surperformance annualisée ajustée du Bêta."
            )

        # 3. Courbe de Drawdown (non empilée, axe en %)
        st.markdown("#### 📉 Analyse du risque à la baisse : Courbe de Drawdown (perte réelle depuis le plus haut)")
        dd_df = (cum_df / cum_df.cummax() - 1) * 100

        fig_dd = go.Figure()
        dd_styles = {
            index_label: dict(color="#00B4D8", width=2.2, fill="tozeroy", fillcolor="rgba(0, 180, 216, 0.18)"),
            "MSCI World (IWDA.AS)": dict(color="#94A3B8", width=1.6, fill=None, fillcolor=None),
            "Stoxx Europe 600 (EXSA.DE)": dict(color="#F59E0B", width=1.6, fill=None, fillcolor=None),
        }
        for col in dd_df.columns:
            st_cfg = dd_styles.get(col, dict(color="#FFFFFF", width=1.5, fill=None, fillcolor=None))
            fig_dd.add_trace(
                go.Scatter(
                    x=dd_df.index,
                    y=dd_df[col],
                    name=col,
                    mode="lines",
                    fill=st_cfg["fill"],
                    fillcolor=st_cfg["fillcolor"],
                    line=dict(color=st_cfg["color"], width=st_cfg["width"]),
                    hovertemplate="%{y:.1f} %",
                )
            )

        fig_dd.update_layout(
            height=330,
            hovermode="x unified",
            yaxis=dict(title="Drawdown (%)", ticksuffix=" %", zeroline=True, zerolinecolor="rgba(255,255,255,0.35)"),
            xaxis=dict(title=""),
            legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0),
            margin=dict(t=45, b=20),
        )
        st.plotly_chart(fig_dd, use_container_width=True)

        # 4. STRESS-TESTS PAR RÉGIMES DE MARCHÉ (CRISES & CYCLES RÉCENTS)
        st.markdown("#### 🌪️ Stress-tests par régimes de marché (performances cumulées en EUR)")
        regime_rows = []
        for reg_name, start_dt, end_dt in MARKET_REGIMES:
            sub = perf_df.loc[start_dt:end_dt]
            if len(sub) < 15:
                continue
            r_idx = (1 + sub[index_label].fillna(0)).prod() - 1
            r_msci = (1 + sub["MSCI World (IWDA.AS)"].fillna(0)).prod() - 1 if "MSCI World (IWDA.AS)" in sub.columns else np.nan
            r_stoxx = (1 + sub["Stoxx Europe 600 (EXSA.DE)"].fillna(0)).prod() - 1 if "Stoxx Europe 600 (EXSA.DE)" in sub.columns else np.nan
            regime_rows.append(
                {
                    "Régime de marché": reg_name,
                    "Période observée": f"{sub.index.min().strftime('%m/%Y')} → {sub.index.max().strftime('%m/%Y')}",
                    index_label: f"{r_idx:+.1%}",
                    "MSCI World (EUR)": f"{r_msci:+.1%}" if not pd.isna(r_msci) else "N/A",
                    "Stoxx 600 (EUR)": f"{r_stoxx:+.1%}" if not pd.isna(r_stoxx) else "N/A",
                    "Écart vs MSCI World": f"{(r_idx - r_msci)*100:+.1f} pts" if not pd.isna(r_msci) else "N/A",
                }
            )
        if regime_rows:
            st.dataframe(pd.DataFrame(regime_rows), use_container_width=True, hide_index=True)

        # 5. Carte Risque / Rendement des titres
        st.divider()
        st.markdown("#### 🎯 Carte Risque / Rendement en EUR (CAGR annualisé vs Volatilité)")
        st.caption(
            "Permet de distinguer en un coup d'œil les moteurs réguliers (en haut à gauche : fort rendement / volatilité maîtrisée) "
            "des paris très volatils (à droite, notamment les acteurs miniers si le filtre ESG est décoché)."
        )

        rr_rows = []
        for tk in valid_tickers:
            m_tk = compute_metrics_raw(stock_rets[tk])
            info_row = filtered_listed[filtered_listed["ticker_yf"] == tk].iloc[0]
            rr_rows.append(
                {
                    "Nom": info_row["company_name"],
                    "Pilier": info_row["pillar"],
                    "Volatilité (%)": m_tk["vol"] * 100,
                    "CAGR (%)": m_tk["cagr"] * 100,
                    "Sharpe": m_tk["sharpe"],
                }
            )
        rr_df = pd.DataFrame(rr_rows)

        fig_rr = px.scatter(
            rr_df,
            x="Volatilité (%)",
            y="CAGR (%)",
            color="Pilier",
            text="Nom",
            color_discrete_map=PILLAR_COLORS,
            hover_data={"Volatilité (%)": ":.1f", "CAGR (%)": ":+.1f", "Sharpe": ":.2f"},
        )
        fig_rr.update_traces(marker=dict(size=11, line=dict(width=1, color="white")), textposition="top center", textfont=dict(size=10))

        ref_styles = {
            index_label: ("#FFFFFF", "star", 15),
            "MSCI World (IWDA.AS)": ("#94A3B8", "diamond", 12),
            "Stoxx Europe 600 (EXSA.DE)": ("#F59E0B", "diamond", 12),
        }
        for ref_name, (r_col, r_sym, r_sz) in ref_styles.items():
            if ref_name in perf_df.columns:
                m_ref = compute_metrics_raw(perf_df[ref_name])
                fig_rr.add_trace(
                    go.Scatter(
                        x=[m_ref["vol"] * 100],
                        y=[m_ref["cagr"] * 100],
                        mode="markers+text",
                        text=[ref_name.split(" (")[0]],
                        textposition="bottom center",
                        name=ref_name,
                        marker=dict(size=r_sz, symbol=r_sym, color=r_col, line=dict(width=1.5, color="#0B132B")),
                        hovertemplate=f"<b>{ref_name}</b><br>Vol : %{{x:.1f}} %<br>CAGR : %{{y:+.1f}} %<extra></extra>",
                    )
                )

        fig_rr.add_hline(y=0, line_dash="dot", line_color="rgba(255,255,255,0.3)")
        fig_rr.update_layout(
            height=440,
            xaxis=dict(title="Volatilité annualisée EUR (%)", ticksuffix=" %"),
            yaxis=dict(title="Rendement annualisé CAGR EUR (%)", ticksuffix=" %"),
            legend_title_text="",
            legend=dict(orientation="h", yanchor="top", y=-0.16, x=0),
            margin=dict(b=85, t=20),
        )
        st.plotly_chart(fig_rr, use_container_width=True)

        # 6. Simulateur Core + Satellite
        st.divider()
        st.markdown("#### 🧩 Impact en portefeuille : Simulateur « Core + Satellite »")
        st.caption(
            "En gestion d'actifs, une thématique de conviction s'intègre en **poche satellite (5 à 15 %)** autour d'un "
            "portefeuille cœur diversifié. Teste ici l'impact réel sur le couple rendement / risque *(inclus dans la Factsheet exportée)*."
        )

        cs1, cs2 = st.columns([1.2, 1.8])
        with cs1:
            core_choice = st.selectbox("Portefeuille Cœur (Core)", list(bench_rets.keys()), index=0)
        with cs2:
            sat_weight_pct = st.slider(f"Poids de la poche « {index_label} » (%)", 0, 30, 10, step=5)

        w_sat = sat_weight_pct / 100.0
        core_series = perf_df[core_choice].fillna(0)
        combo_series = (1.0 - w_sat) * core_series + w_sat * perf_df[index_label].fillna(0)

        m_core = compute_metrics_raw(core_series)
        m_combo = compute_metrics_raw(combo_series)

        cs_k1, cs_k2, cs_k3, cs_k4 = st.columns(4)
        cs_k1.metric(
            f"CAGR ({100-sat_weight_pct}% Core / {sat_weight_pct}% Sat.)",
            f"{m_combo['cagr']:.1%}",
            f"{(m_combo['cagr'] - m_core['cagr'])*100:+.2f} pts vs 100% Core",
        )
        cs_k2.metric(
            "Volatilité annualisée",
            f"{m_combo['vol']:.1%}",
            f"{(m_combo['vol'] - m_core['vol'])*100:+.2f} pts",
            delta_color="inverse",
        )
        cs_k3.metric(
            "Ratio de Sharpe",
            f"{m_combo['sharpe']:.2f}",
            f"{(m_combo['sharpe'] - m_core['sharpe']):+.2f} vs 100% Core",
        )
        cs_k4.metric(
            "Max Drawdown",
            f"{m_combo['max_dd']:.1%}",
            f"{(m_combo['max_dd'] - m_core['max_dd'])*100:+.2f} pts",
        )

        # 7. Attribution de performance (100 % EUR) + Export Factsheet
        st.divider()
        st.markdown("#### 🔍 D'où vient la performance ? Attribution exacte par titre en EUR (Méthode Carino)")
        contrib_series = compute_carino_attribution(stock_rets, w_matrix, port_ret_gross)
        indiv_perf = (1 + stock_rets.fillna(0)).prod() - 1
        indiv_vol = stock_rets.std() * np.sqrt(252)

        attr_cols = ["company_name", "ticker_yf", "pillar", "country"]
        if "seabed_mapping" in filtered_listed.columns:
            attr_cols.append("seabed_mapping")
        attr_df = filtered_listed[filtered_listed["ticker_yf"].isin(valid_tickers)][attr_cols].copy()
        if "seabed_mapping" in attr_df.columns:
            attr_df.rename(columns={"seabed_mapping": "Cartographie"}, inplace=True)
        if mcaps_eur is not None:
            attr_df["Cap. (Md €)"] = attr_df["ticker_yf"].map(mcaps_eur).div(1e9)
        attr_df["Poids moyen (%)"] = attr_df["ticker_yf"].map(w_matrix.mean()).mul(100)
        attr_df["Perf. titre EUR (%)"] = attr_df["ticker_yf"].map(indiv_perf).mul(100)
        attr_df["Contribution (pts %)"] = attr_df["ticker_yf"].map(contrib_series).mul(100)
        attr_df["Volatilité EUR (%)"] = attr_df["ticker_yf"].map(indiv_vol).mul(100)
        attr_df = attr_df.sort_values("Contribution (pts %)", ascending=False)

        total_gross_perf = (1 + port_ret_gross).prod() - 1
        total_net_perf = (1 + port_ret).prod() - 1
        top3 = attr_df.head(3)
        top3_share = top3["Contribution (pts %)"].sum() / (total_gross_perf * 100) if total_gross_perf != 0 else 0

        col_verif, col_dl = st.columns([2.6, 1])
        with col_verif:
            fee_note = (
                f" → **Net de frais ({ter_pct:.2f} %/an) : {total_net_perf*100:+.1f} %**."
                if ter_pct > 0
                else "."
            )
            st.success(
                f"**Vérification (base 100 % EUR) :** Somme des contributions des {len(attr_df)} titres = "
                f"**{attr_df['Contribution (pts %)'].sum():+.1f} %** (perf. brute : **{total_gross_perf*100:+.1f} %**){fee_note} "
                f"Top 3 (**{', '.join(top3['company_name'].tolist())}** = **{top3_share:.0%}** de la perf. brute)."
            )
        with col_dl:
            factsheet_html = build_factsheet_html(
                index_label=index_label,
                period_label=period_label,
                weighting=weighting,
                rebal_freq=rebal_freq,
                ter_pct=ter_pct,
                sync_ts=sync_ts,
                active_filters=active_filters,
                metrics_df=metrics_df,
                rel_df=rel_df,
                attr_df=attr_df,
                core_choice=core_choice,
                sat_weight_pct=sat_weight_pct,
                m_core=m_core,
                m_combo=m_combo,
            )
            st.download_button(
                label="📄 Exporter la Factsheet (HTML / PDF)",
                data=factsheet_html.encode("utf-8"),
                file_name=f"factsheet_deep_sea_{datetime.now().strftime('%Y%m%d')}.html",
                mime="text/html",
                use_container_width=True,
                help="Inclut Alpha/Bêta/Capture + simulation Core/Satellite active. Ouvre le fichier puis fais Ctrl+P -> Enregistrer en PDF.",
            )

        col_a1, col_a2 = st.columns([1.2, 1])
        with col_a1:
            fig_attr = px.bar(
                attr_df.sort_values("Contribution (pts %)", ascending=True),
                x="Contribution (pts %)",
                y="company_name",
                color="pillar",
                color_discrete_map=PILLAR_COLORS,
                orientation="h",
                title="Contribution de chaque entreprise en EUR (en points de %)",
                text_auto="+.1f",
            )
            fig_attr.update_layout(
                height=520,
                yaxis_title="",
                legend_title_text="",
                legend=dict(orientation="h", yanchor="top", y=-0.14, x=0),
                margin=dict(b=80),
            )
            st.plotly_chart(fig_attr, use_container_width=True)

        with col_a2:
            st.markdown("**Détail titre par titre en EUR (audit)**")
            fmt_dict = {
                "Poids moyen (%)": "{:.1f}%",
                "Perf. titre EUR (%)": "{:+.1f}%",
                "Contribution (pts %)": "{:+.1f} pts",
                "Volatilité EUR (%)": "{:.1f}%",
            }
            if "Cap. (Md €)" in attr_df.columns:
                fmt_dict["Cap. (Md €)"] = "{:.1f}"
            st.dataframe(
                attr_df.style.format(fmt_dict),
                use_container_width=True,
                hide_index=True,
                height=480,
            )

        # 8. Fiche Entreprise interactive (EUR live)
        st.divider()
        st.markdown("#### 🏢 Fiche Entreprise — Identité, Rôle Fonds Marins & Perspectives (en EUR live)")

        company_names = attr_df["company_name"].tolist()
        selected_company = st.selectbox(
            "Clique sur une entreprise de l'indice pour ouvrir sa fiche détaillée :",
            options=company_names,
            index=0,
        )

        row = filtered_listed[filtered_listed["company_name"] == selected_company].iloc[0]
        tk = row["ticker_yf"]
        profile = COMPANY_PROFILES.get(tk, {})

        with st.spinner(f"Chargement des données live & spot EUR pour {selected_company}..."):
            fund = fetch_company_fundamentals(tk)

        with st.container(border=True):
            h1, h2 = st.columns([2.2, 1])
            with h1:
                mapping_badge = "  |  🗺️ **Acteur Cartographie Seabed 2030**" if row.get("seabed_mapping") == "Oui" else ""
                mining_badge = "  |  ⚠️ **Deep-Sea Mining (Exclu ESG par défaut)**" if tk in MINING_TICKERS else ""
                st.markdown(f"### {selected_company} (`{tk}`)")
                st.caption(
                    f"🌍 {row['country']}  |  🧭 Pilier : **{row['pillar']}**  |  "
                    f"🏷️ {row['exposure_type']}  |  💼 {row['market_cap_bucket']}{mapping_badge}{mining_badge}"
                )
            with h2:
                if fund.get("price_eur"):
                    delta_txt = None
                    if fund.get("target_eur") and fund["price_eur"]:
                        up = (fund["target_eur"] / fund["price_eur"]) - 1
                        delta_txt = f"{up:+.1%} (obj. {fund['target_eur']:.2f} €)"
                    st.metric(
                        "Cours actuel (EUR)",
                        f"{fund['price_eur']:.2f} €",
                        delta_txt,
                    )

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Capitalisation (EUR)", fmt_mcap_eur(fund.get("market_cap_eur")))
            m2.metric("P/E Forward (12m)", f"{fund['forward_pe']:.1f}x" if fund.get("forward_pe") else "N/A")
            m3.metric("Marge EBITDA", f"{fund['ebitda_margin']*100:.1f} %" if fund.get("ebitda_margin") else "N/A")
            m4.metric("Croissance CA (YoY)", fmt_pct(fund.get("rev_growth")))
            m5.metric("Croissance Bénéfices", fmt_pct(fund.get("earn_growth")))

            cur_loc = fund.get("currency_local", "EUR")
            if cur_loc != "EUR" and fund.get("price_local"):
                fx_tag = "spot live" if fund.get("fx_live") else "taux indicatif"
                st.caption(
                    f"💱 **Conversion EUR ({fx_tag}) :** `1 EUR = {fund['fx_rate']:.4f} {cur_loc}` "
                    f"| Cours local : **{fund['price_local']:.2f} {cur_loc}** "
                    f"| Mis à jour le {fund.get('updated_at', '')}"
                )
            elif fund.get("updated_at"):
                st.caption(f"🟢 Cotation native en EUR | Données Yahoo Finance synchronisées le {fund['updated_at']}")

            d1, d2 = st.columns(2)
            with d1:
                st.markdown(f"**🏛️ Fondation / Origine :** {profile.get('founded', 'Non renseigné')}")
                st.markdown(f"**⚙️ Activité principale :** {profile.get('activity', row['short_description'])}")
                st.markdown(f"**🌊 Rôle dans les fonds marins :** {profile.get('deep_sea_role', row['short_description'])}")
            with d2:
                st.markdown(f"**🚀 Perspectives à venir :** {profile.get('outlook', 'N/A')}")
                reco = (fund.get("recommendation") or "N/A").replace("_", " ").upper()
                n_an = fund.get("analysts")
                reco_txt = f"**{reco}** (basé sur {n_an} analystes)" if n_an else f"**{reco}**"
                st.markdown(f"**📊 Consensus marché (Yahoo Finance) :** {reco_txt}")
                if fund.get("website"):
                    st.markdown(f"🔗 Site officiel : {fund['website']}")

        # 9. Performances par année civile & Corrélation
        st.divider()
        col_y1, col_y2 = st.columns([1.3, 1])
        with col_y1:
            annual_rets = perf_df.fillna(0).groupby(perf_df.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
            annual_long = annual_rets.reset_index().melt(id_vars="Date", var_name="Portefeuille", value_name="Rendement (%)")
            annual_long.rename(columns={"Date": "Année"}, inplace=True)
            fig_ann = px.bar(
                annual_long,
                x="Année",
                y="Rendement (%)",
                color="Portefeuille",
                barmode="group",
                title="Performances par année civile en EUR (%)",
                color_discrete_map={
                    index_label: "#00B4D8",
                    "MSCI World (IWDA.AS)": "#94A3B8",
                    "Stoxx Europe 600 (EXSA.DE)": "#F59E0B",
                },
            )
            fig_ann.update_layout(height=350, legend_title_text="", legend=dict(orientation="h", y=1.12))
            st.plotly_chart(fig_ann, use_container_width=True)

        with col_y2:
            corr = perf_df.corr()
            fig_corr = px.imshow(
                corr,
                text_auto=".2f",
                color_continuous_scale="RdBu_r",
                zmin=-1,
                zmax=1,
                title="Matrice de corrélation en EUR (quotidienne)",
            )
            fig_corr.update_layout(height=350)
            st.plotly_chart(fig_corr, use_container_width=True)

        with st.expander("📘 Méthodologie exacte du backtest & Biais à connaître (transparence institutionnelle)"):
            st.markdown(
                """
                **1. Construction de l'indice & Conversion EUR :**
                * **Base 100 % EUR non couverte (Unhedged) :** Chaque cours ajusté (`auto_adjust=True`) en devise étrangère (USD, CAD, NOK, SEK, DKK, JPY) est converti jour par jour en EUR via le taux de change historique `EURXXX=X` de Yahoo Finance.
                * **Rebalancement :** Trimestriel réaliste par défaut (dérive naturelle des poids au fil des séances, remise aux poids cibles au début de chaque trimestre) ou quotidien au choix.
                * **Frais de gestion (TER) :** Déduits linéairement chaque séance (`TER / 252`) lorsque le curseur est > 0 %.
                * **Attribution :** Méthode géométrique de **Carino** sur la performance brute en EUR.

                **2. Les 3 limites / biais à mentionner spontanément en entretien :**
                * **Biais de sélection (Look-ahead bias) :** Univers construit en 2026 avec des acteurs qui ont survécu et gagné en visibilité.
                * **Biais Défense & Électrification :** Plusieurs groupes diversifiés (*Saab*, *Kongsberg*, *Thales*) ont profité du réarmement européen — d'où le bouton **Exclure Défense**.
                * **Coûts de transaction :** Hors frais de courtage et spread bid-ask lors des rebalancements trimestriels.
                """
            )

# =============================================================================
# ONGLET 3 : ÉCOSYSTÈME EUROPÉEN, PRIVATE MARKETS & HEATMAPS DE SENSIBILITÉ TRI
# =============================================================================
with tab3:
    st.subheader("1. Pourquoi ces instruments de financement ? (Matrice de décision)")
    st.markdown(
        "Les PME et ETI européennes des fonds marins développent des technologies lourdes en R&D et en capex. "
        "Les banques traditionnelles financent rarement ce risque technologique au départ : **le choix de la classe "
        "d'actifs dépend directement de la visibilité des cash-flows et du niveau de maturité**."
    )

    rationale_df = pd.DataFrame(
        [
            {
                "Instrument": "Private Equity / Growth Equity",
                "Pour quel profil ?": "Start-ups & Scale-ups en forte croissance (AUV, USV de cartographie, capteurs)",
                "Pourquoi cet instrument ?": "Pas de remboursement fixe à court terme : absorbe les phases de R&D et de cash-flow négatif tout en apportant un réseau commercial.",
                "Profil Investisseur": "Risque élevé, potentiel de multiple élevé (2x–4x), dilution du fondateur.",
            },
            {
                "Instrument": "Obligations Convertibles privées (OCA / Mezzanine)",
                "Pour quel profil ?": "ETI / Scale-ups non cotées en accélération (sonars, bathymétrie satellite, ROV)",
                "Pourquoi cet instrument ?": "Instrument privé (distinct des convertibles cotées) : coupon cash plus faible qu'une dette classique + conversion uniquement lors d'une future cession ou IPO.",
                "Profil Investisseur": "Convexité : protection obligataire à la baisse (plancher) + participation à la hausse en cas d'assouplissement réglementaire.",
            },
            {
                "Instrument": "Dette Privée / Dette d'Infrastructure",
                "Pour quel profil ?": "Acteurs matures à actifs tangibles & contrats long terme (câbles HVDC, parcs offshore)",
                "Pourquoi cet instrument ?": "Financement massif de capex (usines, navires, câbles) avec 0 % de dilution, adossé à des revenus contractuels prévisibles.",
                "Profil Investisseur": "Rendement contractuel régulier (6–8 %), séniorité élevée, mais plafond de levier strict (Dette/EBITDA <= 4x).",
            },
        ]
    )
    st.table(rationale_df)

    st.divider()
    st.subheader(f"2. Screener de l'écosystème européen ({len(ecosystem_df)} PME, Scale-ups & ETI)")

    s1, s2, s3, s4 = st.columns([1.2, 1.4, 1, 1])
    with s1:
        f_pillar = st.multiselect("Pilier", ecosystem_df["pillar"].unique(), default=ecosystem_df["pillar"].unique())
    with s2:
        f_fin = st.multiselect(
            "Financement adapté",
            ecosystem_df["adapted_financing"].unique(),
            default=ecosystem_df["adapted_financing"].unique(),
        )
    with s3:
        f_stage = st.multiselect(
            "Maturité",
            ecosystem_df["maturity_stage"].unique(),
            default=ecosystem_df["maturity_stage"].unique(),
        )
    with s4:
        st.write("")
        eco_only_mapping = st.checkbox("🗺️ Focus Cartographie", value=False, key="eco_mapping")

    eco_view = ecosystem_df[
        ecosystem_df["pillar"].isin(f_pillar)
        & ecosystem_df["adapted_financing"].isin(f_fin)
        & ecosystem_df["maturity_stage"].isin(f_stage)
    ]
    if eco_only_mapping and "seabed_mapping" in eco_view.columns:
        eco_view = eco_view[eco_view["seabed_mapping"] == "Oui"]

    display_cols = ["company_name", "country", "pillar", "status", "maturity_stage", "adapted_financing", "key_technology"]
    if "seabed_mapping" in eco_view.columns:
        display_cols.append("seabed_mapping")
    eco_display = eco_view[display_cols].rename(columns={"seabed_mapping": "Cartographie"})
    st.dataframe(eco_display, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("3. Simulateur de structuration : Private Equity vs OCA privées vs Dette Privée")

    archetypes = {a["name"]: a for a in sim_params["archetypes"]}
    scenarios = {
        "Statu quo réglementaire": "statu_quo",
        "Assouplissement encadré (Europe 2028)": "assouplissement_encadre",
        "Accélération souveraine européenne": "acceleration_souveraine",
    }

    p1, p2, p3 = st.columns(3)
    with p1:
        arch_name = st.selectbox("Archétype d'entreprise", list(archetypes.keys()))
    with p2:
        scen_label = st.selectbox("Scénario réglementaire", list(scenarios.keys()), index=1)
    with p3:
        horizon = st.slider("Horizon d'investissement (années)", 3, 7, 5)

    inst = sim_params["instruments"]
    with st.expander("⚙️ Ajuster les conditions de marché (Coupon OCA, Prime de conversion, Taux Dette Privée)"):
        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            cb_coupon_pct = st.slider(
                "Coupon annuel OCA privée (%)",
                1.0, 9.0, float(inst["convertible_bond"]["annual_coupon_pct"]), step=0.5,
            )
        with mc2:
            cb_prem_pct = st.slider(
                "Prime de conversion OCA (%)",
                10, 50, int(inst["convertible_bond"]["conversion_premium_pct"]), step=5,
            )
        with mc3:
            debt_rate_pct = st.slider(
                "Taux d'intérêt Dette Privée / Infra (%)",
                4.0, 12.0, float(inst["private_debt_infra"]["annual_interest_rate_pct"]), step=0.5,
            )

    arch = archetypes[arch_name]
    scen = sim_params["regulatory_scenarios"][scenarios[scen_label]]

    ebitda_0 = arch["revenue_m_eur"] * (arch["ebitda_margin_pct"] / 100)
    ev_0 = ebitda_0 * arch["ev_ebitda_entry"]
    funding = arch["funding_need_m_eur"]
    growth = (arch["annual_growth_base_pct"] / 100) * scen["growth_multiplier"]
    ebitda_exit = ebitda_0 * ((1 + growth) ** horizon)
    exit_mult = inst["private_equity"]["target_exit_multiple"] + scen["exit_multiple_impact"]
    ev_exit = ebitda_exit * exit_mult
    leverage = funding / ebitda_0

    st.caption(
        f"**Origine des données de l'archétype ({arch_name}) :** Les sociétés non cotées ne publiant pas leurs comptes détaillés, "
        f"ce simulateur utilise un **profil-type modélisé** calibré sur les ordres de grandeur européens du pilier *{arch['pillar']}* "
        f"(CA initial : **{arch['revenue_m_eur']} M€**, marge EBITDA : **{arch['ebitda_margin_pct']} %** → "
        f"EBITDA initial : **{ebitda_0:.1f} M€**, besoin de financement : **{funding} M€**, multiple d'entrée : **{arch['ev_ebitda_entry']}x EV/EBITDA**)."
    )

    pe_ownership = funding / (ev_0 + funding)
    pe_moic = ev_exit / ev_0
    pe_cfs = [-funding] + [0.0] * (horizon - 1) + [funding * pe_moic]
    pe_irr = compute_exact_irr(pe_cfs)

    cb_coupon = cb_coupon_pct / 100.0
    cb_prem = cb_prem_pct / 100.0
    cb_strike_ev = ev_0 * (1 + cb_prem)
    cb_annual_cf = funding * cb_coupon
    cb_redemption = funding * max(1.0, ev_exit / cb_strike_ev)
    cb_cfs = [-funding] + [cb_annual_cf] * (horizon - 1) + [cb_annual_cf + cb_redemption]
    cb_coupons_total = cb_annual_cf * horizon
    cb_payoff = cb_redemption + cb_coupons_total
    cb_moic = cb_payoff / funding
    cb_irr = compute_exact_irr(cb_cfs)
    cb_converted = ev_exit > cb_strike_ev

    debt_rate = debt_rate_pct / 100.0
    debt_max_lev = inst["private_debt_infra"]["max_debt_ebitda"]
    debt_annual_cf = funding * debt_rate
    debt_cfs = [-funding] + [debt_annual_cf] * (horizon - 1) + [debt_annual_cf + funding]
    debt_payoff = funding + debt_annual_cf * horizon
    debt_moic = debt_payoff / funding
    debt_irr = compute_exact_irr(debt_cfs)
    debt_eligible = leverage <= debt_max_lev

    st.markdown("**Hypothèses de structuration retenues dans la simulation :**")
    params_view = pd.DataFrame(
        [
            {
                "Instrument": "Private Equity",
                "Coût cash annuel (entreprise)": "0,0 % (aucun intérêt)",
                "Condition clé": f"Dilution immédiate de {pe_ownership:.0%}",
                "Multiple / Plafond": f"Sortie à {exit_mult:.1f}x EBITDA",
            },
            {
                "Instrument": "Obligation Convertible privée (OCA)",
                "Coût cash annuel (entreprise)": f"{cb_coupon:.1%} (coupon annuel)",
                "Condition clé": f"Conversion si VE > +{cb_prem:.0%} (soit {cb_strike_ev:.1f} M€)",
                "Multiple / Plafond": "Plancher obligataire + convexité hausse",
            },
            {
                "Instrument": "Dette Privée / Infra",
                "Coût cash annuel (entreprise)": f"{debt_rate:.1%} (taux fixe annuel)",
                "Condition clé": f"0 % dilution | Levier max {debt_max_lev:.1f}x EBITDA",
                "Multiple / Plafond": f"Levier actuel : {leverage:.1f}x ({'OK' if debt_eligible else 'Trop élevé'})",
            },
        ]
    )
    st.dataframe(params_view, use_container_width=True, hide_index=True)

    if arch["pillar"] == "Robots & drones":
        verdict = (
            f"**Recommandation : Private Equity ou OCA privées (Mezzanine).** "
            f"Avec un besoin de {funding} M€ pour {ebitda_0:.1f} M€ d'EBITDA (levier de {leverage:.1f}x) et un risque "
            f"technologique élevé, une dette senior pure est risquée. Le **PE** finance l'industrialisation sans pression "
            f"de remboursement ; l'**OCA privée** offre un profil convexe idéal si la réglementation européenne "
            f"s'assouplit (conversion déclenchée à {horizon} ans : {'Oui' if cb_converted else 'Non'})."
        )
    elif arch["pillar"] == "Capteurs & données":
        verdict = (
            f"**Recommandation : Growth Equity ou OCA privées (Mezzanine).** "
            f"La forte croissance ({growth*100:.1f} %/an) et la marge EBITDA de {arch['ebitda_margin_pct']} % rendent "
            f"l'**OCA privée** particulièrement pertinente : le fondateur limite sa dilution immédiate (prime de {cb_prem:.0%}) "
            f"tout en réduisant son **coût cash annuel** (coupon de {cb_coupon:.1%} vs {debt_rate:.1%} en dette privée)."
        )
    else:
        verdict = (
            f"**Recommandation : Dette d'Infrastructure / Dette Privée.** "
            f"Avec {arch['revenue_m_eur']} M€ de CA, {ebitda_0:.1f} M€ d'EBITDA et des contrats long terme, "
            f"le levier reste maîtrisé à **{leverage:.1f}x** (sous la limite de {debt_max_lev:.1f}x). "
            f"Le financement par dette évite aux actionnaires une dilution inutile de **{pe_ownership:.0%}** en PE."
        )

    st.info(verdict)

    k1, k2, k3 = st.columns(3)
    k1.metric(
        f"Private Equity — TRI exact ({horizon} ans)",
        f"{pe_irr:.1%}",
        f"MOIC {pe_moic:.2f}x | Dilution fondateur {pe_ownership:.0%}",
    )
    k2.metric(
        f"OCA privée — TRI exact ({horizon} ans)",
        f"{cb_irr:.1%}",
        f"MOIC {cb_moic:.2f}x | {'Convertie' if cb_converted else 'Remboursée au pair'}",
    )
    k3.metric(
        f"Dette Privée / Infra — TRI exact ({horizon} ans)",
        f"{debt_irr:.1%}",
        f"MOIC {debt_moic:.2f}x | {'Éligible' if debt_eligible else f'Levier élevé ({leverage:.1f}x)'}",
    )

    with st.expander("🧮 Voir le détail pas à pas du calcul des TRI exacts (flux annuels actualisés)"):
        st.markdown(
            f"""
            *Source des hypothèses d'entrée : archétype modélisé (`data/simulator_params.json`) représentatif d'une PME/ETI européenne du pilier **{arch['pillar']}**.*

            **Étape 1 — Valorisation de l'entreprise dans {horizon} ans :**
            * EBITDA initial = `{arch['revenue_m_eur']} M€ × {arch['ebitda_margin_pct']}%` = **{ebitda_0:.2f} M€** → VE d'entrée (`{arch['ev_ebitda_entry']}x`) = **{ev_0:.1f} M€**.
            * Croissance annuelle retenue = `{arch['annual_growth_base_pct']}% × {scen['growth_multiplier']}` = **{growth*100:.1f} %/an**.
            * EBITDA à {horizon} ans = `{ebitda_0:.2f} × (1 + {growth:.3f})^{horizon}` = **{ebitda_exit:.2f} M€** → VE sortie (`{exit_mult:.1f}x`) = **{ev_exit:.1f} M€**.

            **Étape 2 — Flux annuels & TRI exact (résolution VAN = 0) :**
            * **Private Equity (`{pe_irr:.1%}`) :** `- {funding:.1f} M€` en t=0, `0 M€` pendant {horizon-1} ans, puis `+{funding * pe_moic:.2f} M€` en t={horizon} (**MOIC {pe_moic:.2f}x**).
            * **OCA privée (`{cb_irr:.1%}`) :** `- {funding:.1f} M€` en t=0, **+{cb_annual_cf:.2f} M€ de coupon chaque année** (t=1 à {horizon}), et **+{cb_redemption:.2f} M€** à l'échéance ({'conversion au-dessus du strike de ' + f'{cb_strike_ev:.1f} M€' if cb_converted else 'remboursement au pair'}).
            * **Dette Privée / Infra (`{debt_irr:.1%}`) :** `- {funding:.1f} M€` en t=0, **+{debt_annual_cf:.2f} M€ d'intérêts chaque année**, et remboursement du principal (`+{funding:.1f} M€`) en t={horizon}.
            """
        )

    ev_shocks = np.linspace(0.4, 2.5, 45)
    pe_curve, cb_curve, debt_curve = [], [], []
    recov = inst["convertible_bond"]["recovery_rate_pct"] / 100
    strike_pct = 100 + cb_prem_pct

    for mult_ev in ev_shocks:
        ev_s = ev_0 * mult_ev
        pe_curve.append(mult_ev)
        if ev_s < funding:
            cb_val = max(recov * funding, ev_s)
        else:
            cb_val = funding * max(1.0, ev_s / cb_strike_ev) + cb_coupons_total
        cb_curve.append(cb_val / funding)
        debt_val = debt_payoff if ev_s >= funding else max(recov * funding, ev_s)
        debt_curve.append(debt_val / funding)

    fig_payoff = go.Figure()
    fig_payoff.add_vrect(
        x0=40, x1=100, fillcolor="rgba(239, 68, 68, 0.08)", line_width=0,
        annotation_text="Zone de baisse (VE < entrée)", annotation_position="top left",
    )
    fig_payoff.add_vrect(
        x0=strike_pct, x1=250, fillcolor="rgba(46, 196, 182, 0.07)", line_width=0,
        annotation_text=f"Zone de conversion (>{strike_pct:.0f}%)", annotation_position="top right",
    )
    fig_payoff.add_hline(
        y=1.0, line_dash="dot", line_color="rgba(255,255,255,0.45)",
        annotation_text="Seuil de rentabilité (1,0x — capital récupéré)", annotation_position="bottom right",
    )

    fig_payoff.add_trace(
        go.Scatter(
            x=ev_shocks * 100, y=pe_curve, name="Private Equity (Actions)",
            line=dict(color="#00B4D8", width=3),
            hovertemplate="<b>Private Equity</b><br>VE sortie : %{x:.0f}%<br>MOIC : %{y:.2f}x<extra></extra>",
        )
    )
    fig_payoff.add_trace(
        go.Scatter(
            x=ev_shocks * 100, y=cb_curve, name="OCA privée (Convexité)",
            line=dict(color="#FFB703", width=3),
            hovertemplate="<b>OCA privée</b><br>VE sortie : %{x:.0f}%<br>MOIC : %{y:.2f}x<extra></extra>",
        )
    )
    fig_payoff.add_trace(
        go.Scatter(
            x=ev_shocks * 100, y=debt_curve, name="Dette Privée / Infra (Taux fixe)",
            line=dict(color="#2EC4B6", width=3, dash="dash"),
            hovertemplate="<b>Dette Privée</b><br>VE sortie : %{x:.0f}%<br>MOIC : %{y:.2f}x<extra></extra>",
        )
    )
    fig_payoff.add_vline(
        x=(ev_exit / ev_0) * 100,
        line_dash="dot",
        line_color="white",
        annotation_text=f"Scénario choisi ({ev_exit / ev_0 * 100:.0f}%)",
    )
    fig_payoff.update_layout(
        title=f"Profil de Payoff Investisseur à {horizon} ans (MOIC) selon la valorisation de sortie",
        xaxis_title=f"Valeur d'Entreprise dans {horizon} ans (en % de la VE d'entrée : 100% = valeur inchangée)",
        yaxis_title="Multiple sur capital investi (MOIC)",
        height=430,
        legend=dict(orientation="h", y=1.08),
    )
    st.plotly_chart(fig_payoff, use_container_width=True)

    with st.expander("📖 Comment lire ce graphique ? (Guide rapide en 3 points)"):
        st.markdown(
            f"""
            * **À gauche (40 % → 100 %) — Si l'entreprise perd de la valeur :** L'investisseur en **Private Equity** (bleu) passe sous la ligne `1,0x` et perd de l'argent. En revanche, la **Dette Privée** (vert) et l'**OCA privée** (jaune) restent plates au-dessus de `1,0x` grâce aux coupons et au remboursement prioritaire *(tant que l'entreprise ne fait pas faillite)*.
            * **Au milieu (100 % → {strike_pct:.0f} %) — Si l'entreprise stagne ou croît modérément :** La **Dette Privée** reste l'instrument le plus rémunérateur (taux fixe à {debt_rate:.1%}/an). L'**OCA privée** ne convertit pas encore car la valeur n'a pas atteint le seuil de conversion (+{cb_prem:.0%}).
            * **À droite (> {strike_pct:.0f} %) — Si la thématique décolle (ex. assouplissement réglementaire) :** La **Dette Privée** reste plafonnée. Le **Private Equity** offre le meilleur multiple. L'**OCA privée** fait un « coude » vers le haut : l'investisseur convertit sa dette en actions et capte la hausse tout en ayant été protégé à la baisse.
            """
        )

    # 4. MATRICES DE SENSIBILITÉ DU TRI (HEATMAPS PE vs OCA PRIVÉE)
    st.divider()
    st.markdown(f"#### 🔥 Matrices de sensibilité du TRI à {horizon} ans (Croissance × Multiple EV/EBITDA de sortie)")
    st.caption(
        "Standard des comités d'investissement Private Markets : compare instantanément la résistance du TRI en cas de "
        "compression des multiples ou de ralentissement de la croissance."
    )

    g_grid = [max(0.0, growth + dg) for dg in (-0.06, -0.03, 0.0, 0.03, 0.06)]
    m_grid = [max(4.0, exit_mult + dm) for dm in (-2.0, -1.0, 0.0, 1.0, 2.0)]

    pe_mat = np.zeros((len(g_grid), len(m_grid)))
    cb_mat = np.zeros((len(g_grid), len(m_grid)))

    for i, g_val in enumerate(g_grid):
        eb_s = ebitda_0 * ((1.0 + g_val) ** horizon)
        for j, m_val in enumerate(m_grid):
            ev_s = eb_s * m_val
            # PE IRR
            pe_m = ev_s / ev_0
            pe_mat[i, j] = compute_exact_irr([-funding] + [0.0] * (horizon - 1) + [funding * pe_m]) * 100
            # OCA IRR
            cb_red = funding * max(1.0, ev_s / cb_strike_ev)
            cb_mat[i, j] = compute_exact_irr([-funding] + [cb_annual_cf] * (horizon - 1) + [cb_annual_cf + cb_red]) * 100

    x_labels = [f"{m:.1f}x" for m in m_grid]
    y_labels = [f"{g*100:.1f} %/an" for g in g_grid]

    hm1, hm2 = st.columns(2)
    with hm1:
        fig_hm_pe = go.Figure(
            data=go.Heatmap(
                z=pe_mat,
                x=x_labels,
                y=y_labels,
                colorscale="RdYlGn",
                zmid=8.0,
                text=np.round(pe_mat, 1),
                texttemplate="%{text:.1f}%",
                hovertemplate="Croissance : %{y}<br>Multiple sortie : %{x}<br><b>TRI PE : %{z:.1f}%</b><extra></extra>",
                showscale=False,
            )
        )
        fig_hm_pe.update_layout(
            title="Private Equity — TRI exact (%)",
            xaxis_title="Multiple EV/EBITDA de sortie",
            yaxis_title="Croissance annuelle EBITDA",
            height=340,
            margin=dict(t=45, b=40),
        )
        st.plotly_chart(fig_hm_pe, use_container_width=True)

    with hm2:
        fig_hm_cb = go.Figure(
            data=go.Heatmap(
                z=cb_mat,
                x=x_labels,
                y=y_labels,
                colorscale="RdYlGn",
                zmid=8.0,
                text=np.round(cb_mat, 1),
                texttemplate="%{text:.1f}%",
                hovertemplate="Croissance : %{y}<br>Multiple sortie : %{x}<br><b>TRI OCA : %{z:.1f}%</b><extra></extra>",
                showscale=False,
            )
        )
        fig_hm_cb.update_layout(
            title=f"OCA privée (plancher {cb_coupon_pct:.1f}%) — TRI exact (%)",
            xaxis_title="Multiple EV/EBITDA de sortie",
            yaxis_title="",
            height=340,
            margin=dict(t=45, b=40),
        )
        st.plotly_chart(fig_hm_cb, use_container_width=True)

    st.caption(
        "**Lecture clé :** Dans le coin en bas à gauche (croissance décevante + compression des multiples), le TRI du Private Equity "
        f"devient négatif tandis que l'OCA privée conserve un **plancher positif à +{cb_coupon_pct:.1f} %/an** grâce au coupon et au remboursement au pair."
    )