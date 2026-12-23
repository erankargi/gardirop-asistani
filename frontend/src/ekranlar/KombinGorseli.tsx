import { useEffect, useState } from 'react'
import { api, fotografAdresi, kesimAdresi, type Kombin } from '../api'
import { adi } from '../kiyafet'
import KombinCizimi from './KombinCizimi'
import { Benekler } from './ortak'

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
        {kombin.parcalar.map((p) => (
          <li key={p.id}>
            <a href={`#/parca/${p.id}`}>
              {kesilen.includes(p.id) ? (
                <img className="kesik" src={kesimAdresi(p.id)} alt="" />
              ) : (
                <img src={fotografAdresi(p.fotograf_id)} alt="" />
              )}
              <span><Benekler renkler={p.renkler} /> {adi(p)}</span>
            </a>
          </li>
        ))}
      </ul>
    </>
  )
}
