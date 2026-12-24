import type { Ozellikler } from './kiyafet'

export type Kaynak = 'ayna' | 'galeri' | 'ekran'
export interface Benzer {
  id: number
  tur: string
  renkler: string[]
  fotograf_id: number
}
export interface Oneri extends Ozellikler {
  benzerler: Benzer[]
}
export interface Parca extends Ozellikler {
  id: number
  fotograf_id: number
  giyme_sayisi: number
  kirli: boolean
}
export interface ParcaDetayi extends Ozellikler {
  id: number
  fotograflar: number[]
  giyme_sayisi: number
  son_giyme: string | null
  kirli: boolean
}
export interface Onaylanan extends Ozellikler {
  oneri_no: number | null
  mevcut_parca_id: number | null
}

export type Unutulan = Benzer & { son_giyme: string | null }

export type HavaSinifi = 'sıcak' | 'ılık' | 'soğuk'
export interface Hava {
  sehir: string
  sinif: HavaSinifi
  en_dusuk: number
  en_yuksek: number
  yagis: number
  kar: boolean
}
export interface Kombin {
  id: number
  yer: string
  hava: HavaSinifi
  neden: string
  notlar: string[]
  giyildi: boolean
  parcalar: { id: number; tur: string; renkler: string[]; fotograf_id: number }[]
}

export interface PlanGunu {
  gun: string
  hava: Hava | null
  kombin: Kombin | null
  uyarilar: string[]
}
/** `hatalar`: kombini kurulamayan günlerin nedeni. */
export interface Hafta {
  gunler: PlanGunu[]
  hatalar: Record<string, string>
}

export interface Cevap {
  karar: 'al' | 'bekle'
  ad: string
  nedenler: string[]
  benzerler: (Benzer & { giyme_sayisi: number })[]
  uyum: { gorev: string; sayi: number }[]
}

/** `parcalar` görseldekilerle aynı sırada. */
export interface Benzet {
  parcalar: {
    kombine_girer: boolean
    secili: boolean
    bulunan: Benzer | null
    notlar: string[]
  }[]
  kombin: Benzer[]
  eklenen: string[]
  eksik: string[]
  mevsimler: string[]
}

export interface Eksik {
  sonuc: 'al' | 'alma' | 'yetmez'
  baslik: string
  oneri: { ad: string; renkler: string[]; mevsimler: string[]; tarzlar: string[] } | null
  nedenler: string[]
  ornek: { baslik: string; parcalar: Benzer[] } | null
}

export class ApiHatasi extends Error {
  durum: number
  constructor(mesaj: string, durum: number) {
    super(mesaj)
    this.durum = durum
  }
}

async function gonder(metot: string, adres: string, govde?: unknown): Promise<Response> {
  let yanit: Response
  try {
    yanit = await fetch(`/api${adres}`, {
      method: metot,
      headers: govde && !(govde instanceof FormData) ? { 'Content-Type': 'application/json' } : undefined,
      body: govde instanceof FormData ? govde : govde ? JSON.stringify(govde) : undefined,
    })
  } catch {
    throw new ApiHatasi('Bağlantı kurulamadı. İnternetini kontrol edip tekrar dene.', 0)
  }
  if (!yanit.ok) {
    const detay = await yanit.json().then((j) => j.detail, () => null)
    if (yanit.status === 401) window.dispatchEvent(new Event('oturum-bitti'))
    throw new ApiHatasi(typeof detay === 'string' ? detay : 'Bir şeyler ters gitti. Tekrar dene.', yanit.status)
  }
  return yanit
}

async function istek<T>(metot: string, adres: string, govde?: unknown): Promise<T> {
  const yanit = await gonder(metot, adres, govde)
  return (yanit.status === 204 ? undefined : await yanit.json()) as T
}

const yalnizOzellikler = ({ tur, renkler, mevsimler, tarzlar }: Ozellikler) => ({ tur, renkler, mevsimler, tarzlar })

interface Gorsel {
  resim: Blob | null // fotoğraflardan kurulamıyorsa null
  kesilemeyen: number[] | null // parça numaraları; hiç kesim yapılmadıysa null
}
const gorseller = new Map<string, Promise<Gorsel>>()

async function gorselAl(id: number | undefined, parcalar: number[], yeniden: boolean): Promise<Gorsel> {
  const sorgu = new URLSearchParams(id ? [] : parcalar.map((p) => ['parca', String(p)]))
  if (yeniden) sorgu.set('yeniden', 'true')
  const yanit = await gonder('GET', `${id ? `/kombinler/${id}` : '/benzet'}/gorsel${String(sorgu) && `?${sorgu}`}`)
  return {
    resim: yanit.status === 204 ? null : await yanit.blob(),
    kesilemeyen: yanit.headers.get('X-Kesilemeyen')?.split(',').filter(Boolean).map(Number) ?? null,
  }
}

type Kisi = { eposta: string }

