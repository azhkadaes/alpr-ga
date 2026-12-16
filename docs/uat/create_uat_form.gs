/**
 * Creates the ALPR OIKN UAT questionnaire (adapted SUS, 10 items) as a Google Form,
 * links it to a response spreadsheet, and adds a "SUS Score" sheet that scores each response.
 *
 * Run: script.google.com > New project > paste this file > select createUatForm > Run.
 * The execution log prints the form edit link, the respondent link, and the sheet link.
 */

const ITEMS = [
  // [tone, Indonesian statement, English statement, SRS requirement / related metric]
  ['+', 'Keputusan akses muncul di dashboard cukup cepat sehingga saya dapat segera bertindak di gerbang.',
   'The access decision appeared on the dashboard fast enough for me to act at the gate.',
   'SYS.Access.Display, PER-3/PER-4 · decision displayed ≤ 2,000 ms'],
  ['-', 'Saya memerlukan pengetahuan teknis tentang model AI untuk memahami keputusan yang ditampilkan di dashboard.',
   'I needed technical knowledge of the AI model to understand the decision shown on the dashboard.',
   'USE-1 · usability without special training'],
  ['+', 'Keputusan akses (Diterima/Ditolak) sesuai dengan yang saya harapkan untuk setiap kendaraan.',
   'The access decisions (Diterima/Ditolak) matched what I expected for each vehicle.',
   'SYS.Verify.*, SYS.Access.Decide · decision accuracy ≥ 90%'],
  ['-', 'Nomor pelat yang dibaca sistem sering berbeda dengan pelat yang sebenarnya pada kendaraan.',
   'The plate number read by the system often differed from the actual plate on the vehicle.',
   'AI.OCR.Read, PER-2 · CER ≤ 10%'],
  ['+', 'Ketika pelat tidak dapat dibaca dengan yakin, sistem dengan jelas meminta saya melakukan verifikasi manual.',
   'When a plate could not be read with confidence, the system clearly told me to verify the vehicle manually.',
   'AI.OCR.LowConfidence, SYS.Access.Fallback, SAF-1'],
  ['-', 'Sistem melewatkan kendaraan yang melintas atau menampilkan kendaraan yang sama lebih dari sekali.',
   'The system missed vehicles that passed or showed the same vehicle more than once.',
   'SYS.Audit.Log, SYS.Input.Receive · matching passage count'],
  ['+', 'Kendaraan yang ditolak ditandai cukup jelas sehingga saya dapat segera menyadari dan menindaklanjutinya.',
   'Rejected vehicles were highlighted clearly enough for me to notice and follow up immediately.',
   'SYS.Access.Alert, SYS.Monitor.Alert, CI-1'],
  ['-', 'Mencari riwayat kendaraan yang melintas beserta snapshot-nya pada log akses terasa sulit.',
   'Finding a past vehicle passage and its snapshot in the access log was difficult.',
   'SYS.Audit.Retrieve, SYS.Audit.Snapshot'],
  ['+', 'Saya yakin menggunakan sistem ini untuk mengurangi pemeriksaan manual ketika kartu RFID tidak dapat digunakan.',
   'I would feel confident using this system to reduce manual checks when an RFID card cannot be used.',
   'SRS 1.3, AVL-1, PER-4 · overall acceptance'],
  ['-', 'Saya perlu banyak belajar sebelum dapat menggunakan halaman monitor, log akses, dan whitelist.',
   'I needed to learn a lot before I could use the monitor, access log and allowlist pages.',
   'USE-1, UI-1, UI-2 · learnability'],
];

const SCENARIOS = [
  'UAT-01 Login', 'UAT-02/03 Hak akses & kelola whitelist', 'UAT-04 Kendaraan terdaftar aktif',
  'UAT-05 Kendaraan tidak aktif', 'UAT-06 Pelat tidak terdaftar', 'UAT-07/08 Verifikasi manual (pelat tidak terbaca)',
  'UAT-09 Batas waktu passage', 'UAT-12 Status worker', 'UAT-13/14 Log akses & filter', 'UAT-17 Rekaman uji penuh',
  'UAT-18–23 Antrean kendaraan & pelat terpotong',
];

