// What each rule means for the person reading it, and what to do next.
export const ADVICE = {
  "missing-column": "Anything that reads this column will fail or show blanks. Ask for the export again.",
  "renamed-column": "Formulas and imports look for the old name. Rename it back or update them.",
  "new-column": "Usually harmless. Check that nothing reads columns by position.",
  "column-order": "Anything that reads by position now reads the wrong column.",
  delimiter: "The file is split differently. Imports may see one giant column.",
  "row-count": "Rows were lost or added. Check the export range and filters.",
  "ragged-row": "Some rows have too many or too few cells, often from a stray comma.",
  "summary-row": "A total counted as data doubles your sums. Remove it before loading.",
  "stale-file": "This looks like an old file sent again.",
  "vanished-rows": "Records that were in the last file are not in this one.",
  decreased: "A running total normally only rises.",
  "duplicate-row": "The same rows appear twice, so sums are inflated.",
  "duplicate-key": "An ID that should be unique repeats.",
  nulls: "More blanks than usual.",
  encoding: "Accented letters are broken. Export again as UTF-8.",
  "scientific-notation": "A spreadsheet rounded long numbers. The digits cannot be recovered from this file.",
  "leading-zero": "A spreadsheet stripped zeros from IDs, so matching will fail.",
  type: "Text where a number or date should be.",
  scale: "The unit may have changed, such as cents instead of dollars.",
  range: "Unusual values. They may be real; look before trusting them.",
  category: "A value not seen before.",
};

export const BREAKS = [
  ["swap", "swap two columns"],
  ["drop", "lose a column"],
  ["hundred", "multiply by 100"],
  ["total", "add a total row"],
  ["blanks", "blank some cells"],
  ["accents", "garble the accents"],
  ["semicolons", "use semicolons"],
];
