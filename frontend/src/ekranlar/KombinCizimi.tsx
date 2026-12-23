import type { ReactNode } from 'react'
import { adi, RENKLER } from '../kiyafet'

interface Parca {
  id: number
  tur: string
  renkler: string[]
}

/** Sol yarıyı çizer, sağ yarıyı aynalar. */
const Cift = ({ children }: { children: ReactNode }) => (
  <>
    <g>{children}</g>
    <g transform="matrix(-1 0 0 1 320 0)">{children}</g>
  </>
)

const GOVDE = 'M132 104Q160 128 188 104L212 113Q224 119 223 134L217 304Q160 310 103 304L97 134Q96 119 108 113Z'
const UZUN_KOL = 'M108 113Q91 119 86 146L63 284L89 290L113 176Z'
const KISA_KOL = 'M108 113Q90 119 82 146L72 194L104 202L113 160Z'
const MONT_KOLU = 'M106 109Q84 116 78 146L52 290Q66 300 88 297L112 180Z'
const MONT_YARISI = 'M129 98L106 109Q92 116 92 134L84 318Q112 328 143 324L146 140Z'

const Cizgi = ({ d }: { d: string }) => <path d={d} fill="none" />
const Ikinci = ({ d }: { d: string }) => <path d={d} className="ikinci-renk" />
/** Yalnızca iki renkli parçada görünür: ikinci renk başka parçanın altında kalmayan geniş bir alanı kaplar. */
const Blok = ({ d }: { d: string }) => <path d={d} className="ikinci-renk blok" />
const Dugmeler = ({ x = 160, y }: { x?: number; y: number[] }) => (
  <>{y.map((n) => <circle key={n} cx={x} cy={n} r="2.4" className="dugme" />)}</>
)

const yaka = <Ikinci d="M132 104Q160 128 188 104L194 107Q160 141 126 107Z" />
const gomlekYakasi = <Cift><Ikinci d="M134 98L126 106L142 132L160 118Z" /></Cift>
const lastikler = (
  <>
    <Cift><Ikinci d="M66 268L63 284L89 290L92 273Z" /></Cift>
    <Ikinci d="M103 290Q160 296 217 290L217 304Q160 310 103 304Z" />
  </>
)
const uzunKollar = <Cift><path d={UZUN_KOL} /></Cift>
const kisaKollar = <Cift><path d={KISA_KOL} /></Cift>
const govde = <><path d={GOVDE} /><Blok d="M100 210H220L217 304Q160 310 103 304Z" /></>

