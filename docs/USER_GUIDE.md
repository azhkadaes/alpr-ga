# Panduan Pengguna Singkat · Gerbang OIKN

Panduan ini ditujukan bagi Petugas Keamanan dan Admin yang menggunakan prototipe sistem akses kendaraan berbasis pengenalan pelat nomor otomatis (ALPR). Cara menyiapkan dan menjalankan sistem dijelaskan di [WINDOWS_RUNBOOK.md](WINDOWS_RUNBOOK.md). Panduan ini dimulai dari saat sistem sudah berjalan.

## 1. Masuk ke sistem

1. Buka browser dan kunjungi `http://localhost:5173`.
2. Isi **Nama pengguna** dan **Kata sandi**, lalu klik **Masuk**.
3. Peran akun tampil di bagian bawah menu kiri, yaitu **Admin** atau **Petugas Keamanan**. Akun dan perannya dibuat oleh pengelola sistem melalui baris perintah (lihat runbook), bukan dari halaman ini.

| Peran | Yang dapat dilakukan |
|---|---|
| Petugas Keamanan | Memantau perlintasan, membuka log akses, dan melihat whitelist |
| Admin | Semua hal di atas, ditambah menambah, mengubah, menonaktifkan, dan menghapus kendaraan di whitelist |

Untuk keluar, klik ikon **Keluar** di samping nama akun. Menu kiri dapat diciutkan dengan **Ctrl+B**, dan tombol matahari atau bulan di kanan atas mengganti mode terang atau gelap.

## 2. Monitor Perlintasan

Halaman ini terbuka setelah masuk dan menampilkan kondisi gerbang secara langsung.

- **Video kamera langsung** memperlihatkan gambar kamera beserta garis pendekatan (kuning), kotak kendaraan, dan pelat yang terdeteksi. Sebuah perlintasan baru diproses ketika kendaraan melewati garis pendekatan.
- **Perlintasan saat ini** memperlihatkan pelat yang terbaca, tingkat keyakinan OCR dan deteksi, jumlah pembacaan yang cocok, pemilik terdaftar, status eksekusi gerbang, dan latensi perlintasan.
- **Keputusan akses perlintasan saat ini** menampilkan salah satu dari tiga hasil berikut.

| Keputusan | Arti | Gerbang |
|---|---|---|
| **Akses Diterima** | Pelat terdaftar dan aktif | Perintah buka dikirim ke pengendali gerbang |
| **Akses Ditolak** | Pelat tidak terdaftar di whitelist, atau terdaftar tetapi berstatus nonaktif | Tidak ada perintah |
| **Perlu verifikasi manual** | Pelat tidak dapat dipastikan, misalnya tidak ditemukan, tidak terbaca jelas, keyakinannya di bawah ambang batas, atau batas waktu pemrosesan terlampaui | Tidak ada perintah |

Status **Eksekusi gerbang** menunjukkan perjalanan perintah buka: *Menunggu pengendali*, *Diterima pengendali*, lalu *Dilaksanakan*. Jika muncul *Gagal* atau *Kedaluwarsa*, gerbang tidak terbuka secara otomatis.

Di bagian bawah halaman terdapat:

- **Perlintasan hari ini**, **Akses ditolak**, dan **Rata-rata latensi perlintasan**.
- **Perlu Verifikasi Manual**, yaitu daftar perlintasan yang menunggu pemeriksaan petugas.
- **Kesehatan Sistem**, yang menunjukkan apakah worker terhubung dan model siap (*Model GPU siap*). Jika tertulis *Worker terputus* atau *Gambar kamera terputus*, sistem tidak sedang membaca pelat.
- **Aktivitas Terkini**, yaitu perlintasan terakhir. Klik **Lihat log akses** untuk membuka riwayat lengkap.

### Menangani perlintasan yang perlu verifikasi manual

Sistem tidak pernah membuka gerbang ketika ragu. Untuk perlintasan berstatus **Perlu verifikasi manual**:

1. Baca alasan yang tertulis, misalnya "Teks pelat belum dapat dibaca dengan jelas".
2. Periksa foto perlintasan yang ditampilkan bersama alasan tersebut.
3. Periksa kendaraan dan izinkan atau tolak aksesnya sesuai prosedur gerbang yang berlaku. Sistem tidak mengirim perintah gerbang untuk perlintasan ini.

## 3. Log Akses

Halaman **Log Akses** menyimpan riwayat seluruh perlintasan beserta keputusannya.

- **Cari pelat / pemilik**: ketik nomor pelat (misalnya `KT 1234 US`) atau nama pemilik, lalu tekan Enter.
- **Keputusan akses**: saring menurut *Semua*, *Diterima*, *Ditolak*, atau *Perlu verifikasi manual*.
- **Rentang tanggal**: pilih tanggal awal dan akhir.
- Klik salah satu baris untuk membuka detail perlintasan, termasuk foto, tingkat keyakinan, kamera, dan latensi.

Kolom **Pemilik** menampilkan nama pemilik, tulisan *Tidak terdaftar*, atau alasan perlintasan perlu diperiksa.

## 4. Whitelist Kendaraan

Halaman ini berisi daftar kendaraan yang berhak melewati gerbang. Petugas Keamanan hanya dapat melihat dan mencari daftar ini. Jika ada kendaraan yang perlu didaftarkan, hubungi Admin.

Langkah-langkah berikut hanya dapat dilakukan oleh Admin.

- **Menambah kendaraan**: klik **Tambah Kendaraan**, isi **Nomor Pelat** (maksimal 15 karakter), **Nama Pemilik** (maksimal 80 karakter), dan **Catatan** jika perlu (maksimal 140 karakter), lalu klik **Tambah**. Nomor pelat yang sudah terdaftar akan ditolak.
- **Mengubah data**: klik ikon pensil pada baris kendaraan, ubah datanya, lalu klik **Simpan Perubahan**.
- **Menonaktifkan sementara**: klik tombol status **Aktif** pada baris kendaraan sehingga berubah menjadi **Nonaktif**. Kendaraan tetap tercatat, tetapi aksesnya akan **ditolak** sampai tombol status diklik lagi hingga kembali **Aktif**.
- **Menghapus**: klik ikon tempat sampah, lalu konfirmasi **Hapus kendaraan**. Jika kendaraan mungkin akan kembali, pilih menonaktifkan, bukan menghapus.

Perubahan whitelist langsung berlaku untuk perlintasan berikutnya.

## 5. Jika ada masalah

| Yang terlihat | Langkah |
|---|---|
| Badge di kanan atas tidak bertuliskan *API terhubung* | Pastikan layanan backend berjalan (lihat runbook), lalu muat ulang halaman |
| *Worker terputus* atau video kamera tidak tampil | Jalankan kembali ALPR worker sesuai runbook |
| *Gambar kamera terputus* | Periksa sambungan kamera atau sumber video |
| Keputusan *Diterima*, tetapi eksekusi gerbang tidak sampai *Dilaksanakan* | Periksa apakah pengendali gerbang berjalan |
| Halaman meminta masuk kembali | Sesi telah berakhir, silakan masuk lagi |
