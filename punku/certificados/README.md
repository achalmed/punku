---
tipo: readme
estado: activo
---
# certificados/ — los certificados intermedios PÚBLICOS que algunos servidores del Estado no envían

El servidor de consultas del MEF (`ofi5.mef.gob.pe`) entrega su certificado sin el intermedio que lo firma: un navegador
lo completa solo, Python no. Para verificar la conexión SIN apagar la verificación, `punku/mef.py` suma a los
certificados raíz del sistema el intermedio público de su emisor, tal como lo publica la autoridad (la dirección «CA
Issuers» del propio certificado del MEF).

| archivo | qué es | de dónde | vence |
|---|---|---|---|
| `entrust-ov-tls-issuing-rsa-ca-2.pem` | Entrust OV TLS Issuing RSA CA 2 (firmado por Sectigo Public Server Authentication Root R46) | http://crt.sectigo.com/EntrustOVTLSIssuingRSACA2.crt (huella SHA-256 1F:92:7F:37:…:69:EB:94) | 2027-12-10 |

Si el MEF cambia de emisor, la consulta falla con un error de certificado: se baja el nuevo intermedio de la dirección
«CA Issuers» de su certificado (`openssl s_client -connect ofi5.mef.gob.pe:443 | openssl x509 -noout -ext authorityInfoAccess`).
