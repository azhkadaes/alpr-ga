# Naskah Presentasi Sidang Tugas Akhir

Naskah ini mengikuti urutan slide di `deck/sidang-deck.pptx` (17 slide utama dan 5 slide cadangan). Total waktu bicaranya sekitar 17,5 menit, ditambah video demo 1 menit 39 detik. Perkiraan waktu ada di samping judul tiap slide.

Kalimat dalam tanda kurung siku, misalnya *[klik]* atau *[tunjuk tabel]*, adalah petunjuk gerakan dan tidak diucapkan. Istilah teknis tetap dalam bahasa Inggris dan dicetak miring, sesuai yang tertulis di slide.

---

## Slide 1 · Judul (± 30 detik)

Assalamu'alaikum warahmatullahi wabarakatuh. Selamat pagi, Bapak dan Ibu dosen pembimbing serta dosen penguji yang saya hormati.

Perkenalkan, saya Dahayu Azhka Daeshawnda, NIM 10231027, dari Program Studi Sistem Informasi, Institut Teknologi Kalimantan. Pada kesempatan ini saya akan mempresentasikan tugas akhir saya yang berjudul *Implementation of Automatic License Plate Recognition Using YOLOv11 and Optical Character Recognition for Automated Vehicle Access at the Nusantara Capital City Authority*, atau implementasi pengenalan pelat nomor otomatis menggunakan YOLOv11 dan OCR untuk otomasi akses kendaraan di Otorita Ibu Kota Nusantara.

Gambar di sisi kanan adalah potongan dari klip uji yang saya rekam sendiri, dengan kendaraan berpelat B 1639 TAD.

## Slide 2 · Latar belakang (± 1 menit)

Saya mulai dari kondisi di lapangan. Saat ini, akses kendaraan pegawai di gerbang kantor OIKN bergantung pada kartu fisik.

*[tunjuk kartu pertama]* Kartu RFID adalah satu-satunya identitas resmi kendaraan pegawai di gerbang. *[kartu kedua]* *Boom gate* hanya terbuka setelah kartu ditempelkan ke pembaca RFID. *[kartu ketiga]* Di sisi lain, gerbang sebenarnya sudah dilengkapi kamera CCTV, tetapi kamera ini hanya dipakai untuk pengawasan dan perekaman.

*[tunjuk baris bawah]* Di sinilah peluangnya. Saat ini CCTV hanya mengawasi area gerbang dan merekam kejadian, tanpa terhubung ke keputusan akses. Kamera yang sama sebenarnya bisa dimanfaatkan untuk membaca pelat nomor, mencocokkannya dengan daftar kendaraan terdaftar, lalu mengotomasi keputusan akses.

Jadi masalah utamanya: verifikasi masih bergantung pada kartu fisik, sementara kamera yang sudah ada belum digunakan untuk akses.

## Slide 3 · Celah penelitian (± 1 menit)

Teknologi pengenalan pelat nomor sendiri sudah cukup matang. Tabel ini membandingkan penelitian ini dengan dua penelitian terdekat yang sama-sama menggunakan YOLOv11 dan PaddleOCR.

Nafis dan rekan-rekan pada 2025 melaporkan akurasi deteksi 98% dan OCR 97%. Armantya dan rekan-rekan pada 2025 melaporkan mAP@50 sebesar 0,883. Namun, keduanya berhenti pada performa model.

*[tunjuk tiga baris bawah]* Yang belum ada adalah langkah setelah pelat terbaca: verifikasi ke *whitelist*, keputusan terima atau tolak secara otomatis, dan pengiriman keputusan itu ke gerbang. Ketiga hal inilah yang diisi oleh penelitian ini, sehingga evaluasinya mencakup metrik model sekaligus metrik sistem.

## Slide 4 · Rumusan masalah dan tujuan (± 1 menit)

Dari celah tersebut, saya merumuskan dua pertanyaan penelitian, masing-masing dengan satu evaluasi.

