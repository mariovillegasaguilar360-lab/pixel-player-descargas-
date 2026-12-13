# Servidor de descargas de audio para PixelPlayer

Recibe un enlace, obtiene el audio con yt-dlp + ffmpeg y devuelve un mp3 con título,
artista y carátula. **Solo acepta los sitios de la lista de permitidos.**

Por defecto: `archive.org`, `jamendo.com`, `music.youtube.com`, `youtube.com`, `youtu.be` y `youtube-nocookie.com`. YouTube/YouTube Music se procesa mediante yt-dlp; úsalo solo con contenido que tengas derecho a guardar y respetando las condiciones del servicio. Además de
enlaces directos a archivos de audio (.mp3, .m4a, .flac, .ogg, .wav) de esos mismos sitios.

Úsalo únicamente con música que tengas derecho a guardar. Respetar las licencias y las
condiciones de cada sitio es responsabilidad tuya.

## Variables de entorno

| Variable | Para qué sirve |
|---|---|
| `API_KEY` | **Obligatoria.** Clave larga (mínimo 16 caracteres). La pones también en la app. |
| `ALLOWED_ORIGIN` | La dirección de tu sitio en Netlify, ej. `https://mi-reproductor.netlify.app` |
| `ALLOWED_HOSTS` | Sitios permitidos separados por coma. Cada uno incluye sus subdominios. Si la variable ya está definida en Render, debes actualizarla allí; sobrescribe los valores por defecto. |
| `MAX_MB` | Tamaño máximo por archivo (60 por defecto). |
| `RATE_PER_MIN` | Descargas por minuto por dispositivo (6 por defecto). |

## Publicarlo en Render (gratis o barato)

1. Sube esta carpeta a un repositorio de GitHub.
2. En render.com: **New → Web Service**, elige el repositorio y el tipo **Docker**.
3. En **Environment** agrega `API_KEY` y `ALLOWED_ORIGIN`.
4. Cuando termine, copia la dirección (ej. `https://pixelplayer-dl.onrender.com`).
5. Revisa que funcione abriendo `https://TU-SERVIDOR/health` (debe decir `{"ok":true}`).

El plan gratis se duerme tras unos minutos sin uso: la primera descarga puede tardar ~1 minuto.

## Conectarlo a la app

En el reproductor: Ajustes → **Servidor de descargas…** → pega la dirección y la clave.
Luego **+ → Añadir desde enlace** y pega el enlace de la canción.

## Prueba rápida desde una terminal

```
curl -X POST https://TU-SERVIDOR/fetch \
  -H "content-type: application/json" -H "x-api-key: TU_CLAVE" \
  -d '{"url":"https://archive.org/details/EL-ITEM"}' -o cancion.mp3
```

## Mantenimiento

yt-dlp cambia seguido. Si algo deja de funcionar, vuelve a desplegar (Render → Manual Deploy →
Clear build cache) para instalar la última versión.

## Seguridad incluida

- Clave obligatoria y comparación segura; CORS limitado a tu sitio.
- Lista de permitidos, sin IP literales ni direcciones privadas, redirecciones revisadas
  en los archivos directos.
- Límite de tamaño, de tiempo, de descargas simultáneas y por minuto.
- Corre sin permisos de administrador y borra los archivos temporales al terminar.
