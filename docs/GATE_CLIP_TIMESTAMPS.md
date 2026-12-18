# Tabel waktu perlintasan pada rekaman uji gerbang

Rekaman gabungan [data/gate/clip.mp4](../data/gate/clip.mp4) memuat dua perlintasan terpisah untuk kendaraan B 1639 TAD. Waktu relatif tiap perlintasan dimulai dari 0,000 detik pada frame pertama saat kendaraan terlihat. Waktu keputusan diukur saat rekaman diputar ulang pada 14 Desember 2026 (WITA).

| Perlintasan | Pelat | Kendaraan terlihat (detik) | Masuk zona tangkap | Garis pendekatan (detik) | Keputusan API (detik) | Latensi keputusan (ms) | Hasil |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| 1 | B 1639 TAD | 0,000 | Tidak diukur | 3,233 | 3,566 | 333 | Ditolak |
| 2 | B 1639 TAD | 0,000 | Tidak diukur | 3,767 | 3,966 | 199 | Ditolak |

| Perlintasan | Waktu frame pemicu (WITA) | Waktu keputusan API (WITA) |
| --- | --- | --- |
| 1 | 01:20:00.255926 | 01:20:00.588371 |
| 2 | 01:20:09.619558 | 01:20:09.818677 |

- **Kendaraan terlihat** pada frame 0 untuk perlintasan 1 dan frame 265 untuk perlintasan 2 dalam rekaman gabungan. Frame 175–264 merupakan jeda hitam.
- **Masuk zona tangkap** tidak memiliki timestamp tersendiri. Worker membaca pelat saat melacak kendaraan yang mendekat. Pemicu pencatatan yang dikonfigurasi adalah perpotongan pusat kotak kendaraan dengan segmen garis pendekatan pada arah masuk.
- **Waktu melintasi garis** dihitung dari selisih indeks frame pemicu dan frame awal tiap perlintasan, dibagi 30 fps. Frame pemicu pada rekaman gabungan adalah 97 dan 378. Kalibrasi menggunakan segmen dari (0,20; 0,57) ke (0,90; 0,57) dengan arah masuk ke bawah pada gambar.
- **Latensi keputusan API** dihitung dengan mengurangi waktu melintasi garis dari waktu keputusan API, menggunakan angka tiga desimal pada tabel. Perlintasan 1 menghasilkan (3,566 − 3,233) detik = 333 ms. Perlintasan 2 menghasilkan (3,966 − 3,767) detik = 199 ms.
- **Hasil pemutaran ulang** mencatat dua keputusan *Ditolak*. API mengembalikan alasan `ENTRY_DISABLED` karena entri whitelist berstatus nonaktif. Sistem tidak menerbitkan perintah buka.

Worker menjalankan detektor kendaraan, detektor pelat, dan PaddleOCR pada GPU. Seluruh 548 frame didekode, dengan pengambilan sampel mengikuti worker. Rute FastAPI dipanggil dalam proses yang sama dan menyimpan hasil ke SQLite terisolasi. Waktu yang diukur berlaku untuk konfigurasi replay ini. [Bukti mentah replay](../data/gate/replay-evidence/run-24936.json)

[Skema tampak atas dan waktu keputusan](figures/alpr-gate-approach-replay.svg) memperbesar seperempat tikungan menuju gerbang. Palang diasumsikan berada sedikit di belakang kamera pada arah masuk. Jarak ke palang dan posisi kendaraan saat keputusan bersifat ilustratif. Lihat juga [kalibrasi rekaman uji](WINDOWS_RUNBOOK.md#gate-clip) dan [definisi latensi perlintasan](adr/0001-passage-latency-starts-at-line-crossing.md).