Pertanyaan pertama berfokus pada model: seberapa baik model ALPR berbasis YOLOv11 dan OCR dalam mendeteksi dan mengenali pelat nomor, diukur dengan *precision*, *recall*, F1, mAP, dan *character error rate* atau CER. Tujuannya adalah mengevaluasi kemampuan tersebut. Pertanyaan ini dijawab pada slide 8 sampai 10.

Pertanyaan kedua berfokus pada sistem: seberapa baik sistem ALPR mendukung otomasi akses kendaraan di OIKN, diukur dengan akurasi keputusan akses dan waktu respons sistem dalam milidetik. Pertanyaan ini dijawab pada slide 11 sampai 15.

## Slide 5 · Batasan rancangan (± 1 menit)

Penelitian ini memiliki sepuluh batasan rancangan yang saya kelompokkan menjadi tiga.

*[kartu pertama]* Fokus dan teknologi. Pertama, penelitian berfokus pada implementasi ALPR untuk otomatisasi akses kendaraan di lingkungan Otorita IKN. Kedua, deteksi pelat menggunakan YOLOv11 dan pengenalan karakter menggunakan PaddleOCR. Ketiga, tidak dilakukan modifikasi maupun optimasi arsitektur YOLOv11 dan PaddleOCR.

*[kartu kedua]* Cakupan deteksi dan akses. Keempat, pengenalan pelat hanya untuk kendaraan yang tertangkap CCTV dan berada dalam jangkauan kamera. Kelima, keputusan akses didasarkan pada hasil pembacaan pelat dan pencocokan *whitelist*. Keenam, penelitian tidak membahas identifikasi pengemudi, wajah, atau atribut kendaraan selain nomor pelat. Ketujuh, integrasi dengan *boom gate* dibatasi pada mekanisme keputusan akses, bukan pengembangan perangkat kerasnya.

*[kartu ketiga]* Cakupan evaluasi. Kedelapan, evaluasi difokuskan pada akurasi deteksi, hasil OCR, validasi *whitelist*, dan kelayakan keputusan akses, bukan seluruh aspek keamanan fisik parkiran. Kesembilan, pengujian menggunakan data dan lingkungan operasional yang tersedia di kawasan Otorita IKN. Kesepuluh, penelitian tidak membahas skalabilitas, *load testing*, maupun implementasi multi-gerbang atau skala kota.

## Slide 6 · Konsep prototipe (± 40 detik)

Sebelum masuk ke metodologi, gambar ini memperlihatkan konsep prototipe pada subbab 3.4.

*[ikuti alur dari kiri ke kanan]* Kamera menangkap kendaraan yang mendekati gerbang. YOLOv11 mendeteksi kendaraan dan pelatnya, kemudian PaddleOCR membaca karakter pelat. Aplikasi akses mencocokkan hasil pembacaan dengan *whitelist*. Akses yang diterima menghasilkan perintah gerbang, sedangkan akses yang ditolak tidak menghasilkan perintah gerbang. Kedua hasilnya tampil pada halaman monitor dan tersimpan dalam log akses.

Pada pengujian *bench* dan UAT, *simulated gate controller* menggantikan gerbang fisik. Jadi, gambar ini menjelaskan konsep alur akses, sedangkan slide berikutnya menjelaskan tahapan pengembangan prototipe tersebut.

## Slide 7 · Metodologi (± 1 menit 30 detik)

Selanjutnya, tahapan pembuatan prototipe. Penelitian ini terdiri atas dua belas tahap, seperti pada diagram alir di sebelah kanan.

*[ikuti diagram dari kiri atas]* Penelitian dimulai dengan studi literatur dan identifikasi masalah. Setelah itu dilakukan pengumpulan data, *pre-processing* data, dan pembagian dataset. Berikutnya, model YOLOv11 dan PaddleOCR diimplementasikan, lalu performa modelnya dievaluasi. Setelah model siap, saya mengembangkan sistem otomasi akses kendaraan. *[baris bawah]* Model dan sistem kemudian diintegrasikan, performa sistem dievaluasi, hasilnya divalidasi, dan terakhir prototipe diserahkan kepada OIKN.

