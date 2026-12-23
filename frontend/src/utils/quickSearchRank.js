const wordsOf = text => text.split(/[^\p{L}\p{M}\p{N}]+/u).filter(Boolean)

/**
 * Put the items this customer bought before at the top of the quick search matches:
 * 1. an exact item code or barcode, so scanning and typed codes still win
 * 2. bought before, every typed word is a whole word of the name or code (in any order)
 * 3. bought before, matched on part of a word
 * 4. everything else
 * Order within each group is kept. Rows are { item, code, name, barcodes }, all lowercased.
 */
export function rankBoughtItemsFirst(rows, query) {
  const cleanQuery = query.trim().toLowerCase()
  const typedWords = wordsOf(cleanQuery)
  const groups = [[], [], [], []]
  for (const row of rows) {
    let group = 3
    if (row.code === cleanQuery || row.barcodes.includes(cleanQuery)) {
      group = 0
    } else if (row.item.has_history) {
      const words = new Set(wordsOf(`${row.name} ${row.code}`))
      group = typedWords.every(word => words.has(word)) ? 1 : 2
    }
    groups[group].push(row)
  }
  return groups.flat()
}
