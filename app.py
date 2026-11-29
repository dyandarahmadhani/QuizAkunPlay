import os
import json
import time
import random
from pathlib import Path
from urllib.parse import quote
from datetime import datetime, date

import streamlit as st
import pandas as pd
import plotly.express as px
from google import genai
from dotenv import load_dotenv

# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="FinQuest AI — Ruang Akuntansi, Kuis, Jurnal, Dosen & APBD",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# 2. LOAD GEMINI API KEY
# =====================================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()

raw_key = os.getenv("GEMINI_API_KEY", "")

try:
    if "GEMINI_API_KEY" in st.secrets:
        raw_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

GEMINI_API_KEY = str(raw_key or "").strip().strip('"').strip("'")

if not GEMINI_API_KEY:
    st.error(
        "GEMINI_API_KEY belum terdeteksi! Tambahkan GEMINI_API_KEY pada file `.env` "
        "di folder proyek atau pada Streamlit Secrets."
    )
    st.stop()

# =====================================================
# 3. INITIALIZE GEMINI CLIENT & PERSISTENT SHARED STORE
# =====================================================

client = genai.Client(api_key=GEMINI_API_KEY)
SHARED_FILE_PATH = BASE_DIR / ".finquest_shared_store.json"


def _default_store() -> dict:
    return {"rooms": {}, "dosen_exams": {}}


def load_shared_store() -> dict:
    """Membaca data Room Mabar dan Paket Soal + Hasil Peserta Dosen dari file bersama."""
    if not SHARED_FILE_PATH.exists():
        return _default_store()
    try:
        content = SHARED_FILE_PATH.read_text(encoding="utf-8")
        data = json.loads(content)
        if not isinstance(data, dict):
            return _default_store()
        data.setdefault("rooms", {})
        data.setdefault("dosen_exams", {})
        for _, ex_val in data["dosen_exams"].items():
            ex_val.setdefault("submissions", [])
            ex_val.setdefault("time_per_question", 60)
        return data
    except Exception:
        return _default_store()


def save_shared_store(data: dict) -> None:
    """Menyimpan data Room Mabar dan Paket Soal + Hasil Peserta Dosen secara aman ke file bersama."""
    try:
        tmp_path = SHARED_FILE_PATH.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, SHARED_FILE_PATH)
    except Exception:
        pass


SHARED_STORE = load_shared_store()
SHARED_ROOMS = SHARED_STORE["rooms"]
SHARED_EXAMS = SHARED_STORE["dosen_exams"]

# =====================================================
# 4. CONSTANTS, CATALOGS & VERIFIED SOURCES
# =====================================================

THEMES = {
    "Emerald & Mint": {
        "primary": "#0D9488",
        "secondary": "#0F766E",
        "accent": "#2DD4BF",
        "bg_soft": "#F0FDFA",
        "bg_tint": "#CCFBF1",
        "border": "#99F6E4",
        "text": "#0F172A",
        "muted": "#475569"
    },
    "Royal Indigo": {
        "primary": "#4F46E5",
        "secondary": "#3730A3",
        "accent": "#818CF8",
        "bg_soft": "#EEF2FF",
        "bg_tint": "#E0E7FF",
        "border": "#C7D2FE",
        "text": "#0F172A",
        "muted": "#475569"
    },
    "Warm Amber": {
        "primary": "#D97706",
        "secondary": "#B45309",
        "accent": "#FBBF24",
        "bg_soft": "#FFFBEB",
        "bg_tint": "#FEF3C7",
        "border": "#FDE68A",
        "text": "#0F172A",
        "muted": "#475569"
    },
    "Berry Rose": {
        "primary": "#DB2777",
        "secondary": "#9D174D",
        "accent": "#F472B6",
        "bg_soft": "#FDF2F8",
        "bg_tint": "#FCE7F3",
        "border": "#FBCFE8",
        "text": "#0F172A",
        "muted": "#475569"
    }
}

CUTE_AVATARS = {
    "Rubah Cerdas": "🦊",
    "Panda Santai": "🐼",
    "Kucing Akuntan": "🐱",
    "Burung Hantu Analis": "🦉",
    "Katak Ceria": "🐸",
    "Penguin Auditor": "🐧"
}

VERIFIED_SOURCES = [
    {"name": "Ikatan Akuntan Indonesia (IAI)", "url": "https://web.iai.id/"},
    {"name": "IFRS Foundation", "url": "https://www.ifrs.org/"},
    {"name": "Komite Standar Akuntansi Pemerintahan (KSAP)", "url": "https://www.ksap.org/"},
    {"name": "Badan Pemeriksa Keuangan RI (BPK)", "url": "https://www.bpk.go.id/"},
    {"name": "JDIH Kemendagri (Keuangan Desa & Daerah)", "url": "https://jdih.kemendagri.go.id/"},
    {"name": "JDIH LKPP (Pengadaan Barang/Jasa)", "url": "https://jdih.lkpp.go.id/"},
    {"name": "IPSASB (Public Sector Accounting)", "url": "https://www.ipsasb.org/"},
    {"name": "Bank Indonesia (Kebijakan & Fintech)", "url": "https://www.bi.go.id/"}
]

MATERI_DETAILS = {
    "Pengantar Akuntansi 1": {
        "ringkasan": "Persamaan dasar akuntansi, aturan debit-kredit, siklus akuntansi perusahaan jasa & dagang, jurnal umum, buku besar, neraca saldo, ayat jurnal penyesuaian, hingga penyusunan laporan keuangan dasar.",
        "poin_kunci": "Aset = Liabilitas + Ekuitas, basis akrual vs kas, jurnal penyesuaian (akrual & deferal), dan kertas kerja.",
        "contoh": "Membeli peralatan kantor tunai menambah Aset (Peralatan) dan mengurangi Aset (Kas) dengan jumlah yang sama."
    },
    "Pengantar Akuntansi 2": {
        "ringkasan": "Jurnal khusus, sistem pencatatan persediaan periodik & perpetual, metode penilaian persediaan (FIFO/rata-rata), kas kecil, piutang tak tertagih, aset tetap, dan jurnal penutup.",
        "poin_kunci": "FIFO vs rata-rata tertimbang, penyusutan aset tetap, cadangan kerugian piutang, dan penutupan akun nominal.",
        "contoh": "Menjual barang dagang secara kredit mencatat Piutang Usaha di debit dan Penjualan di kredit."
    },
    "Akuntansi Keuangan Menengah": {
        "ringkasan": "Pengakuan, pengukuran, penyajian, dan pengungkapan pos laporan keuangan utama: kas & setara kas, piutang, persediaan, aset tetap, aset tak berwujud, liabilitas jangka panjang, dan ekuitas.",
        "poin_kunci": "Biaya perolehan vs nilai realisasi neto/nilai wajar, penurunan nilai (impairment), obligasi & amortisasi, serta ekuitas.",
        "contoh": "Mengukur persediaan pada nilai yang lebih rendah antara biaya perolehan dan nilai realisasi neto."
    },
    "Akuntansi Keuangan Lanjutan": {
        "ringkasan": "Persekutuan, penjualan konsinyasi, penjualan cicilan, kantor cabang, kombinasi bisnis, transaksi mata uang asing, dan penyusunan laporan keuangan konsolidasian.",
        "poin_kunci": "Eliminasi saldo resiprokal, kepentingan nonpengendali (NCI), goodwill, dan konsolidasi entitas induk & anak.",
        "contoh": "Mengeliminasi investasi entitas induk pada entitas anak beserta ekuitas anak saat menyusun laporan konsolidasi."
    },
    "Analisis Laporan Keuangan": {
        "ringkasan": "Teknik membaca dan mengevaluasi kondisi keuangan serta kinerja entitas melalui analisis horizontal (tren), vertikal (common size), rasio keuangan, dan arus kas.",
        "poin_kunci": "Rasio likuiditas (current ratio, quick ratio), solvabilitas (DER), profitabilitas (ROA, ROE, GPM/NPM), aktivitas, dan analisis tren.",
        "contoh": "Membandingkan Current Ratio dan Debt to Equity Ratio antarperiode untuk menilai kemampuan bayar jangka pendek dan struktur modal."
    },
    "Laporan Keuangan Daerah": {
        "ringkasan": "Laporan pertanggungjawaban pelaksanaan APBD pemerintah daerah berbasis Standar Akuntansi Pemerintahan (SAP) yang terdiri dari 7 komponen utama laporan keuangan daerah.",
        "poin_kunci": "LRA, Laporan Perubahan SAL, Neraca, Laporan Operasional (LO), Laporan Arus Kas (LAK), Laporan Perubahan Ekuitas (LPE), dan Catatan atas Laporan Keuangan (CaLK).",
        "contoh": "Menyajikan realisasi pendapatan daerah dan belanja daerah pada LRA sekaligus beban akrual serta surplus/defisit LO pada Laporan Operasional."
    },
    "Laporan Keuangan Desa": {
        "ringkasan": "Laporan pertanggungjawaban pengelolaan keuangan desa atas APBDes (Dana Desa, ADD, PADes, dan bantuan keuangan) yang disusun oleh Kepala Desa dan disampaikan secara berkala.",
        "poin_kunci": "Laporan Realisasi Pelaksanaan APBDes (awal semester & akhir tahun), Laporan Pertanggungjawaban Realisasi APBDes, Buku Kas Umum, dan Catatan/Lampiran.",
        "contoh": "Melaporkan anggaran, realisasi, serta selisih lebih/kurang belanja pembangunan dan pemberdayaan masyarakat desa per kegiatan."
    },
    "Laporan Keuangan Lainnya (Entitas Bisnis, Nirlaba, Konsolidasian & EMKM)": {
        "ringkasan": "Beragam bentuk laporan keuangan sesuai karakteristik entitas: laporan laba rugi & penghasilan komprehensif lain, posisi keuangan, perubahan ekuitas, arus kas, laporan entitas nirlaba/berorientasi nonlaba, dan laporan berbasis SAK EMKM.",
        "poin_kunci": "Komponen laporan keuangan komersial, penghasilan komprehensif lain (OCI), laporan entitas nirlaba (penghasilan & beban, posisi keuangan, arus kas), serta laporan ringkas UMKM/EMKM.",
        "contoh": "Entitas nirlaba menyajikan klasifikasi aset neto/ekuitas tanpa pembatasan dan dengan pembatasan pemberi sumber daya, sedangkan UMKM dapat memakai format laporan sesuai SAK EMKM."
    },
    "Akuntansi Keuangan Desa": {
        "ringkasan": "Pengelolaan keuangan desa mulai dari perencanaan (APBDes), pelaksanaan, penatausahaan, pelaporan, hingga pertanggungjawaban atas Dana Desa, ADD, PADes, dan bantuan keuangan.",
        "poin_kunci": "APBDes, Buku Kas Umum (BKU), buku pembantu bank/pajak, Laporan Realisasi APBDes, dan pertanggungjawaban.",
        "contoh": "Mencatat pencairan dan realisasi belanja kegiatan pembangunan jalan desa sesuai pos anggaran pada APBDes."
    },
    "Manajemen Biaya & Akuntansi Manajemen": {
        "ringkasan": "Klasifikasi biaya, job order & process costing, Activity-Based Costing (ABC), analisis biaya-volume-laba (CVP/BEP), anggaran, dan pengambilan keputusan taktis.",
        "poin_kunci": "Biaya tetap vs variabel, biaya langsung vs tidak langsung, Break-Even Point (BEP), analisis varians, dan relevan costing.",
        "contoh": "Menghitung BEP unit untuk mengetahui batas minimal penjualan agar operasi tidak mengalami kerugian."
    },
    "Akuntansi Sektor Publik": {
        "ringkasan": "Penganggaran, akuntansi dana, penilaian kinerja, dan akuntabilitas pada organisasi nirlaba serta entitas publik seperti yayasan, rumah sakit publik, dan lembaga sosial.",
        "poin_kunci": "Value for Money (ekonomi, efisiensi, efektivitas), akuntansi dana, anggaran berbasis kinerja, dan transparansi.",
        "contoh": "Menilai efisiensi program layanan publik dengan membandingkan realisasi output terhadap biaya yang diserap."
    },
    "Akuntansi Pemerintahan": {
        "ringkasan": "Standar Akuntansi Pemerintahan (SAP) berbasis akrual untuk pemerintah pusat dan daerah, mencakup LRA, LO, neraca, Laporan Arus Kas, dan jurnal finansial serta anggaran.",
        "poin_kunci": "Laporan Realisasi Anggaran (LRA), Laporan Operasional (LO), jurnal finansial vs jurnal anggaran, dan ekuitas SAL.",
        "contoh": "Mencatat beban pegawai akrual pada LO sekaligus mencatat realisasi belanja pada LRA sesuai ketentuan SAP."
    },
    "Komputer Akuntansi 1": {
        "ringkasan": "Setup perusahaan, perancangan Chart of Accounts (COA), saldo awal, pencatatan transaksi jasa/dagang, rekonsiliasi, dan pelaporan keuangan berbasis aplikasi.",
        "poin_kunci": "Struktur kode akun, linked accounts, transaksi kas/bank/piutang/utang, dan validasi neraca saldo.",
        "contoh": "Mengatur akun penampung otomatis (linked accounts) agar penjualan dan piutang terposting ke buku besar."
    },
    "Komputer Akuntansi 2": {
        "ringkasan": "Pengelolaan persediaan multi-gudang/manufaktur, jadwal penyusutan aset tetap otomatis, pencatatan pajak/rekonsiliasi, audit log, dan analisis laporan keuangan sistem.",
        "poin_kunci": "Kartu stok/BOM, depresiasi otomatis, rekonsiliasi saldo modul dengan buku besar, dan kontrol akses.",
        "contoh": "Menjalankan proses penyusutan aset tetap bulanan dan memeriksa kesesuaian saldo dengan buku besar."
    },
    "Pengadaan Barang dan Jasa": {
        "ringkasan": "Prinsip, etika, perencanaan, pemilihan penyedia, kontrak, serah terima pekerjaan, serta dokumentasi pembayaran dan akuntabilitas pengadaan barang/jasa.",
        "poin_kunci": "Kesesuaian spesifikasi & pagu/HPS, transparansi & persaingan sehat, administrasi kontrak, dan bukti serah terima sah.",
        "contoh": "Memverifikasi berita acara serah terima barang, kontrak, dan bukti pajak sebelum pencairan pembayaran."
    },
    "Audit Organisasi Publik": {
        "ringkasan": "Pemeriksaan independen dan sistematis atas keuangan, kinerja, dan kepatuhan organisasi sektor publik/pemerintahan beserta penyusunan temuan dan rekomendasi.",
        "poin_kunci": "Audit keuangan, audit kinerja, audit kepatuhan, bukti audit cukup & tepat, dan unsur temuan (kondisi, kriteria, sebab, akibat).",
        "contoh": "Menguji kepatuhan penyaluran dan pertanggungjawaban bantuan/hibah terhadap aturan dan bukti pendukung."
    },
    "Sistem Informasi Akuntansi & Manajemen": {
        "ringkasan": "Perancangan, pengendalian internal, siklus transaksi (pendapatan, pengeluaran, produksi, penggajian), dan pemanfaatan sistem informasi untuk keputusan manajerial.",
        "poin_kunci": "Pemisahan fungsi (segregation of duties), pengendalian input/proses/output, dokumen sumber, dan pelaporan manajemen.",
        "contoh": "Memisahkan fungsi penyetuju pembelian, penerima barang, dan pencatat utang untuk menjaga pengendalian internal."
    },
    "Akuntansi Digital": {
        "ringkasan": "Pemanfaatan cloud accounting, otomatisasi jurnal, e-invoicing, big data, dan AI dalam mempercepat pencatatan, rekonsiliasi, serta analisis keuangan.",
        "poin_kunci": "Digitalisasi bukti transaksi, integrasi data real-time, keamanan siber & integritas data, serta analitik keuangan.",
        "contoh": "Merekonsiliasi transaksi e-invoice dan mutasi digital secara otomatis untuk mempercepat penutupan buku."
    },
    "Teknologi Keuangan (Fintech)": {
        "ringkasan": "Ekosistem pembayaran digital, e-wallet, pinjaman digital, open banking, serta pencatatan akuntansi, manajemen risiko, dan kepatuhan regulasi fintech.",
        "poin_kunci": "Alur settlement dana, pencatatan biaya transaksi/potongan gateway, risiko likuiditas & siber, serta perlindungan data.",
        "contoh": "Mencatat penjualan bruto, potongan biaya layanan payment gateway, dan dana bersih yang masuk ke rekening."
    },
    "Standar Nasional & Internasional (PSAK, SAK EMKM, SAP, IFRS, IPSAS)": {
        "ringkasan": "Perbandingan dan penerapan PSAK/IAI, SAK EMKM, SAP (pemerintah), IFRS (bisnis global), dan IPSAS (sektor publik internasional).",
        "poin_kunci": "Kesesuaian standar dengan karakteristik entitas, pengukuran & pengakuan, pengungkapan, dan konvergensi standar.",
        "contoh": "Menerapkan SAK EMKM untuk entitas mikro/kecil yang memenuhi kriteria dan membutuhkan laporan keuangan sederhana."
    }
}