*[tunjuk kotak "Mapped to Waterfall"]* Kedua belas tahap ini saya petakan ke metode Waterfall, ditandai dengan warna. Tahap 1 dan 2 masuk fase *requirements*, termasuk penyusunan SRS. Fase *design* berupa konsep prototipe pada subbab 3.4, yang tidak muncul sebagai kotak tersendiri di diagram. Tahap 3 sampai 8 masuk fase *implementation*, yang berlangsung dari Mei sampai November 2026. Tahap 9 sampai 11 masuk fase integrasi dan pengujian, pada 18 sampai 23 November 2026. Tahap 12 adalah fase serah terima. Fase operasi dan pemeliharaan berada di luar cakupan prototipe ini.

## Slide 8 · Data dan pelatihan (± 1 menit 15 detik)

Masuk ke jawaban pertanyaan pertama, dimulai dari data dan pelatihan.

Dataset yang digunakan adalah arsip citra kendaraan berisi 19.784 pasangan citra dan label dengan empat kelas: mobil, motor, truk, dan bis. Data dibagi 80, 15, dan 5 persen, yaitu 15.826 citra latih, 2.966 citra validasi, dan 992 citra uji. Data uji berisi 1.441 kendaraan.

*[tunjuk rantai pelatihan]* Model YOLOv11m dilatih secara bertahap dalam empat *run* yang saling melanjutkan, dengan total 104 *epoch*. Puncak validasi tercapai pada *epoch* 95 dengan mAP@50 sebesar 0,8619. *Checkpoint* terbaik, *best.pt*, menempati peringkat pertama dari 17 *checkpoint* yang diuji pada data uji.

*Preprocessing*-nya mencakup *letterbox* ke ukuran 960 × 960, pelabelan otomatis berbasis COCO, dan augmentasi data.

## Slide 9 · Evaluasi deteksi kendaraan (± 1 menit)

Hasilnya, YOLOv11m memenuhi seluruh target model.

*[tunjuk tabel baris per baris]* *Precision* 0,8337 dari target minimal 0,80. *Recall* 0,7876 dari target 0,75. F1 0,8100 dari target 0,75. mAP@50 0,8896 dari target 0,85. mAP@50–95 sebesar 0,7834 disajikan sebagai nilai deskriptif tanpa target.

Angka ini berasal dari evaluasi referensi pada data uji tanggal 29 November 2026, sesuai Tabel 4.2. *[tunjuk grafik]* Grafik di kanan adalah kurva pelatihan dan validasi dari *run* yang dipilih, sesuai Gambar 4.12.

## Slide 10 · Evaluasi pembacaan pelat (± 1 menit)

Berikutnya, pembacaan pelat. Hasilnya, seluruh karakter terbaca dengan benar.

*Character error rate*-nya 0%, artinya 0 dari 24 karakter salah, dan ketiga pelat terbaca persis sama dengan *ground truth*. Targetnya adalah CER paling tinggi 10%.

*[tunjuk tiga kartu]* Di sini terlihat *ground truth* dan hasil bacaan untuk tiga pelat pada klip uji yang dinilai: B 1020 ZFN, B 2082 TKE, dan B 1134 RFW. Ketiganya cocok.

Pipeline pembacaannya: detektor pelat YOLOv11 *pretrained*, lalu PP-OCRv5, lalu *voting* dari beberapa *frame* dengan ambang kepercayaan 0,70. Yang dihitung adalah bacaan yang sudah terkonfirmasi dari klip uji.

## Slide 11 · Demo (± 15 detik pengantar, lalu video 1 menit 39 detik)

