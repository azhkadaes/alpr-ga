# Akses Sekali Pakai oleh Satpam

Saat kendaraan ditolak, satpam bisa memberi izin masuk satu kali langsung dari layar monitor.

## Yang akan terlihat

- Di kartu "Status Keputusan Akses" pada layar monitor, saat hasilnya **Ditolak**, muncul tombol **Izinkan Sekali (Override Satpam)**.
- Sekali ditekan: muncul dialog konfirmasi singkat ("Buka gerbang untuk KT 1234 US?") lalu status berubah menjadi **Diterima — Override Satpam**, dengan warna hijau dan catatan bahwa ini izin manual.
- Notifikasi muncul mengonfirmasi gerbang dibuka.
- Tombol hilang setelah dipakai untuk kejadian itu; scan berikutnya dari pelat yang sama tetap ditolak seperti biasa (berlaku sekali lewat saja).
- Alasan penolakan asli tetap ditampilkan kecil di bawah, agar jelas kenapa awalnya ditolak.

## Di halaman Log Akses

- Baris hasil override diberi tanda **Override Satpam** (badge) di samping keputusan "Diterima".
- Filter keputusan mendapat pilihan tambahan **Override Satpam** agar mudah ditelusuri.
- Detail log menampilkan: keputusan asli, alasan asli, dan waktu override.
- Kolom penanda override ikut terbawa saat ekspor CSV.
- Statistik harian di monitor tetap menghitung override sebagai diterima, dengan keterangan kecil berapa di antaranya hasil override.

## Catatan teknis

- `types.ts`: tambah `overridden?: boolean`, `overriddenAt?: string`, serta simpan `originalDecision` dan `originalReason` di `AccessLog`; tambah reason `GUARD_OVERRIDE` + label Indonesia di `REASON_LABEL`.
- `store.tsx`: fungsi baru `overrideLog(logId)` yang mengubah log yang sudah ada menjadi `decision: "Diterima"`, `reason: "GUARD_OVERRIDE"`, menyimpan keputusan asli, dan menandai `overridden`. Tidak membuat entri whitelist, jadi otomatis sekali pakai. `pushEvent` mengembalikan log id agar monitor tahu log mana yang di-override.
- `evaluate.ts` tidak diubah — override adalah keputusan pasca-evaluasi, bukan bagian mesin aturan, sehingga kontrak API perangkat tetap sama.
- `index.tsx`: state override untuk event terkini, dialog konfirmasi (`AlertDialog`), tombol hanya muncul bila keputusan Ditolak dan belum di-override; reset otomatis saat event baru masuk.
- `logs.tsx`: badge override, opsi filter, kolom CSV, dan baris detail keputusan asli.
- `README.md` di `src/lib/anpr/`: catat perilaku override agar konsisten saat API asli disambung.