MATERI_AKUNTANSI = list(MATERI_DETAILS.keys())

ACCOUNT_CATEGORIES = {
    "Kas": "Aset",
    "Piutang Usaha": "Aset",
    "Perlengkapan": "Aset",
    "Peralatan": "Aset",
    "Persediaan": "Aset",
    "Utang Usaha": "Liabilitas",
    "Modal Pemilik": "Ekuitas",
    "Prive": "Ekuitas",
    "Pendapatan Jasa": "Pendapatan",
    "Pendapatan Usaha": "Pendapatan",
    "Beban Perlengkapan": "Beban",
    "Beban Gaji": "Beban",
    "Beban Sewa": "Beban",
    "Beban Listrik & Air": "Beban",
    "Beban Operasional": "Beban"
}

ENGLISH_TERMS_BANK = [
    {
        "term": "Accrual Basis",
        "id_meaning": "Basis Akrual",
        "explanation": "Pendapatan dan beban diakui saat transaksi terjadi, bukan saat kas diterima atau dibayar.",
        "example": "Recording utility expense incurred in November even if paid in December."
    },
    {
        "term": "Depreciation",
        "id_meaning": "Penyusutan / Depresiasi",
        "explanation": "Alokasi sistematis biaya perolehan aset tetap berwujud selama masa manfaatnya.",
        "example": "Straight-line depreciation reduces equipment carrying amount each period."
    },
    {
        "term": "Liquidity Ratio",
        "id_meaning": "Rasio Likuiditas",
        "explanation": "Kemampuan entitas memenuhi kewajiban jangka pendek menggunakan aset lancar.",
        "example": "Current Ratio = Current Assets / Current Liabilities."
    },
    {
        "term": "Audit Trail",
        "id_meaning": "Jejak Audit",
        "explanation": "Catatan kronologis bukti transaksi dari dokumen sumber hingga buku besar dan laporan.",
        "example": "Every journal adjustment must leave a clear audit trail."
    },
    {
        "term": "Fund Accounting",
        "id_meaning": "Akuntansi Dana",
        "explanation": "Sistem akuntansi pada sektor publik/nirlaba yang memisahkan dana sesuai tujuan atau aturan.",
        "example": "Separating village capital expenditure funds from operational funds."
    },
    {
        "term": "Variance Analysis",
        "id_meaning": "Analisis Varians",
        "explanation": "Perbandingan antara anggaran (budget) dan realisasi (actual) untuk mengevaluasi kinerja.",
        "example": "Favorable vs. unfavorable cost variance in budget control."
    }
]

# =====================================================
# 5. HELPER FUNCTIONS
# =====================================================

def clean_ai_text(text: str) -> str:
    if not text:
        return ""
    lines = []
    for line in text.splitlines():
        cleaned = line.replace("**", "").replace("__", "")
        stripped = cleaned.lstrip()
        if not stripped.startswith("|") and stripped.startswith("#"):
            parts = stripped.split(" ", 1)
            cleaned = parts[1] if len(parts) > 1 else stripped.lstrip("#").strip()
        lines.append(cleaned)
    return "\n".join(lines).strip()


def evaluate_streak_status(last_played_str: str | None, current_streak: int) -> tuple[int, bool]:
    today = date.today()
    if not last_played_str:
        return 0, False
    try:
        last_dt = date.fromisoformat(last_played_str)
    except ValueError:
        return 0, False

    diff_days = (today - last_dt).days
    if diff_days in (0, 1):
        return max(1, current_streak), True
    return 0, False


def record_daily_play():
    today = date.today()
    last_str = st.session_state.user_profile.get("last_played_date")
    streak = st.session_state.user_profile.get("streak_days", 0)

    if last_str == today.isoformat():
        st.session_state.user_profile["streak_days"] = max(1, streak)
        st.session_state.user_profile["flame_alive"] = True
        return

    if last_str:
        try:
            last_dt = date.fromisoformat(last_str)
            streak = (streak + 1) if (today - last_dt).days == 1 else 1
        except ValueError:
            streak = 1
    else:
        streak = 1

    st.session_state.user_profile["streak_days"] = streak
    st.session_state.user_profile["last_played_date"] = today.isoformat()
    st.session_state.user_profile["flame_alive"] = True


def resolve_active_gemini_models() -> list[str]:
    preferred = ["gemini-2.5-flash", "gemini-3.8-flash", "gemini-2.0-flash"]
    discovered = []
    try:
        for m in client.models.list():
            m_name = getattr(m, "name", "") or ""
            short_name = m_name.replace("models/", "")
            if short_name and short_name not in discovered:
                discovered.append(short_name)
    except Exception:
        pass

    ordered = []
    for p in preferred:
        if p in discovered and p not in ordered:
            ordered.append(p)
    for p in preferred:
        if p not in ordered:
            ordered.append(p)
    for d in discovered:
        if ("flash" in d or "pro" in d) and d not in ordered:
            ordered.append(d)
    return ordered[:5]


def pick_relevant_sources(query_text: str) -> list[dict]:
    q = (query_text or "").lower()
    chosen = []

    def add_src(idx: int):
        src = VERIFIED_SOURCES[idx]
        if src not in chosen:
            chosen.append(src)

    if any(k in q for k in ["desa", "apbdes", "daerah", "bupati", "kelurahan", "kemendagri"]):
        add_src(4)
        add_src(2)
    if any(k in q for k in ["pemerintah", "sap", "lra", "lo", "apbn", "apbd", "ksap"]):
        add_src(2)
        add_src(3)
    if any(k in q for k in ["audit", "temuan", "pemeriksaan", "bpk", "pengendalian"]):
        add_src(3)
        add_src(6)
    if any(k in q for k in ["pengadaan", "tender", "penyedia", "kontrak", "lkpp"]):
        add_src(5)
        add_src(3)
    if any(k in q for k in ["ifrs", "konsolidasi", "instrumen", "internasional"]):
        add_src(1)
        add_src(0)
    if any(k in q for k in ["fintech", "pembayaran", "bank", "digital", "e-wallet", "bi"]):
        add_src(7)
        add_src(0)
    if any(k in q for k in ["sektor publik", "nirlaba", "ipsas"]):
        add_src(6)
        add_src(2)

    if not chosen:
        add_src(0)
        add_src(1)

    return chosen[:3]


def ask_prof_gemini(question: str, nickname: str, jenjang: str, bahasa: str) -> tuple[str, list[dict], str | None]:
    prompt = f"""
Kamu adalah "Prof", mentor akuntansi yang ramah, seru, jelas, dan penjelasannya sangat mudah dipahami untuk jenjang "{jenjang}".
Sapa pengguna dengan nama panggilan "{nickname}" secara santai dan akrab.
Gunakan bahasa "{bahasa}".

Jawab pertanyaan atau bantu tugas berikut secara langsung, runtut, dan tepat sasaran:
"{question}"

Aturan:
1. Jawab tepat sesuai isi pertanyaan/tugas (jika diminta menyelesaikan tugas atau membuat jurnal, uraikan konsep, langkah/perhitungan, hasil, dan sumber rujukan).
2. Jika pertanyaan terbantu dengan tabel (misalnya jurnal Debit/Kredit, perbandingan, klasifikasi akun, atau komponen), sertakan tabel Markdown yang rapi pada baris terpisah (menggunakan '|' dan '---').
3. Sertakan bagian "Sumber Rujukan" di akhir jawaban menggunakan URL resmi yang valid dan bisa diakses (misalnya IAI: https://web.iai.id/ , IFRS: https://www.ifrs.org/ , KSAP: https://www.ksap.org/ , BPK: https://www.bpk.go.id/ , JDIH Kemendagri: https://jdih.kemendagri.go.id/ , LKPP: https://jdih.lkpp.go.id/).
4. Jangan gunakan tanda ** atau # di awal judul.
"""
    models_to_try = resolve_active_gemini_models()
    last_err = None

    for model_id in models_to_try:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=prompt
                )
                raw_text = (response.text or "").strip()
                if raw_text:
                    cleaned = clean_ai_text(raw_text)
                    if "http" not in cleaned:
                        srcs = pick_relevant_sources(question)
                        src_lines = "\n".join([f"- {s['name']}: {s['url']}" for s in srcs])
                        cleaned = f"{cleaned}\n\nSumber Rujukan:\n{src_lines}"

                    table_rows = [
                        {
                            "Topik / Tugas": question[:65],
                            "Fokus Pembahasan": "Langkah penyelesaian, aturan/konsep, dan contoh praktis",
                            "Sumber Rujukan": "IAI (https://web.iai.id/) / IFRS (https://www.ifrs.org/)"
                        }
                    ]
                    return cleaned, table_rows, None
            except Exception as e:
                last_err = str(e)
                if ("503" in last_err or "UNAVAILABLE" in last_err or "429" in last_err) and attempt == 0:
                    time.sleep(1.2)
                    continue
                break

    return "", [], last_err


