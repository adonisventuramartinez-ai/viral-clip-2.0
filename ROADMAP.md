# Hoja de ruta

## Hecho
- Cortes de video largo y directos (YouTube, Twitch, Kick) con transcripción y detección de momentos.
- Formatos virales: misterio, historia, ciencia, dinero, 3D y Cine IA.
- Tarjetas HyperFrames por formato (gancho + cierre) con fallback si fallan.
- Complementos opcionales: PySceneDetect, rembg, kokoro-onnx, demucs, moondream.
- Publicación en Facebook con MONEY TOOLS, Instagram y YouTube; autopiloto.
- Centro de mando, salud del sistema, actividad, atajos y buscador global.

## Próximo
- [ ] Probar un short corto de cada formato con tarjetas activas y validar la estética a ojo.
- [ ] Confirmar que el aviso de `worker_status` desapareció tras reiniciar con el `db.py` nuevo.
- [ ] Selección múltiple en la biblioteca usando `/api/clips/bulk` (la API ya está lista).
- [ ] Vista de calendario con arrastrar y soltar para reprogramar clips.
- [ ] Comparador A/B de miniaturas con métricas reales de Facebook.
- [ ] Panel de costos de IA por cuenta (Groq/Agnes) sin exponer llaves.
- [ ] Exportar un paquete ZIP por clip (video + miniaturas + captions).
- [ ] Worker: comando de auto-diagnóstico que suba un informe a `notificaciones`.
- [ ] Activar demucs y moondream solo en una máquina con más de 8 GB de RAM.
- [ ] Pruebas end-to-end del flujo de publicación programada.

## Ideas
- Subtítulos con estilos por formato y emojis opcionales.
- Detección de música con derechos para avisar antes de publicar.
- Modo "serie": varios shorts con continuidad y numeración.
- Traducción automática de guiones y subtítulos a inglés.
- Enlace público de vista previa por clip con caducidad.
