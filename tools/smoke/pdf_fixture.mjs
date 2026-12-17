/** Three synthetic pages generated in memory for browser tests. */
export function makePdf() {
  const objects = [ '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', null ];
  const pageIds = [];
  for (let index = 1; index <= 3; index++) {
    const stream = 'BT /F1 28 Tf 60 650 Td (P08 PDF PAGE ' + index + ') Tj ET';
    const len = Buffer.byteLength(stream, 'ascii');
    objects.push('<< /Length ' + len + ' >>\nstream\n' + stream + '\nendstream');
    const contentId = objects.length;
    objects.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 1 0 R >> >> /Contents ' + contentId + ' 0 R >>');
    pageIds.push(objects.length);
  }
  objects[1] = '<< /Type /Pages /Kids [' + pageIds.map(i=>i+' 0 R').join(' ') + '] /Count 3 >>';
  objects.push('<< /Type /Catalog /Pages 2 0 R >>');
  let body = '%PDF-1.4\n';
  const offsets = [0];
  for (let i = 0; i < objects.length; i++) {
    offsets.push(Buffer.byteLength(body, 'ascii'));
    body += (i+1) + ' 0 obj\n' + objects[i] + '\nendobj\n';
  }
  const xref = Buffer.byteLength(body, 'ascii');
  body += 'xref\n0 ' + (objects.length+1) + '\n0000000000 65535 f \n';
  for (let i=1; i<offsets.length; i++) body += String(offsets[i]).padStart(10,'0') + ' 00000 n \n';
  body += 'trailer\n<< /Size ' + (objects.length+1) + ' /Root ' + objects.length + ' 0 R >>\nstartxref\n' + xref + '\n%%EOF\n';
  return Buffer.from(body, 'ascii');
}
