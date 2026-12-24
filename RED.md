# RED — instalar la CA en otros computadores

Descarga·Studio se sirve por HTTPS con un certificado firmado por una CA local (mkcert).
Para que el **diálogo nativo "Guardar como"** funcione en cualquier dispositivo de la red,
ese dispositivo debe confiar en la CA de mkcert (los navegadores modernos bloquean la
descarga/stream en contextos no seguros o con certificado desconocido).

La CA ya está instalada y confiable **en el computador del estudio**.
Este documento es para los **otros computadores/tablets/celulares** que visitarán
`https://<ip-del-estudio>:8765`.

---

## 1. Exportar/instalar la CA (una sola vez por dispositivo)

### La forma más fácil (desde el estudio)

En el computador donde corre descarga-studio, copia el archivo de la CA.

```bash
mkcert -CAROOT                    # muestra la carpeta de la CA (p.ej. ~/.local/share/mkcert)
cp "$(mkcert -CAROOT)/rootCA.pem" /tmp/descarga-studio-CA.pem
# comparte /tmp/descarga-studio-CA.pem con el otro dispositivo (scp, pendrive, USB…)
```

### En cada dispositivo

**GNU/Linux (Debian/Ubuntu):**
```bash
sudo cp descarga-studio-CA.pem /usr/local/share/ca-certificates/descarga-studio-CA.crt
sudo update-ca-certificates
# reinicia el navegador
```

**Arch/CachyOS:**
```bash
sudo trust anchor descarga-studio-CA.pem
```

**macOS:**
1. Doble clic en `descarga-studio-CA.pem` → "Abrir" → agregar al llavero del sistema.
2. En "Acceso a Llaveros", marca la CA como **Siempre confiar** (SSL/HTTPS).
3. Reinicia el navegador.

**Windows:**
1. Doble clic en el `.pem` → **Instalar certificado**.
2. Ámbito: **Equipo local** → **Colocar todos los certificados en** → **Entidades de certificación raíz de confianza**.
3. Reinicia el navegador.

**Android:**
1. Ajustes → Seguridad → Cifrado y credenciales → Instalar certificado → Certificado de CA.
2. Selecciona el archivo. Android lo marca como CA de usuario.
3. Chrome respetará las CA de usuario para páginas con este certificado.

**iOS:**
1. Descarga el `.pem` y ábrelo → "Permitir perfil".
2. Ajustes → General → Información → Ajustes de confianza de certificados → activa la confianza.
3. Safari exigirá este paso una vez; luego verás el diálogo de guardado normal.

---

## 2. Notas

- La IP del estudio puede cambiar al reconectar Wifi. `start.sh` detecta el cambio y
  regenera automáticamente el certificado con la IP nueva. Si cambias de red, podrías
  necesitar regenerar la CA instalada no — la CA **no cambia**, solo el certificado.
- En este computador esta CA ya quedó instalada por el usuario (`sudo mkcert -install`):
  `mkcert_development_CA_299414664938575729927476292841258736603.crt`.
- La CA local solo firma certificados para los nombres que indicamos (localhost y la IP
  LAN actual). No la des para "confiar en todo Internet": es una CA para esta red.
- Si un dispositivo no puede confiar en la CA (p.ej. un celular limitado), aún puedes usar
  la URL desde el computador del estudio (`https://localhost:8765`) que ya es de confianza.