// Her tür 320×620'lik aynı figürün üstüne çizilir.
const CIZIMLER: Record<string, ReactNode> = {
  tişört: <>{kisaKollar}{govde}{yaka}</>,
  polo: <>{kisaKollar}{govde}<Cizgi d="M160 118V168" /><Dugmeler y={[138, 154]} />{gomlekYakasi}</>,
  gömlek: <>{uzunKollar}{govde}<Cizgi d="M160 118V307" /><Dugmeler y={[146, 176, 206, 236, 266]} />{gomlekYakasi}</>,
  'uzun kollu': <>{uzunKollar}{govde}{yaka}</>,
  sweatshirt: <>{uzunKollar}{govde}{yaka}{lastikler}<Cizgi d="M126 288L134 236H186L194 288" /></>,
  pantolon: (
    <>
      <path d="M107 286H213L222 566Q200 572 178 566L160 356L142 566Q120 572 98 566Z" />
      <Cift><Blok d="M106 310H122L118 568Q107 569 98 566Z" /></Cift>
      <Cizgi d="M160 300V356" />
      <Cift><Cizgi d="M110 312Q124 318 128 300" /></Cift>
    </>
  ),
  eşofman: (
    <>
      <path d="M105 286H215L226 540L216 562H182L160 360L138 562H104L94 540Z" />
      <Cizgi d="M104 304H216" />
      <Cift><Blok d="M104 310H120L112 546H95Z" /></Cift>
      <Cift><Ikinci d="M95 546L104 562H138L139 546Z" /></Cift>
      <Cizgi d="M155 300L150 330M165 300L170 330" />
      <Cift><Cizgi d="M106 320Q118 332 116 352" /></Cift>
    </>
  ),
  şort: (
    <>
      <path d="M106 286H214L226 422H168L160 350L152 422H94Z" />
      <Cift><Blok d="M104 310H120L112 422H94Z" /></Cift>
      <Cizgi d="M160 301V350" />
    </>
  ),
  etek: (
    <>
      <path d="M110 286H210L234 436Q160 448 86 436Z" />
      <Blok d="M97 380H223L234 436Q160 448 86 436Z" />
      <Cift><Cizgi d="M136 302L124 439" /></Cift>
    </>
  ),
  elbise: (
    <>
      {kisaKollar}
      <path d="M132 104Q160 128 188 104L212 113Q224 119 222 134L208 232L240 452Q160 466 80 452L112 232L98 134Q96 119 108 113Z" />
      <Blok d="M97 340H223L240 452Q160 466 80 452Z" />
      <Ikinci d="M111 226H209L208 240H112Z" />
      {yaka}
      <Cift><Cizgi d="M136 242L122 456" /></Cift>
    </>
  ),
  mont: (
    <Cift>
      <path d={MONT_KOLU} />
      <path d={MONT_YARISI} />
      <Blok d="M88 228Q115 238 144.500 232L143 324Q112 328 84 318Z" />
      <Cizgi d="M91 158Q118 168 145 162M89 200Q116 210 145 204M87 242Q114 252 144 246M85 284Q112 294 143 288" />
      <Cizgi d="M75 164L112 174M68 204L106 214M60 246L98 254" />
      <Ikinci d="M129 98Q126 82 138 78L150 130L146 144Z" />
    </Cift>
  ),
  ceket: (
    <>
      <Cift>
        <path d={MONT_KOLU} />
        <path d={MONT_YARISI} />
        <Blok d="M88 228H144.500L143 324Q112 328 84 318Z" />
        <Ikinci d="M130 96L108 128L124 136L118 146L146 214L148 138Z" />
        <Cizgi d="M96 262H126" />
      </Cift>
      <Dugmeler x={138} y={[232, 262]} />
    </>
  ),
  yelek: (
    <Cift>
      <path d="M129 98L110 107Q101 128 99 170L90 312Q114 320 143 317L146 140Z" />
      <Blok d="M95.500 232Q118 240 144.500 236L143 317Q114 320 90 312Z" />
      <Cizgi d="M100 164Q122 172 145 168M97 204Q120 212 145 208M95 244Q118 252 144 248M93 282Q116 290 143 286" />
      <Ikinci d="M129 98Q126 82 138 78L150 130L146 144Z" />
    </Cift>
  ),
  ayakkabı: (
    <Cift>
      <path d="M106 552H140L143 584Q143 592 134 592H82Q72 592 74 581Q78 572 98 568Z" />
      <Ikinci d="M73 584H143V590Q143 596 136 596H80Q73 596 73 590Z" />
      <Cizgi d="M100 566L112 574M106 560L118 568" />
    </Cift>
  ),
  şapka: (
    <>
      <path d="M130 44Q130 12 160 12Q190 12 190 44Z" />
      <Ikinci d="M128 42Q160 34 192 42Q200 52 190 52Q160 44 130 52Q120 52 128 42Z" />
    </>
  ),
}

// Alttan üste. Ayakkabı paçanın, üst montun altında kalır.
const SIRA = [
  ['ayakkabı'], ['pantolon', 'eşofman', 'şort', 'etek'], ['tişört', 'polo', 'gömlek', 'uzun kollu', 'sweatshirt', 'elbise'],
  ['ceket', 'yelek', 'mont'], ['şapka'],
].flat()

// "mavi" pantolon çoğunlukla kottur; canlı mavi onu yanlış gösterir.
const renk = (tur: string, ad: string) => (tur === 'pantolon' && ad === 'mavi' ? '#5d81ad' : RENKLER[ad])
const KOYU = ['siyah', 'lacivert', 'kahverengi', 'mor']

/** Kombini tek figürün üstünde gösterir. Fotoğraf değil: yalnızca parçaların türü ve rengi kullanılır. */
export default function KombinCizimi({ parcalar }: { parcalar: Parca[] }) {
  const cizilen = parcalar
    .filter((p) => SIRA.includes(p.tur))
    .sort((a, b) => SIRA.indexOf(a.tur) - SIRA.indexOf(b.tur))
  return (
    <svg className="cizim" viewBox="44 4 232 600" role="img" aria-label={`Çizim: ${[...cizilen].reverse().map(adi).join(', ')}`}>
      <g className="manken">
        <ellipse cx="160" cy="54" rx="25" ry="31" />
        <path d="M149 78H171V104L208 116V300L204 580H182L160 340L138 580H116L112 300V116L149 104Z" />
        <Cift><path d="M110 114Q92 120 87 146L64 300Q62 316 72 318Q82 316 84 302L112 176Z" /></Cift>
      </g>
      {cizilen.map((p) => {
        const [ilk, ikinci = ilk] = p.renkler
        return (
          <g
            key={p.id}
            className={p.renkler.length > 1 ? undefined : 'tek-renk'}
            style={{
              fill: renk(p.tur, ilk),
              color: `color-mix(in srgb, ${renk(p.tur, ilk)}, ${KOYU.includes(ilk) ? 'white 38%' : 'black 32%'})`,
              ['--ikinci' as string]: renk(p.tur, ikinci),
            }}
          >
            {CIZIMLER[p.tur]}
          </g>
        )
      })}
    </svg>
  )
}
