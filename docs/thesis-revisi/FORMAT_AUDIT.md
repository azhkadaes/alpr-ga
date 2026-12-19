# Thesis format audit against the ITK guide (Panduan Kepenulisan Tugas Akhir 2025, ch. 3)

Done on 19 Dec 2026 on the original thesis doc. Every change below was made as a **suggestion**.

| Guide rule | Finding | Suggested change |
| --- | --- | --- |
| 3.1d Margins: inside 4 cm, top/outside/bottom 3 cm | 2.54 cm on all sides | Left 4 cm, right/top/bottom 3 cm. Google Docs has no mirror margins: set "Mirror margins" in Word when exporting for double-sided print. |
| 3.1f First line indented 1 cm | 24 body paragraphs used 1.27 cm or 0 | 1 cm on all of them; two centred, 1.06-spaced body paragraphs (Ch. 4) set to justified, 1.5 spacing |
| 3.2d No first person | "after we joined two components…" (3.1 Prototype Overview) | "after the two components, the ALPR worker and the access application, are joined" |
| 3.5b–e Caption number and title, single spacing, centred; figure caption under figure, table caption above table | All captions already in the right place; spacing was 1.1–1.5; some captions fully bold, some fully plain | Every caption: spacing 1, centred, "Figure x.y"/"Table x.y" bold, title regular (as in the guide's example) |
| Sub-figure labels (a), (b), … under each image | 17 labels shared a line with their image (Fig. 4.5, 4.10, 4.17, 4.18, 4.24, 4.29), so they could sit beside it | Each label moved to its own line directly under its image |
| 3.5f Table text single spacing | Table cells at 1.06–1.5 | Spacing 1 in every table from Chapter 1 on; table "Note." lines spacing 1 |
| 3.7d References: hanging indent 1.27 cm | Hanging indent 1 cm | Hanging indent 1.27 cm; list already alphabetical |

Checked and already compliant: Times New Roman 12, 1.5 spacing, justified body; chapter titles upper case, centred, bold 14;
sub-chapter titles bold 12 from the left margin; no numbered equations needed (formulas are in Table 2.x).

Left for the author:
- With the new margins the text width is 14 cm (396.9 pt). Six images (400–455 pt, including the Table 3.6 schedule)
  and ten tables (Tables 2.1, 2.2, 2.4, 2.x related studies, appendix tables; 406–506 pt) are wider and must be resized
  after accepting the margin suggestion. The Docs API cannot resize images.
- The guide's example puts "BAB 1" and the chapter title on two lines; the thesis uses one line ("CHAPTER 1 INTRODUCTION").
- Header ("Prototipe Program Studi …"), page numbers bottom right (roman for front matter) and the ITK watermark
  are page settings not checked here.