function createUatForm() {
  const form = FormApp.create('UAT Prototipe ALPR – Otomasi Akses Kendaraan OIKN');
  form.setDescription(
    'Kuesioner User Acceptance Testing (UAT) untuk prototipe Automatic License Plate Recognition (ALPR) ' +
    'pada Otorita Ibu Kota Nusantara. Isi setelah Anda menyelesaikan skenario uji sesuai peran Anda. ' +
    'Jawaban hanya digunakan untuk keperluan penelitian tugas akhir.\n\n' +
    'User acceptance questionnaire for the ALPR prototype. Complete it after finishing the test scenarios for your role.'
  );
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setLimitOneResponsePerUser(false);
  form.setProgressBar(true);

  // Section 1: respondent
  form.addTextItem().setTitle('Nama responden / Respondent name').setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Peran / Role')
    .setChoiceValues(['Petugas Keamanan (Security Officer)', 'Admin Sistem (System Admin)', 'Pemilik penerimaan OIKN (Acceptance owner)'])
    .setRequired(true);
  form.addDateItem().setTitle('Tanggal pengujian / Test date').setRequired(true);
  form.addCheckboxItem()
    .setTitle('Skenario yang Anda jalankan / Scenarios you performed')
    .setChoiceValues(SCENARIOS)
    .setRequired(true);

  // Section 2: adapted SUS items
  form.addPageBreakItem()
    .setTitle('Kuesioner Usabilitas / Usability Questionnaire')
    .setHelpText('Pilih 1 (Sangat Tidak Setuju) sampai 5 (Sangat Setuju) untuk setiap pernyataan. ' +
                 'Jawab berdasarkan pengalaman Anda selama pengujian.');
  ITEMS.forEach(function (it, i) {
    form.addScaleItem()
      .setTitle((i + 1) + '. ' + it[1])
      .setHelpText(it[2])
      .setBounds(1, 5)
      .setLabels('Sangat Tidak Setuju', 'Sangat Setuju')
      .setRequired(true);
  });

  // Section 3: feedback
  form.addPageBreakItem().setTitle('Masukan / Feedback');
  form.addParagraphTextItem().setTitle('Kendala yang Anda temui selama pengujian / Problems you encountered');
  form.addParagraphTextItem().setTitle('Saran perbaikan / Suggestions for improvement');

  // Linked spreadsheet and scoring sheet
  const ss = SpreadsheetApp.create('UAT ALPR OIKN – Responses');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
  SpreadsheetApp.flush();
  Utilities.sleep(3000);
  const responses = ss.getSheets().filter(function (s) { return s.getFormUrl(); })[0] || ss.getSheets()[0];
  const src = "'" + responses.getName() + "'!";

  // Response columns: A timestamp, B name, C role, D date, E scenarios, F..O = Q1..Q10, P..Q feedback
  const score = ss.insertSheet('SUS Score');
  score.getRange('A1:N1').setValues([[
    'Name', 'Role', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9', 'Q10', 'SUS score (0–100)', 'Grade',
  ]]).setFontWeight('bold');
  const rows = [];
  for (let r = 2; r <= 101; r++) {
    const rowRef = function (col) { return src + col + r; };
    const qs = 'FGHIJKLMNO'.split('').map(function (c, i) {
      // contribution per item: odd (positive) = x-1, even (negative) = 5-x
      return '=IF(' + rowRef(c) + '="","",' + (i % 2 === 0 ? rowRef(c) + '-1' : '5-' + rowRef(c)) + ')';
    });
    rows.push([
      '=IF(' + rowRef('B') + '="","",' + rowRef('B') + ')',
      '=IF(' + rowRef('C') + '="","",' + rowRef('C') + ')',
    ].concat(qs).concat([
      '=IF(C' + r + '="","",SUM(C' + r + ':L' + r + ')*2.5)',
      '=IF(M' + r + '="","",IF(M' + r + '>80.3,"Excellent",IF(M' + r + '>=68,"Good",IF(M' + r + '>=51,"OK","Poor"))))',
    ]));
  }
  score.getRange(2, 1, rows.length, 14).setFormulas(rows);

  const sum = ss.insertSheet('Summary');
  sum.getRange('A1:B1').setValues([['Metric', 'Value']]).setFontWeight('bold');
  sum.getRange('A2:B5').setFormulas([
    ['Respondents', "=COUNT('SUS Score'!M2:M101)"],
    ['Mean SUS score', "=IFERROR(AVERAGE('SUS Score'!M2:M101),\"\")"],
    ['Std. deviation', "=IFERROR(STDEV('SUS Score'!M2:M101),\"\")"],
    ['Accepted (≥ 68)?', '=IF(B3="","",IF(B3>=68,"Yes","No"))'],
  ]);
  sum.getRange('A7:D7').setValues([['Item', 'Mean contribution (0–4)', 'Mean raw response (1–5)', 'SRS requirement · metric']])
    .setFontWeight('bold');
  const itemRows = ITEMS.map(function (it, i) {
    const scoreCol = String.fromCharCode(67 + i);   // C..L in SUS Score
    const rawCol = 'FGHIJKLMNO'.charAt(i);         // F..O in responses
    return ['Q' + (i + 1) + ' (' + it[0] + ')',
            "=IFERROR(AVERAGE('SUS Score'!" + scoreCol + '2:' + scoreCol + '101),"")',
            '=IFERROR(AVERAGE(' + src + rawCol + '2:' + rawCol + '101),"")',
            it[3]];
  });
  sum.getRange(8, 1, itemRows.length, 4).setValues(itemRows);
  sum.autoResizeColumns(1, 4);

  Logger.log('Edit form:      ' + form.getEditUrl());
  Logger.log('Respondent URL: ' + form.getPublishedUrl());
  Logger.log('Responses:      ' + ss.getUrl());
}
