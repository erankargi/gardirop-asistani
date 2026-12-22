/** Yüzde olarak seçilen alan. */
export interface Alan {
  x: number
  y: number
  width: number
  height: number
}

const EN_BUYUK_KENAR = 1280

/** Fotoğrafın neredeyse tamamını seçmek kırpma sayılmaz; çok küçük alan da yanlışlıkla dokunmaktır. */
export function kirpmaGecerli(a: Alan | undefined): a is Alan {
  if (!a) return false
  const oran = (a.width * a.height) / 10000
  return a.width >= 5 && a.height >= 5 && oran <= 0.95
}

/** Kırpılacak bölgeyi ve küçültülmüş boyutu piksel olarak verir. */
export function boyutla(genislik: number, yukseklik: number, a?: Alan) {
  const { x, y, width, height } = a ?? { x: 0, y: 0, width: 100, height: 100 }
  const w = (genislik * width) / 100
  const h = (yukseklik * height) / 100
  const olcek = Math.min(1, EN_BUYUK_KENAR / Math.max(w, h))
  return {
    x: (genislik * x) / 100, y: (yukseklik * y) / 100, w, h,
    cw: Math.max(1, Math.round(w * olcek)), ch: Math.max(1, Math.round(h * olcek)),
  }
}

/** Kırpma telefonda yapılır; sunucuya yalnızca bu fonksiyonun sonucu gider. */
export function hazirla(resim: HTMLImageElement, alan?: Alan): Promise<Blob> {
  const b = boyutla(resim.naturalWidth, resim.naturalHeight, alan)
  const tuval = document.createElement('canvas')
  tuval.width = b.cw
  tuval.height = b.ch
  tuval.getContext('2d')!.drawImage(resim, b.x, b.y, b.w, b.h, 0, 0, b.cw, b.ch)
  return new Promise((tamam, olmadi) =>
    tuval.toBlob((d) => (d ? tamam(d) : olmadi(new Error('Görsel hazırlanamadı.'))), 'image/jpeg', 0.88),
  )
}