Sekarang masuk ke pertanyaan kedua tentang sistem. Sebelum menunjukkan komponennya, izinkan saya memutar video demo singkat. Video ini memperlihatkan alur lengkapnya: klip uji diputar, keputusan muncul di halaman monitor, lalu perintah dikirim ke *simulated gate controller*.

*[klik video untuk memutar; video sudah berisi narasi, jadi tunggu sampai selesai]*

## Slide 12 · Sistem yang dibangun (± 1 menit)

Yang barusan terlihat di video terdiri dari tiga komponen.

*[tunjuk tiga kotak di atas]* Pertama, ALPR *worker*, yang menjalankan YOLOv11m untuk kendaraan, YOLOv11 untuk pelat, dan PP-OCRv5. Kedua, aplikasi akses, dibangun dengan FastAPI, MySQL, dan React. Ketiga, *simulated gate controller*, yang mengambil dan menjalankan perintah gerbang.

*[tunjuk tangkapan layar besar]* Ini halaman monitor perlintasan, yang menampilkan video kamera langsung, pelat yang terbaca, tingkat kepercayaan OCR dan deteksi, serta keputusan akses. *[tunjuk dua tangkapan kecil]* Di kanan ada log akses yang mencatat setiap perlintasan beserta keputusannya, dan halaman *whitelist* kendaraan untuk admin.

Dari sisi pengujian perangkat lunak, 97 dari 98 *test backend* lulus dan 1 dilewati.

## Slide 13 · Evaluasi sistem (± 1 menit 15 detik)

Sistem dievaluasi dengan *bench run* yang dinilai, menggunakan klip uji berisi tiga perlintasan.

*[tunjuk dua angka besar]* Akurasi keputusan 100% dari target minimal 90%. Perlintasan paling lambat 856 milidetik, jauh di bawah batas 2.000 milidetik.

*[tunjuk tabel]* Rinciannya: B 1020 ZFN diharapkan diterima dan memang diterima dalam 334 milidetik. B 2082 TKE diharapkan ditolak dan ditolak dalam 856 milidetik. B 1134 RFW diharapkan ditolak dan ditolak dalam 591 milidetik. Ketiganya terbaca persis.

Saya mengulang *bench run* untuk kedua kalinya dan mendapatkan latensi 523, 660, dan 626 milidetik, juga dengan akurasi 100%. Tidak ada penerimaan yang salah maupun penolakan yang salah. Pada *run* pertama, median latensinya 591 milidetik dan rata-ratanya 594 milidetik.

## Slide 14 · Di dalam satu perlintasan (± 1 menit 15 detik)

Slide ini membedah satu perlintasan, yaitu perlintasan pertama B 1020 ZFN, sesuai Gambar 4.23.

*[ikuti garis waktu]* Pada 0 milidetik, kendaraan melewati garis pendekatan. Pada 68 milidetik, data diterima API. Pada 212 milidetik, keputusan dibuat: diterima. Pada 334 milidetik, keputusan tampil di halaman monitor. Jadi total waktunya 334 milidetik dari ujung ke ujung, dengan batas 2.000 milidetik. Perintah gerbang sendiri sudah diterbitkan pada milidetik ke-217 dan dijalankan oleh *simulated gate controller*. Kepercayaan deteksinya 0,796 dan kepercayaan OCR-nya 0,970.

*[tunjuk kartu merah]* Saya juga menguji kondisi gagal dengan *fault injection*, yaitu mengirim pelat yang tidak terbaca. Sistem menampilkannya sebagai perlu verifikasi manual dan tidak mengirim perintah gerbang. Penilaian otomatisnya juga menandai *run* tersebut karena jumlah perlintasan menjadi empat, sementara yang diharapkan tiga. Artinya, sistem tidak membuka gerbang saat ragu, dan alat penilaiannya mampu mendeteksi ketidaksesuaian.

## Slide 15 · UAT dan serah terima (± 1 menit 15 detik)

