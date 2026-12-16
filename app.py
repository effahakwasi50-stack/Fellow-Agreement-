import base64
import csv
import html
import inspect
import json
import io
import os
import re
import sqlite3
import zipfile
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import streamlit as st
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw
from streamlit_drawable_canvas import st_canvas

# ==============================================================================
# Configuration Constants
# ==============================================================================


def _secret(name: str, default: str = "") -> str:
    """Read from Streamlit secrets, falling back to environment variables."""
    try:
        return str(st.secrets[name]).strip()
    except Exception:
        return os.environ.get(name, default).strip()


# Google Sheets backend (via the Apps Script web app). If APPS_SCRIPT_URL is empty,
# the app falls back to the local SQLite file (which Streamlit may wipe on restart).
SHEETS_URL = _secret("APPS_SCRIPT_URL")
SHEETS_PIN = _secret("APPS_SCRIPT_PIN")
# Registration closes at this moment. Ghana time = GMT = UTC.
# To extend or reopen registration, change this date and redeploy.
REGISTRATION_DEADLINE = datetime(2026, 12, 16, 23, 59, tzinfo=timezone.utc)
DEADLINE_TEXT = "16 December 2026 at 11:59 PM GMT"


def registration_closed() -> bool:
    return datetime.now(timezone.utc) >= REGISTRATION_DEADLINE


DB_PATH = "republic_hall_records.db"
LOGO_CANDIDATES = [
    "public/assets/aistudio/logo.jpg_982440ba.png",
    "logo.png",
]