def generate_quiz_batch(
    topic: str,
    jenjang: str,
    bahasa: str,
    count: int,
    seed_offset: int = 0,
    assessment_type: str = "Kuis",
    difficulty: str = "Menengah"
) -> list[dict]:
    prompt = f"""
Buatlah tepat {count} soal pilihan ganda berkualitas untuk asesmen jenis "{assessment_type}" dengan tingkat kesulitan "{difficulty}"
pada topik "{topic}" untuk jenjang "{jenjang}" dalam bahasa "{bahasa}".
Aturan penting:
1. Setiap soal memiliki 4 pilihan jawaban (tanpa awalan huruf/simbol di dalam teks opsi).
2. Letakkan jawaban yang benar di posisi indeks acak (0, 1, 2, atau 3) — jangan selalu di indeks 0.
3. Sertakan penjelasan singkat, jelas, dan mudah dipahami.
4. Kembalikan HANYA JSON valid dengan format list of objects:
[
  {{
    "question": "Pertanyaan...",
    "options": ["Opsi 1", "Opsi 2", "Opsi 3", "Opsi 4"],
    "correct_index": 2,
    "explanation": "Penjelasan..."
  }}
]
Seed variasi: {seed_offset}-{random.randint(1000, 9999)}
"""
    questions = []
    for model_id in resolve_active_gemini_models():
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=prompt
            )
            txt = (response.text or "").strip()
            if "```" in txt:
                for p in txt.split("```"):
                    p_clean = p.strip()
                    if p_clean.startswith("json"):
                        p_clean = p_clean[4:].strip()
                    if p_clean.startswith("["):
                        txt = p_clean
                        break
            parsed = json.loads(txt)
            if isinstance(parsed, list):
                for item in parsed:
                    opts = item.get("options", [])
                    if not isinstance(opts, list) or len(opts) != 4:
                        continue
                    opts = [clean_ai_text(str(o)) for o in opts]
                    corr_idx = int(item.get("correct_index", 0))
                    if corr_idx < 0 or corr_idx > 3:
                        corr_idx = 0

                    correct_text = opts[corr_idx]
                    shuffled_opts = opts[:]
                    random.shuffle(shuffled_opts)

                    questions.append({
                        "question": clean_ai_text(str(item.get("question", "Soal Akuntansi"))),
                        "options": shuffled_opts,
                        "correct_index": shuffled_opts.index(correct_text),
                        "explanation": clean_ai_text(str(item.get("explanation", "Penjelasan konsep akuntansi.")))
                    })
            if questions:
                break
        except Exception:
            continue

    fallback_templates = [
        (
            f"[{assessment_type} - {difficulty}] Dalam konteks {topic} untuk {jenjang}, prinsip utama yang menjaga keandalan informasi keuangan adalah...",
            ["Penyajian jujur dan dapat diverifikasi", "Memilih angka paling menguntungkan saja", "Mengabaikan bukti transaksi kecil", "Menunda pencatatan hingga akhir tahun"],
            0,
            f"Pada {topic}, informasi yang andal harus mencerminkan substansi ekonomi secara jujur dan didukung bukti yang dapat diverifikasi."
        ),
        (
            f"[{assessment_type} - {difficulty}] Apa fungsi utama pengendalian internal dalam topik {topic}?",
            ["Mempercepat penghapusan catatan", "Melindungi aset dan mencegah kekeliruan atau kecurangan", "Menghilangkan kebutuhan rekonsiliasi", "Menyamakan seluruh tarif pajak"],
            1,
            "Pengendalian internal dirancang untuk mengamankan aset, menjaga keakuratan data, dan mendorong kepatuhan prosedur."
        ),
        (
            f"[{assessment_type} - {difficulty}] Ketika terjadi selisih antara catatan dan realisasi pada {topic}, langkah analitis pertama yang tepat adalah...",
            ["Menghapus baris yang berselisih", "Menelusuri dokumen sumber dan waktu pencatatan", "Mengubah saldo awal secara sepihak", "Mengabaikan selisih tanpa catatan"],
            1,
            "Penelusuran ke dokumen sumber serta ketepatan periode/klasifikasi membantu menemukan akar penyebab selisih secara akurat."
        ),
        (
            f"[{assessment_type} - {difficulty}] Mengapa dokumentasi dan pelaporan transparan penting dalam {topic}?",
            ["Agar laporan sulit dipahami pihak luar", "Mendukung akuntabilitas dan pengambilan keputusan", "Mengurangi tanggung jawab pengelola", "Menggantikan verifikasi bukti"],
            1,
            "Transparansi dan dokumentasi yang rapi memperkuat akuntabilitas serta menjadi dasar keputusan yang terukur."
        )
    ]

    idx = 0
    while len(questions) < count:
        q_txt, base_opts, corr_i, exp_txt = fallback_templates[idx % len(fallback_templates)]
        correct_ans = base_opts[corr_i]
        opts_copy = base_opts[:]
        random.shuffle(opts_copy)
        questions.append({
            "question": f"[{topic} #{seed_offset + len(questions) + 1}] {q_txt}",
            "options": opts_copy,
            "correct_index": opts_copy.index(correct_ans),
            "explanation": exp_txt
        })
        idx += 1

    return questions[:count]


def parse_amount_from_text(text: str) -> float:
    cleaned_digits = "".join(ch if ch.isdigit() else " " for ch in (text or ""))
    tokens = [t for t in cleaned_digits.split() if t.isdigit()]
    if tokens:
        joined = "".join(tokens)
        try:
            val = float(joined)
            if val > 0:
                return val
        except ValueError:
            pass
    lower = (text or "").lower()
    for unit, mult in [("miliar", 1_000_000_000), ("jt", 1_000_000), ("juta", 1_000_000), ("rb", 1_000), ("ribu", 1_000)]:
        if unit in lower:
            prefix = lower.split(unit)[0].strip().split()[-1].replace(",", ".")
            try:
                num = float("".join(c for c in prefix if c.isdigit() or c == "."))
                if num > 0:
                    return num * mult
            except ValueError:
                pass
    return 1000000.0


def draft_journal_from_sentence(sentence: str, tx_date: str) -> tuple[str, list[dict]]:
    nominal = parse_amount_from_text(sentence)
    s = (sentence or "").lower()

    prompt = f"""
Ubah kalimat transaksi akuntansi berikut menjadi draf jurnal umum dengan tepat 2 baris (1 Debit dan 1 Kredit).
Kalimat transaksi: "{sentence}"
Nominal terdeteksi: {int(nominal)}

Gunakan nama akun standar yang jelas (contoh: Kas, Modal Pemilik, Perlengkapan, Peralatan, Piutang Usaha, Utang Usaha, Pendapatan Jasa, Beban Gaji, Beban Sewa).
Kembalikan HANYA JSON valid:
[
  {{"Akun": "Nama Akun Debit", "Posisi": "debit", "Nominal": {int(nominal)}}},
  {{"Akun": "Nama Akun Kredit", "Posisi": "kredit", "Nominal": {int(nominal)}}}
]
"""
    for model_id in resolve_active_gemini_models():
        try:
            resp = client.models.generate_content(model=model_id, contents=prompt)
            txt = (resp.text or "").strip()
            if "```" in txt:
                for p in txt.split("```"):
                    p_c = p.strip()
                    if p_c.startswith("json"):
                        p_c = p_c[4:].strip()
                    if p_c.startswith("["):
                        txt = p_c
                        break
            data = json.loads(txt)
            if isinstance(data, list) and len(data) >= 2:
                rows = []
                for r in data[:4]:
                    acc = clean_ai_text(str(r.get("Akun", "Kas")))
                    pos = str(r.get("Posisi", "debit")).lower().strip()
                    pos = "kredit" if "kred" in pos else "debit"
                    try:
                        nom = float(r.get("Nominal", nominal))
                    except Exception:
                        nom = nominal
                    rows.append({
                        "Tanggal": tx_date,
                        "Keterangan": sentence.strip(),
                        "Akun": acc,
                        "Posisi": pos,
                        "Nominal": nom
                    })
                return sentence.strip(), rows
        except Exception:
            continue

    if "modal" in s:
        acc_d, acc_k = "Kas", "Modal Pemilik"
    elif "perlengkapan" in s and ("kredit" in s or "utang" in s):
        acc_d, acc_k = "Perlengkapan", "Utang Usaha"
    elif "perlengkapan" in s:
        acc_d, acc_k = "Perlengkapan", "Kas"
    elif "peralatan" in s and ("kredit" in s or "utang" in s):
        acc_d, acc_k = "Peralatan", "Utang Usaha"
    elif "peralatan" in s:
        acc_d, acc_k = "Peralatan", "Kas"
    elif "gaji" in s:
        acc_d, acc_k = "Beban Gaji", "Kas"
    elif "sewa" in s:
        acc_d, acc_k = "Beban Sewa", "Kas"
    elif "pendapatan" in s or "jasa" in s:
        acc_d, acc_k = "Kas", "Pendapatan Jasa"
    else:
        acc_d, acc_k = "Beban Operasional", "Kas"

    rows = [
        {"Tanggal": tx_date, "Keterangan": sentence.strip(), "Akun": acc_d, "Posisi": "debit", "Nominal": nominal},
        {"Tanggal": tx_date, "Keterangan": sentence.strip(), "Akun": acc_k, "Posisi": "kredit", "Nominal": nominal}
    ]
    return sentence.strip(), rows


def load_uploaded_budget_table(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        try:
            return pd.read_csv(uploaded_file, sep=None, engine="python")
        except Exception:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file)
    return pd.read_excel(uploaded_file)


def clean_rupiah_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").fillna(0.0)

    def _parse_num(val):
        if pd.isna(val):
            return 0.0
        s = str(val).strip()
        if not s:
            return 0.0
        s = s.replace("Rp", "").replace("rp", "").replace(" ", "")
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            parts = s.split(",")
            if len(parts[-1]) == 2 and len(parts) == 2:
                s = s.replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "." in s:
            parts = s.split(".")
            if all(len(p) == 3 for p in parts[1:]):
                s = s.replace(".", "")
        try:
            return float(s)
        except ValueError:
            return 0.0

    return series.apply(_parse_num)


def ask_budget_ai(prompt_text: str, summary_context: str, bahasa: str) -> str:
    full_prompt = f"""
Kamu adalah analis keuangan publik dan akuntansi pemerintahan yang teliti, praktis, dan komunikatif.
Gunakan bahasa "{bahasa}".

Ringkasan Data Anggaran / APBD yang Sedang Dianalisis:
{summary_context}

Permintaan / Pertanyaan Pengguna:
{prompt_text}

Aturan:
1. Jawab berdasarkan data ringkasan dan konteks di atas secara jelas dan terstruktur.
2. Berikan poin evaluasi, risiko/temuan realisasi (tinggi vs rendah), serta rekomendasi tindak lanjut yang aplikatif.
3. Jangan gunakan tanda ** atau # di awal judul.
"""
    for model_id in resolve_active_gemini_models():
        try:
            resp = client.models.generate_content(model=model_id, contents=full_prompt)
            txt = (resp.text or "").strip()
            if txt:
                return clean_ai_text(txt)
        except Exception:
            continue
    return "Maaf, layanan analisis AI belum dapat dihubungi saat ini. Silakan coba beberapa saat lagi."


# =====================================================
# 6. SESSION STATE INITIALIZATION
# =====================================================

if "user_profile" not in st.session_state:
    st.session_state.user_profile = {
        "nickname": "Sobat Jurnal",
        "email": "sobat.akuntansi@contoh.id",
        "jenjang": "Mahasiswa/i",
        "bahasa": "Bahasa Indonesia",
        "tema": "Emerald & Mint",
        "avatar_name": "Rubah Cerdas",
        "custom_avatar_bytes": None,
        "streak_days": 1,
        "last_played_date": date.today().isoformat(),
        "flame_alive": True,
        "email_notif": True,
        "total_xp": 120
    }

streak_now, flame_now = evaluate_streak_status(
    st.session_state.user_profile.get("last_played_date"),
    st.session_state.user_profile.get("streak_days", 0)
)
st.session_state.user_profile["streak_days"] = streak_now
st.session_state.user_profile["flame_alive"] = flame_now

if "prof_messages" not in st.session_state:
    st.session_state.prof_messages = [
        {
            "role": "assistant",
            "content": (
                "Halo! Prof di sini siap nemenin kamu diskusi akuntansi sekaligus bantu selesaikan tugas "
                "dengan penjelasan yang jelas, tabel bila perlu, dan sumber rujukan yang bisa diakses. "
                "Mau tanya konsep atau minta bantu tugas apa hari ini?"
            ),
            "table_data": []
        }
    ]

if "quiz_state" not in st.session_state:
    st.session_state.quiz_state = {
        "active": False,
        "finished": False,
        "exam_code": None,
        "topic": MATERI_AKUNTANSI[0],
        "jenjang": "Mahasiswa/i",
        "assessment_type": "Kuis",
        "time_per_question": 60,
        "total_questions": 10,
        "questions": [],
        "current_idx": 0,
        "score": 0,
        "answers_log": [],
        "q_start_ts": None,
        "submitted_to_dosen": False
    }

if "mabar_client" not in st.session_state:
    qp_room = str(st.query_params.get("room", "")).strip().upper()
    st.session_state.mabar_client = {
        "active_room": qp_room,
        "q_index": 0,
        "round_start_ts": None,
        "history": []
    }

if "ledger_state" not in st.session_state:
    st.session_state.ledger_state = {
        "draft_keterangan": "",
        "draft_tanggal": date.today().isoformat(),
        "draft_rows": [],
        "posted_entries": []
    }

if "dosen_draft_questions" not in st.session_state:
    st.session_state.dosen_draft_questions = []

if "dosen_last_package" not in st.session_state:
    st.session_state.dosen_last_package = None

if "materi_deep_read" not in st.session_state:
    st.session_state.materi_deep_read = {}


# =====================================================
# 7. MODERN UI POLISH (CSS)
# =====================================================

