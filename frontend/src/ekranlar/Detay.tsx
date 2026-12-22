import { useEffect, useState } from 'react'
import { api, fotografAdresi, type ParcaDetayi } from '../api'
import { adi } from '../kiyafet'
import { Baslik, Benekler } from './ortak'

const gunYaz = (g: string) =>
  new Date(`${g}T12:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })

export default function Detay({ id }: { id: number }) {
  const [parca, setParca] = useState<ParcaDetayi>()
  const [hata, setHata] = useState('')
  useEffect(() => { api.parca(id).then(setParca, (h: Error) => setHata(h.message)) }, [id])

  return (
    <main>
      <Baslik>Parça</Baslik>
      {hata && <p role="alert">{hata}</p>}
      {parca && (
        <>
          <div className="serit">
            {parca.fotograflar.map((f, i) => <img key={f} src={fotografAdresi(f)} alt={`${i + 1}. fotoğraf`} />)}
          </div>
          <h2><Benekler renkler={parca.renkler} /> {adi(parca)}</h2>
          <dl>
            <dt>Giyildi</dt>
            <dd>{parca.giyme_sayisi} kez{parca.son_giyme && `, en son ${gunYaz(parca.son_giyme)}`}</dd>
            <dt>Mevsim</dt>
            <dd>{parca.mevsimler.join(', ')}</dd>
            <dt>Tarz</dt>
            <dd>{parca.tarzlar.join(', ')}</dd>
          </dl>
        </>
      )}
    </main>
  )
}
