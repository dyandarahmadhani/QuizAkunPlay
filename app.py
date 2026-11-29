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
    return {
        "rooms": {},
        "dosen_exams": {},
        "dosen_submissions": []
    }


def load_shared_store() -> dict:
    if not SHARED_FILE_PATH.exists():
        return _default_store()
    try:
        content = SHARED_FILE_PATH.read_text(encoding="utf-8")
        data = json.loads(content)
        if not isinstance(data, dict):
            return _default_store()
        data.setdefault("rooms", {})
        data.setdefault("dosen_exams", {})
        data.setdefault("dosen_submissions", [])
        return data
    except Exception:
        return _default_store()


def save_shared_store(data: dict) -> None:
    try:
        tmp_path = SHARED_FILE_PATH.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, SHARED_FILE_PATH)
    except Exception:
        pass


SHARED_STORE = load_shared_store()
SHARED_ROOMS = SHARED_STORE["rooms"]
SHARED_EXAMS = SHARED_STORE["dosen_exams"]
SHARED_SUBMISSIONS = SHARED_STORE["dosen_submissions"]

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

MATERI_QUESTION_BANK = {
    "Pengantar Akuntansi 1": [
        ("Ayat jurnal penyesuaian untuk pendapatan jasa yang sudah selesai dikerjakan tetapi belum ditagih pada akhir periode mencatat...", ["Piutang Usaha (Debit) dan Pendapatan Jasa (Kredit)", "Pendapatan Jasa (Debit) dan Piutang Usaha (Kredit)", "Kas (Debit) dan Pendapatan Diterima di Muka (Kredit)", "Beban Piutang (Debit) dan Kas (Kredit)"], 0, "Jasa sudah diberikan sehingga pendapatan diakui dan muncul hak tagih berupa Piutang Usaha."),
        ("Pembayaran sewa dibayar di muka yang sejak awal dicatat sebagai Aset akan disesuaikan di akhir periode dengan...", ["Beban Sewa (Debit) dan Sewa Dibayar di Muka (Kredit)", "Sewa Dibayar di Muka (Debit) dan Beban Sewa (Kredit)", "Kas (Debit) dan Beban Sewa (Kredit)", "Utang Sewa (Debit) dan Kas (Kredit)"], 0, "Bagian masa manfaat yang telah berjalan diakui sebagai Beban Sewa dan mengurangi Sewa Dibayar di Muka."),
        ("Jika total Aset naik Rp25.000.000 dan total Liabilitas naik Rp10.000.000 dalam satu periode tanpa prive, maka Ekuitas...", ["Naik Rp15.000.000", "Turun Rp15.000.000", "Naik Rp35.000.000", "Tetap Rp0"], 0, "Dari Aset = Liabilitas + Ekuitas, perubahan Ekuitas = ΔAset - ΔLiabilitas = Rp25.000.000 - Rp10.000.000 = Rp15.000.000."),
        ("Akun manakah yang ditutup ke Ikhtisar Laba Rugi pada akhir periode akuntansi?", ["Beban Gaji dan Pendapatan Jasa", "Perlengkapan dan Piutang Usaha", "Peralatan dan Akumulasi Penyusutan", "Modal Pemilik dan Utang Usaha"], 0, "Akun nominal (pendapatan dan beban) ditutup agar saldonya nol pada awal periode berikutnya."),
        ("Kesalahan mencatat pembelian peralatan kantor secara kredit dengan mendebit Perlengkapan dan mengkredit Utang Usaha menyebabkan...", ["Peralatan understate dan Perlengkapan overstate", "Total Neraca Saldo tidak seimbang", "Kas overstate sebesar nilai transaksi", "Pendapatan overstate pada periode berjalan"], 0, "Nilai debit dan kredit sama sehingga neraca saldo tetap seimbang, tetapi klasifikasi akun asetnya keliru."),
        ("Prinsip pengakuan beban dalam basis akrual menekankan bahwa beban diakui ketika...", ["Sumber daya dikonsumsi/manfaat digunakan untuk menghasilkan pendapatan", "Kas dibayarkan kepada pemasok", "Faktur pajak diterima secara fisik", "Akhir tahun buku tiba"], 0, "Basis akrual mengakui beban pada periode terjadinya manfaat/konsumsi sumber daya, bukan semata saat kas keluar.")
    ],
    "Pengantar Akuntansi 2": [
        ("Dalam sistem persediaan periodik, pembelian barang dagang secara kredit dicatat ke akun...", ["Pembelian", "Persediaan Barang Dagang", "Harga Pokok Penjualan", "Beban Pokok Produksi"], 0, "Sistem periodik menggunakan akun Pembelian selama periode berjalan dan menghitung HPP saat penutupan/stok opname."),
        ("Pada periode harga barang cenderung naik terus-menerus, metode penilaian persediaan yang menghasilkan Harga Pokok Penjualan terendah adalah...", ["FIFO (First-In, First-Out)", "LIFO / rata-rata tertimbang", "Nilai realisasi neto", "Metode laba kotor"], 0, "FIFO mengeluarkan unit lama yang berbiaya lebih rendah terlebih dahulu sebagai HPP, sehingga sisa akhir berisi unit berbiaya lebih tinggi."),
        ("Penghapusan piutang tak tertagih dengan metode cadangan (allowance method) dicatat dengan...", ["Cadangan Kerugian Piutang (Debit) dan Piutang Usaha (Kredit)", "Beban Kerugian Piutang (Debit) dan Piutang Usaha (Kredit)", "Kas (Debit) dan Cadangan Kerugian Piutang (Kredit)", "Piutang Usaha (Debit) dan Cadangan Kerugian Piutang (Kredit)"], 0, "Metode cadangan menghapus piutang dengan mendebit Cadangan Kerugian Piutang dan mengkredit Piutang Usaha tanpa memengaruhi beban saat penghapusan."),
        ("Jurnal khusus yang digunakan khusus untuk mencatat seluruh transaksi penjualan barang dagang secara kredit adalah...", ["Jurnal Penjualan", "Jurnal Penerimaan Kas", "Jurnal Pembelian", "Jurnal Umum"], 0, "Jurnal Penjualan khusus menampung penjualan kredit barang dagang agar posting ke buku besar pembantu piutang efisien."),
        ("Metode garis lurus (straight-line) menghitung beban penyusutan tahunan aset tetap dengan rumus...", ["(Harga Perolehan - Nilai Residu) / Masa Manfaat", "(Harga Perolehan + Nilai Residu) / Masa Manfaat", "Nilai Buku x Tarif Pajak", "Harga Perolehan / Nilai Residu"], 0, "Penyusutan garis lurus membagi selisih harga perolehan dan nilai residu secara merata sepanjang umur manfaat."),
        ("Retur pembelian atas barang dagang yang dibeli secara tunai pada sistem perpetual dicatat dengan...", ["Kas (Debit) dan Persediaan Barang Dagang (Kredit)", "Utang Usaha (Debit) dan Retur Pembelian (Kredit)", "Persediaan Barang Dagang (Debit) dan Kas (Kredit)", "Retur Penjualan (Debit) dan Kas (Kredit)"], 0, "Pada sistem perpetual, retur pembelian mengurangi akun Persediaan Barang Dagang secara langsung dan menambah Kas bila tunai.")
    ],
    "Laporan Keuangan Daerah": [
        ("Komponen laporan keuangan pemerintah daerah yang menyajikan informasi realisasi pendapatan, belanja, transfer, dan pembiayaan dibandingkan anggarannya adalah...", ["Laporan Realisasi Anggaran (LRA)", "Laporan Operasional (LO)", "Laporan Perubahan SAL", "Neraca Daerah"], 0, "LRA menyajikan perbandingan anggaran dan realisasi pos-pos berbasis kas/anggaran dalam satu periode APBD."),
        ("Selisih antara pendapatan-LO dan beban-LO pada entitas pelaporan pemerintah daerah dilaporkan pada...", ["Laporan Operasional (LO)", "Laporan Arus Kas (LAK)", "Laporan Perubahan SAL", "Daftar Aset Tetap"], 0, "Laporan Operasional menyajikan surplus atau defisit operasional berbasis akrual dari kegiatan operasional pemda."),
        ("Pos yang menghubungkan saldo anggaran lebih (SAL) awal dan akhir periode pada pemerintah daerah disajikan dalam...", ["Laporan Perubahan SAL", "Laporan Perubahan Ekuitas", "Laporan Arus Kas", "Catatan atas Laporan Keuangan"], 0, "Laporan Perubahan SAL merinci penggunaan, penambahan, dan koreksi SAL dari awal hingga akhir tahun anggaran."),
        ("Manakah pasangan yang tepat antara basis pencatatan dan komponen laporan keuangan daerah menurut SAP?", ["Basis akrual untuk LO dan Neraca; basis kas untuk LRA", "Basis kas untuk seluruh 7 laporan", "Basis akrual hanya untuk LAK", "Basis kas murni untuk Neraca"], 0, "SAP menerapkan basis akrual untuk LO, Neraca, dan LPE, sedangkan LRA menggunakan basis kas sesuai ketentuan APBD."),
        ("Penjelasan naratif dan rincian pos-pos angka yang tidak cukup dijelaskan di muka laporan keuangan daerah dimuat dalam...", ["Catatan atas Laporan Keuangan (CaLK)", "Laporan Realisasi Anggaran", "Buku Kas Umum", "Surat Pertanggungjawaban"], 0, "CaLK merupakan bagian integral laporan keuangan yang memuat kebijakan akuntansi dan rincian/penjelasan pos laporan."),
        ("Belanja modal pengadaan jalan dan jembatan oleh pemerintah daerah pada basis akrual akan menambah...", ["Aset Tetap pada Neraca", "Beban Persediaan pada LO", "Utang PFK pada Neraca", "Ekuitas SAL pada LRA"], 0, "Pengeluaran untuk memperoleh aset tetap yang memenuhi kriteria kapitalisasi diakui sebagai Aset Tetap di Neraca.")
    ],
    "Laporan Keuangan Desa": [
        ("Dokumen keuangan desa yang memuat rencana pendapatan, belanja, dan pembiayaan desa untuk satu tahun anggaran disebut...", ["APBDes", "Neraca Saldo Desa", "Jurnal Penutup Desa", "Laporan Arus Kas Desa"], 0, "APBDes adalah rencana keuangan tahunan pemerintahan desa yang dibahas dan disepakati bersama BPD."),
        ("Laporan Realisasi Pelaksanaan APBDes disampaikan oleh Kepala Desa kepada Bupati/Wali Kota paling sedikit pada...", ["Akhir semester pertama dan akhir tahun anggaran", "Setiap awal bulan berjalan", "Setiap triwulan genap saja", "Akhir masa jabatan kepala desa"], 0, "Laporan realisasi pelaksanaan APBDes disusun dan disampaikan per semester serta akhir tahun anggaran."),
        ("Catatan kronologis seluruh penerimaan dan pengeluaran kas desa baik tunai maupun nontunai dicatat dalam...", ["Buku Kas Umum (BKU)", "Kartu Inventaris Ruangan", "Daftar Susunan Pengurus", "Berita Acara Musdes"], 0, "BKU menjadi buku utama penatausahaan kas desa yang mencatat seluruh transaksi kas masuk dan keluar."),
        ("Penerimaan Dana Desa dari RKUN ke rekening kas desa diperlakukan sebagai pos...", ["Pendapatan Desa pada APBDes", "Utang Jangka Panjang Desa", "Modal Disetor Perangkat Desa", "Beban Hibah Luar Negeri"], 0, "Dana Desa merupakan salah satu sumber pendapatan desa yang dianggarkan dan direalisasikan dalam APBDes."),
        ("Jika realisasi belanja desa lebih kecil daripada anggaran belanja desa pada satu kegiatan, selisihnya menunjukkan...", ["Terdapat sisa anggaran kegiatan yang tidak terserap", "Terjadi defisit kas wajib bayar", "Kesalahan pencatatan saldo awal", "Kewajiban pengembalian seluruh pendapatan"], 0, "Realisasi di bawah pagu anggaran berarti ada sisa anggaran/penghematan atau kegiatan belum terserap penuh.")
    ],
    "Analisis Laporan Keuangan": [
        ("Rasio keuangan yang mengukur kemampuan perusahaan memenuhi kewajiban jangka pendek menggunakan aset lancarnya adalah...", ["Rasio Likuiditas (Current Ratio)", "Rasio Solvabilitas (Debt to Equity Ratio)", "Gross Profit Margin", "Price to Earnings Ratio"], 0, "Rasio likuiditas menilai kecukupan aset lancar untuk melunasi kewajiban jangka pendek yang jatuh tempo."),
        ("Analisis common-size pada laporan laba rugi umumnya menyatakan setiap pos sebagai persentase dari...", ["Penjualan / Pendapatan Neto", "Total Aset Lancar", "Laba Bersih Setelah Pajak", "Modal Saham Biasa"], 0, "Analisis vertikal/common-size pada laporan laba rugi membandingkan tiap pos terhadap penjualan/pendapatan bersih (100%)."),
        ("Kenaikan Debt to Equity Ratio (DER) yang tajam tanpa diimbangi arus kas operasi yang kuat mengindikasikan...", ["Peningkatan ketergantungan pada pendanaan utang dan risiko keuangan", "Peningkatan likuiditas kas jangka pendek", "Penurunan beban bunga secara otomatis", "Efisiensi perputaran piutang yang selalu membaik"], 0, "DER yang lebih tinggi berarti proporsi utang terhadap ekuitas meningkat sehingga beban tetap/risiko solvabilitas membesar."),
        ("Return on Equity (ROE) mengukur tingkat pengembalian yang dihasilkan bagi...", ["Pemegang ekuitas / pemilik modal", "Kreditur obligasi jangka panjang", "Pemasok bahan baku", "Otoritas pajak"], 0, "ROE membandingkan laba bersih dengan ekuitas pemegang saham untuk menilai imbal hasil atas modal pemilik."),
        ("Quick Ratio (Acid-Test Ratio) mengecualikan persediaan dari aset lancar karena...", ["Persediaan relatif lebih lama dikonversi menjadi kas dibanding kas dan piutang", "Persediaan selalu bernilai nol", "Persediaan termasuk kewajiban lancar", "Persediaan tidak tercatat di neraca"], 0, "Quick Ratio menguji kemampuan bayar cepat dengan mengesampingkan persediaan yang butuh waktu penjualan/penagihan.")
    ]
}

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
    preferred = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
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
    for d in discovered:
        if ("flash" in d or "pro" in d) and d not in ordered:
            ordered.append(d)
    for p in preferred:
        if p not in ordered:
            ordered.append(p)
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
                last_err = f"[{model_id}] {str(e)}"
                if ("503" in last_err or "UNAVAILABLE" in last_err or "429" in last_err) and attempt == 0:
                    time.sleep(1.0)
                    continue
                break

    return "", [], last_err


