# Imágenes con IA gratis en tu PC (GTX 1660 Ti)

Sin marca de agua, sin límites y sin internet. Sirve para los formatos **Animación 3D** y **Cine IA**:
el worker pide una imagen por escena y la anima (zoom y paneo) en vez de usar video IA.

## 1. Instalar en Windows (no en la VM: la VM no ve la GPU)
1. Instala **Stable Diffusion WebUI Forge** (o AUTOMATIC1111) desde su GitHub.
2. En `webui-user.bat` pon:
   `set COMMANDLINE_ARGS=--api --listen --no-half --medvram`
   (`--no-half` es obligatorio en la GTX 16xx: sin eso las imágenes salen negras o verdes.)
3. Descarga un modelo SD 1.5 de estilo 3D/Pixar (busca en civitai.com "pixar style" o "disney style" con
   licencia que permita uso comercial) y ponlo en `models/Stable-diffusion/`.
4. Abre el WebUI y comprueba que genera una imagen.

## 2. Conectar el worker
En `worker/.env` añade:
```
LOCAL_SD_URL=http://10.0.2.2:7860
```
(`10.0.2.2` es tu PC visto desde la VM de VirtualBox.) Después:
`vagrant ssh -c "cd /vagrant && docker-compose up -d --build --force-recreate"`

Opcionales: `LOCAL_SD_W=512`, `LOCAL_SD_H=896`, `LOCAL_SD_STEPS=22`, `LOCAL_SD_HIRES=1` (más nítido, más lento).

## 3. Usarlo
En Crear con IA elige **Animación 3D** o **Cine IA**. Si no hay llaves de Agnes, todo sale de tu PC.
Si hay las dos, usa Agnes para video y tu PC para las imágenes de respaldo. Para forzar solo imágenes: `AGNES_MEDIA=imagen`.

El WebUI tiene que estar abierto en Windows mientras el worker genera.
