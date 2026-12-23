import assert from 'node:assert/strict'
import { rankBoughtItemsFirst } from '../src/utils/quickSearchRank.js'

const row = (code, name, has_history = false, barcodes = ['']) => ({ item: { has_history }, code, name, barcodes })
const ranked = (rows, query) => rankBoughtItemsFirst(rows, query).map(r => r.code)

const rows = [
  row('a1', 'steel bucket 10l'),
  row('a2', 'buckets steel set', true),
  row('a3', 'bucket plastic (steel) 5l', true),
  row('a4', 'steel bucket 20l', true),
  row('a5', 'steel bucket lid'),
]
// Whole words in any order, then parts of words, then items never bought; order kept in each
assert.deepEqual(ranked(rows, 'steel bucket'), ['a3', 'a4', 'a2', 'a1', 'a5'])
assert.deepEqual(ranked(rows, ' Bucket  STEEL '), ['a3', 'a4', 'a2', 'a1', 'a5'])
// An exact code or barcode beats history
assert.deepEqual(ranked([row('b10', 'mug b1', true), row('b1', 'cup')], 'b1'), ['b1', 'b10'])
assert.deepEqual(ranked([row('c1', 'mug', true, ['8901']), row('c2', 'cup', false, ['89', '890'])], '890'), ['c2', 'c1'])
// No history: nothing moves
assert.deepEqual(ranked([rows[4], rows[0]], 'steel'), ['a5', 'a1'])
console.log('Quick search ranking passed')
