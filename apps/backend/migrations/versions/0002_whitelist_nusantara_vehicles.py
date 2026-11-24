"""Whitelist the Nusantara vehicles from the July 2026 vehicle list (Data Mobil Bulan Juli 2026).

Only vehicles whose Lokasi is Nusantara are added; Jakarta vehicles and the three
tank trucks with no plate are left out. The owner is the Nama column and the note
is the Jabatan column. A plate already on the whitelist is left as it is, so an
entry an officer edited or disabled is not overwritten.
"""
from datetime import datetime, timezone
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# (nomor_pelat, plate_key, nama_pemilik, catatan), written out so this revision
# stays fixed when the plate rules in the app change.
VEHICLES = [
    ('B 1768 SQH', 'B1768SQH', 'Dr. (H.C.) Ir. H. M. Basuki Hadimuljono, M.Sc., Ph.D.', 'Kepala Otorita Ibu Kota Nusantara'),
    ('B 1162 SQW', 'B1162SQW', 'Operasional Ibu Kepala OIKN', None),
    ('B 1122 SQI', 'B1122SQI', 'Bimo Adi Nursanthyasto, S.T., M.B.A', 'Sekretaris Otorita Ibu Kota Nusantara'),
    ('B 1124 SQI', 'B1124SQI', 'Agung Dodit Muliawan, Ph.D, Ak., CA', 'Kepala Unit Kerja Hukum dan Kepatuhan'),
    ('B 1082 SQI', 'B1082SQI', 'Mia Amalia, S.T., M.Si, Ph.D.', 'Deputi Bidang Perencanaan dan Pertanahan'),
    ('B 1084 SQI', 'B1084SQI', 'Dr. Thomas Umbu Pati Tena Bolodadi, M.Si.', 'Deputi Bidang Pengendalian Pembangunan'),
    ('B 1080 SQI', 'B1080SQI', 'Drs. H. Alimuddin, M.Si.', 'Deputi Bidang Sosial, Budaya, dan Pemberdayaan Masyarakat'),
    ('B 1097 SQI', 'B1097SQI', 'Dr. Agung Indrajit, S.T., M.Sc.', 'Deputi Bidang Transformasi Hijau dan Digital'),
    ('B 1078 SQI', 'B1078SQI', 'Dr. Myrna Asnawati Safitri, S.H., M.S.I.', 'Deputi Bidang Lingkungan Hidup dan Sumber Daya Alam'),
    ('B 1093 SQI', 'B1093SQI', 'Sudiro Roi Santoso, S.T., M.T.', 'Deputi Bidang Pendanaan dan Investasi'),
    ('B 1095 SQI', 'B1095SQI', 'Aswin Grandiarto Sukahar, S.T., MBEnv.', 'Deputi Bidang Sarana dan Prasarana'),
    ('B 1210 SQS', 'B1210SQS', 'Troy Harrold Yohanes Pantouw, P.S. Psi., MA., FPR.', 'Staf Khusus Bidang Komunikasi Publik'),
    ('B 1208 SQS', 'B1208SQS', 'Irjen Pol Edgar Diponegoro, S.I.K., M.H.', 'Staf Khusus Bidang Keamanan dan Keselamatan Publik'),
    ('B 1239 SQS', 'B1239SQS', 'Ir. Imam Santoso Ernawi, MCM, M.Sc', 'Staf Khusus Bidang Perencanaan Pembangunan'),
    ('B 1216 SQS', 'B1216SQS', 'DR. Binsar H. Simanjuntak Ak, MBA, CPMA, CFr.A., CA. QIA', 'Staf Khusus Bidang Audit dan Pengawasan Pembangunan'),
    ('B 2377 UJC', 'B2377UJC', 'I Gusti Agung Krisna Murti RS', 'Kepala Biro Perencanaan, Organisasi, dan Kerja Sama'),
    ('B 2369 UJC', 'B2369UJC', 'Moh. Zamroni, S.Sos., M.M.', 'Kepala Biro Sumber Daya Manusia dan Hubungan Masyarakat'),
    ('KT 1406 HA', 'KT1406HA', "Muji Budda'wah, S.E., M.E.", 'Kepala Biro Keuangan, Barang Milik Negara, dan Aset Dalam Penguasaan'),
    ('B 2074 UJB', 'B2074UJB', 'Yati Suharyani, S.T.', '(Plt.) Kepala Biro Umum dan Pengadaan Barang/Jasa'),
    ('B 2383 UJC', 'B2383UJC', 'Ratih Febriana, S.H., M.H.', '(Plt.) Direktur Hukum'),
    ('B 2898 UJB', 'B2898UJB', 'Ahmad Burhanudin, S.H., M.H.', 'Direktur Kepatuhan'),
    ('B 1408 UJZ', 'B1408UJZ', 'Kaeshar Eksa, S.T., M.Eng.', 'Direktur Pengawasan dan Audit Internal'),
    ('B 2082 UJC', 'B2082UJC', 'Pungky Widiaryanto, S.Hut., M.Sc.', 'Direktur Perencanaan Makro'),
    ('B 2387 UJC', 'B2387UJC', 'Mirwansyah Prawiranegara, S.T., M.Sc.', 'Direktur Perencanaan Mikro'),
    ('B 2371 UJC', 'B2371UJC', 'Dr. Firyadi, S.P., M.Si.', 'Direktur Pertanahan'),
    ('B 2914 UJB', 'B2914UJB', 'Kuswanto, S.STP., MURP., Ph.D.', 'Direktur Pengendalian Penyelenggaraan Pemerintahan dan Perizinan Pembangunan'),
    ('KT 1496 ZE', 'KT1496ZE', 'dr. Silveria Octaviana Bailia, M.M.', 'Direktur Pengawasan, Pemantauan, dan Evaluasi'),
    ('B 1308 PJV', 'B1308PJV', 'Brigjen Pol. Fransiscus Barung Mangera, S.I.K., M.Han.', 'Direktur Ketentraman dan Ketertiban Umum'),
    ('B 2076 UJC', 'B2076UJC', 'Dr. Suwito, SKM, M.Kes.', 'Direktur Pelayanan Dasar'),
    ('B 2680 UJB', 'B2680UJB', 'Dr. Conrita Ermanto, Msi', 'Direktur Pemberdayaan Masyarakat'),
    ('B 2391 UJC', 'B2391UJC', 'Muhsin Palinrungi, S.S., M.A.', 'Direktur Kebudayaan, Pariwisata, dan Ekonomi Kreatif'),
    ('KT 1106 ZG', 'KT1106ZG', 'Tonny Agus Setiono, S.Si.T, MT', 'Direktur Pengembangan Ekosistem Digital'),
    ('B 2894 UJB', 'B2894UJB', 'Agus Gunawan, ST., M.Eng.', 'Direktur Transformasi Hijau'),
    ('KT 1935 HC', 'KT1935HC', 'Lazuardi Nasution, MBA.', 'Direktur Lingkungan Hidup dan Penanggulangan Bencana'),
    ('B 2072 UJC', 'B2072UJC', 'Dr. Onesimus Patiung, S.Hut., M.P.', 'Direktur Pengembangan Pemanfaatan Kehutanan dan Sumber Daya Air'),
    ('B 2912 UJB', 'B2912UJB', 'Dr. P. Setia Lenggono, S.Sos., M.Si.', 'Direktur Ketahanan Pangan'),
    ('B 2563 UJB', 'B2563UJB', 'Ferdinand Kana Lo, S.T., M.T.', 'Direktur Investasi dan Kemudahan Berusaha'),
    ('KT 1730 ZG', 'KT1730ZG', 'Insyafiah, S.E., Ak., M.B.A.', 'Direktur Pendanaan'),
    ('B 2554 UJB', 'B2554UJB', 'Muh. Naufal Aminuddin, S.T., M.M.', 'Direktur Pembiayaan'),
    ('D 1381 ALJ', 'D1381ALJ', 'Cakra Nagara, S.T., M.T., M.E.', 'Direktur Sarana Prasarana Dasar'),
    ('B 2068 UJC', 'B2068UJC', 'Ir. Agus Ahyar, MSc.', 'Direktur Sarana Prasarana Sosial'),
    ('B 2385 UJC', 'B2385UJC', 'Pool', 'Direktur Data dan Kecerdasan Buatan'),
    ('B 2904 UJB', 'B2904UJB', 'Pool', 'Direktur Pengelolaan Gd, Kawasan dan Perkotaan'),
    ('KT 1570 ZG', 'KT1570ZG', 'Agus Sutamin, S.Sos, M.Si.', 'Tenaga Ahli Kepala Otorita Ibu Kota Nusantara Bidang Lingkungan Hidup Dan Terbuka Hijau'),
    ('KT 1914 HB', 'KT1914HB', 'Abdul Muis', 'Tenaga Ahli Kepala Otorita Ibu Kota Nusantara Pengadaan Barang/Jasa'),
    ('KT 1109 YZ', 'KT1109YZ', 'Eko Suhendratma', 'Ketua Tim Pusaka'),
    ('B 9533 SSC', 'B9533SSC', 'Operasional Biro Perencanaan, Organisasi, dan Kerja Sama', 'Operasional kegiatan peningkatan inisiatif kerja sama'),
    ('KT 1280 ZD', 'KT1280ZD', 'Operasional Biro Sumber Daya Manusia dan Hubungan Masyarakat', None),
    ('KT 1533 HB', 'KT1533HB', 'Operasional Biro Sumber Daya Manusia dan Hubungan Masyarakat', None),
    ('KT 1102 HC', 'KT1102HC', 'Operasional Biro Sumber Daya Manusia dan Hubungan Masyarakat', None),
    ('KT 1630 VP', 'KT1630VP', 'Operasional Biro Keuangan, Barang Milik Negara, dan Aset Dalam Penguasaan', None),
    ('KT 8166 VP', 'KT8166VP', 'Operasional Biro Keuangan, Barang Milik Negara, dan Aset Dalam Penguasaan', None),
    ('B 1247 SQS', 'B1247SQS', 'Operasional Bagian Tata Usaha', 'Kepala Bagian Tata Usaha'),
    ('B 1245 SQS', 'B1245SQS', 'Operasional Bagian Protokol', 'Kepala Bagian Protokol'),
    ('B 1576 SQR', 'B1576SQR', 'Operasional Bagian Protokol', 'Bagian Protokol'),
    ('B 9246 SSC', 'B9246SSC', 'Operasional Bagian Protokol', 'Patwal Protokol (Nusantara)'),
    ('B 1232 SQS', 'B1232SQS', 'Operasional Bagian Rumah Tangga', 'Kepala Bagian Rumah Tangga'),
    ('KT 1791 YP', 'KT1791YP', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', 'Di Pakai Imam Masjid IKN'),
    ('KT 1531 HB', 'KT1531HB', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('KT 1309 ZD', 'KT1309ZD', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('KT 1094 HC', 'KT1094HC', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('B 9529 SSC', 'B9529SSC', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', 'Satgas Penindakan Penanggulangan Aktivitas Ilegal di IKN'),
    ('B 9531 SSC', 'B9531SSC', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('B 9535 SSC', 'B9535SSC', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('B 9508 SSC', 'B9508SSC', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('B 9635 SQU', 'B9635SQU', 'Operasional Biro Umum dan Pengadaan Barang/Jasa', None),
    ('B 2078 UJC', 'B2078UJC', 'Pelayanan Tamu VIP Medan Berat', 'Pelayanan Tamu VIP Medan Berat'),
    ('B 9243 SSC', 'B9243SSC', 'Operasional Direktorat Tantribum', None),
    ('KT 8180 VP', 'KT8180VP', 'Operasional Direktorat P5', None),
    ('KT 8183 VP', 'KT8183VP', 'Operasional Deputi Bidang Pengendalian Pembangunan', None),
    ('KT 1950 OU', 'KT1950OU', 'Operasional Direktorat P5', None),
    ('KT 8167 VP', 'KT8167VP', 'Operasional Direktorat Lingkungan Hidup dan Penanggulangan Bencana', None),
    ('KT 8162 VP', 'KT8162VP', 'Operasional Kedeputian Bidang Lingkungan Hidup dan Sumber Daya Alam', 'Operasional Pengembangan Pemanfaatan Kehutanan dan Sumber Daya Air'),
    ('B 2016 SHX', 'B2016SHX', 'Kendaraan Fungsional Mobil Ambulan', None),
    ('B 2018 SHX', 'B2018SHX', 'Kendaraan Fungsional Mobil Jenazah', None),
]

whitelist_entries = sa.table(
    "whitelist_entries",
    sa.column("nomor_pelat", sa.String),
    sa.column("plate_key", sa.String),
    sa.column("nama_pemilik", sa.String),
    sa.column("status", sa.Boolean),
    sa.column("catatan", sa.String),
    sa.column("created_at", sa.DateTime),
    sa.column("updated_at", sa.DateTime),
)


def upgrade():
    bind = op.get_bind()
    keys = [key for _, key, _, _ in VEHICLES]
    existing = set(bind.execute(
        sa.select(whitelist_entries.c.plate_key).where(whitelist_entries.c.plate_key.in_(keys))).scalars())
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = [{"nomor_pelat": pelat, "plate_key": key, "nama_pemilik": nama, "status": True,
             "catatan": catatan, "created_at": now, "updated_at": now}
            for pelat, key, nama, catatan in VEHICLES if key not in existing]
    if rows:
        op.bulk_insert(whitelist_entries, rows)


def downgrade():
    # Also removes a listed plate that was whitelisted by hand before this revision ran.
    op.execute(whitelist_entries.delete().where(
        whitelist_entries.c.plate_key.in_([key for _, key, _, _ in VEHICLES])))
