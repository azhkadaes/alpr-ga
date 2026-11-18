/** Form validation only. Access decisions are exclusively produced by Python. */
export function normalizePlate(plate: string): string {
  return plate.trim().toUpperCase().replace(/\s+/g, "");
}
