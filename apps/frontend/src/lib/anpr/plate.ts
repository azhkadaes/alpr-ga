/** The plate key: the plate without spaces, for comparing and searching plates. */
export function plateKey(plate: string): string {
  return plate.toUpperCase().replace(/\s+/g, "");
}

export const PLATE_HINT = "1–2 huruf, 1–4 angka, lalu 0–3 huruf. Minimal 3 karakter.";

/**
 * Why the form cannot accept a plate, or null if it can. Python owns the rule and checks it again when
 * the entry is saved; both sides are tested on the cases in the backend's plate_cases.json.
 */
export function plateError(value: string): string | null {
  const plate = value.trim().toUpperCase();
  if (!plate) return "Nomor pelat wajib diisi.";
  if (/^[A-Z]{1,2}\s*0/.test(plate)) return "Angka pelat tidak boleh diawali 0.";
  if (!/^[A-Z]{1,2}\s*[1-9]\d{0,3}\s*[A-Z]{0,3}$/.test(plate))
    return "Format pelat tidak sesuai. Contoh: KT 1234 US.";
  if (plateKey(plate).length < 3) return "Nomor pelat minimal 3 karakter. Contoh: KT 1.";
  return null;
}