t = THEMES.get(st.session_state.user_profile.get("tema", "Emerald & Mint"), THEMES["Emerald & Mint"])

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Plus Jakarta Sans', sans-serif;
    }}

    .stApp {{
        background:
            radial-gradient(circle at 12% 8%, {t["bg_tint"]} 0%, transparent 38%),
            radial-gradient(circle at 90% 12%, {t["bg_soft"]} 0%, transparent 42%),
            #F8FAFC;
        color: {t["text"]};
    }}

    .block-container {{
        padding-top: 1.5rem !important;
        padding-bottom: 3rem !important;
        max-width: 1260px;
    }}

    .fq-hero {{
        background: linear-gradient(135deg, {t["secondary"]} 0%, {t["primary"]} 58%, {t["accent"]} 135%);
        color: #FFFFFF;
        border-radius: 22px;
        padding: 24px 28px;
        margin-bottom: 18px;
        box-shadow: 0 14px 30px -10px rgba(15, 23, 42, 0.22);
        border: 1px solid rgba(255, 255, 255, 0.22);
    }}
    .fq-hero h1 {{
        margin: 0 0 6px 0;
        font-size: 1.65rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #FFFFFF;
    }}
    .fq-hero p {{
        margin: 0;
        font-size: 0.95rem;
        color: rgba(255, 255, 255, 0.92);
    }}
    .fq-pills {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 14px;
    }}
    .fq-pill {{
        background: rgba(255, 255, 255, 0.18);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(255, 255, 255, 0.3);
        color: #FFFFFF;
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
    }}

    .fq-card {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid {t["primary"]};
        border-radius: 18px;
        padding: 18px 22px;
        margin: 12px 0 16px 0;
        box-shadow: 0 8px 24px -12px rgba(15, 23, 42, 0.08);
    }}
    .fq-card h4 {{
        margin: 0 0 6px 0;
        color: {t["text"]};
        font-weight: 700;
        line-height: 1.45;
    }}
    .fq-card p {{
        margin: 0;
        color: {t["muted"]};
        font-size: 0.92rem;
    }}

    .fq-flame-alive {{
        background: linear-gradient(135deg, #FFF7ED, #FFEDD5);
        border: 1.5px solid #FDBA74;
        color: #9A3412;
        border-radius: 16px;
        padding: 12px 14px;
        margin: 10px 0 14px 0;
        font-weight: 600;
    }}
    .fq-flame-dead {{
        background: #F1F5F9;
        border: 1.5px solid #CBD5E1;
        color: #475569;
        border-radius: 16px;
        padding: 12px 14px;
        margin: 10px 0 14px 0;
        font-weight: 600;
    }}

    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
        background: #FFFFFF;
        padding: 8px;
        border-radius: 16px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 4px 14px -8px rgba(15, 23, 42, 0.08);
        flex-wrap: wrap;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 12px;
        padding: 8px 14px;
        font-weight: 600;
        font-size: 0.88rem;
        color: {t["muted"]};
        border: none !important;
    }}
    .stTabs [aria-selected="true"] {{
        background: {t["bg_soft"]} !important;
        color: {t["secondary"]} !important;
        font-weight: 700 !important;
    }}

    .stButton > button[kind="primary"] {{
        background: linear-gradient(135deg, {t["primary"]}, {t["secondary"]});
        color: #FFFFFF;
        border: none;
        border-radius: 12px;
        padding: 0.55rem 1.2rem;
        font-weight: 700;
        box-shadow: 0 8px 18px -8px {t["primary"]};
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    .stButton > button[kind="primary"]:hover {{
        transform: translateY(-1px);
        box-shadow: 0 12px 22px -8px {t["primary"]};
    }}
    .stButton > button {{
        border-radius: 12px;
        font-weight: 600;
    }}

    [data-testid="stMetric"] {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 12px 16px;
        box-shadow: 0 4px 14px -10px rgba(15, 23, 42, 0.08);
    }}

    [data-testid="stDataFrame"] {{
        border-radius: 16px;
        overflow: hidden;
        border: 1px solid #E2E8F0;
    }}
    </style>
    """,
    unsafe_allow_html=True
)


# =====================================================
# 8. SIDEBAR — PROFIL, API HARIAN & PENGATURAN
# =====================================================

profile = st.session_state.user_profile

with st.sidebar:
    av_emoji = CUTE_AVATARS.get(profile.get("avatar_name", "Rubah Cerdas"), "🦊")

    st.markdown("### Profil & Api Harian")
    col_av1, col_av2 = st.columns([1, 2])
    with col_av1:
        if profile.get("custom_avatar_bytes"):
            st.image(profile["custom_avatar_bytes"], width=72)
        else:
            st.markdown(
                f"<div style='font-size:48px; background:{t['bg_soft']}; border:1.5px solid {t['border']}; "
                f"border-radius:16px; width:72px; height:72px; display:flex; align-items:center; justify-content:center;'>"
                f"{av_emoji}</div>",
                unsafe_allow_html=True
            )
    with col_av2:
        st.markdown(f"**{profile['nickname']}**")
        st.caption(f"{profile['jenjang']} • {profile['total_xp']} XP")
        st.caption(f"{profile['email']}")

    if profile["flame_alive"] and profile["streak_days"] > 0:
        st.markdown(
            f"<div class='fq-flame-alive'>🔥 Api Hidup: {profile['streak_days']} Hari<br>"
            f"<span style='font-size:0.8rem; font-weight:500;'>Mainkan setiap hari agar apinya tetap menyala!</span></div>",
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            "<div class='fq-flame-dead'>🩶 Api Mati (0 Hari)<br>"
            "<span style='font-size:0.8rem; font-weight:500;'>Selesaikan 1 kuis atau diskusi hari ini untuk menyalakan api.</span></div>",
            unsafe_allow_html=True
        )

    with st.expander("Ubah Profil, Avatar & Tema", expanded=False):
        new_nick = st.text_input("Nama Panggilan", value=profile["nickname"])
        new_email = st.text_input("Email Notifikasi", value=profile["email"])
        new_jenjang = st.selectbox(
            "Jenjang",
            ["Siswa", "Mahasiswa/i"],
            index=0 if profile["jenjang"] == "Siswa" else 1
        )
        new_bahasa = st.selectbox(
            "Bahasa Sistem",
            ["Bahasa Indonesia", "English"],
            index=0 if profile["bahasa"] == "Bahasa Indonesia" else 1
        )
        new_tema = st.selectbox(
            "Tema Warna",
            list(THEMES.keys()),
            index=list(THEMES.keys()).index(profile["tema"]) if profile["tema"] in THEMES else 0
        )
        new_avatar = st.selectbox(
            "Avatar Lucu Gratis",
            list(CUTE_AVATARS.keys()),
            index=list(CUTE_AVATARS.keys()).index(profile["avatar_name"]) if profile["avatar_name"] in CUTE_AVATARS else 0
        )
        uploaded_photo = st.file_uploader("Unggah Foto Profil (Opsional)", type=["png", "jpg", "jpeg"])
        use_custom_photo = st.checkbox(
            "Gunakan foto unggahan",
            value=bool(profile.get("custom_avatar_bytes"))
        )
        notif_opt = st.checkbox("Notifikasi ringkasan ke email", value=profile.get("email_notif", True))

        if st.button("Simpan Perubahan", type="primary"):
            profile["nickname"] = new_nick.strip() or "Sobat Jurnal"
            profile["email"] = new_email.strip() or "sobat.akuntansi@contoh.id"
            profile["jenjang"] = new_jenjang
            profile["bahasa"] = new_bahasa
            profile["tema"] = new_tema
            profile["avatar_name"] = new_avatar
            profile["email_notif"] = notif_opt
            if uploaded_photo is not None:
                profile["custom_avatar_bytes"] = uploaded_photo.getvalue()
            elif not use_custom_photo:
                profile["custom_avatar_bytes"] = None
            st.success("Pengaturan tersimpan!")
            st.rerun()

    st.caption(f"Cakupan: {len(MATERI_AKUNTANSI)} materi akuntansi nasional & internasional.")


# =====================================================
# 9. HERO HEADER
# =====================================================

flame_text = f"🔥 Api {profile['streak_days']} Hari" if profile["flame_alive"] else "🩶 Api Mati"

st.markdown(
    f"""
    <div class='fq-hero'>
        <h1>FinQuest AI — Accounting Studio, Quiz & APBD Hub</h1>
        <p>Kuis 1–100 soal, Prof AI (diskusi & bantu tugas), siklus jurnal, mode Dosen, mabar lintas perangkat, dan analisis APBD fleksibel.</p>
        <div class='fq-pills'>
            <span class='fq-pill'>👤 {profile['nickname']}</span>
            <span class='fq-pill'>🎓 {profile['jenjang']}</span>
            <span class='fq-pill'>🌐 {profile['bahasa']}</span>
            <span class='fq-pill'>{flame_text}</span>
            <span class='fq-pill'>⭐ {profile['total_xp']} XP</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)


# =====================================================
# 10. MAIN NAVIGATION TABS
# =====================================================

tab_quiz, tab_prof, tab_jurnal, tab_dosen, tab_mabar, tab_apbd, tab_english, tab_materi = st.tabs([
    "🎯 Kuis (1–100 Soal)",
    "👨‍🏫 Prof AI (Diskusi & Bantu Tugas)",
    "🧾 Draf Jurnal & Siklus",
    "🎓 Mode Dosen (Soal & Hasil Peserta)",
    "🤝 Mabar Lintas Perangkat",
    "📊 Analisis APBD & Anggaran",
    "🌐 English Akuntansi",
    "📖 Materi Bacaan"
])


# =====================================================
# TAB 1: KUIS & PAKET SOAL DOSEN (WAKTU BEBAS + TERKUNCI)
# =====================================================