FELLOWS_SEED: List[str] = [
    "Dr. Yaw Nsiah-Peprah",
    "Prof. Yaw Adubofour Tuffour",
    "Prof. J. B. Hayfron-Acquah",
    "Prof. Emmanuel Acheampong",
    "Prof. William G. Akanwariwiak",
    "Mr. Joseph Appiah Nkrumah",
    "Rev. Emmanuel Offei Akrofi",
    "Prof. Prince Yaw Andoh",
    "Prof. Aboagye Menyeh",
    "Prof. Francis Boakye",
    "Prof. Kari’kacha Seid’ ou",
    "Prof. Kweku Bedu-Addo",
    "Prof. Matthew Glover Addo",
    "Prof. Eric K. K. Abavare",
    "Mr. M. Agyemang-Yeboah",
    "Mr. Owusu Ansah Debrah Esq.",
    "Prof. Francis Kofi Ampong",
    "Rev Stephen Akyeampong",
    "Prof. Ebenezer J. D. Belford",
    "Mr. Thomas Adjei-Gyapong",
    "Dr. (Mrs) Akua A Badu Sampene",
    "Mr. Mark Owusu Yeboah",
    "Prof. Victor Owusu",
    "Mr. Felix Annor Anim",
    "Mr. Kwame Opoku Bonsu",
    "Mr. Michael Adashie",
    "Dr. Justice Owusu-Ansah",
    "Prof. Robert Aidoo",
    "Prof. Vivian Etsiapa Boamah",
    "Prof. Divine Kwaku Ahadzie",
    "Mr. Anthony Adjapong",
    "Dr. Michael K. Adjaloo",
    "Mr. Michael Sakyi Boateng Esq",
    "Prof. Ray Bright Voegborlo",
    "Prof. Joseph A. Ackora-Prah",
    "Prof. Akwasi Acheampong",
    "Prof. Akwasi A. Aning",
    "Dr. Divine Odame Appiah",
    "Mr. Charles Agyei Osei",
    "Dr. Emmanuel Kofi Gavu Ing",
    "Mr. Eric Anane-Antwi",
    "Dr. Kwabena Afriyie Poku",
    "Mr. Isaac J. Arthur",
    "Prof. Felix Apiribu",
    "Dr. Philemon Adolwine Amooba",
    "Mr. Joseph Asamoah-Gyawu",
    "Prof. Eric Fosu Oteng-Abayie",
    "Prof. Mercy Badu (Mrs.)",
    "Prof. Eric Boakye-Gyasi",
    "Dr. Linda, A-A Bedu-Addo",
    "Prof. Joseph Kwaku Kidido",
    "Prof. Faustina D. Wireko- Manu",
    "Dr. Felix Obeng Boateng",
    "Prof. Joseph Atawalna",
    "Prof. Otchere Addai-Mensah",
    "Dr. Max E. Annani-Akollor",
    "Prof. Daniel Atuah Obeng",
    "Dr. Paul Okyere",
    "Prof. David Asamoah",
    "Prof. Ahmed Agyapong",
    "Prof. Abdul Samed Muntaka",
    "Miss Akua Afriyie Addae",
    "Mrs. Emelia Oteng-Seifah",
    "Prof. Foster Frempong",
    "Mr. Christopher Addo",
    "Prof. Twum Frimpong",
    "Dr. Kafui Kwesi Agyeman",
    "Prof. Emmanuel K Nakua",
    "Dr. Mrs. Yaa Asantewaa Osei",
    "Prof. Patrick William Narkwa",
    "Dr. Dorothy A.Y Agyapong",
    "Prof. John Boulard Forkuor",
    "Mr. Collins Abaitey",
    "Mrs. Juliet Op-Asare Ansah",
    "Mr. Godwin Boakye Antwi",
    "Prof. De-Graft Owusu Manu",
    "Dr. Samuel Asante Gyamerah",
    "Mr. Stephen Mondi Awoogo",
    "Dr. Nat Owusu - Prempeh",
    "Dr. Ishmael Takyi",
    "Mr. Kwame Adu-Gyamfi",
    "Dr. Christiana Subaar",
    "Dr. Fredrick Asenso Wireko",
    "Dr. Kofi Boamah Mensah",
    "Dr. Kwame Atta Gyamfi",
    "Dr.. Dorcas Ohui Owusu Mrs.",
    "Dr. Paul Owusu Takyi",
    "Prof. Joseph Attakorah",
    "Mr. Cyril Etornam Adala",
    "Dr. John-Paul Safunu Banchani",
    "Dr. Eric Kwame Simpeh",
    "Dr. Joshua K. K. Asamoah",
    "Dr. Joana ASerwa Ameyaw",
    "Dr. Linda Amoako Banning",
    "Dr. Stephen Adjei",
    "Dr. Lord J. J. Gowans",
    "Prof. Dominic De-Graft Arthur",
    "Prof. Adwoa B BoamaMensah",
    "Dr. Brenda Abena Ampah",
    "Mr. Eric Aboagye Da-costa",
    "Dr. Alexander Boakye Marful",
    "Prof. Linda Batsa Debrah (Mrs",
    "Prof. Nana Kena Frempong",
    "Dr. George Awiakye-Marfo",
    "Dr. Michael Owusu",
    "Dr. Adjo Daiki Apodey Kisser",
    "Mrs. Grace Dari Joronireh",
    "Dr. Daniel Nkansah",
    "Dr. Joseph Appiah-Kubi",
    "Dr. Antoinette Simpah Anim-Jnr",
    "Dr. Theresa Appiah Agana",
    "Dr. Kwame Oteng Gyasi",
    "Prof. Francis Aboagye",
    "Dr. Jubin Kwaku Osei-Mensah",
    "Dr. Prince Odame",
    "Dr. Samuel Boahen",
    "Mr. Albert Buondau",
    "Dr (Mrs) Olivia Christos",
    "Prof Benjamin Afotey",
    "Dr David Azanu",
    "Dr. Lawrence Opoku Boampong",
    "Dr Stella Afi Makafui Yegblemenawo",
    "Dr Emmanuel Banahene Owusu",
    "Dr Mrs Wilhemina Adoma Pels",
]


