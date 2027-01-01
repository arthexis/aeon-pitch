# Aeon Pitch · cuantización y micrófono

## Prueba sintética reproducible

Caso de referencia sobre 525db26. A 120 BPM, la negra dura 500 ms. Con rejilla 1/8, todos los ataques desde 125 ms hasta antes de 375 ms se redondean a 250 ms. Dos ataques a 140 y 340 ms coinciden. Con 1/16 quedan en 125 y 375 ms. El modelo no determina este redondeo.

La prueba usa dos tonos puros aislados de 220 y 330 Hz, con duraciones de 160 y 210 ms y una pausa de 40 ms. Es un ejercicio de calibración. La versión de control elimina únicamente los 140 ms iniciales. La función short_tones genera ambas señales en memoria.

Desde la raíz del proyecto con la propuesta aplicada y el entorno instalado, para inspeccionar el resultado bruto en PowerShell

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_collision.py -v
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'tests'); from test_collision import short_tones; from aeon_pitch.audio import transcribe_capture; print([(s, transcribe_capture(short_tones(s), 22050)) for s in (0, .14)])"
```

Resultado observado localmente con Basic Pitch 0.4.0 y ONNX, la versión original del prototipo en Linux. Los tiempos de salida se comprobaron leyendo los eventos note_on del MIDI exportado por la CLI instalada.

| Silencio inicial | Eventos brutos por orden de inicio | MIDI a 1/8 | MIDI a 1/16 |
|---|---|---|---|
| 140 ms | 57 a 139,32 ms y 64 a 336,69 ms | 64 a 250 ms | 57 a 125 ms y 64 a 375 ms |
| 0 ms | 64 a 197,37 ms | 64 a 250 ms | 64 a 250 ms |

Con silencio, el ataque 64 tuvo mayor intensidad estimada. En 525db26 cambiar a 1/16 antes de editar muestra ambos ataques. Corregir, añadir o silenciar en 1/8 primero descarta el evento oculto sin diálogo de confirmación. En la propuesta, cancelar conserva la toma y aceptar habilita Deshacer. El control sin silencio perdió la primera detección antes de cuantizar. Cambiar la rejilla no puede recuperar algo que el motor no entregó. Un ensayo con tonos cortos no basta para recomendar recortar o añadir silencio a todas las tomas. Los tests fijan los eventos exactos para que cualquier variación del modelo quede separada de la prueba de redondeo.

## Micrófono físico en Windows · pendiente

Realizar únicamente con el usuario disponible, permiso explícito y el equipo libre. No guardar ni subir la voz. Para anotar los resultados bastan recuentos de notas, tiempos aproximados y observaciones sin nombres ni rutas locales.

- [ ] Con dependencias instaladas, abrir la aplicación sin conexión. Comprobar que el indicador de micrófono permanece apagado al iniciar y al usar Importar.
- [ ] Fijar 120 BPM, 4/4 y 1/16. Usar la misma entrada, ganancia, posición y habitación. Pulsar Ajustar. Elegir una frase tarareada original de tres o cuatro notas cómodas con una pequeña pausa interna.
- [ ] Toma A. Pulsar Grabar y empezar en cuanto aparezca el indicador. Pulsar Parar al terminar. Confirmar que el micrófono se libera antes del análisis.
- [ ] Toma B. Repetir la misma frase dejando aproximadamente 0,5 s de silencio inicial. Mantener el resto igual. Alternar A y B tres veces cada una. Antes de reemplazar cada toma, completar las comprobaciones siguientes.
- [ ] Anotar si aparece la primera nota, el número de ataques y las pausas. Comparar tiempos relativos al primer ataque reconocido, además del silencio inicial. Tener en cuenta que cambia la interpretación y la colocación respecto a la rejilla.
- [ ] Sin editar, alternar 1/16 → 1/8 → 1/16 pulsando Ajustar. Debe volver la misma lista en 1/16. Si hay un aviso en 1/8, registrar el número oculto. Si falta una nota en ambas rejillas, marcar el caso para investigación. La vista por sí sola no demuestra un fallo del motor.
- [ ] Con la propuesta aplicada y una coincidencia visible, cancelar una corrección. Verificar la lista intacta. Aceptar otra corrección, cambiar a 1/16 y pulsar Deshacer. Comprobar que reaparece la lista previa de 1/16. Verificar que una toma nueva correcta limpia el historial.
- [ ] Exportar MIDI y MusicXML a una carpeta local no sincronizada, si el usuario lo desea. Comparar alturas, inicio, silencios y ligaduras en lectores independientes. Ningún archivo debe contener audio.
- [ ] Verificar por separado permiso denegado, cierre durante captura y corte automático a 60 s. Confirmar en cada caso que el micrófono queda libre y no persiste un WAV temporal al finalizar normalmente.

| Toma | Repetición | Primera nota en 1/16 | Cantidad 1/16 → 1/8 → 1/16 | Ocultos | Micrófono liberado | Observaciones |
|---|---|---|---|---|---|---|
| A | 1 | | | | | |
| B | 1 | | | | | |
| A | 2 | | | | | |
| B | 2 | | | | | |
| A | 3 | | | | | |
| B | 3 | | | | | |