with tab_quiz:
    st.markdown(
        "<div class='fq-card'><h4>Mode Kuis & Ujian Akuntansi (Waktu Bebas & Terkunci Saat Habis)</h4>"
        "<p>Atur sendiri durasi detik per soal, pilih jumlah soal sampai 100 soal, atau kerjakan paket soal/ulangan/UTS buatan Dosen.</p></div>",
        unsafe_allow_html=True
    )

    SHARED_STORE = load_shared_store()
    SHARED_EXAMS = SHARED_STORE["dosen_exams"]

    qs = st.session_state.quiz_state
    qp_exam = str(st.query_params.get("exam", "")).strip().upper()

    st.markdown("#### Akses Paket Soal / Ulangan / UTS dari Dosen")
    if SHARED_EXAMS:
        exam_codes = list(SHARED_EXAMS.keys())
        default_ex_idx = exam_codes.index(qp_exam) if qp_exam in exam_codes else 0
        chosen_exam_code = st.selectbox("Pilih Paket Soal Dosen yang Tersedia", exam_codes, index=default_ex_idx)
        ex_obj = SHARED_EXAMS[chosen_exam_code]
        ex_sec = int(ex_obj.get("time_per_question", 60))
        st.info(
            f"Kode: {chosen_exam_code} | Judul: {ex_obj['title']} | Jenis: {ex_obj['assessment_type']} | "
            f"Topik: {ex_obj['topic']} | {len(ex_obj['questions'])} soal | {ex_sec} detik/soal"
        )
        if st.button("Mulai Paket Soal Dosen Ini", type="primary"):
            st.session_state.quiz_state = {
                "active": True,
                "finished": False,
                "exam_code": chosen_exam_code,
                "topic": ex_obj["topic"],
                "jenjang": "Mahasiswa/i",
                "assessment_type": ex_obj["assessment_type"],
                "time_per_question": ex_sec,
                "total_questions": len(ex_obj["questions"]),
                "questions": ex_obj["questions"],
                "current_idx": 0,
                "score": 0,
                "answers_log": [],
                "q_start_ts": datetime.now().timestamp(),
                "submitted_to_dosen": False
            }
            record_daily_play()
            st.rerun()
    else:
        st.caption("Belum ada paket soal Dosen yang tersimpan. Dosen bisa menyetel soal di tab 'Mode Dosen (Soal & Hasil Peserta)'.")

    st.divider()
    st.markdown("#### Mulai Kuis Mandiri")
    col_q1, col_q2, col_q3, col_q4 = st.columns([2.2, 1, 1, 1])
    with col_q1:
        q_topic = st.selectbox("Topik Akuntansi", MATERI_AKUNTANSI, key="quiz_topic_select")
    with col_q2:
        q_jenjang = st.selectbox("Jenjang", ["Siswa", "Mahasiswa/i"], index=0 if profile["jenjang"] == "Siswa" else 1, key="quiz_jenjang_select")
    with col_q3:
        q_count = st.number_input("Jumlah Soal (1–100)", min_value=1, max_value=100, value=10, step=1, key="quiz_count_input")
    with col_q4:
        q_duration = st.number_input("Waktu / Soal (detik)", min_value=10, max_value=600, value=60, step=5, key="quiz_duration_input")

    if st.button("Mulai Kuis Baru"):
        with st.spinner(f"Menyiapkan {int(q_count)} soal {q_topic}..."):
            all_q = []
            remaining = int(q_count)
            batch_num = 0
            while remaining > 0:
                take = min(10, remaining)
                all_q.extend(generate_quiz_batch(
                    topic=q_topic,
                    jenjang=q_jenjang,
                    bahasa=profile["bahasa"],
                    count=take,
                    seed_offset=batch_num * 10,
                    assessment_type="Kuis",
                    difficulty="Menengah"
                ))
                remaining -= take
                batch_num += 1

            st.session_state.quiz_state = {
                "active": True,
                "finished": False,
                "exam_code": None,
                "topic": q_topic,
                "jenjang": q_jenjang,
                "assessment_type": "Kuis",
                "time_per_question": int(q_duration),
                "total_questions": len(all_q),
                "questions": all_q,
                "current_idx": 0,
                "score": 0,
                "answers_log": [],
                "q_start_ts": datetime.now().timestamp(),
                "submitted_to_dosen": False
            }
            record_daily_play()
            profile["total_xp"] += 15
            st.rerun()

    if qs["active"] and not qs["finished"] and qs["questions"]:
        idx = qs["current_idx"]
        q_item = qs["questions"][idx]
        limit_sec = int(qs.get("time_per_question", 60))
        elapsed = max(0, int(datetime.now().timestamp() - (qs["q_start_ts"] or datetime.now().timestamp())))
        remaining_sec = max(0, limit_sec - elapsed)
        is_locked = (remaining_sec == 0)

        st.progress((idx + 1) / qs["total_questions"])
        c_info1, c_info2, c_info3, c_info4 = st.columns(4)
        c_info1.metric("Soal", f"{idx + 1} / {qs['total_questions']}")
        c_info2.metric("Skor", f"{qs['score']} Benar")
        c_info3.metric("Sisa Waktu", f"{remaining_sec} detik")
        c_info4.metric("Status Soal", "🔒 Terkunci" if is_locked else "🟢 Aktif")

        if is_locked:
            st.error("Waktu soal telah habis dan soal terkunci! Klik 'Lanjut Soal Berikutnya (Terkunci)' untuk mencatat soal ini sebagai waktu habis.")

        st.markdown(f"<div class='fq-card'><h4>{q_item['question']}</h4></div>", unsafe_allow_html=True)

        letters = ["A", "B", "C", "D"]
        labeled_options = [f"{letters[i]}. {q_item['options'][i]}" for i in range(4)]
        chosen_label = st.radio("Pilih jawabanmu:", labeled_options, key=f"q_radio_{idx}", disabled=is_locked)

        col_act_q1, col_act_q2 = st.columns([2, 1])
        with col_act_q1:
            if st.button("Kirim Jawaban", type="primary", disabled=is_locked):
                chosen_idx = labeled_options.index(chosen_label)
                is_correct = (chosen_idx == q_item["correct_index"])
                if is_correct:
                    qs["score"] += 1
                    profile["total_xp"] += 10

                qs["answers_log"].append({
                    "No": idx + 1,
                    "Pertanyaan": q_item["question"],
                    "Jawaban Kamu": labeled_options[chosen_idx],
                    "Kunci Jawaban": labeled_options[q_item["correct_index"]],
                    "Status": "Benar" if is_correct else "Salah",
                    "Penjelasan": q_item["explanation"]
                })

                if idx + 1 < qs["total_questions"]:
                    qs["current_idx"] += 1
                    qs["q_start_ts"] = datetime.now().timestamp()
                else:
                    qs["finished"] = True
                    record_daily_play()
                st.rerun()

        with col_act_q2:
            if is_locked and st.button("Lanjut Soal Berikutnya (Terkunci)"):
                qs["answers_log"].append({
                    "No": idx + 1,
                    "Pertanyaan": q_item["question"],
                    "Jawaban Kamu": "(Waktu Habis - Terkunci)",
                    "Kunci Jawaban": labeled_options[q_item["correct_index"]],
                    "Status": "Waktu Habis (Terkunci)",
                    "Penjelasan": q_item["explanation"]
                })
                if idx + 1 < qs["total_questions"]:
                    qs["current_idx"] += 1
                    qs["q_start_ts"] = datetime.now().timestamp()
                else:
                    qs["finished"] = True
                    record_daily_play()
                st.rerun()

    elif qs["finished"]:
        total_q = qs["total_questions"]
        benar = qs["score"]
        persen = round((benar / max(1, total_q)) * 100, 1)

        # Jika berasal dari paket soal Dosen, simpan hasil peserta ke paket ujian Dosen
        ex_code = qs.get("exam_code")
        if ex_code and ex_code in SHARED_EXAMS and not qs.get("submitted_to_dosen"):
            SHARED_EXAMS[ex_code]["submissions"].append({
                "Peserta": profile["nickname"],
                "Email": profile["email"],
                "Skor Benar": benar,
                "Total Soal": total_q,
                "Nilai (%)": persen,
                "Waktu Submit": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Detail Jawaban": qs["answers_log"]
            })
            save_shared_store(SHARED_STORE)
            qs["submitted_to_dosen"] = True

        st.success(f"Selesai! Skor kamu: {benar}/{total_q} ({persen}%).")
        st.dataframe(pd.DataFrame(qs["answers_log"]), use_container_width=True)

        if profile.get("email_notif"):
            st.info(f"Ringkasan hasil ({benar}/{total_q} — {persen}%) disiapkan untuk dikirim ke {profile['email']}.")


# =====================================================
# TAB 2: PROF AI (DISKUSI & BANTU TUGAS TERGABUNG)
# =====================================================

with tab_prof:
    st.markdown(
        "<div class='fq-card'><h4>Prof AI — Ruang Diskusi & Bantu Tugas</h4>"
        "<p>Ngobrol santai soal akuntansi atau minta bantuan menyelesaikan tugas lengkap dengan langkah kerja, "
        "tabel bila diperlukan, dan sumber rujukan yang bisa diakses.</p></div>",
        unsafe_allow_html=True
    )

    with st.expander("Pintasan Bantuan Tugas Cepat (Opsional)"):
        task_topic_quick = st.selectbox("Pilih Topik Tugas", MATERI_AKUNTANSI, key="prof_task_topic")
        task_prompt_quick = st.text_area("Tempel soal/kasus tugas yang ingin dibantu Prof AI:", height=90, key="prof_task_text")
        if st.button("Kirim Tugas ke Prof AI", type="primary"):
            if task_prompt_quick.strip():
                composed = f"[Bantu Tugas - {task_topic_quick}]\n{task_prompt_quick.strip()}"
                st.session_state.prof_messages.append({"role": "user", "content": composed, "table_data": []})
                with st.spinner("Prof AI sedang menyusun penyelesaian tugas & sumber rujukan..."):
                    ans_t, tbl_t, _ = ask_prof_gemini(
                        question=composed,
                        nickname=profile["nickname"],
                        jenjang=profile["jenjang"],
                        bahasa=profile["bahasa"]
                    )
                reply_t = ans_t or (
                    f"Halo {profile['nickname']}, Prof AI belum sempat terhubung ke layanan AI saat ini. "
                    f"Coba kirim ulang ya.\n\nSumber Rujukan:\n"
                    f"- Ikatan Akuntan Indonesia (IAI): https://web.iai.id/\n"
                    f"- IFRS Foundation: https://www.ifrs.org/"
                )
                st.session_state.prof_messages.append({"role": "assistant", "content": reply_t, "table_data": tbl_t})
                record_daily_play()
                profile["total_xp"] += 15
                st.rerun()

    for msg in st.session_state.prof_messages:
        avatar_icon = "👨‍🏫" if msg["role"] == "assistant" else (
            profile["custom_avatar_bytes"] if profile.get("custom_avatar_bytes") else CUTE_AVATARS.get(profile["avatar_name"], "🦊")
        )
        with st.chat_message(msg["role"], avatar=avatar_icon):
            st.markdown(msg["content"])
            if msg.get("table_data"):
                st.dataframe(pd.DataFrame(msg["table_data"]), use_container_width=True)

    prof_input = st.chat_input("Tanya konsep atau minta bantu tugas ke Prof AI...")
    if prof_input:
        st.session_state.prof_messages.append({"role": "user", "content": prof_input, "table_data": []})
        with st.chat_message("user", avatar=CUTE_AVATARS.get(profile["avatar_name"], "🦊")):
            st.markdown(prof_input)

        with st.spinner("Prof AI sedang menyiapkan jawaban..."):
            ans_text, tbl_data, err_msg = ask_prof_gemini(
                question=prof_input,
                nickname=profile["nickname"],
                jenjang=profile["jenjang"],
                bahasa=profile["bahasa"]
            )

        if ans_text:
            st.session_state.prof_messages.append({
                "role": "assistant",
                "content": ans_text,
                "table_data": tbl_data
            })
            record_daily_play()
            profile["total_xp"] += 5
            with st.chat_message("assistant", avatar="👨‍🏫"):
                st.markdown(ans_text)
                if tbl_data:
                    st.dataframe(pd.DataFrame(tbl_data), use_container_width=True)
        else:
            fail_msg = (
                f"Maaf {profile['nickname']}, Prof AI belum berhasil terhubung ke layanan AI saat ini. "
                f"Coba kirim ulang pertanyaannya beberapa saat lagi ya.\n\n"
                f"Sumber Rujukan:\n"
                f"- Ikatan Akuntan Indonesia (IAI): https://web.iai.id/\n"
                f"- IFRS Foundation: https://www.ifrs.org/"
            )
            st.session_state.prof_messages.append({"role": "assistant", "content": fail_msg, "table_data": []})
            with st.chat_message("assistant", avatar="👨‍🏫"):
                st.markdown(fail_msg)
            if err_msg:
                st.caption(f"Detail teknis: {err_msg}")


# =====================================================
# TAB 3: DRAF JURNAL & SIKLUS AKUNTANSI
# =====================================================

with tab_jurnal:
    st.markdown(
        "<div class='fq-card'><h4>Input Transaksi, Tinjau Draf Jurnal & Buku Besar</h4>"
        "<p>Tulis transaksi dengan kalimat biasa (misal: <i>penambahan modal 50.000.000</i>), AI menyusun draf jurnal, "
        "dan sistem memeriksa keseimbangan Debit = Kredit serta menyusun Jurnal Umum, Buku Besar, Neraca Saldo, dan Laporan Keuangan.</p></div>",
        unsafe_allow_html=True
    )

    ls = st.session_state.ledger_state

    col_tx1, col_tx2 = st.columns([3, 1])
    with col_tx1:
        tx_sentence = st.text_input(
            "Kalimat Transaksi",
            value=ls["draft_keterangan"],
            placeholder="Contoh: penambahan modal 50.000.000 atau pembelian perlengkapan tunai 17.000.000"
        )
    with col_tx2:
        tx_date_val = st.date_input("Tanggal Transaksi", value=date.fromisoformat(ls["draft_tanggal"]))

    col_btn_j1, col_btn_j2 = st.columns([1.4, 1.2])
    with col_btn_j1:
        if st.button("Proses dengan AI", type="primary"):
            if not tx_sentence.strip():
                st.warning("Tuliskan kalimat transaksi terlebih dahulu.")
            else:
                with st.spinner("Menyusun draf jurnal..."):
                    ket_bersih, draft_rows = draft_journal_from_sentence(tx_sentence.strip(), tx_date_val.isoformat())
                    ls["draft_keterangan"] = ket_bersih
                    ls["draft_tanggal"] = tx_date_val.isoformat()
                    ls["draft_rows"] = draft_rows
                st.rerun()
    with col_btn_j2:
        if st.button("Isi Contoh Transaksi"):
            ls["draft_keterangan"] = "penambahan modal 50.000.000"
            ls["draft_tanggal"] = date.today().isoformat()
            _, ls["draft_rows"] = draft_journal_from_sentence("penambahan modal 50.000.000", ls["draft_tanggal"])
            st.rerun()

    if ls["draft_rows"]:
        st.markdown("### Tinjau Draf Jurnal")
        st.caption("Periksa Akun, Posisi (debit/kredit), dan Nominal (Rp). Pastikan total Debit = Kredit sebelum diposting.")

        draft_df = pd.DataFrame(ls["draft_rows"])[["Akun", "Posisi", "Nominal"]]
        edited_draft = st.data_editor(
            draft_df,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Akun": st.column_config.TextColumn("Akun", required=True),
                "Posisi": st.column_config.SelectboxColumn("Posisi", options=["debit", "kredit"], required=True),
                "Nominal": st.column_config.NumberColumn("Nominal (Rp)", min_value=0.0, step=1000.0, format="%.0f")
            },
            key="draft_journal_editor"
        )

        tot_d = edited_draft[edited_draft["Posisi"] == "debit"]["Nominal"].sum()
        tot_k = edited_draft[edited_draft["Posisi"] == "kredit"]["Nominal"].sum()
        balanced = abs(tot_d - tot_k) < 0.01

        c_bal1, c_bal2, c_bal3 = st.columns(3)
        c_bal1.metric("Total Debit", f"Rp {tot_d:,.0f}")
        c_bal2.metric("Total Kredit", f"Rp {tot_k:,.0f}")
        c_bal3.metric("Status Keseimbangan", "Seimbang (Debit = Kredit)" if balanced else "Belum Seimbang")

        if st.button("Posting ke Jurnal Umum", type="primary", disabled=not balanced):
            for _, row_item in edited_draft.iterrows():
                acc_name = str(row_item.get("Akun", "")).strip()
                pos_name = str(row_item.get("Posisi", "debit")).strip().lower()
                nom_val = float(row_item.get("Nominal", 0.0) or 0.0)
                if acc_name and nom_val > 0:
                    ls["posted_entries"].append({
                        "Tanggal": ls["draft_tanggal"],
                        "Keterangan": ls["draft_keterangan"],
                        "Akun": acc_name,
                        "Posisi": pos_name,
                        "Nominal": nom_val
                    })
            ls["draft_rows"] = []
            ls["draft_keterangan"] = ""
            record_daily_play()
            profile["total_xp"] += 15
            st.success("Transaksi berhasil diposting ke Jurnal Umum!")
            st.rerun()

    st.divider()
    if not ls["posted_entries"]:
        st.markdown(
            "<div class='fq-card'><h4>Belum ada data</h4>"
            "<p>Tulis transaksi dengan kalimat biasa, lalu AI menyusun draf jurnalnya dan menampilkannya di Jurnal Umum, Buku Besar, Neraca Saldo, serta Laporan Keuangan.</p></div>",
            unsafe_allow_html=True
        )
    else:
        posted_df = pd.DataFrame(ls["posted_entries"])
        sub_jurnal, sub_bukubesar, sub_neraca, sub_laporan = st.tabs([
            "Jurnal Umum",
            "Buku Besar",
            "Neraca Saldo",
            "Laporan Keuangan"
        ])

        with sub_jurnal:
            st.dataframe(posted_df, use_container_width=True)

        with sub_bukubesar:
            accounts = sorted(posted_df["Akun"].unique())
            sel_acc = st.selectbox("Pilih Akun Buku Besar", accounts)
            acc_df = posted_df[posted_df["Akun"] == sel_acc].copy()
            acc_df["Debit"] = acc_df.apply(lambda r: r["Nominal"] if r["Posisi"] == "debit" else 0.0, axis=1)
            acc_df["Kredit"] = acc_df.apply(lambda r: r["Nominal"] if r["Posisi"] == "kredit" else 0.0, axis=1)
            st.dataframe(acc_df[["Tanggal", "Keterangan", "Debit", "Kredit"]], use_container_width=True)

        with sub_neraca:
            summary_rows = []
            for acc in sorted(posted_df["Akun"].unique()):
                d_sum = posted_df[(posted_df["Akun"] == acc) & (posted_df["Posisi"] == "debit")]["Nominal"].sum()
                k_sum = posted_df[(posted_df["Akun"] == acc) & (posted_df["Posisi"] == "kredit")]["Nominal"].sum()
                saldo = d_sum - k_sum
                summary_rows.append({
                    "Akun": acc,
                    "Saldo Debit": saldo if saldo > 0 else 0.0,
                    "Saldo Kredit": abs(saldo) if saldo < 0 else 0.0
                })
            st.dataframe(pd.DataFrame(summary_rows), use_container_width=True)

        with sub_laporan:
            pendapatan = 0.0
            beban = 0.0
            aset = 0.0
            liabilitas_ekuitas = 0.0
            for acc in sorted(posted_df["Akun"].unique()):
                d_sum = posted_df[(posted_df["Akun"] == acc) & (posted_df["Posisi"] == "debit")]["Nominal"].sum()
                k_sum = posted_df[(posted_df["Akun"] == acc) & (posted_df["Posisi"] == "kredit")]["Nominal"].sum()
                cat = ACCOUNT_CATEGORIES.get(acc, "Aset" if d_sum >= k_sum else "Liabilitas")
                if cat == "Pendapatan":
                    pendapatan += (k_sum - d_sum)
                elif cat == "Beban":
                    beban += (d_sum - k_sum)
                elif cat == "Aset":
                    aset += (d_sum - k_sum)
                else:
                    liabilitas_ekuitas += (k_sum - d_sum)

            laba_bersih = pendapatan - beban
            st.dataframe(
                pd.DataFrame([
                    {"Pos Laporan": "Total Pendapatan", "Nilai (Rp)": pendapatan},
                    {"Pos Laporan": "Total Beban", "Nilai (Rp)": beban},
                    {"Pos Laporan": "Laba / (Rugi) Bersih", "Nilai (Rp)": laba_bersih},
                    {"Pos Laporan": "Total Aset", "Nilai (Rp)": aset},
                    {"Pos Laporan": "Total Liabilitas & Ekuitas", "Nilai (Rp)": liabilitas_ekuitas + laba_bersih}
                ]),
                use_container_width=True
            )


