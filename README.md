# Radar MX: conciertos y festivales

La página conserva el diseño de Radar. El catálogo automático lee la agenda pública
de MusicVibe; Ticketmaster Discovery aporta cobertura adicional si se configura
`TICKETMASTER_API_KEY` como secreto de Actions. Los destacados en
`data/destacados.json` son una selección editorial con fechas y enlaces oficiales;
no se presentan como resultados de una sincronización automática. No se importan
UNAM, Cenart, convocatorias, plazas de estacionamiento ni promociones sin verificar.

## Probar y publicar

1. Aplica el cambio al repositorio existente, en la rama `main`. No crees otro repo.
2. En Settings → Pages, en **Source**, selecciona **GitHub Actions**. Activar ese
   modo permite publicar los datos directamente, sin crear commits automáticos.
3. En Actions → Actualizar eventos CDMX, pulsa **Enable workflow** y luego
   **Run workflow** una sola vez (rama `main`). Cuando termine, abre la página y
   confirma que aparecen los conciertos y festivales. Después corre diario.
4. Si aparece un error de configuración en esa primera ejecución, desactiva
   el workflow antes de dejarlo programado. No cambies los avisos de otros repos.

Prueba local sin cambiar el catálogo:
`python3 scripts/sync_events.py --out /tmp/radar-preview.json`.
Si todas las fuentes automáticas fallan, conserva la última publicación y no
inicia un despliegue. No hacen falta credenciales nuevas para MusicVibe.
