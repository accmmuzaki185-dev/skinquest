# SkinQuest — Game Edukasi Sistem Pakar Kulit

Versi game edukasi dari aplikasi Sistem Pakar Identifikasi Jenis Masalah Kulit.

## Dipertahankan tanpa perubahan
- Flask + SQLite, login, registrasi, dashboard admin, dan riwayat per akun.
- 7 kategori, 38 gejala, dan 8 aturan IF–THEN.
- Mesin pencocokan, Forward Chaining, serta rumus kecocokan parsial.
- Alur: Input Gejala → Fakta Awal → Basis Pengetahuan → Pencocokan Aturan → Perhitungan Kecocokan → Hasil Identifikasi.

## Perubahan
Tampilan menjadi game edukasi: beranda petualangan, peta misi, pengumpulan petunjuk, papan analisis, dan jurnal investigasi. Logika inferensi dan struktur database tidak diubah.

## Menjalankan
1. `pip install -r requirements.txt`
2. `python app.py`
3. Buka `http://127.0.0.1:5000`

Akun admin demo: `admin` / `admin123`. Ganti kredensial dan SECRET_KEY sebelum deployment.

Untuk mempertahankan data lama, salin `skin_expert.db` lama ke folder yang sama dengan `app.py` sebelum menjalankan versi ini. Cadangkan database terlebih dahulu.

Catatan: aturan contoh bukan kriteria diagnosis klinis tervalidasi. Hasil bukan diagnosis medis atau probabilitas penyakit.