# =====================================================
# TAB 4: MODE DOSEN (STEL SOAL SENDIRI / AI + LIHAT HASIL PESERTA)
# =====================================================

with tab_dosen:
    st.markdown(
        "<div class='fq-card'><h4>Mode Dosen — Setel Soal & Pantau Hasil Peserta (Ala Kuis)</h4>"
        "<p>Dosen dapat menyetel soal sendiri secara manual atau dengan bantuan AI, menentukan durasi waktu per soal, "
        "lalu memantau hasil & jawaban peserta yang mengerjakan paket soal tersebut (terpisah dari Mabar).</p></div>",
        unsafe_allow_html=True
    )

    SHARED_STORE = load_shared_store()
    SHARED_EXAMS = SHARED_STORE["dosen_exams"]

    sub_dosen_buat, sub_dosen_hasil = st.tabs([
        "✍️ Setel Soal (Kuis / Ulangan / UTS)",
        "📋 Hasil & Jawaban Peserta"
    ])

    with sub_dosen_buat:
        col_d1, col_d2, col_d3, col_d4, col_d5 = st.columns([1.2, 2, 1.3, 0.9, 1.1])
        with col_d1:
            dosen_type = st.selectbox("Jenis", ["Kuis", "Ulangan", "UTS"], key="dosen_type_sel")
        with col_d2:
            dosen_topic = st.selectbox("Topik", MATERI_AKUNTANSI, key="dosen_topic_sel")
        with col_d3:
            dosen_diff = st.selectbox("Kesulitan", ["Dasar", "Menengah", "Lanjutan / Analisis"], key="dosen_diff_sel")
        with col_d4:
            dosen_count = st.number_input("Jumlah", min_value=1, max_value=50, value=5, step=1, key="dosen_count_sel")
        with col_d5:
            dosen_sec = st.number_input("Detik / Soal", min_value=10, max_value=600, value=60, step=5, key="dosen_sec_sel")

        col_d6, col_d7 = st.columns([2, 1])
        with col_d6:
            dosen_title = st.text_input("Judul Paket Soal", value=f"{dosen_type} - {MATERI_AKUNTANSI[0]}")
        with col_d7:
            dosen_code_inp = st.text_input("Kode Ujian", value=f"DOSEN-{random.randint(100, 999)}")

        col_gen_btn1, col_gen_btn2 = st.columns([1.4, 1.4])
        with col_gen_btn1:
            if st.button("Generate Draf Soal dengan AI"):
                with st.spinner("Menyusun draf soal..."):
                    st.session_state.dosen_draft_questions = generate_quiz_batch(
                        topic=dosen_topic,
                        jenjang="Mahasiswa/i",
                        bahasa=profile["bahasa"],
                        count=int(dosen_count),
                        seed_offset=random.randint(1, 999),
                        assessment_type=dosen_type,
                        difficulty=dosen_diff
                    )
                st.rerun()
        with col_gen_btn2:
            if st.button("Tambah 1 Soal Manual Kosong"):
                st.session_state.dosen_draft_questions.append({
                    "question": "Tuliskan pertanyaan soal akuntansi di sini...",
                    "options": ["Pilihan A", "Pilihan B", "Pilihan C", "Pilihan D"],
                    "correct_index": 0,
                    "explanation": "Tuliskan pembahasan jawaban di sini."
                })
                st.rerun()

        st.markdown("##### Editor / Penyetelan Butir Soal Dosen")
        draft_q_list = st.session_state.dosen_draft_questions
        if not draft_q_list:
            st.caption("Belum ada butir soal di draf. Klik 'Generate Draf Soal dengan AI' atau 'Tambah 1 Soal Manual Kosong'.")
        else:
            letters = ["A", "B", "C", "D"]
            for idx_dq, dq in enumerate(draft_q_list):
                with st.expander(f"Soal #{idx_dq + 1}: {dq['question'][:75]}", expanded=(idx_dq == 0)):
                    dq["question"] = st.text_input(
                        f"Pertanyaan Soal #{idx_dq + 1}",
                        value=dq["question"],
                        key=f"dq_q_{idx_dq}"
                    )
                    c_o1, c_o2 = st.columns(2)
                    with c_o1:
                        dq["options"][0] = st.text_input(f"Opsi A (#{idx_dq + 1})", value=dq["options"][0], key=f"dq_a_{idx_dq}")
                        dq["options"][2] = st.text_input(f"Opsi C (#{idx_dq + 1})", value=dq["options"][2], key=f"dq_c_{idx_dq}")
                    with c_o2:
                        dq["options"][1] = st.text_input(f"Opsi B (#{idx_dq + 1})", value=dq["options"][1], key=f"dq_b_{idx_dq}")
                        dq["options"][3] = st.text_input(f"Opsi D (#{idx_dq + 1})", value=dq["options"][3], key=f"dq_d_{idx_dq}")

                    cur_corr = int(dq.get("correct_index", 0))
                    if cur_corr < 0 or cur_corr > 3:
                        cur_corr = 0
                    chosen_key_letter = st.selectbox(
                        f"Kunci Jawaban Benar (#{idx_dq + 1})",
                        letters,
                        index=cur_corr,
                        key=f"dq_corr_{idx_dq}"
                    )
                    dq["correct_index"] = letters.index(chosen_key_letter)
                    dq["explanation"] = st.text_input(
                        f"Pembahasan (#{idx_dq + 1})",
                        value=dq.get("explanation", ""),
                        key=f"dq_exp_{idx_dq}"
                    )
                    if st.button(f"Hapus Soal #{idx_dq + 1}", key=f"dq_del_{idx_dq}"):
                        st.session_state.dosen_draft_questions.pop(idx_dq)
                        st.rerun()

        if st.button("Simpan & Publikasikan Paket Soal ke Mahasiswa/i", type="primary"):
            if not st.session_state.dosen_draft_questions:
                st.warning("Tambahkan atau generate minimal 1 soal terlebih dahulu.")
            else:
                clean_exam_code = "".join(
                    c for c in dosen_code_inp.strip().upper() if c.isalnum() or c in ("-", "_")
                ) or "DOSEN-101"
                existing_subs = SHARED_EXAMS.get(clean_exam_code, {}).get("submissions", [])
                pkg = {
                    "code": clean_exam_code,
                    "title": dosen_title.strip() or f"{dosen_type} - {dosen_topic}",
                    "assessment_type": dosen_type,
                    "topic": dosen_topic,
                    "difficulty": dosen_diff,
                    "time_per_question": int(dosen_sec),
                    "created_by": profile["nickname"],
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "questions": json.loads(json.dumps(st.session_state.dosen_draft_questions)),
                    "submissions": existing_subs
                }
                SHARED_EXAMS[clean_exam_code] = pkg
                save_shared_store(SHARED_STORE)
                st.session_state.dosen_last_package = pkg
                record_daily_play()
                st.success(f"Paket {dosen_type} kode '{clean_exam_code}' ({int(dosen_sec)} detik/soal) berhasil dipublikasikan!")
                st.rerun()

    with sub_dosen_hasil:
        if not SHARED_EXAMS:
            st.info("Belum ada paket soal Dosen yang dibuat.")
        else:
            ex_list = list(SHARED_EXAMS.keys())
            sel_ex_code = st.selectbox("Pilih Paket Soal untuk Melihat Hasil Peserta", ex_list, key="dosen_res_sel")
            ex_data = SHARED_EXAMS[sel_ex_code]
            subs = ex_data.get("submissions", [])

            st.markdown(
                f"<div class='fq-card'><h4>Rekap Hasil: {ex_data['title']} (Kode: {sel_ex_code})</h4>"
                f"<p>Jenis: {ex_data['assessment_type']} • Jumlah Soal: {len(ex_data['questions'])} • Total Peserta Submit: {len(subs)}</p></div>",
                unsafe_allow_html=True
            )

            if st.button("🔄 Refresh Hasil Peserta"):
                st.rerun()

            if not subs:
                st.warning("Belum ada peserta yang menyelesaikan paket soal ini.")
            else:
                rekap_rows = [
                    {
                        "No": i + 1,
                        "Peserta": s["Peserta"],
                        "Email": s["Email"],
                        "Skor Benar": f"{s['Skor Benar']} / {s['Total Soal']}",
                        "Nilai (%)": s["Nilai (%)"],
                        "Waktu Submit": s["Waktu Submit"]
                    }
                    for i, s in enumerate(subs)
                ]
                st.dataframe(pd.DataFrame(rekap_rows), use_container_width=True)

                peserta_names = [f"{i + 1}. {s['Peserta']} ({s['Waktu Submit']})" for i, s in enumerate(subs)]
                chosen_p_idx = st.selectbox(
                    "Pilih peserta untuk melihat detail jawaban tiap soal:",
                    range(len(peserta_names)),
                    format_func=lambda i: peserta_names[i],
                    key="dosen_detail_peserta_idx"
                )
                detail_ans = subs[chosen_p_idx].get("Detail Jawaban", [])
                if detail_ans:
                    st.dataframe(pd.DataFrame(detail_ans), use_container_width=True)


# =====================================================
# TAB 5: MABAR LINTAS PERANGKAT (WAKTU BEBAS + TERKUNCI)
# =====================================================

