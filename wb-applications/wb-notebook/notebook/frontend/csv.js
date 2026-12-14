// Local CSV selection. Preserve field values (including embedded line breaks);
// the author previews the re-encoded excerpt before including it.
export function parseCSV(text, maxBytes = 65536) {
  if (new TextEncoder().encode(text).length > maxBytes) throw Error('The CSV selection exceeds the ' + maxBytes.toLocaleString() + '-byte preview limit.');
  const rows = [];
  let row = [], field = '', quoted = false, closed = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') field += c;
      else if (text[i+1] === '"') { field += '"'; i++; }
      else { quoted = false; closed = true; }
    } else if (c === ',') { row.push(field); field=''; closed=false; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i+1] === '\n') i++;
      row.push(field); rows.push(row); row=[]; field=''; closed=false;
    } else if (c === '"' && !field && !closed) quoted=true;
    else if (c === '"' || closed) throw Error('Invalid quoted CSV field. Correct the text or select a plain-text excerpt.');
    else field += c;
  }
  if (quoted) throw Error('A CSV quote is still open.');
  if (field || row.length || closed) { row.push(field); rows.push(row); }
  if (rows.length < 2 || rows.some(r=>r.length!==rows[0].length))
    throw Error('Select a rectangular CSV with a header and at least one data row.');
  return rows;
}

export function csvExcerpt(rows, columns, first, last) {
  if (!columns.length || !Number.isInteger(first) || !Number.isInteger(last) ||
      first<1 || last<first || last>=rows.length) throw Error('Choose columns and a valid inclusive data-row range.');
  const encodeField = s => /[",\r\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s;
  return [rows[0],...rows.slice(first,last+1)].map(row=>columns.map(i=>encodeField(row[i])).join(',')).join('\n');
}