def _build_topic_specific_fallbacks(topic: str, jenjang: str, assessment_type: str, difficulty: str) -> list[dict]:
    items = []
    if topic in MATERI_QUESTION_BANK:
        for q_txt, opts, corr_i, exp_txt in MATERI_QUESTION_BANK[topic]:
            correct_ans = opts[corr_i]
            opts_copy = opts[:]
            random.shuffle(opts_copy)
            items.append({
                "question": f"[{topic} • {assessment_type} - {difficulty}] {q_txt}",
                "options": opts_copy,
                "correct_index": opts_copy.index(correct_ans),
                "explanation": exp_txt
            })

    detail = MATERI_DETAILS.get(topic, {})
    ringkasan = detail.get("ringkasan", f"Konsep utama {topic}.")
    poin_kunci = detail.get("poin_kunci", f"Penerapan {topic}.")
    contoh = detail.get("contoh", f"Ilustrasi kasus {topic}.")

    extra_bank = [
        (
            f"Dalam studi kasus {topic} untuk {jenjang}, fokus utama yang paling tepat dalam menerapkan '{poin_kunci.split(',')[0].strip()}' adalah...",
            [
                f"Menyesuaikan perlakuan akuntansi dengan {poin_kunci.split(',')[0].strip()} secara konsisten",
                "Menghapus pos yang belum memiliki bukti transaksi",
                "Menyamakan seluruh jurnal tanpa melihat substansi akun",
                "Menunda pencatatan hingga periode berikutnya tanpa alasan"
            ],
            0,
            f"Pada {topic}, penerapan '{poin_kunci.split(',')[0].strip()}' harus konsisten dengan substansi transaksi."
        ),
        (
            f"Perhatikan ilustrasi {topic}: {contoh} — perlakuan yang sesuai dengan prinsip materi ini adalah...",
            [
                f"Mencatat sesuai mekanisme {topic} dan memverifikasi bukti pendukungnya",
                "Mencatat hanya di buku catatan pribadi tanpa jurnal",
                "Mengabaikan dampak pada akun terkait",
                "Menghitung saldo tanpa memperhatikan klasifikasi pos"
            ],
            0,
            f"Ilustrasi tersebut menegaskan pentingnya pencatatan tepat pada {topic}: {ringkasan}"
        ),
        (
            f"Apa perbedaan mendasar ketika mengevaluasi {topic} pada tingkat {difficulty} dibanding sekadar menghafal definisi?",
            [
                "Mampu menghubungkan konsep, klasifikasi, dan dampaknya terhadap pelaporan/keputusan",
                "Cukup menghafal satu istilah tanpa memahami alurnya",
                "Tidak perlu memperhatikan ketepatan akun atau periode",
                "Menggunakan satu format laporan untuk semua kondisi"
            ],
            0,
            f"Evaluasi {topic} menuntut pemahaman hubungan antarpos serta ketepatan penerapan pada kasus nyata."
        ),
        (
            f"Jika ditemukan kekeliruan saat menyusun atau menelaah {topic}, tindakan korektif yang paling tepat adalah...",
            [
                "Melakukan penelusuran bukti, koreksi sesuai aturan, dan dokumentasi yang jelas",
                "Menutup-nutupi selisih agar angka tampak sama",
                "Menghapus seluruh data periode sebelumnya",
                "Mengabaikan catatan audit"
            ],
            0,
            "Koreksi yang akuntabel selalu didasarkan pada bukti pendukung dan prosedur pencatatan yang benar."
        )
    ]

    for q_txt, opts, corr_i, exp_txt in extra_bank:
        correct_ans = opts[corr_i]
        opts_copy = opts[:]
        random.shuffle(opts_copy)
        items.append({
            "question": f"[{topic} • {assessment_type} - {difficulty}] {q_txt}",
            "options": opts_copy,
            "correct_index": opts_copy.index(correct_ans),
            "explanation": exp_txt
        })

    return items