with tab_mabar:
    st.markdown(
        "<div class='fq-card'><h4>Mabar Lintas Perangkat (Waktu Bebas & Terkunci Saat Habis)</h4>"
        "<p>1) Host membuat Room, mengatur durasi detik per soal, lalu membagikan Kode Room ke teman. "
        "2) Teman membuka aplikasi di HP/laptop lain, memasukkan Kode Room yang sama, lalu klik Gabung Room. "
        "3) Jika waktu per soal habis, soal otomatis terkunci dan tercatat waktu habis.</p></div>",
        unsafe_allow_html=True
    )

    SHARED_STORE = load_shared_store()
    SHARED_ROOMS = SHARED_STORE["rooms"]

    mc = st.session_state.mabar_client
    default_code = mc["active_room"] or f"AKUN-{random.randint(100, 999)}"

    col_setup1, col_setup2 = st.columns(2)

    with col_setup1:
        st.markdown("#### A. Buat Room Baru (Host)")
        host_room_code = st.text_input("Kode Room Baru", value=default_code, key="host_room_code_inp")
        host_topic = st.selectbox("Topik Mabar", MATERI_AKUNTANSI, key="host_mabar_topic")
        host_jenjang = st.selectbox("Jenjang", ["Siswa", "Mahasiswa/i"], index=0 if profile["jenjang"] == "Siswa" else 1, key="host_mabar_jenjang")
        c_hr1, c_hr2 = st.columns(2)
        with c_hr1:
            host_rounds = st.number_input("Jumlah Soal", min_value=3, max_value=20, value=5, step=1, key="host_mabar_rounds")
        with c_hr2:
            host_sec = st.number_input("Waktu / Soal (detik)", min_value=10, max_value=600, value=60, step=5, key="host_mabar_sec")

        if st.button("Buat & Masuk Room Sekarang", type="primary"):
            clean_code = "".join(c for c in host_room_code.strip().upper() if c.isalnum() or c in ("-", "_")) or "AKUN-888"
            with st.spinner(f"Membuat Room {clean_code} dan menyiapkan soal bersama..."):
                q_list = generate_quiz_batch(
                    topic=host_topic,
                    jenjang=host_jenjang,
                    bahasa=profile["bahasa"],
                    count=int(host_rounds),
                    seed_offset=sum(ord(c) for c in clean_code)
                )
                player_key = f"{profile['nickname']} ({av_emoji})"
                SHARED_ROOMS[clean_code] = {
                    "room_code": clean_code,
                    "host": player_key,
                    "topic": host_topic,
                    "jenjang": host_jenjang,
                    "time_per_question": int(host_sec),
                    "created_at": datetime.now().strftime("%H:%M:%S"),
                    "questions": q_list,
                    "players": {
                        player_key: {
                            "score": 0,
                            "answered": 0,
                            "status": "Sedang Bermain",
                            "updated_at": datetime.now().strftime("%H:%M:%S")
                        }
                    }
                }
                save_shared_store(SHARED_STORE)
                mc["active_room"] = clean_code
                mc["q_index"] = 0
                mc["round_start_ts"] = datetime.now().timestamp()
                mc["history"] = []
                st.query_params["room"] = clean_code
                record_daily_play()
                profile["total_xp"] += 15
                st.rerun()

    with col_setup2:
        st.markdown("#### B. Gabung Room Teman (Dari Perangkat Lain)")
        available_codes = list(SHARED_ROOMS.keys())
        qp_room_now = str(st.query_params.get("room", mc["active_room"])).strip().upper()
        suggested_code = qp_room_now if qp_room_now else (available_codes[-1] if available_codes else "")

        join_code_inp = st.text_input(
            "Masukkan / Konfirmasi Kode Room",
            value=suggested_code,
            placeholder="Contoh: AKUN-888",
            key="join_room_code_inp"
        )
        guest_nickname = st.text_input(
            "Nama Panggilan Kamu di Room",
            value=profile["nickname"],
            key="join_guest_nick_inp"
        )

        if st.button("Gabung Room Teman", type="primary"):
            SHARED_STORE = load_shared_store()
            SHARED_ROOMS = SHARED_STORE["rooms"]
            target_code = "".join(c for c in join_code_inp.strip().upper() if c.isalnum() or c in ("-", "_"))
            if not target_code or target_code not in SHARED_ROOMS:
                st.error(
                    f"Room '{target_code or '-'}' belum ditemukan di server. Pastikan Host sudah klik 'Buat & Masuk Room Sekarang' "
                    f"dan kode room yang dimasukkan sama persis."
                )
            else:
                if guest_nickname.strip():
                    profile["nickname"] = guest_nickname.strip()
                player_key = f"{profile['nickname']} ({av_emoji})"
                room_obj = SHARED_ROOMS[target_code]
                if player_key not in room_obj["players"]:
                    room_obj["players"][player_key] = {
                        "score": 0,
                        "answered": 0,
                        "status": "Sedang Bermain",
                        "updated_at": datetime.now().strftime("%H:%M:%S")
                    }
                save_shared_store(SHARED_STORE)
                mc["active_room"] = target_code
                mc["q_index"] = room_obj["players"][player_key]["answered"]
                mc["round_start_ts"] = datetime.now().timestamp()
                mc["history"] = []
                st.query_params["room"] = target_code
                record_daily_play()
                st.rerun()

        if SHARED_ROOMS:
            st.caption("Room Aktif di Server:")
            for r_code, r_data in list(SHARED_ROOMS.items())[-5:]:
                st.write(f"• Kode: {r_code} — Topik: {r_data['topic']} ({len(r_data['players'])} pemain)")

    active_code = mc.get("active_room", "")
    if active_code and active_code in SHARED_ROOMS:
        room_data = SHARED_ROOMS[active_code]
        player_key = f"{profile['nickname']} ({av_emoji})"
        if player_key not in room_data["players"]:
            room_data["players"][player_key] = {
                "score": 0,
                "answered": 0,
                "status": "Sedang Bermain",
                "updated_at": datetime.now().strftime("%H:%M:%S")
            }
            save_shared_store(SHARED_STORE)

        st.divider()
        col_bar1, col_bar2 = st.columns([3, 1])
        with col_bar1:
            st.success(
                f"Terhubung di Room {active_code} | Topik: {room_data['topic']} | "
                f"Bagikan kode '{active_code}' atau parameter ?room={active_code} ke HP/laptop teman!"
            )
        with col_bar2:
            if st.button("🔄 Refresh Skor & Timer"):
                st.rerun()

        st.code(f"Kode Undangan: {active_code}   |   Parameter Link: ?room={quote(active_code)}", language="text")

        q_list = room_data["questions"]
        total_r = len(q_list)
        q_idx = mc["q_index"]
        my_record = room_data["players"][player_key]
        room_limit_sec = int(room_data.get("time_per_question", 60))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Kode Room", active_code)
        m2.metric("Peserta Aktif", f"{len(room_data['players'])} Orang")
        m3.metric("Progresmu", f"{min(q_idx, total_r)} / {total_r}")
        m4.metric("Skor Kamu", f"{my_record['score']} pts")

        if q_idx < total_r:
            cur_q = q_list[q_idx]
            if not mc.get("round_start_ts"):
                mc["round_start_ts"] = datetime.now().timestamp()
            elapsed_r = max(0, int(datetime.now().timestamp() - mc["round_start_ts"]))
            sisa_detik = max(0, room_limit_sec - elapsed_r)
            mabar_locked = (sisa_detik == 0)
            speed_bonus = max(0, 15 - (elapsed_r // 4)) if not mabar_locked else 0

            st.progress(min(1.0, sisa_detik / max(1, room_limit_sec)))
            st.caption(f"Sisa Waktu Soal Ini: {sisa_detik} detik  |  Potensi Bonus Kecepatan: +{speed_bonus} pts")

            if mabar_locked:
                st.error("Waktu soal telah habis dan soal terkunci! Klik 'Lanjut Soal Berikutnya (Terkunci)' untuk melanjutkan.")

            st.markdown(
                f"<div class='fq-card'><h4>Soal {q_idx + 1} dari {total_r}</h4>"
                f"<p style='color:#0F172A; font-size:1.02rem; font-weight:600; margin-top:6px;'>{cur_q['question']}</p></div>",
                unsafe_allow_html=True
            )

            letters = ["A", "B", "C", "D"]
            mabar_labels = [f"{letters[i]}. {cur_q['options'][i]}" for i in range(4)]
            pilihan_mabar = st.radio(
                "Pilih jawabanmu:",
                mabar_labels,
                key=f"shared_mabar_opt_{active_code}_{player_key}_{q_idx}",
                disabled=mabar_locked
            )

            col_mb1, col_mb2 = st.columns([2, 1])
            with col_mb1:
                if st.button("Kirim Jawaban Mabar", type="primary", disabled=mabar_locked):
                    chosen_i = mabar_labels.index(pilihan_mabar)
                    correct_i = cur_q["correct_index"]
                    if chosen_i == correct_i:
                        earned = 25 + speed_bonus
                        my_record["score"] += earned
                        profile["total_xp"] += 10
                        res_label = f"Benar (+{earned} pts)"
                    else:
                        res_label = f"Salah (Kunci: {letters[correct_i]})"

                    my_record["answered"] = q_idx + 1
                    my_record["updated_at"] = datetime.now().strftime("%H:%M:%S")
                    if q_idx + 1 >= total_r:
                        my_record["status"] = "Selesai"
                    save_shared_store(SHARED_STORE)

                    mc["history"].append({
                        "No": q_idx + 1,
                        "Jawaban Kamu": mabar_labels[chosen_i],
                        "Kunci Jawaban": mabar_labels[correct_i],
                        "Hasil": res_label
                    })
                    mc["q_index"] += 1
                    mc["round_start_ts"] = datetime.now().timestamp()
                    st.rerun()

            with col_mb2:
                if mabar_locked and st.button("Lanjut Soal Berikutnya (Terkunci)"):
                    correct_i = cur_q["correct_index"]
                    my_record["answered"] = q_idx + 1
                    my_record["updated_at"] = datetime.now().strftime("%H:%M:%S")
                    if q_idx + 1 >= total_r:
                        my_record["status"] = "Selesai"
                    save_shared_store(SHARED_STORE)

                    mc["history"].append({
                        "No": q_idx + 1,
                        "Jawaban Kamu": "(Waktu Habis - Terkunci)",
                        "Kunci Jawaban": mabar_labels[correct_i],
                        "Hasil": "Waktu Habis (Terkunci, 0 pts)"
                    })
                    mc["q_index"] += 1
                    mc["round_start_ts"] = datetime.now().timestamp()
                    st.rerun()
        else:
            st.success(f"Kamu telah menyelesaikan seluruh soal di Room {active_code}! Klik 'Refresh Skor & Timer' untuk melihat skor terbaru temanmu.")

        st.markdown("#### 🏆 Papan Peringkat Live Room")
        live_rows = []
        for p_name, p_info in room_data["players"].items():
            live_rows.append({
                "Pemain": p_name,
                "Skor": p_info["score"],
                "Soal Dijawab": f"{p_info['answered']} / {total_r}",
                "Status": p_info["status"],
                "Update Terakhir": p_info["updated_at"]
            })
        live_df = pd.DataFrame(live_rows).sort_values(by=["Skor", "Update Terakhir"], ascending=[False, True]).reset_index(drop=True)
        live_df.index = live_df.index + 1
        st.dataframe(live_df, use_container_width=True)

        if mc["history"]:
            with st.expander("Lihat Detail Jawabanmu di Room Ini"):
                st.dataframe(pd.DataFrame(mc["history"]), use_container_width=True)


# =====================================================
# TAB 6: ANALISIS APBD & ANGGARAN FLEKSIBEL
# =====================================================

with tab_apbd:
    st.markdown(
        "<div class='fq-card'><h4>Analisis APBD & Anggaran Fleksibel (Excel / CSV)</h4>"
        "<p>Unggah file anggaran atau APBD apa saja (.xlsx, .xls, .csv), sesuaikan nama kolomnya, filter tahun, wilayah, "
        "atau jenis pos (Pendapatan, Belanja, Pembiayaan), lalu lihat total anggaran & realisasi, selisih/sisa anggaran, "
        "persentase realisasi, pos tertinggi/terendah, grafik perbandingan, analisis Gemini AI, dan tanya jawab AI.</p></div>",
        unsafe_allow_html=True
    )

    apbd_file = st.file_uploader(
        "1. Unggah file data anggaran / APBD (.xlsx, .xls, atau .csv)",
        type=["xlsx", "xls", "csv"],
        key="apbd_flex_uploader"
    )

    if apbd_file is not None:
        try:
            raw_df = load_uploaded_budget_table(apbd_file)
            raw_df = raw_df.dropna(how="all").copy()
            if raw_df.empty:
                st.warning("File yang diunggah kosong.")
            else:
                cols = list(raw_df.columns)
                st.markdown("#### 2. Pemetaan Kolom Fleksibel")
                c_map1, c_map2, c_map3 = st.columns(3)

                def _guess_idx(keywords: list[str], default: int = 0) -> int:
                    for idx, col_name in enumerate(cols):
                        low = str(col_name).lower()
                        if any(k in low for k in keywords):
                            return idx
                    return min(default, max(0, len(cols) - 1))

                with c_map1:
                    col_kategori = st.selectbox(
                        "Kolom Program / Kategori / Uraian",
                        cols,
                        index=_guess_idx(["kategori", "program", "uraian", "kegiatan", "akun", "category", "pos"]),
                        key="map_kat"
                    )
                with c_map2:
                    col_anggaran = st.selectbox(
                        "Kolom Anggaran / Pagu / Budget",
                        cols,
                        index=_guess_idx(["anggaran", "pagu", "budget", "rencana", "alokasi"], 0),
                        key="map_ang"
                    )
                with c_map3:
                    col_realisasi = st.selectbox(
                        "Kolom Realisasi / Aktual / Actual",
                        cols,
                        index=_guess_idx(["realisasi", "aktual", "actual", "serapan", "terealisasi"], min(1, len(cols) - 1)),
                        key="map_real"
                    )

                c_map4, c_map5, c_map6 = st.columns(3)
                none_choice = ["(Tidak ada / Semua data)"]
                with c_map4:
                    col_wilayah = st.selectbox(
                        "Kolom Pemda / Wilayah (Opsional)",
                        none_choice + cols,
                        index=0,
                        key="map_wil"
                    )
                with c_map5:
                    col_tahun = st.selectbox(
                        "Kolom Tahun Anggaran (Opsional)",
                        none_choice + cols,
                        index=0,
                        key="map_thn"
                    )
                with c_map6:
                    col_jenis = st.selectbox(
                        "Kolom Jenis (Pendapatan/Belanja/Pembiayaan - Opsional)",
                        none_choice + cols,
                        index=0,
                        key="map_jns"
                    )

                work_df = raw_df.copy()

                if col_wilayah != "(Tidak ada / Semua data)":
                    wil_opts = ["Semua Wilayah"] + sorted(work_df[col_wilayah].dropna().astype(str).unique().tolist())
                    sel_wil = st.selectbox("Pilih Pemerintah Daerah / Wilayah", wil_opts, key="flt_wil")
                    if sel_wil != "Semua Wilayah":
                        work_df = work_df[work_df[col_wilayah].astype(str) == sel_wil]

                if col_tahun != "(Tidak ada / Semua data)":
                    thn_opts = ["Semua Tahun"] + sorted(work_df[col_tahun].dropna().astype(str).unique().tolist())
                    sel_thn = st.selectbox("Pilih Tahun Anggaran", thn_opts, key="flt_thn")
                    if sel_thn != "Semua Tahun":
                        work_df = work_df[work_df[col_tahun].astype(str) == sel_thn]

                if col_jenis != "(Tidak ada / Semua data)":
                    jns_opts = ["Semua Jenis"] + sorted(work_df[col_jenis].dropna().astype(str).unique().tolist())
                    sel_jns = st.selectbox("Pilih Jenis Pos Anggaran", jns_opts, key="flt_jns")
                    if sel_jns != "Semua Jenis":
                        work_df = work_df[work_df[col_jenis].astype(str) == sel_jns]

                work_df["_anggaran"] = clean_rupiah_series(work_df[col_anggaran])
                work_df["_realisasi"] = clean_rupiah_series(work_df[col_realisasi])
                work_df["_selisih_sisa"] = work_df["_anggaran"] - work_df["_realisasi"]

                total_ang = float(work_df["_anggaran"].sum())
                total_real = float(work_df["_realisasi"].sum())
                total_sisa = float(work_df["_selisih_sisa"].sum())
                pct_total = (total_real / total_ang * 100.0) if total_ang != 0 else 0.0

                st.markdown("#### 3. Ringkasan Anggaran & Realisasi")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Total Anggaran", f"Rp {total_ang:,.0f}")
                m2.metric("Total Realisasi", f"Rp {total_real:,.0f}")
                m3.metric("Selisih / Sisa Anggaran", f"Rp {total_sisa:,.0f}")
                m4.metric("Persentase Realisasi", f"{pct_total:.2f}%")

                grouped_df = (
                    work_df.groupby(col_kategori, as_index=False)[["_anggaran", "_realisasi", "_selisih_sisa"]]
                    .sum()
                )
                grouped_df["Persentase Realisasi (%)"] = grouped_df.apply(
                    lambda r: round((r["_realisasi"] / r["_anggaran"] * 100.0), 2) if r["_anggaran"] != 0 else 0.0,
                    axis=1
                )
                grouped_df = grouped_df.rename(columns={
                    "_anggaran": "Anggaran",
                    "_realisasi": "Realisasi",
                    "_selisih_sisa": "Selisih / Sisa Anggaran"
                })

                st.dataframe(grouped_df, use_container_width=True)

                st.markdown("#### 4. Identifikasi Realisasi Tertinggi & Terendah")
                valid_pct = grouped_df[grouped_df["Anggaran"] > 0].copy()
                if not valid_pct.empty:
                    top_df = valid_pct.sort_values(by="Persentase Realisasi (%)", ascending=False).head(3)
                    low_df = valid_pct.sort_values(by="Persentase Realisasi (%)", ascending=True).head(3)

                    c_hi, c_lo = st.columns(2)
                    with c_hi:
                        st.markdown("**Realisasi Tertinggi**")
                        st.dataframe(top_df[[col_kategori, "Anggaran", "Realisasi", "Persentase Realisasi (%)"]], use_container_width=True)
                    with c_lo:
                        st.markdown("**Realisasi Terendah**")
                        st.dataframe(low_df[[col_kategori, "Anggaran", "Realisasi", "Persentase Realisasi (%)"]], use_container_width=True)

                st.markdown("#### 5. Grafik Perbandingan Anggaran & Realisasi")
                chart_df = grouped_df.melt(
                    id_vars=[col_kategori],
                    value_vars=["Anggaran", "Realisasi"],
                    var_name="Jenis Nilai",
                    value_name="Jumlah"
                )
                fig_apbd = px.bar(
                    chart_df,
                    x=col_kategori,
                    y="Jumlah",
                    color="Jenis Nilai",
                    barmode="group",
                    title="Perbandingan Anggaran vs. Realisasi per Kategori"
                )
                st.plotly_chart(fig_apbd, use_container_width=True)

                top_txt = ", ".join([f"{r[col_kategori]} ({r['Persentase Realisasi (%)']}%)" for _, r in valid_pct.sort_values(by="Persentase Realisasi (%)", ascending=False).head(3).iterrows()]) if not valid_pct.empty else "-"
                low_txt = ", ".join([f"{r[col_kategori]} ({r['Persentase Realisasi (%)']}%)" for _, r in valid_pct.sort_values(by="Persentase Realisasi (%)", ascending=True).head(3).iterrows()]) if not valid_pct.empty else "-"
                summary_ctx = (
                    f"Nama file: {apbd_file.name}, Jumlah baris: {len(work_df)}, "
                    f"Total Anggaran: Rp {total_ang:,.0f}, Total Realisasi: Rp {total_real:,.0f}, "
                    f"Selisih/Sisa Anggaran: Rp {total_sisa:,.0f}, Persentase Realisasi: {pct_total:.2f}%, "
                    f"Realisasi Tertinggi: {top_txt}, Realisasi Terendah: {low_txt}."
                )

                st.markdown("#### 6. Analisis & Rekomendasi Gemini AI")
                if st.button("Buat Analisis & Rekomendasi AI", type="primary", key="btn_apbd_ai_rec"):
                    with st.spinner("Menyusun analisis dan rekomendasi berbasis data..."):
                        ai_rec = ask_budget_ai(
                            prompt_text="Buatkan analisis menyeluruh atas capaian anggaran, realisasi, sisa anggaran, pos tertinggi/terendah, potensi kendala, dan rekomendasi perbaikan.",
                            summary_context=summary_ctx,
                            bahasa=profile["bahasa"]
                        )
                    st.session_state["apbd_last_rec"] = ai_rec

                if st.session_state.get("apbd_last_rec"):
                    st.markdown(st.session_state["apbd_last_rec"])

                st.markdown("#### 7. Tanya Jawab AI tentang Data yang Diunggah")
                qa_question = st.text_input(
                    "Ajukan pertanyaan spesifik tentang data anggaran/APBD ini:",
                    placeholder="Contoh: Pos mana yang paling perlu dipercepat serapannya dan apa alasannya?",
                    key="apbd_qa_input"
                )
                if st.button("Tanya AI Soal Data Ini", key="btn_apbd_qa"):
                    if qa_question.strip():
                        with st.spinner("Menjawab berdasarkan data yang diunggah..."):
                            qa_ans = ask_budget_ai(
                                prompt_text=qa_question.strip(),
                                summary_context=summary_ctx,
                                bahasa=profile["bahasa"]
                            )
                        st.markdown(qa_ans)
                    else:
                        st.warning("Tuliskan pertanyaan terlebih dahulu.")

        except Exception as e:
            st.error(f"Gagal memproses file: {str(e)}")


# =====================================================
# TAB 7: BAHASA INGGRIS AKUNTANSI
# =====================================================

with tab_english:
    st.markdown(
        "<div class='fq-card'><h4>Belajar Bahasa Inggris Akuntansi</h4>"
        "<p>Pahami istilah-istilah akuntansi dalam bahasa Inggris beserta makna, contoh kalimat, dan penjelasan detail.</p></div>",
        unsafe_allow_html=True
    )

    st.dataframe(
        pd.DataFrame([
            {
                "English Term": item["term"],
                "Istilah Indonesia": item["id_meaning"],
                "Penjelasan": item["explanation"],
                "Contoh Kalimat": item["example"]
            }
            for item in ENGLISH_TERMS_BANK
        ]),
        use_container_width=True
    )

    selected_term = st.selectbox("Pilih istilah untuk dibedah lengkap:", [x["term"] for x in ENGLISH_TERMS_BANK])
    if st.button("Bedah Istilah Ini", type="primary"):
        with st.spinner("Menyiapkan penjelasan istilah..."):
            out_eng, tbl_eng, _ = ask_prof_gemini(
                question=f"Jelaskan istilah akuntansi '{selected_term}', arti padanannya, contoh jurnal/laporan keuangan, dan kesalahan umum.",
                nickname=profile["nickname"],
                jenjang=profile["jenjang"],
                bahasa="Bahasa Indonesia"
            )
        if out_eng:
            st.markdown(out_eng)
            if tbl_eng:
                st.dataframe(pd.DataFrame(tbl_eng), use_container_width=True)
        else:
            item_obj = next((x for x in ENGLISH_TERMS_BANK if x["term"] == selected_term), None)
            if item_obj:
                st.info(f"{item_obj['term']} ({item_obj['id_meaning']}): {item_obj['explanation']} Contoh: {item_obj['example']}")
        record_daily_play()


# =====================================================
# TAB 8: MATERI BACAAN LENGKAP
# =====================================================

with tab_materi:
    st.markdown(
        "<div class='fq-card'><h4>Ruang Baca Materi Akuntansi</h4>"
        "<p>Baca seluruh materi akuntansi langsung di dalam aplikasi—termasuk Analisis Laporan Keuangan, Laporan Keuangan Daerah, "
        "Laporan Keuangan Desa, dan berbagai jenis Laporan Keuangan lainnya.</p></div>",
        unsafe_allow_html=True
    )

    selected_materi = st.selectbox(
        "Pilih materi untuk dibaca & didalami:",
        MATERI_AKUNTANSI,
        key="materi_reader_select"
    )
    info_pilihan = MATERI_DETAILS[selected_materi]

    st.markdown(
        f"<div class='fq-card'>"
        f"<h4>{selected_materi}</h4>"
        f"<p><b>Ringkasan Materi:</b> {info_pilihan['ringkasan']}</p>"
        f"<p style='margin-top:8px;'><b>Poin & Konsep Kunci:</b> {info_pilihan['poin_kunci']}</p>"
        f"<p style='margin-top:8px;'><b>Contoh Penerapan:</b> {info_pilihan['contoh']}</p>"
        f"</div>",
        unsafe_allow_html=True
    )

    if st.button("Buat Penjelasan Bacaan Mendalam Materi Ini", type="primary"):
        with st.spinner(f"Menyusun bahan bacaan lengkap {selected_materi}..."):
            deep_txt, deep_tbl, _ = ask_prof_gemini(
                question=(
                    f"Buatkan bahan bacaan pembelajaran yang jelas, terstruktur, dan mudah dipahami tentang '{selected_materi}' "
                    f"untuk jenjang '{profile['jenjang']}'. Sertakan pengertian, komponen/jenis/rumus utama, contoh kasus/ilustrasi "
                    f"dalam bentuk tabel bila sesuai, serta tips belajar."
                ),
                nickname=profile["nickname"],
                jenjang=profile["jenjang"],
                bahasa=profile["bahasa"]
            )
        if deep_txt:
            st.session_state.materi_deep_read[selected_materi] = {
                "text": deep_txt,
                "table": deep_tbl
            }
            record_daily_play()
            profile["total_xp"] += 10
            st.rerun()

    if selected_materi in st.session_state.materi_deep_read:
        saved_read = st.session_state.materi_deep_read[selected_materi]
        st.markdown(f"<div class='fq-card'><h4>Catatan Bacaan Lengkap: {selected_materi}</h4></div>", unsafe_allow_html=True)
        st.markdown(saved_read["text"])
        if saved_read.get("table"):
            st.dataframe(pd.DataFrame(saved_read["table"]), use_container_width=True)

    with st.expander(f"Lihat Daftar Ringkas Semua {len(MATERI_AKUNTANSI)} Materi Akuntansi"):
        katalog_df = pd.DataFrame([
            {
                "No": i + 1,
                "Materi Akuntansi": m_name,
                "Ringkasan": MATERI_DETAILS[m_name]["ringkasan"],
                "Poin Kunci": MATERI_DETAILS[m_name]["poin_kunci"]
            }
            for i, m_name in enumerate(MATERI_AKUNTANSI)
        ])
        st.dataframe(katalog_df, use_container_width=True)
