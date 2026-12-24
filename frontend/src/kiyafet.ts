import type { Hava } from './api'

// Listeler backend/app/kiyafet.py ile aynı olmalı; backend testi bunu kontrol eder.
export const TURLER = [
  'tişört', 'polo', 'gömlek', 'uzun kollu', 'sweatshirt', 'ceket', 'yelek', 'mont',
  'pantolon', 'eşofman', 'şort', 'etek', 'elbise', 'ayakkabı', 'şapka', 'diğer',
]
export const RENKLER: Record<string, string> = {
  siyah: '#1c1c1e', beyaz: '#ffffff', krem: '#f3e9d2', gri: '#9a9da1', lacivert: '#1d2b53', mavi: '#2f6fd6',
  'açık mavi': '#a9cdf0', turkuaz: '#35b5b0', yeşil: '#3f8a4f', sarı: '#f1c933', turuncu: '#ec7f2b',
  kırmızı: '#cf2f2f', pembe: '#ee7fae', lila: '#c9aee8', mor: '#6f3fa0', kahverengi: '#6d4a32', bej: '#d8c3a0',
}
export const MEVSIMLER = ['yaz', 'bahar', 'kış']
export const TARZLAR = ['günlük', 'spor', 'iş', 'şık']
// Yerler backend/app/kombin.py ile aynı olmalı.
export const YERLER = ['okul', 'arkadaşlarla kahve', 'iş görüşmesi', 'yürüyüş', 'akşam yemeği']

export interface Ozellikler {
  tur: string
  renkler: string[]
  mevsimler: string[]
  tarzlar: string[]
}

/** "siyah ve sarı mont" */
export const adi = (p: Pick<Ozellikler, 'tur' | 'renkler'>) => `${p.renkler.join(' ve ')} ${p.tur}`.trim()

/** "3 Kasım 2026" */
export const gunYaz = (g: string) =>
  new Date(`${g}T12:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })

/** "25 Aralık Cuma" */
export const gunAdi = (g: string) =>
  new Date(`${g}T12:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', weekday: 'long' })

/** "hissedilen 6° ile 11° arası, yağmur bekleniyor." */
export const havaYaz = (h: Hava) => {
  const derece = h.en_dusuk === h.en_yuksek ? `${h.en_dusuk}°` : `${h.en_dusuk}° ile ${h.en_yuksek}° arası`
  return `hissedilen ${derece}, ${h.yagis >= 50 ? (h.kar ? 'kar' : 'yağmur') + ' bekleniyor' : 'yağış beklenmiyor'}.`
}

export const dolu = (o: Ozellikler) =>
  Boolean(o.tur && o.renkler.length && o.mevsimler.length && o.tarzlar.length)

/** Seçiliyse çıkarır, değilse ekler. Sınır dolduysa en eski seçim düşer. */
export function degistir(secili: string[], deger: string, enFazla = Infinity): string[] {
  if (secili.includes(deger)) return secili.filter((d) => d !== deger)
  return [...secili, deger].slice(-enFazla)
}
