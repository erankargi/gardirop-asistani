import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import KombinCizimi from './ekranlar/KombinCizimi'
import { boyutla, kirpmaGecerli } from './gorsel'
import { adi, degistir, TURLER } from './kiyafet'

test('kırpma: boş, tamamı ve minicik alan sayılmaz', () => {
  expect(kirpmaGecerli(undefined)).toBe(false)
  expect(kirpmaGecerli({ x: 0, y: 0, width: 100, height: 100 })).toBe(false)
  expect(kirpmaGecerli({ x: 0, y: 0, width: 2, height: 50 })).toBe(false)
  expect(kirpmaGecerli({ x: 10, y: 20, width: 80, height: 75 })).toBe(true)
})

test('boyut: kırpılan bölge alınır, büyükse küçültülür, küçükse büyütülmez', () => {
  expect(boyutla(4000, 3000, { x: 50, y: 0, width: 50, height: 100 })).toEqual({
    x: 2000, y: 0, w: 2000, h: 3000, cw: 853, ch: 1280,
  })
  expect(boyutla(400, 300)).toMatchObject({ cw: 400, ch: 300 })
})

test('seçim: en fazla iki renk, üçüncü seçilince ilki düşer', () => {
  expect(degistir(['siyah'], 'siyah')).toEqual([])
  expect(degistir(['siyah', 'sarı'], 'mavi', 2)).toEqual(['sarı', 'mavi'])
  expect(adi({ tur: 'yelek', renkler: ['siyah', 'sarı'] })).toBe('siyah ve sarı yelek')
})

test('kombin çizimi: "diğer" dışında her tür, dolaptaki rengiyle çizilir', () => {
  const ciz = (tur: string, renkler = ['kırmızı', 'sarı']) => renderToStaticMarkup(createElement(KombinCizimi, { parcalar: [{ id: 1, tur, renkler }] }))
  for (const tur of TURLER.filter((t) => t !== 'diğer')) {
    expect(ciz(tur), tur).toMatch(/fill:#cf2f2f[^>]*--ikinci:#f1c933[^>]*>(<g>)?<path/)
    if (tur !== 'ayakkabı' && tur !== 'şapka') expect(ciz(tur), tur).toContain('ikinci-renk blok')
    expect(ciz(tur, ['kırmızı']), tur).toContain('class="tek-renk"')
  }
  expect(ciz('diğer')).not.toContain('#cf2f2f')
})