# ==============================================================================
# Database Helpers
# ==============================================================================
def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fellows_directory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL UNIQUE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                staff_id TEXT NOT NULL,
                signature_image BLOB NOT NULL,
                timestamp TEXT NOT NULL
            )
            """
        )
        # Always make sure every name in FELLOWS_SEED is in the directory,
        # so the directory always matches the list in the code after a restart.
        conn.executemany(
            "INSERT OR IGNORE INTO fellows_directory (full_name) VALUES (?)",
            [(name,) for name in FELLOWS_SEED],
        )
        # ...and remove any name that is no longer in FELLOWS_SEED.
        placeholders = ",".join("?" for _ in FELLOWS_SEED)
        conn.execute(
            f"DELETE FROM fellows_directory WHERE full_name NOT IN ({placeholders})",
            FELLOWS_SEED,
        )
        conn.commit()


def fetch_fellows() -> List[Tuple[int, str]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, full_name FROM fellows_directory ORDER BY id ASC"
        ).fetchall()
    return [(int(r["id"]), str(r["full_name"])) for r in rows]


def add_fellow(full_name: str) -> bool:
    cleaned = full_name.strip()
    if not cleaned:
        return False
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO fellows_directory (full_name) VALUES (?)",
            (cleaned,),
        )
        conn.commit()
        return cur.rowcount > 0


def remove_fellow(fellow_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM fellows_directory WHERE id = ?", (fellow_id,))
        conn.commit()


def parse_uploaded_fellows(uploaded_bytes: bytes, filename: str) -> List[str]:
    text = uploaded_bytes.decode("utf-8-sig", errors="replace")
    names: List[str] = []
    if filename.lower().endswith(".csv"):
        reader = csv.reader(io.StringIO(text))
        for idx, row in enumerate(reader):
            if not row:
                continue
            candidate = row[0].strip()
            if idx == 0 and candidate.lower() in {"full_name", "fullname", "name", "fellow", "fellow_name"}:
                continue
            if candidate:
                names.append(candidate)
    else:
        for line in text.splitlines():
            candidate = line.strip()
            if candidate:
                names.append(candidate)
    # Deduplicate while preserving order
    seen = set()
    unique_names: List[str] = []
    for name in names:
        if name not in seen:
            seen.add(name)
            unique_names.append(name)
    return unique_names


def update_fellows_from_list(names: List[str], replace_existing: bool) -> int:
    with get_connection() as conn:
        if replace_existing:
            conn.execute("DELETE FROM fellows_directory")
        inserted = 0
        for name in names:
            cur = conn.execute(
                "INSERT OR IGNORE INTO fellows_directory (full_name) VALUES (?)",
                (name,),
            )
            inserted += cur.rowcount
        conn.commit()
    return inserted


def _db_save_submission(full_name: str, staff_id: str, signature_png: bytes, timestamp: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO submissions (full_name, staff_id, signature_image, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (full_name, staff_id, signature_png, timestamp),
        )
        conn.commit()
        return int(cur.lastrowid)


def delete_submission(record_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM submissions WHERE id = ?", (record_id,))
        conn.commit()


def reset_submissions() -> None:
    """Delete every registration and restart numbering from 1."""
    with get_connection() as conn:
        conn.execute("DELETE FROM submissions")
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'submissions'")
        conn.commit()


def _db_fetch_registered_list() -> List[dict]:
    """Public list: name + time only (no Staff ID, no signature)."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, full_name, timestamp FROM submissions ORDER BY id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def _db_fetch_submissions() -> List[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, full_name, staff_id, signature_image, timestamp
            FROM submissions
            ORDER BY id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------------------
