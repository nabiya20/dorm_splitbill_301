# 🏠 Dorm Bills Splitter

Aplikasi Streamlit buat patungan bayar gas, listrik, air, wifi, makanan/kebersihan bareng anggota dorm — kalau ada yang lagi dinas/liburan, jumlah yang harus dibayar otomatis dikurangi sesuai jumlah hari dia absen dari dorm.

Data disimpan permanen di **Google Sheets** (bukan file lokal), jadi aman dipakai tracking bertahun-tahun tanpa takut hilang walau app sleep/reboot.

## ⚠️ Kenapa harus pakai Google Sheets?

Versi sebelumnya nyimpen data di file CSV lokal di server. Ternyata **Streamlit Community Cloud menidurkan app kalau gak ada yang buka selama 12 jam**, dan begitu dibangunin lagi (atau ada reboot), containernya di-reset total dari GitHub — semua file yang ditulis pas app jalan (termasuk data kamu) ikut hilang. Ini bukan bug di kode, tapi keterbatasan platform. Solusinya: taruh datanya di tempat yang benar-benar persisten di luar container, yaitu Google Sheets — gratis dan gak akan pernah ke-reset.

## ✨ Fitur

- **Kategori pengeluaran bisa diedit sendiri** (tambah/hapus kategori langsung dari sidebar).
- **Input pengeluaran bulanan** per kategori, bisa diedit/dihapus lewat tabel.
- **Kalender absen**: tandai anggota mana yang pergi, pilih rentang tanggal via kalender, isi alasan (dinas/liburan/dll).
- **Ringkasan otomatis**: menghitung hari "hadir" tiap anggota di bulan tersebut, lalu membagi total biaya secara proporsional.
- **Currency dalam Won (₩)**.
- **Data tersimpan permanen di Google Sheets kamu sendiri** — bisa dibuka/diedit manual juga kalau perlu.

## 🧮 Cara hitung pembagian

1. Hitung jumlah hari dalam bulan tersebut (`total_days`).
2. Untuk tiap anggota, hitung `hari_absen` dari catatan kalender yang overlap dengan bulan itu.
3. `hari_hadir = total_days - hari_absen`
4. `bagian_anggota = total_pengeluaran_bulan * (hari_hadir_anggota / total_hari_hadir_semua_anggota)`

## 🔑 Setup Google Sheets (WAJIB, lakukan sebelum deploy)

### 1. Buat Google Sheet baru
- Buka [sheets.google.com](https://sheets.google.com), buat spreadsheet baru, kasih nama misalnya "Dorm Bills Data".
- Buat 4 tab (sheet) di dalamnya dengan nama **persis** seperti ini: `expenses`, `away`, `categories`, `members`. Isi baris pertama tiap tab dengan header ini:
  - Tab `expenses`: `Month | Category | Amount | Note`
  - Tab `away`: `Member | Start | End | Reason`
  - Tab `categories`: `Category`
  - Tab `members`: `Member`
- Copy URL spreadsheet-nya, nanti dipakai di langkah 4.

### 2. Buat Google Cloud Service Account
- Buka [Google Cloud Console](https://console.cloud.google.com/), buat project baru (atau pakai yang sudah ada).
- Di search bar, cari **"Google Sheets API"** → klik **Enable**.
- Cari juga **"Google Drive API"** → klik **Enable**.
- Buka **APIs & Services → Credentials** → **Create Credentials → Service Account**.
- Kasih nama bebas, klik **Create and Continue**, lalu **Done** (skip bagian role/permission).
- Klik service account yang baru dibuat → tab **Keys** → **Add Key → Create new key** → pilih **JSON** → download.
- File JSON ini isinya kredensial rahasia — jangan pernah upload ke GitHub!

### 3. Share Google Sheet ke Service Account
- Buka file JSON yang didownload, cari field `client_email` (formatnya seperti `xxx@xxx.iam.gserviceaccount.com`).
- Buka Google Sheet kamu dari langkah 1 → klik **Share** → paste email itu → kasih akses **Editor** → Send.

### 4. Isi secrets.toml
- Di folder project ini ada file `.streamlit/secrets.toml.example`.
- Rename jadi `.streamlit/secrets.toml` (hapus `.example`-nya).
- Isi `spreadsheet` dengan URL Google Sheet kamu dari langkah 1.
- Isi field lainnya (`project_id`, `private_key`, `client_email`, dll) dengan nilai yang sama persis dari file JSON yang kamu download di langkah 2 — tinggal copy-paste satu-satu.
- File `secrets.toml` ini **jangan pernah di-push ke GitHub** (sudah otomatis diabaikan lewat `.gitignore`).

### 5. Untuk deploy di Streamlit Community Cloud
Isi `secrets.toml` di lokal tidak ikut ke-push ke GitHub, jadi kamu perlu masukkan secrets ini juga di Streamlit Cloud:
- Buka app kamu di [share.streamlit.io](https://share.streamlit.io) → menu app → **Settings → Secrets**.
- Paste seluruh isi file `secrets.toml` kamu ke sana → **Save**.
- App akan otomatis restart dan langsung bisa baca/tulis ke Google Sheets kamu.

## 🚀 Cara menjalankan di lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

Pastikan `.streamlit/secrets.toml` sudah diisi sebelum menjalankan, atau app akan menampilkan error koneksi.

## ☁️ Cara deploy ke GitHub + Streamlit Community Cloud

1. Buat repo baru di GitHub, misalnya `dorm-bills-splitter`.
2. Push semua file di folder ini ke repo tersebut (secrets.toml **tidak akan ikut ter-push** karena ada di `.gitignore` — ini memang seharusnya begitu):
   ```bash
   git init
   git add .
   git commit -m "Initial commit: dorm bills splitter app with Google Sheets storage"
   git branch -M main
   git remote add origin https://github.com/USERNAME/dorm-bills-splitter.git
   git push -u origin main
   ```
3. Buka [share.streamlit.io](https://share.streamlit.io), login dengan akun GitHub.
4. Klik **New app**, pilih repo dan branch `main`, file utama `app.py`.
5. Sebelum/sesudah deploy, isi **Settings → Secrets** seperti di langkah 5 bagian setup di atas.
6. Klik **Deploy** — selesai! Data kamu sekarang tersimpan permanen di Google Sheets, aman dipakai tracking bertahun-tahun.

## 📁 Struktur folder

```
dorm-bills-splitter/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
└── .streamlit/
    └── secrets.toml.example   ← rename jadi secrets.toml dan isi kredensial kamu
```

## 🔒 Kalau nanti mau update kode lagi

Kamu bisa replace `app.py` kapan saja tanpa takut kehilangan data — karena datanya sekarang ada di Google Sheets, bukan di repo/container. Jadi update kode dan data sekarang benar-benar terpisah.
