import { RENKLER } from '../kiyafet'

export function Benekler({ renkler }: { renkler: string[] }) {
  return (
    <span className="benekler" aria-hidden="true">
      {renkler.map((r) => <i key={r} style={{ background: RENKLER[r] }} />)}
    </span>
  )
}

export function Baslik({ children }: { children: string }) {
  return (
    <header className="ust">
      <a className="geri" href="#/" aria-label="Dolabıma dön">‹</a>
      <h1>{children}</h1>
    </header>
  )
}
