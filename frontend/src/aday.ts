import type { Ozellikler } from './kiyafet'

/** "Bunu alayım mı?" ekranında seçilen ve düzeltilen ürün; "Aldım" denince onay ekranı bununla açılır. */
export interface Aday {
  no: number | null // Gemini'nin kaçıncı önerisi; elle girildiyse boş
  ozellikler: Ozellikler
}
const anahtar = (fotografId: number) => `aday-${fotografId}`

export const adayYaz = (fotografId: number, a: Aday) => sessionStorage.setItem(anahtar(fotografId), JSON.stringify(a))
export const adayOku = (fotografId: number): Aday | null => JSON.parse(sessionStorage.getItem(anahtar(fotografId)) ?? 'null')