def generate_quiz_batch(
    topic: str,
    jenjang: str,
    bahasa: str,
    count: int,
    seed_offset: int = 0,
    assessment_type: str = "Kuis",
    difficulty: str = "Menengah",
    existing_questions: list[str] | None = None
) -> list[dict]:
    seen_texts = {q.strip().lower() for q in (existing_questions or []) if isinstance(q, str)}
    detail = MATERI_DETAILS.get(topic, {})
    ringkasan = detail.get("ringkasan", "")
    poin_kunci = detail.get("poin_kunci", "")

    avoid_hint = ""
    if seen_texts:
        sample_seen = list(seen_texts)[:12]
        avoid_hint = "Jangan ulangi atau memiripkan soal-soal berikut:\n- " + "\n- ".join(sample_seen)

    prompt = f"""
Buatlah tepat {count} soal pilihan ganda yang BERBEDA-BEDA (tidak ada soal yang mirip atau berulang)
untuk asesmen jenis "{assessment_type}" dengan tingkat kesulitan "{difficulty}"
pada topik spesifik "{topic}" untuk jenjang "{jenjang}" dalam bahasa "{bahasa}".

Konteks khusus materi "{topic}":
- Ringkasan: {ringkasan}
- Poin kunci: {poin_kunci}

{avoid_hint}

Aturan penting:
1. Tiap soal harus menguji aspek berbeda dari materi "{topic}" (bukan sekadar mengganti nama orang/perusahaan pada soal yang sama).
2. Setiap soal memiliki 4 pilihan jawaban (tanpa awalan huruf/simbol di dalam teks opsi).
3. Letakkan jawaban yang benar di posisi indeks acak (0, 1, 2, atau 3).
4. Sertakan penjelasan singkat dan jelas.
5. Kembalikan HANYA JSON valid dengan format list of objects:
[
  {{
    "question": "Pertanyaan...",
    "options": ["Opsi 1", "Opsi 2", "Opsi 3", "Opsi 4"],
    "correct_index": 2,
    "explanation": "Penjelasan..."
  }}
]
Seed unik: {seed_offset}-{random.randint(10000, 99999)}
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
                    q_clean = clean_ai_text(str(item.get("question", "")))
                    if not q_clean or q_clean.lower() in seen_texts:
                        continue
                    corr_idx = int(item.get("correct_index", 0))
                    if corr_idx < 0 or corr_idx > 3:
                        corr_idx = 0

                    correct_text = opts[corr_idx]
                    shuffled_opts = opts[:]
                    random.shuffle(shuffled_opts)

                    questions.append({
                        "question": q_clean,
                        "options": shuffled_opts,
                        "correct_index": shuffled_opts.index(correct_text),
                        "explanation": clean_ai_text(str(item.get("explanation", "Penjelasan konsep akuntansi.")))
                    })
                    seen_texts.add(q_clean.lower())
                    if len(questions) >= count:
                        break
            if len(questions) >= count:
                break
        except Exception:
            continue

    fallback_pool = _build_topic_specific_fallbacks(topic, jenjang, assessment_type, difficulty)
    random.shuffle(fallback_pool)

    idx = 0
    while len(questions) < count:
        base_q = fallback_pool[idx % len(fallback_pool)].copy()
        q_str = base_q["question"]
        if q_str.lower() in seen_texts:
            q_str = f"{q_str} (Kasus #{idx + 1})"
        base_q["question"] = q_str
        questions.append(base_q)
        seen_texts.add(q_str.lower())
        idx += 1

    return questions[:count]


def generate_unique_quiz_set(
    topic: str,
    jenjang: str,
    bahasa: str,
    total_count: int,
    base_seed: int = 0,
    assessment_type: str = "Kuis",
    difficulty: str = "Menengah"
) -> list[dict]:
    collected: list[dict] = []
    seen_questions: list[str] = []
    remaining = int(total_count)
    batch_num = 0
    max_batches = max(3, (total_count // 5) + 4)

    while remaining > 0 and batch_num < max_batches:
        take = min(5, remaining)
        batch = generate_quiz_batch(
            topic=topic,
            jenjang=jenjang,
            bahasa=bahasa,
            count=take,
            seed_offset=base_seed + batch_num * 37,
            assessment_type=assessment_type,
            difficulty=difficulty,
            existing_questions=seen_questions
        )
        for q_obj in batch:
            q_low = q_obj["question"].strip().lower()
            if q_low not in {x.lower() for x in seen_questions}:
                collected.append(q_obj)
                seen_questions.append(q_obj["question"])
                if len(collected) >= total_count:
                    break
        remaining = total_count - len(collected)
        batch_num += 1

    return collected[:total_count]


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


def _fallback_budget_analysis(summary_context: str, prompt_text: str) -> str:
    return (
        f"Catatan Koneksi AI: Layanan Gemini AI sedang tidak dapat dihubungi saat ini, "
        f"sehingga berikut ringkasan analitis otomatis dari data yang sedang aktif:\n"
        f"- Ringkasan Data: {summary_context}\n"
        f"- Fokus Pertanyaan/Permintaan: {prompt_text}\n"
        f"- Evaluasi & Rekomendasi: Periksa pos dengan persentase realisasi terendah untuk mengidentifikasi "
        f"hambatan administratif, pengadaan, atau jadwal pelaksanaan kegiatan, serta pastikan pos ber-realisasi tinggi "
        f"tetap sesuai pagu dan dokumen pertanggungjawaban."
    )


def ask_budget_ai(prompt_text: str, summary_context: str, bahasa: str) -> tuple[str, str | None]:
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
    last_err = None
    for model_id in resolve_active_gemini_models():
        for attempt in range(2):
            try:
                resp = client.models.generate_content(model=model_id, contents=full_prompt)
                txt = (resp.text or "").strip()
                if txt:
                    return clean_ai_text(txt), None
            except Exception as e:
                last_err = f"[{model_id}] {str(e)}"
                if ("503" in last_err or "UNAVAILABLE" in last_err or "429" in last_err) and attempt == 0:
                    time.sleep(1.0)
                    continue
                break

    return _fallback_budget_analysis(summary_context, prompt_text), last_err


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
        "time_limit_sec": 60,
        "topic": MATERI_AKUNTANSI[0],
        "jenjang": "Mahasiswa/i",
        "assessment_type": "Kuis",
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

if "dosen_last_package" not in st.session_state:
    st.session_state.dosen_last_package = None

if "materi_deep_read" not in st.session_state:
    st.session_state.materi_deep_read = {}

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
# TAB 1: KUIS & PAKET SOAL DOSEN
# =====================================================

with tab_quiz:
    st.markdown(
        "<div class='fq-card'><h4>Mode Kuis & Ujian Akuntansi</h4>"
        "<p>Pilih jumlah soal sampai 100 soal, jenjang Siswa atau Mahasiswa/i, atau muat paket soal Kuis/Ulangan/UTS buatan Dosen.</p></div>",
        unsafe_allow_html=True
    )

    SHARED_STORE = load_shared_store()
    SHARED_EXAMS = SHARED_STORE["dosen_exams"]
    SHARED_SUBMISSIONS = SHARED_STORE["dosen_submissions"]

    qs = st.session_state.quiz_state
    qp_exam = str(st.query_params.get("exam", "")).strip().upper()

    st.markdown("#### Akses Paket Soal / Ulangan / UTS dari Dosen")
    if SHARED_EXAMS:
        exam_codes = list(SHARED_EXAMS.keys())
        default_ex_idx = exam_codes.index(qp_exam) if qp_exam in exam_codes else 0
        chosen_exam_code = st.selectbox("Pilih Paket Soal Dosen yang Tersedia", exam_codes, index=default_ex_idx)
        ex_obj = SHARED_EXAMS[chosen_exam_code]
        st.info(
            f"Kode: {chosen_exam_code} | Judul: {ex_obj['title']} | Jenis: {ex_obj['assessment_type']} | "
            f"Topik: {ex_obj['topic']} | Waktu: {ex_obj.get('time_limit_sec', 60)} dtk/soal ({len(ex_obj['questions'])} soal)"
        )
        if st.button("Mulai Paket Soal Dosen Ini", type="primary"):
            st.session_state.quiz_state = {
                "active": True,
                "finished": False,
                "exam_code": chosen_exam_code,
                "time_limit_sec": int(ex_obj.get("time_limit_sec", 60)),
                "topic": ex_obj["topic"],
                "jenjang": "Mahasiswa/i",
                "assessment_type": ex_obj["assessment_type"],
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
        st.caption("Belum ada paket soal Dosen yang tersimpan. Dosen bisa membuatnya di tab 'Mode Dosen (Soal & Hasil Peserta)'.")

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
        q_sec = st.number_input("Waktu / Soal (detik)", min_value=10, max_value=300, value=60, step=5, key="quiz_sec_input")

    if st.button("Mulai Kuis Baru"):
        with st.spinner(f"Menyiapkan {int(q_count)} soal unik untuk {q_topic}..."):
            all_q = generate_unique_quiz_set(
                topic=q_topic,
                jenjang=q_jenjang,
                bahasa=profile["bahasa"],
                total_count=int(q_count),
                base_seed=random.randint(100, 99999),
                assessment_type="Kuis",
                difficulty="Menengah"
            )

            st.session_state.quiz_state = {
                "active": True,
                "finished": False,
                "exam_code": None,
                "time_limit_sec": int(q_sec),
                "topic": q_topic,
                "jenjang": q_jenjang,
                "assessment_type": "Kuis",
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
        limit_sec = int(qs.get("time_limit_sec", 60))
        elapsed = int(datetime.now().timestamp() - (qs["q_start_ts"] or datetime.now().timestamp()))
        remaining_sec = max(0, limit_sec - elapsed)
        time_up = remaining_sec <= 0

        st.progress((idx + 1) / qs["total_questions"])
        c_info1, c_info2, c_info3 = st.columns(3)
        c_info1.metric("Soal", f"{idx + 1} / {qs['total_questions']}")
        c_info2.metric("Skor", f"{qs['score']} Benar")
        c_info3.metric("Sisa Waktu", f"{remaining_sec} detik")

        st.markdown(f"<div class='fq-card'><h4>{q_item['question']}</h4></div>", unsafe_allow_html=True)

        letters = ["A", "B", "C", "D"]
        labeled_options = [f"{letters[i]}. {q_item['options'][i]}" for i in range(4)]

        if not time_up:
            chosen_label = st.radio("Pilih jawabanmu:", labeled_options, key=f"q_radio_{idx}")
            if st.button("Kirim Jawaban", type="primary"):
                chosen_idx = labeled_options.index(chosen_label)
                is_correct = (chosen_idx == q_item["correct_index"])
                if is_correct:
                    qs["score"] += 1
                    profile["total_xp"] += 10

                qs["answers_log"].append({
                    "No": idx + 1,
                    "Pertanyaan": q_item["question"],
                    "Jawaban Peserta": labeled_options[chosen_idx],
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
        else:
            st.error("Waktu soal telah habis! Soal dikunci — silakan lanjut ke soal berikutnya.")
            if st.button("Lanjut ke Soal Berikutnya", type="primary"):
                qs["answers_log"].append({
                    "No": idx + 1,
                    "Pertanyaan": q_item["question"],
                    "Jawaban Peserta": "(Waktu Habis - Terkunci)",
                    "Kunci Jawaban": labeled_options[q_item["correct_index"]],
                    "Status": "Waktu Habis",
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

        if qs.get("exam_code") and not qs.get("submitted_to_dosen"):
            SHARED_SUBMISSIONS.append({
                "Waktu": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Kode Ujian": qs["exam_code"],
                "Jenis": qs["assessment_type"],
                "Topik": qs["topic"],
                "Peserta": profile["nickname"],
                "Skor Benar": benar,
                "Total Soal": total_q,
                "Nilai (%)": persen,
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
                    ans_t, tbl_t, err_t = ask_prof_gemini(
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
                if err_t:
                    st.caption(f"Detail teknis koneksi: {err_t}")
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
                st.caption(f"Detail teknis koneksi: {err_msg}")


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
# TAB 4: MODE DOSEN (SETELAN SOAL & HASIL PESERTA)
# =====================================================

with tab_dosen:
    st.markdown(
        "<div class='fq-card'><h4>Mode Dosen — Setelan Soal & Jawaban/Hasil Peserta</h4>"
        "<p>Kelola setelan paket soal Kuis, Ulangan, atau UTS untuk peserta, lalu pantau jawaban dan hasil peserta "
        "secara terpisah dari Mabar.</p></div>",
        unsafe_allow_html=True
    )

    SHARED_STORE = load_shared_store()
    SHARED_EXAMS = SHARED_STORE["dosen_exams"]
    SHARED_SUBMISSIONS = SHARED_STORE["dosen_submissions"]

    dosen_sub_setelan, dosen_sub_hasil = st.tabs([
        "⚙️ Setelan Soal Dosen",
        "📋 Jawaban & Hasil Peserta"
    ])

    with dosen_sub_setelan:
        col_d1, col_d2, col_d3, col_d4, col_d5 = st.columns(5)
        with col_d1:
            dosen_type = st.selectbox("Jenis Asesmen", ["Kuis", "Ulangan", "UTS"], key="dosen_type_sel")
        with col_d2:
            dosen_topic = st.selectbox("Topik / Materi", MATERI_AKUNTANSI, key="dosen_topic_sel")
        with col_d3:
            dosen_diff = st.selectbox("Tingkat Kesulitan", ["Dasar", "Menengah", "Lanjutan / Analisis"], key="dosen_diff_sel")
        with col_d4:
            dosen_count = st.number_input("Jumlah Soal", min_value=1, max_value=50, value=10, step=1, key="dosen_count_sel")
        with col_d5:
            dosen_sec = st.number_input("Waktu / Soal (detik)", min_value=10, max_value=300, value=60, step=5, key="dosen_sec_sel")

        col_d6, col_d7 = st.columns([2, 1])
        with col_d6:
            dosen_title = st.text_input("Judul Paket Soal", value=f"{dosen_type} - {dosen_topic}")
        with col_d7:
            dosen_code_inp = st.text_input("Kode Paket Soal", value=f"DOSEN-{random.randint(100, 999)}")

        if st.button("Simpan Setelan & Generate Soal", type="primary"):
            clean_exam_code = "".join(c for c in dosen_code_inp.strip().upper() if c.isalnum() or c in ("-", "_")) or "DOSEN-101"
            with st.spinner(f"Menyusun {int(dosen_count)} soal unik {dosen_type} ({dosen_topic})..."):
                generated_items = generate_unique_quiz_set(
                    topic=dosen_topic,
                    jenjang="Mahasiswa/i",
                    bahasa=profile["bahasa"],
                    total_count=int(dosen_count),
                    base_seed=sum(ord(x) for x in clean_exam_code) + random.randint(10, 999),
                    assessment_type=dosen_type,
                    difficulty=dosen_diff
                )

                pkg = {
                    "code": clean_exam_code,
                    "title": dosen_title.strip() or f"{dosen_type} - {dosen_topic}",
                    "assessment_type": dosen_type,
                    "topic": dosen_topic,
                    "difficulty": dosen_diff,
                    "time_limit_sec": int(dosen_sec),
                    "created_by": profile["nickname"],
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "questions": generated_items
                }
                SHARED_EXAMS[clean_exam_code] = pkg
                save_shared_store(SHARED_STORE)
                st.session_state.dosen_last_package = pkg
                record_daily_play()
                st.success(f"Paket '{clean_exam_code}' tersimpan! Peserta bisa memuatnya di tab Kuis.")
                st.rerun()

        active_pkg = st.session_state.dosen_last_package or (list(SHARED_EXAMS.values())[-1] if SHARED_EXAMS else None)
        if active_pkg:
            st.markdown(
                f"<div class='fq-card'><h4>Setelan Aktif: {active_pkg['title']} (Kode: {active_pkg['code']})</h4>"
                f"<p>Jenis: {active_pkg['assessment_type']} • Topik: {active_pkg['topic']} • "
                f"Kesulitan: {active_pkg['difficulty']} • Waktu: {active_pkg.get('time_limit_sec', 60)} dtk/soal • "
                f"Jumlah: {len(active_pkg['questions'])} Soal</p></div>",
                unsafe_allow_html=True
            )
            st.code(f"Kode Paket: {active_pkg['code']}   |   Link Parameter: ?exam={quote(active_pkg['code'])}", language="text")

            letters = ["A", "B", "C", "D"]
            key_rows = []
            for i_q, item_q in enumerate(active_pkg["questions"], start=1):
                corr_i = item_q["correct_index"]
                key_rows.append({
                    "No": i_q,
                    "Soal": item_q["question"],
                    "Opsi A": item_q["options"][0],
                    "Opsi B": item_q["options"][1],
                    "Opsi C": item_q["options"][2],
                    "Opsi D": item_q["options"][3],
                    "Kunci": f"{letters[corr_i]}. {item_q['options'][corr_i]}",
                    "Pembahasan": item_q["explanation"]
                })
            st.dataframe(pd.DataFrame(key_rows), use_container_width=True)

    with dosen_sub_hasil:
        if st.button("🔄 Refresh Hasil Peserta"):
            st.rerun()

        if not SHARED_SUBMISSIONS:
            st.info("Belum ada peserta yang menyelesaikan paket soal Dosen. Setelah peserta selesai mengerjakan paket soal di tab Kuis, hasilnya tampil di sini.")
        else:
            all_codes = sorted({s.get("Kode Ujian", "-") for s in SHARED_SUBMISSIONS})
            filter_code = st.selectbox("Filter Berdasarkan Kode Paket", ["Semua Kode"] + all_codes, key="dosen_res_filter")
            filtered_subs = [
                s for s in SHARED_SUBMISSIONS
                if filter_code == "Semua Kode" or s.get("Kode Ujian") == filter_code
            ]

            recap_rows = [
                {
                    "Waktu": s.get("Waktu"),
                    "Kode Ujian": s.get("Kode Ujian"),
                    "Jenis": s.get("Jenis"),
                    "Topik": s.get("Topik"),
                    "Peserta": s.get("Peserta"),
                    "Benar": s.get("Skor Benar"),
                    "Total Soal": s.get("Total Soal"),
                    "Nilai (%)": s.get("Nilai (%)")
                }
                for s in filtered_subs
            ]
            st.dataframe(pd.DataFrame(recap_rows), use_container_width=True)

            sub_labels = [
                f"{idx + 1}. {s.get('Peserta')} — {s.get('Kode Ujian')} (Nilai {s.get('Nilai (%)')}%)"
                for idx, s in enumerate(filtered_subs)
            ]
            if sub_labels:
                chosen_sub_idx = st.selectbox("Pilih peserta untuk melihat detail jawaban per soal:", range(len(sub_labels)), format_func=lambda i: sub_labels[i])
                chosen_sub = filtered_subs[chosen_sub_idx]
                if chosen_sub.get("Detail Jawaban"):
                    st.dataframe(pd.DataFrame(chosen_sub["Detail Jawaban"]), use_container_width=True)


# =====================================================
# TAB 5: MABAR LINTAS PERANGKAT (LOBBY TUNGGU + WAKTU BEBAS + TERKUNCI)
# =====================================================

with tab_mabar:
    st.markdown(
        "<div class='fq-card'><h4>Mabar Lintas Perangkat (Lobby Bersama & Waktu Terkunci)</h4>"
        "<p>1) Host membuat Room dan mengatur lama waktu per soal sesuai keinginan. "
        "2) Teman-teman masuk ke Lobby dulu dan menunggu bersamaan. "
        "3) Host menekan <b>Mulai Pertandingan Sekarang</b> agar semua mulai bareng, dan soal otomatis terkunci saat waktu habis.</p></div>",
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
        col_hr1, col_hr2 = st.columns(2)
        with col_hr1:
            host_rounds = st.number_input("Jumlah Soal Mabar", min_value=1, max_value=30, value=10, step=1, key="host_mabar_rounds")
        with col_hr2:
            host_sec = st.number_input("Waktu / Soal (detik)", min_value=5, max_value=300, value=45, step=5, key="host_mabar_sec")

        if st.button("Buat Room (Masuk Lobby Tunggu)", type="primary"):
            clean_code = "".join(c for c in host_room_code.strip().upper() if c.isalnum() or c in ("-", "_")) or "AKUN-888"
            with st.spinner(f"Menyiapkan {int(host_rounds)} soal unik {host_topic} untuk Room {clean_code}..."):
                q_list = generate_unique_quiz_set(
                    topic=host_topic,
                    jenjang=host_jenjang,
                    bahasa=profile["bahasa"],
                    total_count=int(host_rounds),
                    base_seed=sum(ord(c) for c in clean_code) + random.randint(1, 999),
                    assessment_type="Mabar",
                    difficulty="Menengah"
                )
                player_key = f"{profile['nickname']} ({av_emoji})"
                SHARED_ROOMS[clean_code] = {
                    "room_code": clean_code,
                    "host": player_key,
                    "topic": host_topic,
                    "jenjang": host_jenjang,
                    "time_limit_sec": int(host_sec),
                    "started": False,
                    "started_at_ts": None,
                    "created_at": datetime.now().strftime("%H:%M:%S"),
                    "questions": q_list,
                    "players": {
                        player_key: {
                            "score": 0,
                            "answered": 0,
                            "status": "Menunggu di Lobby",
                            "updated_at": datetime.now().strftime("%H:%M:%S")
                        }
                    }
                }
                save_shared_store(SHARED_STORE)
                mc["active_room"] = clean_code
                mc["q_index"] = 0
                mc["round_start_ts"] = None
                mc["history"] = []
                st.query_params["room"] = clean_code
                record_daily_play()
                profile["total_xp"] += 15
                st.rerun()

    with col_setup2:
        st.markdown("#### B. Gabung Room Teman")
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
                    f"Room '{target_code or '-'}' belum ditemukan di server. Pastikan Host sudah klik 'Buat Room (Masuk Lobby Tunggu)' "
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
                        "status": "Sedang Bermain" if room_obj.get("started") else "Menunggu di Lobby",
                        "updated_at": datetime.now().strftime("%H:%M:%S")
                    }
                save_shared_store(SHARED_STORE)
                mc["active_room"] = target_code
                mc["q_index"] = room_obj["players"][player_key]["answered"]
                mc["round_start_ts"] = room_obj.get("started_at_ts") if room_obj.get("started") else None
                mc["history"] = []
                st.query_params["room"] = target_code
                record_daily_play()
                st.rerun()

        if SHARED_ROOMS:
            st.caption("Room Aktif di Server:")
            for r_code, r_data in list(SHARED_ROOMS.items())[-5:]:
                st_label = "Berjalan" if r_data.get("started") else "Lobby Tunggu"
                st.write(f"• Kode: {r_code} — {r_data['topic']} ({r_data.get('time_limit_sec', 60)} dtk) [{st_label}]")

    active_code = mc.get("active_room", "")
    if active_code and active_code in SHARED_ROOMS:
        room_data = SHARED_ROOMS[active_code]
        player_key = f"{profile['nickname']} ({av_emoji})"
        if player_key not in room_data["players"]:
            room_data["players"][player_key] = {
                "score": 0,
                "answered": 0,
                "status": "Sedang Bermain" if room_data.get("started") else "Menunggu di Lobby",
                "updated_at": datetime.now().strftime("%H:%M:%S")
            }
            save_shared_store(SHARED_STORE)

        st.divider()
        col_bar1, col_bar2 = st.columns([3, 1])
        with col_bar1:
            st.success(
                f"Room {active_code} | Topik: {room_data['topic']} | "
                f"Waktu: {room_data.get('time_limit_sec', 60)} detik/soal | Bagikan kode '{active_code}' ke teman!"
            )
        with col_bar2:
            if st.button("🔄 Refresh Lobby & Skor"):
                st.rerun()

        st.code(f"Kode Undangan: {active_code}   |   Parameter Link: ?room={quote(active_code)}", language="text")

        st.markdown("#### Peserta di Room")
        peserta_rows = [
            {
                "Peserta": p_name,
                "Status": p_info["status"],
                "Skor": p_info["score"],
                "Dijawab": f"{p_info['answered']} / {len(room_data['questions'])}"
            }
            for p_name, p_info in room_data["players"].items()
        ]
        st.dataframe(pd.DataFrame(peserta_rows), use_container_width=True)

        if not room_data.get("started"):
            st.warning(
                "Lobby Tunggu: Permainan belum dimulai. Tunggu semua teman masuk ke Room ini, "
                "lalu Host menekan tombol 'Mulai Pertandingan Sekarang' agar mulai bersamaan!"
            )
            if room_data.get("host") == player_key:
                if st.button("🚀 Mulai Pertandingan Sekarang untuk Semua", type="primary"):
                    now_ts = datetime.now().timestamp()
                    room_data["started"] = True
                    room_data["started_at_ts"] = now_ts
                    for p_rec in room_data["players"].values():
                        if p_rec.get("answered", 0) == 0:
                            p_rec["status"] = "Sedang Bermain"
                    save_shared_store(SHARED_STORE)
                    mc["q_index"] = 0
                    mc["round_start_ts"] = now_ts
                    st.rerun()
        else:
            q_list = room_data["questions"]
            total_r = len(q_list)
            q_idx = mc["q_index"]
            my_record = room_data["players"][player_key]
            limit_sec = int(room_data.get("time_limit_sec", 60))

            if q_idx < total_r:
                cur_q = q_list[q_idx]
                if not mc.get("round_start_ts"):
                    mc["round_start_ts"] = room_data.get("started_at_ts") or datetime.now().timestamp()

                elapsed_r = max(0, int(datetime.now().timestamp() - mc["round_start_ts"]))
                sisa_detik = max(0, limit_sec - elapsed_r)
                time_up = sisa_detik <= 0
                speed_bonus = max(0, 15 - (elapsed_r // max(1, limit_sec // 8))) if not time_up else 0

                c_m1, c_m2, c_m3, c_m4 = st.columns(4)
                c_m1.metric("Soal", f"{q_idx + 1} / {total_r}")
                c_m2.metric("Sisa Waktu", f"{sisa_detik} detik")
                c_m3.metric("Bonus Cepat", f"+{speed_bonus} pts")
                c_m4.metric("Skor Kamu", f"{my_record['score']} pts")

                st.progress(min(1.0, sisa_detik / max(1, limit_sec)))

                st.markdown(
                    f"<div class='fq-card'><h4>Soal {q_idx + 1} dari {total_r}</h4>"
                    f"<p style='color:#0F172A; font-size:1.02rem; font-weight:600; margin-top:6px;'>{cur_q['question']}</p></div>",
                    unsafe_allow_html=True
                )

                letters = ["A", "B", "C", "D"]
                mabar_labels = [f"{letters[i]}. {cur_q['options'][i]}" for i in range(4)]

                if not time_up:
                    pilihan_mabar = st.radio(
                        "Pilih jawabanmu:",
                        mabar_labels,
                        key=f"shared_mabar_opt_{active_code}_{player_key}_{q_idx}"
                    )

                    if st.button("Kirim Jawaban Mabar", type="primary"):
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
                else:
                    st.error("Waktu soal telah habis! Soal terkunci — klik tombol di bawah untuk lanjut ke soal berikutnya.")
                    if st.button("Lanjut ke Soal Berikutnya", type="primary"):
                        my_record["answered"] = q_idx + 1
                        my_record["updated_at"] = datetime.now().strftime("%H:%M:%S")
                        if q_idx + 1 >= total_r:
                            my_record["status"] = "Selesai"
                        save_shared_store(SHARED_STORE)

                        mc["history"].append({
                            "No": q_idx + 1,
                            "Jawaban Kamu": "(Waktu Habis - Terkunci)",
                            "Kunci Jawaban": mabar_labels[cur_q["correct_index"]],
                            "Hasil": "Waktu Habis (0 pts)"
                        })
                        mc["q_index"] += 1
                        mc["round_start_ts"] = datetime.now().timestamp()
                        st.rerun()
            else:
                st.success(f"Kamu telah menyelesaikan seluruh soal di Room {active_code}! Klik 'Refresh Lobby & Skor' untuk melihat skor terbaru temanmu.")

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
                        ai_rec, ai_err = ask_budget_ai(
                            prompt_text="Buatkan analisis menyeluruh atas capaian anggaran, realisasi, sisa anggaran, pos tertinggi/terendah, potensi kendala, dan rekomendasi perbaikan.",
                            summary_context=summary_ctx,
                            bahasa=profile["bahasa"]
                        )
                    st.session_state["apbd_last_rec"] = ai_rec
                    st.session_state["apbd_last_err"] = ai_err

                if st.session_state.get("apbd_last_rec"):
                    st.markdown(st.session_state["apbd_last_rec"])
                    if st.session_state.get("apbd_last_err"):
                        st.caption(f"Detail teknis koneksi: {st.session_state['apbd_last_err']}")

                st.markdown("#### 7. Tanya Jawab AI tentang Data yang Diunggah")
                qa_question = st.text_input(
                    "Ajukan pertanyaan spesifik tentang data anggaran/APBD ini:",
                    placeholder="Contoh: Pos mana yang paling perlu dipercepat serapannya dan apa alasannya?",
                    key="apbd_qa_input"
                )
                if st.button("Tanya AI Soal Data Ini", key="btn_apbd_qa"):
                    if qa_question.strip():
                        with st.spinner("Menjawab berdasarkan data yang diunggah..."):
                            qa_ans, qa_err = ask_budget_ai(
                                prompt_text=qa_question.strip(),
                                summary_context=summary_ctx,
                                bahasa=profile["bahasa"]
                            )
                        st.markdown(qa_ans)
                        if qa_err:
                            st.caption(f"Detail teknis koneksi: {qa_err}")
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