export const api = {
  ben: () => istek<Kisi>('GET', '/ben'),
  kayit: (eposta: string, sifre: string) => istek<Kisi>('POST', '/kayit', { eposta, sifre }),
  giris: (eposta: string, sifre: string) => istek<Kisi>('POST', '/giris', { eposta, sifre }),
  cikis: () => istek<void>('POST', '/cikis'),
  parcalar: (filtre: Record<string, string>) =>
    istek<Parca[]>('GET', `/parcalar?${new URLSearchParams(Object.entries(filtre).filter(([, d]) => d))}`),
  parca: (id: number) => istek<ParcaDetayi>('GET', `/parcalar/${id}`),
  duzelt: (id: number, o: Ozellikler) => istek<void>('PUT', `/parcalar/${id}`, yalnizOzellikler(o)),
  sil: (id: number) => istek<void>('DELETE', `/parcalar/${id}`),
  kirliyiIsaretle: (id: number, kirli: boolean) => istek<void>('PUT', `/parcalar/${id}/kirli`, { kirli }),
  hepsiYikandi: () => istek<void>('POST', '/parcalar/yikandi'),
  bekleyen: () => istek<{ id: number; kaynak: Kaynak }[]>('GET', '/fotograflar/bekleyen'),
  /** `aday`: almayı düşündüğü ürün; dolaba girmez. */
  yukle: (dosya: Blob, kaynak: Kaynak, kirpildi: boolean, aday = false) => {
    const f = new FormData()
    f.set('dosya', dosya, 'fotograf.jpg')
    f.set('kaynak', kaynak)
    f.set('kirpildi', String(kirpildi))
    f.set('aday', String(aday))
    return istek<{ id: number }>('POST', '/fotograflar', f)
  },
  tani: (id: number) => istek<{ hata: string | null; onaylandi: boolean; parcalar: Oneri[] }>('POST', `/fotograflar/${id}/tani`),
  benzerler: (id: number, o: Ozellikler) =>
    istek<Benzer[]>('POST', `/fotograflar/${id}/benzerler`, yalnizOzellikler(o)),
  onayla: (id: number, parcalar: Onaylanan[]) => istek<{ parcalar: number[] }>('POST', `/fotograflar/${id}/onayla`, { parcalar }),
  vazgec: (id: number) => istek<void>('DELETE', `/fotograflar/${id}`),
  alayim: (o: Ozellikler) => istek<Cevap>('POST', '/alayim', yalnizOzellikler(o)),
  /** `secili` verilmezse her görevden ilk parça alınır; `ekle` aynı görevdeki seçili parçanın yerine geçer. */
  benzet: (parcalar: Ozellikler[], secili?: number[], ekle?: number) =>
    istek<Benzet>('POST', '/benzet', { parcalar: parcalar.map(yalnizOzellikler), secili, ekle }),
  eksik: () => istek<Eksik>('GET', '/eksik'),
  yerler: (parca: number, hava?: HavaSinifi) =>
    istek<{ yerler: string[]; neden: string | null }>('GET', `/kombinler/yerler/${parca}${hava ? `?hava=${encodeURIComponent(hava)}` : ''}`),
  unutulan: () => istek<Unutulan[]>('GET', '/unutulan'),
  hava: () => istek<Hava>('GET', '/hava'),
  bugunku: (parca?: number) => istek<Kombin[]>('GET', `/kombinler/bugun${parca ? `?parca=${parca}` : ''}`),
  /** `hava` yalnızca hava durumu alınamadıysa dolu; `istemedigi`: "Başka öner" denilen kombin; `parca`: mutlaka olacak parça. */
  kombin: (yer: string, hava?: HavaSinifi, istemedigi?: number, parca?: number) =>
    istek<Kombin>('POST', '/kombinler', { yer, hava, istemedigi, parca }),
  hafta: () => istek<Hafta>('GET', '/hafta'),
  /** `yer` boşsa o günün planı kaldırılır; `yenile`: "Başka öner". */
  haftayiHazirla: (gunler: { gun: string; yer: string | null; yenile?: boolean }[]) =>
    istek<Hafta>('POST', '/hafta', { gunler }),
  gorsel: (id: number | undefined, parcalar: Kombin['parcalar'], yeniden = false) => {
    // Ekran aynı anda iki kez açılırsa tek istek gider; Gemini'nin ücretsiz sınırı boşa harcanmaz.
    // Parça bu arada düzeltildiyse süren istek eski görseli getirir, yenisi istenir.
    const anahtar = JSON.stringify([id, yeniden, parcalar.map((p) => [p.id, p.tur, p.renkler, p.fotograf_id])])
    const suren = gorseller.get(anahtar) ?? gorselAl(id, parcalar.map((p) => p.id), yeniden).finally(() => gorseller.delete(anahtar))
    gorseller.set(anahtar, suren)
    return suren
  },
  giydim: (id: number) => istek<void>('POST', `/kombinler/${id}/giydim`),
  giymedim: (id: number) => istek<void>('DELETE', `/kombinler/${id}/giydim`),
}

/** Parçanın fotoğraftan kesilmiş hâli; yalnızca kombin görseli hazırlandıktan sonra vardır. */
export const kesimAdresi = (id: number) => `/api/parcalar/${id}/kesim`
export const fotografAdresi = (id: number) => `/api/fotograflar/${id}`
