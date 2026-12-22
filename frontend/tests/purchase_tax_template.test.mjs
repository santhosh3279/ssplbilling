import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const source = await readFile(new URL('../src/utils/gstTaxTemplates.js', import.meta.url), 'utf8')
const { filterPurchaseTaxTemplates: filter, matchingPurchaseTaxTemplate: match } =
  await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)

const exempt = 'Exempted - SSPL'
const rcmIn = 'Input GST RCM In-state - SSPL'
const rcmOut = 'Input GST RCM Out-state - SSPL'
const inState = 'Input GST In-state - SSPL'
const outState = 'Input GST Out-state - SSPL'
const all = [rcmOut, rcmIn, outState, inState, exempt]
const company = '32ABPCS8916G1ZZ'
const local = '32AAAAA0000A1Z5'
const other = '33AAAAA0000A1Z5'

test('dropdown follows the supplier GSTIN', () => {
  assert.deepEqual(filter(all, company, ''), [exempt])
  assert.deepEqual(filter(all, '', ' '), [exempt])
  assert.deepEqual(filter(all, company, local), [rcmIn, inState, exempt])
  assert.deepEqual(filter(all, company, other), [rcmOut, outState, exempt])
  assert.deepEqual(filter(all, '', local), all)
  assert.deepEqual(filter(all, company, 'URP'), all)
})

test('selection moves to an allowed template', () => {
  assert.equal(match(exempt, all, company, local), inState)
  assert.equal(match(exempt, all, company, other), outState)
  assert.equal(match(inState, all, company, ''), exempt)
  assert.equal(match(rcmIn, all, company, other), rcmOut)
  assert.equal(match('', all, company, local), inState)
  assert.equal(match(exempt, all, company, local, exempt), inState)
  assert.equal(match(rcmIn, all, company, local), rcmIn)
  assert.equal(match(exempt, all, '', local), exempt)
})

test('series template is used when the synced list lacks an allowed one', () => {
  const nck = ['Input GST In-state - NCK']
  assert.equal(match(nck[0], nck, company, '', exempt), exempt)
  assert.equal(match(exempt, nck, company, ''), exempt)
  assert.equal(match(nck[0], nck, company, ''), nck[0])
})