Tahap terakhir adalah *user acceptance testing* berdasarkan dokumen UAT-ALPR-OIKN-01. Seluruh kriteria penerimaan terpenuhi.

*[tunjuk tabel]* AC-1, jumlah perlintasan sesuai *ground truth*: 3 dari 3. AC-2, akurasi keputusan akses: 100%, dari target 90%. AC-3, CER bacaan terkonfirmasi: 0%, dari batas 10%. AC-4, keputusan tampil dalam 2.000 milidetik setelah perlintasan: 3 dari 3. AC-5, skenario kendaraan aktif, nonaktif, dan tidak terdaftar: semuanya lulus, dengan latensi 438, 428, dan 463 milidetik. AC-6, pelat tidak terbaca diarahkan ke verifikasi manual tanpa perintah gerbang: 1 dari 1.

*[tunjuk stempel]* Prototipe ini diterima oleh OIKN pada 23 November 2026. Yang diserahkan berupa *runbook* instalasi untuk Windows, data dan laporan evaluasi, serta panduan pengguna singkat.

## Slide 16 · Kesimpulan (± 1 menit)

Dari seluruh hasil tersebut, kedua pertanyaan penelitian telah terjawab.

Untuk pertanyaan pertama tentang model: seluruh target model terpenuhi, dengan *precision* 0,834, *recall* 0,788, F1 0,810, mAP@50 0,890, dan CER 0%.

Untuk pertanyaan kedua tentang sistem: akurasi keputusan 100% pada kedua *run*, latensi 334 sampai 856 milidetik yang masih di bawah 2.000 milidetik, UAT lulus, dan prototipe diterima oleh OIKN.

*[tunjuk catatan di bawah]* Perlu saya sampaikan juga batas keberlakuan hasil ini: pengujian dilakukan pada kondisi *bench* dengan satu klip uji singkat yang dinilai, menggunakan detektor pelat *pretrained*, dan dengan *simulated gate controller*.

## Slide 17 · Saran (± 1 menit)

Berdasarkan batas tersebut, ada beberapa langkah lanjutan menuju gerbang yang sebenarnya.

Dari sisi model: meningkatkan *precision* dan *recall* menuju 0,85 dengan citra yang menyerupai sudut pandang gerbang, melatih detektor pelat khusus pelat Indonesia, menyetel ambang kepercayaan OCR, serta membandingkan *crop* berwarna, *grayscale*, dan yang diperkuat kontrasnya untuk tiap warna pelat.

Dari sisi data dan pengujian: mengumpulkan dan melabeli rekaman NVR dalam berbagai kondisi dengan data uji yang terpisah, mengulang evaluasi sistem dengan lebih banyak perlintasan dan kasus tepi, serta mengulang UAT dengan lebih banyak petugas dan admin.

Dari sisi penerapan: mengganti *simulated controller* dengan *boom gate* yang sebenarnya, dan memeriksa posisi serta resolusi kamera di gerbang.

## Slide 18 · Terima kasih (± 20 detik)

Demikian presentasi tugas akhir saya. Terima kasih atas waktu, perhatian, dan masukan Bapak dan Ibu dosen pembimbing serta dosen penguji. Selanjutnya, saya persilakan Bapak dan Ibu untuk memberikan pertanyaan dan masukan.

Wassalamu'alaikum warahmatullahi wabarakatuh.

---

# Slide cadangan untuk sesi tanya jawab

Slide ini tidak dipresentasikan. Buka hanya jika ada pertanyaan yang relevan.

**B1 · Alur pemrosesan.** Untuk pertanyaan tentang cara kerja sistem dari *frame* kamera sampai keputusan (alur ini tidak lagi ada di slide 6).
> Dari *frame* kamera, kendaraan dideteksi dan dilacak dengan YOLOv11m. Pelat dideteksi di dalam kotak kendaraan, lalu dibaca PP-OCRv5. Bacaan dari beberapa *frame* di-*voting*, dan pelat baru dianggap terkonfirmasi jika ada dua bacaan yang sama dari *frame* berbeda. Saat kendaraan melewati garis, data perlintasan dikirim ke API, dicocokkan dengan *whitelist*, lalu keputusan ditampilkan di monitor dan perintah gerbang diterbitkan.

