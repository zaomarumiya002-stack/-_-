import streamlit as st
import pandas as pd
import json
import time
import base64
import re
import html as _html
import hashlib
from io import BytesIO
from datetime import datetime, date, timedelta, timezone
import traceback
import plotly.graph_objects as go
import plotly.express as px

try:
    import sheets as _sheets_mod
    _SHEETS_IMPORT_ERROR = None
except Exception as _e:  # sheets.py が無い/壊れている場合も画面にエラーを出す
    _sheets_mod = None
    _SHEETS_IMPORT_ERROR = _e

# Excel出力用
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.properties import PageSetupProperties
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# 資材画像アップロード用
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

st.set_page_config(page_title="食品工場 製造ERP", page_icon="🏭", layout="wide", initial_sidebar_state="expanded")

# ════════════════════════════════════════════════════════════════
#  日本時間(JST)ヘルパー  ※サーバーのタイムゾーンに依存しない
# ════════════════════════════════════════════════════════════════
JST = timezone(timedelta(hours=9))

def now_jst():
    return datetime.now(JST).replace(tzinfo=None)

def today_jst():
    return now_jst().date()

# ════════════════════════════════════════════════════════════════
#  UI/UX CSS & 共通ヘルパー
# ════════════════════════════════════════════════════════════════
st.markdown("""
<style>
:root {
    --c-bg: #f6f8fa; --c-surface: #ffffff; --c-primary: #0f766e; --c-primary-hover: #0b5c56;
    --c-primary-soft: #ecf7f6; --c-secondary: #1e293b; --c-muted: #64748b;
    --c-border: #e2e8f0; --c-input-border: #cbd5e1;
    --c-danger: #b91c1c; --c-danger-bg: #fef2f2; --c-success: #15803d;
    --c-warn: #b45309; --c-warn-bg: #fffbeb;
    --radius-lg: 14px; --radius-md: 10px; --radius-sm: 8px;
    --shadow-sm: 0 1px 2px rgba(15,23,42,0.04);
    --shadow-card: 0 1px 3px rgba(15,23,42,0.06);
}
html, body, .stApp {
    background-color: var(--c-bg) !important;
    font-family: -apple-system, "Hiragino Sans", "Yu Gothic UI", "Meiryo", sans-serif !important;
}
h1, h2, h3, h4, p, span, div, label { color: var(--c-secondary); }

/* 上部の白帯を透明化し、タイトルとの重なりを防止 */
header[data-testid="stHeader"] {
    background-color: transparent !important;
    height: 2.6rem !important;
    pointer-events: none;
}
header[data-testid="stHeader"] * { pointer-events: auto; }
.block-container, div[data-testid="stMainBlockContainer"] {
    padding: 3.4rem 1.4rem 2rem 1.4rem !important;
    max-width: 1480px !important;
}
div[data-testid="stVerticalBlock"] { gap: 0.65rem !important; }

/* ヘッダー・見出し：主張を控えて中身に視線を集中させる */
.main-header {
    background: var(--c-surface);
    padding: 12px 18px !important;
    border-radius: var(--radius-lg) !important;
    margin-bottom: 4px !important;
    box-shadow: var(--shadow-sm);
    border: 1px solid var(--c-border);
    border-left: 5px solid var(--c-primary);
}
.main-header h1 { font-size: 1.25rem !important; margin: 0 !important; font-weight: 800 !important; }
.section-title {
    font-size: 1.0rem !important; font-weight: 800; color: var(--c-secondary);
    margin: 10px 0 4px 0 !important; padding-bottom: 4px !important;
    border-bottom: 1px solid var(--c-border);
}
.step-label { font-weight: 700; color: var(--c-muted); margin: 4px 0 2px 0 !important; font-size: 0.85rem; }

/* アラート */
.alert-box { border-radius: var(--radius-md); padding: 9px 14px !important; margin: 2px 0 !important; font-weight: 600; font-size: 0.92rem; }
.alert-danger { background: var(--c-danger-bg); border: 1px solid #fecaca; border-left: 4px solid var(--c-danger); color: #7f1d1d; }
.alert-warn { background: var(--c-warn-bg); border: 1px solid #fde68a; border-left: 4px solid #d97706; color: #78350f; }
.alert-ok { background: #f0fdf4; border: 1px solid #bbf7d0; border-left: 4px solid #16a34a; color: #14532d; }

/* ラジオボタン：丸(●)を隠し、幅の揃ったモダンなピルボタンに */
div[data-testid="stRadio"] > div {
    display: flex; flex-wrap: wrap; gap: 6px !important; align-items: stretch;
}
div[data-testid="stRadio"] label {
    background: var(--c-surface) !important;
    padding: 7px 14px !important;
    border-radius: 999px !important;
    border: 1px solid var(--c-input-border) !important;
    cursor: pointer;
    flex: 0 0 auto !important;
    min-width: 64px;
    justify-content: center;
    box-shadow: var(--shadow-sm);
    transition: background 0.12s ease, border-color 0.12s ease;
}
div[data-testid="stRadio"] label > div:first-child {
    position: absolute !important; width: 1px !important; height: 1px !important;
    padding: 0 !important; margin: -1px !important; overflow: hidden !important;
    clip: rect(0, 0, 0, 0) !important; white-space: nowrap !important; border: 0 !important;
}
div[data-testid="stRadio"] label:hover { border-color: var(--c-primary) !important; background: var(--c-primary-soft) !important; }
div[data-testid="stRadio"] label p { font-size: 0.92rem !important; font-weight: 600 !important; margin: 0 !important; color: var(--c-secondary) !important; }
div[data-testid="stRadio"] label:has(input:checked) {
    background: var(--c-primary) !important;
    border-color: var(--c-primary) !important;
    box-shadow: none !important;
}
div[data-testid="stRadio"] label:has(input:checked) * { color: #ffffff !important; font-weight: 700 !important; }

/* 入力欄・セレクト：枠線を細く統一し、フォーカス時のみ強調 */
div[data-baseweb="input"], div[data-baseweb="select"] > div {
    background: var(--c-surface) !important;
    border: 1px solid var(--c-input-border) !important;
    border-radius: var(--radius-sm) !important;
    min-height: 40px !important;
    box-shadow: none !important;
}
div[data-baseweb="input"]:focus-within, div[data-baseweb="select"] > div:focus-within {
    border-color: var(--c-primary) !important;
    box-shadow: 0 0 0 3px rgba(15,118,110,0.14) !important;
}
div[data-testid="stNumberInputContainer"] {
    min-height: 40px !important; background: var(--c-surface) !important;
    border: 1px solid var(--c-input-border) !important; border-radius: var(--radius-sm) !important;
}
div[data-testid="stNumberInputContainer"] input { font-size: 1.05rem !important; font-weight: 700 !important; text-align: center !important; }

/* ボタン：主操作(primary)だけ濃色、副操作は控えめに */
.stButton button, .stDownloadButton button, .stFormSubmitButton button {
    border-radius: var(--radius-sm) !important; font-weight: 700 !important;
    padding: 8px 14px !important; min-height: 42px !important;
    border: 1px solid var(--c-input-border) !important;
    background: var(--c-surface) !important; color: var(--c-secondary) !important;
    box-shadow: var(--shadow-sm) !important;
}
.stButton button:hover { border-color: var(--c-primary) !important; background: var(--c-primary-soft) !important; }
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
    background: var(--c-primary) !important; color: #ffffff !important; border: 1px solid var(--c-primary) !important;
}
.stButton button[kind="primary"]:hover { background: var(--c-primary-hover) !important; }
.stButton button:disabled { opacity: 0.45 !important; }
.ratio-btn-container .stButton button { min-height: 36px !important; padding: 4px 6px !important; font-size: 0.9rem !important; }

/* カード（bordered container）：薄い境界線＋白背景 */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--c-surface) !important;
    border: 1px solid var(--c-border) !important;
    border-radius: var(--radius-md) !important;
    padding: 12px 14px !important;
    box-shadow: var(--shadow-sm);
}

/* サイドバー：メニューもすっきり */
[data-testid="stSidebar"] { background: #ffffff !important; border-right: 1px solid var(--c-border); padding-top: 0.5rem; }
[data-testid="stSidebar"] div[role="radiogroup"] { gap: 4px !important; }
[data-testid="stSidebar"] div[role="radiogroup"] label {
    width: 100% !important; justify-content: flex-start !important;
    border: 1px solid transparent !important; border-radius: var(--radius-sm) !important;
    padding: 8px 12px !important; background: transparent !important; box-shadow: none !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: var(--c-bg) !important; }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: var(--c-primary-soft) !important; border-color: transparent !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {
    color: var(--c-primary) !important; font-weight: 800 !important;
}

/* タブ：すっきりしたアンダーライン調 */
button[data-baseweb="tab"] { font-weight: 700 !important; padding: 8px 14px !important; }

/* KPIカード・テーブル・区切り */
div[data-testid="stMetric"] {
    background: var(--c-surface); border: 1px solid var(--c-border);
    border-radius: var(--radius-md); padding: 10px 12px !important; box-shadow: var(--shadow-sm);
}
div[data-testid="stMetricValue"] { font-size: 1.35rem !important; font-weight: 800 !important; }
div[data-testid="stMetricLabel"] p { font-size: 0.8rem !important; color: var(--c-muted) !important; font-weight: 600 !important; }
hr { margin: 10px 0 !important; border-color: var(--c-border) !important; }
div[data-testid="stExpander"] details summary { padding: 7px 12px !important; font-weight: 700 !important; }

/* 配合表・投入量 */
.rsheet-wrap { overflow-x: auto; margin: 4px 0 6px 0; border: 1px solid var(--c-border); border-radius: var(--radius-md); }
table.rsheet { border-collapse: collapse; width: 100%; font-size: 0.92rem; background: #fff; }
table.rsheet th, table.rsheet td { border-bottom: 1px solid var(--c-border); border-right: 1px solid var(--c-border); padding: 7px 12px; text-align: center; white-space: nowrap; }
table.rsheet th:last-child, table.rsheet td:last-child { border-right: none; }
table.rsheet tr:last-child td { border-bottom: none; }
table.rsheet th { background: #f8fafc; font-weight: 700; color: var(--c-muted); font-size: 0.85rem; }
table.rsheet td.rl { background: #f8fafc; font-weight: 700; text-align: left; color: var(--c-muted); }
table.rsheet td.water { color: #94a3b8; }
table.rsheet td.kg { font-weight: 800; font-size: 1.05rem; color: var(--c-primary); }
.prod-banner { font-size: 1.25rem; font-weight: 800; color: var(--c-primary); margin: 2px 0 4px 0; }
.rsheet-big table.rsheet { font-size: 1.05rem; }
.rsheet-big table.rsheet td.kg { font-size: 1.35rem; font-weight: 800; color: var(--c-primary-hover); }
div[data-testid="stVerticalBlockBorderWrapper"]:has(.ing-card) input[type=number] { font-size: 1.65rem !important; font-weight: 800 !important; color: var(--c-primary-hover) !important; }
div[data-testid="stVerticalBlockBorderWrapper"]:has(.ing-card) div[data-testid="stNumberInputContainer"] { min-height: 52px !important; }
.ing-ratio { text-align: center; background: var(--c-primary-soft); border-radius: var(--radius-sm); padding: 6px 4px; }
.ing-ratio-v { font-size: 1.65rem; font-weight: 800; line-height: 1.1; color: var(--c-primary-hover); }
.ing-ratio-l { font-size: 0.75rem; color: var(--c-muted); font-weight: 700; }
.ing-calc { font-size: 0.8rem; color: var(--c-muted); }
.corr-badge { display: inline-block; background: var(--c-warn-bg); border: 1px solid #fcd34d; color: #78350f; border-radius: 999px; padding: 1px 10px; font-size: 0.78rem; font-weight: 700; }

@media (max-width: 640px) {
    .block-container, div[data-testid="stMainBlockContainer"] { padding: 3.4rem 0.6rem 1.5rem 0.6rem !important; }
    div[data-testid="stColumn"] { min-width: calc(50% - 0.6rem) !important; }
}
</style>
""", unsafe_allow_html=True)
def card_start(): pass
def card_end(): pass
def sec_title(title): st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
def step_label(txt): st.markdown(f'<div class="step-label">{txt}</div>', unsafe_allow_html=True)
def alert_box(msg, kind="danger"): st.markdown(f'<div class="alert-box alert-{kind}">{msg}</div>', unsafe_allow_html=True)
def hint(txt):
    """説明文：サイドバーの「💡 説明を表示」をオンにしたときだけ表示（普段は非表示で画面をすっきり）"""
    if st.session_state.get("_show_hints"): st.caption(txt)

def page_header(title, sub=""):
    st.markdown(f'<div class="main-header"><h1>{title}</h1></div>', unsafe_allow_html=True)
    if sub: hint(sub)

# ════════════════════════════════════════════════════════════════
#  安全な保存層 (SafeSheets)
#   * 一時的な通信エラー(429/タイムアウト等)は自動リトライ
#   * 保存に失敗したらトレースバックではなく分かりやすいエラーを表示して処理を止める
#   * 製造記録・入荷記録の「同一内容の連続登録(ダブルタップ)」を防止
# ════════════════════════════════════════════════════════════════
_TRANSIENT_KEYS = ("429", "quota", "rate", "timeout", "timed out", "503", "500", "502", "504", "connection", "temporar", "reset by peer")

def _is_transient(e):
    s = str(e).lower()
    return any(k in s for k in _TRANSIENT_KEYS)

def _write_signature(name, args, kwargs):
    skip = ("ID", "No", "登録日時")
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items() if not str(k).endswith(skip)}
        if isinstance(o, (list, tuple)):
            return [clean(x) for x in o]
        return o
    try:
        return hashlib.md5(json.dumps([name, clean(list(args)), clean(kwargs)], ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
    except Exception:
        return None

_WRITE_GUARD = {"save_recipes": "recipes", "save_brewing": "brewing", "save_arrivals": "arrivals", "save_materials": "materials",
                "save_supplies": "supplies", "save_inspectors": "inspectors", "save_order_points": "order_points", "save_vendors": "vendors"}

class _SafeSheets:
    DEDUP_WRITES = ("append_brewing", "append_arrival")
    DEDUP_SECONDS = 10

    def __init__(self, mod):
        self._m = mod

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if self._m is None or not hasattr(self._m, name):
            raise AttributeError(name)
        fn = getattr(self._m, name)
        if not callable(fn):
            return fn
        is_write = name.startswith(("append_", "save_", "delete_", "update_"))

        def wrapper(*a, **k):
            if name in self.DEDUP_WRITES:
                sig = _write_signature(name, a, k)
                last = st.session_state.get("_last_write")
                if sig and last and last[0] == sig and time.time() - last[1] < self.DEDUP_SECONDS:
                    st.warning("⚠️ 直前に同じ内容を登録済みのため、二重登録を防止しました。")
                    st.stop()
                if sig:
                    st.session_state["_last_write"] = (sig, time.time())
            if name == "save_recipes" and a:
                try:
                    a = (recipes_to_sheet_format(a[0]),) + tuple(a[1:])
                    _new_ing = sum(len(_recipe_items(r.get("配合JSON"))) for r in a[0])
                    _cur_ing = sum(len(_recipe_items(r.get("配合JSON"))) for r in ((globals().get("dataset") or {}).get("recipes") or []))
                except Exception:
                    _new_ing = _cur_ing = 0
                if _cur_ing and not _new_ing and not st.session_state.get("_allow_shrink_write"):
                    st.error("🛑 保存を中止しました：すべての配合の原料・比率が空になる内容です。誤操作・データ消失を防ぐため止めています。")
                    st.stop()
            if is_write and name in _WRITE_GUARD and a:
                try:
                    _cur = (globals().get("dataset") or {}).get(_WRITE_GUARD[name]) or []
                    _n_cur, _n_new = len(_cur), len(a[0])
                except Exception:
                    _n_cur = _n_new = 0
                if _n_cur and (_n_new == 0 or (_n_cur >= 4 and _n_new < _n_cur * 0.5)) and not st.session_state.get("_allow_shrink_write"):
                    st.error(f"🛑 保存を中止しました（{name}）：現在 {_n_cur} 件あるデータが {_n_new} 件になる内容です。誤操作・データ消失を防ぐため止めています。"
                             "意図した操作の場合は「🛟 バックアップ・復旧」→「詳細設定」で許可してから、もう一度保存してください。")
                    st.stop()
            last_err = None
            for attempt in range(3):
                try:
                    return fn(*a, **k)
                except Exception as e:  # noqa
                    last_err = e
                    if attempt < 2 and _is_transient(e):
                        time.sleep(0.8 * (attempt + 1))
                        continue
                    break
            if is_write:
                st.session_state.pop("_last_write", None)
                st.error(f"💥 保存に失敗しました（{name}）。入力内容は消えていません。通信状態を確認してもう一度お試しください。")
                with st.expander("エラー詳細（管理者向け）"):
                    st.code("".join(traceback.format_exception(type(last_err), last_err, last_err.__traceback__)))
                st.stop()
            raise last_err
        return wrapper

sheets = _SafeSheets(_sheets_mod)

# ════════════════════════════════════════════════════════════════
#  データロード & 統合キャッシュ（高速化：vendors / corrections / attachments を統合）
# ════════════════════════════════════════════════════════════════
CACHE_TTL_SEC = 180  # 3分自動更新（保存時・手動更新時は即クリア）

def flash(msg, kind="success"):
    """次回の再描画で画面上部に表示するメッセージ（sleepで待たずに済む）"""
    st.session_state["_flash"] = (msg, kind)

def refresh():
    st.cache_data.clear()
    st.session_state.pop("_derived_cache", None)
    st.rerun()

def done(msg, kind="success"):
    flash(msg, kind)
    refresh()

@st.cache_data(ttl=CACHE_TTL_SEC, show_spinner="データを読み込み中...")
def load_all_datasets():
    required = {
        "arrivals": "load_arrivals", "brewing": "load_brewing", "adjustments": "load_adjustments",
        "supplies": "load_supplies", "supply_logs": "load_supply_logs", "materials": "load_materials",
        "makers": "load_makers", "inspectors": "load_inspectors", "order_points": "load_order_points",
        "recipes": "load_recipes", "recipe_logs": "load_recipe_logs",
    }
    optional = {
        "grades": "load_grades",
        "purchase_orders": "load_purchase_orders",
        "vendors": "load_vendors",
        "brew_corrections_raw": "load_brewing_corrections",
    }
    out = {}
    for key, fn in required.items():
        out[key] = getattr(sheets, fn)()           # 失敗時は例外 → キャッシュされない
    for key, fn in optional.items():
        if hasattr(sheets, fn):
            try: out[key] = getattr(sheets, fn)()
            except Exception: out[key] = [] if key != "grades" else None
        else:
            out[key] = None
    out["_loaded_at"] = now_jst().strftime("%H:%M:%S")
    out["_load_id"] = time.time_ns()
    return out

@st.cache_data(ttl=CACHE_TTL_SEC, show_spinner=False)
def _load_attachments_cached(load_id):
    if not hasattr(sheets, "load_attachments"): return None
    try: return list(sheets.load_attachments() or [])
    except Exception: return []

if _sheets_mod is None:
    st.error("🚨 sheets.py を読み込めませんでした。app.py と同じフォルダに sheets.py があるか確認してください。")
    with st.expander("エラー詳細（管理者向け）"):
        st.code(str(_SHEETS_IMPORT_ERROR))
    st.stop()

try:
    dataset = load_all_datasets()
except Exception as _load_err:
    st.error("🚨 データの読み込みに失敗しました。通信状態を確認し、「再読み込み」を押してください。")
    if st.button("🔄 再読み込み", type="primary"):
        refresh()
    with st.expander("エラー詳細（管理者向け）"):
        st.code("".join(traceback.format_exception(type(_load_err), _load_err, _load_err.__traceback__)))
    st.stop()

_DATE_RE = re.compile(r"^\s*(\d{4})\s*[/\-.年]\s*(\d{1,2})\s*[/\-.月]\s*(\d{1,2})")

def parse_any_date(s):
    """「2026-11-06」「2026/4/14」「2026年4月14日」など → date（読めなければ None）"""
    m = _DATE_RE.match(str(s or ""))
    if not m: return None
    try: return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
    except Exception: return None

def norm_date_str(s):
    d = parse_any_date(s)
    return d.isoformat() if d else str(s or "").strip()

_LOAD_ID = dataset.get("_load_id", 0)
arrivals = dataset.get("arrivals") or []
vendors = list(dataset.get("vendors") or [])
adjustments = dataset.get("adjustments") or []
supplies = dataset.get("supplies") or []
supply_logs = dataset.get("supply_logs") or []
materials = dataset.get("materials") or []
makers = dataset.get("makers") or []
inspectors = dataset.get("inspectors") or []
order_points = dataset.get("order_points") or {}
recipes_raw = dataset.get("recipes") or []
recipe_logs = dataset.get("recipe_logs") or []
grades_data = dataset.get("grades")
purchase_orders_data = dataset.get("purchase_orders")

# セッション内派生キャッシュ（同じデータ読み込み世代の間は重い再計算をスキップ）
_DC = st.session_state.get("_derived_cache")
if not _DC or _DC.get("_load_id") != _LOAD_ID:
    _DC = {"_load_id": _LOAD_ID}
    _DC["brewing"] = [{**_b, "仕込日": norm_date_str(_b.get("仕込日"))} for _b in (dataset.get("brewing") or [])]
    st.session_state["_derived_cache"] = _DC
brewing = _DC["brewing"]

def parse_op_data(raw_val):
    pt, wt = 0, 20
    try:
        if isinstance(raw_val, str):
            if raw_val.strip().startswith("{"):
                d = json.loads(raw_val)
                pt, wt = int(float(d.get("pt", 0))), int(float(d.get("wt", 20)))
            else:
                m_pt = re.search(r"発注点:([\d\.]+)袋", raw_val); m_wt = re.search(r"重量:([\d\.]+)kg", raw_val)
                if m_pt: pt = int(float(m_pt.group(1)))
                if m_wt: wt = int(float(m_wt.group(1)))
        else: pt = int(float(raw_val))
    except Exception: pass
    return pt, wt

def get_material_image(op_dict, mat_name): return op_dict.get(f"__IMAGE_{mat_name}__", "")
def get_active_lots_from_master(op_dict, mat_name):
    v = op_dict.get(f"__ACTIVE_LOTS_{mat_name}__", "")
    if v:
        try: return json.loads(v)
        except Exception: pass
    return []

def parse_lime_config(op_dict, product_name=None):
    c = {"start_month": 6, "end_month": 9, "add_ratio": 0.01, "reason": "夏場の高温対策"}
    try:
        v = op_dict.get(f"__LIME_CONFIG_{product_name}__", "") if product_name else ""
        if not v: v = op_dict.get("__LIME_CONFIG__", "")
        if v:
            m_s = re.search(r"開始:(\d+)月", v); m_e = re.search(r"終了:(\d+)月", v); m_r = re.search(r"割合:([\d\.]+)", v); m_reason = re.search(r"理由:(.+?)(?:,|$)", v)
            if m_s: c["start_month"] = int(m_s.group(1))
            if m_e: c["end_month"] = int(m_e.group(1))
            if m_r: c["add_ratio"] = float(m_r.group(1))
            if m_reason: c["reason"] = m_reason.group(1).strip()
    except Exception: pass
    return c

def parse_grade_list(op_dict):
    if grades_data is not None: return grades_data
    try:
        v = op_dict.get("__GRADE_LIST__", "")
        if v: return [str(x).strip() for x in json.loads(v)] if v.strip().startswith("[") else [str(x).strip() for x in v.split(",") if str(x).strip()]
    except Exception: pass
    return []

def safe_parse_recipe(r_val):
    if not r_val: return []
    if isinstance(r_val, str) and r_val.strip().startswith("["):
        try: return json.loads(r_val)
        except Exception: pass
    items = []
    if isinstance(r_val, str):
        for p in r_val.split(","):
            if ":" in p:
                mat, rat = p.split(":", 1)
                try: items.append({"原料名": mat.strip(), "比率": float(rat.replace("%", "").strip())})
                except Exception: pass
    return items

def safe_parse_seasoning_recipe(r_val):
    if not r_val: return []
    if isinstance(r_val, str) and r_val.strip().startswith("["):
        try: return [{**it, "希釈倍率": it.get("希釈倍率", it.get("比率", 0))} for it in json.loads(r_val)]
        except Exception: pass
    items = []
    if isinstance(r_val, str):
        for p in r_val.split(","):
            if ":" in p:
                mat, rat = p.split(":", 1)
                try: items.append({"原料名": mat.strip(), "希釈倍率": float(rat.replace("倍", "").strip())})
                except Exception: pass
    return items

# ── 製造記録の「その他添加物」(原料ごとの投入量+ロット) の解析 ───────────────
_ING_SPLIT = re.compile(r",\s*(?=[^,]+?:[\d\.]+kg\()")
_ING_ITEM = re.compile(r"^(.+?):([\d\.]+)kg\((.*)\)$")
_LOT_RATIO_TAIL = re.compile(r"\(\s*[\d\.]+\s*%\s*\)?\s*$")

def clean_lot(x):
    """ロット表記から「(50%)」「(50.0%)」「(50.0%」などのブレンド比率を取り除く"""
    return _LOT_RATIO_TAIL.sub("", str(x).strip()).strip()

def split_lots(lot_str):
    out = []
    for x in str(lot_str or "").split(","):
        l = clean_lot(x)
        if l and l != "─": out.append(l)
    return out

def sanitize_lot(s):
    """ロットNo入力の安全化（カンマ・括弧・改行は記録形式を壊すため置換）"""
    s = str(s or "").strip()
    s = re.sub(r"[,，、\r\n]", "-", s)
    s = s.replace("(", "（").replace(")", "）")
    return s

_ING_LOOSE = re.compile(r"(?:^|[,、，/／\n])\s*([^,、，/／:：()\n]+?)\s*[:：]\s*([\d\.]+)\s*kg\s*(?:\(((?:[^()]|\([^()]*\))*)\))?")

def _parse_ingredients_loose(r_val):
    out = []
    for m in _ING_LOOSE.finditer(str(r_val)):
        try: out.append({"原料名": m.group(1).strip(), "kg": float(m.group(2)), "lot": (m.group(3) or "").strip() or "─"})
        except Exception: pass
    return out

def parse_brewing_ingredients(r_val):
    if not r_val: return []
    if isinstance(r_val, str) and r_val.strip().startswith("["):
        try: return json.loads(r_val)
        except Exception: pass
    items = []
    if isinstance(r_val, str):
        for p in _ING_SPLIT.split(r_val.strip()):
            m = _ING_ITEM.match(p.strip())
            if m: items.append({"原料名": m.group(1).strip(), "kg": float(m.group(2)), "lot": m.group(3).strip()})
        loose = _parse_ingredients_loose(r_val)
        if len(loose) > len(items): items = loose
    return items

def format_ingredient_breakdown(r_val):
    items = parse_brewing_ingredients(r_val)
    if not items: return ""
    parts = []
    for it in items:
        n = str(it.get("原料名", "")).strip()
        kg = it.get("kg", 0)
        lot = str(it.get("lot", "")).strip()
        if not n: continue
        lot_txt = f"({lot})" if lot and lot != "─" else ""
        parts.append(f"{n} {fmt_kg(kg)}kg{lot_txt}")
    return " / ".join(parts)

def is_lime_boost_active(cfg, t_date=None):
    if t_date is None: t_date = today_jst()
    m, s, e = t_date.month, int(cfg.get("start_month", 6)), int(cfg.get("end_month", 9))
    return s <= m <= e if s <= e else (m >= s or m <= e)

def save_grade_list(op_dict, g_list):
    if hasattr(sheets, "save_grades"): sheets.save_grades(g_list)
    else: d = dict(op_dict); d["__GRADE_LIST__"] = ", ".join(g_list); sheets.save_order_points(d)

def is_konjac_material(name):
    s = str(name); s_hira = "".join(chr(ord(c)-0x60) if "ァ"<=c<="ヶ" else c for c in s)
    return ("こんにゃく" in s_hira) or ("蒟蒻" in s) or ("konnyaku" in s.lower())

def parse_purchase_orders(op_dict):
    if purchase_orders_data is not None: return purchase_orders_data
    try:
        v = op_dict.get("__PURCHASE_ORDERS__", "")
        if v and v.startswith("["): return json.loads(v)
    except Exception: pass
    return []

def fresh_purchase_orders():
    """保存直前に最新の発注一覧を取り直す（複数端末の同時操作で上書きしないため）"""
    try:
        if hasattr(sheets, "load_purchase_orders"):
            return list(sheets.load_purchase_orders() or [])
        d = sheets.load_order_points() or {}
        v = d.get("__PURCHASE_ORDERS__", "")
        return json.loads(v) if v and v.startswith("[") else []
    except Exception:
        return [dict(o) for o in parse_purchase_orders(order_points)]

def save_purchase_orders(op_dict, o_list):
    if hasattr(sheets, "save_purchase_orders"): sheets.save_purchase_orders(o_list)
    else: d = dict(op_dict); d["__PURCHASE_ORDERS__"] = json.dumps(o_list, ensure_ascii=False); sheets.save_order_points(d)

BIG_CAT_ICONS = {"プラント": "🏭", "OKM": "🟦", "手詰め": "✋"}
SUB_CAT_ICONS = {"白": "⚪", "黒": "⚫", "耐冷": "❄️", "ショクカイ": "🍽️", "めん": "🍜", "おでん": "🍢", "その他": "📦"}
_ICON_POOL = ["🔵", "🟢", "🟡", "🟣", "🟠", "🔴", "🟤", "🔷", "🔶", "🔹", "🔸", "⬛", "⬜", "🟥", "🟩", "🟦"]
_PRODUCT_ICON_POOL = ["🍥", "🥢", "🌿", "🎍", "🧊", "🍡", "🧵", "🏷️", "📌", "🧺", "🔖", "🧫"]

def _deterministic_icon(name, pool): return pool[sum(ord(ch) for ch in str(name)) % len(pool)]
def big_cat_icon(name): return BIG_CAT_ICONS.get(name, _deterministic_icon(name, _ICON_POOL))
def sub_cat_icon(name): return SUB_CAT_ICONS.get(name, _deterministic_icon(name, _ICON_POOL))
def product_icon(name): return _deterministic_icon(name, _PRODUCT_ICON_POOL)

_NUM_TRANS = str.maketrans("０１２３４５６７８９．－", "0123456789.-")

def to_float(v, default=0.0):
    if v is None: return default
    if isinstance(v, (int, float)):
        try:
            if v != v: return default
        except Exception: pass
        return float(v)
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "none"): return default
    s = s.translate(_NUM_TRANS).replace(",", "").replace("袋", "").replace("kg", "").replace("円", "").strip()
    try: return float(s)
    except Exception: return default

EPS_BAGS = 0.05
EPS_QTY = 0.05

def snap_zero(v, eps=EPS_BAGS):
    v = to_float(v)
    return 0.0 if abs(v) < eps else v

def fmt_kg(val):
    if val is None or val == "": return "0"
    try: v = float(val); return f"{int(v)}" if v.is_integer() else f"{v:.2f}".rstrip('0').rstrip('.')
    except Exception: return str(val)

def fmt_yen(val):
    try:
        v = float(val)
        return "0" if v != v else f"{v:,.0f}"
    except Exception: return "0"

def fmt_df_numeric(df, cols):
    d = df.copy()
    for c in cols:
        if c in d.columns: d[c] = d[c].apply(fmt_kg)
    return d

def ensure_cols(df, cols, fill=""):
    d = df.copy()
    for c in cols:
        if c not in d.columns: d[c] = fill
    return d

def _lot_date_sort_key(d_str):
    try: return datetime.strptime(str(d_str).strip(), "%Y-%m-%d")
    except Exception: return datetime.max

# ════════════════════════════════════════════════════════════════
#  在庫計算（高速インデックス化＋セッション内キャッシュ）
# ════════════════════════════════════════════════════════════════
def _build_inventory_bundle():
    inv = {}
    for a in arrivals:
        ano = str(a.get("入荷No", "")).strip()
        if not ano: continue
        inv[ano] = {
            "入荷No": ano, "入荷日": str(a.get("入荷日", "")).strip() or "-", "ロットNo": str(a.get("ロットNo", "")).strip(), "原料種別": str(a.get("原料種別", "")).strip(),
            "メーカー": str(a.get("メーカー", "")).strip(), "グレード": str(a.get("グレード", "")).strip(),
            "1袋重量": round(to_float(a.get("1袋重量(kg)"), 20.0) or 20.0, 3), "入荷袋数": round(to_float(a.get("袋数")), 3), "使用量(kg)": 0.0, "調整袋数": 0.0
        }
    for adj in adjustments:
        ano = str(adj.get("入荷No", "")).strip()
        if ano in inv:
            inv[ano]["調整袋数"] += to_float(adj.get("調整袋数"))
    idx_key, idx_lot = {}, {}
    for ano, v in sorted(inv.items(), key=lambda kv: (_lot_date_sort_key(kv[1]["入荷日"]), kv[0])):
        idx_key.setdefault((v["原料種別"], v["ロットNo"]), []).append(ano)
        idx_lot.setdefault(v["ロットNo"], []).append(ano)
    def _allocate(targets, kg):
        remaining = kg
        for i, ano in enumerate(targets):
            v = inv[ano]
            cap = (v["入荷袋数"] + v["調整袋数"]) * v["1袋重量"] - v["使用量(kg)"]
            take = remaining if i == len(targets) - 1 else min(max(cap, 0.0), remaining)
            v["使用量(kg)"] += take
            remaining -= take
            if remaining <= 1e-9: break
    for b in brewing:
        for item in parse_brewing_ingredients(b.get("その他添加物", "")):
            name = str(item.get("原料名", "")).strip()
            kg = to_float(item.get("kg"))
            lots = split_lots(item.get("lot", ""))
            if kg <= 0 or not lots: continue
            share = kg / len(lots)
            for l in lots:
                targets = idx_key.get((name, l)) or idx_lot.get(l) or []
                if targets: _allocate(targets, share)
    totals_kg, totals_bag = {}, {}
    lot_rem, lot_stk, lot_date = {}, {}, {}
    inv_by_mat = {}
    for v in inv.values():
        bpk = v["1袋重量"] if v["1袋重量"] > 0 else 20.0
        v["使用袋数"] = v["使用量(kg)"] / bpk
        raw_bags = round(v["入荷袋数"] - v["使用袋数"] + v["調整袋数"], 4)
        v["理論残(袋)"] = raw_bags
        raw_bags = snap_zero(raw_bags, EPS_BAGS)
        v["現在庫(袋)"] = max(raw_bags, 0.0)
        v["現在庫(kg)"] = round(v["現在庫(袋)"] * bpk, 3)
        m, l = v["原料種別"], v["ロットNo"]
        k = (m, l)
        totals_kg[m] = totals_kg.get(m, 0.0) + v["現在庫(kg)"]
        totals_bag[m] = totals_bag.get(m, 0.0) + v["現在庫(袋)"]
        lot_rem[k] = lot_rem.get(k, 0.0) + v["理論残(袋)"]
        pb, pk = lot_stk.get(k, (0.0, 0.0))
        lot_stk[k] = (pb + v["現在庫(袋)"], pk + v["現在庫(kg)"])
        if k not in lot_date: lot_date[k] = v["入荷日"]
        inv_by_mat.setdefault(m, []).append(v)
    active_lots_by_mat, lots_for_mat = {}, {}
    for m, lst in inv_by_mat.items():
        seen, act, act_rows = set(), [], []
        for v in lst:
            l = v["ロットNo"]
            if v["現在庫(袋)"] > 0 and round(lot_rem.get((m, l), 0.0), 2) > 0:
                act_rows.append(v)
                if l not in seen:
                    seen.add(l); act.append(l)
        active_lots_by_mat[m] = act
        act_rows.sort(key=lambda v: v["現在庫(袋)"], reverse=True)
        lots_for_mat[m] = act_rows
    sup_inv = {s.get("資材ID"): to_float(s.get("初期在庫")) for s in supplies}
    for log in supply_logs:
        sid, qty, act = log.get("資材ID"), to_float(log.get("数量")), log.get("処理")
        if sid in sup_inv:
            if act == "入荷": sup_inv[sid] += qty
            elif act == "使用": sup_inv[sid] -= qty
    for sid in list(sup_inv.keys()):
        sup_inv[sid] = max(snap_zero(sup_inv[sid], EPS_QTY), 0.0)
    return {
        "inv": inv, "totals_kg": totals_kg, "totals_bag": totals_bag,
        "lot_rem": lot_rem, "lot_stk": lot_stk, "lot_date": lot_date,
        "active_lots_by_mat": active_lots_by_mat, "lots_for_mat": lots_for_mat,
        "sup_inv": sup_inv,
    }

def get_inventory():
    return inventory_data

if "inv_bundle" not in _DC:
    _DC["inv_bundle"] = _build_inventory_bundle()
_IB = _DC["inv_bundle"]
inventory_data = _IB["inv"]
type_totals_kg = _IB["totals_kg"]
type_totals_bag = _IB["totals_bag"]
_LOT_REM = _IB["lot_rem"]
_LOT_STK = _IB["lot_stk"]
_LOT_DATE = _IB["lot_date"]
_ACTIVE_LOTS_BY_MAT = _IB["active_lots_by_mat"]
_LOTS_FOR_MAT = _IB["lots_for_mat"]
_SUP_INV = _IB["sup_inv"]

def negative_stock_lots(include_ignored=False):
    ig = set() if include_ignored else _neg_ignored_set()
    return [v for v in inventory_data.values() if v["理論残(袋)"] < -EPS_BAGS and f"{v['原料種別']}|{v['ロットNo']}" not in ig]

def _lot_remaining(mat, lot):
    return _LOT_REM.get((mat, lot), 0.0)

def _get_active_lots(mat):
    return _ACTIVE_LOTS_BY_MAT.get(mat, [])

def lot_stock(mat, lot):
    return _LOT_STK.get((mat, lot), (0.0, 0.0))

def sorted_supplies(sup_list=None):
    if sup_list is None and "sorted_supplies" in _DC:
        return _DC["sorted_supplies"]
    sup_list_src = supplies if sup_list is None else sup_list
    def _key(s):
        o = s.get("表示順", "")
        o = to_float(o, default=None) if str(o).strip() != "" else None
        return (o is None, o if o is not None else 0.0)
    res = sorted(sup_list_src, key=_key)
    if sup_list is None:
        _DC["sorted_supplies"] = res
    return res

def sorted_materials():
    return [m for m in materials if not str(m).startswith("__")]

def get_lots_for_material(mat):
    return _LOTS_FOR_MAT.get(mat, [])

def get_supply_inventory():
    return _SUP_INV

def low_stock_materials():
    out = []
    for m in sorted_materials():
        pt, _ = parse_op_data(order_points.get(m, 0.0))
        cur = type_totals_bag.get(m, 0.0)
        if pt > 0 and cur < pt: out.append((m, cur, pt))
    return out

def low_stock_supplies():
    inv = get_supply_inventory()
    out = []
    for s in sorted_supplies():
        pt = to_float(s.get("発注点"), 0.0)
        cur = inv.get(s.get("資材ID"), 0.0)
        if pt > 0 and cur <= pt: out.append((s.get("資材名"), cur, pt))
    return out

def pending_orders_list():
    return [o for o in parse_purchase_orders(order_points) if o.get("ステータス") not in ("入荷済み", "取消")]

def overdue_orders_list():
    t = str(today_jst())
    return [o for o in pending_orders_list() if o.get("納品予定日") and str(o["納品予定日"]) < t]

# ════════════════════════════════════════════════════════════════
#  カスタムUIコンポーネント
# ════════════════════════════════════════════════════════════════
def render_amount_adjuster(title, calc_val, p_key):
    lst_key = f"last_calc_{p_key}"
    last_calc, calc_val = st.session_state.get(lst_key, None), round(calc_val, 2)
    if (last_calc is None) or (abs(float(last_calc) - float(calc_val)) > 1e-6):
        st.session_state[p_key] = st.session_state[lst_key] = calc_val
    if p_key not in st.session_state: st.session_state[p_key] = calc_val
    return st.number_input(title, min_value=0.0, step=0.1, key=p_key, format="%.2f", help="自動計算値です。必要なら変更できます。")

def render_lot_selector(mat_name, lot_key):
    master_lots = set(get_active_lots_from_master(order_points, mat_name))
    all_active_lots = _get_active_lots(mat_name)
    ordered_lots = sorted(all_active_lots, key=lambda l: _lot_date_sort_key(_LOT_DATE.get((mat_name, l), "")))
    MANUAL_OPT = "✏️ 手入力する"
    label_of = {}
    for l in ordered_lots:
        bags = max(_lot_remaining(mat_name, l), 0.0)
        label_of[l] = f"{'📌 ' if l in master_lots else ''}{l} (入荷:{_LOT_DATE.get((mat_name, l), '不明')} / 残{fmt_kg(round(bags, 2))}袋)"
    options = [label_of[l] for l in ordered_lots] + [MANUAL_OPT]
    rev_label = {v: k for k, v in label_of.items()}
    widget_key = f"{lot_key}_select"
    if widget_key not in st.session_state or st.session_state[widget_key] not in options:
        st.session_state[widget_key] = options[0] if ordered_lots else MANUAL_OPT
    chosen_label = st.selectbox("📦 ロット（在庫あり・古い順）", options, key=widget_key)
    if chosen_label == MANUAL_OPT:
        m_in = st.text_input("✏️ ロットNoを入力", key=f"{lot_key}_manual_txt", placeholder="例: L12345")
        final_lot = sanitize_lot(m_in) if m_in.strip() else "─"
        if final_lot != "─" and (mat_name, final_lot) not in _LOT_DATE:
            st.caption("⚠️ このロットは入荷登録されていません（在庫は引かれません）。")
    else:
        final_lot = rev_label.get(chosen_label, "─")
    st.session_state[lot_key] = final_lot
    return final_lot

def render_operator_selector(operator_key):
    if not inspectors:
        st.caption("⚠️ 担当者が登録されていません。「担当者」タブで登録してください。")
        st.session_state[operator_key] = "未登録"
        return "未登録"
    if operator_key not in st.session_state or st.session_state[operator_key] not in inspectors:
        last_op = st.session_state.get("_last_operator")
        st.session_state[operator_key] = last_op if last_op in inspectors else inspectors[0]
    selected = st.selectbox("👨‍🏭 担当者", inspectors, key=operator_key)
    st.session_state["_last_operator"] = selected
    return selected

def render_excel_history_editor(full_records, filtered_df, id_col, editable_cols, numeric_cols, save_func, key_prefix, reload_func=None, audit=None):
    if filtered_df.empty:
        st.info("データがありません。")
        return
    edit_df = filtered_df[[id_col] + [c for c in editable_cols if c != id_col]].copy().reset_index(drop=True)
    for c in numeric_cols:
        if c in edit_df.columns: edit_df[c] = pd.to_numeric(edit_df[c], errors="coerce").fillna(0.0)
    edit_df[id_col] = edit_df[id_col].astype(str)
    hint("💡 セルをタップして直接編集できます。行左端のチェックで選択し🗑️で削除できます。")
    col_cfg = {id_col: st.column_config.TextColumn(id_col, disabled=True)}
    for c in numeric_cols:
        if c in edit_df.columns: col_cfg[c] = st.column_config.NumberColumn(c, format="%.2f")
    edited_df = st.data_editor(edit_df, num_rows="dynamic", use_container_width=True, hide_index=True, key=f"{key_prefix}_editor", column_config=col_cfg)
    diff_key = f"{key_prefix}_diff_pending"
    c_check, c_cancel = st.columns([2, 1])
    if c_check.button("🔍 変更内容を確認する", key=f"{key_prefix}_check_btn", use_container_width=True):
        orig_ids = set(edit_df[id_col])
        edited_clean = edited_df.copy()
        edited_clean[id_col] = edited_clean[id_col].astype(str).str.strip()
        valid_edited = edited_clean[edited_clean[id_col] != ""]
        orig_idx = edit_df.set_index(id_col)
        changed_rows = [row[id_col] for _, row in valid_edited.iterrows()
                        if row[id_col] in orig_ids and any(str(row[c]) != str(orig_idx.loc[row[id_col], c]) for c in editable_cols if c != id_col)]
        st.session_state[diff_key] = {
            "changed": changed_rows, "deleted": sorted(orig_ids - set(valid_edited[id_col])),
            "blank_new_rows": len(edited_clean) - len(valid_edited), "edited_df": edited_clean
        }
        st.rerun()
    if c_cancel.button("❌ 取消", key=f"{key_prefix}_cancel_btn", use_container_width=True):
        st.session_state.pop(diff_key, None)
        st.rerun()
    diff = st.session_state.get(diff_key)
    if diff:
        n_c, n_d, n_b = len(diff["changed"]), len(diff["deleted"]), diff["blank_new_rows"]
        if n_c == 0 and n_d == 0 and n_b == 0: st.info("変更はありませんでした。")
        else:
            msg = []
            if n_c: msg.append(f"✏️ 更新 {n_c}件：{', '.join(diff['changed'][:8])}{' ...' if n_c > 8 else ''}")
            if n_d: msg.append(f"🗑️ 削除 {n_d}件：{', '.join(diff['deleted'][:8])}{' ...' if n_d > 8 else ''}")
            st.markdown(f'<div style="background:{"#fdf1f1" if n_d else "#e6f2f1"}; border:2px solid {"#b91c1c" if n_d else "#0f766e"}; border-radius:10px; padding:14px; margin:10px 0;">{"<br>".join(msg)}</div>', unsafe_allow_html=True)
            del_ok = True
            if n_d:
                st.warning("削除した記録は元に戻せません。在庫・トレースの計算にも影響します。")
                del_ok = st.checkbox("削除内容を確認しました", key=f"{key_prefix}_del_ok")
            audit_reason, audit_op = "", None
            if audit is not None and (n_c or n_d):
                audit_reason = st.text_input("📝 修正理由（必須・修正記録に残ります）", key=f"{key_prefix}_audit_reason")
                audit_op = render_operator_selector(f"{key_prefix}_audit_op")
            if (n_c or n_d) and st.button("✅ この内容で確定保存する", type="primary", key=f"{key_prefix}_confirm_btn", use_container_width=True, disabled=(not del_ok) or (audit is not None and not audit_reason.strip())):
                base_records = full_records
                if reload_func is not None:
                    try: base_records = reload_func() or full_records
                    except Exception: base_records = full_records
                id_to_record = {str(r.get(id_col)): dict(r) for r in base_records}
                valid_edited = diff["edited_df"][diff["edited_df"][id_col] != ""]
                for _, row in valid_edited.iterrows():
                    if row[id_col] in id_to_record:
                        for c in editable_cols:
                            if c != id_col: id_to_record[row[id_col]][c] = to_float(row[c]) if c in numeric_cols else ("" if pd.isna(row[c]) else row[c])
                for rid in diff["deleted"]: id_to_record.pop(rid, None)
                if audit is not None:
                    audit({str(r.get(id_col)): dict(r) for r in base_records}, id_to_record, audit_reason.strip(), audit_op)
                save_func(list(id_to_record.values()))
                st.session_state.pop(diff_key, None)
                done("保存しました。")

def render_lot_inventory_manager(active_inv):
    hint("💡 棚卸し・在庫調整はこの表で行います。「現在庫(袋)」の数値を実際の数に書き換えてください。**「0」にすれば確実にゼロになります。**")
    mats = sorted({v["原料種別"] for v in active_inv})
    c_f1, c_f2 = st.columns([1, 1])
    f_mat = c_f1.selectbox("🔎 原料で絞り込み", ["すべて"] + mats, key="lot_inv_mat_filter")
    f_kw = c_f2.text_input("🔎 ロットNo検索", key="lot_inv_kw", placeholder="例: L123")
    rows = [v for v in active_inv if (f_mat == "すべて" or v["原料種別"] == f_mat) and (not f_kw.strip() or f_kw.strip().lower() in v["ロットNo"].lower())]
    rows = sorted(rows, key=lambda v: (v["原料種別"], v["入荷日"]))
    if not rows:
        st.info("条件に合う在庫がありません。")
        return
    orig_map = {v["入荷No"]: v for v in rows}
    df_edit = pd.DataFrame([{"入荷No": v["入荷No"], "入荷日": v["入荷日"], "原料種別": v["原料種別"], "メーカー": v["メーカー"], "ロットNo": v["ロットNo"], "現在庫(袋)": round(v["現在庫(袋)"], 3), "🗑️ 削除(在庫0に)": False} for v in rows])
    col_cfg = {c: st.column_config.TextColumn(c, disabled=True) for c in ["入荷No", "入荷日", "原料種別", "メーカー", "ロットNo"]}
    col_cfg["現在庫(袋)"] = st.column_config.NumberColumn("現在庫(袋)【編集可】", format="%.3f", min_value=0.0, step=0.1)
    edited_df = st.data_editor(df_edit, use_container_width=True, hide_index=True, num_rows="fixed", key=f"lot_inv_editor_{f_mat}_{f_kw}", column_config=col_cfg)
    diff_key = "lot_inv_diff_pending"
    c_check, c_cancel = st.columns([2, 1])
    if c_check.button("🔍 変更内容を確認する", key="lot_inv_check_btn", use_container_width=True):
        changes = []
        for _, r in edited_df.iterrows():
            ano = str(r["入荷No"])
            orig = orig_map.get(ano)
            if not orig: continue
            del_flag = bool(r.get("🗑️ 削除(在庫0に)", False))
            theo = to_float(orig["現在庫(袋)"])
            if del_flag:
                diff = -theo
                new_bags = 0.0
            else:
                new_bags = max(0.0, to_float(r["現在庫(袋)"]))
                if new_bags < EPS_BAGS: new_bags = 0.0
                diff = new_bags - theo
            if del_flag or abs(diff) > 0.005:
                diff = round(diff, 4)
                if abs(diff) < 1e-9: continue
                changes.append({"入荷No": ano, "ロットNo": orig["ロットNo"], "原料種別": orig["原料種別"], "旧在庫": theo, "新在庫": new_bags, "差分": diff, "削除": del_flag})
        st.session_state[diff_key] = changes
        st.rerun()
    if c_cancel.button("❌ 取消", key="lot_inv_cancel_btn", use_container_width=True):
        st.session_state.pop(diff_key, None); st.rerun()
    changes = st.session_state.get(diff_key)
    if changes is not None:
        if not changes: st.info("変更はありませんでした。")
        else:
            msg_lines = [f"{'🗑️ 0設定' if c['削除'] or c['新在庫']==0 else '✏️ 編集'} {c['原料種別']} ロット:{c['ロットNo']} {fmt_kg(c['旧在庫'])}袋 → {fmt_kg(c['新在庫'])}袋" for c in changes]
            st.markdown(f'<div style="background:#fdf1f1; border:2px solid #b91c1c; border-radius:10px; padding:14px; margin:10px 0;">{"<br>".join(msg_lines)}</div>', unsafe_allow_html=True)
            reason_txt = st.text_input("変更理由 (任意)", key="lot_inv_reason")
            op = render_operator_selector("lot_inv_op")
            if st.button("✅ 確定保存する（履歴に記録）", type="primary", key="lot_inv_confirm_btn", use_container_width=True):
                if not hasattr(sheets, "append_adjustment"):
                    st.error("sheets.append_adjustment が見つかりません。")
                else:
                    for i, c in enumerate(changes):
                        sheets.append_adjustment({
                            "調整ID": f"ADJ-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{i}", "入荷No": c["入荷No"], "調整日": str(today_jst()),
                            "調整袋数": c["差分"], "理由": f"【棚卸】{fmt_kg(c['旧在庫'])}→{fmt_kg(c['新在庫'])} {reason_txt}".strip(),
                            "担当者": op, "登録日時": now_jst().isoformat()
                        })
                    st.session_state.pop(diff_key, None)
                    done(f"{len(changes)}件の棚卸変更を保存しました。")# ════════════════════════════════════════════════════════════════
#  記録確認・帳票ヘルパー（期間に 直近90日 / 直近12ヶ月 / 今年 / 昨年 を追加）
# ════════════════════════════════════════════════════════════════
PERIOD_CHOICES = ["今日", "昨日", "今週", "今月", "先月", "直近30日", "直近90日", "直近12ヶ月", "今年", "昨年", "全期間", "期間を指定"]

def _resolve_period_choice(sel, key):
    t = today_jst()
    if sel == "今日": return t, t
    if sel == "昨日": y = t - timedelta(days=1); return y, y
    if sel == "今週": return t - timedelta(days=t.weekday()), t
    if sel == "今月": return t.replace(day=1), t
    if sel == "先月":
        last_end = t.replace(day=1) - timedelta(days=1)
        return last_end.replace(day=1), last_end
    if sel == "直近30日": return t - timedelta(days=29), t
    if sel == "直近90日": return t - timedelta(days=89), t
    if sel == "直近12ヶ月": return t - timedelta(days=364), t
    if sel == "今年": return date(t.year, 1, 1), t
    if sel == "昨年": return date(t.year - 1, 1, 1), date(t.year - 1, 12, 31)
    if sel == "全期間": return None, None
    c1, c2 = st.columns(2)
    s = c1.date_input("開始日", value=t.replace(day=1), key=f"{key}_ps")
    e = c2.date_input("終了日", value=t, key=f"{key}_pe")
    if s > e: st.warning("開始日が終了日より後になっています。"); s, e = e, s
    return s, e

def period_picker(key, default="今月"):
    """期間のワンタッチ選択 → (開始日, 終了日)。全期間は (None, None)"""
    sel = st.radio("📅 期間", PERIOD_CHOICES, index=PERIOD_CHOICES.index(default), horizontal=True, key=f"{key}_period")
    return _resolve_period_choice(sel, key)

def period_select(key, default="直近30日"):
    """期間をプルダウン1つで選ぶ（「期間を指定」のときだけ日付入力）→ (開始日, 終了日)。全期間は (None, None)"""
    sel = st.selectbox("📅 期間", PERIOD_CHOICES, index=PERIOD_CHOICES.index(default), key=f"{key}_psel")
    return _resolve_period_choice(sel, f"{key}_sel")

def in_period(series, s, e):
    dt = pd.to_datetime(series, errors="coerce")
    if s is None: return pd.Series(True, index=series.index)
    return (dt >= pd.Timestamp(s)) & (dt < pd.Timestamp(e) + pd.Timedelta(days=1))

def keyword_mask(df, cols, kw):
    kw = str(kw or "").strip().lower()
    if not kw: return pd.Series(True, index=df.index)
    m = pd.Series(False, index=df.index)
    pat = re.escape(kw)
    for c in cols:
        if c in df.columns: m = m | df[c].astype(str).str.lower().str.contains(pat, na=False)
    return m

def build_usage_df(brew_records, use_cache=False):
    """製造記録 → 原料ごとの使用明細（ロットの入荷日・メーカー・グレード付き）"""
    if use_cache and "usage_all" in _DC:
        return _DC["usage_all"]
    arr_by_key, arr_by_lot = {}, {}
    for a in arrivals:
        lot = str(a.get("ロットNo", "")).strip()
        if not lot: continue
        arr_by_key.setdefault((str(a.get("原料種別", "")).strip(), lot), a)
        arr_by_lot.setdefault(lot, a)
    rows = []
    for b in brew_records:
        for it in parse_brewing_ingredients(b.get("その他添加物", "")):
            name = str(it.get("原料名", "")).strip()
            lots = split_lots(it.get("lot", "")) or ["─"]
            kg = to_float(it.get("kg")) / len(lots)
            for l in lots:
                a = arr_by_key.get((name, l)) or arr_by_lot.get(l) or {}
                rows.append({
                    "仕込日": b.get("仕込日", ""), "仕込No": b.get("仕込No", ""), "品名": b.get("品名", ""), "担当者": b.get("メーカー", ""),
                    "原料名": name, "投入量(kg)": round(kg, 3), "ロットNo": l,
                    "入荷No": a.get("入荷No", ""), "入荷日": a.get("入荷日", ""), "入荷メーカー": a.get("メーカー", ""), "グレード": a.get("グレード", ""),
                })
    cols = ["仕込日", "仕込No", "品名", "担当者", "原料名", "投入量(kg)", "ロットNo", "入荷No", "入荷日", "入荷メーカー", "グレード"]
    df = pd.DataFrame(rows, columns=cols)
    if use_cache:
        _DC["usage_all"] = df
    return df

def _py(v):
    try:
        if v is None or (isinstance(v, float) and v != v): return ""
        if hasattr(v, "item"): return v.item()
        if isinstance(v, (pd.Timestamp, datetime)): return v.strftime("%Y-%m-%d %H:%M")
    except Exception: pass
    return v

def make_excel(sheets_dict, title=None):
    """{シート名: DataFrame} → 見やすく整形したxlsxのbytes。openpyxl未導入ならNone"""
    if not HAS_OPENPYXL: return None
    wb = Workbook(); first = True
    head_fill = PatternFill("solid", fgColor="0F766E")
    thin = Side(style="thin", color="CBD5E1")
    for name, df in sheets_dict.items():
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = str(name)[:31]
        cols = list(df.columns)
        for ci, h in enumerate(cols, 1):
            c = ws.cell(row=1, column=ci, value=str(h))
            c.font = Font(bold=True, color="FFFFFF"); c.fill = head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        for ri, row in enumerate(df.itertuples(index=False), 2):
            for ci, v in enumerate(row, 1):
                c = ws.cell(row=ri, column=ci, value=_py(v))
                c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
                c.alignment = Alignment(vertical="top", wrap_text=isinstance(c.value, str) and len(c.value) > 40)
        for ci, h in enumerate(cols, 1):
            width = max([len(str(h)) * 2] + [min(len(str(_py(x))), 60) for x in df[h].head(200).tolist()] + [8]) + 2
            ws.column_dimensions[get_column_letter(ci)].width = min(max(width, 10), 70)
        ws.freeze_panes = "A2"
        if len(df): ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(df) + 1}"
    buf = BytesIO(); wb.save(buf)
    return buf.getvalue()

def download_buttons(sheets_dict, base_name, key):
    """高速化：CSVは即出力、Excelは作成ボタン押下時のみ構築して毎リランの重さを回避"""
    c1, c2 = st.columns(2)
    first_df = next(iter(sheets_dict.values()))
    if HAS_OPENPYXL:
        sig = hashlib.md5(f"{base_name}_{sum(len(d) for d in sheets_dict.values())}_{_LOAD_ID}".encode()).hexdigest()[:8]
        xk = f"_xl_ready_{key}_{sig}"
        if st.session_state.get(xk):
            xl = make_excel(sheets_dict)
            c1.download_button("⬇️ Excel帳票をダウンロード", data=xl, file_name=f"{base_name}.xlsx", type="primary", use_container_width=True, key=f"{key}_xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            if c1.button("🖨️ Excel帳票を作成", type="primary", use_container_width=True, key=f"{key}_xlmk"):
                st.session_state[xk] = True; st.rerun()
    else:
        c1.caption("Excel出力には openpyxl が必要です。")
    c2.download_button("📄 CSVでダウンロード", data=first_df.to_csv(index=False).encode("utf-8-sig"), file_name=f"{base_name}.csv", use_container_width=True, key=f"{key}_csv", mime="text/csv")

def brewing_view_df(df):
    d = ensure_cols(df, ["仕込日", "仕込No", "品名", "メーカー", "仕込量(kg)", "石灰水(L)", "その他添加物", "備考", "登録日時"])
    d["仕込量(kg)"] = d["仕込量(kg)"].apply(to_float)
    d["石灰水(L)"] = d["石灰水(L)"].apply(to_float)
    d["原料内訳（全原料の投入量）"] = d["その他添加物"].apply(format_ingredient_breakdown)
    d["修正"] = d["仕込No"].map(lambda n: corr_badge_text(n))
    for _c in ("仕込量(kg)", "石灰水(L)"):
        if _c in d.columns: d[_c] = d[_c].apply(lambda x: int(round(to_float(x))))
    d = d.rename(columns={"メーカー": "担当者"})
    return d

# ════════════════════════════════════════════════════════════════
#  製造記録：配合比のセル別表示 ／ 修正記録（監査ログ）
# ════════════════════════════════════════════════════════════════
def _is_water_name(n):
    n = str(n)
    return ("水" in n) or ("お湯" in n)

def _is_lime_name(n):
    n = str(n)
    return ("石灰" in n) or ("カルシウム" in n)

def _lot_blend_pct(lot):
    m = re.search(r"\(\s*([\d\.]+)\s*%\s*\)?\s*$", str(lot or ""))
    return float(m.group(1)) if m else None

def _items_of(b):
    items = parse_brewing_ingredients(b.get("その他添加物", ""))
    if items: return items
    out = []
    for kgc, lotc, nm in [("こんにゃく精粉(kg)", "主原料ロット", "こんにゃく精粉"), ("海藻粉(kg)", "海藻粉ロット", "海藻粉"),
                          ("デンプン(kg)", "デンプンロット", "デンプン"), ("石灰(kg)", None, "石灰")]:
        kg = to_float(b.get(kgc))
        if kg > 0: out.append({"原料名": nm, "kg": kg, "lot": (str(b.get(lotc, "") or "─") if lotc else "─")})
    return out

def brew_ingredient_ratio_rows(b):
    total = to_float(b.get("仕込量(kg)"))
    lime_l = to_float(b.get("石灰水(L)"))
    rows = []
    for it in _items_of(b):
        name = str(it.get("原料名", "")).strip()
        if not name: continue
        kg = to_float(it.get("kg"))
        lot_raw = str(it.get("lot", "")).strip()
        water = _is_water_name(name)
        if _is_lime_name(name) and not water:
            ratio = (kg / lime_l * 10.0) if lime_l > 0 else None
            basis = "石灰水"
        else:
            ratio = (kg / total * 100.0) if total > 0 else None
            basis = "仕込量"
        rows.append({"原料名": name, "kg": kg, "ratio": ratio, "basis": basis,
                     "blend": _lot_blend_pct(lot_raw), "lot": " / ".join(split_lots(lot_raw)) or "─", "lot_raw": lot_raw, "水": water})
    return rows

def recipe_sheet_html(b):
    rows = brew_ingredient_ratio_rows(b)
    if not rows: return ""
    e = _html.escape
    head = "<tr><th></th>" + "".join(f"<th>{e(r['原料名'])}</th>" for r in rows) + "<th>合計</th></tr>"
    def cells(fn, extra=""):
        return "".join(f'<td class="{extra}{" water" if r["水"] else ""}">{fn(r)}</td>' for r in rows)
    tot_kg = sum(r["kg"] for r in rows)
    tot_ratio = sum(r["ratio"] for r in rows if r["ratio"] is not None and r["basis"] == "仕込量")
    has_lime = any(r["basis"] == "石灰水" for r in rows)
    r_kg = '<tr><td class="rl">投入量 (kg)</td>' + cells(lambda r: fmt_kg(round(r["kg"], 3)), "kg ") + f'<td class="kg">{fmt_kg(round(tot_kg, 2))}</td></tr>'
    r_ratio = ('<tr><td class="rl">配合比 (%)</td>'
               + cells(lambda r: "—" if r["ratio"] is None else f"{r['ratio']:.2f}" + ("※" if r["basis"] == "石灰水" else ""))
               + f'<td>{tot_ratio:.2f}</td></tr>')
    r_blend = '<tr><td class="rl">ブレンド比 (%)</td>' + cells(lambda r: "—" if r["blend"] is None else f"{fmt_kg(r['blend'])}") + "<td></td></tr>"
    r_lot = '<tr><td class="rl">ロットNo</td>' + cells(lambda r: e(r["lot"])) + "<td></td></tr>"
    note = '<div style="font-size:0.8rem;color:#64748b;">※ 石灰の配合比は石灰水量に対する比率です。それ以外は仕込量に対する比率です。</div>' if has_lime else ""
    return f'<div class="rsheet-wrap"><table class="rsheet">{head}{r_kg}{r_ratio}{r_blend}{r_lot}</table></div>{note}'

def brew_ratio_wide_df(records):
    recs = list(records)
    order, per = [], []
    for b in recs:
        rows = brew_ingredient_ratio_rows(b)
        per.append(rows)
        for r in rows:
            if r["原料名"] not in order: order.append(r["原料名"])
    out = []
    for b, rows in zip(recs, per):
        d = {"仕込日": b.get("仕込日", ""), "仕込No": b.get("仕込No", ""), "品名": b.get("品名", ""),
             "担当者": b.get("メーカー", ""), "仕込量(kg)": to_float(b.get("仕込量(kg)"))}
        merged = {}
        for r in rows:
            if r["原料名"] in merged:
                m = merged[r["原料名"]]
                m["kg"] += r["kg"]
                if m["ratio"] is not None and r["ratio"] is not None: m["ratio"] += r["ratio"]
                m["lot"] = f"{m['lot']} / {r['lot']}"
            else:
                merged[r["原料名"]] = dict(r)
        for n in order:
            m = merged.get(n)
            d[f"{n}｜投入kg"] = round(m["kg"], 3) if m else None
            d[f"{n}｜配合比%"] = (round(m["ratio"], 3) if (m and m["ratio"] is not None) else None)
            d[f"{n}｜ロット"] = m["lot"] if m else ""
        out.append(d)
    return pd.DataFrame(out)

# ── 修正記録（監査ログ・datasetキャッシュ統合済み） ──────────────────
CORR_KINDS = ("製造修正", "製造取消")

def _log_text(l):
    return str(l.get("変更内容") or l.get("内容") or "")

def load_brew_corrections(logs=None):
    if logs is None and dataset.get("brew_corrections_raw") is not None:
        return list(dataset.get("brew_corrections_raw") or [])
    out = []
    for l in (recipe_logs if logs is None else logs):
        if str(l.get("処理", "")) in CORR_KINDS:
            try: out.append(json.loads(_log_text(l)))
            except Exception: pass
    out.sort(key=lambda x: str(x.get("修正日時", "")), reverse=True)
    return out

def _append_log_rows(rows):
    if not hasattr(sheets, "append_recipe_log"):
        st.error("sheets.append_recipe_log が見つからないため、履歴を保存できません。"); st.stop()
    for r in rows: sheets.append_recipe_log(r)

def append_recipe_changes(changes, operator):
    rows = []
    for i, c in enumerate(changes):
        m = re.match(r"【(.+?)】(.*)$", str(c))
        kind, rest = (m.group(1), m.group(2)) if m else ("変更", str(c))
        rows.append({"ログID": f"RLOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{i}", "変更日時": now_jst().isoformat(timespec="seconds"),
                     "品名": rest.split(" (")[0].strip(), "処理": kind, "変更内容": str(c), "作業者": operator or ""})
    _append_log_rows(rows)

def append_brew_corrections(entries):
    if not entries: return
    if hasattr(sheets, "append_brewing_correction"):
        for en in entries: sheets.append_brewing_correction(en)
        return
    _append_log_rows([{"ログID": f"CLOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{i}", "変更日時": en["修正日時"], "品名": f"仕込No.{en['仕込No']}",
                       "処理": "製造" + en["種別"], "変更内容": json.dumps(en, ensure_ascii=False), "作業者": en.get("修正者", "")} for i, en in enumerate(entries)])

if "brew_corrections" not in _DC:
    _DC["brew_corrections"] = load_brew_corrections()
brew_corrections = _DC["brew_corrections"]
corr_by_no = {}
for _c in brew_corrections:
    corr_by_no.setdefault(str(_c.get("仕込No", "")), []).append(_c)
corr_count_by_no = {k: len([c for c in v if c.get("種別") == "修正"]) for k, v in corr_by_no.items()}

def corr_badge_text(no):
    n = corr_count_by_no.get(str(no), 0)
    return f"✏️ 修正{n}回" if n else "─"

BREW_DIFF_FIELDS = [("仕込日", "仕込日", False), ("品名", "品名", False), ("仕込量(kg)", "仕込量(kg)", True),
                    ("石灰水(L)", "石灰水(L)", True), ("メーカー", "担当者", False), ("主原料ロット", "主原料ロット", False), ("備考", "備考", False)]
BREW_EDIT_KEYS = ["仕込日", "品名", "仕込量(kg)", "石灰水(L)", "備考", "その他添加物", "主原料ロット", "こんにゃく精粉(kg)",
                  "海藻粉(kg)", "海藻粉ロット", "デンプン(kg)", "デンプンロット", "石灰(kg)"]

def _ing_str(it):
    return f"{it.get('原料名', '')} {fmt_kg(to_float(it.get('kg')))}kg [{it.get('lot', '─') or '─'}]"

def brew_diff_lines(old, new):
    lines = []
    for f, label, isnum in BREW_DIFF_FIELDS:
        a, b = old.get(f, ""), new.get(f, "")
        if isnum:
            if abs(to_float(a) - to_float(b)) > 1e-9:
                lines.append(f"{label}: {fmt_kg(to_float(a))} → {fmt_kg(to_float(b))}")
        elif str(a if a is not None else "").strip() != str(b if b is not None else "").strip():
            lines.append(f"{label}: {str(a).strip() or '(空)'} → {str(b).strip() or '(空)'}")
    def _keyed(items):
        d, c = {}, {}
        for it in items:
            n = str(it.get("原料名", "")).strip(); c[n] = c.get(n, 0) + 1; d[(n, c[n])] = it
        return d
    oi, ni = _keyed(_items_of(old)), _keyed(_items_of(new))
    for k, b in ni.items():
        if k not in oi: lines.append(f"原料追加: {_ing_str(b)}")
    for k, a in oi.items():
        if k not in ni: lines.append(f"原料削除: {_ing_str(a)}")
        elif _ing_str(a) != _ing_str(ni[k]): lines.append(f"{k[0]}: {_ing_str(a)} → {_ing_str(ni[k])}")
    return lines

def brew_edit_fields(items, b_date, prod, size, lime_l, remarks):
    k_kg = s_kg = st_kg = lime_kg = 0.0
    k_lot = s_lot = st_lot = "─"
    for ing in items:
        n, amt, lot = ing["原料名"], ing["kg"], ing["lot"]
        if "こんにゃく" in n: k_kg += amt; k_lot = lot if k_lot == "─" else (k_lot if lot in k_lot else f"{k_lot} / {lot}")
        elif "海藻" in n: s_kg += amt; s_lot = lot if s_lot == "─" else (s_lot if lot in s_lot else f"{s_lot} / {lot}")
        elif "デンプン" in n or "でんぷん" in n: st_kg += amt; st_lot = lot if st_lot == "─" else (st_lot if lot in st_lot else f"{st_lot} / {lot}")
        elif "石灰" in n or "カルシウム" in n: lime_kg += amt
    return {"仕込日": str(b_date), "品名": prod, "仕込量(kg)": int(round(size)), "石灰水(L)": int(round(lime_l)), "備考": remarks,
            "その他添加物": ", ".join(f"{i['原料名']}:{round(i['kg'], 3)}kg({i['lot']})" for i in items),
            "主原料ロット": k_lot, "こんにゃく精粉(kg)": round(k_kg, 2), "海藻粉(kg)": round(s_kg, 2), "海藻粉ロット": s_lot,
            "デンプン(kg)": round(st_kg, 2), "デンプンロット": st_lot, "石灰(kg)": round(lime_kg, 2)}

def normalize_lot_edit(s):
    s = "" if (s is None or (isinstance(s, float) and s != s)) else str(s).strip()
    if not s or s == "─": return "─"
    m = re.match(r"^(.*?)(\(\s*[\d\.]+\s*%\s*\))?$", s)
    base, tail = sanitize_lot(m.group(1)), (m.group(2) or "").replace(" ", "")
    return (base + tail) if base else "─"

def make_corr_entry(kind, no, operator, reason, lines, snapshot=None, idx=0):
    ts = now_jst()
    en = {"修正ID": f"COR-{ts.strftime('%Y%m%d%H%M%S%f')}-{idx}", "修正日時": ts.isoformat(timespec="seconds"), "仕込No": str(no),
          "種別": kind, "修正者": operator or "", "理由": reason or "", "変更内容": lines}
    if snapshot: en["取消前の記録"] = snapshot
    return en

def brew_audit_save(old_map, new_map, reason, operator):
    entries, i = [], 0
    for no, new in new_map.items():
        old = old_map.get(no)
        if old is None: continue
        lines = brew_diff_lines(old, new)
        if lines: entries.append(make_corr_entry("修正", no, operator, reason, lines, idx=i)); i += 1
    for no, old in old_map.items():
        if no not in new_map:
            snap = {k: old.get(k, "") for k in ("仕込日", "品名", "仕込量(kg)", "メーカー", "石灰水(L)", "その他添加物", "備考")}
            entries.append(make_corr_entry("取消", no, operator, reason, ["記録を取消（削除）"], snapshot=snap, idx=i)); i += 1
    append_brew_corrections(entries)

def corr_log_df(entries):
    rows = [{"修正日時": str(c.get("修正日時", "")).replace("T", " "), "仕込No": c.get("仕込No", ""), "種別": c.get("種別", ""),
             "変更内容": " ／ ".join(c.get("変更内容", []) or []), "理由": c.get("理由", ""), "修正者": c.get("修正者", "")} for c in entries]
    return pd.DataFrame(rows, columns=["修正日時", "仕込No", "種別", "変更内容", "理由", "修正者"])

def render_correction_log(entries, key, limit=10, title="📝 修正記録（いつ・誰が・何を・なぜ）"):
    st.markdown(f"**{title}**")
    if not entries:
        st.caption("修正記録はまだありません。")
        return
    df = corr_log_df(entries[:limit])
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(entries) > limit: st.caption(f"直近{limit}件を表示（全{len(entries)}件は「📋 履歴・帳票」→「📝 修正履歴」）")

def render_brew_correction_editor(records, key_prefix):
    recs = [dict(r) for r in records]
    if not recs:
        st.info("修正できる製造記録がありません。"); return
    labels = {f"{r.get('仕込日', '')} ／ No.{r.get('仕込No', '')} ／ {r.get('品名', '')} ／ {fmt_kg(to_float(r.get('仕込量(kg)')))}kg ／ {r.get('メーカー', '')}": str(r.get("仕込No", "")) for r in recs}
    sel = st.selectbox("✏️ 修正する製造記録", list(labels.keys()), key=f"{key_prefix}_sel")
    no = labels[sel]
    rec = next(r for r in recs if str(r.get("仕込No", "")) == no)
    wk = f"{key_prefix}_{no}"
    try: cur_date = datetime.strptime(str(rec.get("仕込日", "")).strip()[:10], "%Y-%m-%d").date()
    except Exception: cur_date = today_jst()
    cur_prod = str(rec.get("品名", ""))
    prod_opts = sorted({str(r.get("品名", "")) for r in recipes_raw if r.get("品名")} | ({cur_prod} if cur_prod else set()))
    c1, c2 = st.columns(2)
    n_date = c1.date_input("📅 仕込日", value=cur_date, key=f"{wk}_date")
    n_prod = c2.selectbox("🍥 製品", prod_opts or [cur_prod], index=(prod_opts.index(cur_prod) if cur_prod in prod_opts else 0), key=f"{wk}_prod")
    c3, c4, c5 = st.columns(3)
    n_size = c3.number_input("🏭 仕込量 (kg)", min_value=0.0, value=float(to_float(rec.get("仕込量(kg)"))), step=1.0, format="%.2f", key=f"{wk}_size")
    n_lime = c4.number_input("💧 石灰水 (L)", min_value=0.0, value=float(to_float(rec.get("石灰水(L)"))), step=0.5, format="%.2f", key=f"{wk}_lime")
    n_rem = c5.text_input("📝 備考", value=str(rec.get("備考", "") or ""), key=f"{wk}_rem")
    items = parse_brewing_ingredients(rec.get("その他添加物", ""))
    df_i = pd.DataFrame([{"原料名": str(it.get("原料名", "")), "投入量(kg)": to_float(it.get("kg")), "ロット": str(it.get("lot", "─") or "─")} for it in items]
                        or [{"原料名": "", "投入量(kg)": 0.0, "ロット": "─"}])
    name_opts = sorted(set(sorted_materials()) | {str(it.get("原料名", "")) for it in items} | {str(i.get("原料名", "")).strip() for r in recipes_raw for i in (safe_parse_recipe(r.get("配合JSON")) if r.get("大カテゴリ") != "調味料" else safe_parse_seasoning_recipe(r.get("配合JSON"))) if str(i.get("原料名", "")).strip()})
    hint("原料ごとの投入量とロットを直接修正できます（行の追加・削除も可）。ブレンド時は「L100(50%)」の形のまま編集してください。ロットが無い場合は「─」。")
    edited = st.data_editor(df_i, num_rows="dynamic", use_container_width=True, hide_index=True, key=f"{wk}_ing",
                            column_config={"原料名": st.column_config.SelectboxColumn("原料名", options=name_opts, required=True),
                                           "投入量(kg)": st.column_config.NumberColumn("投入量(kg)", min_value=0.0, format="%.3f"),
                                           "ロット": st.column_config.TextColumn("ロットNo")})
    reason = st.text_input("📝 修正理由（必須・修正記録に残ります）", key=f"{wk}_reason", placeholder="例：石灰の投入量を入力ミス → 実測値に訂正")
    operator = render_operator_selector(f"{wk}_op")
    def _s(x): return "" if (x is None or (isinstance(x, float) and x != x)) else str(x).strip()
    new_items = []
    for _, row in edited.iterrows():
        n = _s(row.get("原料名"))
        if not n: continue
        lot = "─" if _is_water_name(n) else normalize_lot_edit(row.get("ロット"))
        new_items.append({"原料名": n, "kg": to_float(row.get("投入量(kg)")), "lot": lot})
    fields = brew_edit_fields(new_items, n_date, n_prod, n_size, n_lime, n_rem.strip())
    sig = json.dumps(fields, ensure_ascii=False, sort_keys=True)
    pend_key = f"{wk}_pending"
    if st.button("🔍 修正内容を確認する", key=f"{wk}_check", use_container_width=True):
        if not reason.strip():
            st.session_state.pop(pend_key, None); st.error("修正理由を入力してください。")
        else:
            st.session_state[pend_key] = {"sig": sig, "reason": reason.strip(), "op": operator}
    pend = st.session_state.get(pend_key)
    if pend and pend.get("sig") != sig:
        st.session_state.pop(pend_key, None); pend = None
        st.info("入力が変更されたため、もう一度「修正内容を確認する」を押してください。")
    if pend:
        lines = brew_diff_lines(rec, {**rec, **fields})
        if not lines:
            st.info("変更はありません。")
        else:
            st.markdown('<div style="background:#fffbeb;border:2px solid #f59e0b;border-radius:10px;padding:12px;margin:8px 0;"><b>この内容で修正します</b><br>' + "<br>".join("・" + _html.escape(l) for l in lines) + "</div>", unsafe_allow_html=True)
            hint("※ 在庫・トレース・分析は修正後の内容で自動的に再計算されます。")
            if st.button("✅ 修正を確定して保存（修正記録に残す）", type="primary", key=f"{wk}_confirm", use_container_width=True):
                try: base = list(sheets.load_brewing() or [])
                except Exception: base = list(brewing)
                idx = next((i for i, r in enumerate(base) if str(r.get("仕込No", "")) == no), None)
                if idx is None:
                    st.error("対象の記録が見つかりません（他の端末で削除された可能性）。「🔄 最新データに更新」を押してください。"); st.stop()
                old_fresh = dict(base[idx]); new_full = {**old_fresh, **fields}
                lines_f = brew_diff_lines(old_fresh, new_full)
                append_brew_corrections([make_corr_entry("修正", no, pend["op"], pend["reason"], lines_f)])
                base[idx] = new_full
                sheets.save_brewing(base)
                for k in [k for k in st.session_state.keys() if str(k).startswith(wk)]: del st.session_state[k]
                done(f"仕込No.{no} を修正しました（修正記録に保存）。")
    st.markdown("---")
    with st.expander("🗑️ この記録を取消（誤登録・二重登録の場合）"):
        st.warning("取消すと製造記録から削除され、在庫・トレース・分析からも除かれます。取消した記録の内容は修正記録に残ります。")
        del_reason = st.text_input("取消理由（必須）", key=f"{wk}_del_reason")
        del_ok = st.checkbox("取消内容を確認しました", key=f"{wk}_del_ok")
        if st.button("🗑️ 取消を確定する", key=f"{wk}_del_btn", disabled=not (del_ok and del_reason.strip()), use_container_width=True):
            try: base = list(sheets.load_brewing() or [])
            except Exception: base = list(brewing)
            target = next((r for r in base if str(r.get("仕込No", "")) == no), None)
            if target is None:
                st.error("対象の記録が見つかりません。「🔄 最新データに更新」を押してください。"); st.stop()
            snap = {k: target.get(k, "") for k in ("仕込日", "品名", "仕込量(kg)", "メーカー", "石灰水(L)", "その他添加物", "備考")}
            append_brew_corrections([make_corr_entry("取消", no, operator, del_reason.strip(), ["記録を取消（削除）"], snapshot=snap)])
            sheets.save_brewing([r for r in base if str(r.get("仕込No", "")) != no])
            for k in [k for k in st.session_state.keys() if str(k).startswith(wk)]: del st.session_state[k]
            done(f"仕込No.{no} を取消しました（修正記録に保存）。")

def _norm_cell(v):
    if v is None or (isinstance(v, float) and v != v): return ""
    if isinstance(v, (int, float)): return round(float(v), 4)
    return str(v).strip()

def _ing_prio(n):
    for i, kw in enumerate(["こんにゃく", "海藻", "デンプン", "でんぷん", "でん粉", "石灰", "カルシウム", "食塩"]):
        if kw in n: return (i, n)
    return (9 if _is_water_name(n) else 8, n)

def render_brew_grid(records, kp, readonly=False):
    recs = [dict(r) for r in records]
    if not recs:
        st.caption("製造記録はまだありません。"); return
    per = []
    for b in recs:
        cnt, rows = {}, []
        for r in brew_ingredient_ratio_rows(b):
            n = r["原料名"]; cnt[n] = cnt.get(n, 0) + 1
            rows.append((n if cnt[n] == 1 else f"{n}#{cnt[n]}", r))
        per.append(dict(rows))
    order = []
    for m in per:
        for cn in m:
            if cn not in order: order.append(cn)
    freq = {cn: sum(1 for m in per if cn in m and m[cn]["kg"] > 0) for cn in order}
    order = sorted(order, key=lambda cn: (-freq[cn], order.index(cn)))
    layout = "col"
    if readonly:
        extra = []
        c_r1, c_r2 = st.columns([1, 2])
        show_ratio = c_r1.checkbox("配合比(%)を表示", value=True, key=f"{kp}_ratio")
        layout = "pack" if c_r2.radio("列の並び", ["🧪 原料ごとの列", "⬅️ 左詰め（記録ごとに原料を左から順に）"], horizontal=True, key=f"{kp}_layout").startswith("⬅️") else "col"
    else:
        c_a, c_b = st.columns([3, 1])
        extra = c_a.multiselect("➕ 記録に無い原料を入力したいときは、ここで列を追加", [x for x in sorted_materials() if x not in order], key=f"{kp}_extra")
        show_ratio = c_b.checkbox("配合比(%)を表示", value=True, key=f"{kp}_ratio")
    order += extra
    rows = []
    for b, m in zip(recs, per):
        no = str(b.get("仕込No", ""))
        d = {"仕込No": no, "修正": corr_badge_text(no), "仕込日": str(b.get("仕込日", "")).strip()[:10], "品名": str(b.get("品名", "")),
             "担当者": str(b.get("メーカー", "")), "仕込量(kg)": int(round(to_float(b.get("仕込量(kg)")))), "石灰水(L)": int(round(to_float(b.get("石灰水(L)")))), "備考": str(b.get("備考", "") or "")}
        for cn in order:
            r = m.get(cn)
            d[f"{cn} kg"] = round(r["kg"], 3) if r else None
            if show_ratio: d[f"{cn} %"] = (round(r["ratio"], 2) if (r and r["ratio"] is not None) else None)
            d[f"{cn} ロット"] = ("" if (not r or r["lot_raw"] in ("─", "")) else r["lot_raw"])
        if not readonly: d["🗑取消"] = False
        rows.append(d)
    df = pd.DataFrame(rows)
    prods = sorted({str(r.get("品名", "")) for r in recipes_raw if r.get("品名")} | {d["品名"] for d in rows if d["品名"]})
    ops = sorted(set(inspectors) | {d["担当者"] for d in rows if d["担当者"]})
    cfg = {"仕込No": st.column_config.TextColumn("仕込No", disabled=True), "修正": st.column_config.TextColumn("修正", disabled=True),
           "仕込日": st.column_config.TextColumn("仕込日", help="例 2026-11-06"),
           "品名": st.column_config.TextColumn("品名") if readonly else st.column_config.SelectboxColumn("品名", options=prods),
           "担当者": st.column_config.TextColumn("担当者") if readonly else st.column_config.SelectboxColumn("担当者", options=ops),
           "仕込量(kg)": st.column_config.NumberColumn("仕込量(kg)", format="%d", min_value=0, step=1),
           "石灰水(L)": st.column_config.NumberColumn("石灰水(L)", format="%d", min_value=0, step=1)}
    if not readonly: cfg["🗑取消"] = st.column_config.CheckboxColumn("🗑 取消", help="誤登録・二重登録の記録を取り消すときにチェック（確認→確定で削除。内容は修正記録に残ります）")
    for cn in order:
        cfg[f"{cn} kg"] = st.column_config.NumberColumn(f"{cn} kg", format="%.2f", min_value=0.0)
        if show_ratio: cfg[f"{cn} %"] = st.column_config.NumberColumn(f"{cn} %", format="%.2f", disabled=True)
        cfg[f"{cn} ロット"] = st.column_config.TextColumn(f"{cn} ロット")
    if readonly and layout == "pack":
        maxn = max((len(m) for m in per), default=0)
        prow = []
        for idx_b, (b, m) in enumerate(zip(recs, per)):
            d = {k: rows[idx_b][k] for k in ("仕込No", "修正", "仕込日", "品名", "担当者", "仕込量(kg)", "石灰水(L)", "備考")}
            its = sorted(m.items(), key=lambda kv: _ing_prio(kv[0].split("#")[0]))
            for i in range(maxn):
                if i < len(its):
                    cn, r = its[i]
                    d[f"原料{i + 1}"] = cn.split("#")[0]; d[f"原料{i + 1} kg"] = round(r["kg"], 3)
                    if show_ratio: d[f"原料{i + 1} %"] = round(r["ratio"], 2) if r["ratio"] is not None else None
                    d[f"原料{i + 1} ロット"] = "" if r["lot_raw"] in ("─", "") else r["lot_raw"]
                else:
                    d[f"原料{i + 1}"] = ""; d[f"原料{i + 1} kg"] = None
                    if show_ratio: d[f"原料{i + 1} %"] = None
                    d[f"原料{i + 1} ロット"] = ""
            prow.append(d)
        pcfg = {k: v for k, v in cfg.items() if k in ("仕込No", "修正", "仕込日", "品名", "担当者", "仕込量(kg)", "石灰水(L)")}
        for i in range(maxn):
            pcfg[f"原料{i + 1} kg"] = st.column_config.NumberColumn(f"原料{i + 1} kg", format="%.2f")
            if show_ratio: pcfg[f"原料{i + 1} %"] = st.column_config.NumberColumn(f"原料{i + 1} %", format="%.2f")
        hint("配合のある原料を、記録ごとに左から順（こんにゃく粉 → 海藻粉 → デンプン → 石灰 → その他 → 水）に詰めて表示しています。")
        st.dataframe(pd.DataFrame(prow), use_container_width=True, hide_index=True, column_config=pcfg)
        return
    if readonly:
        hint("原料ごとに「kg／配合比％／ロット」を列に分けて表示しています（使われている原料だけ、よく使う順）。修正は「✏️ 修正」で行えます。")
        st.dataframe(df, use_container_width=True, hide_index=True, column_config=cfg)
        return
    hint("💡 列の見出しをクリックで並び替え。セルをタップして直接直せます（％は自動計算）。直したら下で理由を書いて「確認」→「確定」。誤登録は右端の「🗑 取消」にチェック。修正は必ず記録に残ります。")
    sig0 = hashlib.md5(df.to_json().encode()).hexdigest()[:10]
    edited = st.data_editor(df, num_rows="fixed", use_container_width=True, hide_index=True, column_config=cfg, key=f"{kp}_ed_{sig0}")
    reason = st.text_input("📝 修正理由（修正するとき必須・修正記録に残ります）", key=f"{kp}_reason", placeholder="例：石灰の投入量を入力ミス → 実測値に訂正")
    operator = render_operator_selector(f"{kp}_op")
    pend_key = f"{kp}_pending"
    esig = hashlib.md5(edited.to_json().encode()).hexdigest()
    if st.button("🔍 変更内容を確認する", key=f"{kp}_check", use_container_width=True):
        orig = df.set_index("仕込No")
        ed = edited.copy()
        ed["仕込No"] = ed["仕込No"].fillna("").astype(str).str.strip()
        by_no = {str(r.get("仕込No", "")): r for r in recs}
        deleted = sorted(set(ed[(ed["仕込No"] != "") & (ed["🗑取消"] == True)]["仕込No"]))
        valid = ed[(ed["仕込No"] != "") & (~ed["仕込No"].isin(deleted))]
        edit_cols = [c for c in df.columns if c not in ("仕込No", "修正", "🗑取消") and not c.endswith(" %")]
        changes, errors = {}, []
        for _, row in valid.iterrows():
            no = row["仕込No"]
            if no not in orig.index: continue
            o = orig.loc[no]
            if all(_norm_cell(row[c]) == _norm_cell(o[c]) for c in edit_cols): continue
            d = parse_any_date(row["仕込日"])
            if d is None: errors.append(f"{no}：仕込日の形式が正しくありません（例 2026-11-06）"); continue
            items = []
            for cn in order:
                kg = to_float(row[f"{cn} kg"])
                if kg <= 0: continue
                nm = cn.split("#")[0]
                lot = "─" if _is_water_name(nm) else normalize_lot_edit(row[f"{cn} ロット"])
                items.append({"原料名": nm, "kg": kg, "lot": lot})
            f = brew_edit_fields(items, d, str(row["品名"]), to_float(row["仕込量(kg)"]), to_float(row["石灰水(L)"]), _norm_cell(row["備考"]) if _norm_cell(row["備考"]) != "" else "")
            f["メーカー"] = str(row["担当者"]) if _norm_cell(row["担当者"]) != "" else by_no[no].get("メーカー", "")
            changes[no] = f
        if not reason.strip() and (changes or deleted): errors.append("修正理由を入力してください。")
        st.session_state[pend_key] = {"sig": esig, "changes": changes, "deleted": deleted, "errors": errors, "reason": reason.strip(), "op": operator}
        st.rerun()
    pend = st.session_state.get(pend_key)
    if pend and pend["sig"] != esig:
        st.session_state.pop(pend_key, None); pend = None
    if pend:
        for e in pend["errors"]: st.error(e)
        if not pend["changes"] and not pend["deleted"] and not pend["errors"]:
            st.info("変更はありませんでした。")
        elif not pend["errors"]:
            by_no = {str(r.get("仕込No", "")): r for r in recs}
            ls = []
            for no, f in pend["changes"].items():
                ls.append(f"<b>No.{_html.escape(no)}</b>：" + " ／ ".join(_html.escape(x) for x in brew_diff_lines(by_no[no], {**by_no[no], **f})))
            for no in pend["deleted"]:
                ls.append(f"<b>No.{_html.escape(no)}</b>：🗑️ 記録を取消（削除）")
            st.markdown('<div style="background:#fffbeb;border:2px solid #f59e0b;border-radius:10px;padding:12px;margin:8px 0;">' + "<br>".join(ls) + "</div>", unsafe_allow_html=True)
            del_ok = True
            if pend["deleted"]:
                st.warning("取消した記録は在庫・トレース・分析から除かれます（内容は修正記録に残ります）。")
                del_ok = st.checkbox("取消内容を確認しました", key=f"{kp}_del_ok")
            if st.button("✅ 確定して保存（修正記録に残す）", type="primary", key=f"{kp}_confirm", use_container_width=True, disabled=not del_ok):
                try: base = list(sheets.load_brewing() or [])
                except Exception: base = list(brewing)
                fresh = {str(r.get("仕込No", "")): dict(r) for r in base}
                entries, i = [], 0
                for no, f in pend["changes"].items():
                    if no not in fresh: continue
                    new_full = {**fresh[no], **f}
                    lines = brew_diff_lines(fresh[no], new_full)
                    if lines: entries.append(make_corr_entry("修正", no, pend["op"], pend["reason"], lines, idx=i)); i += 1
                    fresh[no] = new_full
                for no in pend["deleted"]:
                    if no not in fresh: continue
                    old = fresh.pop(no)
                    snap = {k: old.get(k, "") for k in ("仕込日", "品名", "仕込量(kg)", "メーカー", "石灰水(L)", "その他添加物", "備考")}
                    entries.append(make_corr_entry("取消", no, pend["op"], pend["reason"], ["記録を取消（削除）"], snapshot=snap, idx=i)); i += 1
                _n_after = len(fresh)
                if len(base) and (_n_after == 0 or (len(base) >= 4 and _n_after < len(base) * 0.5)) and not st.session_state.get("_allow_shrink_write"):
                    st.error(f"🛑 保存を中止しました：{len(base)}件の製造記録が{_n_after}件になる内容です。誤操作・データ消失を防ぐため止めています。"
                             "意図した操作の場合は「🛟 バックアップ・復旧」→「詳細設定」で許可してから、もう一度行ってください。")
                    st.stop()
                append_brew_corrections(entries)
                sheets.save_brewing([fresh[str(r.get("仕込No", ""))] for r in base if str(r.get("仕込No", "")) in fresh])
                for k in [k for k in st.session_state.keys() if str(k).startswith(kp)]: del st.session_state[k]
                done(f"{len(entries)}件を保存しました（修正記録に残しました）。")

# ── 発注先マスタ（発注品目・メーカー(発注先)・担当者名・連絡先・メーカー別単価） ──
COLS_VND_UI = ["発注品目", "メーカー(発注先)", "担当者名", "連絡先", "メール", "単価(円)", "単位", "備考"]

def _vendor_img(item):
    try:
        img = get_material_image(order_points, item)
        if img: return img
    except Exception: pass
    for s_ in supplies:
        if str(s_.get("資材名", "")).strip() == str(item).strip() and str(s_.get("画像URL", "")).startswith(("data:", "http")):
            return s_.get("画像URL")
    return ""

def vendors_for_item(item):
    return [v for v in vendors if str(v.get("発注品目", "")).strip() == str(item).strip()]

def render_vendor_cards(rows, compact=False):
    if not rows:
        if not compact: st.info("該当する発注先が登録されていません。「⚙️ マスタ設定 → 📇 発注先」で登録できます。")
        return
    e = _html.escape
    cards = []
    for v in rows:
        tel = str(v.get("連絡先", "")).strip(); mail = str(v.get("メール", "")).strip()
        tel_h = f'<a href="tel:{e(re.sub(r"[^0-9+]", "", tel))}" style="color:#0f766e;font-weight:800;text-decoration:none;">📞 {e(tel)}</a>' if tel else '<span style="color:#94a3b8;">📞 （未登録）</span>'
        mail_h = f'<a href="mailto:{e(mail)}" style="color:#0f766e;text-decoration:none;">✉️ {e(mail)}</a>' if mail else ""
        img = _vendor_img(v.get("発注品目", "")) if not compact else ""
        img_h = f'<img src="{e(img)}" style="width:56px;height:56px;object-fit:cover;border-radius:8px;border:1px solid #cbd5e1;margin-right:12px;">' if img else ""
        note = f'<div style="font-size:0.8rem;color:#64748b;margin-top:4px;">📝 {e(str(v.get("備考", "")))}</div>' if str(v.get("備考", "")).strip() else ""
        pr = to_float(v.get("単価(円)"))
        price_h = f'　💴 <b>{pr:,.0f}円</b>/{e(str(v.get("単位", "")).strip() or "袋")}' if pr > 0 else ""
        cards.append(
            f'<div style="display:flex;align-items:center;border:1px solid #cbd5e1;border-radius:12px;padding:10px 14px;background:#fff;margin:6px 0;">{img_h}'
            f'<div style="flex:1;min-width:0;"><div style="font-weight:900;font-size:1.02rem;">{e(str(v.get("発注品目", "")))}</div>'
            f'<div style="margin-top:2px;">🏢 <b>{e(str(v.get("メーカー(発注先)", "")))}</b>　👤 {e(str(v.get("担当者名", "")) or "（担当者未登録）")}{price_h}</div>'
            f'<div style="margin-top:2px;">{tel_h}　{mail_h}</div>{note}</div></div>')
    st.markdown("".join(cards), unsafe_allow_html=True)

def render_vendor_directory():
    if not hasattr(sheets, "load_vendors"):
        st.warning("発注先マスタを使うには、新しい sheets.py に差し替えてください。"); return
    c1, c2 = st.columns([2, 1])
    kw = c1.text_input("🔎 検索（品目・発注先・担当者・連絡先）", key="vnd_kw")
    view = c2.radio("表示", ["カード", "一覧表"], horizontal=True, key="vnd_view")
    rows = [v for v in vendors if not kw.strip() or kw.strip().lower() in " ".join(str(x) for x in v.values()).lower()]
    rows = sorted(rows, key=lambda v: (str(v.get("発注品目", "")), str(v.get("メーカー(発注先)", ""))))
    if not vendors:
        st.info("発注先がまだ登録されていません。「⚙️ マスタ設定 → 📇 発注先」で登録できます。"); return
    if view == "一覧表":
        st.dataframe(pd.DataFrame(rows, columns=COLS_VND_UI), use_container_width=True, hide_index=True)
    else:
        render_vendor_cards(rows)
    st.caption(f"{len(rows)}件")

def render_vendor_master_editor():
    if not hasattr(sheets, "save_vendors"):
        st.warning("発注先マスタを使うには、新しい sheets.py に差し替えてください。"); return
    hint("発注品目ごとに、発注先（メーカー）・担当者名・連絡先・単価を登録します。同じ品目でもメーカー別に単価が登録でき、分析の金額計算に自動反映されます。ここが未入力でも「⚗️ 原料マスタ・詳細」「📦 資材」の標準単価が使われます。")
    items = sorted(set(sorted_materials()) | {str(s_.get("資材名", "")).strip() for s_ in supplies if s_.get("資材名")} | {str(v.get("発注品目", "")).strip() for v in vendors if v.get("発注品目")})
    mk_opts = sorted(set(makers) | {str(v.get("メーカー(発注先)", "")).strip() for v in vendors if v.get("メーカー(発注先)")})
    df = pd.DataFrame(vendors, columns=COLS_VND_UI) if vendors else pd.DataFrame(columns=COLS_VND_UI)
    df["単価(円)"] = df["単価(円)"].apply(to_float)
    sig = hashlib.md5(df.to_json().encode()).hexdigest()[:8]
    edited = st.data_editor(df, num_rows="dynamic", use_container_width=True, hide_index=True, key=f"vnd_ed_{sig}",
                            column_config={"発注品目": st.column_config.SelectboxColumn("発注品目", options=items, required=True),
                                           "メーカー(発注先)": st.column_config.SelectboxColumn("メーカー(発注先)", options=mk_opts),
                                           "担当者名": st.column_config.TextColumn("担当者名"), "連絡先": st.column_config.TextColumn("連絡先（電話）"),
                                           "メール": st.column_config.TextColumn("メール"), "備考": st.column_config.TextColumn("備考"),
                                           "単価(円)": st.column_config.NumberColumn("💴 単価（円）", min_value=0.0, format="%.2f", help="粉・原料は1袋あたり(またはkgあたり)、資材は使用数量1あたりの金額"),
                                           "単位": st.column_config.SelectboxColumn("単位", options=PRICE_UNITS)})
    rows = []
    for _, r in edited.iterrows():
        d = {c: ("" if pd.isna(r[c]) else str(r[c]).strip()) for c in COLS_VND_UI}
        _pr = to_float(r["単価(円)"])
        d["単価(円)"] = "" if _pr <= 0 else (int(_pr) if _pr == int(_pr) else _pr)
        if d["発注品目"]: rows.append(d)
    n_del = max(0, len(vendors) - len(rows))
    ok = True
    if n_del >= 1:
        st.warning(f"{n_del}件が削除されます。")
        ok = st.checkbox("削除を確認しました", key="vnd_del_ok")
    if st.button("💾 発注先マスタを保存", type="primary", key="vnd_save", disabled=not ok, use_container_width=True):
        if not rows and vendors:
            st.error("全件削除になるため保存を中止しました。"); st.stop()
        sheets.save_vendors(rows)
        done(f"発注先マスタを保存しました（{len(rows)}件）。")

# ── 入荷に紐づく書類（スキャンPDF・写真）の保管（一覧はキャッシュ化） ──
ATT_MAX_MB = 4
ATT_TYPES = ["pdf", "jpg", "jpeg", "png"]

def load_attachments_safe():
    return _load_attachments_cached(_LOAD_ID)

def save_arrival_files(arrival_no, files, operator):
    if not files: return 0
    if not hasattr(sheets, "append_attachment"):
        st.error("書類の保管には、新しい sheets.py への差し替えが必要です。"); st.stop()
    n = 0
    for f in files:
        data = f.getvalue()
        if len(data) > ATT_MAX_MB * 1024 * 1024:
            st.error(f"「{f.name}」は {ATT_MAX_MB}MB を超えているため保管できません。圧縮・縮小してからもう一度お試しください。"); continue
        sheets.append_attachment({"添付ID": f"ATT-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{n}", "入荷No": str(arrival_no), "ファイル名": f.name,
                                  "種別": f.type or "", "サイズ(KB)": round(len(data) / 1024, 1), "登録日時": now_jst().isoformat(timespec="seconds"),
                                  "担当者": operator or ""}, base64.b64encode(data).decode("ascii"))
        n += 1
    return n

def render_arrival_files(arrival_no, atts, key):
    mine = [a for a in (atts or []) if str(a.get("入荷No", "")) == str(arrival_no)]
    if not mine:
        st.caption("この入荷に紐づく書類はまだありません。"); return
    for a in sorted(mine, key=lambda x: str(x.get("登録日時", "")), reverse=True):
        aid = a.get("添付ID")
        c1, c2, c3 = st.columns([4, 1.4, 1])
        c1.markdown(f"📎 **{a.get('ファイル名')}**　<span style='color:#64748b;font-size:0.85rem;'>{a.get('サイズ(KB)')}KB ／ {str(a.get('登録日時', '')).replace('T', ' ')} ／ {a.get('担当者', '')}</span>", unsafe_allow_html=True)
        dk = f"{key}_data_{aid}"
        if dk not in st.session_state:
            if c2.button("📥 開く", key=f"{key}_open_{aid}", use_container_width=True):
                try: st.session_state[dk] = sheets.get_attachment_data(aid)
                except Exception as ex: st.error(f"取り出せませんでした: {ex}")
                st.rerun()
        else:
            raw = base64.b64decode(st.session_state[dk] or "")
            c2.download_button("⬇️ 保存", raw, file_name=str(a.get("ファイル名", "file")), mime=str(a.get("種別") or "application/octet-stream"), key=f"{key}_dl_{aid}", use_container_width=True)
        with c3.popover("🗑️", use_container_width=True):
            st.warning("この書類を削除します。")
            if st.button("削除する", key=f"{key}_del_{aid}", type="primary", use_container_width=True):
                sheets.delete_attachment(aid); st.session_state.pop(dk, None); done("書類を削除しました。", "warn")
        if dk in st.session_state and str(a.get("種別", "")).startswith("image/"):
            st.image(base64.b64decode(st.session_state[dk] or ""), width=360)# ════════════════════════════════════════════════════════════════
#  統合単価ブック（こんにゃく粉・全原料・全資材／高速インデックス化）
# ════════════════════════════════════════════════════════════════
PRICE_UNITS = ["袋", "kg", "個", "箱", "L", "本", "枚", "巻"]

def _bag_weight(mat):
    _, wt = parse_op_data(order_points.get(mat, 0.0))
    return wt if wt > 0 else 20.0

def _parse_price_json(raw_val, default_unit="袋"):
    try:
        if isinstance(raw_val, str) and raw_val.strip().startswith("{"):
            d = json.loads(raw_val)
            p = to_float(d.get("price", 0))
            u = str(d.get("unit", "")).strip() or default_unit
            return p, u
        elif raw_val not in (None, ""):
            return to_float(raw_val), default_unit
    except Exception:
        pass
    return 0.0, default_unit

def get_mat_master_price(mat_name):
    """原料・こんにゃく粉マスタの標準単価 → (単価, 単位)"""
    return _parse_price_json(order_points.get(f"__MAT_PRICE_{mat_name}__", ""), "袋")

def get_sup_master_price(sup_rec):
    """資材マスタの標準単価（資材シート本体 → order_pointsバックアップの順） → (単価, 単位)"""
    sid = sup_rec.get("資材ID", "")
    p = to_float(sup_rec.get("単価", 0))
    u = str(sup_rec.get("単位", "")).strip()
    if p > 0: return p, (u or "個")
    op_p, op_u = _parse_price_json(order_points.get(f"__SUPPLY_PRICE_{sid}__", ""), "個")
    return op_p, (op_u or "個")

def _build_price_index():
    """発注履歴・原料マスタ単価・資材マスタ単価・発注先マスタ単価を1回だけ走査してインデックス化"""
    if "price_idx" in _DC: return _DC["price_idx"]
    order_pts = {}        # item -> [(date, price, unit, src, maker)]
    order_pts_maker = {}  # (item, maker) -> [(date, price, unit, src)]
    for o in parse_purchase_orders(order_points):
        if o.get("ステータス") == "取消": continue
        p = to_float(o.get("単価"))
        if p <= 0: continue
        item = str(o.get("原料名", "")).strip()
        mk = str(o.get("メーカー", "")).strip()
        d = norm_date_str(o.get("発注日"))
        u = str(o.get("単位", "")).strip() or "袋"
        src = f"発注 {d}"
        order_pts.setdefault(item, []).append((d, p, u, src, mk))
        if mk: order_pts_maker.setdefault((item, mk), []).append((d, p, u, f"発注({mk}) {d}"))
    for v in order_pts.values(): v.sort(key=lambda x: x[0])
    for v in order_pts_maker.values(): v.sort(key=lambda x: x[0])

    master_std = {}
    for m in sorted_materials():
        p, u = get_mat_master_price(m)
        if p > 0: master_std[m] = (p, u or "袋", "原料マスタ単価")
    for s_ in supplies:
        nm = str(s_.get("資材名", "")).strip()
        p, u = get_sup_master_price(s_)
        if nm and p > 0: master_std[nm] = (p, u or "個", "資材マスタ単価")

    vendor_std, vendor_by_maker = {}, {}
    for v in vendors:
        item = str(v.get("発注品目", "")).strip()
        mk = str(v.get("メーカー(発注先)", "")).strip()
        p = to_float(v.get("単価(円)"))
        u = str(v.get("単位", "")).strip() or "袋"
        if item and p > 0:
            vendor_std.setdefault(item, (p, u, f"発注先単価({mk})"))
            if mk: vendor_by_maker.setdefault((item, mk), (p, u, f"発注先単価({mk})"))

    res = {"order_pts": order_pts, "order_pts_maker": order_pts_maker,
           "master_std": master_std, "vendor_std": vendor_std, "vendor_by_maker": vendor_by_maker}
    _DC["price_idx"] = res
    return res

def master_price(item):
    idx = _build_price_index()
    if item in idx["master_std"]: return idx["master_std"][item][0], idx["master_std"][item][1]
    if item in idx["vendor_std"]: return idx["vendor_std"][item][0], idx["vendor_std"][item][1]
    return 0.0, ""

def order_price_points(item):
    return [(d, p, u, src) for d, p, u, src, _ in _build_price_index()["order_pts"].get(str(item).strip(), ())]

def default_price_for(item, maker=None, is_supply=None):
    idx = _build_price_index()
    if maker and (item, maker) in idx["vendor_by_maker"]:
        p, u, _ = idx["vendor_by_maker"][(item, maker)]; return p, u
    if maker and (item, maker) in idx["order_pts_maker"]:
        _, p, u, _ = idx["order_pts_maker"][(item, maker)][-1]; return p, u
    if item in idx["order_pts"]:
        _, p, u, _, _ = idx["order_pts"][item][-1]; return p, u
    if item in idx["master_std"]:
        p, u, _ = idx["master_std"][item]; return p, u
    if item in idx["vendor_std"]:
        p, u, _ = idx["vendor_std"][item]; return p, u
    return 0.0, ("個" if is_supply else "袋")

class _PriceBook:
    """使用日・入荷日ごとの単価を引く（メーカー別発注履歴 → 全体発注履歴 → メーカー別発注先 → マスタ標準 → 発注先標準 → 以降の発注）"""
    def __init__(self): self.idx = _build_price_index()
    def get(self, item, date_s, is_supply, maker=None):
        chosen = None
        if maker:
            for d, p, u, src in self.idx["order_pts_maker"].get((item, maker), ()):
                if d <= date_s: chosen = (p, u, src)
                else: break
        if chosen is None:
            for d, p, u, src, _ in self.idx["order_pts"].get(item, ()):
                if d <= date_s: chosen = (p, u, src)
                else: break
        if chosen is None and maker and (item, maker) in self.idx["vendor_by_maker"]:
            chosen = self.idx["vendor_by_maker"][(item, maker)]
        if chosen is None and item in self.idx["master_std"]:
            chosen = self.idx["master_std"][item]
        if chosen is None and item in self.idx["vendor_std"]:
            chosen = self.idx["vendor_std"][item]
        if chosen is None:
            pts = self.idx["order_pts"].get(item)
            if pts: chosen = (pts[0][1], pts[0][2], pts[0][3] + "（以降の発注）")
        if chosen is None: return None, "未設定"
        p, u, src = chosen
        if is_supply: return p, src
        return (p if u == "kg" else p / _bag_weight(item)), src

def render_order_price_editor(orders, update_fn, key):
    cand = sorted([o for o in orders if o.get("ステータス") != "取消"], key=lambda o: str(o.get("発注日", "")), reverse=True)[:80]
    if not cand:
        st.caption("対象の発注がありません。"); return
    lab = {f"{o.get('発注日', '')} ／ {o.get('原料名', '')} ／ {o.get('メーカー', '')} ／ {fmt_kg(o.get('個数'))} ／ "
           + (f"{fmt_kg(to_float(o.get('金額')))}円" if to_float(o.get("金額")) > 0 else "金額未入力"): o for o in cand}
    pick = st.selectbox("発注を選ぶ", list(lab.keys()), key=f"{key}_sel")
    o = lab[pick]; oid = o.get("発注ID")
    is_sup = (o.get("発注区分") == "衛生資材")
    d_p, d_u = (to_float(o.get("単価")), str(o.get("単位", "")).strip()) if to_float(o.get("単価")) > 0 else default_price_for(o.get("原料名"), o.get("メーカー"), is_supply=is_sup)
    c1, c2 = st.columns(2)
    price = c1.number_input("💴 単価（円）", min_value=0.0, value=float(d_p), step=1.0, format="%.2f", key=f"{key}_p_{oid}")
    unit = c2.selectbox("単位", PRICE_UNITS, index=PRICE_UNITS.index(d_u) if d_u in PRICE_UNITS else (2 if is_sup else 0), key=f"{key}_u_{oid}")
    qty = to_float(o.get("個数"))
    st.caption(f"金額 ＝ {fmt_kg(qty)} × {fmt_kg(price)}円 ＝ **{price * qty:,.0f}円**")
    if st.button("💾 単価・金額を保存", key=f"{key}_save_{oid}", type="primary", use_container_width=True):
        update_fn(oid, **{"単価": price, "単位": unit, "金額": round(price * qty)})
        done(f"単価・金額を保存しました（{o.get('原料名')}：{price * qty:,.0f}円）")

# ════════════════════════════════════════════════════════════════
#  使用・購入・発注の統合分析 ＋ 使い過ぎ検知 ＋ 在庫適正化
# ════════════════════════════════════════════════════════════════
def _period_labels(dt, gran):
    if gran == "日": return dt.dt.strftime("%Y-%m-%d")
    if gran == "週": return (dt - pd.to_timedelta(dt.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d") + "週"
    if gran == "年": return dt.dt.strftime("%Y")
    return dt.dt.strftime("%Y-%m")

def _period_index(d_from, d_to, gran):
    idx = pd.date_range(pd.Timestamp(d_from), pd.Timestamp(d_to), freq="D")
    return list(dict.fromkeys(_period_labels(pd.Series(idx), gran)))

def _sum_by(df, kind, cols, qcol="数量", mcol="金額", ccol="回数"):
    return df[df["種別"] == kind].groupby(cols).agg(**{f"{kind}量": (qcol, "sum"), f"{kind}金額": (mcol, "sum"), f"{kind}回数": (ccol, "sum")})

def build_cost_df():
    """日別の「使用」「購入（入荷）」「発注」を全品目（こんにゃく粉・原料・資材）で統一化"""
    if "cost_df" in _DC: return _DC["cost_df"]
    pb = _PriceBook(); rows = []
    def add(d, kind, cat, item, qty, unit, is_supply, cnt=1, maker=None):
        price, src = pb.get(item, d, is_supply, maker=maker)
        rows.append({"日付": d, "区分": cat, "品目": item, "種別": kind, "数量": float(qty), "単位": unit, "回数": int(cnt),
                     "単価(円/単位)": price, "金額": (qty * price) if price is not None else None, "単価の根拠": src})
    u = build_usage_df(brewing, use_cache=True)
    if not u.empty:
        u2 = u[~u["原料名"].astype(str).map(_is_water_name)].copy()
        if not u2.empty:
            u2["日"] = u2["仕込日"].map(norm_date_str)
            u2["投入量(kg)"] = pd.to_numeric(u2["投入量(kg)"], errors="coerce").fillna(0)
            for (d, n, mk), g in u2.groupby(["日", "原料名", "入荷メーカー"], dropna=False):
                kg = g["投入量(kg)"].sum()
                if kg > 0 and parse_any_date(d):
                    add(d, "使用", "こんにゃく粉" if is_konjac_material(n) else "原料", n, kg, "kg", False, cnt=g["仕込No"].nunique(), maker=(str(mk).strip() or None))
    for a in arrivals:
        n, d = str(a.get("原料種別", "")).strip(), norm_date_str(a.get("入荷日"))
        kg = to_float(a.get("総量(kg)")) or (to_float(a.get("袋数")) * to_float(a.get("1袋重量(kg)")))
        if n and kg > 0 and parse_any_date(d):
            add(d, "購入", "こんにゃく粉" if is_konjac_material(n) else "原料", n, kg, "kg", False, cnt=1, maker=(str(a.get("メーカー", "")).strip() or None))
    sup = {s_.get("資材ID"): (s_.get("資材名"), (str(s_.get("カテゴリ", "")).strip() or "資材")) for s_ in supplies}
    sup_names = {v[0]: v[1] for v in sup.values() if v[0]}
    for l in supply_logs:
        kind = {"使用": "使用", "入荷": "購入"}.get(l.get("処理"))
        if not kind or "棚卸" in str(l.get("備考", "")): continue
        n, cat = sup.get(l.get("資材ID"), (None, None))
        q, d = to_float(l.get("数量")), norm_date_str(l.get("登録日"))
        if n and q > 0 and parse_any_date(d): add(d, kind, cat, n, q, "個", True, cnt=1)
    for o in parse_purchase_orders(order_points):
        if o.get("ステータス") == "取消": continue
        n = str(o.get("原料名", "")).strip(); d = norm_date_str(o.get("発注日")); qty = to_float(o.get("個数"))
        if not n or qty <= 0 or not parse_any_date(d): continue
        is_sup = (o.get("発注区分") == "衛生資材") or (n in sup_names)
        cat = sup_names.get(n, "資材") if is_sup else ("こんにゃく粉" if is_konjac_material(n) else "原料")
        u_ord = str(o.get("単位", "")).strip() or ("個" if is_sup else "袋")
        amt_ord = to_float(o.get("金額")) or (to_float(o.get("単価")) * qty)
        qty_norm = qty if is_sup else (qty if u_ord == "kg" else qty * _bag_weight(n))
        unit_norm = "個" if is_sup else "kg"
        if amt_ord > 0:
            rows.append({"日付": d, "区分": cat, "品目": n, "種別": "発注", "数量": float(qty_norm), "単位": unit_norm, "回数": 1,
                         "単価(円/単位)": (amt_ord / qty_norm) if qty_norm > 0 else None, "金額": float(amt_ord), "単価の根拠": f"発注入力 {d}"})
        else:
            add(d, "発注", cat, n, qty_norm, unit_norm, is_sup, cnt=1, maker=(str(o.get("メーカー", "")).strip() or None))
    df = pd.DataFrame(rows, columns=["日付", "区分", "品目", "種別", "数量", "単位", "回数", "単価(円/単位)", "金額", "単価の根拠"])
    df["日付_dt"] = pd.to_datetime(df["日付"], errors="coerce")
    df = df[df["日付_dt"].notna()].copy()
    for c in ("単価(円/単位)", "金額"): df[c] = pd.to_numeric(df[c], errors="coerce")
    _DC["cost_df"] = df
    return df

def build_recipe_variance_df():
    """配合理論値 vs 実投入量（こんにゃく粉ブレンド合算・夏場石灰増量考慮・差額円計算）"""
    if "recipe_var_df" in _DC: return _DC["recipe_var_df"]
    pb = _PriceBook()
    rmap = {str(r.get("品名", "")).strip(): safe_parse_recipe(r.get("配合JSON")) for r in recipes_raw if r.get("大カテゴリ") != "調味料" and r.get("品名")}
    rows = []
    for b in brewing:
        pname = str(b.get("品名", "")).strip(); rec = rmap.get(pname)
        if not rec: continue
        size = to_float(b.get("仕込量(kg)")); lime_l = to_float(b.get("石灰水(L)"))
        if size <= 0: continue
        bdate_s = norm_date_str(b.get("仕込日")); bdate = parse_any_date(bdate_s) or today_jst()
        no = str(b.get("仕込No", "")); op = str(b.get("メーカー", ""))
        lime_cfg = parse_lime_config(order_points, product_name=pname)
        lime_on = is_lime_boost_active(lime_cfg, bdate)

        act_by_name = {}
        act_k_kg, act_k_cost, act_k_priced = 0.0, 0.0, False
        for it in _items_of(b):
            nm = str(it.get("原料名", "")).strip()
            if not nm or _is_water_name(nm): continue
            kg = to_float(it.get("kg")); p, _ = pb.get(nm, bdate_s, False)
            if is_konjac_material(nm):
                act_k_kg += kg
                if p is not None: act_k_cost += kg * p; act_k_priced = True
            else:
                act_by_name[nm] = act_by_name.get(nm, 0.0) + kg

        theo_k_kg, theo_k_lbl = 0.0, "こんにゃく精粉"
        theo_other = {}
        for rit in rec:
            nm = str(rit.get("原料名", "")).strip()
            if not nm or _is_water_name(nm): continue
            rat = to_float(rit.get("比率", 0))
            if _is_lime_name(nm):
                if lime_on: rat += float(lime_cfg.get("add_ratio", 0.01))
                tkg = lime_l * (rat / 10.0)
            else:
                tkg = size * (rat / 100.0)
            if is_konjac_material(nm): theo_k_kg += tkg; theo_k_lbl = nm
            else: theo_other[nm] = theo_other.get(nm, 0.0) + tkg

        if theo_k_kg > 0 or act_k_kg > 0:
            up = (act_k_cost / act_k_kg) if (act_k_priced and act_k_kg > 0) else pb.get(theo_k_lbl, bdate_s, False)[0]
            diff = act_k_kg - theo_k_kg
            rows.append({"仕込日": bdate_s, "仕込No": no, "品名": pname, "担当者": op, "仕込量(kg)": size, "区分": "こんにゃく粉", "原料名": "こんにゃく粉（合算）",
                         "理論量(kg)": round(theo_k_kg, 3), "実投入(kg)": round(act_k_kg, 3), "差(kg)": round(diff, 3),
                         "差(%)": round(diff / theo_k_kg * 100, 1) if theo_k_kg > 0 else None,
                         "単価(円/kg)": up, "差額(円)": round(diff * up) if up is not None else None})
        for nm in set(theo_other) | set(act_by_name):
            tkg, akg = theo_other.get(nm, 0.0), act_by_name.get(nm, 0.0)
            if tkg == 0 and akg == 0: continue
            p, _ = pb.get(nm, bdate_s, False); diff = akg - tkg
            rows.append({"仕込日": bdate_s, "仕込No": no, "品名": pname, "担当者": op, "仕込量(kg)": size, "区分": "原料", "原料名": nm,
                         "理論量(kg)": round(tkg, 3), "実投入(kg)": round(akg, 3), "差(kg)": round(diff, 3),
                         "差(%)": round(diff / tkg * 100, 1) if tkg > 0 else None,
                         "単価(円/kg)": p, "差額(円)": round(diff * p) if p is not None else None})
    df = pd.DataFrame(rows, columns=["仕込日", "仕込No", "品名", "担当者", "仕込量(kg)", "区分", "原料名", "理論量(kg)", "実投入(kg)", "差(kg)", "差(%)", "単価(円/kg)", "差額(円)"])
    _DC["recipe_var_df"] = df
    return df

def render_overuse_comparison(cur, prev, yoy, s_d, e_d, sel_cat, sel_items):
    sec_title("🚨 1. 配合理論値 vs 実投入量（こんにゃく粉・原料の使い過ぎチェック）")
    hint("製造記録の実投入量と、配合マスタの理論値（夏場石灰増量含む・ブレンド粉は合算比較）を突き合わせます。＋が大きいほど使い過ぎです。")
    vdf = build_recipe_variance_df()
    vcur = vdf[in_period(vdf["仕込日"], s_d, e_d)].copy() if not vdf.empty else vdf
    if not vcur.empty and sel_cat: vcur = vcur[vcur["区分"].isin(sel_cat)]
    if not vcur.empty and sel_items:
        vcur = vcur[vcur["原料名"].isin(sel_items) | ((vcur["区分"] == "こんにゃく粉") & any(is_konjac_material(x) for x in sel_items))]
    if vcur.empty:
        st.info("対象期間にレシピ突合できる製造記録がありません。")
    else:
        over_kg = vcur[vcur["差(kg)"] > 0]["差(kg)"].sum()
        over_yen = vcur[vcur["差額(円)"].fillna(0) > 0]["差額(円)"].sum()
        net_kg = vcur["差(kg)"].sum()
        net_yen = vcur["差額(円)"].fillna(0).sum()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("🔺 使い過ぎ合計(量)", f"+{fmt_kg(round(over_kg, 2))} kg")
        c2.metric("💸 使い過ぎ合計(金額)", f"+{over_yen:,.0f} 円")
        c3.metric("純差異(実−理論)", f"{net_kg:+.2f} kg")
        c4.metric("純差異金額", f"{net_yen:+,.0f} 円")
        g_m = vcur.groupby("原料名", as_index=False).agg(理論量kg=("理論量(kg)", "sum"), 実投入kg=("実投入(kg)", "sum"), 差kg=("差(kg)", "sum"), 差額円=("差額(円)", "sum")).sort_values("差額円", ascending=False)
        g_m["超過率%"] = [round(d / t * 100, 1) if t > 0 else None for d, t in zip(g_m["差kg"], g_m["理論量kg"])]
        fig_v = px.bar(g_m.sort_values("差kg"), x="差kg", y="原料名", orientation="h", color="差kg",
                       color_continuous_scale=["#0f766e", "#e2e8f0", "#b91c1c"], color_continuous_midpoint=0, title="原料別：実投入 − 配合理論値 (kg)")
        fig_v.update_layout(plot_bgcolor="#ffffff", height=max(260, 32 * len(g_m) + 60), yaxis_title="")
        st.plotly_chart(fig_v, use_container_width=True)
        st.dataframe(fmt_df_numeric(g_m.round(2), ["理論量kg", "実投入kg", "差kg", "差額円"]), use_container_width=True, hide_index=True)
        with st.expander("🔍 使い過ぎが大きい仕込（上位30件）"):
            top_v = vcur[vcur["差(kg)"] > 0.05].sort_values("差額(円)", ascending=False).head(30)
            if top_v.empty: st.caption("0.05kg超の使い過ぎはありません。")
            else: st.dataframe(fmt_df_numeric(top_v[["仕込日", "仕込No", "品名", "原料名", "理論量(kg)", "実投入(kg)", "差(kg)", "差(%)", "差額(円)", "担当者"]], ["理論量(kg)", "実投入(kg)", "差(kg)", "差額(円)"]), use_container_width=True, hide_index=True)
            download_buttons({"理論値との差異明細": vcur}, f"使い過ぎチェック_{today_jst()}", "ov_var_dl")

    st.markdown("---")
    sec_title("📈 2. 急増アラート（前期・前年同期間比での使い過ぎ／買い過ぎ）")
    c_th, c_ref = st.columns([2, 2])
    th_pct = c_th.slider("アラート基準（増減率 +% 以上）", 5, 100, 20, 5, key="ov_th")
    ref_mode = c_ref.radio("比較相手", ["前の同じ長さの期間", "前年同期間"], horizontal=True, key="ov_ref")
    ref_df = prev if ref_mode.startswith("前") else yoy
    if ref_df is None or ref_df.empty:
        st.info("比較対象のデータがありません（「全期間」以外を選ぶと比較できます）。")
    else:
        def _ag(d, k): return d[d["種別"] == k].groupby(["品目", "区分", "単位"]).agg(量=("数量", "sum"), 円=("金額", "sum"))
        a_cur = _ag(cur, "使用").join(_ag(ref_df, "使用"), lsuffix="_今期", rsuffix="_比較", how="outer").fillna(0).reset_index()
        a_cur["量増減%"] = [round((c - p) / p * 100, 1) if p > 0 else (999.0 if c > 0 else 0.0) for c, p in zip(a_cur["量_今期"], a_cur["量_比較"])]
        a_cur["金額差(円)"] = (a_cur["円_今期"] - a_cur["円_比較"]).round(0)
        surged = a_cur[(a_cur["量増減%"] >= th_pct) & (a_cur["量_今期"] > 0)].sort_values("金額差(円)", ascending=False)
        if surged.empty: alert_box(f"✅ +{th_pct}% 以上の使用急増品目はありません。", "ok")
        else:
            alert_box(f"⚠️ {len(surged)}品目で使用量が +{th_pct}% 以上増えています。", "warn")
            st.dataframe(fmt_df_numeric(surged[["区分", "品目", "単位", "量_比較", "量_今期", "量増減%", "円_比較", "円_今期", "金額差(円)"]], ["量_比較", "量_今期", "円_比較", "円_今期", "金額差(円)"]), use_container_width=True, hide_index=True)

    st.markdown("---")
    sec_title("🍥 3. 製品別：原料原価（円／仕込100kg）＆原単位比較")
    u_all = build_usage_df(brewing, use_cache=True)
    if not u_all.empty:
        uf = u_all[(~u_all["原料名"].astype(str).map(_is_water_name)) & in_period(u_all["仕込日"], s_d, e_d)].copy()
        if not uf.empty:
            pb = _PriceBook()
            uf["投入量(kg)"] = pd.to_numeric(uf["投入量(kg)"], errors="coerce").fillna(0)
            uf["金額"] = [kg * p if (p := pb.get(nm, norm_date_str(dt), False, maker=(str(mk).strip() or None))[0]) is not None else 0.0
                        for nm, dt, kg, mk in zip(uf["原料名"], uf["仕込日"], uf["投入量(kg)"], uf["入荷メーカー"])]
            bt_rows = [{"仕込No": b.get("仕込No"), "品名": b.get("品名"), "仕込量": to_float(b.get("仕込量(kg)"))} for b in brewing
                       if (s_d is None or (parse_any_date(b.get("仕込日")) and s_d <= parse_any_date(b.get("仕込日")) <= e_d))]
            bt = pd.DataFrame(bt_rows)
            if not bt.empty:
                bt = bt[bt["仕込量"] > 0]
                by_b = uf.groupby("仕込No").agg(原料kg=("投入量(kg)", "sum"), 原料円=("金額", "sum"))
                bt = bt.join(by_b, on="仕込No").fillna(0)
                gp = bt.groupby("品名", as_index=False).agg(仕込回数=("仕込No", "count"), 仕込量kg=("仕込量", "sum"), 原料kg=("原料kg", "sum"), 原料円=("原料円", "sum"))
                gp["原料kg/100kg"] = (gp["原料kg"] / gp["仕込量kg"] * 100).round(2)
                gp["原料円/100kg"] = (gp["原料円"] / gp["仕込量kg"] * 100).round(0)
                gp = gp.sort_values("原料円/100kg", ascending=False)
                fig_p = px.bar(gp.head(20).sort_values("原料円/100kg"), x="原料円/100kg", y="品名", orientation="h", text="原料円/100kg", title="製品別 原料原価（円／仕込100kg）")
                fig_p.update_traces(texttemplate="%{text:,.0f}円", textposition="outside", marker_color="#0f766e")
                fig_p.update_layout(plot_bgcolor="#ffffff", height=max(260, 32 * min(len(gp), 20) + 60), yaxis_title="")
                st.plotly_chart(fig_p, use_container_width=True)
                st.dataframe(fmt_df_numeric(gp.round(2), ["仕込量kg", "原料kg", "原料円", "原料kg/100kg", "原料円/100kg"]), use_container_width=True, hide_index=True)

            st.markdown("---")
            sec_title("🏢 4. メーカー・グレード別：消費量・金額・実質単価比較")
            uf["メーカー"] = uf["入荷メーカー"].fillna("").astype(str).replace("", "（未設定）")
            uf["グレード"] = uf["グレード"].fillna("").astype(str).replace("", "（未設定）")
            gm = uf.groupby(["原料名", "メーカー", "グレード"], as_index=False).agg(消費量kg=("投入量(kg)", "sum"), 使用金額円=("金額", "sum"), 仕込回数=("仕込No", "nunique"))
            gm["実質単価(円/kg)"] = [round(c / k, 1) if k > 0 else 0 for c, k in zip(gm["使用金額円"], gm["消費量kg"])]
            st.dataframe(fmt_df_numeric(gm.sort_values("使用金額円", ascending=False).round(2), ["消費量kg", "使用金額円", "実質単価(円/kg)"]), use_container_width=True, hide_index=True)

def render_inventory_optimization(cur_all, days):
    hint("全品目（こんにゃく粉・原料・資材）の現在庫・月平均使用量・発注頻度・在庫回転日数を算出し、欠品／過剰／発注頻度過多を自動診断します。")
    c1, c2, c3 = st.columns(3)
    lt_days = c1.number_input("🚚 想定リードタイム（日）", 1, 60, 7, key="opt_lt")
    sf_days = c2.number_input("🛡️ 安全在庫日数（日）", 0, 90, 7, key="opt_sf")
    max_days = c3.number_input("📦 過剰在庫ライン（日分）", 15, 365, 60, key="opt_max")
    pb = _PriceBook(); t_s = str(today_jst())
    use_g = cur_all[cur_all["種別"] == "使用"].groupby("品目").agg(使用量=("数量", "sum"), 使用円=("金額", "sum"), 使用回数=("回数", "sum"))
    ord_g = cur_all[cur_all["種別"] == "発注"].groupby("品目").agg(発注量=("数量", "sum"), 発注円=("金額", "sum"), 発注回数=("回数", "sum"))
    rows = []
    def _judge(daily, cur_q, oc):
        if daily == 0 and cur_q > 0: return "💤 不動在庫"
        dl = (cur_q / daily) if daily > 0 else None
        if dl is not None and dl < lt_days + sf_days: return "⚠️ 欠品リスク"
        if dl is not None and dl > max_days: return "🔵 過剰在庫"
        if oc >= max(3, days / 12): return "🟡 発注頻度多"
        return "✅ 適正"
    for m in sorted_materials():
        wt = _bag_weight(m); cur_kg = type_totals_kg.get(m, 0.0); pt_bag, _ = parse_op_data(order_points.get(m, 0.0))
        p_kg, _ = pb.get(m, t_s, False)
        uk = float(use_g.loc[m, "使用量"]) if m in use_g.index else 0.0
        uc = float(use_g.loc[m, "使用円"]) if m in use_g.index else 0.0
        oc = int(ord_g.loc[m, "発注回数"]) if m in ord_g.index else 0
        oq = float(ord_g.loc[m, "発注量"]) if m in ord_g.index else 0.0
        daily = uk / days if days > 0 else 0.0
        dl = (cur_kg / daily) if daily > 0 else None
        rows.append({"区分": "こんにゃく粉" if is_konjac_material(m) else "原料", "品目": m, "単位": "kg", "判定": _judge(daily, cur_kg, oc),
                     "現在庫": round(cur_kg, 1), "在庫金額(円)": round(cur_kg * p_kg) if p_kg is not None else 0,
                     "単価(円/単位)": round(p_kg, 1) if p_kg is not None else None,
                     "月平均使用": round(daily * 30, 1), "期間使用金額": round(uc), "回転日数": round(dl, 1) if dl is not None else None,
                     "発注回数": oc, "1回平均発注": round(oq / oc, 1) if oc > 0 else 0.0,
                     "現発注点(袋/個)": pt_bag, "推奨発注点": round(daily * (lt_days + sf_days) / wt, 1), "推奨1回発注": round(daily * 30 / wt, 1)})
    for s_ in sorted_supplies():
        sid = s_.get("資材ID"); nm = str(s_.get("資材名", "")).strip()
        if not nm: continue
        cur_q = _SUP_INV.get(sid, 0.0); pt_q = to_float(s_.get("発注点"), 0.0)
        p_u, _ = pb.get(nm, t_s, True)
        uk = float(use_g.loc[nm, "使用量"]) if nm in use_g.index else 0.0
        uc = float(use_g.loc[nm, "使用円"]) if nm in use_g.index else 0.0
        oc = int(ord_g.loc[nm, "発注回数"]) if nm in ord_g.index else 0
        oq = float(ord_g.loc[nm, "発注量"]) if nm in ord_g.index else 0.0
        daily = uk / days if days > 0 else 0.0
        dl = (cur_q / daily) if daily > 0 else None
        rows.append({"区分": str(s_.get("カテゴリ", "")).strip() or "資材", "品目": nm, "単位": "個", "判定": _judge(daily, cur_q, oc),
                     "現在庫": round(cur_q, 1), "在庫金額(円)": round(cur_q * p_u) if p_u is not None else 0,
                     "単価(円/単位)": round(p_u, 1) if p_u is not None else None,
                     "月平均使用": round(daily * 30, 1), "期間使用金額": round(uc), "回転日数": round(dl, 1) if dl is not None else None,
                     "発注回数": oc, "1回平均発注": round(oq / oc, 1) if oc > 0 else 0.0,
                     "現発注点(袋/個)": pt_q, "推奨発注点": round(daily * (lt_days + sf_days), 1), "推奨1回発注": round(daily * 30, 1)})
    odf = pd.DataFrame(rows)
    if odf.empty: st.info("データがありません。"); return
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("💰 総在庫金額", f"{odf['在庫金額(円)'].sum():,.0f} 円")
    k2.metric("⚠️ 欠品リスク", f"{(odf['判定'] == '⚠️ 欠品リスク').sum()} 品目")
    k3.metric("🔵 過剰 / 💤 不動", f"{odf['判定'].isin(['🔵 過剰在庫', '💤 不動在庫']).sum()} 品目")
    k4.metric("🟡 発注頻度多", f"{(odf['判定'] == '🟡 発注頻度多').sum()} 品目")
    f_st = st.multiselect("判定で絞り込み", ["⚠️ 欠品リスク", "🔵 過剰在庫", "🟡 発注頻度多", "💤 不動在庫", "✅ 適正"], key="opt_flt")
    show = (odf[odf["判定"].isin(f_st)] if f_st else odf).sort_values(["判定", "在庫金額(円)"], ascending=[True, False])
    st.dataframe(fmt_df_numeric(show, ["現在庫", "在庫金額(円)", "単価(円/単位)", "月平均使用", "期間使用金額", "回転日数", "1回平均発注", "現発注点(袋/個)", "推奨発注点", "推奨1回発注"]), use_container_width=True, hide_index=True)
    plot_df = show[(show["在庫金額(円)"] > 0) | (show["期間使用金額"] > 0)].copy()
    if not plot_df.empty:
        plot_df["回転日数_表示"] = plot_df["回転日数"].fillna(max_days * 1.5).clip(upper=365)
        fig_b = px.scatter(plot_df, x="回転日数_表示", y="在庫金額(円)", size=plot_df["期間使用金額"].clip(lower=1000), color="判定",
                           hover_name="品目", hover_data=["区分", "現在庫", "発注回数", "推奨発注点"], title="在庫回転日数 × 在庫金額（バブル＝期間使用金額）",
                           color_discrete_map={"⚠️ 欠品リスク": "#b91c1c", "🔵 過剰在庫": "#2563eb", "🟡 発注頻度多": "#d97706", "💤 不動在庫": "#64748b", "✅ 適正": "#0f766e"})
        fig_b.add_vline(x=lt_days + sf_days, line_dash="dash", line_color="#b91c1c", annotation_text="発注点ライン")
        fig_b.add_vline(x=max_days, line_dash="dash", line_color="#2563eb", annotation_text="過剰ライン")
        fig_b.update_layout(plot_bgcolor="#ffffff", xaxis_title="在庫回転日数（日）")
        st.plotly_chart(fig_b, use_container_width=True)
    download_buttons({"在庫適正化診断": show}, f"在庫適正化診断_{today_jst()}", "opt_dl")

def render_cost_analysis():
    df0 = build_cost_df()
    if df0.empty:
        st.info("使用・購入・発注の実績がまだありません。"); return
    c1, c2, c3 = st.columns([1.1, 2, 1.4])
    with c1: s_d, e_d = period_select("cost", default="直近12ヶ月")
    with c2: sel_cat = st.multiselect("区分（空欄＝すべて）", sorted(df0["区分"].unique()), key="cost_cats")
    base0 = df0[df0["区分"].isin(sel_cat)] if sel_cat else df0
    with st.expander("🔎 品目を絞り込む（必要なときだけ）"):
        sel_items = st.multiselect("品目", sorted(base0["品目"].unique()), key="cost_items")
    if sel_items: base0 = base0[base0["品目"].isin(sel_items)]
    d_min, d_max = df0["日付_dt"].min().date(), df0["日付_dt"].max().date()
    d_from, d_to = (s_d or d_min), (e_d or d_max)
    days = max(1, (d_to - d_from).days + 1)
    with c3: gran = st.radio("集計", ["日", "週", "月", "年"], horizontal=True, index=3 if days > 500 else (2 if days > 90 else (1 if days > 31 else 0)), key="cost_gran")
    cur = base0[(base0["日付_dt"].dt.date >= d_from) & (base0["日付_dt"].dt.date <= d_to)].copy()
    if cur.empty: st.info("対象期間内の実績がありません。"); return
    cur["期間"] = _period_labels(cur["日付_dt"], gran)
    prev = yoy = None
    if s_d is not None:
        p_to = d_from - timedelta(days=1); p_from = p_to - timedelta(days=days - 1)
        prev = base0[(base0["日付_dt"].dt.date >= p_from) & (base0["日付_dt"].dt.date <= p_to)].copy()
        try: y_from = d_from.replace(year=d_from.year - 1)
        except Exception: y_from = d_from - timedelta(days=365)
        try: y_to = d_to.replace(year=d_to.year - 1)
        except Exception: y_to = d_to - timedelta(days=365)
        yoy = base0[(base0["日付_dt"].dt.date >= y_from) & (base0["日付_dt"].dt.date <= y_to)].copy()
    use_amt_tot = cur[cur["種別"] == "使用"]["金額"].sum()
    buy_amt_tot = cur[cur["種別"] == "購入"]["金額"].sum()
    ord_amt_tot = cur[cur["種別"] == "発注"]["金額"].sum()
    ord_cnt_tot = int(cur[cur["種別"] == "発注"]["回数"].sum())
    missing = sorted(cur[cur["金額"].isna()]["品目"].unique())
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("💴 使用金額", f"{use_amt_tot:,.0f} 円")
    k2.metric("🛒 購入(入荷)金額", f"{buy_amt_tot:,.0f} 円")
    k3.metric("📝 発注金額", f"{ord_amt_tot:,.0f} 円", f"{ord_cnt_tot} 回", delta_color="off")
    k4.metric("購入 − 使用", f"{buy_amt_tot - use_amt_tot:+,.0f} 円")
    k5.metric("単価未設定", f"{len(missing)} 品目")
    if missing:
        st.warning("単価未設定の品目は金額に含まれていません：" + "、".join(missing[:12]) + ("…" if len(missing) > 12 else "")
                   + " →「⚙️ マスタ設定 → ⚗️ 原料・こんにゃく粉 / 📦 資材」で一括登録できます。")

    view = st.radio("表示", ["🚨 使い過ぎ・比較", "📅 推移（日/週/月/年）", "🎯 在庫適正化・頻度", "🔀 品目別・月年別", "🆚 比較・統計", "🧾 記録"], horizontal=True, key="cost_view", label_visibility="collapsed")
    if view == "🚨 使い過ぎ・比較":
        render_overuse_comparison(cur, prev, yoy, s_d, e_d, sel_cat, sel_items)
    elif view == "🎯 在庫適正化・頻度":
        render_inventory_optimization(cur, days)
    elif view == "📅 推移（日/週/月/年）":
        a1, a2 = st.columns(2)
        metric = a1.radio("見る項目", ["💴 金額", "📦 数量", "🔁 頻度(回数)"], horizontal=True, key="cost_metric")
        show = a2.multiselect("種別", ["使用", "購入", "発注"], default=["使用", "購入", "発注"], key="cost_show")
        ycol = "金額" if metric.startswith("💴") else ("数量" if metric.startswith("📦") else "回数")
        work = cur[cur["種別"].isin(show)] if show else cur
        if ycol == "数量" and work["単位"].nunique() > 1:
            st.info("数量は品目によって単位（kg／個）が違います。「区分」または「品目」を絞ると数量で見られます。")
        else:
            g = work.groupby(["期間", "種別"])[ycol].sum().reset_index().sort_values("期間")
            ytitle = "円" if ycol == "金額" else ("回" if ycol == "回数" else work["単位"].iloc[0])
            fig = px.bar(g, x="期間", y=ycol, color="種別", barmode="group", color_discrete_map={"使用": "#0f766e", "購入": "#f59e0b", "発注": "#2563eb"}, title=f"{gran}別 {metric}（{ytitle}）")
            fig.update_xaxes(type="category"); fig.update_layout(plot_bgcolor="#ffffff", yaxis_title=ytitle)
            st.plotly_chart(fig, use_container_width=True)
            pv = g.pivot_table(index="期間", columns="種別", values=ycol, aggfunc="sum", fill_value=0)
            for c in ("使用", "購入", "発注"):
                if c not in pv.columns: pv[c] = 0.0
            pv = pv[["使用", "購入", "発注"]]; pv["購入 − 使用"] = pv["購入"] - pv["使用"]
            pv = pv.sort_index().reset_index()
            fmt = (lambda x: f"{x:,.0f}") if ycol in ("金額", "回数") else (lambda x: fmt_kg(round(x, 2)))
            st.dataframe(pv.assign(**{c: pv[c].map(fmt) for c in pv.columns if c != "期間"}), use_container_width=True, hide_index=True)
            download_buttons({f"{gran}別": pv}, f"使用購入発注_{gran}別_{today_jst()}", "cost_tr_dl")
    elif view == "🔀 品目別・月年別":
        sec_title("品目別：使用・購入・発注")
        keys = ["区分", "品目", "単位"]
        m = _sum_by(cur, "使用", keys).join(_sum_by(cur, "購入", keys), how="outer").join(_sum_by(cur, "発注", keys), how="outer").fillna(0).reset_index()
        m["購入−使用（金額）"] = m["購入金額"] - m["使用金額"]
        m = m.sort_values("使用金額", ascending=False)
        top = m.head(15)
        figi = px.bar(top.melt(id_vars="品目", value_vars=["使用金額", "購入金額", "発注金額"], var_name="種別", value_name="金額"), x="品目", y="金額", color="種別", barmode="group",
                      color_discrete_map={"使用金額": "#0f766e", "購入金額": "#f59e0b", "発注金額": "#2563eb"}, title="品目別 金額（使用 vs 購入 vs 発注）")
        figi.update_layout(plot_bgcolor="#ffffff"); st.plotly_chart(figi, use_container_width=True)
        st.dataframe(fmt_df_numeric(m, [c for c in m.columns if c not in keys]), use_container_width=True, hide_index=True)
        download_buttons({"品目別": m}, f"品目別_使用購入発注_{today_jst()}", "cost_item_dl")
        st.markdown("---")
        c_pk, c_gr = st.columns([2, 1])
        pick = c_pk.selectbox("品目を選んで月別／年別推移と単価推移を見る", sorted(cur["品目"].unique()), key="cost_item_pick")
        pgr = c_gr.radio("集計単位", ["月", "年"], horizontal=True, key="cost_item_gr")
        one = base0[base0["品目"] == pick].copy(); one["時期"] = _period_labels(one["日付_dt"], pgr)
        pvm = one.pivot_table(index="時期", columns="種別", values=["数量", "金額", "回数"], aggfunc="sum", fill_value=0)
        pvm.columns = [f"{b}{'量' if a == '数量' else ('金額' if a == '金額' else '回数')}" for a, b in pvm.columns]
        pvm = pvm.sort_index().reset_index()
        figm = px.bar(one.groupby(["時期", "種別"])["金額"].sum().reset_index(), x="時期", y="金額", color="種別", barmode="group",
                      color_discrete_map={"使用": "#0f766e", "購入": "#f59e0b", "発注": "#2563eb"}, title=f"{pick}：{pgr}別 金額推移")
        figm.update_xaxes(type="category"); figm.update_layout(plot_bgcolor="#ffffff"); st.plotly_chart(figm, use_container_width=True)
        st.dataframe(fmt_df_numeric(pvm, [c for c in pvm.columns if c != "時期"]), use_container_width=True, hide_index=True)
        pts = _build_price_index()["order_pts"].get(pick, [])
        if pts:
            pt_df = pd.DataFrame([{"発注日": d, "単価(円)": p, "単位": u, "メーカー": mk or "（未設定）"} for d, p, u, _, mk in pts])
            fig_pr = px.line(pt_df, x="発注日", y="単価(円)", color="メーカー", markers=True, title=f"{pick}：発注単価の推移（円）")
            fig_pr.update_xaxes(type="category"); fig_pr.update_layout(plot_bgcolor="#ffffff"); st.plotly_chart(fig_pr, use_container_width=True)
    elif view == "🆚 比較・統計":
        ref_mode = st.radio("比較対象", ["前期（同じ長さの直前期間）", "前年同期間"], horizontal=True, key="cmp_mode")
        ref = prev if ref_mode.startswith("前期") else yoy
        if ref is None or ref.empty: st.info("比較対象のデータがありません（「全期間」以外を選んでください）。")
        else:
            def _agg(df, kind, col): return df[df["種別"] == kind].groupby("品目")[col].sum()
            cmp_ = pd.DataFrame({"今期使用円": _agg(cur, "使用", "金額"), "比較使用円": _agg(ref, "使用", "金額"),
                                 "今期発注円": _agg(cur, "発注", "金額"), "比較発注円": _agg(ref, "発注", "金額"),
                                 "今期発注回数": _agg(cur, "発注", "回数"), "比較発注回数": _agg(ref, "発注", "回数")}).fillna(0).reset_index().rename(columns={"index": "品目"})
            cmp_["使用増減%"] = [round((a - b) / b * 100, 1) if b else None for a, b in zip(cmp_["今期使用円"], cmp_["比較使用円"])]
            cmp_["発注増減%"] = [round((a - b) / b * 100, 1) if b else None for a, b in zip(cmp_["今期発注円"], cmp_["比較発注円"])]
            st.dataframe(fmt_df_numeric(cmp_.sort_values("今期使用円", ascending=False), ["今期使用円", "比較使用円", "今期発注円", "比較発注円", "今期発注回数", "比較発注回数"]), use_container_width=True, hide_index=True)
            download_buttons({"期間比較": cmp_}, f"期間比較_{today_jst()}", "cost_cmp_dl")
        st.markdown("---")
        sec_title(f"統計（{gran}ごとの使用量のばらつき・変動係数 CV%）")
        idx = _period_index(d_from, d_to, gran); srows = []
        for item, g in cur[cur["種別"] == "使用"].groupby("品目"):
            sq = g.groupby("期間")["数量"].sum().reindex(idx, fill_value=0)
            sm = g.groupby("期間")["金額"].sum().reindex(idx, fill_value=0)
            mq, sd = sq.mean(), sq.std(ddof=0)
            srows.append({"品目": item, "区分": g["区分"].iloc[0], "単位": g["単位"].iloc[0], "使用した期間": int((sq > 0).sum()), "平均": round(mq, 2),
                          "最大": round(sq.max(), 2), "最小": round(sq.min(), 2), "標準偏差": round(sd, 2), "変動係数(%)": round(sd / mq * 100, 1) if mq > 0 else 0,
                          "平均金額": round(sm.mean()), "合計金額": round(sm.sum())})
        if srows:
            sdf = pd.DataFrame(srows).sort_values("合計金額", ascending=False)
            st.dataframe(fmt_df_numeric(sdf, ["平均", "最大", "最小", "標準偏差", "変動係数(%)", "平均金額", "合計金額"]), use_container_width=True, hide_index=True)
            download_buttons({"統計": sdf}, f"使用量統計_{gran}_{today_jst()}", "cost_stat_dl")
        st.markdown("---")
        sec_title("検証：発注・購入（入荷）・使用の金額（月別）")
        mm = cur.assign(月=cur["日付_dt"].dt.strftime("%Y-%m"))
        vf = pd.concat([mm[mm["種別"] == "発注"].groupby("月")["金額"].sum().rename("発注金額"),
                        mm[mm["種別"] == "購入"].groupby("月")["金額"].sum().rename("購入(入荷)金額"),
                        mm[mm["種別"] == "使用"].groupby("月")["金額"].sum().rename("使用金額")], axis=1).fillna(0).reset_index().rename(columns={"index": "月"})
        st.dataframe(fmt_df_numeric(vf, ["発注金額", "購入(入荷)金額", "使用金額"]), use_container_width=True, hide_index=True)
    else:
        c_a, c_b = st.columns(2)
        k_sel = c_a.radio("種別", ["すべて", "使用", "購入", "発注"], horizontal=True, key="cost_rec_kind")
        only_missing = c_b.checkbox("単価が未設定の記録だけ", key="cost_only_missing")
        rec = cur[["日付", "種別", "区分", "品目", "数量", "単位", "回数", "単価(円/単位)", "金額", "単価の根拠"]].copy()
        if k_sel != "すべて": rec = rec[rec["種別"] == k_sel]
        if only_missing: rec = rec[rec["金額"].isna()]
        rec = rec.sort_values(["日付", "種別", "品目"], ascending=[False, True, True])
        rec["数量"] = rec["数量"].round(3); rec["単価(円/単位)"] = rec["単価(円/単位)"].round(2); rec["金額"] = rec["金額"].round(0)
        st.caption(f"{len(rec)}件 ／ 金額合計 {rec['金額'].sum():,.0f} 円")
        st.dataframe(fmt_df_numeric(rec.head(500), ["数量", "単価(円/単位)", "金額"]), use_container_width=True, hide_index=True)
        download_buttons({"使用購入発注（日別）": rec}, f"使用購入発注_日別_{today_jst()}", "cost_rec_dl")

# ── ピボット分析（年・月・週・日／全品目・金額・頻度） ──────────────
PIVOT_ROW_FIELDS = ["品目", "区分", "年", "月", "週", "日", "製品", "メーカー", "グレード", "ロット", "担当者", "種別"]
PIVOT_COL_FIELDS = ["なし", "種別", "年", "月", "週", "日", "区分", "品目", "製品", "メーカー", "グレード", "担当者"]
PIVOT_PRESETS = {
    "品目別：使用・購入・発注（金額）": ("品目", "なし", "種別", "金額", "すべて"),
    "月 × 品目（金額）": ("品目", "なし", "月", "金額", "すべて"),
    "年 × 区分（金額）": ("区分", "種別", "年", "金額", "すべて"),
    "製品別：原料の使用金額(円)": ("製品", "なし", "品目", "金額", "使用"),
    "メーカー × グレード別：購入量(kg)": ("メーカー", "グレード", "なし", "数量", "購入"),
    "品目 × 月（発注頻度・回数）": ("品目", "なし", "月", "件数", "発注"),
    "担当者 × 月（使用金額）": ("担当者", "なし", "月", "金額", "使用"),
}

def build_fact_df():
    if "fact_df" in _DC: return _DC["fact_df"]
    pb = _PriceBook(); rows = []
    def add(d, kind, cat, item, qty, unit, is_sup, prod="", maker="", grade="", lot="", op=""):
        price, _ = pb.get(item, d, is_sup, maker=(maker or None))
        rows.append({"日": d, "種別": kind, "区分": cat, "品目": item, "数量": float(qty), "単位": unit, "金額": (qty * price) if price is not None else None,
                     "製品": prod or "（なし）", "メーカー": maker or "（なし）", "グレード": grade or "（なし）", "ロット": lot or "（なし）", "担当者": op or "（なし）"})
    u = build_usage_df(brewing, use_cache=True)
    if not u.empty:
        for r in u.to_dict("records"):
            n = str(r.get("原料名", "")).strip()
            if not n or _is_water_name(n): continue
            kg = to_float(r.get("投入量(kg)")); d = norm_date_str(r.get("仕込日"))
            if kg > 0 and parse_any_date(d):
                lot = str(r.get("ロットNo", "")); lot = "" if lot in ("─", "") else lot
                add(d, "使用", "こんにゃく粉" if is_konjac_material(n) else "原料", n, kg, "kg", False, prod=str(r.get("品名", "")), maker=str(r.get("入荷メーカー", "")), grade=str(r.get("グレード", "")), lot=lot, op=str(r.get("担当者", "")))
    for a in arrivals:
        n, d = str(a.get("原料種別", "")).strip(), norm_date_str(a.get("入荷日"))
        kg = to_float(a.get("総量(kg)")) or (to_float(a.get("袋数")) * to_float(a.get("1袋重量(kg)")))
        if n and kg > 0 and parse_any_date(d):
            add(d, "購入", "こんにゃく粉" if is_konjac_material(n) else "原料", n, kg, "kg", False, maker=str(a.get("メーカー", "")), grade=str(a.get("グレード", "")), lot=str(a.get("ロットNo", "")), op=str(a.get("担当者", "")))
    sup = {s_.get("資材ID"): (s_.get("資材名"), (str(s_.get("カテゴリ", "")).strip() or "資材")) for s_ in supplies}
    sup_names = {v[0]: v[1] for v in sup.values() if v[0]}
    for l in supply_logs:
        kind = {"使用": "使用", "入荷": "購入"}.get(l.get("処理"))
        if not kind or "棚卸" in str(l.get("備考", "")): continue
        n, cat = sup.get(l.get("資材ID"), (None, None)); q, d = to_float(l.get("数量")), norm_date_str(l.get("登録日"))
        if n and q > 0 and parse_any_date(d): add(d, kind, cat, n, q, "個", True, op=str(l.get("作業者", "")))
    for o in parse_purchase_orders(order_points):
        if o.get("ステータス") == "取消": continue
        n = str(o.get("原料名", "")).strip(); d = norm_date_str(o.get("発注日")); qty = to_float(o.get("個数"))
        if not n or qty <= 0 or not parse_any_date(d): continue
        is_sup = (o.get("発注区分") == "衛生資材") or (n in sup_names)
        cat = sup_names.get(n, "資材") if is_sup else ("こんにゃく粉" if is_konjac_material(n) else "原料")
        u_ord = str(o.get("単位", "")).strip() or ("個" if is_sup else "袋")
        qty_norm = qty if is_sup else (qty if u_ord == "kg" else qty * _bag_weight(n))
        amt = to_float(o.get("金額")) or (to_float(o.get("単価")) * qty)
        if amt > 0:
            rows.append({"日": d, "種別": "発注", "区分": cat, "品目": n, "数量": float(qty_norm), "単位": "個" if is_sup else "kg", "金額": float(amt),
                         "製品": "（なし）", "メーカー": str(o.get("メーカー", "") or "（なし）"), "グレード": "（なし）", "ロット": "（なし）", "担当者": "（なし）"})
        else:
            add(d, "発注", cat, n, qty_norm, "個" if is_sup else "kg", is_sup, maker=str(o.get("メーカー", "")))
    df = pd.DataFrame(rows, columns=["日", "種別", "区分", "品目", "数量", "単位", "金額", "製品", "メーカー", "グレード", "ロット", "担当者"])
    df["日付_dt"] = pd.to_datetime(df["日"], errors="coerce")
    df = df[df["日付_dt"].notna()].copy()
    df["金額"] = pd.to_numeric(df["金額"], errors="coerce")
    df["年"] = df["日付_dt"].dt.strftime("%Y")
    df["月"] = df["日付_dt"].dt.strftime("%Y-%m")
    df["週"] = (df["日付_dt"] - pd.to_timedelta(df["日付_dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d") + "週"
    _DC["fact_df"] = df
    return df

def _pv_apply_preset():
    p = PIVOT_PRESETS.get(st.session_state.get("pv_preset"))
    if p:
        for k, v in zip(("pv_r1", "pv_r2", "pv_c", "pv_val", "pv_kind"), p): st.session_state[k] = v

def _pv_heat(df_vals, body_rows, body_cols):
    css = pd.DataFrame("", index=df_vals.index, columns=df_vals.columns)
    sub = df_vals.loc[body_rows, body_cols].astype(float)
    mx = float(sub.max().max()) if sub.size else 0.0
    if mx > 0:
        for r in body_rows:
            for c in body_cols:
                v = float(df_vals.at[r, c])
                if v > 0: css.at[r, c] = f"background-color: rgba(15,118,110,{0.08 + 0.45 * v / mx:.2f})"
    return css

def render_pivot_analysis():
    f = build_fact_df()
    if f.empty: st.info("使用・購入・発注の実績がまだありません。"); return
    if "pv_r1" not in st.session_state: st.session_state["pv_preset"] = list(PIVOT_PRESETS)[0]; _pv_apply_preset()
    a1, a2, a3 = st.columns([1.1, 2, 1.6])
    with a1: s_d, e_d = period_select("pv", default="直近12ヶ月")
    sel_cat = a2.multiselect("区分（空欄＝すべて）", sorted(f["区分"].unique()), key="pv_cats")
    a3.selectbox("ひな形（ワンタッチ設定）", ["（自分で選ぶ）"] + list(PIVOT_PRESETS), key="pv_preset", on_change=_pv_apply_preset)
    b1, b2, b3, b4, b5 = st.columns([1.2, 1.2, 1.2, 1.1, 1.4])
    r1 = b1.selectbox("行", PIVOT_ROW_FIELDS, key="pv_r1")
    r2 = b2.selectbox("行2（任意）", ["なし"] + [x for x in PIVOT_ROW_FIELDS if x != r1], key="pv_r2")
    cc = b3.selectbox("列", PIVOT_COL_FIELDS, key="pv_c")
    val = b4.radio("値", ["金額", "数量", "件数"], key="pv_val")
    kind = b5.radio("種別", ["使用", "購入", "発注", "すべて"], key="pv_kind")
    with st.expander("🔎 絞り込み（品目・製品・メーカー・ロットなど）"):
        g1, g2, g3 = st.columns(3)
        flt = {"品目": g1.multiselect("品目", sorted(f["品目"].unique()), key="pv_f_item"), "製品": g2.multiselect("製品", sorted(f["製品"].unique()), key="pv_f_prod"),
               "メーカー": g3.multiselect("メーカー", sorted(f["メーカー"].unique()), key="pv_f_maker"), "グレード": g1.multiselect("グレード", sorted(f["グレード"].unique()), key="pv_f_grade"),
               "ロット": g2.multiselect("ロット", sorted(f["ロット"].unique()), key="pv_f_lot"), "担当者": g3.multiselect("担当者", sorted(f["担当者"].unique()), key="pv_f_op")}
    d_from, d_to = (s_d or f["日付_dt"].min().date()), (e_d or f["日付_dt"].max().date())
    d = f[(f["日付_dt"].dt.date >= d_from) & (f["日付_dt"].dt.date <= d_to)]
    if sel_cat: d = d[d["区分"].isin(sel_cat)]
    for k, v in flt.items():
        if v: d = d[d[k].isin(v)]
    if kind != "すべて": d = d[d["種別"] == kind]
    if d.empty: st.info("条件に合うデータがありません。"); return
    row_fields = [r1] + ([r2] if r2 != "なし" else [])
    if cc in row_fields: st.warning("行と列には別の項目を選んでください。"); return
    if val == "数量" and d["単位"].nunique() > 1:
        d = d[d["単位"] == st.radio("数量の単位", sorted(d["単位"].unique()), horizontal=True, key="pv_unit")]
    vcol, agg = {"金額": ("金額", "sum"), "数量": ("数量", "sum"), "件数": ("日", "count")}[val]
    pv = d.groupby(row_fields)[vcol].agg(agg).to_frame(val) if cc == "なし" else d.pivot_table(index=row_fields, columns=cc, values=vcol, aggfunc=agg, fill_value=0)
    pv = pv.fillna(0)
    if cc != "なし" and cc in ("年", "月", "週", "日"): pv = pv.reindex(sorted(pv.columns), axis=1)
    if cc != "なし": pv["合計"] = pv.sum(axis=1)
    pv = pv.sort_index() if r1 in ("年", "月", "週", "日") else pv.sort_values(pv.columns[-1], ascending=False)
    body_cols = [c for c in pv.columns if c != "合計"] or list(pv.columns)
    tot_row = pv.sum(axis=0)
    unit = "円" if val == "金額" else ("件" if val == "件数" else d["単位"].iloc[0])
    disp = pv.copy()
    disp.loc[("合計",) + ("",) * (len(row_fields) - 1) if len(row_fields) > 1 else "合計", :] = tot_row.values
    fmt = (lambda x: f"{x:,.0f}") if val != "数量" else (lambda x: f"{x:,.2f}".rstrip("0").rstrip("."))
    k1, k2, k3 = st.columns(3)
    k1.metric(f"合計（{unit}）", fmt(float(pv.sum().sum() if cc == "なし" else pv["合計"].sum())))
    k2.metric("行の数", f"{len(pv)}")
    k3.metric("元データ", f"{len(d)}件 ／ {d_from}〜{d_to}")
    if val == "金額" and d["金額"].isna().any():
        st.caption("⚠️ 単価未設定の品目は金額0で集計：" + "、".join(sorted(d[d["金額"].isna()]["品目"].unique())[:8]))
    st.dataframe(disp.style.format(fmt).apply(lambda x: _pv_heat(disp, disp.index[:-1], body_cols), axis=None), use_container_width=True, height=min(620, 56 + 35 * (len(disp) + 1)))
    if st.checkbox("📈 グラフを表示", value=True, key="pv_chart"):
        ch = pv.head(20).drop(columns=["合計"], errors="ignore").reset_index()
        ch["行"] = ch[row_fields].astype(str).agg(" / ".join, axis=1)
        long = ch.drop(columns=row_fields).melt(id_vars="行", var_name=(cc if cc != "なし" else "項目"), value_name="値")
        fig = px.bar(long, x="行", y="値", color=(cc if cc != "なし" else None), barmode="stack", title=f"{' × '.join(row_fields)}（{val}／{unit}）")
        fig.update_xaxes(type="category", title=""); fig.update_layout(plot_bgcolor="#ffffff", height=360)
        if cc == "なし": fig.update_traces(marker_color="#0f766e")
        st.plotly_chart(fig, use_container_width=True)
    download_buttons({"ピボット": pv.reset_index(), "元データ": d.drop(columns=["日付_dt"])}, f"ピボット_{today_jst()}", "pv_dl")

# ── 粉の消費量分析（全6タブ＋金額・平均単価付き） ──────────────────────
CONS_DIMS = {"原料別": ["原料名"], "メーカー別": ["メーカー"], "グレード別": ["グレード"], "メーカー×グレード": ["メーカー", "グレード"],
             "原料×メーカー": ["原料名", "メーカー"], "原料×グレード": ["原料名", "グレード"], "原料×メーカー×グレード": ["原料名", "メーカー", "グレード"],
             "製品別": ["品名"], "ライン別": ["ライン"], "ロット別": ["原料名", "ロットNo"], "担当者別": ["担当者"]}
CONS_AXES = ["原料名", "メーカー", "グレード", "品名", "ライン", "担当者", "ロットNo"]

def build_consumption_df():
    u = build_usage_df(brewing, use_cache=True)
    if u.empty: return u
    u = u[~u["原料名"].astype(str).map(_is_water_name)].copy()
    if u.empty: return u
    pb = _PriceBook()
    cat = {r.get("品名"): (r.get("大カテゴリ") or "その他", r.get("中カテゴリ") or "その他") for r in recipes_raw}
    bag_w = {m: _bag_weight(m) for m in sorted_materials()}
    u["ライン"] = u["品名"].map(lambda p: cat.get(p, ("不明", ""))[0])
    unreg = u["入荷No"].astype(str).str.strip() == ""
    u["メーカー"] = [("（入荷未登録）" if r else (str(m).strip() or "（メーカー未設定）")) for r, m in zip(unreg, u["入荷メーカー"])]
    u["グレード"] = [("（入荷未登録）" if r else (str(g).strip() or "（グレード未設定）")) for r, g in zip(unreg, u["グレード"])]
    u["ロットNo"] = u["ロットNo"].map(lambda l: "（ロット未指定）" if str(l).strip() in ("", "─") else l)
    u["日付_dt"] = pd.to_datetime(u["仕込日"], errors="coerce")
    u = u[u["日付_dt"].notna()].copy()
    u["投入量(kg)"] = pd.to_numeric(u["投入量(kg)"], errors="coerce").fillna(0.0)
    u["袋換算"] = [kg / bag_w.get(n, 20) for kg, n in zip(u["投入量(kg)"], u["原料名"])]
    u["金額"] = [kg * p if (p := pb.get(n, norm_date_str(dt), False, maker=(None if mk.startswith("（") else mk))[0]) is not None else 0.0
               for n, dt, kg, mk in zip(u["原料名"], u["仕込日"], u["投入量(kg)"], u["メーカー"])]
    return u

def render_flour_analysis():
    u0 = build_consumption_df()
    if u0.empty: st.info("製造記録がまだありません。"); return
    c_p, c_f = st.columns([1, 2])
    with c_p: s_d, e_d = period_select("cons", default="直近90日")
    with c_f: focus = st.radio("📦 対象", ["🌾 こんにゃく粉のみ", "すべての原料（水を除く）"], horizontal=True, key="cons_focus")
    base = u0[u0["原料名"].map(is_konjac_material)] if "こんにゃく粉" in focus else u0
    base = base[in_period(base["仕込日"], s_d, e_d)]
    if base.empty: st.info("対象期間内の消費実績がありません。"); return
    with st.expander("🔎 絞り込み（原料・メーカー・グレード・製品・ライン）"):
        f1, f2, f3, f4, f5 = st.columns(5)
        sel = {"原料名": f1.multiselect("原料", sorted(base["原料名"].unique()), key="cons_f_mat"),
               "メーカー": f2.multiselect("メーカー", sorted(base["メーカー"].unique()), key="cons_f_mk"),
               "グレード": f3.multiselect("グレード", sorted(base["グレード"].unique()), key="cons_f_gr"),
               "品名": f4.multiselect("製品", sorted(base["品名"].astype(str).unique()), key="cons_f_prod"),
               "ライン": f5.multiselect("ライン", sorted(base["ライン"].astype(str).unique()), key="cons_f_line")}
    u = base
    for col, vals in sel.items():
        if vals: u = u[u[col].isin(vals)]
    if u.empty: st.info("絞り込み条件に合う消費実績がありません。"); return
    d_from = s_d or u["日付_dt"].min().date(); d_to = e_d or u["日付_dt"].max().date(); days = max(1, (d_to - d_from).days + 1)
    tot = u["投入量(kg)"].sum(); tot_yen = u["金額"].sum()
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("総消費量", f"{fmt_kg(round(tot, 1))} kg")
    k2.metric("💴 消費金額", f"{tot_yen:,.0f} 円")
    k3.metric("袋換算", f"{fmt_kg(round(u['袋換算'].sum(), 1))} 袋")
    k4.metric("仕込回数", f"{u['仕込No'].nunique()} 回")
    k5.metric("実質平均単価", f"{(tot_yen / tot) if tot else 0:,.1f} 円/kg")

    t_trend, t_dim, t_lot, t_diff, t_unit, t_det = st.tabs(["📅 推移", "🔀 切り口別", "🧾 ロット別", "⚖️ 現場との差異", "🍥 原単位・原価", "🕒 明細・出力"])
    with t_trend:
        c_a, c_b, c_c = st.columns(3)
        gran = c_a.radio("集計単位", ["日", "週", "月", "年"], horizontal=True, index=2 if days > 90 else (1 if days > 31 else 0), key="cons_gran")
        axis = c_b.selectbox("積み上げの切り口", ["（総量のみ）"] + CONS_AXES, key="cons_axis")
        yv = c_c.radio("項目", ["投入量(kg)", "金額"], horizontal=True, key="cons_yv")
        tmp = u.copy(); tmp["期間"] = _period_labels(tmp["日付_dt"], gran)
        grp = tmp.groupby(["期間"] + ([] if axis == "（総量のみ）" else [axis]))[yv].sum().reset_index().sort_values("期間")
        fig = px.bar(grp, x="期間", y=yv, color=None if axis == "（総量のみ）" else axis, barmode="stack", title=f"{gran}別 {yv}")
        fig.update_xaxes(type="category"); fig.update_layout(plot_bgcolor="#ffffff")
        if axis == "（総量のみ）": fig.update_traces(marker_color="#0f766e")
        st.plotly_chart(fig, use_container_width=True)
        show = grp if axis == "（総量のみ）" else grp.pivot_table(index="期間", columns=axis, values=yv, aggfunc="sum", fill_value=0).assign(合計=lambda x: x.sum(axis=1)).reset_index()
        st.dataframe(fmt_df_numeric(show, [c for c in show.columns if c != "期間"]), use_container_width=True, hide_index=True)
    with t_dim:
        dim_label = st.selectbox("切り口", list(CONS_DIMS.keys()), key="cons_dim"); cols = CONS_DIMS[dim_label]
        g = u.groupby(cols).agg(消費量kg=("投入量(kg)", "sum"), 金額円=("金額", "sum"), 袋換算=("袋換算", "sum"), 仕込回数=("仕込No", "nunique"), 直近使用日=("仕込日", "max")).reset_index()
        g["構成比%"] = (g["消費量kg"] / g["消費量kg"].sum() * 100).round(1)
        g["平均単価(円/kg)"] = [round(y / k, 1) if k > 0 else 0 for y, k in zip(g["金額円"], g["消費量kg"])]
        g["1日平均kg"] = (g["消費量kg"] / days).round(2)
        g = g.sort_values("消費量kg", ascending=False).reset_index(drop=True)
        g["区分"] = g[cols].astype(str).agg(" / ".join, axis=1)
        figd = px.bar(g.head(25).sort_values("消費量kg"), x="消費量kg", y="区分", orientation="h", text="消費量kg", title=f"{dim_label} 消費量 (kg)")
        figd.update_traces(texttemplate="%{text:,.1f} kg", textposition="outside", marker_color="#0f766e")
        figd.update_layout(plot_bgcolor="#ffffff", height=max(300, 32 * min(len(g), 25) + 80), yaxis_title="")
        st.plotly_chart(figd, use_container_width=True)
        shown = g[cols + ["消費量kg", "金額円", "平均単価(円/kg)", "袋換算", "構成比%", "仕込回数", "1日平均kg", "直近使用日"]].round(2)
        st.dataframe(fmt_df_numeric(shown, ["消費量kg", "金額円", "平均単価(円/kg)", "袋換算", "構成比%", "1日平均kg"]), use_container_width=True, hide_index=True)
        download_buttons({f"消費量_{dim_label}": shown}, f"粉消費量_{dim_label}_{today_jst()}", "cons_dim_dl")
    with t_lot:
        gl = u.groupby(["原料名", "ロットNo", "メーカー", "グレード"]).agg(期間内消費kg=("投入量(kg)", "sum"), 期間内金額円=("金額", "sum"), 期間内消費袋=("袋換算", "sum"), 仕込回数=("仕込No", "nunique"), 初回使用=("仕込日", "min"), 最終使用=("仕込日", "max")).reset_index()
        lots_info = _lot_groups()
        gl["入荷日"] = [lots_info.get((m, l), {}).get("入荷日", "（入荷未登録）") for m, l in zip(gl["原料名"], gl["ロットNo"])]
        gl["入荷(袋)"] = [round(lots_info.get((m, l), {}).get("入荷袋数", 0.0), 2) for m, l in zip(gl["原料名"], gl["ロットNo"])]
        gl["計算上の残(袋)"] = [round(lots_info.get((m, l), {}).get("理論残", 0.0), 2) for m, l in zip(gl["原料名"], gl["ロットNo"])]
        gl = gl.sort_values("期間内消費kg", ascending=False).round(2)
        st.dataframe(fmt_df_numeric(gl, ["入荷(袋)", "期間内消費kg", "期間内金額円", "期間内消費袋", "計算上の残(袋)"]), use_container_width=True, hide_index=True)
        download_buttons({"ロット別消費": gl}, f"ロット別消費_{today_jst()}", "cons_lot_dl")
    with t_diff:
        pb = _PriceBook(); rows_a = []
        for a in adjustments:
            v = inventory_data.get(str(a.get("入荷No", "")).strip())
            if not v or ("こんにゃく粉" in focus and not is_konjac_material(v["原料種別"])): continue
            bags = to_float(a.get("調整袋数")); kg = bags * v["1袋重量"]; p_kg, _ = pb.get(v["原料種別"], str(a.get("調整日", "")), False)
            reason = str(a.get("理由", ""))
            rows_a.append({"調整日": str(a.get("調整日", "")), "原料": v["原料種別"], "メーカー": v["メーカー"] or "（未設定）", "グレード": v["グレード"] or "（未設定）",
                           "ロットNo": v["ロットNo"], "調整(袋)": round(bags, 3), "調整(kg)": round(kg, 2), "調整金額(円)": round(kg * p_kg) if p_kg is not None else 0,
                           "区分": "突合" if "【突合】" in reason else ("棚卸" if "【棚卸】" in reason else "その他"), "理由": reason, "担当者": a.get("担当者", "")})
        dfa = pd.DataFrame(rows_a, columns=["調整日", "原料", "メーカー", "グレード", "ロットNo", "調整(袋)", "調整(kg)", "調整金額(円)", "区分", "理由", "担当者"])
        if not dfa.empty: dfa = dfa[in_period(dfa["調整日"], s_d, e_d)]
        if sel["原料名"] and not dfa.empty: dfa = dfa[dfa["原料"].isin(sel["原料名"])]
        if dfa.empty: st.info("対象期間内の棚卸・突合の調整はありません。")
        else:
            net = dfa["調整(kg)"].sum(); net_y = dfa["調整金額(円)"].sum()
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("調整の純増減(量)", f"{net:+.1f} kg")
            d2.metric("調整の純増減(金額)", f"{net_y:+,.0f} 円")
            d3.metric("現場が少なかった分", f"{dfa[dfa['調整(kg)'] < 0]['調整(kg)'].sum():+.1f} kg")
            d4.metric("消費量に対する純差異率", f"{(net / tot * 100) if tot else 0:+.2f} %")
            st.dataframe(fmt_df_numeric(dfa.sort_values("調整日", ascending=False), ["調整(袋)", "調整(kg)", "調整金額(円)"]), use_container_width=True, hide_index=True)
            download_buttons({"理論と現場の差異": dfa}, f"差異調整_{today_jst()}", "cons_diff_dl")
    with t_unit:
        bt = ensure_cols(pd.DataFrame(brewing), ["仕込日", "仕込No", "品名", "仕込量(kg)"])
        bt = bt[in_period(bt["仕込日"], s_d, e_d)].copy()
        if sel["品名"]: bt = bt[bt["品名"].isin(sel["品名"])]
        bt["仕込量"] = bt["仕込量(kg)"].apply(to_float)
        bt["粉kg"] = bt["仕込No"].map(u.groupby("仕込No")["投入量(kg)"].sum()).fillna(0.0)
        bt["粉円"] = bt["仕込No"].map(u.groupby("仕込No")["金額"].sum()).fillna(0.0)
        bt = bt[bt["仕込量"] > 0]
        if bt.empty: st.info("対象の製造記録がありません。")
        else:
            gp = bt.groupby("品名").agg(仕込回数=("仕込No", "count"), 仕込量kg=("仕込量", "sum"), 粉消費kg=("粉kg", "sum"), 粉金額円=("粉円", "sum")).reset_index()
            gp["粉kg/100kg"] = (gp["粉消費kg"] / gp["仕込量kg"] * 100).round(2)
            gp["粉円/100kg"] = (gp["粉金額円"] / gp["仕込量kg"] * 100).round(0)
            gp = gp.sort_values("粉消費kg", ascending=False)
            figu = px.bar(gp.sort_values("粉kg/100kg"), x="粉kg/100kg", y="品名", orientation="h", text="粉kg/100kg", title="製品別 原単位（粉kg／仕込100kg）")
            figu.update_traces(texttemplate="%{text:.2f}", textposition="outside", marker_color="#0f766e")
            figu.update_layout(plot_bgcolor="#ffffff", height=max(300, 34 * len(gp) + 80), yaxis_title="")
            st.plotly_chart(figu, use_container_width=True)
            st.dataframe(fmt_df_numeric(gp.round(2), ["仕込量kg", "粉消費kg", "粉金額円", "粉kg/100kg", "粉円/100kg"]), use_container_width=True, hide_index=True)
            p_pick = st.selectbox("🔎 製品を選んで仕込ごとのばらつきを見る", list(gp["品名"]), key="cons_unit_prod")
            one = bt[bt["品名"] == p_pick].sort_values("仕込日").copy()
            one["原単位"] = (one["粉kg"] / one["仕込量"] * 100).round(2)
            figl = px.line(one, x="仕込日", y="原単位", markers=True, hover_data=["仕込No", "仕込量", "粉kg"], title=f"{p_pick}：仕込ごとの原単位")
            figl.update_xaxes(type="category"); figl.update_layout(plot_bgcolor="#ffffff"); st.plotly_chart(figl, use_container_width=True)
    with t_det:
        det = u[["仕込日", "仕込No", "品名", "ライン", "担当者", "原料名", "メーカー", "グレード", "ロットNo", "投入量(kg)", "金額", "袋換算"]].copy().round(3).sort_values(["仕込日", "仕込No"], ascending=False)
        xl = {"消費明細": det,
              "原料別": u.groupby("原料名")[["投入量(kg)", "金額"]].sum().reset_index().sort_values("投入量(kg)", ascending=False),
              "メーカー別": u.groupby("メーカー")[["投入量(kg)", "金額"]].sum().reset_index().sort_values("投入量(kg)", ascending=False),
              "グレード別": u.groupby("グレード")[["投入量(kg)", "金額"]].sum().reset_index().sort_values("投入量(kg)", ascending=False)}
        download_buttons(xl, f"粉消費量_{d_from}_{d_to}", "cons_det_dl")
        st.dataframe(fmt_df_numeric(det.head(300), ["投入量(kg)", "金額", "袋換算"]), use_container_width=True, hide_index=True)# ════════════════════════════════════════════════════════════════
#  食品工場の記録帳票（Excel）：入荷（受入）検査記録／仕込（配合）記録
# ════════════════════════════════════════════════════════════════
def _xl_text_width(v):
    return sum(2 if ord(ch) > 255 else 1 for ch in str(v if v is not None else ""))

def _xl_common(ws, title, factory, p_text, ncols):
    thin = Side(style="thin", color="000000"); bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    ap = max(ncols - 2, 6)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(ap - 1, 3))
    ws.cell(1, 1, title).font = Font(size=16, bold=True)
    ws.cell(1, 1).alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(2, 1, f"事業所名：{factory or '　　　　　　　'}　　対象期間：{p_text}　　出力日時：{now_jst().strftime('%Y-%m-%d %H:%M')}").font = Font(size=10)
    for i, lab in enumerate(["作成", "確認", "承認"]):
        c = ap + i
        ws.cell(1, c, lab).font = Font(bold=True, size=10)
        ws.cell(1, c).alignment = Alignment(horizontal="center")
        ws.merge_cells(start_row=2, start_column=c, end_row=3, end_column=c)
        for r in (1, 2, 3): ws.cell(r, c).border = bd
    ws.row_dimensions[1].height = 26
    ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = ws.page_margins.right = 0.4; ws.page_margins.top = ws.page_margins.bottom = 0.6
    ws.oddFooter.center.text = "&P / &N ページ"; ws.oddFooter.right.text = "&D"
    return bd

def _xl_widths(ws, header_rows, last_row, ncols, minw=6, maxw=30):
    for c in range(1, ncols + 1):
        w = max((_xl_text_width(ws.cell(r, c).value) for r in range(min(header_rows), last_row + 1) if not isinstance(ws.cell(r, c).value, str) or len(str(ws.cell(r, c).value)) < 60), default=minw)
        ws.column_dimensions[get_column_letter(c)].width = max(minw, min(maxw, w + 2))

def _num_or_text(v):
    s_ = str(v if v is not None else "").strip()
    if s_ == "": return None
    try: return float(s_.replace(",", "")) if re.fullmatch(r"-?[\d,]*\.?\d+", s_) else s_
    except Exception: return s_

def build_arrival_record_xlsx(rows, p_text, factory=""):
    cols = ["入荷日", "入荷No", "原料種別", "グレード", "メーカー", "ロットNo", "袋数", "1袋重量(kg)", "総量(kg)", "賞味期限", "搬入温度", "外観", "臭い", "包装", "色調", "異物", "水分", "品名・規格確認", "検査判定", "異常内容", "担当者", "📎書類", "備考"]
    head = {"原料種別": "原料名", "📎書類": "添付書類", "検査判定": "判定"}
    wb = Workbook(); ws = wb.active; ws.title = "入荷（受入）検査記録"
    ncols = len(cols) + 1
    bd = _xl_common(ws, "入荷（受入）検査記録", factory, p_text, ncols)
    HR = 5; fill = PatternFill("solid", fgColor="D9D9D9")
    for i, c in enumerate(cols + ["確認印"], 1):
        cell = ws.cell(HR, i, head.get(c, c)); cell.font = Font(bold=True); cell.fill = fill; cell.border = bd
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r_i, r in enumerate(rows, HR + 1):
        for i, c in enumerate(cols, 1):
            v = r.get(c, "")
            if c == "検査判定": v = str(v).replace("⚠️ ", "").replace("✅ ", "")
            if c == "📎書類": v = "" if str(v) in ("─", "") else str(v).replace("📎 ", "")
            cell = ws.cell(r_i, i, _num_or_text(v) if c in ("袋数", "1袋重量(kg)", "総量(kg)") else (str(v) if v is not None else ""))
            cell.border = bd; cell.alignment = Alignment(horizontal="left" if c in ("備考", "異常内容") else "center", vertical="center", wrap_text=True)
            if c == "検査判定" and "異常" in str(v): cell.fill = PatternFill("solid", fgColor="F8CBAD"); cell.font = Font(bold=True, color="9C0006")
        ws.cell(r_i, ncols).border = bd
    last = HR + max(len(rows), 1)
    ws.freeze_panes = ws.cell(HR + 1, 3); ws.print_title_rows = f"{HR}:{HR}"
    _xl_widths(ws, [HR], last, ncols)
    ws.cell(last + 2, 1, f"件数：{len(rows)} 件").font = Font(size=10)
    bio = BytesIO(); wb.save(bio); return bio.getvalue()

def build_brewing_record_xlsx(records, p_text, factory="", corrections=None):
    recs = list(records); per, order = [], []
    for b in recs:
        merged = {}
        for r in brew_ingredient_ratio_rows(b):
            m = merged.setdefault(r["原料名"], {"kg": 0.0, "ratio": 0.0, "lot": [], "has_ratio": False})
            m["kg"] += r["kg"]
            if r["ratio"] is not None: m["ratio"] += r["ratio"]; m["has_ratio"] = True
            lot = "" if r["lot_raw"] in ("─", "") else r["lot_raw"]
            if lot and lot not in m["lot"]: m["lot"].append(lot)
        per.append(merged)
        for n in merged:
            if n not in order: order.append(n)
    freq = {n: sum(1 for m in per if n in m and m[n]["kg"] > 0) for n in order}
    order = sorted(order, key=lambda n: (_ing_prio(n)[0], -freq[n], n))
    fixed_l = ["仕込日", "仕込No", "品名", "仕込量(kg)", "石灰水(L)"]; fixed_r = ["担当者", "修正", "備考"]
    ncols = len(fixed_l) + 3 * len(order) + len(fixed_r) + 1
    wb = Workbook(); ws = wb.active; ws.title = "仕込（配合）記録"
    bd = _xl_common(ws, "仕込（配合）記録", factory, p_text, ncols)
    H1, H2 = 5, 6; fill = PatternFill("solid", fgColor="D9D9D9"); fill2 = PatternFill("solid", fgColor="EDEDED")
    def hcell(r, c, v, f=fill):
        cell = ws.cell(r, c, v); cell.font = Font(bold=True); cell.fill = f; cell.border = bd
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); return cell
    c = 1
    for lab in fixed_l:
        hcell(H1, c, lab); hcell(H2, c, None); ws.merge_cells(start_row=H1, start_column=c, end_row=H2, end_column=c); c += 1
    ing_start = c
    for n in order:
        hcell(H1, c, n); hcell(H1, c + 1, None); hcell(H1, c + 2, None); ws.merge_cells(start_row=H1, start_column=c, end_row=H1, end_column=c + 2)
        hcell(H2, c, "投入量(kg)", fill2); hcell(H2, c + 1, "配合比(%)", fill2); hcell(H2, c + 2, "ロットNo", fill2); c += 3
    for lab in fixed_r + ["確認印"]:
        hcell(H1, c, lab); hcell(H2, c, None); ws.merge_cells(start_row=H1, start_column=c, end_row=H2, end_column=c); c += 1
    for r_i, (b, m) in enumerate(zip(recs, per), H2 + 1):
        no = str(b.get("仕込No", ""))
        vals = [str(b.get("仕込日", "")), no, str(b.get("品名", "")), int(round(to_float(b.get("仕込量(kg)")))), int(round(to_float(b.get("石灰水(L)"))))]
        for i, v in enumerate(vals, 1):
            cell = ws.cell(r_i, i, v); cell.border = bd; cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c = ing_start
        for n in order:
            x = m.get(n)
            for j, v in enumerate([round(x["kg"], 3) if x and x["kg"] > 0 else None, round(x["ratio"], 2) if x and x["has_ratio"] and x["kg"] > 0 else None, " / ".join(x["lot"]) if x else ""]):
                cell = ws.cell(r_i, c + j, v); cell.border = bd; cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                if j == 0: cell.number_format = "0.##"
                if j == 1: cell.number_format = "0.00"
            c += 3
        n_cor = corr_count_by_no.get(no, 0)
        for j, v in enumerate([str(b.get("メーカー", "")), (f"修正{n_cor}回" if n_cor else ""), str(b.get("備考", "") or ""), ""]):
            cell = ws.cell(r_i, c + j, v); cell.border = bd; cell.alignment = Alignment(horizontal="left" if j == 2 else "center", vertical="center", wrap_text=True)
    last = H2 + max(len(recs), 1)
    ws.freeze_panes = ws.cell(H2 + 1, 4); ws.print_title_rows = f"{H1}:{H2}"
    _xl_widths(ws, [H1, H2], last, ncols)
    ws.cell(last + 2, 1, f"件数：{len(recs)} 件　※ 配合比(%)は仕込量に対する比率（石灰は石灰水量に対する比率）").font = Font(size=10)
    nos = {str(b.get("仕込No", "")) for b in recs}
    cl = [x for x in (corrections or []) if str(x.get("仕込No", "")) in nos]
    if cl:
        w2 = wb.create_sheet("修正履歴")
        bd2 = _xl_common(w2, "仕込（配合）記録 修正履歴", factory, p_text, 8)
        for i, h in enumerate(["修正日時", "仕込No", "種別", "変更内容", "理由", "修正者"], 1):
            cell = w2.cell(5, i, h); cell.font = Font(bold=True); cell.fill = fill; cell.border = bd2; cell.alignment = Alignment(horizontal="center", vertical="center")
        for r_i, x in enumerate(cl, 6):
            for i, v in enumerate([str(x.get("修正日時", "")).replace("T", " "), x.get("仕込No", ""), x.get("種別", ""), " ／ ".join(x.get("変更内容", []) or []), x.get("理由", ""), x.get("修正者", "")], 1):
                cell = w2.cell(r_i, i, v); cell.border = bd2; cell.alignment = Alignment(horizontal="left" if i in (4, 5) else "center", vertical="center", wrap_text=True)
        for col, w in zip("ABCDEF", [18, 10, 8, 60, 30, 12]): w2.column_dimensions[col].width = w
        w2.print_title_rows = "5:5"
    bio = BytesIO(); wb.save(bio); return bio.getvalue()

def period_text(s, e):
    return "全期間" if s is None else (f"{s}" if (e is None or s == e) else f"{s}〜{e}")

def render_record_export(kind, rows, p_text, key, label="📥 記録帳票（Excel）", pack_note=""):
    """高速化：ボタンを押したときだけ Excel を生成（閉じた popover での毎リラン生成を回避）"""
    if not rows:
        st.caption("出力する記録がありません。"); return
    with st.popover(label, use_container_width=True):
        if not HAS_OPENPYXL:
            st.warning("Excel出力には openpyxl が必要です。"); return
        fac = st.text_input("事業所名（帳票の見出しに入ります・任意）", key=f"rec_factory_{key}")
        st.caption(f"{len(rows)}件を、見出し・承認欄（作成／確認／承認）・罫線つきのA4横印刷用で出力します。" + pack_note)
        sig = hashlib.md5(f"{kind}_{len(rows)}_{p_text}_{fac}_{_LOAD_ID}".encode()).hexdigest()[:8]
        mk_key = f"_rec_xl_{key}_{sig}"
        if st.button("🖨️ Excel帳票を作成する", key=f"{key}_mk_{sig}", type="primary", use_container_width=True):
            st.session_state[mk_key] = (build_arrival_record_xlsx(rows, p_text, fac) if kind == "arr" else build_brewing_record_xlsx(rows, p_text, fac, brew_corrections))
        if mk_key in st.session_state:
            name = f"{'入荷検査記録' if kind == 'arr' else '仕込配合記録'}_{today_jst()}.xlsx"
            st.download_button("⬇️ Excelをダウンロード", st.session_state[mk_key], file_name=name, mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"{key}_xl_{sig}", type="primary", use_container_width=True)

# ── 粉の突合・リセット（理論在庫と現場の実在庫のズレを直す） ───────────────
RECON_REASONS = ["計量誤差・端数", "こぼれ・ロス", "入荷登録漏れ", "ロット誤入力・取り違え", "その他"]

def _lot_groups():
    g = {}
    for v in inventory_data.values():
        key = (v["原料種別"], v["ロットNo"])
        x = g.setdefault(key, {"原料": v["原料種別"], "ロットNo": v["ロットNo"], "メーカー": v["メーカー"], "グレード": v["グレード"], "入荷日": v["入荷日"],
                               "入荷袋数": 0.0, "使用袋数": 0.0, "調整袋数": 0.0, "理論残": 0.0, "現在庫": 0.0, "1袋重量": v["1袋重量"], "arrivals": []})
        x["入荷袋数"] += v["入荷袋数"]; x["使用袋数"] += v["使用袋数"]; x["調整袋数"] += v["調整袋数"]
        x["理論残"] += v["理論残(袋)"]; x["現在庫"] += v["現在庫(袋)"]
        x["arrivals"].append((_lot_date_sort_key(v["入荷日"]), v["入荷No"]))
    for x in g.values():
        x["arrivals"].sort()
        x["最新入荷No"] = x["arrivals"][-1][1]
    return g

def _save_recon(changes, cat, note, op):
    if not hasattr(sheets, "append_adjustment"):
        st.error("sheets.append_adjustment が見つかりません。"); st.stop()
    for i, c in enumerate(changes):
        sheets.append_adjustment({
            "調整ID": f"ADJ-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{i}", "入荷No": c["入荷No"], "調整日": str(today_jst()),
            "調整袋数": c["差分"], "理由": f"【突合】{cat} 計算{fmt_kg(round(c['計算'], 3))}→実{fmt_kg(round(c['実'], 3))}袋 {note}".strip(),
            "担当者": op, "登録日時": now_jst().isoformat()})

def render_flour_reconcile():
    st.markdown("**現場の実在庫に合わせて、計算上の在庫をリセットします。** 調整は差分として履歴に残り、元の入荷・製造記録は変わりません。")
    groups = _lot_groups()
    mats = sorted({k[0] for k in groups})
    c1, c2, c3 = st.columns([2, 2, 2])
    f_mat = c1.selectbox("🔎 原料", ["🌾 こんにゃく粉すべて", "すべての原料"] + mats, key="recon_mat")
    show_zero = c2.checkbox("在庫0のロットも表示", value=False, key="recon_zero")
    kw = c3.text_input("🔎 ロットNo検索", key="recon_kw")
    def _hit(x):
        if f_mat.startswith("🌾"): ok = is_konjac_material(x["原料"])
        elif f_mat == "すべての原料": ok = True
        else: ok = (x["原料"] == f_mat)
        if not ok: return False
        if kw.strip() and kw.strip().lower() not in x["ロットNo"].lower(): return False
        return show_zero or x["現在庫"] > 0 or abs(x["理論残"]) >= EPS_BAGS
    rows = sorted([x for x in groups.values() if _hit(x)], key=lambda x: (x["原料"], x["入荷日"], x["ロットNo"]))
    if not rows:
        st.info("条件に合うロットがありません。"); return
    def _state(x):
        if x["理論残"] < -EPS_BAGS: return "❓ 計算上マイナス（現場には有るはず）"
        if x["現在庫"] <= 0: return "⚪ 計算上0"
        return "✅ 在庫あり"
    default_actual = {i: round(max(snap_zero(x["理論残"], EPS_BAGS), 0.0), 3) for i, x in enumerate(rows)}
    df = pd.DataFrame([{"原料": x["原料"], "ロットNo": x["ロットNo"], "メーカー": x["メーカー"], "グレード": x["グレード"], "入荷日": x["入荷日"],
                        "入荷(袋)": round(x["入荷袋数"], 3), "使用(袋)": round(x["使用袋数"], 3), "調整累計(袋)": round(x["調整袋数"], 3),
                        "計算上の残(袋)": round(x["理論残"], 3), "状態": _state(x),
                        "現場の実在庫(袋)": default_actual[i], "🔄 計算値を0にリセット": False} for i, x in enumerate(rows)])
    cfg = {c: st.column_config.TextColumn(c, disabled=True) for c in ["原料", "ロットNo", "メーカー", "グレード", "入荷日", "状態"]}
    for c in ["入荷(袋)", "使用(袋)", "調整累計(袋)", "計算上の残(袋)"]:
        cfg[c] = st.column_config.NumberColumn(c, format="%.3f", disabled=True)
    cfg["現場の実在庫(袋)"] = st.column_config.NumberColumn("現場の実在庫(袋)【入力】", format="%.3f", min_value=0.0, step=0.1)
    cfg["🔄 計算値を0にリセット"] = st.column_config.CheckboxColumn("🔄 現場も0（リセット）")
    edited = st.data_editor(df, use_container_width=True, hide_index=True, num_rows="fixed", column_config=cfg, key=f"recon_ed_{f_mat}_{kw}_{show_zero}")
    dk = "recon_pending"
    cA, cB = st.columns([2, 1])
    if cA.button("🔍 変更内容を確認する", key="recon_check", use_container_width=True):
        changes = []
        for i, (_, r) in enumerate(edited.iterrows()):
            x = rows[i]
            actual = max(0.0, to_float(r["現場の実在庫(袋)"]))
            if actual < EPS_BAGS: actual = 0.0
            flag = bool(r["🔄 計算値を0にリセット"])
            if flag: actual = 0.0
            if flag or abs(actual - default_actual[i]) > 0.0005:
                diff = round(actual - x["理論残"], 4)
                if abs(diff) < 0.0005: continue
                changes.append({"原料": x["原料"], "ロットNo": x["ロットNo"], "入荷No": x["最新入荷No"], "計算": x["理論残"], "実": actual, "差分": diff, "1袋重量": x["1袋重量"]})
        st.session_state[dk] = changes; st.rerun()
    if cB.button("❌ 取消", key="recon_cancel", use_container_width=True):
        st.session_state.pop(dk, None); st.rerun()
    changes = st.session_state.get(dk)
    if changes is not None:
        if not changes:
            st.info("変更はありませんでした。")
        else:
            lines = [f"{'➕ 現場の方が多い' if c['差分'] > 0 else '➖ 現場の方が少ない'}　{c['原料']} ／ {c['ロットNo']}：計算 {fmt_kg(round(c['計算'], 2))}袋 → 実 {fmt_kg(round(c['実'], 2))}袋"
                     f"（{c['差分']:+.2f}袋 ≒ {c['差分'] * c['1袋重量']:+.1f}kg）" for c in changes]
            st.markdown('<div style="background:#fffbeb;border:2px solid #f59e0b;border-radius:10px;padding:14px;margin:10px 0;">' + "<br>".join(_html.escape(l) for l in lines) + "</div>", unsafe_allow_html=True)
            cat = st.selectbox("差異の原因", RECON_REASONS, key="recon_cat")
            note = st.text_input("補足メモ（任意）", key="recon_note")
            op = render_operator_selector("recon_op")
            if st.button("✅ 確定してリセット（履歴に記録）", type="primary", key="recon_confirm", use_container_width=True):
                _save_recon(changes, cat, note, op)
                st.session_state.pop(dk, None)
                done(f"{len(changes)}件のロットを現場の実在庫に合わせました。")
    neg = negative_stock_lots()
    if neg:
        with st.expander(f"❓ 計算上マイナスのロットを一括で0に戻す（{len(neg)}件）"):
            for v in neg:
                st.write(f"・{v['原料種別']} ／ {v['ロットNo']}：計算 {fmt_kg(round(v['理論残(袋)'], 2))}袋 → 0袋")
            nop = render_operator_selector("recon_neg_op")
            if st.button("🧹 マイナスをすべて0にリセット", key="recon_neg_btn", use_container_width=True):
                ch = [{"入荷No": v["入荷No"], "計算": v["理論残(袋)"], "実": 0.0, "差分": round(-v["理論残(袋)"], 4)} for v in neg]
                _save_recon(ch, "ロット誤入力・取り違え", "マイナス在庫の一括リセット", nop)
                done(f"{len(ch)}件のマイナス在庫を0にリセットしました。")

# ── マイナス在庫（使用量＞入荷量）の警告：リセット／表示しない ───────────────
def _neg_ignored_set():
    if "neg_ignored" in _DC: return _DC["neg_ignored"]
    best = None
    for l in recipe_logs:
        if str(l.get("処理", "")) == "設定" and str(l.get("品名", "")) == "マイナス警告非表示":
            k = (str(l.get("変更日時", "")), str(l.get("ログID", "")))
            if best is None or k > best[0]: best = (k, _log_text(l))
    res = set()
    if best:
        try: res = set(json.loads(best[1]))
        except Exception: res = set()
    _DC["neg_ignored"] = res
    return res

def save_neg_ignored(keys):
    _append_log_rows([{"ログID": f"SLOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "変更日時": now_jst().isoformat(timespec="seconds"), "品名": "マイナス警告非表示",
                       "処理": "設定", "変更内容": json.dumps(sorted(set(keys)), ensure_ascii=False), "作業者": ""}])

def render_negative_panel():
    neg = negative_stock_lots(); ig = _neg_ignored_set()
    if neg:
        alert_box("❓ 入荷量より使用量が多いロットがあります（入荷登録漏れ・ロット誤入力・テスト運用データの疑い）：<br>" +
                  "<br>".join(f"・{v['原料種別']} / {v['ロットNo']}（入荷{fmt_kg(v['入荷袋数'])}袋 ＜ 使用{fmt_kg(round(v['使用袋数'], 2))}袋）" for v in neg), "warn")
        op = render_operator_selector("neg_panel_op")
        c1, c2 = st.columns(2)
        if c1.button("🧹 すべて0にリセット（調整として記録）", key="neg_panel_reset", use_container_width=True):
            _save_recon([{"入荷No": v["入荷No"], "計算": v["理論残(袋)"], "実": 0.0, "差分": round(-v["理論残(袋)"], 4)} for v in neg],
                        "ロット誤入力・取り違え", "マイナス在庫の一括リセット", op)
            done(f"{len(neg)}件のマイナス在庫を0にリセットしました。")
        if c2.button("🙈 これらの警告を表示しない", key="neg_panel_hide", use_container_width=True):
            save_neg_ignored(ig | {f"{v['原料種別']}|{v['ロットNo']}" for v in neg})
            done(f"{len(neg)}件の警告を非表示にしました（在庫の計算は変わりません）。")
    if ig:
        with st.expander(f"🙈 警告を非表示にしているロット（{len(ig)}件）"):
            for k in sorted(ig): st.write("・" + k.replace("|", " ／ "))
            if st.button("👁️ 非表示をすべて解除", key="neg_panel_unhide"):
                save_neg_ignored(set()); done("非表示を解除しました。")

# ── バックアップ・復旧（全機能保持） ──────────────────────────────────────
def _full_backup_dict():
    return {"_作成日時": now_jst().isoformat(timespec="seconds"), "recipes": recipes_raw, "recipe_logs": recipe_logs, "brewing": brewing, "arrivals": arrivals,
            "adjustments": adjustments, "materials": materials, "makers": makers, "inspectors": inspectors, "supplies": supplies,
            "supply_logs": supply_logs, "order_points": order_points}

def _backup_excel_bytes():
    d = _full_backup_dict(); bio = BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as xw:
        for k, nm in [("recipes", "配合マスタ"), ("recipe_logs", "配合履歴"), ("brewing", "製造記録"), ("arrivals", "入荷"), ("adjustments", "棚卸調整"),
                      ("supplies", "資材マスタ"), ("supply_logs", "資材ログ")]:
            pd.DataFrame(d[k]).to_excel(xw, sheet_name=nm, index=False)
        pd.DataFrame({"原料名": list(materials)}).to_excel(xw, sheet_name="原料マスタ", index=False)
        pd.DataFrame({"担当者名": list(inspectors)}).to_excel(xw, sheet_name="担当者", index=False)
        pd.DataFrame([{"キー": k, "値": (str(v)[:30000] + "…(省略)") if len(str(v)) > 30000 else v} for k, v in order_points.items()]).to_excel(xw, sheet_name="発注点・設定", index=False)
    return bio.getvalue()

def _recipe_items(v):
    if isinstance(v, str) and v.strip().startswith("["):
        try: v = json.loads(v)
        except Exception: v = []
    if isinstance(v, list):
        out = []
        for it in v:
            if isinstance(it, dict) and str(it.get("原料名", "")).strip():
                try: out.append((str(it["原料名"]).strip(), float(it.get("比率", it.get("希釈倍率", 0)) or 0)))
                except Exception: pass
        return out
    out = []
    for p in str(v or "").split(","):
        if ":" in p:
            n, r = p.split(":", 1)
            try: out.append((n.strip(), float(r.replace("%", "").replace("倍", "").strip())))
            except Exception: pass
    return out

def _recipe_text(v, unit="%"):
    return ", ".join(f"{n}:{x}{unit}" for n, x in _recipe_items(v))

def recipes_to_sheet_format(recs):
    out = []
    for r in recs:
        d = dict(r)
        d["配合JSON"] = json.dumps([{"原料名": n, "比率": x} for n, x in _recipe_items(r.get("配合JSON"))], ensure_ascii=False)
        out.append(d)
    return out

def recipes_from_logs(logs):
    cur = {}
    for l in sorted(logs, key=lambda x: (str(x.get("変更日時", "")), str(x.get("ログID", "")))):
        c = _log_text(l).strip()
        try:
            if c.startswith("【新規追加】") and c.endswith(")"): name, js = c[len("【新規追加】"):-1].rsplit(" (", 1)
            elif c.startswith("【変更】") and c.endswith(")"): name, inner = c[len("【変更】"):-1].rsplit(" (", 1); js = inner.split(" → ")[-1]
            elif c.startswith("【削除】"): cur.pop(c[len("【削除】"):].strip(), None); continue
            else: continue
        except Exception: continue
        name, js = name.strip(), js.strip()
        old = cur.get(name, {})
        seasoning = ("倍" in js) and ("%" not in js)
        cur[name] = {"品名": name, "大カテゴリ": old.get("大カテゴリ") or ("調味料" if seasoning else "プラント"),
                     "中カテゴリ": old.get("中カテゴリ") or ("希釈" if seasoning else "黒"), "配合JSON": js}
    return [r for r in cur.values() if _recipe_items(r["配合JSON"])]

def recipes_from_brewing(records, recipes, n_recent=5):
    import statistics
    cat = {str(r.get("品名", "")).strip(): (r.get("大カテゴリ") or "プラント", r.get("中カテゴリ") or "黒") for r in recipes}
    by = {}
    for b in sorted(records, key=lambda x: (str(x.get("仕込日", "")), str(x.get("登録日時", ""))), reverse=True):
        nm = str(b.get("品名", "")).strip()
        if nm: by.setdefault(nm, []).append(b)
    def _prio(n):
        for i, kw in enumerate(["こんにゃく", "海藻", "デンプン", "でんぷん", "石灰", "カルシウム", "食塩"]):
            if kw in n: return (i, n)
        return (9 if _is_water_name(n) else 8, n)
    out = []
    for nm, recs in by.items():
        samples, used = {}, 0
        for b in recs[:n_recent]:
            size, lime_l = to_float(b.get("仕込量(kg)")), to_float(b.get("石灰水(L)"))
            if size <= 0: continue
            agg = {}
            for it in _items_of(b):
                n = str(it.get("原料名", "")).strip()
                if n: agg[n] = agg.get(n, 0.0) + to_float(it.get("kg"))
            if not agg: continue
            used += 1
            for n, kg in agg.items():
                ratio = (kg / lime_l * 10.0) if (_is_lime_name(n) and not _is_water_name(n) and lime_l > 0) else (kg / size * 100.0)
                samples.setdefault(n, []).append(ratio)
        items = [(n, round(statistics.median(v), 2)) for n, v in samples.items() if len(v) * 2 >= used and statistics.median(v) > 0]
        if not items: continue
        items.sort(key=lambda x: _prio(x[0]))
        c1, c2 = cat.get(nm, ("プラント", "黒"))
        out.append({"品名": nm, "大カテゴリ": c1, "中カテゴリ": c2, "配合JSON": ", ".join(f"{n}:{x}%" for n, x in items), "推定元": f"直近{used}回の製造記録"})
    return out

def render_backup_restore():
    st.markdown("### 📥 1. バックアップ（定期的に保存しておくと安心です）")
    hint("配合マスタ・製造記録・入荷・在庫調整・各種マスタ・単価設定をまとめて保存します。JSONは「復旧」に使えます。")
    b1, b2 = st.columns(2)
    stamp = now_jst().strftime("%Y%m%d_%H%M")
    b1.download_button("💾 全データ（JSON・復旧用）", json.dumps(_full_backup_dict(), ensure_ascii=False, default=str).encode("utf-8"),
                       file_name=f"ERPバックアップ_{stamp}.json", mime="application/json", use_container_width=True)
    if HAS_OPENPYXL:
        if b2.button("📊 Excelバックアップを作成", use_container_width=True, key="bk_mk_xl"):
            st.session_state["_bk_xl_bytes"] = _backup_excel_bytes()
        if "_bk_xl_bytes" in st.session_state:
            b2.download_button("⬇️ Excelをダウンロード", st.session_state["_bk_xl_bytes"], file_name=f"ERPバックアップ_{stamp}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    else:
        b2.caption("Excel出力には openpyxl が必要です。")

    st.markdown("---")
    st.markdown("### 🔁 2. 配合マスタの復旧")
    n_empty = len([r for r in recipes_raw if not _recipe_items(r.get("配合JSON"))])
    if not recipes_raw: st.error("配合マスタが空です。下のいずれかから復旧できます。")
    elif n_empty: st.warning(f"配合マスタ {len(recipes_raw)}件のうち、**原料・配合比が空の配合が {n_empty}件**あります。")
    else: st.success(f"配合マスタ {len(recipes_raw)}件（すべて配合あり）")
    src = st.radio("復旧元", ["🧾 製造記録から推定（おすすめ）", "📤 バックアップファイル（JSON / Excel）", "🕒 配合履歴から再構成"], key="rst_src")
    cand = []
    if src.startswith("🧾"):
        cand = recipes_from_brewing(brewing, recipes_raw)
        if not cand: st.warning("推定できる製造記録がありません。")
    elif src.startswith("📤"):
        up = st.file_uploader("バックアップファイル", type=["json", "xlsx"], key="rst_file")
        if up is not None:
            try:
                cand = [dict(r) for r in (json.loads(up.getvalue().decode("utf-8")).get("recipes") or [])] if up.name.lower().endswith(".json") else pd.read_excel(up, sheet_name="配合マスタ").fillna("").to_dict("records")
                for r in cand: r["配合JSON"] = ", ".join(f"{n}:{x}%" for n, x in _recipe_items(r.get("配合JSON")))
                st.caption(f"{len(cand)}件の配合を読み込みました。")
            except Exception as e:
                st.error(f"ファイルを読み込めませんでした: {e}")
    else:
        logs = [l for l in recipe_logs if _log_text(l).startswith(("【新規追加】", "【変更】", "【削除】"))]
        if not logs: st.warning("復元に使える配合履歴がありません。")
        else:
            cand = recipes_from_logs(logs)
            st.caption(f"配合履歴 {len(logs)}件から {len(cand)}件を再構成しました。")
    if cand:
        df = pd.DataFrame(cand)
        for c in ["品名", "大カテゴリ", "中カテゴリ", "配合JSON"]:
            if c not in df.columns: df[c] = ""
        show_cols = ["品名", "大カテゴリ", "中カテゴリ", "配合JSON"] + (["推定元"] if "推定元" in df.columns else [])
        df = df[show_cols]
        edited = st.data_editor(df, num_rows="dynamic", use_container_width=True, hide_index=True, key=f"rst_ed_{hashlib.md5(df.to_json().encode()).hexdigest()[:8]}",
                                column_config={"大カテゴリ": st.column_config.SelectboxColumn("大カテゴリ", options=["プラント", "OKM", "手詰め", "調味料"]),
                                               "中カテゴリ": st.column_config.SelectboxColumn("中カテゴリ", options=["白", "黒", "耐冷", "ショクカイ", "めん", "その他", "希釈"]),
                                               "配合JSON": st.column_config.TextColumn("配合（原料:比率%, …）", width="large"),
                                               **({"推定元": st.column_config.TextColumn("推定元", disabled=True)} if "推定元" in df.columns else {})})
        mode = st.radio("復旧のしかた", ["🩹 空の配合・足りない配合だけ補う（今の配合は残す）", "♻️ すべてこの内容に置き換える"], key="rst_mode")
        ok = st.checkbox("内容を確認しました", key="rst_ok")
        if st.button("✅ 配合マスタを復旧する", type="primary", disabled=not ok, key="rst_go", use_container_width=True):
            rows = [{"品名": str(r["品名"]).strip(), "大カテゴリ": r["大カテゴリ"] or "プラント", "中カテゴリ": r["中カテゴリ"] or "黒", "配合JSON": r["配合JSON"]}
                    for _, r in edited.iterrows() if str(r["品名"]).strip() and str(r["品名"]).strip().lower() != "nan" and _recipe_items(r["配合JSON"])]
            if not rows: st.error("復旧する配合がありません。"); st.stop()
            if mode.startswith("🩹"):
                new_by = {r["品名"]: r for r in rows}; final, seen = [], set()
                for r in recipes_raw:
                    nm = str(r.get("品名", "")).strip(); seen.add(nm)
                    if nm in new_by and not _recipe_items(r.get("配合JSON")): final.append({**r, "配合JSON": new_by[nm]["配合JSON"]})
                    else: final.append(r)
                final += [r for r in rows if r["品名"] not in seen]
            else:
                final = rows
            sheets.save_recipes(final)
            _append_log_rows([{"ログID": f"RLOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "変更日時": now_jst().isoformat(timespec="seconds"), "品名": "（配合マスタ全体）",
                               "処理": "復元", "変更内容": f"【復元】{src} から {len(rows)}件の配合を復旧（{mode[:2]}）", "作業者": ""}])
            done(f"配合マスタを復旧しました（{len(final)}件）。")

    st.markdown("---")
    with st.expander("🗂️ 3. スプレッドシートそのものを元に戻す（Googleの版の履歴）← 最も正確", expanded=True):
        st.markdown("1. 対象のスプレッドシートを開く\n2. メニュー **ファイル → 版の履歴 → 版の履歴を表示**\n3. 消える前の日時を選んで確認\n4. **「この版を復元」** または該当シートをコピーして貼り付け")
    with st.expander("⚙️ 詳細設定"):
        st.checkbox("大量削除・全件削除の保存を許可する", key="_allow_shrink_write")

# ════════════════════════════════════════════════════════════════
#  サイドバー
# ════════════════════════════════════════════════════════════════
PAGES = ["🏭 製造仕込み", "📊 ダッシュボード", "📝 発注管理", "📥 入荷登録", "📦 在庫・棚卸",
         "🧹 資材管理", "🔍 トレース", "📋 履歴・帳票", "📈 分析", "⚙️ マスタ設定", "🛟 バックアップ・復旧"]

def _goto(p):
    st.session_state["page"] = p

with st.sidebar:
    st.markdown('<div style="font-size:1.3rem; font-weight:900; margin-bottom:0.6rem; color:#0f172a;">🏭 製造ERP</div>', unsafe_allow_html=True)
    page = st.radio("メニュー", PAGES, key="page", label_visibility="collapsed")
    st.checkbox("💡 説明を表示", key="_show_hints")
    _n_low, _n_over, _n_neg = len(low_stock_materials()), len(overdue_orders_list()), len(negative_stock_lots())
    if _n_low or _n_over or _n_neg:
        _lines = []
        if _n_low: _lines.append(f"⚠️ 在庫不足の原料 {_n_low}件")
        if _n_over: _lines.append(f"⏰ 納品遅れの発注 {_n_over}件")
        if _n_neg: _lines.append(f"❓ 在庫マイナスのロット {_n_neg}件")
        alert_box("<br>".join(_lines), "warn")
    if st.button("🔄 最新データに更新", use_container_width=True): refresh()
    st.caption(f"データ取得 {dataset.get('_loaded_at', '')}（日本時間）／ {CACHE_TTL_SEC // 60}分ごとに自動更新")

_fl = st.session_state.pop("_flash", None)
if _fl:
    _msg, _kind = _fl
    st.toast(_msg, icon="✅" if _kind == "success" else "⚠️")
    (st.success if _kind == "success" else st.warning)(_msg)

def next_brewing_no_fresh():
    if hasattr(sheets, "next_brewing_no"):
        try: base = sheets.load_brewing()
        except Exception: base = brewing
        return sheets.next_brewing_no(base)
    return f"BRW-{now_jst().strftime('%Y%m%d%H%M%S')}"

def next_arrival_no_fresh():
    if hasattr(sheets, "next_arrival_no"):
        try: base = sheets.load_arrivals()
        except Exception: base = arrivals
        return sheets.next_arrival_no(base)
    return f"ARR-{now_jst().strftime('%Y%m%d%H%M%S')}"

# ════════════════════════════════════════════════════════════════
#  🏭 製造仕込み（※保存前「ロット在庫の確認」表のみ削除済み）
# ════════════════════════════════════════════════════════════════
def _stock_caption(mat, lot, kg):
    if lot in ("─", "", None):
        st.markdown("<div style='color:#b45309; font-weight:700; font-size:0.9rem;'>⚠️ ロット未指定</div>", unsafe_allow_html=True); return
    if (mat, lot) not in _LOT_DATE:
        st.markdown("<div style='color:#b45309; font-weight:700; font-size:0.9rem;'>⚠️ 入荷登録のないロット</div>", unsafe_allow_html=True); return
    _, skg = lot_stock(mat, lot); after = skg - kg
    if after < -0.01:
        st.markdown(f"<div style='color:#b91c1c; font-weight:800; font-size:0.9rem;'>❌ 在庫不足：残 {fmt_kg(round(skg, 2))}kg ＜ 投入 {fmt_kg(kg)}kg</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div style='color:#15803d; font-weight:700; font-size:0.9rem;'>✅ 残 {fmt_kg(round(skg, 2))}kg → 投入後 {fmt_kg(round(max(after, 0), 2))}kg</div>", unsafe_allow_html=True)

def _ing_row(title, calc_kg, adj_key, mat, lot_key):
    m_ = re.search(r"配合比\s*([\d.]+)%", title)
    c_info, c_amt, c_lot = st.columns([0.9, 1.4, 2.2])
    with c_info:
        st.markdown(f'<div class="ing-ratio"><div class="ing-ratio-v">{(m_.group(1) + "%") if m_ else "─"}</div><div class="ing-ratio-l">{"配合比" if m_ else title.replace("投入量", "").strip() or "ブレンド"}</div>'
                    f'<div class="ing-calc">計算 {fmt_kg(round(calc_kg, 2))}kg</div></div>', unsafe_allow_html=True)
    with c_amt: act = render_amount_adjuster("投入量 (kg)", calc_kg, adj_key)
    with c_lot: lot = render_lot_selector(mat, lot_key)
    _stock_caption(mat, lot, act)
    return act, lot

if page == "🏭 製造仕込み":
    page_header("🏭 製造仕込み記録", "ライン → 種別 → 製品を選ぶと、投入量が自動計算されます。")
    p_recipes = {r.get("品名", "未定義"): {"大カテゴリ": r.get("大カテゴリ", "その他"), "中カテゴリ": r.get("中カテゴリ", "その他"), "成分": safe_parse_recipe(r.get("配合JSON"))} for r in recipes_raw if r.get("大カテゴリ") != "調味料"}
    seasoning_recipes_all = [r for r in recipes_raw if r.get("大カテゴリ") == "調味料"]

    BASE_BIG_CAT_ORDER = ["プラント", "OKM", "手詰め"]
    dynamic_cats = {v["大カテゴリ"] for v in p_recipes.values() if v.get("大カテゴリ")}
    big_cats = list(BASE_BIG_CAT_ORDER) + sorted(dynamic_cats - set(BASE_BIG_CAT_ORDER))

    SUB_CAT_ORDER = ["黒", "白", "耐冷", "ショクカイ", "めん", "その他"]
    with st.container(border=True):
        c_ln, c_sb = st.columns([1.2, 2])
        with c_ln:
            step_label("ライン")
            big_cat = st.radio("ライン", big_cats, horizontal=True, label_visibility="collapsed") if big_cats else None
        sub_cats_set = {v["中カテゴリ"] for v in p_recipes.values() if v.get("大カテゴリ") == big_cat and v.get("中カテゴリ")} if big_cat else set()
        sub_cats = sorted(sub_cats_set, key=lambda c: (SUB_CAT_ORDER.index(c) if c in SUB_CAT_ORDER else len(SUB_CAT_ORDER), c))
        with c_sb:
            if big_cat and len(sub_cats) > 1:
                step_label("種別")
                sub_str = st.radio("種別", sub_cats, horizontal=True, label_visibility="collapsed")
            else:
                sub_str = sub_cats[0] if sub_cats else None

        filtered_opts = [k for k, v in p_recipes.items() if v.get("大カテゴリ") == big_cat and v.get("中カテゴリ") == sub_str] if big_cat and sub_str else []
        selected_p = None; active_recipe = []
        if filtered_opts:
            step_label("製品")
            selected_p = st.radio("製品", filtered_opts, horizontal=True, label_visibility="collapsed")
            active_recipe = p_recipes.get(selected_p, {}).get("成分", [])
    if filtered_opts:
        opt_labels = [f"{product_icon(k)} {k}" for k in filtered_opts]
        sel_label = st.radio("製品", opt_labels, horizontal=True, label_visibility="collapsed")
        selected_p = filtered_opts[opt_labels.index(sel_label)]
        active_recipe = p_recipes.get(selected_p, {}).get("成分", [])

    if not active_recipe: st.info("👆 製品を選択してください。（レシピ未登録の場合は「マスタ設定 → レシピ」で登録）")
    else:
        st.markdown(f'<div class="prod-banner">⚖️ {selected_p}</div>', unsafe_allow_html=True)
        c_d, c_s, c_l, c_o, c_r = st.columns([1.15, 1.15, 1.15, 1.2, 1.7])
        with c_d: brew_date = st.date_input("📅 仕込日", value=today_jst())
        with c_s: target_size = st.number_input("🏭 仕込量 (kg)", min_value=0.0, value=100.0, step=10.0, key="t_size", format="%.0f")
        with c_l: lime_water_size = st.number_input("💧 石灰水 (kg)", min_value=0.0, value=0.0, step=1.0, key="l_size", format="%.1f")
        with c_o: operator = render_operator_selector("op_key")
        with c_r: brew_remarks = st.text_input("📝 備考（任意）", placeholder="特記事項", key="brew_remarks")

        if target_size > 0:
            sec_title("⚖️ 配合表（配合比・投入量・ロット）")
            _ov = st.container()
            submitted_ingredients, blend_errors = [], []
            lime_cfg = parse_lime_config(order_points, product_name=selected_p)
            lime_boost_active = is_lime_boost_active(lime_cfg, brew_date)

            for i, item in enumerate(active_recipe[:15]):
                r_name = str(item.get("原料名", "")).strip()
                base_ratio = to_float(item.get("比率", 0.0))
                is_water, is_lime, is_konjac = _is_water_name(r_name), _is_lime_name(r_name), is_konjac_material(r_name)
                icon = "🧂" if is_lime else ("📦" if is_konjac else "🔹")
                lime_msg = ""
                if is_water:
                    calc_kg = max(0.0, target_size * (base_ratio / 100.0) - lime_water_size)
                elif is_lime:
                    eff_ratio = base_ratio
                    if lime_boost_active:
                        add_r = float(lime_cfg.get("add_ratio", 0.01))
                        eff_ratio += add_r
                        lime_msg = f"🌡️ 期間増量中 ({lime_cfg.get('start_month', 6)}月〜{lime_cfg.get('end_month', 9)}月: +{add_r}% / 理由: {lime_cfg.get('reason', '')})"
                    calc_kg = lime_water_size * (eff_ratio / 10.0)
                else:
                    calc_kg = target_size * (base_ratio / 100.0)

                if is_water:
                    submitted_ingredients.append({"原料名": r_name, "kg": round(calc_kg, 2), "lot": "─", "水": True})
                    continue

                with st.container(border=True):
                    st.markdown(f"<div class='ing-card'></div><div style='font-size:1.3rem; font-weight:900;'>{icon} {r_name}</div>", unsafe_allow_html=True)
                    if is_lime and lime_msg: st.markdown(f"<div style='font-size:0.9rem; color:#b45309; font-weight:800; margin-top:4px;'>{lime_msg}</div>", unsafe_allow_html=True)
                    if is_konjac:
                        blend_mode = st.radio("ブレンドモード", ["単一 (1種)", "2種ブレンド", "3種ブレンド"], key=f"kb_{selected_p}_{i}", horizontal=True, label_visibility="collapsed")
                        konjac_mats = [m for m in sorted_materials() if is_konjac_material(m)] or [r_name]
                        if blend_mode in ["2種ブレンド", "3種ブレンド"]:
                            is_3 = (blend_mode == "3種ブレンド")
                            k_a, k_b, k_c = f"kr_a_{selected_p}_{i}", f"kr_b_{selected_p}_{i}", f"kr_c_{selected_p}_{i}"
                            if k_a not in st.session_state: st.session_state[k_a] = 50.0 if not is_3 else 34.0
                            if k_b not in st.session_state: st.session_state[k_b] = 50.0 if not is_3 else 33.0
                            if k_c not in st.session_state: st.session_state[k_c] = 33.0
                            st.markdown("<div style='font-size:0.9rem; font-weight:800; color:#475569; margin:8px 0;'>🎯 ワンタッチ比率入力パネル</div>", unsafe_allow_html=True)
                            target_key = f"blend_tgt_{selected_p}_{i}"
                            if target_key not in st.session_state: st.session_state[target_key] = "🅰️"
                            st.radio("入力対象を選択", ["🅰️", "🅱️", "🅲"] if is_3 else ["🅰️", "🅱️"], horizontal=True, key=target_key, label_visibility="collapsed")
                            st.markdown("<div class='ratio-btn-container' style='margin-top:8px;'>", unsafe_allow_html=True)
                            btn_cols = st.columns(9)
                            def update_ratio(v, tgt, ka, kb, kc, is_three):
                                if tgt == "🅰️": st.session_state[ka] = float(v); st.session_state[kb] = 100.0 - float(v) if not is_three else st.session_state[kb]
                                elif tgt == "🅱️": st.session_state[kb] = float(v); st.session_state[ka] = 100.0 - float(v) if not is_three else st.session_state[ka]
                                elif tgt == "🅲" and is_three: st.session_state[kc] = float(v)
                            for pidx, pv in enumerate(range(10, 100, 10)):
                                curr_tgt = st.session_state[target_key]
                                curr_val = st.session_state.get(k_a) if curr_tgt == "🅰️" else (st.session_state.get(k_b) if curr_tgt == "🅱️" else st.session_state.get(k_c))
                                btn_cols[pidx].button(f"{pv}%", key=f"rbtn_{selected_p}_{i}_{pv}", on_click=update_ratio, args=(pv, curr_tgt, k_a, k_b, k_c, is_3), type="primary" if (curr_val == float(pv)) else "secondary", use_container_width=True)
                            st.markdown("</div>", unsafe_allow_html=True)
                            cols_ratio = st.columns(3 if is_3 else 2)
                            ratio_a = cols_ratio[0].number_input("🅰️ 比率(%)", min_value=0.0, max_value=100.0, step=1.0, key=k_a)
                            ratio_b = cols_ratio[1].number_input("🅱️ 比率(%)", min_value=0.0, max_value=100.0, step=1.0, key=k_b)
                            ratio_c = cols_ratio[2].number_input("🅲 比率(%)", min_value=0.0, max_value=100.0, step=1.0, key=k_c) if is_3 else 0.0
                            ratio_sum = ratio_a + ratio_b + ratio_c
                            if abs(ratio_sum - 100.0) > 0.01:
                                alert_box(f"❌ ブレンド比率の合計が {fmt_kg(ratio_sum)}% です（100%にしてください）", "danger")
                                blend_errors.append(f"{r_name}：ブレンド比率の合計が{fmt_kg(ratio_sum)}%")
                            else:
                                st.caption(f"✅ 比率合計 100%（{fmt_kg(ratio_a)} / {fmt_kg(ratio_b)}{' / ' + fmt_kg(ratio_c) if is_3 else ''}）")
                            mat_a = st.radio("🅰️ 原料種別", konjac_mats, key=f"kma_{selected_p}_{i}", horizontal=True, label_visibility="collapsed")
                            act_a, lot_a = _ing_row("🅰️ 投入量", calc_kg * ratio_a / 100.0, f"adj_a_{selected_p}_{i}", mat_a, f"lot_a_{selected_p}_{i}_{mat_a}")
                            st.markdown("<hr style='margin:6px 0; border-top:1px dashed #cbd5e1;'>", unsafe_allow_html=True)
                            mat_b = st.radio("🅱️ 原料種別", konjac_mats, index=1 if len(konjac_mats) > 1 else 0, key=f"kmb_{selected_p}_{i}", horizontal=True, label_visibility="collapsed")
                            act_b, lot_b = _ing_row("🅱️ 投入量", calc_kg * ratio_b / 100.0, f"adj_b_{selected_p}_{i}", mat_b, f"lot_b_{selected_p}_{i}_{mat_b}")
                            submitted_ingredients.extend([{"原料名": mat_a, "kg": act_a, "lot": f"{lot_a}({fmt_kg(ratio_a)}%)" if lot_a != "─" else "─"},
                                                          {"原料名": mat_b, "kg": act_b, "lot": f"{lot_b}({fmt_kg(ratio_b)}%)" if lot_b != "─" else "─"}])
                            if is_3:
                                st.markdown("<hr style='margin:6px 0; border-top:1px dashed #cbd5e1;'>", unsafe_allow_html=True)
                                mat_c = st.radio("🅲 原料種別", konjac_mats, index=2 if len(konjac_mats) > 2 else 0, key=f"kmc_{selected_p}_{i}", horizontal=True, label_visibility="collapsed")
                                act_c, lot_c = _ing_row("🅲 投入量", calc_kg * ratio_c / 100.0, f"adj_c_{selected_p}_{i}", mat_c, f"lot_c_{selected_p}_{i}_{mat_c}")
                                submitted_ingredients.append({"原料名": mat_c, "kg": act_c, "lot": f"{lot_c}({fmt_kg(ratio_c)}%)" if lot_c != "─" else "─"})
                        else:
                            act_kg, final_lot = _ing_row(f"投入量（配合比 {fmt_kg(base_ratio)}%）", calc_kg, f"adj_{selected_p}_{i}", r_name, f"lot_{selected_p}_{i}")
                            submitted_ingredients.append({"原料名": r_name, "kg": act_kg, "lot": final_lot})
                    else:
                        act_kg, final_lot = _ing_row(f"投入量（配合比 {fmt_kg(base_ratio)}%）", calc_kg, f"adj_{selected_p}_{i}", r_name, f"lot_{selected_p}_{i}")
                        submitted_ingredients.append({"原料名": r_name, "kg": act_kg, "lot": final_lot})

            if seasoning_recipes_all:
                st.markdown('<div class="section-title" style="margin-top:32px;">🌶️ 調味料の希釈計算・投入記録</div>', unsafe_allow_html=True)
                for sr_idx, sr in enumerate(seasoning_recipes_all):
                    sr_items = safe_parse_seasoning_recipe(sr.get("配合JSON"))
                    if not sr_items: continue
                    with st.container(border=True):
                        if st.checkbox(f"🌶️ {sr.get('品名')} を使用する", key=f"use_season_{selected_p}_{sr_idx}"):
                            target_vol_key = f"season_vol_{selected_p}_{sr_idx}"
                            target_vol = st.number_input("希釈対象量（できあがり量・kg）", min_value=0.0, value=st.session_state.get(target_vol_key, 0.0), step=0.1, key=target_vol_key)
                            for si, sitem in enumerate(sr_items):
                                s_mat, s_dil = sitem["原料名"], to_float(sitem["希釈倍率"])
                                need_kg = target_vol / s_dil if s_dil > 0 else 0.0
                                s_act_kg, s_lot = _ing_row(f"投入量（{s_mat}）", need_kg, f"adj_season_{selected_p}_{sr_idx}_{si}", s_mat, f"lot_season_{selected_p}_{sr_idx}_{si}")
                                submitted_ingredients.append({"原料名": s_mat, "kg": s_act_kg, "lot": s_lot})

            with _ov:
                _syn = {"仕込量(kg)": target_size, "石灰水(L)": lime_water_size,
                        "その他添加物": ", ".join(f"{i_['原料名']}:{round(i_['kg'], 3)}kg({i_['lot']})" for i_ in submitted_ingredients)}
                st.markdown(f'<div class="rsheet-big">{recipe_sheet_html(_syn)}</div>', unsafe_allow_html=True)

            # 保存前チェック（ロット在庫確認表は削除済み／ロット横の残量表示で確認）
            errors, warns = list(blend_errors), []
            if operator == "未登録": errors.append("担当者が未登録です（マスタ設定 → 担当者）")
            agg_use = {}
            for ing in submitted_ingredients:
                if ing.get("水") or ing["kg"] <= 0: continue
                lots = split_lots(ing["lot"])
                if not lots:
                    warns.append(f"ロット未指定：{ing['原料名']}（トレースできなくなります）"); continue
                for l in lots:
                    agg_use[(ing["原料名"], l)] = agg_use.get((ing["原料名"], l), 0.0) + ing["kg"] / len(lots)
            for (mname, l), kg_need in agg_use.items():
                _, skg = lot_stock(mname, l)
                if (mname, l) not in _LOT_DATE: warns.append(f"入荷登録のないロット：{mname} / {l}（在庫は引かれません）")
                elif kg_need > skg + 0.01: warns.append(f"在庫不足：{mname} / {l}（残{fmt_kg(round(skg, 2))}kg ＜ 投入{fmt_kg(round(kg_need, 2))}kg）")

            total_in = sum(ing["kg"] for ing in submitted_ingredients)
            st.markdown(f'<div style="background:var(--c-primary-soft);border:2px solid var(--c-primary);border-radius:12px;padding:6px;margin-bottom:6px;text-align:center;">'
                        f'<div style="font-weight:800;color:var(--c-muted);font-size:0.9rem;">合計投入予定量（全原料・水を含む）</div>'
                        f'<div style="font-size:1.7rem;font-weight:900;color:var(--c-secondary);">{fmt_kg(round(total_in, 2))} <span style="font-size:1.2rem;color:var(--c-muted);">kg</span></div></div>', unsafe_allow_html=True)

            for e_msg in errors: alert_box(f"❌ {e_msg}", "danger")
            ack_ok = True
            if warns:
                alert_box("⚠️ 保存前の確認事項<br>" + "<br>".join(f"・{w}" for w in warns), "warn")
                ack_ok = st.checkbox("上記を確認した上で保存する", key="brew_ack_warn")

            if st.button("💾 この内容で製造記録を保存する", type="primary", use_container_width=True, disabled=bool(errors) or not ack_ok):
                next_no = next_brewing_no_fresh()
                f = brew_edit_fields(submitted_ingredients, brew_date, selected_p, target_size, lime_water_size, brew_remarks)
                sheets.append_brewing({**f, "仕込No": next_no, "メーカー": operator, "デンプン種別": "-", "登録日時": now_jst().isoformat()})
                for key in list(st.session_state.keys()):
                    if any(key.startswith(p) for p in ("adj_", "last_calc_", "lot_", "btn_", "kb_", "kr_", "km", "blend_tgt_", "use_season_", "season_vol_", "rbtn_", "brew_ack", "brew_remarks")):
                        del st.session_state[key]
                done(f"✅ 製造記録を登録しました（仕込No. {next_no} ／ {selected_p} {fmt_kg(target_size)}kg ／ 担当 {operator}）")

    sec_title("🧾 直近5件の製造履歴（配合帳票）")
    recent5 = sorted(brewing, key=lambda b: (str(b.get("仕込日", "")), str(b.get("登録日時", "")), to_float(b.get("仕込No"))), reverse=True)[:5]
    render_brew_grid(recent5, "recent_grid")
    render_record_export("brw", recent5, "直近5件", "recent_rec", label="📥 この5件を記録帳票（Excel）で出力")
    render_correction_log(brew_corrections, "recent_corr_log", limit=10)

    sec_title(f"📅 本日の製造記録（{today_jst()}）")
    t_s = str(today_jst())
    t_recs = [b for b in brewing if b.get("仕込日") == t_s]
    if not t_recs: st.caption("本日の製造記録はまだありません。")
    else:
        v_today = brewing_view_df(pd.DataFrame(t_recs)).sort_values("登録日時", ascending=False)
        c_m1, c_m2 = st.columns(2)
        c_m1.metric("本日の製造件数", f"{len(v_today)} 件")
        c_m2.metric("本日の製造量", f"{fmt_kg(round(v_today['仕込量(kg)'].sum(), 2))} kg")
        st.dataframe(fmt_df_numeric(v_today[["仕込No", "品名", "担当者", "仕込量(kg)", "原料内訳（全原料の投入量）", "備考"]], ["仕込量(kg)"]), use_container_width=True, hide_index=True)

# ════════════════════════════════════════════════════════════════
#  📊 ダッシュボード（在庫金額・棚卸修正・メーカー別内訳すべて保持）
# ════════════════════════════════════════════════════════════════
elif page == "📊 ダッシュボード":
    page_header("📊 サマリーと在庫モニター", f"{today_jst():%Y年%m月%d日}（日本時間）")
    t_s = str(today_jst())
    today_rows = [b for b in brewing if b.get("仕込日") == t_s]
    today_total_kg = sum(to_float(b.get("仕込量(kg)")) for b in today_rows)
    pb = _PriceBook()
    mat_val_total = sum(type_totals_kg.get(m, 0.0) * (pb.get(m, t_s, False)[0] or 0.0) for m in sorted_materials())
    sup_val_total = sum(_SUP_INV.get(s.get("資材ID"), 0.0) * (pb.get(s.get("資材名"), t_s, True)[0] or 0.0) for s in supplies)
    low_m, low_s = low_stock_materials(), low_stock_supplies()
    po_pending, po_overdue_list = pending_orders_list(), overdue_orders_list()
    neg_lots = negative_stock_lots()

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("📦 本日の総製造量", f"{fmt_kg(today_total_kg)} kg", f"{len(today_rows)} 件製造")
    c2.metric("💰 原料在庫金額", f"{mat_val_total:,.0f} 円")
    c3.metric("🧻 資材在庫金額", f"{sup_val_total:,.0f} 円")
    c4.metric("⚠️ 在庫不足原料", f"{len(low_m)} 品目")
    c5.metric("📝 未入荷の発注", f"{len(po_pending)} 件", f"うち超過 {len(po_overdue_list)} 件" if po_overdue_list else None, delta_color="inverse")

    nav = st.columns(4)
    nav[0].button("🏭 製造仕込みへ", on_click=_goto, args=("🏭 製造仕込み",), use_container_width=True, key="nav_brew")
    nav[1].button("📥 入荷登録へ", on_click=_goto, args=("📥 入荷登録",), use_container_width=True, key="nav_arr")
    nav[2].button("📈 使い過ぎ・分析へ", on_click=_goto, args=("📈 分析",), use_container_width=True, key="nav_ana")
    nav[3].button("⚙️ 単価設定へ", on_click=_goto, args=("⚙️ マスタ設定",), use_container_width=True, key="nav_mst")

    if low_m or low_s or po_overdue_list or neg_lots:
        sec_title("🚨 要対応")
        if low_m: alert_box("⚠️ 発注点以下の原料：" + "、".join(f"{m}（{fmt_kg(round(c, 1))}袋 / 発注点{fmt_kg(p)}袋）" for m, c, p in low_m), "danger")
        if low_s: alert_box("🧹 発注点以下の資材：" + "、".join(f"{n}（{fmt_kg(c)} / 発注点{fmt_kg(p)}）" for n, c, p in low_s), "warn")
        if po_overdue_list: alert_box("⏰ 納品予定日を過ぎた発注：" + "、".join(f"{o.get('原料名')}（予定{o.get('納品予定日')}）" for o in po_overdue_list), "danger")
        if neg_lots: alert_box("❓ 入荷量より使用量が多いロット：" + "、".join(f"{v['原料種別']}/{v['ロットNo']}" for v in neg_lots), "warn")
    else:
        alert_box("✅ 現在、対応が必要なアラートはありません。", "ok")

    if today_rows:
        with st.expander(f"📅 本日の製造記録（{len(today_rows)}件）", expanded=False):
            v_t = brewing_view_df(pd.DataFrame(today_rows)).sort_values("登録日時", ascending=False)
            st.dataframe(fmt_df_numeric(v_t[["仕込No", "品名", "担当者", "仕込量(kg)", "原料内訳（全原料の投入量）"]], ["仕込量(kg)"]), use_container_width=True, hide_index=True)

    st.markdown("---")
    sec_title("📦 主要原料 現在庫・在庫金額とアラート")
    mat_list = sorted_materials()
    cols = st.columns(min(3, len(mat_list) if mat_list else 1))
    def _dash_adj(ano, delta_bags, reason_text, op_name):
        sheets.append_adjustment({"調整ID": f"ADJ-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "入荷No": ano, "調整日": str(today_jst()),
                                  "調整袋数": delta_bags, "理由": reason_text, "担当者": op_name, "登録日時": now_jst().isoformat()})
    for idx, m in enumerate(mat_list):
        pt, wt = parse_op_data(order_points.get(m, 0.0))
        curr_kg = type_totals_kg.get(m, 0.0); curr_bag = curr_kg / wt if wt > 0 else 0
        p_kg, _ = pb.get(m, t_s, False)
        val_txt = f"在庫金額: <b>{curr_kg * p_kg:,.0f}円</b>（{p_kg:,.1f}円/kg）" if p_kg is not None else "単価未設定"
        is_alert = (pt > 0 and curr_bag < pt)
        bg_col, b_col = ("#fef2f2", "#ef4444") if is_alert else ("#ffffff", "#cbd5e1")
        alert_msg = f"<div style='font-size:0.9rem; color:#ef4444; font-weight:bold; margin-top:6px;'>⚠️ 発注点({fmt_kg(pt)}袋) 以下</div>" if is_alert else f"<div style='font-size:0.9rem; color:#64748b; font-weight:bold; margin-top:6px;'>✅ 発注点: {fmt_kg(pt)}袋</div>"
        img_b64 = get_material_image(order_points, m)
        img_html = f'<img src="{img_b64}" style="width:50px; height:50px; object-fit:cover; border-radius:6px; margin-right:12px; border:1px solid #e2e8f0;">' if img_b64 else '<div style="width:50px; height:50px; background:#e2e8f0; border-radius:6px; margin-right:12px; display:flex; align-items:center; justify-content:center; font-size:20px;">🥦</div>'
        with cols[idx % 3]:
            st.markdown(f"""
            <div style="background:{bg_col}; border:2px solid {b_col}; border-radius:12px; padding:16px; margin-bottom:8px;">
                <div style="display:flex; align-items:center; margin-bottom:6px;">{img_html}<div style="font-weight:900; color:#0f172a; font-size:1.15rem;">{m}</div></div>
                <div style="font-size:2.0rem; font-weight:900; color:#0f766e; margin:4px 0 2px 0;">
                    {fmt_kg(round(curr_kg, 2))}<span style="font-size:1.05rem; color:#64748b; margin-right:6px;">kg</span>
                    <span style="font-size:1.4rem; color:#0f172a;">({fmt_kg(round(curr_bag, 2))}袋)</span>
                </div>
                <div style="font-size:0.85rem; color:#475569;">{val_txt} ／ 1袋={fmt_kg(wt)}kg</div>
                {alert_msg}
            </div>""", unsafe_allow_html=True)
            mat_lots = get_lots_for_material(m)
            with st.popover(f"🔧 {m} の在庫を棚卸修正", use_container_width=True):
                if not mat_lots: st.info("この原料の入荷記録がありません。")
                else:
                    lot_opts = {f"{v['ロットNo']} (現在庫:{fmt_kg(round(v['現在庫(袋)'], 2))}袋)": v["入荷No"] for v in mat_lots}
                    target_ano = lot_opts[st.selectbox("対象ロット", list(lot_opts.keys()), key=f"dash_lot_{m}")]
                    target_lot_data = next(v for v in mat_lots if v["入荷No"] == target_ano)
                    op_q = render_operator_selector(f"dash_qop_{m}")
                    actual = st.number_input("実在庫数量(袋)", min_value=0.0, value=float(round(target_lot_data["現在庫(袋)"], 2)), step=1.0, key=f"dash_act_{m}_{target_ano}")
                    if actual < EPS_BAGS: actual = 0.0
                    diff = round(actual - target_lot_data["現在庫(袋)"], 4)
                    if abs(diff) > 0.005: st.caption(f"差分: {diff:+g} 袋")
                    if st.button("💾 この実地数量で確定", type="primary", key=f"dash_save_{m}", use_container_width=True, disabled=abs(diff) < 0.005):
                        _dash_adj(target_ano, diff, f"【実地棚卸で {fmt_kg(actual)}袋 に更新】", op_q)
                        done(f"{m}（{target_lot_data['ロットNo']}）を {fmt_kg(actual)}袋 で確定しました")
            if is_konjac_material(m) and mat_lots:
                breakdown = {}
                for v in mat_lots:
                    breakdown.setdefault((v["メーカー"], v["グレード"]), {"kg": 0.0, "bag": 0.0})
                    breakdown[(v["メーカー"], v["グレード"])]["kg"] += v["現在庫(kg)"]
                    breakdown[(v["メーカー"], v["グレード"])]["bag"] += v["現在庫(袋)"]
                with st.expander(f"🏷️ {m} のメーカー・グレード別内訳"):
                    for (mk, gr), vals in sorted(breakdown.items()):
                        if vals["kg"] > 0.01:
                            st.markdown(f'<div style="display:flex; justify-content:space-between; align-items:center; padding:8px 10px; border-bottom:1px solid #e2e8f0;"><div style="font-weight:800; font-size:0.85rem;">🏢 {mk} / 🏷️ {gr}</div><div style="font-weight:900; color:#0f766e;">{fmt_kg(round(vals["kg"], 2))} kg（{fmt_kg(round(vals["bag"], 2))}袋）</div></div>', unsafe_allow_html=True)
            st.markdown("<div style='margin-bottom:14px;'></div>", unsafe_allow_html=True)# ════════════════════════════════════════════════════════════════
#  📝 発注管理（原料・資材のマスタ単価を初期値に自動反映）
# ════════════════════════════════════════════════════════════════
elif page == "📝 発注管理":
    page_header("📝 原料・資材 発注管理", "納品予定日を過ぎた発注は赤字で表示されます。")
    all_orders = parse_purchase_orders(order_points)
    pending_orders = [o for o in all_orders if o.get("ステータス") not in ("入荷済み", "取消")]
    done_orders = [o for o in all_orders if o.get("ステータス") == "入荷済み"]
    cancelled_orders = [o for o in all_orders if o.get("ステータス") == "取消"]

    def _update_order(oid, **upd):
        orders = fresh_purchase_orders()
        for oo in orders:
            if oo.get("発注ID") == oid: oo.update(upd)
        save_purchase_orders(order_points, orders)

    t_new, t_list, t_vnd = st.tabs(["➕ 新規発注登録", f"📋 発注一覧・入荷処理（未入荷 {len(pending_orders)}件）", "📇 発注先一覧（連絡先）"])
    with t_new:
        order_category = st.radio("🏷️ 発注区分", ["🥦 原材料", "🧻 衛生資材・消耗品"], horizontal=True)
        is_raw_mat = "原材料" in order_category
        item_opts = sorted_materials() if is_raw_mat else [s.get("資材名") for s in sorted_supplies() if s.get("資材名")]
        o_mat = st.selectbox("発注品目", item_opts if item_opts else ["未登録"], key="new_order_item")
        _vs = vendors_for_item(o_mat)
        if _vs: render_vendor_cards(_vs, compact=True)
        _mk_opts = list(makers) + [v.get("メーカー(発注先)") for v in _vs if v.get("メーカー(発注先)") and v.get("メーカー(発注先)") not in makers]
        _mk_opts = _mk_opts or ["未登録"]
        _def_mk = next((v.get("メーカー(発注先)") for v in _vs if v.get("メーカー(発注先)") in _mk_opts), None)
        with st.form("new_order_form"):
            o_maker = st.selectbox("メーカー/発注先", _mk_opts, index=_mk_opts.index(_def_mk) if _def_mk else 0, key=f"new_order_maker_{o_mat}")
            c_a, c_b = st.columns(2)
            o_date = c_a.date_input("発注日", value=today_jst())
            o_due = c_b.date_input("納品予定日", value=today_jst() + timedelta(days=7))
            o_qty = st.number_input("発注個数 (袋/箱/個など)", min_value=1, value=10, step=1)
            _pp, _pu = default_price_for(o_mat, _def_mk, is_supply=not is_raw_mat)
            c_p1, c_p2 = st.columns(2)
            o_price = c_p1.number_input("💴 単価（円）", min_value=0.0, value=float(_pp), step=1.0, format="%.2f", key=f"new_order_price_{o_mat}", help="分からなければ0のままでOK。あとから変更できます。")
            o_unit = c_p2.selectbox("単位", PRICE_UNITS, index=PRICE_UNITS.index(_pu) if _pu in PRICE_UNITS else (0 if is_raw_mat else 2), key=f"new_order_unit_{o_mat}")
            st.caption("金額 ＝ 発注個数 × 単価（自動計算）。マスタ設定の標準単価・直近の発注単価が自動で入ります。")
            o_note = st.text_input("備考（任意）")
            if st.form_submit_button("💾 発注を登録する", type="primary", use_container_width=True):
                if not item_opts: st.error("発注品目が登録されていません。マスタ設定で登録してください。")
                elif o_due < o_date: st.error("納品予定日が発注日より前になっています。")
                else:
                    orders = fresh_purchase_orders()
                    orders.append({
                        "発注ID": f"PO-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "発注区分": "原材料" if is_raw_mat else "衛生資材",
                        "発注日": str(o_date), "原料名": o_mat, "メーカー": o_maker, "個数": o_qty, "納品予定日": str(o_due), "ステータス": "未入荷",
                        "紐づく入荷No": "", "備考": o_note, "登録日時": now_jst().isoformat(), "単価": o_price, "単位": o_unit, "金額": round(o_price * o_qty)
                    })
                    save_purchase_orders(order_points, orders)
                    done(f"発注を登録しました（{o_mat} × {o_qty}" + (f"　{o_price * o_qty:,.0f}円" if o_price > 0 else "") + "）")

    with t_list:
        if not pending_orders: st.info("未入荷の発注はありません。")
        today_s = str(today_jst())
        for o in sorted(pending_orders, key=lambda x: str(x.get("納品予定日", ""))):
            is_raw_order = (o.get("発注区分", "原材料") == "原材料")
            due = str(o.get("納品予定日", ""))
            is_over = bool(due) and due < today_s
            with st.container(border=True):
                c_i, c_b, c_x = st.columns([4, 1.3, 1])
                with c_i:
                    st.markdown(f"**{'🥦' if is_raw_order else '🧻'} {o.get('原料名')}**　🏢 {o.get('メーカー')}　📦 {fmt_kg(o.get('個数'))}")
                    due_html = f"<span style='color:#b91c1c; font-weight:800;'>⏰ 納品予定日: {due}（超過）</span>" if is_over else f"納品予定日: {due}"
                    st.markdown(f"<div style='font-size:0.85rem; color:#64748b;'>発注日: {o.get('発注日')} ／ {due_html}{' ／ 備考: ' + str(o.get('備考')) if o.get('備考') else ''}</div>", unsafe_allow_html=True)
                    _amt = to_float(o.get("金額")) or (to_float(o.get("単価")) * to_float(o.get("個数")))
                    st.caption(f"💴 単価 {to_float(o.get('単価')):,.0f}円/{o.get('単位') or ('袋' if is_raw_order else '個')} ／ 金額 {_amt:,.0f}円" if _amt > 0 else "💴 金額 未入力（下の「単価・金額の入力・修正」で入れられます）")
                    _pv = [v for v in vendors_for_item(o.get("原料名")) if v.get("メーカー(発注先)") == o.get("メーカー")] or vendors_for_item(o.get("原料名"))
                    if _pv: render_vendor_cards(_pv[:1], compact=True)
                with c_b:
                    with st.popover("✅ 入荷処理", use_container_width=True):
                        oid = o.get("発注ID")
                        st.markdown(f"#### ✅ {o.get('原料名')} の入荷")
                        ord_qty = max(1, int(to_float(o.get("個数"), 1)))
                        if is_raw_order:
                            arr_lot = st.text_input("ロットNo ＊必須", key=f"po_lot_{oid}")
                            grade_list = parse_grade_list(order_points)
                            po_grade = st.selectbox("🏷️ グレード", grade_list, key=f"po_grade_{oid}") if is_konjac_material(o.get("原料名")) and grade_list else "-"
                            _, po_default_wt = parse_op_data(order_points.get(o.get("原料名"), 0))
                            pc1, pc2 = st.columns(2)
                            po_bags = pc1.number_input("入荷袋数", min_value=1, value=ord_qty, step=1, key=f"po_bags_{oid}")
                            po_wpb = pc2.number_input("1袋重量(kg)", min_value=0.1, value=float(max(po_default_wt, 1)), step=1.0, key=f"po_wpb_{oid}")
                            st.markdown("**🔍 受入品質検査**")
                            po_chk = {k: st.radio(v, ["未確認", "✅ 正常", "❌ 異常あり"], horizontal=True, key=f"po_chk_{oid}_{k}") for k, v in [("外観", "📦 外観"), ("品名", "🏷️ 品名"), ("賞味期限", "📅 賞味期限"), ("異物", "🔍 異物")]}
                            po_op = render_operator_selector(f"po_op_{oid}")
                            if st.button("💾 入荷を登録", type="primary", use_container_width=True, key=f"po_save_{oid}"):
                                lot_clean = sanitize_lot(arr_lot)
                                if not lot_clean: st.error("ロットNoは必須です")
                                elif any(v == "未確認" for v in po_chk.values()): st.error("検査が未完了です")
                                else:
                                    new_ano = next_arrival_no_fresh()
                                    sheets.append_arrival({
                                        "入荷No": new_ano, "入荷日": str(today_jst()), "メーカー": o.get("メーカー"), "ロットNo": lot_clean,
                                        "原料種別": o.get("原料名"), "グレード": po_grade, "袋数": po_bags, "1袋重量(kg)": po_wpb, "総量(kg)": po_bags * po_wpb,
                                        "外観": po_chk["外観"], "品名・規格確認": po_chk["品名"], "賞味期限": po_chk["賞味期限"], "異物": po_chk["異物"],
                                        "担当者": po_op, "備考": f"発注ID:{oid}", "登録日時": now_jst().isoformat()
                                    })
                                    _update_order(oid, **{"ステータス": "入荷済み", "紐づく入荷No": new_ano, "入荷処理日": str(today_jst())})
                                    done(f"入荷しました（入荷No. {new_ano} ／ {o.get('原料名')} {po_bags}袋）")
                        else:
                            po_bags = st.number_input("入荷個数", min_value=1, value=ord_qty, step=1, key=f"po_bags_sup_{oid}")
                            po_op = render_operator_selector(f"po_op_sup_{oid}")
                            if st.button("💾 資材在庫に追加", type="primary", use_container_width=True, key=f"po_save_sup_{oid}"):
                                sid = next((s.get("資材ID") for s in supplies if s.get("資材名") == o.get("原料名")), None)
                                if not sid: st.error("資材マスタに該当資材が見つかりません。")
                                else:
                                    sheets.append_supply_log({
                                        "ログID": f"LOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "登録日": str(today_jst()), "資材ID": sid,
                                        "処理": "入荷", "数量": po_bags, "作業者": po_op, "備考": f"発注:{oid}", "登録日時": now_jst().isoformat()
                                    })
                                    _update_order(oid, **{"ステータス": "入荷済み", "紐づく入荷No": "資材入荷", "入荷処理日": str(today_jst())})
                                    done(f"資材を入荷しました（{o.get('原料名')} × {po_bags}）")
                with c_x:
                    with st.popover("🗑️ 取消", use_container_width=True):
                        st.warning("この発注を取り消します（履歴には「取消」として残ります）。")
                        if st.button("取り消す", key=f"po_cancel_{o.get('発注ID')}", type="primary", use_container_width=True):
                            _update_order(o.get("発注ID"), **{"ステータス": "取消", "入荷処理日": str(today_jst())})
                            done("発注を取り消しました。", "warn")

        with st.expander("💴 単価・金額の入力・修正（未入荷・入荷済みどちらも）"):
            render_order_price_editor(all_orders, _update_order, "po_price")
        if done_orders:
            sec_title("✅ 入荷済みの発注（履歴）")
            df_done = pd.DataFrame(sorted(done_orders, key=lambda x: str(x.get("入荷処理日", "")), reverse=True))
            st.dataframe(fmt_df_numeric(df_done[[c for c in ["発注区分", "発注日", "原料名", "メーカー", "個数", "単価", "単位", "金額", "入荷処理日", "紐づく入荷No"] if c in df_done.columns]].head(50), ["個数"]), use_container_width=True, hide_index=True)
        if cancelled_orders:
            with st.expander(f"🗑️ 取消した発注（{len(cancelled_orders)}件）"):
                df_c = pd.DataFrame(cancelled_orders)
                st.dataframe(df_c[[c for c in ["発注区分", "発注日", "原料名", "メーカー", "個数", "入荷処理日"] if c in df_c.columns]], use_container_width=True, hide_index=True)

    with t_vnd:
        sec_title("📇 発注先一覧（品目・発注先・担当者・連絡先）")
        render_vendor_directory()

# ════════════════════════════════════════════════════════════════
#  📥 入荷登録
# ════════════════════════════════════════════════════════════════
elif page == "📥 入荷登録":
    page_header("📥 原料入荷品質記録", "ロットNoと受入検査（外観・品名・賞味期限・異物）を記録します。")
    def _save_arrivals_recalc(records):
        for r in records:
            try: r["総量(kg)"] = to_float(r.get("袋数", 0)) * to_float(r.get("1袋重量(kg)", 0))
            except Exception: pass
        sheets.save_arrivals(records)

    CHK_ITEMS = [("外観", "📦 外観"), ("品名・規格確認", "🏷️ 品名・規格"), ("賞味期限", "📅 賞味期限"), ("異物", "🔍 異物混入")]
    def _all_ok():
        for k_n, _ in CHK_ITEMS: st.session_state[f"chk_{k_n}"] = "✅ 正常"

    t_in, t_hist = st.tabs(["➕ 新規入荷登録", "📋 入荷履歴・編集"])
    with t_in:
        arr_date = st.date_input("入荷日", value=today_jst())
        maker_sel = st.selectbox("メーカー", makers if makers else ["未登録"])
        lot_val = st.text_input("ロットNo ＊必須", placeholder="例: L12345", key="arr_lot_val")
        m_type = st.selectbox("原料種別", sorted_materials() if sorted_materials() else ["未登録"])
        _, default_wt = parse_op_data(order_points.get(m_type, 0))
        grade_list_a = parse_grade_list(order_points)
        grade_val = st.selectbox("🏷️ グレード", grade_list_a) if is_konjac_material(m_type) and grade_list_a else "-"
        c1, c2 = st.columns(2)
        bags_qty = c1.number_input("入荷袋数", min_value=1, value=10, step=1)
        weight_per_bag = c2.number_input("1袋重量 (kg) ※自動セット済", min_value=0.1, value=float(max(default_wt, 1)), step=1.0, key=f"arr_wpb_{m_type}")
        st.caption(f"総量: {fmt_kg(bags_qty * weight_per_bag)} kg")
        sec_title("🔍 受入品質検査")
        st.button("✅ 4項目すべて「正常」にする（問題がない場合）", on_click=_all_ok, use_container_width=True, key="arr_all_ok")
        chk_results = {}
        cols_chk = st.columns(2)
        for idx, (k_n, lbl) in enumerate(CHK_ITEMS):
            with cols_chk[idx % 2]:
                with st.container(border=True):
                    st.markdown(f"**{lbl}**")
                    chk_results[k_n] = st.radio(lbl, ["未確認", "✅ 正常", "❌ 異常あり"], index=0, key=f"chk_{k_n}", horizontal=True, label_visibility="collapsed")
        chk_note = st.text_input("備考（異常ありの場合は内容を必ず記入）", key="arr_note")
        operator = render_operator_selector("arr_op")
        lot_clean = sanitize_lot(lot_val)
        dup = [v for v in inventory_data.values() if lot_clean and v["原料種別"] == m_type and v["ロットNo"] == lot_clean]
        dup_ok = True
        if dup:
            alert_box(f"⚠️ 同じ原料・同じロットNoが既に登録されています（入荷No. {', '.join(d['入荷No'] for d in dup)}）。", "warn")
            dup_ok = st.checkbox("別便の入荷として登録する", key="arr_dup_ok")
        has_abnormal = any(v == "❌ 異常あり" for v in chk_results.values())
        if has_abnormal: alert_box("❌ 異常ありの項目があります。備考に状況と対応を記入してください。", "danger")
        _att_n = st.session_state.get("arr_files_n", 0)
        arr_files = st.file_uploader(f"📎 書類を添付（PDF・写真／1ファイル{ATT_MAX_MB}MBまで）", type=ATT_TYPES, accept_multiple_files=True, key=f"arr_files_{_att_n}") if hasattr(sheets, "append_attachment") else []
        if st.button("💾 入荷記録を登録する", type="primary", use_container_width=True, disabled=not dup_ok):
            if not lot_clean: st.error("ロットNoは必須項目です。")
            elif any(v == "未確認" for v in chk_results.values()): st.error("受入品質検査が未完了です。")
            elif has_abnormal and not chk_note.strip(): st.error("異常ありの場合は備考の記入が必須です。")
            elif m_type == "未登録": st.error("原料マスタが未登録です。")
            else:
                new_no = next_arrival_no_fresh()
                sheets.append_arrival({
                    "入荷No": new_no, "入荷日": str(arr_date), "メーカー": maker_sel, "ロットNo": lot_clean,
                    "原料種別": m_type, "グレード": grade_val, "袋数": bags_qty, "1袋重量(kg)": weight_per_bag, "総量(kg)": bags_qty * weight_per_bag,
                    "外観": chk_results["外観"], "品名・規格確認": chk_results["品名・規格確認"], "賞味期限": chk_results["賞味期限"], "異物": chk_results["異物"],
                    "担当者": operator, "備考": chk_note, "登録日時": now_jst().isoformat()
                })
                _n_att = save_arrival_files(new_no, arr_files, operator)
                st.session_state["arr_files_n"] = _att_n + 1
                for k in ["arr_lot_val", "arr_note", "arr_dup_ok"] + [f"chk_{k_n}" for k_n, _ in CHK_ITEMS]:
                    st.session_state.pop(k, None)
                done(f"入荷記録を保存しました（入荷No. {new_no} ／ {m_type} ／ ロット {lot_clean} ／ {bags_qty}袋）" + (f"　📎 書類{_n_att}件を保管" if _n_att else ""))
        if arrivals:
            sec_title("🕒 直近の入荷登録（登録できたか確認）")
            df_recent = ensure_cols(pd.DataFrame(arrivals), ["入荷No", "入荷日", "原料種別", "ロットNo", "袋数", "メーカー", "担当者", "登録日時"])
            st.dataframe(df_recent.sort_values(["登録日時", "入荷No"], ascending=False).head(5)[["入荷No", "入荷日", "原料種別", "ロットNo", "袋数", "メーカー", "担当者"]], use_container_width=True, hide_index=True)

    with t_hist:
        if not arrivals: st.info("入荷記録がありません。")
        else:
            df_arr_all = ensure_cols(pd.DataFrame(arrivals), ["入荷No", "入荷日", "原料種別", "メーカー", "ロットNo", "グレード", "袋数", "1袋重量(kg)", "総量(kg)", "外観", "品名・規格確認", "賞味期限", "異物", "担当者", "備考", "登録日時"])
            f1, f2, f3 = st.columns([1.2, 2.4, 1])
            with f1: s_a, e_a = period_select("arr_hist", default="直近30日")
            kw_a = f2.text_input("🔎 検索", placeholder="原料・メーカー・ロット・入荷No・備考", key="arr_hist_kw2")
            only_ab = f3.checkbox("⚠️ 異常のみ", key="arr_hist_ab")
            m = in_period(df_arr_all["入荷日"], s_a, e_a) & keyword_mask(df_arr_all, ["原料種別", "グレード", "ロットNo", "メーカー", "備考", "入荷No"], kw_a)
            chk_cols = ["外観", "品名・規格確認", "賞味期限", "異物"]
            df_arr_all["検査判定"] = df_arr_all[chk_cols].apply(lambda r: "⚠️ 異常あり" if any("異常" in str(x) for x in r) else ("未確認あり" if any("未確認" in str(x) or str(x) == "" for x in r) else "✅ 正常"), axis=1)
            if only_ab: m &= (df_arr_all["検査判定"] == "⚠️ 異常あり")
            df_arr = df_arr_all[m].sort_values(["入荷日", "入荷No"], ascending=False).reset_index(drop=True)
            _atts = load_attachments_safe()
            _att_cnt = {}
            for _a in (_atts or []): _att_cnt[str(_a.get("入荷No", ""))] = _att_cnt.get(str(_a.get("入荷No", "")), 0) + 1
            df_arr["📎書類"] = df_arr["入荷No"].astype(str).map(lambda n: f"📎 {_att_cnt[n]}件" if n in _att_cnt else "─")
            st.caption(f"📋 {len(df_arr)}件 ／ 入荷総量 {fmt_kg(round(df_arr['総量(kg)'].apply(to_float).sum(), 1))}kg ／ 検査異常 {int((df_arr['検査判定'] == '⚠️ 異常あり').sum())}件")
            show_cols = ["入荷日", "入荷No", "原料種別", "グレード", "メーカー", "ロットNo", "袋数", "1袋重量(kg)", "総量(kg)", "検査判定", "外観", "品名・規格確認", "賞味期限", "異物", "担当者", "📎書類", "備考"]
            if not df_arr.empty:
                x1, x2 = st.columns(2)
                with x1: render_record_export("arr", df_arr.to_dict("records"), period_text(s_a, e_a), "arr_rec")
                with x2:
                    with st.popover("📊 データ出力（Excel / CSV）", use_container_width=True):
                        download_buttons({"入荷記録": df_arr[show_cols]}, f"入荷記録_{today_jst()}", "arr_dl")
            st.dataframe(fmt_df_numeric(df_arr[show_cols], ["袋数", "1袋重量(kg)", "総量(kg)"]), use_container_width=True, hide_index=True)

            sec_title("📎 書類の保管・紐づけ（スキャンPDF・写真）")
            if _atts is None: st.warning("書類の保管には、新しい sheets.py への差し替えが必要です。")
            elif df_arr.empty: st.caption("対象の入荷がありません。")
            else:
                _lab = {f"{r['入荷日']} ／ {r['入荷No']} ／ {r['原料種別']} ／ ロット {r['ロットNo']}": str(r["入荷No"]) for _, r in df_arr.head(200).iterrows()}
                _ano = _lab[st.selectbox("書類を紐づける入荷", list(_lab.keys()), key="arr_att_sel")]
                render_arrival_files(_ano, _atts, f"arr_att_{_ano}")
                _up = st.file_uploader(f"📎 書類を追加（PDF・写真／1ファイル{ATT_MAX_MB}MBまで）", type=ATT_TYPES, accept_multiple_files=True, key=f"arr_att_up_{_ano}_{st.session_state.get('arr_att_n', 0)}")
                _op_a = render_operator_selector("arr_att_op")
                if _up and st.button("💾 この入荷に紐づけて保管", type="primary", key="arr_att_save", use_container_width=True):
                    _n = save_arrival_files(_ano, _up, _op_a)
                    st.session_state["arr_att_n"] = st.session_state.get("arr_att_n", 0) + 1
                    done(f"書類を{_n}件保管しました（入荷No. {_ano}）。")

            with st.expander("✏️ 入荷記録の修正・削除（管理者向け）"):
                arr_editable_cols = [c for c in ["入荷日", "原料種別", "メーカー", "ロットNo", "袋数", "1袋重量(kg)", "備考"] if c in df_arr.columns]
                if "グレード" in df_arr.columns: arr_editable_cols.insert(2, "グレード")
                render_excel_history_editor(full_records=arrivals, filtered_df=df_arr.head(200), id_col="入荷No", editable_cols=arr_editable_cols, numeric_cols=["袋数", "1袋重量(kg)"], save_func=_save_arrivals_recalc, key_prefix="arr_hist", reload_func=sheets.load_arrivals)

# ════════════════════════════════════════════════════════════════
#  📦 在庫・棚卸（単価・在庫金額つき）
# ════════════════════════════════════════════════════════════════
elif page == "📦 在庫・棚卸":
    page_header("📦 在庫・棚卸管理", "ロット別の現在庫を確認し、実数に合わせて調整できます。")
    render_negative_panel()
    t_inv, t_rec, t_sum, t_hist = st.tabs(["📋 在庫一覧・棚卸し", "⚖️ 粉の突合・リセット", "🧮 原料別サマリー・金額", "🕒 変更履歴"])
    with t_inv:
        active_inv = [v for v in inventory_data.values() if v["現在庫(袋)"] > 0]
        if active_inv: render_lot_inventory_manager(active_inv)
        else: st.info("在庫データがありません。")
    with t_rec:
        render_flour_reconcile()
    with t_sum:
        pb = _PriceBook(); t_s = str(today_jst()); rows = []
        for m in sorted_materials():
            pt, wt = parse_op_data(order_points.get(m, 0.0))
            kg = type_totals_kg.get(m, 0.0); bags = type_totals_bag.get(m, 0.0)
            p_kg, src = pb.get(m, t_s, False)
            rows.append({"原料": m, "区分": "こんにゃく粉" if is_konjac_material(m) else "原料", "現在庫(kg)": round(kg, 2), "現在庫(袋)": round(bags, 2),
                         "単価(円/kg)": round(p_kg, 1) if p_kg is not None else None, "在庫金額(円)": round(kg * p_kg) if p_kg is not None else 0,
                         "単価根拠": src, "発注点(袋)": pt, "状態": "⚠️ 発注点以下" if (pt > 0 and bags < pt) else "✅ OK",
                         "在庫ロット数": len({v["ロットNo"] for v in inventory_data.values() if v["原料種別"] == m and v["現在庫(袋)"] > 0})})
        df_sum = pd.DataFrame(rows)
        if not df_sum.empty: st.metric("💰 原料 総在庫金額", f"{df_sum['在庫金額(円)'].sum():,.0f} 円")
        st.dataframe(fmt_df_numeric(df_sum, ["現在庫(kg)", "現在庫(袋)", "単価(円/kg)", "在庫金額(円)", "発注点(袋)"]), use_container_width=True, hide_index=True)
        lot_rows = [{"原料": v["原料種別"], "ロットNo": v["ロットNo"], "入荷日": v["入荷日"], "入荷No": v["入荷No"], "メーカー": v["メーカー"], "グレード": v["グレード"],
                     "入荷袋数": v["入荷袋数"], "使用量(kg)": round(v["使用量(kg)"], 2), "調整袋数": round(v["調整袋数"], 3), "現在庫(袋)": round(v["現在庫(袋)"], 2), "現在庫(kg)": round(v["現在庫(kg)"], 2)}
                    for v in sorted(inventory_data.values(), key=lambda x: (x["原料種別"], x["入荷日"])) if v["現在庫(袋)"] > 0]
        if lot_rows:
            download_buttons({"原料別在庫金額": df_sum, "ロット別在庫": pd.DataFrame(lot_rows)}, f"在庫表_{today_jst()}", "inv_dl")
    with t_hist:
        if not adjustments: st.info("棚卸・調整の履歴はありません。")
        else:
            df_adj = ensure_cols(pd.DataFrame(adjustments), ["登録日時", "調整日", "入荷No", "調整袋数", "理由", "担当者"])
            ano_lot_map = {str(a.get("入荷No", "")).strip(): (str(a.get("原料種別", "")).strip(), str(a.get("ロットNo", "")).strip()) for a in arrivals}
            df_adj["原料種別"] = df_adj["入荷No"].astype(str).map(lambda x: ano_lot_map.get(x, ("", ""))[0])
            df_adj["ロットNo"] = df_adj["入荷No"].astype(str).map(lambda x: ano_lot_map.get(x, ("", ""))[1])
            s_j, e_j = period_picker("adj_hist", default="直近30日")
            kw_j = st.text_input("キーワード（ロット・理由・担当者）", key="adj_hist_kw")
            m = in_period(df_adj["調整日"], s_j, e_j) & keyword_mask(df_adj, ["ロットNo", "理由", "担当者", "原料種別"], kw_j)
            df_adj_v = df_adj[m].sort_values("登録日時", ascending=False)
            cols_adj = ["登録日時", "調整日", "原料種別", "ロットNo", "入荷No", "調整袋数", "理由", "担当者"]
            st.dataframe(fmt_df_numeric(df_adj_v[cols_adj].head(300), ["調整袋数"]), use_container_width=True, hide_index=True)
            if not df_adj_v.empty: download_buttons({"棚卸・調整履歴": df_adj_v[cols_adj]}, f"棚卸調整履歴_{today_jst()}", "adj_dl")

# ════════════════════════════════════════════════════════════════
#  🧹 資材管理（薬剤・フィルムの日次一括記録＆在庫管理対応）
# ════════════════════════════════════════════════════════════════
elif page == "🧹 資材管理":
    page_header("🧹 資材・薬剤・フィルム管理", "薬剤・フィルムは小数（例: 0.5L / 1.2巻）で日次まとめて記録できます。")

    def _sup_unit(s):
        _, u = get_sup_master_price(s)
        return (u or "個").strip()

    def _sup_group(s):
        txt = f"{s.get('カテゴリ') or ''} {s.get('資材名') or ''}"
        if any(k in txt for k in ("薬剤", "薬品", "洗剤", "消毒", "殺菌", "塩素", "アルコール", "次亜", "除菌", "中和", "洗浄")):
            return "薬剤"
        if any(k in txt for k in ("フィルム", "ロール", "ラミネート", "トップ", "ボトム")):
            return "フィルム"
        return str(s.get("カテゴリ") or "").strip() or "その他資材"

    def supply_adjust(s_id, delta, op_name, reason, log_date=None):
        sheets.append_supply_log({
            "ログID": f"LOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}",
            "登録日": str(log_date or today_jst()),
            "資材ID": s_id,
            "処理": "入荷" if delta > 0 else "使用",
            "数量": round(abs(float(delta)), 3),
            "作業者": op_name,
            "備考": reason,
            "登録日時": now_jst().isoformat()
        })

    def _append_supply_logs_batch(entries):
        for i, en in enumerate(entries):
            sheets.append_supply_log({
                "ログID": f"LOG-{now_jst().strftime('%Y%m%d%H%M%S%f')}-{i}",
                "登録日": en["登録日"], "資材ID": en["資材ID"], "処理": en["処理"],
                "数量": round(abs(float(en["数量"])), 3), "作業者": en["作業者"],
                "備考": en["備考"], "登録日時": now_jst().isoformat()
            })

    supply_inventory = get_supply_inventory()
    supplies_ordered = sorted_supplies()
    pb = _PriceBook(); t_s = str(today_jst())

    # ── 上部サマリー（全体の把握を1行で） ──
    chem_items = [s for s in supplies_ordered if _sup_group(s) == "薬剤"]
    film_items = [s for s in supplies_ordered if _sup_group(s) == "フィルム"]
    chem_val = sum(supply_inventory.get(s.get("資材ID"), 0.0) * (pb.get(s.get("資材名"), t_s, True)[0] or 0.0) for s in chem_items)
    film_val = sum(supply_inventory.get(s.get("資材ID"), 0.0) * (pb.get(s.get("資材名"), t_s, True)[0] or 0.0) for s in film_items)
    all_val = sum(supply_inventory.get(s.get("資材ID"), 0.0) * (pb.get(s.get("資材名"), t_s, True)[0] or 0.0) for s in supplies_ordered)
    low_cnt = sum(1 for s in supplies_ordered if to_float(s.get("発注点"), 0.0) > 0 and supply_inventory.get(s.get("資材ID"), 0.0) <= to_float(s.get("発注点"), 0.0))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🧪 薬剤 在庫金額", f"{chem_val:,.0f} 円", f"{len(chem_items)}品目", delta_color="off")
    m2.metric("🎞️ フィルム 在庫金額", f"{film_val:,.0f} 円", f"{len(film_items)}品目", delta_color="off")
    m3.metric("📦 資材 合計在庫金額", f"{all_val:,.0f} 円", f"{len(supplies_ordered)}品目", delta_color="off")
    m4.metric("⚠️ 発注点以下", f"{low_cnt} 品目")

    t_daily, t_s1, t_s2 = st.tabs(["🧪 薬剤・フィルム 日次記録", "📋 在庫一覧・入出庫・棚卸", "🕒 ログ管理"])

    # ───────────────────────────────────────────────
    # Tab 1: 薬剤・フィルム 日次一括記録
    # ───────────────────────────────────────────────
    with t_daily:
        with st.container(border=True):
            c_d, c_o, c_loc, c_flt = st.columns([1.1, 1.1, 1.3, 1.6])
            log_date = c_d.date_input("記録日", value=today_jst(), key="cf_date")
            with c_o: log_op = render_operator_selector("cf_op")
            log_loc = c_loc.selectbox("使用ライン・場所", ["共通", "プラント", "OKM", "手詰め", "包装室", "殺菌・洗浄", "その他"], key="cf_loc")
            cf_mode = c_flt.radio("表示対象", ["薬剤・フィルム", "薬剤のみ", "フィルムのみ", "全資材"], horizontal=True, key="cf_mode")

            if cf_mode == "薬剤のみ": target_sups = chem_items
            elif cf_mode == "フィルムのみ": target_sups = film_items
            elif cf_mode == "全資材": target_sups = supplies_ordered
            else: target_sups = [s for s in supplies_ordered if _sup_group(s) in ("薬剤", "フィルム")]

            if not target_sups:
                st.info("まだ「薬剤」「フィルム」の品目が登録されていません。下の「＋ 薬剤・フィルムを新規登録」から追加するか、表示対象を「全資材」にしてください。")
            else:
                batch_rows = []
                for s in target_sups:
                    sid = s.get("資材ID"); grp = _sup_group(s); un = _sup_unit(s)
                    cur_q = supply_inventory.get(sid, 0.0); pt = to_float(s.get("発注点"), 0.0)
                    batch_rows.append({
                        "資材ID": sid, "区分": grp, "資材名": s.get("資材名", ""), "単位": un,
                        "現在庫": round(cur_q, 2), "状態": "要発注" if (pt > 0 and cur_q <= pt) else "OK",
                        "使用量": 0.0, "入荷量": 0.0, "メモ": ""
                    })
                df_batch = pd.DataFrame(batch_rows)
                b_ver = st.session_state.get("cf_batch_ver", 0)
                ed_batch = st.data_editor(
                    df_batch, use_container_width=True, hide_index=True, num_rows="fixed",
                    key=f"cf_batch_{cf_mode}_{b_ver}",
                    column_config={
                        "資材ID": None,
                        "区分": st.column_config.TextColumn("区分", disabled=True, width="small"),
                        "資材名": st.column_config.TextColumn("品目", disabled=True),
                        "単位": st.column_config.TextColumn("単位", disabled=True, width="small"),
                        "現在庫": st.column_config.NumberColumn("現在庫", format="%.2f", disabled=True, width="small"),
                        "状態": st.column_config.TextColumn("状態", disabled=True, width="small"),
                        "使用量": st.column_config.NumberColumn("使用量【入力】", min_value=0.0, step=0.1, format="%.2f"),
                        "入荷量": st.column_config.NumberColumn("入荷量【入力】", min_value=0.0, step=0.1, format="%.2f"),
                        "メモ": st.column_config.TextColumn("メモ（任意）"),
                    }
                )
                entries, lacks = [], []
                for _, r in ed_batch.iterrows():
                    sid = r["資材ID"]; nm = r["資材名"]; un = r["単位"]; cur_q = to_float(r["現在庫"])
                    u_q = to_float(r["使用量"]); i_q = to_float(r["入荷量"])
                    memo = str(r["メモ"] or "").strip()
                    note_txt = f"[{log_loc}] {memo}".strip() if memo else f"[{log_loc}]"
                    if i_q > 0:
                        entries.append({"登録日": str(log_date), "資材ID": sid, "処理": "入荷", "数量": i_q, "作業者": log_op, "備考": note_txt, "_name": nm, "_unit": un})
                    if u_q > 0:
                        if u_q > cur_q + i_q + 1e-6:
                            lacks.append(f"{nm}（残 {fmt_kg(cur_q + i_q)}{un} ＜ 使用 {fmt_kg(u_q)}{un}）")
                        entries.append({"登録日": str(log_date), "資材ID": sid, "処理": "使用", "数量": u_q, "作業者": log_op, "備考": note_txt, "_name": nm, "_unit": un})
                allow_short = True
                if lacks:
                    alert_box("⚠️ 在庫不足の項目があります：<br>" + "<br>".join(f"・{x}" for x in lacks), "warn")
                    allow_short = st.checkbox("在庫不足のまま記録する（後で入荷・棚卸で合わせる）", key="cf_allow_short")
                if entries:
                    st.caption("登録予定：" + " ／ ".join(f"{e['_name']} {e['処理']}{fmt_kg(e['数量'])}{e['_unit']}" for e in entries))
                if st.button("💾 入力した使用量・入荷量をまとめて記録", type="primary", use_container_width=True, disabled=(not entries) or (not allow_short), key="cf_save_btn"):
                    _append_supply_logs_batch(entries)
                    st.session_state["cf_batch_ver"] = b_ver + 1
                    st.session_state.pop("cf_allow_short", None)
                    done(f"{len(entries)}件の日次記録を保存しました（{log_date}）。")

        # 選択日の記録を確認＆取り消し
        id_map_s = {s.get("資材ID"): s for s in supplies}
        day_logs = [l for l in supply_logs if norm_date_str(l.get("登録日")) == str(log_date) and "棚卸" not in str(l.get("備考", ""))]
        if cf_mode != "全資材":
            day_logs = [l for l in day_logs if _sup_group(id_map_s.get(l.get("資材ID"), {})) in (("薬剤",) if cf_mode == "薬剤のみ" else (("フィルム",) if cf_mode == "フィルムのみ" else ("薬剤", "フィルム")))]
        sec_title(f"📅 {log_date} の記録（{len(day_logs)}件）")
        if not day_logs:
            st.caption("この日の記録はまだありません。")
        else:
            d_rows = []
            for l in sorted(day_logs, key=lambda x: str(x.get("登録日時", "")), reverse=True):
                srec = id_map_s.get(l.get("資材ID"), {})
                nm = srec.get("資材名", "（削除済み）"); un = _sup_unit(srec) if srec else "個"
                qty = to_float(l.get("数量")); p_u, _ = pb.get(nm, str(log_date), True)
                d_rows.append({"ログID": l.get("ログID", ""), "区分": _sup_group(srec) if srec else "", "品目": nm, "処理": l.get("処理", ""),
                               "数量": f"{fmt_kg(qty)} {un}", "金額(円)": round(qty * p_u) if p_u is not None else 0, "担当": l.get("作業者", ""), "メモ": l.get("備考", "")})
            ddf = pd.DataFrame(d_rows)
            use_yen = ddf[ddf["処理"] == "使用"]["金額(円)"].sum()
            st.caption(f"この日の使用金額合計：**{use_yen:,.0f} 円**")
            st.dataframe(ddf[["区分", "品目", "処理", "数量", "金額(円)", "担当", "メモ"]], use_container_width=True, hide_index=True)

        # クイック新規追加（薬剤・フィルムをここからそのままマスタ登録）
        with st.expander("＋ 薬剤・フィルムを新規登録する"):
            with st.form("quick_add_cf"):
                q1, q2, q3 = st.columns([1, 2, 1])
                q_cat = q1.selectbox("カテゴリ", ["薬剤", "フィルム", "包材", "衛生資材"])
                q_nm = q2.text_input("品目名（必須）", placeholder="例：次亜塩素酸Na / アルコール / トップフィルム450mm")
                q_un = q3.selectbox("単位", ["L", "kg", "本", "巻", "m", "枚", "個", "箱"])
                q4, q5, q6 = st.columns(3)
                q_init = q4.number_input("初期在庫", min_value=0.0, value=0.0, step=0.1, format="%.2f")
                q_pt = q5.number_input("発注点", min_value=0.0, value=2.0, step=0.5, format="%.2f")
                q_pr = q6.number_input("単価（円/単位）", min_value=0.0, value=0.0, step=10.0, format="%.2f")
                if st.form_submit_button("💾 この品目を登録する", type="primary", use_container_width=True):
                    if not q_nm.strip(): st.error("品目名を入力してください。")
                    elif any(str(s.get("資材名", "")).strip() == q_nm.strip() for s in supplies): st.error("同じ名前の品目が既に登録されています。")
                    else:
                        sid_new = f"SUP-{now_jst().strftime('%Y%m%d%H%M%S%f')}"
                        rec = {"資材ID": sid_new, "資材名": q_nm.strip(), "カテゴリ": q_cat, "発注点": q_pt, "初期在庫": q_init,
                               "単価": q_pr, "単位": q_un, "画像URL": "", "登録日": str(today_jst()), "表示順": len(supplies) + 1}
                        new_op = dict(order_points)
                        new_op[f"__SUPPLY_PRICE_{sid_new}__"] = json.dumps({"price": q_pr, "unit": q_un}, ensure_ascii=False)
                        sheets.save_supplies(list(supplies) + [rec])
                        sheets.save_order_points(new_op)
                        done(f"「{q_nm.strip()}」（{q_cat} / {q_un}）を登録しました。")

    # ───────────────────────────────────────────────
    # Tab 2: 在庫一覧・入出庫・棚卸（小数入出庫・実単位表示）
    # ───────────────────────────────────────────────
    with t_s1:
        if not supplies_ordered:
            st.warning("資材が未登録です。「🧪 薬剤・フィルム 日次記録」またはマスタ設定から登録してください。")
        else:
            cat_list = sorted({str(s.get("カテゴリ") or "").strip() or "未分類" for s in supplies_ordered})
            f_c0, f_c1, f_c2 = st.columns([2.2, 1.5, 0.8])
            with f_c0:
                sel_cat = st.radio("カテゴリ", ["すべて"] + cat_list, horizontal=True, key="supply_cat_filter", label_visibility="collapsed")
            sup_kw = f_c1.text_input("資材名で検索", key="sup_kw", label_visibility="collapsed", placeholder="🔎 資材名で検索")
            only_low = f_c2.checkbox("要発注のみ", key="sup_only_low")

            filtered_supplies = [s for s in supplies_ordered
                                 if (sel_cat == "すべて" or (str(s.get("カテゴリ") or "").strip() or "未分類") == sel_cat)
                                 and (not sup_kw.strip() or sup_kw.strip().lower() in str(s.get("資材名", "")).lower())
                                 and (not only_low or (to_float(s.get("発注点"), 0.0) > 0 and supply_inventory.get(s.get("資材ID"), 0.0) <= to_float(s.get("発注点"), 0.0)))]

            if not filtered_supplies:
                st.info("該当する資材がありません。")
            else:
                cols_grid = st.columns(min(3, len(filtered_supplies)))
                for idx, s in enumerate(filtered_supplies):
                    sid = s.get("資材ID"); nm = s.get("資材名"); un = _sup_unit(s); grp = _sup_group(s)
                    curr_qty = supply_inventory.get(sid, 0.0)
                    s_pt = to_float(s.get("発注点"), 0.0); is_low = s_pt > 0 and curr_qty <= s_pt
                    p_u, _ = pb.get(nm, t_s, True)
                    pr_txt = f"単価 {fmt_yen(p_u)}円/{un}　在庫 {fmt_yen(curr_qty * p_u)}円" if p_u is not None else "単価未設定"
                    badge = f"<span style='color:#b91c1c;font-weight:700;'>要発注（発注点 {fmt_kg(s_pt)}{un}）</span>" if is_low else (f"発注点 {fmt_kg(s_pt)}{un}" if s_pt > 0 else "")
                    with cols_grid[idx % 3]:
                        with st.container(border=True):
                            img_html = f'<img src="{s.get("画像URL")}" style="width:44px; height:44px; object-fit:cover; border-radius:8px; margin-right:10px; border:1px solid #e2e8f0;">' if s.get("画像URL") else ''
                            st.markdown(
                                f'<div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:4px;">'
                                f'<div style="display:flex; align-items:center;">{img_html}<div><div style="font-weight:800; font-size:1.0rem;">{nm}</div>'
                                f'<div style="font-size:0.78rem; color:#64748b;">{grp}</div></div></div>'
                                f'<div style="font-size:1.55rem; font-weight:800; color:{"#b91c1c" if is_low else "#0f766e"};">{fmt_kg(round(curr_qty, 2))}<span style="font-size:0.85rem; color:#64748b; margin-left:3px;">{un}</span></div></div>'
                                f'<div style="font-size:0.78rem; color:#64748b; margin-bottom:4px;">{pr_txt} {("／ " + badge) if badge else ""}</div>',
                                unsafe_allow_html=True
                            )
                            with st.popover("入出庫・棚卸", use_container_width=True):
                                adj_mode = st.radio("調整方法", ["入出庫", "実地棚卸"], key=f"sup_mode_{sid}", horizontal=True)
                                op_q = render_operator_selector(f"sup_qop_{sid}")
                                if adj_mode == "入出庫":
                                    c_amt, c_minus, c_plus = st.columns([1.8, 1, 1])
                                    q_val = c_amt.number_input(f"数量({un})", min_value=0.1, value=1.0, step=0.5, format="%.2f", key=f"sq_val_{sid}")
                                    if c_minus.button("− 出庫", key=f"sq_minus_{sid}", use_container_width=True):
                                        if q_val > curr_qty + 1e-6: st.error(f"在庫({fmt_kg(curr_qty)}{un})を超えています。")
                                        else: supply_adjust(sid, -q_val, op_q, "【クイック出庫】"); done(f"{nm} を -{fmt_kg(q_val)}{un} 出庫しました")
                                    if c_plus.button("+ 入庫", key=f"sq_plus_{sid}", use_container_width=True):
                                        supply_adjust(sid, q_val, op_q, "【クイック入庫】"); done(f"{nm} を +{fmt_kg(q_val)}{un} 入庫しました")
                                else:
                                    actual_qty = st.number_input(f"実在庫数量({un})", min_value=0.0, value=float(round(curr_qty, 2)), step=0.5, format="%.2f", key=f"sup_actual_{sid}")
                                    if actual_qty < EPS_QTY: actual_qty = 0.0
                                    diff_qty = round(actual_qty - curr_qty, 4)
                                    reason_txt = st.text_input("調整理由", key=f"sup_adj_reason_{sid}")
                                    if st.button("実地数量で確定", type="primary", use_container_width=True, key=f"sup_adj_save_{sid}", disabled=abs(diff_qty) <= 0.001):
                                        supply_adjust(sid, diff_qty, op_q, f"【棚卸調整:実地{fmt_kg(actual_qty)}{un}】{reason_txt}")
                                        done(f"{nm} の現在庫を {fmt_kg(actual_qty)}{un} に更新しました。")

    # ───────────────────────────────────────────────
    # Tab 3: ログ管理（薬剤・フィルム絞り込み＋実単位）
    # ───────────────────────────────────────────────
    with t_s2:
        if not supply_logs: st.info("資材ログはありません。")
        else:
            id_map_s = {s.get("資材ID"): s for s in supplies}
            df_logs = ensure_cols(pd.DataFrame(supply_logs), ["ログID", "登録日", "資材ID", "処理", "数量", "作業者", "備考", "登録日時"])
            df_logs["資材名"] = df_logs["資材ID"].map(lambda x: id_map_s.get(x, {}).get("資材名", "（削除済み資材）"))
            df_logs["区分"] = df_logs["資材ID"].map(lambda x: _sup_group(id_map_s[x]) if x in id_map_s else "不明")
            df_logs["単位"] = df_logs["資材ID"].map(lambda x: _sup_unit(id_map_s[x]) if x in id_map_s else "個")
            s_l, e_l = period_picker("sup_log", default="直近30日")
            f1, f2, f3 = st.columns(3)
            grp_sel = f1.multiselect("区分", sorted(df_logs["区分"].unique()), key="sup_log_grp")
            sup_sel = f2.multiselect("品目", sorted(df_logs["資材名"].unique()), key="sup_log_sel")
            act_sel = f3.multiselect("処理", ["入荷", "使用"], key="sup_log_act")
            m = in_period(df_logs["登録日"], s_l, e_l)
            if grp_sel: m &= df_logs["区分"].isin(grp_sel)
            if sup_sel: m &= df_logs["資材名"].isin(sup_sel)
            if act_sel: m &= df_logs["処理"].isin(act_sel)
            df_logs_sorted = df_logs[m].sort_values(["登録日", "登録日時"], ascending=False)
            cols_log = ["登録日", "区分", "資材名", "処理", "数量", "単位", "作業者", "備考"]
            st.dataframe(fmt_df_numeric(df_logs_sorted[cols_log].head(200), ["数量"]), use_container_width=True, hide_index=True)
            if not df_logs_sorted.empty: download_buttons({"資材・薬剤・フィルムログ": df_logs_sorted[cols_log]}, f"資材ログ_{today_jst()}", "suplog_dl")
            sec_title("ログの取り消し・削除")
            log_options = {f"{r.get('登録日','')} / {r.get('資材名','')} / {r.get('処理','')} {fmt_kg(r.get('数量',0))}{r.get('単位','')} / {r.get('作業者','')}（{r.get('ログID','')}）": r.get("ログID", "") for _, r in df_logs_sorted.head(30).iterrows()}
            if log_options:
                sel_log = st.selectbox("削除するログを選択（直近30件）", list(log_options.keys()))
                if st.button("🗑️ このログを削除", type="primary", disabled=not st.checkbox("在庫数が変わることを理解しました", key="sup_log_del_ok")):
                    sheets.delete_supply_log(log_options[sel_log]); done("ログを削除しました。", "warn")
# ════════════════════════════════════════════════════════════════
#  🔍 トレース
# ════════════════════════════════════════════════════════════════
elif page == "🔍 トレース":
    page_header("🔍 双方向原料トレース", "ロットから製品へ（フォワード）／製品から原料ロットへ（バックワード）を追跡します。")
    trace_dir = st.radio("トレース方向", ["➡️ 原料ロットから製品を追跡（フォワード）", "⬅️ 製品から原料を遡及（バックワード）"])
    if not brewing: st.info("製造記録がありません。")
    elif "フォワード" in trace_dir:
        pairs = sorted({(str(a.get("原料種別", "")).strip(), str(a.get("ロットNo", "")).strip()) for a in arrivals if str(a.get("ロットNo", "")).strip()}, key=lambda x: (x[1], x[0]), reverse=True)
        lot_kw = st.text_input("🔎 ロットNo・原料名で絞り込み", key="trace_lot_kw")
        pairs = [p for p in pairs if not lot_kw.strip() or lot_kw.strip().lower() in f"{p[0]} {p[1]}".lower()]
        if not pairs: st.warning("該当するロットがありません。")
        else:
            def _arr_date(mat, lot):
                ds = [str(a.get("入荷日", "")) for a in arrivals if str(a.get("原料種別", "")).strip() == mat and str(a.get("ロットNo", "")).strip() == lot]
                return min(ds) if ds else "不明"
            labels = {f"{lot}　（{mat} ／ 入荷 {_arr_date(mat, lot)}）": (mat, lot) for mat, lot in pairs}
            t_mat, t_lot = labels[st.selectbox("検索する原料ロット", list(labels.keys()))]
            usage_all = build_usage_df(brewing, use_cache=True)
            use = usage_all[(usage_all["ロットNo"] == t_lot) & (usage_all["原料名"] == t_mat)]
            if use.empty: use = usage_all[usage_all["ロットNo"] == t_lot]
            inv_rows = [v for v in inventory_data.values() if v["ロットNo"] == t_lot and v["原料種別"] == t_mat]
            if inv_rows:
                c1, c2, c3, c4 = st.columns(4)
                in_bags = sum(v["入荷袋数"] for v in inv_rows); wpb = inv_rows[0]["1袋重量"]
                c1.metric("入荷量", f"{fmt_kg(in_bags)} 袋", f"{fmt_kg(round(in_bags * wpb, 1))} kg", delta_color="off")
                c2.metric("使用量", f"{fmt_kg(round(use['投入量(kg)'].sum(), 2))} kg")
                c3.metric("現在庫", f"{fmt_kg(round(sum(v['現在庫(kg)'] for v in inv_rows), 2))} kg")
                c4.metric("製造回数", f"{use['仕込No'].nunique()} 回")
            if use.empty: st.warning("このロットを使用した製造記録はありません。")
            else:
                st.markdown(f"**このロットを使用した製品：** {'、'.join(sorted(use['品名'].astype(str).unique()))}")
                bq = {str(b.get("仕込No")): to_float(b.get("仕込量(kg)")) for b in brewing}
                show = use.sort_values(["仕込日", "仕込No"], ascending=False).copy()
                show["仕込量(kg)"] = show["仕込No"].astype(str).map(bq)
                cols_t = ["仕込日", "仕込No", "品名", "原料名", "投入量(kg)", "仕込量(kg)", "担当者"]
                st.dataframe(fmt_df_numeric(show[cols_t], ["投入量(kg)", "仕込量(kg)"]), use_container_width=True, hide_index=True)
                download_buttons({"フォワードトレース": show[cols_t]}, f"トレース_ロット{t_lot}_{today_jst()}", "trace_f_dl")
    else:
        sorted_brw = sorted(brewing, key=lambda b: (str(b.get("仕込日", "")), str(b.get("仕込No", ""))), reverse=True)
        kw_b = st.text_input("🔎 仕込No・品名・日付で絞り込み", key="trace_brw_kw")
        brw_opts = {f"No.{b.get('仕込No')} - {b.get('品名')} ({b.get('仕込日')} / {to_float(b.get('仕込量(kg)')):g}kg)": b for b in sorted_brw
                    if not kw_b.strip() or kw_b.strip().lower() in f"{b.get('仕込No')} {b.get('品名')} {b.get('仕込日')}".lower()}
        if not brw_opts: st.warning("該当する製造記録がありません。")
        else:
            b = brw_opts[st.selectbox("対象の製造記録", list(brw_opts.keys()))]
            usage = build_usage_df([b])
            c1, c2, c3 = st.columns(3)
            c1.metric("仕込日", str(b.get("仕込日", "")))
            c2.metric("仕込量", f"{fmt_kg(to_float(b.get('仕込量(kg)')))} kg")
            c3.metric("担当者", str(b.get("メーカー", "")))
            if usage.empty: st.warning("原料ロットの記録はありません。")
            else:
                arr_chk = {str(a.get("入荷No", "")): a for a in arrivals}
                usage["受入検査"] = usage["入荷No"].map(lambda x: ("⚠️ 異常あり" if any("異常" in str(arr_chk.get(x, {}).get(k, "")) for k in ["外観", "品名・規格確認", "賞味期限", "異物"]) else "✅ 正常") if x in arr_chk else "─")
                cols_b = ["原料名", "投入量(kg)", "ロットNo", "入荷日", "入荷メーカー", "グレード", "入荷No", "受入検査"]
                st.dataframe(fmt_df_numeric(usage[cols_b], ["投入量(kg)"]), use_container_width=True, hide_index=True)
                download_buttons({"バックワードトレース": usage[cols_b]}, f"トレース_仕込{b.get('仕込No')}_{today_jst()}", "trace_b_dl")

# ════════════════════════════════════════════════════════════════
#  📋 履歴・帳票
# ════════════════════════════════════════════════════════════════
elif page == "📋 履歴・帳票":
    page_header("📋 製造履歴・帳票", "絞り込み → 一覧で確認 → 記録帳票（Excel）出力・修正ができます。")
    if not brewing: st.info("製造記録がありません。")
    else:
        BRW_COLS = ["仕込日", "仕込No", "品名", "メーカー", "仕込量(kg)", "石灰水(L)", "主原料ロット", "その他添加物", "備考", "登録日時"]
        df_b_raw = ensure_cols(pd.DataFrame(brewing), BRW_COLS)
        f1, f2, f3 = st.columns([1.2, 1.4, 2.4])
        with f1: s_date, e_date = period_select("brw_hist", default="今月")
        prod_pick = f2.selectbox("🍥 製品", ["すべて"] + sorted(df_b_raw["品名"].astype(str).unique()), key="brw_hist_prod1")
        kw = f3.text_input("🔎 検索", placeholder="品名・仕込No・ロット・担当者・備考", key="brw_hist_kw1")
        m = in_period(df_b_raw["仕込日"], s_date, e_date) & keyword_mask(df_b_raw, ["品名", "仕込No", "備考", "主原料ロット", "その他添加物", "メーカー"], kw)
        if prod_pick != "すべて": m &= (df_b_raw["品名"] == prod_pick)
        df_f = df_b_raw[m].sort_values(["仕込日", "登録日時", "仕込No"], ascending=False).reset_index(drop=True)
        view = brewing_view_df(df_f)
        st.caption(f"📋 {len(view)}件 ／ 製造量 {fmt_kg(round(view['仕込量(kg)'].sum(), 2))}kg ／ {view['仕込日'].nunique()}日分")
        _pt = period_text(s_date, e_date)
        _hv = st.radio("表示", ["📄 一覧", "✏️ 修正", "📝 修正履歴"], horizontal=True, key="brw_hist_view2", label_visibility="collapsed")
        if _hv == "📄 一覧":
            if view.empty: st.info("条件に合う製造記録がありません。")
            else:
                x1, x2 = st.columns(2)
                with x1: render_record_export("brw", df_f.to_dict("records"), _pt, "brw_rec")
                with x2:
                    with st.popover("📊 データ出力（Excel / CSV）", use_container_width=True):
                        usage_df = build_usage_df(df_f.to_dict("records"))
                        daily = view.groupby("仕込日", as_index=False).agg(件数=("仕込No", "count"), 製造量kg=("仕込量(kg)", "sum")).sort_values("仕込日")
                        xl_sheets = {"製造記録": view[["仕込日", "仕込No", "品名", "担当者", "仕込量(kg)", "石灰水(L)", "原料内訳（全原料の投入量）", "修正", "備考"]],
                                     "配合比(セル別)": brew_ratio_wide_df(df_f.to_dict("records")), "原料使用明細": usage_df, "日別集計": daily}
                        _nos = set(df_f["仕込No"].astype(str))
                        _cl = [c for c in brew_corrections if str(c.get("仕込No", "")) in _nos]
                        if _cl: xl_sheets["修正履歴"] = corr_log_df(_cl)
                        download_buttons(xl_sheets, f"製造記録_{_pt}".replace("〜", "_"), "brw_dl")
                render_brew_grid(df_f.to_dict("records"), "brw_hist_list", readonly=True)
                with st.expander("🔬 1件の詳細（使用ロット・入荷日・メーカー・修正の記録）"):
                    opts = {f"{r['仕込日']} ／ No.{r['仕込No']} ／ {r['品名']} ／ {fmt_kg(r['仕込量(kg)'])}kg": i for i, r in view.iterrows()}
                    sel = st.selectbox("記録を選ぶ", list(opts.keys()), key="brw_detail_sel")
                    r = view.loc[opts[sel]]
                    for _c in corr_by_no.get(str(r["仕込No"]), []):
                        st.caption(f"✏️ {str(_c.get('修正日時', '')).replace('T', ' ')} ／ {_c.get('種別', '')} ／ {_c.get('修正者', '')} ／ 理由: {_c.get('理由', '')} ／ " + " ・ ".join(_c.get("変更内容", []) or []))
                    u = build_usage_df([df_f.loc[opts[sel]].to_dict()])
                    if not u.empty: st.dataframe(fmt_df_numeric(u[["原料名", "投入量(kg)", "ロットNo", "入荷日", "入荷メーカー", "グレード"]], ["投入量(kg)"]), use_container_width=True, hide_index=True)
                    if str(r.get("備考", "")).strip(): st.info(f"📝 備考: {r['備考']}")
                    st.caption(f"担当 {r['担当者']} ／ 登録日時: {r.get('登録日時', '')}")
                with st.expander("📆 日別・製品別の集計"):
                    dd = view.groupby("仕込日", as_index=False).agg(件数=("仕込No", "count"), 製造量kg=("仕込量(kg)", "sum")).sort_values("仕込日", ascending=False)
                    st.markdown("**日別**"); st.dataframe(fmt_df_numeric(dd, ["製造量kg"]), use_container_width=True, hide_index=True)
                    pp = view.groupby("品名", as_index=False).agg(件数=("仕込No", "count"), 製造量kg=("仕込量(kg)", "sum")).sort_values("製造量kg", ascending=False)
                    st.markdown("**製品別**"); st.dataframe(fmt_df_numeric(pp, ["製造量kg"]), use_container_width=True, hide_index=True)
        elif _hv == "✏️ 修正":
            if view.empty: st.info("条件に合う製造記録がありません。")
            else:
                em = st.radio("編集モード", ["📊 一覧表でまとめて修正", "📝 1件ずつ丁寧に修正・取消"], horizontal=True, key="brw_edit_mode")
                if em.startswith("📊"): render_brew_grid(df_f.head(200).to_dict("records"), "brw_hist_grid")
                else: render_brew_correction_editor(df_f.head(200).to_dict("records"), "brw_hist_single")
        else:
            kw_c = st.text_input("🔎 検索（仕込No・理由・修正者・内容）", key="brw_corr_kw")
            cdf = corr_log_df(brew_corrections)
            if not cdf.empty and kw_c.strip(): cdf = cdf[keyword_mask(cdf, list(cdf.columns), kw_c)]
            if cdf.empty: st.info("修正記録はありません。")
            else:
                st.dataframe(cdf, use_container_width=True, hide_index=True)
                download_buttons({"製造記録の修正履歴": cdf}, f"製造修正履歴_{today_jst()}", "brw_corr_dl")

# ════════════════════════════════════════════════════════════════
#  📈 分析（全品目単価・使い過ぎ検知・比較・在庫適正化・年/月/頻度）
# ════════════════════════════════════════════════════════════════
elif page == "📈 分析":
    page_header("📈 製造・原料・資材 分析（単価・使い過ぎ・比較・適正化）")
    _av = st.radio("表示", ["📊 発注・使用・在庫適正化（全品目）", "📊 ピボット（自由集計）", "🌾 粉の消費量分析", "🧻 資材 消費分析", "🏭 生産分析"],
                   horizontal=True, key="ana_view", label_visibility="collapsed")
    if _av == "📊 発注・使用・在庫適正化（全品目）":
        render_cost_analysis()
    elif _av == "📊 ピボット（自由集計）":
        render_pivot_analysis()
    elif _av == "🌾 粉の消費量分析":
        render_flour_analysis()
    elif _av == "🏭 生産分析":
        df_brw_global = pd.DataFrame(brewing)
        if df_brw_global.empty: st.info("データがありません。")
        else:
            df_brw_global["仕込日_dt"] = pd.to_datetime(df_brw_global["仕込日"], errors="coerce")
            df_brw_global["仕込量(kg)"] = pd.to_numeric(df_brw_global["仕込量(kg)"], errors="coerce").fillna(0)
            pgr = st.radio("集計単位", ["月", "年"], horizontal=True, key="prod_an_gr")
            df_brw_global["時期"] = _period_labels(df_brw_global["仕込日_dt"], pgr)
            trend = df_brw_global.groupby("時期")["仕込量(kg)"].sum().reset_index().sort_values("時期")
            fig = go.Figure(go.Bar(x=trend["時期"], y=trend["仕込量(kg)"], marker_color="#0f766e"))
            fig.update_layout(title=f"{pgr}間生産推移 (kg)", xaxis_title=pgr, yaxis_title="総製造量", plot_bgcolor="#ffffff")
            st.plotly_chart(fig, use_container_width=True)
            topN = df_brw_global.groupby("品名")["仕込量(kg)"].sum().reset_index().sort_values("仕込量(kg)", ascending=True).tail(15)
            fig_bar = px.bar(topN, x="仕込量(kg)", y="品名", orientation='h', title="製造量 上位15品目", text="仕込量(kg)")
            fig_bar.update_traces(texttemplate="%{text:,.0f} kg", textposition="outside", marker_color="#0f766e")
            fig_bar.update_layout(height=max(380, 34 * len(topN)), plot_bgcolor="#ffffff", yaxis_title="")
            st.plotly_chart(fig_bar, use_container_width=True)
    else:  # 🧻 資材 消費分析（期間・月/年・金額・頻度）
        if not supply_logs: st.info("資材の入出庫ログがまだありません。")
        else:
            id_name_map_a = {s.get("資材ID"): s.get("資材名") for s in supplies}
            pb = _PriceBook()
            df_sl = pd.DataFrame(supply_logs)
            df_sl["資材名"] = df_sl["資材ID"].map(id_name_map_a)
            df_sl["数量"] = df_sl["数量"].apply(to_float)
            df_sl["日付_dt"] = pd.to_datetime(df_sl["登録日"], errors="coerce")
            df_sl = df_sl[df_sl["日付_dt"].notna() & (~df_sl["備考"].astype(str).str.contains("棚卸", na=False))].copy()
            c_a, c_b, c_c = st.columns([1.2, 1.2, 1.4])
            with c_a: s_start, s_end = period_select("sup_an", default="直近12ヶ月")
            kind_s = c_b.radio("対象", ["使用", "入荷", "両方"], horizontal=True, key="sup_an_kind")
            gran_s = c_c.radio("集計", ["月", "年", "週"], horizontal=True, key="sup_an_gran")
            df_f = df_sl[in_period(df_sl["登録日"], s_start, s_end)].copy()
            if kind_s != "両方": df_f = df_f[df_f["処理"] == kind_s]
            if df_f.empty: st.info("対象期間内の実績がありません。")
            else:
                df_f["時期"] = _period_labels(df_f["日付_dt"], gran_s)
                df_f["金額"] = [q * (pb.get(n, norm_date_str(d), True)[0] or 0.0) for n, d, q in zip(df_f["資材名"], df_f["登録日"], df_f["数量"])]
                val_col = "金額" if st.radio("グラフ・集計項目", ["💴 金額(円)", "📦 数量"], horizontal=True, key="sup_an_val").startswith("💴") else "数量"
                monthly_s = df_f.groupby(["時期", "資材名"])[val_col].sum().reset_index()
                fig_ms = px.bar(monthly_s, x="時期", y=val_col, color="資材名", title=f"資材別 {gran_s}間 {val_col}", barmode="stack")
                fig_ms.update_xaxes(type="category"); fig_ms.update_layout(plot_bgcolor="#ffffff")
                st.plotly_chart(fig_ms, use_container_width=True)
                days_span_s = max(1, ((s_end or df_f["日付_dt"].max().date()) - (s_start or df_f["日付_dt"].min().date())).days + 1)
                summary_s = df_f.groupby("資材名").agg(合計数量=("数量", "sum"), 金額円=("金額", "sum"), 回数=("数量", "count"), 直近=("登録日", "max")).reset_index()
                summary_s["1日あたり平均"] = (summary_s["合計数量"] / days_span_s).round(2)
                summary_s = summary_s.sort_values("金額円", ascending=False)
                st.dataframe(fmt_df_numeric(summary_s.round(2), ["合計数量", "金額円", "1日あたり平均"]), use_container_width=True, hide_index=True)
                download_buttons({"資材サマリー": summary_s, "明細": df_f.drop(columns=["日付_dt"])}, f"資材分析_{today_jst()}", "sup_an_dl")

# ════════════════════════════════════════════════════════════════
#  ⚙️ マスタ設定（全原料・こんにゃく粉・全資材の単価を一括設定）
# ════════════════════════════════════════════════════════════════
elif page == "⚙️ マスタ設定":
    page_header("⚙️ マスターデータ管理（全原料・全資材の単価一括設定対応）")
    t1, t2, t3, t4, t5, t6 = st.tabs(["⚗️ 原料・こんにゃく粉（単価一括）", "🏢 担当者", "🧪 レシピ・石灰", "📦 資材（単価一括）", "🏷️ グレード", "📇 発注先（メーカー別単価）"])

    with t1:
        sec_title("🥦 原料・こんにゃく粉マスタ ＆ 標準単価の一括設定")
        m_names_only = sorted_materials()
        rows_m, unset_m = [], []
        for idx, m in enumerate(m_names_only, 1):
            pt, wt = parse_op_data(order_points.get(m, 0.0))
            pr, u = get_mat_master_price(m)
            if pr <= 0: unset_m.append(m)
            rows_m.append({"表示順": idx, "原料名": m, "区分": "こんにゃく粉" if is_konjac_material(m) else "原料",
                           "発注点(袋)": int(pt), "1袋重量(kg)": int(wt), "標準単価(円)": float(pr), "単価単位": u if u in ("袋", "kg") else "袋"})
        if unset_m:
            alert_box(f"💴 単価未設定の原料・こんにゃく粉：{len(unset_m)}/{len(m_names_only)}品目（" + "、".join(unset_m[:10]) + ("…" if len(unset_m) > 10 else "") + "）", "warn")
        elif m_names_only:
            alert_box(f"✅ 全 {len(m_names_only)} 品目の原料・こんにゃく粉に標準単価が設定済みです。", "ok")
        hint("💡「袋」単価は1袋重量(kg)で自動換算して円/kgで計算します。「kg」単価はそのまま円/kgで使います。メーカー別に単価が違う場合は「📇 発注先」タブで上書きできます。")
        df_m = pd.DataFrame(rows_m, columns=["表示順", "原料名", "区分", "発注点(袋)", "1袋重量(kg)", "標準単価(円)", "単価単位"])
        ed_m = st.data_editor(df_m, num_rows="dynamic", use_container_width=True, hide_index=True, key="mat_bulk_editor",
                              column_config={"表示順": st.column_config.NumberColumn("表示順", step=1, min_value=0),
                                             "原料名": st.column_config.TextColumn("原料名(必須)", required=True),
                                             "区分": st.column_config.TextColumn("区分", disabled=True),
                                             "発注点(袋)": st.column_config.NumberColumn("発注点(袋)", min_value=0, step=1),
                                             "1袋重量(kg)": st.column_config.NumberColumn("1袋重量(kg)", min_value=1, step=1),
                                             "標準単価(円)": st.column_config.NumberColumn("💴 標準単価(円)", min_value=0.0, format="%.2f"),
                                             "単価単位": st.column_config.SelectboxColumn("単価単位", options=["袋", "kg"])})
        mat_del_ok = st.checkbox("在庫が残っている原料の削除を許可する（必要な場合のみチェック）", key="mat_del_ok")
        if st.button("💾 原料マスタ・単価を一括保存", type="primary", use_container_width=True):
            clean = ed_m.copy(); clean["原料名"] = clean["原料名"].astype(str).str.strip()
            clean = clean[(clean["原料名"] != "") & (clean["原料名"].str.lower() != "nan")]
            clean["表示順"] = pd.to_numeric(clean["表示順"], errors="coerce").fillna(9999)
            clean = clean.sort_values(["表示順", "原料名"], kind="stable")
            removed = [m for m in m_names_only if m not in set(clean["原料名"])]
            in_use = [m for m in removed if type_totals_kg.get(m, 0.0) > 0]
            if in_use and not mat_del_ok:
                st.error(f"在庫が残っている原料が削除されようとしています：{'、'.join(in_use)}。"); st.stop()
            new_op = {k: v for k, v in order_points.items() if not k.startswith("__HIDDEN_LOTS_")}
            for _, r in clean.iterrows():
                nm = r["原料名"]
                pt = int(to_float(r["発注点(袋)"], 0))
                wt = max(1, int(to_float(r["1袋重量(kg)"], 20)))
                pr = max(0.0, to_float(r["標準単価(円)"], 0.0))
                un = str(r["単価単位"]).strip() if str(r["単価単位"]).strip() in ("袋", "kg") else "袋"
                new_op[nm] = f"発注点:{pt}袋, 重量:{wt}kg"
                new_op[f"__MAT_PRICE_{nm}__"] = json.dumps({"price": pr, "unit": un}, ensure_ascii=False)
            sheets.save_materials(clean["原料名"].tolist())
            sheets.save_order_points(new_op)
            done(f"{len(clean)}件の原料マスタ・単価を保存しました。")

        if m_names_only:
            sec_title("🔧 選択した原料の詳細設定（優先ロット・画像）")
            sel_m = st.selectbox("詳細を設定する原料", m_names_only)
            if sel_m:
                active_lots = get_active_lots_from_master(order_points, sel_m)
                hist_lots = list(dict.fromkeys([v["ロットNo"] for v in inventory_data.values() if v["原料種別"] == sel_m and v["現在庫(袋)"] > 0] + active_lots))
                with st.form("mat_detail_form"):
                    new_active_lots = st.multiselect("製造で使用する優先ロット", hist_lots, default=[x for x in active_lots if x in hist_lots])
                    uploaded_file = st.file_uploader("📷 画像 (任意)", type=["jpg", "png", "jpeg"])
                    if st.form_submit_button("💾 詳細設定を保存する", type="primary"):
                        d = {k: v for k, v in order_points.items() if not k.startswith("__HIDDEN_LOTS_")}
                        d[f"__ACTIVE_LOTS_{sel_m}__"] = json.dumps(new_active_lots, ensure_ascii=False)
                        if uploaded_file and HAS_PIL:
                            img = Image.open(uploaded_file).convert("RGB"); img.thumbnail((120, 120)); buffered = BytesIO(); img.save(buffered, format="JPEG", quality=70)
                            d[f"__IMAGE_{sel_m}__"] = f"data:image/jpeg;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"
                        sheets.save_order_points(d)
                        done(f"{sel_m} の詳細設定を保存しました。")

    with t2:
        ed_u = st.data_editor(pd.DataFrame({"担当者名": pd.array(inspectors, dtype="string")}), num_rows="dynamic", use_container_width=True)
        if st.button("💾 担当者保存", type="primary"):
            sheets.save_inspectors([str(x).strip() for x in ed_u["担当者名"].tolist() if x is not None and str(x).strip() and str(x).strip().lower() != "nan"])
            done("保存しました。")

    with t3:
        st.markdown("### 🕒 レシピ変更履歴")
        with st.expander("📝 履歴を確認する"):
            if recipe_logs:
                _rrows = [l for l in recipe_logs if str(l.get("処理", "")) not in ("製造修正", "製造取消", "設定")]
                if _rrows:
                    df_rlog = pd.DataFrame(_rrows)
                    if "変更日時" in df_rlog.columns: df_rlog = df_rlog.sort_values("変更日時", ascending=False)
                    st.dataframe(df_rlog, use_container_width=True, hide_index=True)
                else: st.info("変更履歴はありません。")
            else: st.info("変更履歴はありません。")

        recipe_kind = st.radio("レシピ種別を選択", ["🍽️ 通常レシピ（仕込み配合）", "🌶️ 調味料レシピ（希釈）"], horizontal=True)
        op_recipe = render_operator_selector("recipe_op")
        if "通常" in recipe_kind:
            sec_title("🍽️ 通常レシピの編集")
            normal_recipes = [r for r in recipes_raw if r.get("大カテゴリ") != "調味料"]; MAX_ING = 8
            rows = []
            for r in normal_recipes:
                row = {"品名": r.get("品名", ""), "大カテゴリ": r.get("大カテゴリ", "プラント"), "中カテゴリ": r.get("中カテゴリ", "黒")}
                items = safe_parse_recipe(r.get("配合JSON"))
                for i in range(MAX_ING):
                    row[f"原料{i+1}"] = items[i]["原料名"] if i < len(items) else None
                    row[f"比率{i+1}(%)"] = float(items[i]["比率"]) if i < len(items) else 0.0
                rows.append(row)
            col_cfg = {"品名": st.column_config.TextColumn("製品名(必須)", required=True),
                       "大カテゴリ": st.column_config.SelectboxColumn("大カテゴリ", options=["プラント", "OKM", "手詰め"]),
                       "中カテゴリ": st.column_config.SelectboxColumn("中カテゴリ", options=["白", "黒", "耐冷", "ショクカイ", "めん", "その他"])}
            mat_opts = sorted_materials() + ["水"]
            for i in range(MAX_ING):
                col_cfg[f"原料{i+1}"] = st.column_config.SelectboxColumn(f"原料{i+1}", options=mat_opts)
                col_cfg[f"比率{i+1}(%)"] = st.column_config.NumberColumn(f"比率{i+1}(%)", min_value=0.0, format="%.2f")
            edited_df = st.data_editor(pd.DataFrame(rows), num_rows="dynamic", use_container_width=True, column_config=col_cfg, key="recipe_editor")
            del_ok_n = st.checkbox("レシピの削除を伴う変更を許可する", key="recipe_del_ok_n")
            if st.button("💾 通常レシピを保存し履歴を記録", type="primary", use_container_width=True):
                new_recipes, changes = [], []; orig_dict = {r["品名"]: r.get("配合JSON", "") for r in normal_recipes}
                for _, row in edited_df.iterrows():
                    pname = str(row.get("品名", "")).strip()
                    if not pname or pname.lower() == "nan": continue
                    items = [f"{str(row.get(f'原料{i+1}')).strip()}:{float(row.get(f'比率{i+1}(%)', 0) or 0)}%" for i in range(MAX_ING) if str(row.get(f"原料{i+1}", "")).strip() not in ("", "None", "nan") and float(row.get(f"比率{i+1}(%)", 0) or 0) > 0]
                    new_json = ", ".join(items)
                    new_recipes.append({"品名": pname, "大カテゴリ": row.get("大カテゴリ", "プラント"), "中カテゴリ": row.get("中カテゴリ", "黒"), "配合JSON": new_json})
                    if pname not in orig_dict: changes.append(f"【新規追加】{pname} ({new_json})")
                    elif sorted(_recipe_items(orig_dict[pname])) != sorted(_recipe_items(new_json)): changes.append(f"【変更】{pname} ({_recipe_text(orig_dict[pname])} → {new_json})")
                for old_name in orig_dict:
                    if old_name not in [r["品名"] for r in new_recipes]: changes.append(f"【削除】{old_name}")
                if not changes: st.info("変更はありませんでした。")
                elif any("【削除】" in c for c in changes) and not del_ok_n: st.error("レシピ削除を許可するチェックを入れてください。")
                else:
                    sheets.save_recipes([r for r in recipes_raw if r.get("大カテゴリ") == "調味料"] + new_recipes)
                    append_recipe_changes(changes, op_recipe)
                    done(f"{len(changes)}件の変更を保存しました。")
        else:
            sec_title("🌶️ 調味料レシピ（希釈）の編集")
            seasoning_recipes = [r for r in recipes_raw if r.get("大カテゴリ") == "調味料"]; MAX_S_ING = 5
            rows_s = []
            for r in seasoning_recipes:
                row = {"品名": r.get("品名", "")}; items = safe_parse_seasoning_recipe(r.get("配合JSON"))
                for i in range(MAX_S_ING):
                    row[f"原料{i+1}"] = items[i]["原料名"] if i < len(items) else None
                    row[f"希釈倍率{i+1}"] = float(items[i]["希釈倍率"]) if i < len(items) else 0.0
                rows_s.append(row)
            col_cfg_s = {"品名": st.column_config.TextColumn("調味料名(必須)", required=True)}
            for i in range(MAX_S_ING):
                col_cfg_s[f"原料{i+1}"] = st.column_config.SelectboxColumn(f"原料{i+1}", options=sorted_materials())
                col_cfg_s[f"希釈倍率{i+1}"] = st.column_config.NumberColumn(f"希釈倍率{i+1}", min_value=0.0, format="%.2f")
            edited_df_s = st.data_editor(pd.DataFrame(rows_s), num_rows="dynamic", use_container_width=True, column_config=col_cfg_s, key="season_editor")
            del_ok_s = st.checkbox("調味料レシピの削除を伴う変更を許可する", key="recipe_del_ok_s")
            if st.button("💾 調味料レシピを保存し履歴を記録", type="primary", use_container_width=True):
                new_s_recipes, changes_s = [], []; orig_s_dict = {r["品名"]: r.get("配合JSON", "") for r in seasoning_recipes}
                for _, row in edited_df_s.iterrows():
                    pname = str(row.get("品名", "")).strip()
                    if not pname or pname.lower() == "nan": continue
                    items = [f"{str(row.get(f'原料{i+1}')).strip()}:{float(row.get(f'希釈倍率{i+1}', 0) or 0)}倍" for i in range(MAX_S_ING) if str(row.get(f"原料{i+1}", "")).strip() not in ("", "None", "nan") and float(row.get(f"希釈倍率{i+1}", 0) or 0) > 0]
                    new_json = ", ".join(items)
                    new_s_recipes.append({"品名": pname, "大カテゴリ": "調味料", "中カテゴリ": "希釈", "配合JSON": new_json})
                    if pname not in orig_s_dict: changes_s.append(f"【新規追加】{pname} ({new_json})")
                    elif sorted(_recipe_items(orig_s_dict[pname])) != sorted(_recipe_items(new_json)): changes_s.append(f"【変更】{pname} ({_recipe_text(orig_s_dict[pname], '倍')} → {new_json})")
                for old_name in orig_s_dict:
                    if old_name not in [r["品名"] for r in new_s_recipes]: changes_s.append(f"【削除】{old_name}")
                if not changes_s: st.info("変更はありませんでした。")
                elif any("【削除】" in c for c in changes_s) and not del_ok_s: st.error("削除を許可するチェックを入れてください。")
                else:
                    sheets.save_recipes([r for r in recipes_raw if r.get("大カテゴリ") != "調味料"] + new_s_recipes)
                    append_recipe_changes(changes_s, op_recipe)
                    done(f"{len(changes_s)}件の変更を保存しました。")

        sec_title("🌡️ 石灰の季節増量・調整ルール設定")
        _dc_l = parse_lime_config(order_points)
        lime_rows = [{"対象製品": "(全体デフォルト)", "開始月": int(_dc_l.get("start_month", 6)), "終了月": int(_dc_l.get("end_month", 9)), "増量割合(%)": float(_dc_l.get("add_ratio", 0.01)) * 100, "理由": _dc_l.get("reason", "夏場の高温対策")}]
        p_names = sorted([r.get("品名") for r in recipes_raw if r.get("大カテゴリ") != "調味料" and r.get("品名")])
        for p in p_names:
            if f"__LIME_CONFIG_{p}__" in order_points:
                cfg = parse_lime_config(order_points, product_name=p)
                lime_rows.append({"対象製品": p, "開始月": int(cfg.get("start_month", 6)), "終了月": int(cfg.get("end_month", 9)), "増量割合(%)": float(cfg.get("add_ratio", 0.01)) * 100, "理由": cfg.get("reason", "個別設定")})
        ed_lime = st.data_editor(pd.DataFrame(lime_rows), num_rows="dynamic", use_container_width=True, column_config={
            "対象製品": st.column_config.SelectboxColumn("対象製品", options=["(全体デフォルト)"] + p_names, required=True),
            "開始月": st.column_config.NumberColumn("開始月", min_value=1, max_value=12, step=1, required=True),
            "終了月": st.column_config.NumberColumn("終了月", min_value=1, max_value=12, step=1, required=True),
            "増量割合(%)": st.column_config.NumberColumn("増量割合(%)", min_value=0.0, step=0.1, required=True)})
        if st.button("💾 石灰ルールを保存", type="primary"):
            new_dict = {k: v for k, v in order_points.items() if not k.startswith("__LIME_CONFIG")}
            for _, r in ed_lime.iterrows():
                tgt = str(r.get("対象製品", "")).strip()
                if tgt and tgt.lower() != "nan":
                    new_dict["__LIME_CONFIG__" if tgt == "(全体デフォルト)" else f"__LIME_CONFIG_{tgt}__"] = f"開始:{int(r.get('開始月', 6))}月, 終了:{int(r.get('終了月', 9))}月, 割合:{float(r.get('増量割合(%)', 1.0)) / 100.0}, 理由:{str(r.get('理由', '夏場対策'))}"
            sheets.save_order_points(new_dict); done("更新しました。")

    with t4:
        sec_title("📦 資材マスタ ＆ 単価の一括設定")
        sup_rows, unset_s = [], []
        for s in sorted_supplies():
            pr, un = get_sup_master_price(s)
            if pr <= 0: unset_s.append(str(s.get("資材名", "")))
            sup_rows.append({"資材ID": s.get("資材ID", ""), "表示順": to_float(s.get("表示順", ""), default=None) if str(s.get("表示順", "")).strip() != "" else None,
                             "資材名": s.get("資材名", ""), "カテゴリ": s.get("カテゴリ", ""),
                             "発注点": to_float(s.get("発注点", 10)), "初期在庫": to_float(s.get("初期在庫", 0)),
                             "単価(円)": float(pr), "単位": un if un in PRICE_UNITS else "個"})
        if unset_s:
            alert_box(f"💴 単価未設定の資材：{len(unset_s)}/{len(sup_rows)}品目（" + "、".join(unset_s[:10]) + ("…" if len(unset_s) > 10 else "") + "）", "warn")
        elif sup_rows:
            alert_box(f"✅ 全 {len(sup_rows)} 品目の資材に単価が設定済みです。", "ok")
        df_sup = pd.DataFrame(sup_rows, columns=["資材ID", "表示順", "資材名", "カテゴリ", "発注点", "初期在庫", "単価(円)", "単位"])
        ed_sup = st.data_editor(df_sup, num_rows="dynamic", use_container_width=True, hide_index=True, key="supply_master_editor",
                                column_config={"資材ID": st.column_config.TextColumn("資材ID", disabled=True),
                                               "表示順": st.column_config.NumberColumn("表示順", step=1, min_value=0),
                                               "資材名": st.column_config.TextColumn("資材名(必須)", required=True),
                                               "カテゴリ": st.column_config.TextColumn("カテゴリ(例: 包材)"),
                                               "発注点": st.column_config.NumberColumn("発注点", min_value=0.0, step=1.0),
                                               "初期在庫": st.column_config.NumberColumn("初期在庫", min_value=0.0, step=1.0),
                                               "単価(円)": st.column_config.NumberColumn("💴 単価(円)", min_value=0.0, format="%.2f"),
                                               "単位": st.column_config.SelectboxColumn("単位", options=PRICE_UNITS)})
        if st.button("💾 資材マスタ・単価を一括保存", type="primary", use_container_width=True, key="save_supply_master"):
            id_to_orig = {s.get("資材ID"): s for s in supplies}
            new_supplies, new_op = [], dict(order_points)
            for _, row in ed_sup.iterrows():
                name = str(row.get("資材名", "")).strip()
                if not name or name.lower() == "nan": continue
                sid = str(row.get("資材ID", "")).strip()
                orig = id_to_orig.get(sid) if sid and sid.lower() != "nan" else None
                rec = dict(orig) if orig else {"資材ID": f"SUP-{now_jst().strftime('%Y%m%d%H%M%S%f')}", "画像URL": "", "登録日": str(today_jst())}
                pr = max(0.0, to_float(row.get("単価(円)", 0.0)))
                un = str(row.get("単位", "個")).strip() or "個"
                rec["資材名"] = name; rec["カテゴリ"] = str(row.get("カテゴリ", "") or "").strip()
                rec["発注点"] = to_float(row.get("発注点", 10)); rec["初期在庫"] = to_float(row.get("初期在庫", 0))
                rec["単価"] = pr; rec["単位"] = un
                order_val = row.get("表示順", None)
                rec["表示順"] = to_float(order_val) if str(order_val).strip() not in ("", "None", "nan") else ""
                new_supplies.append(rec)
                new_op[f"__SUPPLY_PRICE_{rec['資材ID']}__"] = json.dumps({"price": pr, "unit": un}, ensure_ascii=False)
            sheets.save_supplies(new_supplies)
            sheets.save_order_points(new_op)
            done(f"{len(new_supplies)}件の資材マスタ・単価を保存しました。")
        if supplies:
            sec_title("🖼️ 資材の画像を更新")
            sup_by_name = {s.get("資材名"): s for s in sorted_supplies()}
            sel_sup_name = st.selectbox("画像を設定する資材", list(sup_by_name.keys()))
            up_img = st.file_uploader("📷 新しい画像", type=["jpg", "png", "jpeg"], key="sup_img_upl")
            if st.button("💾 画像を保存", key="save_sup_img"):
                if up_img and HAS_PIL:
                    img = Image.open(up_img).convert("RGB"); img.thumbnail((120, 120)); buffered = BytesIO(); img.save(buffered, format="JPEG", quality=70)
                    img_str = f"data:image/jpeg;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"
                    cur_sup = [dict(s) for s in supplies]
                    for s in cur_sup:
                        if s.get("資材名") == sel_sup_name: s["画像URL"] = img_str
                    sheets.save_supplies(cur_sup); done("画像を更新しました。")
                else: st.error("画像ファイルを選択してください。")

    with t5:
        sec_title("🏷️ こんにゃく粉 グレードマスタ")
        ed_grade = st.data_editor(pd.DataFrame({"グレード名": pd.array(parse_grade_list(order_points), dtype="string")}), num_rows="dynamic", use_container_width=True)
        if st.button("💾 グレードマスタ保存", type="primary"):
            save_grade_list(order_points, [str(x).strip() for x in ed_grade["グレード名"].tolist() if x is not None and str(x).strip() and str(x).strip().lower() != "nan"])
            done("保存しました。")

    with t6:
        sec_title("📇 発注先マスタ（発注品目・メーカー・担当者名・連絡先・メーカー別単価）")
        render_vendor_master_editor()

# ════════════════════════════════════════════════════════════════
#  🛟 バックアップ・復旧
# ════════════════════════════════════════════════════════════════
elif page == "🛟 バックアップ・復旧":
    page_header("🛟 バックアップ・復旧", "データのバックアップと、配合マスタの復旧ができます。")
    render_backup_restore()
