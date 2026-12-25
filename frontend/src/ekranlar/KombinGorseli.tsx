import { useEffect, useState } from 'react'
import { api, fotografAdresi, kesimAdresi, type Kombin } from '../api'
import { adi } from '../kiyafet'
import KombinCizimi from './KombinCizimi'

// Yandaki liste figürle aynı sırada iner: en üstte şapka, en altta ayakkabı.
const TURLER_USTTEN = [
  'şapka', 'mont', 'ceket', 'yelek', 'elbise', 'sweatshirt', 'gömlek', 'uzun kollu', 'polo', 'tişört',
  'pantolon', 'eşofman', 'şort', 'etek', 'ayakkabı',
]
const UZUN = ['pantolon', 'eşofman', 'elbise']

/** Figür ve parça listesi; `id` yoksa kombin kaydedilmemiştir. Önce çizim ve fotoğraflar durur; kesilmiş hâlleri hazır olunca yerlerine geçer. */
export default function KombinGorseli({ kombin }: { kombin: Pick<Kombin, 'parcalar'> & { id?: number } }) {
  const [adres, setAdres] = useState('')
  const [durum, setDurum] = useState<'hazirlaniyor' | 'olmadi' | 'bitti'>('hazirlaniyor')
  const [not, setNot] = useState('')
  const [kesilen, setKesilen] = useState<number[]>([])
  const [deneme, setDeneme] = useState(0)

  useEffect(() => {
    let kapandi = false
    let yeni = ''
    api.gorsel(kombin.id, kombin.parcalar, deneme > 0).then(
      ({ resim, kesilemeyen }) => {
        if (kapandi) return
        setAdres(resim ? (yeni = URL.createObjectURL(resim)) : '')
        const adlar = kombin.parcalar.filter((p) => kesilemeyen?.includes(p.id)).map(adi).join(', ')
        setKesilen(kesilemeyen ? kombin.parcalar.map((p) => p.id).filter((id) => !kesilemeyen.includes(id)) : [])
        setNot(adlar && `Fotoğraftan kesilemedi: ${adlar}. ${resim ? 'Yerine düz rengi' : 'Çizim'} gösteriliyor.`)
        setDurum(adlar ? 'olmadi' : 'bitti')
      },
      () => {
        if (kapandi) return
        setNot('Fotoğraflı hâli hazırlanamadı.')
        setDurum('olmadi')
      },
    )
    return () => {
      kapandi = true
      if (yeni) URL.revokeObjectURL(yeni)
    }
  }, [kombin.id, kombin.parcalar, deneme])

  return (
    <>
      <div className="figur">
        {adres ? (
          <img src={adres} alt={`Üstünde: ${kombin.parcalar.map(adi).join(', ')}`} />
        ) : (
          <KombinCizimi parcalar={kombin.parcalar} />
        )}
        {durum === 'hazirlaniyor' && <p role="status">Fotoğrafların figüre giydiriliyor…</p>}
        {durum === 'olmadi' && (
          <p>
            {not}{' '}
            <button className="sade" onClick={() => { setDurum('hazirlaniyor'); setDeneme((d) => d + 1) }}>Tekrar dene</button>
          </p>
        )}
      </div>
      <ul>
        {[...kombin.parcalar].sort((a, b) => TURLER_USTTEN.indexOf(a.tur) - TURLER_USTTEN.indexOf(b.tur)).map((p) => (
          <li key={p.id} className={UZUN.includes(p.tur) ? 'uzun' : p.tur === 'ayakkabı' ? 'kisa' : undefined}>
            <a href={`#/parca/${p.id}`} aria-label={adi(p)}>
              <span><b>{p.tur}</b> {p.renkler.join(', ')}</span>
              {kesilen.includes(p.id) ? (
                <img className="kesik" src={kesimAdresi(p.id)} alt="" />
              ) : (
                <img src={fotografAdresi(p.fotograf_id)} alt="" />
              )}
            </a>
          </li>
        ))}
      </ul>
    </>
  )
}
