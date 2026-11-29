# EXIF Metadata Extractor & Stripper

Tool OSINT sederhana berbasis Python untuk **membaca**, **menghapus**, dan **melacak** informasi lokasi dari foto.

- **Read**: tampilkan metadata tersembunyi (model kamera, waktu pengambilan, software, koordinat GPS beserta link Google Maps).
- **Strip**: hapus seluruh metadata (EXIF, XMP, teks PNG) agar foto aman diunggah ke internet.
- **Analyze**: deteksi foto yang metadatanya sudah hilang, hitung sidik jari gambar (perceptual hash), dan beri petunjuk langkah berikutnya.
- **Locate**: cari lokasi foto. Memakai GPS dari EXIF kalau ada, kalau tidak, menebak lokasi dari isi foto dengan model AI [GeoCLIP](https://github.com/VicenteVivan/geo-clip).

> ⚠️ Dibuat untuk edukasi, riset, dan perlindungan privasi. Lihat bagian [Etika & Batasan](#etika--batasan).

## Kenapa ini penting?
Foto dari HP biasanya menyimpan lokasi dan waktu pengambilan. Foto yang diunggah tanpa dibersihkan bisa membocorkan lokasi rumah, sekolah, atau kantor. Di sisi OSINT, metadata ini sering jadi petunjuk investigasi. Saat metadata sudah hilang (misalnya foto dari media sosial), lokasi masih bisa diperkirakan dari isi foto.

## Fitur

| Perintah | Fungsi | Butuh GeoCLIP? |
|---|---|---|
| `read` | Baca metadata EXIF + GPS | Tidak |
| `strip` | Hapus semua metadata, simpan salinan bersih | Tidak |
| `analyze` | Deteksi metadata hilang, hash gambar, petunjuk lanjutan | Tidak |
| `locate` | Lokasi dari EXIF GPS, atau tebakan AI jika kosong | Hanya untuk tebakan AI |

## Instalasi
```bash
git clone https://github.com/<username>/exif-tool.git
cd exif-tool
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Fitur `locate` dengan tebakan AI membutuhkan library tambahan:
```bash
pip install geoclip
```
Catatan: ini ikut memasang PyTorch dan mengunduh model sekitar 1,7 GB pada pemakaian pertama (disimpan di cache Hugging Face, hanya sekali). Fitur lain tetap berjalan tanpa ini.

## Pemakaian

### Baca metadata
```bash
python exif_tool.py read foto.jpg
python exif_tool.py read folder_foto/ --json
```

### Hapus metadata
```bash
# hasil: foto_clean.jpg (file asli tidak disentuh)
python exif_tool.py strip foto.jpg

# satu folder, simpan ke folder lain
python exif_tool.py strip folder_foto/ -o hasil_bersih/

# timpa file asli (hati-hati)
python exif_tool.py strip foto.jpg --in-place
```

### Analisis foto tanpa metadata
```bash
python exif_tool.py analyze foto.jpg
python exif_tool.py analyze foto.jpg --open   # buka situs reverse image search
```

### Cari lokasi
```bash
python exif_tool.py locate foto.jpg
python exif_tool.py locate foto.jpg --top 3
```

### Contoh output
```
=== foto.jpg (JPEG, 4032x3024) ===
  Make              : Apple
  Model             : iPhone 13
  DateTimeOriginal  : 2026:11:20 14:03:11
  [!] GPS DITEMUKAN : -6.208333, 106.833333
      Peta          : https://www.google.com/maps?q=-6.208333,106.833333
```

Untuk foto tanpa metadata:
```
=== foto.jpg ===
  Sumber : tebakan AI GeoCLIP (PERKIRAAN, bukan fakta)
  1. 3.156789, 101.714661  (skor 0.0337)
     https://www.google.com/maps?q=3.156789,101.714661
```

## Cara kerja
1. **read**: Pillow membuka gambar, `getexif()` mengambil tag utama, sub-IFD EXIF, dan GPS. Koordinat format derajat-menit-detik dikonversi ke desimal.
2. **strip**: orientasi foto diterapkan dulu (`exif_transpose`), lalu pixel disalin ke gambar baru tanpa metadata dan disimpan ulang.
3. **analyze**: memeriksa EXIF kosong, menghitung *average hash* (sidik jari gambar) untuk mencocokkan foto duplikat atau mirip, dan memberi saran langkah lanjutan.
4. **locate**: jika EXIF GPS ada, dipakai langsung (akurat). Jika tidak, GeoCLIP membandingkan isi foto dengan kandidat lokasi di seluruh dunia dan mengembalikan beberapa koordinat teratas beserta skornya.

## Cara menguji tebakan AI
1. Unduh foto landmark dari sumber berlisensi jelas (misalnya Wikimedia Commons).
2. Bersihkan metadatanya: `python exif_tool.py strip foto.jpg`
3. Jalankan: `python exif_tool.py locate foto_clean.jpg`
4. Bandingkan hasilnya dengan koordinat asli tempat tersebut.

## Etika & Batasan
- **Tebakan AI adalah perkiraan.** Biasanya akurat di level negara atau kota, bukan titik persis. Hasil terbaik pada foto dengan landmark atau pemandangan khas; hasil buruk pada foto dalam ruangan atau tempat generik. Selalu verifikasi dengan Google Maps, Street View, dan petunjuk visual lain.
- **Tool ini hanya membaca metadata yang masih ada.** Foto dari platform seperti Instagram, WhatsApp, atau Pinterest umumnya sudah dibersihkan.
- **Strip tidak menghapus informasi yang terlihat di foto** (wajah, plat nomor, papan nama jalan).
- JPEG disimpan ulang dengan quality 95, jadi ukuran file bisa sedikit berubah.
- **Gunakan secara bertanggung jawab.** Hanya untuk foto milik sendiri, foto publik, riset, atau latihan seperti CTF. Jangan dipakai untuk melacak lokasi atau identitas seseorang tanpa izin; itu dapat melanggar privasi dan hukum (misalnya UU PDP di Indonesia).

## Struktur proyek
```
exif-tool/
├── exif_tool.py
├── tests/
│   └── test_exif_tool.py
├── requirements.txt
├── README.md
├── LICENSE
└── .gitignore
```

## Testing
```bash
pytest -q
```

## Rencana pengembangan
- [ ] Ekspor laporan ke JSON/CSV
- [ ] Peta interaktif (HTML) untuk hasil `locate`
- [ ] Perbandingan dua hash gambar untuk deteksi duplikat
- [ ] Antarmuka web sederhana (Streamlit)
- [ ] Tabel evaluasi akurasi tebakan AI pada beberapa foto uji

## Teknologi
- [Pillow](https://python-pillow.org/) untuk pembacaan dan pemrosesan gambar
- [GeoCLIP](https://github.com/VicenteVivan/geo-clip) (NeurIPS 2023) untuk estimasi lokasi dari gambar
- [pytest](https://pytest.org/) untuk pengujian

## Lisensi
MIT