# Google Sheets storage (permanent) - used when APPS_SCRIPT_URL is configured
# ------------------------------------------------------------------------------
def _sheets_get(params: dict) -> dict:
    resp = requests.get(SHEETS_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(str(data.get("error", "server error")))
    return data


def _sheets_post(payload: dict) -> dict:
    resp = requests.post(
        SHEETS_URL,
        data=json.dumps(payload),
        headers={"Content-Type": "text/plain;charset=utf-8"},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(str(data.get("error", "server error")))
    return data


def _shrink_signature_b64(png_bytes: bytes, limit: int = 40000) -> str:
    """Return the signature as a base64 data URL that fits in one Google Sheets cell."""
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    scale = 1.0
    while True:
        work = img if scale == 1.0 else img.resize(
            (max(int(img.width * scale), 60), max(int(img.height * scale), 20))
        )
        buf = io.BytesIO()
        work.quantize(colors=16).save(buf, format="PNG", optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        if len(encoded) <= limit or scale < 0.3:
            return "data:image/png;base64," + encoded
        scale *= 0.8


@st.cache_data(ttl=15, show_spinner=False)
def _remote_list() -> List[dict]:
    rows = _sheets_get({"action": "list"})["rows"]
    return [
        {"id": i, "full_name": str(r.get("name", "")), "timestamp": str(r.get("timestamp", ""))}
        for i, r in enumerate(rows, start=1)
    ]


def save_submission(full_name: str, staff_id: str, signature_png: bytes, timestamp: str) -> int:
    if SHEETS_URL:
        _sheets_post(
            {
                "action": "submit",
                "name": full_name,
                "staffId": staff_id,
                "timestamp": timestamp,
                "signature": _shrink_signature_b64(signature_png),
            }
        )
        _remote_list.clear()
        return 0
    return _db_save_submission(full_name, staff_id, signature_png, timestamp)


def dedupe_latest(records: List[dict]) -> List[dict]:
    """One entry per Fellow: if someone registered more than once, keep their latest registration."""
    latest: dict = {}
    for r in records:
        latest[r["full_name"]] = r
    return sorted(latest.values(), key=lambda r: r["id"])


def fetch_registered_list() -> List[dict]:
    if SHEETS_URL:
        return dedupe_latest(_remote_list())
    return dedupe_latest(_db_fetch_registered_list())


def is_already_registered(name: str) -> bool:
    """Fresh (uncached) check used right before saving, to block duplicates."""
    try:
        if SHEETS_URL:
            _remote_list.clear()
        return name in {r["full_name"] for r in fetch_registered_list()}
    except Exception:
        return False


def fetch_submissions() -> List[dict]:
    if not SHEETS_URL:
        return _db_fetch_submissions()
    rows = _sheets_get({"action": "full", "pin": SHEETS_PIN})["rows"]
    out: List[dict] = []
    for i, r in enumerate(rows, start=1):
        sig = str(r.get("signature", ""))
        b64 = sig.split(",", 1)[1] if "," in sig else sig
        try:
            png = base64.b64decode(b64)
        except Exception:
            png = b""
        out.append(
            {
                "id": i,
                "full_name": str(r.get("name", "")),
                "staff_id": str(r.get("staffId", "")),
                "signature_image": png,
                "timestamp": str(r.get("timestamp", "")),
            }
        )
    return out


# ==============================================================================
# Signature & Export Helpers
# ==============================================================================
def sanitize_filename_part(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip())
    return cleaned.strip("_") or "Record"


def _rasterize_fabric_paths(json_objects: list, width: int = 620, height: int = 190) -> Optional[bytes]:
    if not json_objects:
        return None
    img = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    drew_any = False

    for obj in json_objects:
        if not isinstance(obj, dict):
            continue
        path_cmds = obj.get("path")
        if not isinstance(path_cmds, list):
            continue
        stroke_w = max(int(round(float(obj.get("strokeWidth", 3)))), 2)
        stroke_color = (11, 31, 58)
        cur_x, cur_y = 0.0, 0.0
        points: List[Tuple[float, float]] = []

        for cmd in path_cmds:
            if not isinstance(cmd, (list, tuple)) or not cmd:
                continue
            op = cmd[0]
            if op == "M" and len(cmd) >= 3:
                if len(points) >= 2:
                    draw.line(points, fill=stroke_color, width=stroke_w, joint="curve")
                    drew_any = True
                cur_x, cur_y = float(cmd[1]), float(cmd[2])
                points = [(cur_x, cur_y)]
            elif op == "L" and len(cmd) >= 3:
                cur_x, cur_y = float(cmd[1]), float(cmd[2])
                points.append((cur_x, cur_y))
            elif op == "Q" and len(cmd) >= 5:
                cx, cy, ex, ey = float(cmd[1]), float(cmd[2]), float(cmd[3]), float(cmd[4])
                for step in range(1, 9):
                    t = step / 8.0
                    px = (1 - t) ** 2 * cur_x + 2 * (1 - t) * t * cx + t ** 2 * ex
                    py = (1 - t) ** 2 * cur_y + 2 * (1 - t) * t * cy + t ** 2 * ey
                    points.append((px, py))
                cur_x, cur_y = ex, ey

        if len(points) >= 2:
            draw.line(points, fill=stroke_color, width=stroke_w, joint="curve")
            drew_any = True
        elif len(points) == 1:
            px, py = points[0]
            r = max(stroke_w / 2.0, 1.5)
            draw.ellipse((px - r, py - r, px + r, py + r), fill=stroke_color)
            drew_any = True

    if not drew_any:
        return None
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def extract_signature_png(canvas_result) -> Optional[bytes]:
    if canvas_result is None:
        return None

    json_objects = []
    if getattr(canvas_result, "json_data", None):
        json_objects = canvas_result.json_data.get("objects", []) or []

    image_data = None
    try:
        image_data = canvas_result.image_data
    except Exception:
        image_data = None

    if image_data is not None:
        rgba = np.asarray(image_data, dtype=np.uint8)
        composited = None
        if rgba.ndim == 3 and rgba.shape[2] == 4:
            has_alpha_ink = bool(np.any(rgba[:, :, 3] > 0))
            if not json_objects and not has_alpha_ink:
                return None
            img = Image.fromarray(rgba)
            white_bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            composited = Image.alpha_composite(white_bg, img).convert("RGB")
        elif rgba.ndim == 3 and rgba.shape[2] == 3:
            composited = Image.fromarray(rgba)

        if composited is not None:
            arr = np.asarray(composited)
            if not np.all(arr >= 250):
                buf = io.BytesIO()
                composited.save(buf, format="PNG")
                return buf.getvalue()

    try:
        raw_bytes = getattr(canvas_result, "image_bytes", None)
        if raw_bytes:
            with Image.open(io.BytesIO(raw_bytes)) as raw_img:
                rgba_img = raw_img.convert("RGBA")
                white_bg = Image.new("RGBA", rgba_img.size, (255, 255, 255, 255))
                composited = Image.alpha_composite(white_bg, rgba_img).convert("RGB")
                if not np.all(np.asarray(composited) >= 250):
                    buf = io.BytesIO()
                    composited.save(buf, format="PNG")
                    return buf.getvalue()
    except Exception:
        pass

    return _rasterize_fabric_paths(json_objects)


def _shade_cell(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def build_word_list(records: List[dict], total_rows: int = 0) -> bytes:
    """Word document: table with Fellow Name | Staff ID Number | Electronic Signature.

    Registered Fellows come first; the table is then padded with empty rows up to
    total_rows so it can be printed and filled in by hand.
    """
    doc = Document()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("REPUBLIC HALL - FELLOW WELFARE")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(0x0B, 0x1F, 0x3A)

    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Inches(2.6), Inches(1.7), Inches(2.2)]

    header_pr = table.rows[0]._tr.get_or_add_trPr()
    header_flag = OxmlElement("w:tblHeader")
    header_flag.set(qn("w:val"), "true")
    header_pr.append(header_flag)

    for idx, label in enumerate(["Fellow Name", "Staff ID Number", "Electronic Signature"]):
        cell = table.rows[0].cells[idx]
        cell.width = widths[idx]
        _shade_cell(cell, "0B1F3A")
        para = cell.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = para.add_run(label)
        r.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    def _style_row(row_obj) -> None:
        row_obj.height = Inches(0.6)
        row_obj.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        tr_pr = row_obj._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        tr_pr.append(cant_split)
        for idx in range(3):
            row_obj.cells[idx].width = widths[idx]
            row_obj.cells[idx].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

    registered_rows = dedupe_latest(sorted(records, key=lambda r: r["id"]))
    for row in registered_rows:
        new_row = table.add_row()
        _style_row(new_row)
        cells = new_row.cells
        cells[0].paragraphs[0].add_run(str(row["full_name"]))
        cells[1].paragraphs[0].add_run(str(row["staff_id"]))
        sig_para = cells[2].paragraphs[0]
        sig_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        try:
            sig_para.add_run().add_picture(io.BytesIO(row["signature_image"]), width=Inches(1.7))
        except Exception:
            sig_para.add_run("(signature unavailable)")

    # Empty rows for hand-filling, so the table has one row per Fellow in total
    for _ in range(max(total_rows - len(registered_rows), 0)):
        _style_row(table.add_row())

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_backup_zip(records: List[dict]) -> bytes:
    zip_buf = io.BytesIO()
    df_rows = []
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for row in records:
            sig_filename = (
                f"signatures/sig_{row['id']:04d}_"
                f"{sanitize_filename_part(row['staff_id'])}_"
                f"{sanitize_filename_part(row['full_name'])}.png"
            )
            zf.writestr(sig_filename, row["signature_image"])
            df_rows.append(
                {
                    "id": row["id"],
                    "full_name": row["full_name"],
                    "staff_id": row["staff_id"],
                    "timestamp": row["timestamp"],
                    "signature_file": sig_filename,
                }
            )
        csv_text = pd.DataFrame(df_rows).to_csv(index=False)
        zf.writestr("submissions.csv", csv_text)
    zip_buf.seek(0)
    return zip_buf.getvalue()


# ==============================================================================
# Streamlit Page Setup & Styling
# ==============================================================================
st.set_page_config(
    page_title="Republic Hall - Fellow Agreement Portal",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_db()

st.markdown(
    """
    <style>
        .stApp {
            background-color: #F9F8F4;
        }
        [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] {
            display: none !important;
        }
        /* Hide the top-right toolbar (GitHub icon, Fork, Deploy, menu) */
        [data-testid="stToolbar"],
        [data-testid="stToolbarActions"],
        [data-testid="stAppDeployButton"],
        .stAppDeployButton,
        [data-testid="stMainMenu"],
        #MainMenu,
        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"],
        [class*="viewerBadge"],
        footer {
            display: none !important;
            visibility: hidden !important;
        }
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        .rh-banner {
            background: linear-gradient(135deg, #0B1F3A 0%, #132B4C 100%);
            border-bottom: 3px solid #C59B27;
            border-radius: 10px;
            padding: 1.5rem 1.75rem;
            color: #FFFFFF;
            margin-bottom: 1.5rem;
        }
        .rh-kicker {
            color: #E2C05B;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            margin-bottom: 0.3rem;
        }
        .rh-title {
            font-size: 1.9rem;
            font-weight: 700;
            margin: 0;
            color: #FFFFFF;
        }
        .rh-subtitle {
            color: #CBD5E1;
            font-size: 0.95rem;
            margin-top: 0.35rem;
            margin-bottom: 0;
        }
        .rh-done-box {
            background: #FFFFFF;
            border: 2px solid #22C55E;
            border-radius: 14px;
            padding: 2.5rem 1.5rem;
            margin: 1.25rem 0;
            text-align: center;
        }
        .rh-tick {
            width: 150px;
            height: 150px;
            line-height: 150px;
            margin: 0 auto 1.25rem auto;
            border-radius: 50%;
            background: #22C55E;
            color: #FFFFFF;
            font-size: 5.5rem;
            font-weight: 700;
            box-shadow: 0 8px 24px rgba(34, 197, 94, 0.35);
        }
        .rh-done-title {
            color: #15803D;
            font-size: 2rem;
            font-weight: 800;
            margin: 0;
        }
        .rh-done-name {
            color: #334155;
            font-size: 1.05rem;
            margin-top: 0.5rem;
            margin-bottom: 0;
        }
        div[data-testid="stDownloadButton"] > button {
            background-color: #0B1F3A;
            color: #FFFFFF;
            border: 1px solid #C59B27;
            font-weight: 700;
            width: 100%;
            padding: 0.65rem 1rem;
        }
        div[data-testid="stDownloadButton"] > button:hover {
            background-color: #132B4C;
            color: #E2C05B;
        }
        div[data-testid="stButton"] > button[kind="primary"] {
            background-color: #0B1F3A;
            border-color: #C59B27;
            color: #FFFFFF;
            font-weight: 700;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "canvas_reset_key" not in st.session_state:
    st.session_state.canvas_reset_key = 0
if "last_submission" not in st.session_state:
    st.session_state.last_submission = None


def start_new_agreement() -> None:
    """Callback: clear the finished screen and the form fields for the next Fellow."""
    st.session_state.last_submission = None
    st.session_state.canvas_reset_key += 1
    st.session_state.pop("fellow_select", None)
    st.session_state.pop("staff_id_input", None)


fellows_rows = fetch_fellows()


# ==============================================================================
# Header Banner
# ==============================================================================
logo_path = next((p for p in LOGO_CANDIDATES if os.path.exists(p)), None)
logo_html = ""
if logo_path:
    with open(logo_path, "rb") as img_file:
        b64_logo = base64.b64encode(img_file.read()).decode("ascii")
    logo_html = (
        f'<img src="data:image/png;base64,{b64_logo}" alt="Republic Hall Logo" '
        'style="width:74px; height:74px; border-radius:50%; background:#ffffff; '
        'padding:3px; border:2px solid #C59B27; object-fit:cover; flex-shrink:0;" />'
    )

st.markdown(
    f"""
    <div class="rh-banner" style="display:flex; align-items:center; gap:1.25rem;">
        {logo_html}
        <div>
            <div class="rh-kicker">Republic Hall</div>
            <h1 class="rh-title">Fellow Welfare</h1>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_verify, tab_list = st.tabs(["Welfare Approval", "See Current List"])


# ==============================================================================
# Tab 1: Step-by-Step Workflow
# ==============================================================================
with tab_verify:
    if st.session_state.last_submission:
        # ---- Completed screen: big green tick only ----
        sub = st.session_state.last_submission
        st.markdown(
            f"""
            <div class="rh-done-box">
                <div class="rh-tick">&#10003;</div>
                <p class="rh-done-title">Completed</p>
                <p class="rh-done-name">{html.escape(sub['full_name'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if not registration_closed():
            st.button("Register Another Fellow", on_click=start_new_agreement)
    elif registration_closed():
        st.markdown(
            f"""
            <div style="background:#FFFFFF; border:2px solid #B91C1C; border-radius:14px;
                        padding:2.5rem 1.5rem; margin:1rem 0; text-align:center;">
                <p style="color:#B91C1C; font-size:2rem; font-weight:800; margin:0;">Registration Closed</p>
                <p style="color:#334155; font-size:1.05rem; margin:0.75rem 0 0 0;">
                    The registration deadline ({DEADLINE_TEXT}) has passed.
                    No new registrations can be made.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        fellow_names = [name for _, name in fellows_rows]

        st.markdown("#### Step 1: Search & Select Fellow Name")
        selected_fellow = st.selectbox(
            "Fellow Full Name",
            options=fellow_names,
            index=None,
            placeholder="Search Fellow Name",
            label_visibility="collapsed",
            key="fellow_select",
        )

        staff_id = ""
        canvas_result = None

        already_done = False
        if selected_fellow:
            try:
                already_done = selected_fellow in {r["full_name"] for r in fetch_registered_list()}
            except Exception:
                already_done = False
            if already_done:
                st.warning(
                    f"{selected_fellow} has already completed the registration. "
                    "There is no need to register again."
                )

        if selected_fellow and not already_done:
            st.markdown("#### Step 2: Staff ID Number")
            staff_id = st.text_input(
                "Staff ID Number",
                placeholder="Enter your Staff ID Number (e.g. RH-4082)",
                key="staff_id_input",
            )

        if selected_fellow and not already_done and staff_id.strip():
            st.markdown("#### Step 3: Electronic Signature Pad")
            st.caption("Sign inside the white pad below using touch, mouse, or trackpad.")

            col_canvas, col_actions = st.columns([4, 1])
            with col_canvas:
                canvas_kwargs = {
                    "fill_color": "rgba(255, 255, 255, 0)",
                    "stroke_width": 3,
                    "stroke_color": "#0B1F3A",
                    "background_color": "#FFFFFF",
                    "height": 190,
                    "width": 620,
                    "drawing_mode": "freedraw",
                    "key": f"signature_canvas_{st.session_state.canvas_reset_key}",
                }
                if "return_image_data" in inspect.signature(st_canvas).parameters:
                    canvas_kwargs["return_image_data"] = True
                canvas_result = st_canvas(**canvas_kwargs)
            with col_actions:
                if st.button("Clear / Reset Signature", use_container_width=True):
                    st.session_state.canvas_reset_key += 1
                    st.rerun()

            st.markdown("#### Step 4: Confirm")
            if st.button("Confirm & Submit", type="primary", use_container_width=True):
                sig_png = extract_signature_png(canvas_result)
                if registration_closed():
                    st.error(f"Registration has closed ({DEADLINE_TEXT}). Your submission was not saved.")
                elif not selected_fellow:
                    st.error("Please select a Fellow name in Step 1.")
                elif not staff_id.strip():
                    st.error("Please enter your Staff ID Number in Step 2.")
                elif sig_png is None:
                    st.error("Please draw your signature on the signature pad before confirming.")
                elif is_already_registered(selected_fellow):
                    st.warning(
                        f"{selected_fellow} has already completed the registration. "
                        "There is no need to register again."
                    )
                else:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    try:
                        record_id = save_submission(selected_fellow, staff_id.strip(), sig_png, now_str)
                    except Exception:
                        st.error("Could not save your registration. Please check your connection and press Confirm & Submit again.")
                        st.stop()
                    st.session_state.last_submission = {
                        "record_id": record_id,
                        "full_name": selected_fellow,
                    }
                    st.rerun()


# ==============================================================================
# Tab 2: Public "See Current List" (no PIN)
# ==============================================================================
@st.cache_data(show_spinner=False)
def cached_word_list(version: tuple) -> bytes:
    """Rebuild the Word file only when the registrations have actually changed."""
    return build_word_list(fetch_submissions(), total_rows=len(fetch_fellows()))


@st.fragment(run_every=10)
def show_current_list() -> None:
    """Re-runs by itself every 10 seconds so new registrations appear without a reload."""
    try:
        registered = fetch_registered_list()
    except Exception:
        st.warning("Could not load the list right now. It will retry automatically.")
        return
    total_fellows = len(fetch_fellows())
    st.metric("Fellows who have completed the agreement", f"{len(registered)} of {total_fellows}")

    list_df = pd.DataFrame(
        [
            {"No.": i, "Full Name": r["full_name"], "Date & Time Signed": r["timestamp"]}
            for i, r in enumerate(registered, start=1)
        ],
        columns=["No.", "Full Name", "Date & Time Signed"],
    )

    if registered:
        st.dataframe(list_df, hide_index=True)
    else:
        st.info("No one has registered yet.")

    version = (
        len(registered),
        registered[-1]["id"] if registered else 0,
        registered[-1]["timestamp"] if registered else "",
        total_fellows,
    )
    try:
        word_bytes = cached_word_list(version)
    except Exception:
        st.warning("The Word file could not be prepared right now. It will retry automatically.")
        return
    st.download_button(
        label="Download List",
        data=word_bytes,
        file_name="republic_hall_fellows_list.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        use_container_width=True,
    )


with tab_list:
    st.markdown("### Current List")
    show_current_list()
