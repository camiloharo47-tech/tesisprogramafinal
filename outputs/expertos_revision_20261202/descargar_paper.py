from pathlib import Path
import ssl, urllib.request
root=Path(__file__).resolve().parents[1]/'expertos_20261202'/'Fuentes_consulta'
ctx=ssl.create_default_context()
for store in ('ROOT','CA'):
    for cert,enc,trust in ssl.enum_certificates(store):
        if enc=='x509_asn':
            try: ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(cert))
            except ssl.SSLError: pass
req=urllib.request.Request('https://arxiv.org/pdf/2507.02564',headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(req,context=ctx,timeout=60) as r: data=r.read()
assert data.startswith(b'%PDF'),data[:80]
(root/'LLMREI_articulo_original.pdf').write_bytes(data)
print('PDF descargado:',len(data),'bytes')
