import { expect, test } from 'vitest'
import { boyutla, kirpmaGecerli } from './gorsel'
import { adi, degistir } from './kiyafet'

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
