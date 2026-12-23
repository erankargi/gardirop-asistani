import { useEffect, useRef, useState, type ChangeEvent, type ReactNode } from 'react'
import { ReactCrop, type PercentCrop } from 'react-image-crop'
import 'react-image-crop/dist/ReactCrop.css'
import { api, type Kaynak } from '../api'
import { hazirla, kirpmaGecerli } from '../gorsel'
import { Baslik } from './ortak'

const KAYNAKLAR: { kaynak: Kaynak; ad: string; not: string }[] = [
  { kaynak: 'ayna', ad: 'Ayna fotoğrafı', not: 'Üstündekiler bugün giyildi sayılır. Önce yüzünü dışarıda bırakıp kırparsın.' },
  { kaynak: 'galeri', ad: 'Galeriden görsel', not: 'Dolabındaki bir parçanın fotoğrafı.' },
  { kaynak: 'ekran', ad: 'Ekran görüntüsü', not: 'Mağaza sayfasındaki görsel. Yazıları kırpabilirsin.' },
]

export default function Ekle() {
  return <FotografSec baslik="Parça ekle" kaynaklar={KAYNAKLAR} />
}

interface SecimOzellikleri {
  baslik: string
  kaynaklar: { kaynak: Kaynak; ad: string; not: string }[]
  aday?: boolean
  hedef?: string
  children?: ReactNode
}

/** Kaynağı seçtirir, kırptırır ve yükler. `aday`: dolaba girmeyecek görsel; `hedef`: yüklenince açılan ekran. */
export function FotografSec({ baslik, kaynaklar, aday = false, hedef = 'onay', children }: SecimOzellikleri) {
  const [secim, setSecim] = useState<{ kaynak: Kaynak; url: string }>()
  useEffect(() => () => { if (secim) URL.revokeObjectURL(secim.url) }, [secim])

  function sec(kaynak: Kaynak, e: ChangeEvent<HTMLInputElement>) {
    const dosya = e.target.files?.[0]
    if (dosya) setSecim({ kaynak, url: URL.createObjectURL(dosya) })
  }

  if (secim) return <Kirp {...secim} aday={aday} hedef={hedef} vazgec={() => setSecim(undefined)} />
  return (
    <main>
      <Baslik>{baslik}</Baslik>
      <div className="kaynaklar">
        {kaynaklar.map((k) => (
          <label key={k.kaynak}>
            <b>{k.ad}</b>
            <span>{k.not}</span>
            <input type="file" accept="image/*" onChange={(e) => sec(k.kaynak, e)} />
          </label>
        ))}
        {children}
      </div>
    </main>
  )
}

function Kirp({ kaynak, url, aday, hedef, vazgec }: { kaynak: Kaynak; url: string; aday: boolean; hedef: string; vazgec: () => void }) {
  const resim = useRef<HTMLImageElement>(null)
  const [alan, setAlan] = useState<PercentCrop>()
  const [hazir, setHazir] = useState(false)
  const [bekliyor, setBekliyor] = useState(false)
  const [hata, setHata] = useState('')
  const zorunlu = kaynak === 'ayna'
  const gecerli = kirpmaGecerli(alan)

  async function devam(kirp: boolean) {
    setBekliyor(true)
    setHata('')
    try {
      const { id } = await api.yukle(await hazirla(resim.current!, kirp ? alan : undefined), kaynak, kirp, aday)
      window.location.hash = `/${hedef}/${id}`
    } catch (h) {
      setHata((h as Error).message)
      setBekliyor(false)
    }
  }

  return (
    <main>
      <header className="ust">
        <button className="geri" onClick={vazgec} aria-label="Başka fotoğraf seç">‹</button>
        <h1>Kırp</h1>
      </header>
      <p>
        {zorunlu
          ? 'Parmağını sürükleyip yalnızca kıyafetleri seç. Yüzün, odan ve başkaları dışarıda kalsın. Fotoğrafın aslı telefonundan çıkmaz, yalnızca seçtiğin alan gönderilir.'
          : `İstersen parmağını sürükleyip ${hedef === 'benzet' ? 'kombinin tamamını' : 'kıyafeti'} seç. Yazılar ve arka plan dışarıda kalır.`}
      </p>
      <small>Gönderilen görsele Google Gemini bakar; ücretsiz sürümünde Google bu görseli kullanabilir.</small>
      <div className="kirp">
        <ReactCrop crop={alan} onChange={(_, y) => setAlan(y)} disabled={bekliyor}>
          <img
            ref={resim} src={url} alt="Seçtiğin fotoğraf" onLoad={() => setHazir(true)}
            onError={() => setHata('Bu dosya açılamadı. Başka bir görsel seç.')}
          />
        </ReactCrop>
      </div>
      {hata && <p role="alert">{hata}</p>}
      <div className="alt">
        <button className="ana" disabled={!hazir || !gecerli || bekliyor} onClick={() => devam(true)}>
          {bekliyor ? 'Yükleniyor…' : 'Kırp ve devam et'}
        </button>
        {!zorunlu && !gecerli && (
          <button disabled={!hazir || bekliyor} onClick={() => devam(false)}>Kırpmadan devam et</button>
        )}
      </div>
    </main>
  )
}