**B2 · Tabel 4.2 dan Tabel E.2.** Untuk pertanyaan "mengapa angka validasi berbeda dengan angka uji?"
> Pada validasi di *epoch* 104, nilainya P 0,8082, R 0,7818, F1 0,7948, dan mAP@50 0,8546. Angka yang saya laporkan sebagai hasil utama adalah evaluasi referensi pada data uji tanggal 29 November 2026. Tabel di bawahnya menunjukkan empat *checkpoint* terbaik pada data uji. *Run* -8 yang dipilih memiliki mAP@50 tertinggi, yaitu 0,890.

**B3 · *Endpoint* API.** Untuk pertanyaan tentang integrasi *worker*, API, dan gerbang.
> *Worker* mengirim perlintasan, *snapshot*, pelat terkonfirmasi, atau kegagalan pengenalan ke API. *Gate controller* mengambil perintah yang tertunda lalu mengirim *acknowledgement*. Urutan keputusannya: kegagalan pengenalan diarahkan ke verifikasi manual, pelat yang tidak terdaftar atau nonaktif ditolak, dan pelat yang cocok dengan *whitelist* diterima.

**B4 · Perubahan sejak proposal.** Untuk pertanyaan "apa yang berubah dari seminar proposal?"
> Metode pengembangan berubah dari Agile ke Waterfall. Basis data *whitelist* berubah dari SQLite ke MySQL. OCR menggunakan PaddleOCR 3.x dengan model PP-OCRv5. Deteksi pelat menggunakan detektor pelat YOLOv11 *pretrained*. Titik awal pengukuran latensi berubah dari *frame* pertama perlintasan menjadi saat kendaraan melewati garis pendekatan.

**B5 · Skenario UAT.** Untuk pertanyaan tentang cakupan UAT.
> Dokumen UAT berisi 17 skenario fungsional dalam enam kelompok: akses dan peran, keputusan akses, verifikasi manual, ketahanan sistem, audit dan keamanan, serta satu *run* penuh dengan klip yang dinilai, yang menjadi dasar AC-1 sampai AC-4.

# Pertanyaan yang mungkin muncul

- **Mengapa hanya tiga perlintasan pada klip uji?** Klip uji yang dinilai sengaja dibuat pendek dan terkontrol agar setiap perlintasan memiliki *ground truth* yang pasti. Keterbatasan ini saya sebutkan di slide kesimpulan, dan pengujian dengan lebih banyak perlintasan menjadi saran pertama di bagian data dan pengujian.
- **Mengapa gerbangnya disimulasikan?** Sesuai batasan ketujuh, integrasi *boom gate* hanya mencakup mekanisme keputusan akses. *Simulated gate controller* menjalankan protokol perintah yang sama dengan gerbang sebenarnya: mengambil perintah dan mengirim *acknowledgement*. Karena itu, penggantiannya dengan *boom gate* fisik menjadi saran penerapan.
- **Mengapa detektor pelat tidak dilatih sendiri?** Fokus pelatihan ada pada detektor kendaraan YOLOv11m. Detektor pelat menggunakan model YOLOv11 *pretrained* tanpa modifikasi, sesuai batasan ketiga. Melatih detektor khusus pelat Indonesia menjadi saran pengembangan.
- **Bagaimana jika pelat tidak terbaca atau kepercayaannya rendah?** Sistem tidak membuka gerbang. Perlintasan ditampilkan sebagai perlu verifikasi manual, seperti yang terlihat pada uji *fault injection* di slide 13 dan kriteria AC-6.
