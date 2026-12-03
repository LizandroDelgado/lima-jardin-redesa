# Lima Jardín Residencial · Traspaso del proyecto

Estado al 9 de noviembre de 2026, 22:00. Este documento resume todo lo hecho para continuar el proyecto en otra cuenta de Claude.

> **IMPORTANTE (3 dic 2026): el proyecto ya NO está en la laptop MSI.** La MSI se devolvió y su carpeta `LimaJardin_REDESA` quedó vacía. El respaldo completo (381 archivos, ~603 MB, verificado) está en el repositorio privado de GitHub **LizandroDelgado/lima-jardin-redesa** (rama `main`), con la misma estructura de carpetas que tenía la laptop. Para trabajar de nuevo: clonar o descargar el ZIP desde GitHub en otra computadora y conectar esa carpeta. El sitio sigue en línea en Cloudflare (https://lima-jardin-redesa.redesa.workers.dev); la carpeta para actualizarlo está en `ENTREGA_CLIENTE (con marca de agua)/LimaJardin_REDESA_Netlify_v2/` dentro del repositorio.

---

## 1. Cómo arrancar en la cuenta nueva

1. Crea un Proyecto en Claude llamado "Lima Jardín REDESA" y súbele como conocimiento:
   - `00_LEEME_PRIMERO.md` (este archivo)
   - `documentos/prompts_gemini_hiperrealismo.md`
2. Abre la app de escritorio de Claude en la laptop MSI, inicia sesión con la cuenta nueva, activa "Uso de la computadora" y conecta la carpeta `C:\Users\heduv\Documents\LimaJardin_REDESA`.
3. Copia esta carpeta de traspaso completa dentro de `LimaJardin_REDESA` (por ejemplo, en `LimaJardin_REDESA\traspaso`), así Claude tiene a la mano las herramientas y las imágenes finales.
4. En el primer chat del proyecto, pega el **mensaje de arranque** de la sección 10.

---

## 2. El proyecto

- **Desarrollo:** Lima Jardín Residencial, La Lima de Abajo, Compostela, Nayarit. Cliente: **REDESA** (desarrollador). Se venden **lotes** (no casas): las imágenes muestran solo áreas comunes y lotes vacíos.
- **Objetivo:** renders hiperrealistas, visor 3D web y presentación para que REDESA venda los lotes.
- **Contacto que va en presentaciones:** Cristian Lizandro Delgado Salcedo · 33 2279 7345.
- **Cobro:** el cliente podría pagar unos $30,000 MXN. Sugerencia: 50 % de anticipo y 50 % contra entrega de imágenes sin marca de agua.
- **Confidencialidad (muy importante):**
  - Nada entregado al cliente debe mencionar ni delatar que se hizo con Claude/Anthropic (sin metadatos, comentarios ni textos).
  - Todo lo que ve el cliente lleva marca de agua **"REDESA · PROPUESTA"** hasta que pague.
  - Los originales limpios se quedan en la laptop y no se mandan.
  - Todas las imágenes llevan la leyenda **"Imágenes ilustrativas. Diseño sujeto a cambios."** (también en la entrega final).

---

## 3. Dónde está cada cosa

### En la laptop MSI (RTX 4050 6 GB, Windows, Blender 5.2): `C:\Users\heduv\Documents\LimaJardin_REDESA\`
| Archivo / carpeta | Qué es |
|---|---|
| `comunes.py` | Generador de la escena en Blender (≈1,800 líneas). Construye terreno, calles, lotes, barda, acceso, amenidades, vegetación, luces y cámaras, y renderiza. |
| `layout.py` | Distribución de amenidades (coordenadas). Es lo que se edita para mover cosas. |
| `site.json`, `farm.jpg` | Geometría del predio (lotes, calles, zonas) y textura del campo de cultivo. |
| `RENDER.bat` | Lanzador: `RENDER.bat <vistas unidas con +> <ancho> <alto> <muestras> final nopause`. Escribe `render_log.txt`. |
| `RENDER_FINAL.bat`, `RENDER_AJUSTES*.bat`, `RENDER_AEREA2.bat`, `PRUEBA_RAPIDA.bat` | Atajos para renderizar todo, ajustes o pruebas. |
| `assets\` | Texturas y cielos de Poly Haven descargados (caché). |
| `renders\` | **Renders limpios** de las 11 vistas + `aerea2.png` (para Gemini). `renders\pruebas\` tiene pruebas viejas. |
| `ENTREGA_CLIENTE (con marca de agua)\` | Lo que se le puede mandar al cliente: 11 vistas con marca, plano de distribución con marca y `LimaJardin_REDESA_para_Netlify.zip` (sitio 3D). **Todavía con los renders de Blender**, falta cambiarlos por los de Gemini. |

### En esta carpeta de traspaso
| Carpeta | Qué es |
|---|---|
| `imagenes_gemini_finales\` | Las 9 imágenes ya mejoradas con Gemini, **limpias** (solo para ti). |
| `imagenes_gemini_con_marca\` | Las mismas con marca de agua y leyenda, listas para el cliente. |
| `herramientas\wm.py` | Script que pone la marca de agua y la leyenda. `python wm.py origen.jpg destino.jpg` (marca + leyenda) o `python wm.py --limpia origen.jpg destino.jpg` (solo leyenda, para la entrega final). Respeta el perfil de color. |
| `herramientas\plano_propuesta.py` | Genera el plano de distribución de amenidades a partir de `layout.py` (necesita matplotlib). |
| `herramientas\visor\template.html` + `site.json` | Código fuente del visor 3D (three.js). Se arma reemplazando `__DATA__` por el contenido de `site.json`. |
| `herramientas\presentaciones\` | Las diapositivas (HTML) de las 2 presentaciones. Las imágenes están referenciadas en la cuenta vieja (`/_blob/...`); en la cuenta nueva hay que volver a armarlas con las imágenes de Gemini. |
| `documentos\` | Prompts de Gemini actualizados. |

### En la cuenta vieja (no se transfieren, solo referencia)
- Visor 3D publicado, presentación P1 (propuesta al cliente, 12 diapositivas) y P2 (herramientas de venta, 14 diapositivas). **Antes de perder acceso, descarga P1 y P2 en PDF/PowerPoint** desde el botón de descarga del artifact, por si sirven de base.

---

## 4. Diseño aprobado (versión 3)

**Predio:** avenida principal oriente-poniente con camellón de palma real; calles cerradas al norte; acceso por el lado este desde un camino de terracería; barda perimetral de estuco crema con columnas y base de piedra.

**Parque lineal sur (franja de 138 × 10 m, de poniente a oriente):**
- Juegos infantiles ampliados 22 × 6 m (dos torres, puente colgante, resbaladilla recta y en espiral, muro escalador, columpios, montables de resorte, piso de hule verde/azul). **Sin chapoteadero.**
- Gazebo lounge octagonal, techo gris oscuro (shingle), sala de teca.
- Asadores entre el gazebo y la casa club.
- Plaza con primavera.
- Casa club: pabellón de vidrio con sala y cocina con isla, **techo de teja de barro a cuatro aguas**, baños H/M cerrados atrás.
- Alberca principal 18 × 4 m con deck de madera, jacuzzi, camastros de teca y **sombrillas gris oscuro** con poste de madera.
- Plaza fuente: vaso redondo de piedra, taza central con chorro, chorros en arco, bancas, flores.
- Terraza comedor con pérgola y series de luces, asadores, lounge con fogatero.
- ~~En el parque, la barda va forrada de piedra con tira LED y faroles.~~ **Cambio 11 nov 2026:** la barda perimetral es UNIFORME en todo el desarrollo, igual a la de `club.jpg`: estuco crema liso con columnas y base de piedra (más barata). Nada de barda forrada de piedra completa.

**Área verde 1 (≈1,170 m², al este):** temazcal de adobe con biombo de madera, jardín seco (agaves, cactus, lavanda, rocas, piedra de río), palapa de palma, asadores, baños, alberca de 21 m con jacuzzi y 15 palmas.

**Área verde 2 (≈570 m², terraza mirador):** pérgola lounge con series de luces, alberca de 14 m, camastros, sombrillas oscuras, fogatero, baños H/M compactos detrás de la alberca, parota.

**Acceso:** anuncio de estuco con marco luminoso y letras "LIMA JARDÍN", jardinera de cantera (sin caída de agua), caseta con techo oscuro y lamas de madera, bolardos, palmas iluminadas desde abajo. Sin LED en la orilla del camino.

**Decisiones tomadas por el usuario:** sin cascadas; se queda la fuente; se quedan las palapas de palma; sombrillas oscuras en las 3 albercas; teja a cuatro aguas en la casa club; camino de acceso se deja como lo ponga Gemini (pavimentado) porque aún no se sabe si se invertirá en él; se agrega la leyenda de imágenes ilustrativas; **(11 nov) barda perimetral uniforme estilo `club.jpg` en todo el perímetro**; el acceso lleva asfalto gris de dos carriles con línea discontinua, igual que la aérea.

**Pendiente de validar con el desarrollador:** medidas finales de albercas y baños, normativa de áreas de donación, qué hay realmente junto a la barda (Gemini pone huerta de mango), si se pavimentará el camino de acceso.

---

## 5. Vistas y estado del acabado con Gemini

| Vista | Archivo render | Estado Gemini |
|---|---|---|
| Vista aérea | `aerea2.png` | ✅ `aerea.jpg` |
| Parque lineal (dron) | `parque.png` | ✅ `parque.jpg` |
| Terraza y asadores | `terraza.png` | ✅ `terraza.jpg` (referencia de calidad) |
| Temazcal | `temazcal.png` | ✅ `temazcal.jpg` (referencia de calidad) |
| Terraza mirador | `mirador.png` | ✅ `mirador.jpg` (atardecer) y `mirador_noche.jpg` |
| Zona infantil + gazebo | `juegos.png` | ✅ `juegos.jpg` |
| Área verde 1 | `club.png` | ✅ `club.jpg` |
| Plaza fuente | `calle.png` | ✅ `fuente.jpg` (11 nov, barda crema; reemplaza a `calle.jpg`) |
| Acceso principal | `acceso.png` | ✅ `acceso.jpg` y `acceso_noche.jpg` (retocar letrero y manchas amarillas; la barda de piedra del acceso SE QUEDA) |
| Avenida principal | `avenida.png` | ✅ `avenida.jpg` (borrar luces sobre lotes; cambiar barda izquierda a crema) |
| Alberca principal | `alberca.png` | 🔄 en proceso (deck color miel + barda crema) |

`aerea.png` (la aérea vieja) ya no se usa; la buena es `aerea2`.

---

## 6. Pendientes, en orden

1. Terminar con Gemini: acceso (hacer de atardecer y luego pasar a noche), avenida y alberca principal. Opcional: versiones de noche de alberca y área verde 1.
2. Poner marca de agua + leyenda a las nuevas con `wm.py`.
3. Reemplazar en el sitio 3D (galería `renders/*.jpg`, 1920 × 1080) las 11 imágenes por las de Gemini (y agregar la de noche del mirador), poner la leyenda "Imágenes ilustrativas. Diseño sujeto a cambios." al pie del sitio, regenerar el ZIP para Netlify y guardarlo en `ENTREGA_CLIENTE`.
4. Rehacer la presentación de propuesta para el cliente con las imágenes de Gemini (portada con la aérea o el mirador de noche).
5. Hacer el **video de 30 segundos** con las imágenes de Gemini (movimientos suaves, transiciones, "Lima Jardín Residencial" al inicio y contacto al final, con marca de agua).
6. Publicar el sitio en Netlify (app.netlify.com/drop, arrastrar el ZIP) y mandar al cliente: link, plano y 3–4 imágenes fuertes, pidiendo solo que apruebe la distribución.
7. Tras el pago: aplicar cambios del cliente, entregar imágenes limpias (solo leyenda), y cotizar aparte el video animado en Blender (4–6 h de render) y el recorrido 360°.
8. Opcional: render nuevo más cercano de la zona del gazebo y asadores, que hoy no sale en ninguna foto.

---

## 7. Cómo se trabaja con la laptop

- Claude escribe/edita `comunes.py` y `layout.py`, los copia a la carpeta y lanza un `.bat` con doble clic desde el Explorador (el Explorador solo permite clics, no escribir).
- Cada vista tarda ≈2 minutos (2560 × 1440, 256 muestras, GPU OptiX). Las 11 vistas tardan ≈25 minutos.
- El progreso se lee en `render_log.txt` (líneas `[REDESA`, `LISTO`, `TERMINADO`, o `Traceback` si hay error).
- La laptop debe estar encendida, conectada, sin suspensión ni bloqueo de pantalla, y con la app de Claude abierta.
- Nombres de vistas en `comunes.py`: `acceso, avenida, alberca, juegos, terraza, club, temazcal, calle, mirador, aerea, aerea2, parque`. Ejemplo: `RENDER.bat juegos+club 2560 1440 256 final nopause`.
- Poly Haven se descarga solo desde la laptop (texturas de pasto, piedra, estuco, madera, teja y cielos HDRI).

---

## 8. Detalles técnicos útiles de `comunes.py`

- Coordenadas locales `u` (a lo largo de la avenida, poniente→oriente) y `v` (hacia el norte; barda sur en v = 0).
- Parque sur: u 20–158, v 0–10. Área verde 1: u ≈ 230–320, v ≈ −15–0. Área verde 2: u ≈ 218–258, v ≈ 60–77.
- Las cámaras están en el diccionario `VIEWS` (posición, objetivo, lente, preset `dia`/`dorado`/`azul`).
- Materiales en `MAT`; constructores por amenidad (`casa_club`, `gazebo`, `juegos_grande`, `fuente2`, `temazcal2`, `xerofilo`, `pergola_lounge`, `asadores`, `edificio`, `pool`, `camastros`…) y un ciclo que lee `layout.py`.
- Tono AgX, exposición automática, desenfoque de ruido OIDN.

---

## 9. Lo que aprendimos de Gemini (resumen)

- Funciona mejor "volver a fotografiar" con 2 imágenes de referencia (terraza y temazcal) que pedir "no cambies nada".
- Las escenas de noche se logran pasando primero a atardecer y luego pidiendo "la misma foto de noche".
- Pedir pocos cambios por mensaje; si empeora, regresar a la versión anterior.
- La vista aérea solo salió bien con un render nuevo más alto donde se ven claras las amenidades (`aerea2`).
- Las imágenes que llegan por chat vienen algo comprimidas; para la entrega usar los archivos descargados directo de Gemini.
- Prompts completos: `documentos/prompts_gemini_hiperrealismo.md`.

---

## 10. Mensaje de arranque para la cuenta nueva

> Estoy continuando un proyecto que empecé en otra cuenta. Lee el documento "00_LEEME_PRIMERO" del proyecto: ahí está todo el contexto, el diseño aprobado, dónde está cada archivo y los pendientes. La carpeta de trabajo es `C:\Users\heduv\Documents\LimaJardin_REDESA` en mi laptop y dentro está la carpeta `traspaso` con las imágenes finales de Gemini y las herramientas. Seguimos con los pendientes de la sección 6: ahora mismo voy a terminar las 3 imágenes que faltan con Gemini y te las voy a ir mandando para que me des tu opinión y los prompts de corrección.

---

## 11. Actualizaciones (11 nov 2026, cuenta nueva)

- Nueva carpeta de trabajo en otra computadora: `C:\Users\alwes\OneDrive\Documents\Personal\Proyectos Claude\Lima Residencial` (solo tiene la carpeta de traspaso; faltan renders y scripts de Blender de la MSI).
- **Barda perimetral uniforme** estilo `club.jpg` (estuco crema + columnas y base de piedra). Excepción: el ACCESO conserva su barda de piedra (portal de entrada con diseño distinto y de mejor calidad, coincide con la aérea). Barda ya corregida en `avenida.jpg` y `fuente.jpg` (antes `calle.jpg`); `juegos_barda.jpg` y `terraza_barda.jpg` hechas por montaje: la barda crema de una edición de Gemini pegada sobre la original aprobada (así no se pierde calidad). Aprendizaje: editar varias veces una imagen ya terminada en Gemini la degrada (se ve "pintada"); mejor una sola edición y montar solo la parte cambiada sobre la original. `alberca.jpg` y `alberca_noche.jpg` ya quedaron con la barda crema.
- Como `terraza.jpg` tiene barda de piedra completa, ya no usarla como referencia de barda: en los prompts usar `club.jpg` como referencia de la barda.
- Retoques manuales pendientes: letras LIMA JARDÍN y manchas amarillas en `acceso`/`acceso_noche` (con `acceso.png`), luces sobre el pasto de los lotes en `avenida`.

### Estado al 11 nov 2026, 23:40
Las 14 imágenes finales están en `LimaJardin_traspaso\imagenes_gemini_finales` (carpeta de OneDrive): aerea, parque, terraza_barda, temazcal, mirador, mirador_noche, juegos_barda (barda crema + cerros lejanos por montaje), club, fuente, acceso, acceso_noche, avenida, alberca, alberca_noche.
Siguiente: retoques (letrero acceso con `acceso.png`; luces sobre lotes en avenida; pasto de juegos opcional) → marca de agua con `wm.py` → sitio 3D → presentación → video (guion de 11 tomas día→noche, Higgsfield con imágenes limpias, marca al final).

### Links y archivos rescatados de la cuenta vieja (11 nov 2026)
- Visor 3D publicado en Netlify: https://lima-jardin-redesa.netlify.app (todavía con renders de Blender; actualizar arrastrando el ZIP nuevo en la pestaña Deploys del MISMO sitio para conservar el link).
- P1 y P2 descargadas en PPTX y PDF: `Lima Residencial\presentaciones_cuenta_vieja\` (LimaJardin_P1_Propuesta, LimaJardin_P2_Implementaciones). Revisadas: no mencionan IA ni Claude.
- Pendiente en el sitio: cambiar el pie a la leyenda exacta "Imágenes ilustrativas. Diseño sujeto a cambios."

### Decisión (12 nov 2026): todo se trabaja en la MSI
- La MSI queda como computadora única del proyecto (render + todo lo demás), encendida y controlada a distancia desde la app de Claude. GitHub queda opcional como respaldo.
- Paquete con lo hecho en la otra computadora listo para copiar a la MSI: 14 imágenes finales, P1/P2 y este documento.

### Acceso: bulevar (opción A, aprobada 12 nov 2026) — sustituye v4 y v5
- El corredor entre lotes en la entrada mide exactamente 10 m (v 30.0–40.0). Antes: calzada de 6.4 m con camellón corto de 1.6 m, carriles de 2.4 m y la caseta atravesada.
- Ahora (bloque [vA] en `comunes.py`; respaldos `comunes_antes_acceso.py`, `comunes_v4_descartado.py`, `comunes_v5_descartado.py`): primeros ~30 m (u 280 al lindero) son un bulevar: carril de salida (sur) 3.3 m, camellón 2.4 m con la caseta encima, carril de entrada (norte) 3.3 m, todo recto desde la carretera; de u 290 a 280 la calzada se angosta a la de la avenida y el camellón termina en punta. Se quitaron banquetas/franjas en ese tramo (márgenes de pasto con guarnición). Plumas por carril, flechas, líneas de alto, palmas reales y 2 luminarias en el camellón, boca abierta hacia la carretera (ahora de asfalto).
- Revisión desde arriba: vista `acceso_top` → `renders\acceso_top_vA.png`. Render final: `renders\acceso.png`.
- Nota: la cámara de la vista `avenida` está en u=291 (inicio del angostamiento); la imagen aprobada de avenida no cambia.
- Pendiente: Gemini sobre el nuevo `acceso.png` (atardecer → noche) y reemplazar `acceso_final` / `acceso_noche_final`.

### Planos del desarrollador (recibidos 12 nov 2026)
- Guardados en `LimaJardin_REDESA\documentos\planos_desarrollador\`: plano de lotificación escaneado con notas a mano (`Plano_lotificacion_Compost_mejorado.pdf`), lotificación vectorial de Fracción 1 (`J F-3.pdf`), topográfico (DWG y PDF) y cuadro de construcción de polígonos.
- `J F-3.pdf` confirma vialidades de 10.000 m de lindero a lindero, incluida la calle de acceso (puntos 56–65 sobre el camino de acceso). `site.json` coincide (10 m entre lotes en la entrada).
- Notas a mano del desarrollador en el plano: área infantil, terraza, asadores, alberca (anotada "15 m × 5 m"), temazcal, terraza, "15 palmas aprox." y la flecha de "Entrada principal" en la calle entre manzanas 5 y 6 de F1.

### Acceso con banquetas de 1.0 m (12 nov 2026, versión vigente)
- Sección de la calle de acceso (10 m de lote a lote, según `J F-3.pdf`): banqueta 1.0 + carril salida 3.0 + camellón 2.0 (caseta encima) + carril entrada 3.0 + banqueta 1.0.
- Todo recto y a escuadra desde la carretera hasta la primera calle transversal (u 267); ahí el camellón termina con remate redondo y la calzada se une a la avenida dentro del cruce (se quitó el angostamiento en diagonal que se veía "descuadrado").
- Respaldo del paso anterior: `comunes_vA_sin_banqueta.py`. Vista de revisión: `renders\acceso_top_vA_banqueta.png`.
- Las medidas de carriles/banquetas son propuesta nuestra (los planos solo fijan los 10 m). Explicar al desarrollador: para una banqueta más ancha habría que recortar lotes; validar contra reglamento si existe.
- (12 nov, 13:30) Esquinas de la boca corregidas: los carriles siguen rectos (dirección de la avenida) hasta la orilla del asfalto y cada esquina lleva curva de giro R = 4 m con guarnición; la plaza de adoquín (a 12 cm) termina en esas curvas y ya no invade el carril de salida. Respaldo: `comunes_vA_banqueta_antes_esquinas.py`. Revisión de trayectorias: `acceso_trayectorias.png`. Render vigente: `renders\acceso.png`.

### Paquete de imágenes listo (12 nov 2026, 14:35)
- 14 imágenes finales + 5 verticales (1080×1920 para historias: acceso noche, avenida, fuente, alberca noche, mirador noche), numeradas en orden de recorrido (01_aerea … 14_acceso_noche).
- Con marca de agua: `ENTREGA_CLIENTE (con marca de agua)\imagenes_finales\REDESA_LimaJardin_XX_*.jpg`.
- Limpias (solo leyenda, calidad 100): `ENTREGA_FINAL_limpias (NO ENVIAR antes del pago)\LimaJardin_XX_*.jpg`.
- Al regrabar con PIL se elimina el metadato C2PA que trae Gemini en los originales (verificado: 0 archivos de entrega con c2pa). Los originales en `imagenes_gemini_finales` SÍ lo traen: nunca enviarlos directo.
- `herramientas\wm.py` actualizado: acepta escala manual y en verticales sube la insignia sobre la leyenda.
- Siguiente: sitio para Netlify, presentación (con diapositivas de siguientes pasos y observaciones), video.

### Sitio Netlify v2 (12 nov 2026, 16:20)
- Carpeta lista para arrastrar en Netlify > sitio lima-jardin-redesa > Deploys: `ENTREGA_CLIENTE (con marca de agua)\LimaJardin_REDESA_Netlify_v2` (index.html directamente adentro).
- Galería con las 14 imágenes de Gemini a 1920×1080 con marca de agua, textos actualizados (sin medidas de albercas, pendientes de validar), leyenda "Imágenes ilustrativas. Diseño sujeto a cambios." bajo la galería, en el visor de imágenes y en la nota del panel.
- Las imágenes viejas del sitio se movieron a `renders_sitio_v1_blender` (fuera de la carpeta del sitio).
- (Resuelto en v3, abajo.)

### Sitio Netlify v3: modelo igual a las fotos + puntos de foto (12 nov 2026)
- Mismo `index.html` en `LimaJardin_REDESA_Netlify_v2` (sobrescrito). Respaldo del anterior en `versiones_sitio\index_v2_antes_puntos_foto.html`.
- Modelo 3D actualizado a las fotos: acceso en bulevar (concreto, caseta en camellón, plumas, banquetas 1.0 m, esquinas R=4, portal de piedra con letrero), calle de asfalto, barda crema con columnas y base de piedra, palma real en la avenida, jacarandas y primaveras, bugambilias, sombrillas gris oscuro.
- 11 puntos de foto (cámara verde lima) con la misma cámara de Blender de cada vista: aérea, acceso, avenida, parque, juegos, fuente, alberca, terraza, área verde 1 (club), temazcal, mirador. Al tocar: vuelo de 2 s y se funde a la foto; anterior/siguiente, Ver de noche (acceso, alberca, mirador), Volver al 3D, Esc y flechas. Conos verdes en el piso muestran hacia dónde mira cada foto.
- Botón principal "Recorrido por las fotos" (≈1 min, pasa por las 11 y muestra las de noche). El vuelo viejo quedó como "Vuelo sobre el desarrollo".
- Ajustes del panel: "Siempre visibles" (predeterminado) o "Solo con «Ver fotos»" (aparece botón Ver fotos junto a Caminar). Se recuerda en el navegador del visitante.
- La galería del panel ahora abre cada foto desde su punto.
- Pendiente: el usuario lo publica arrastrando la carpeta en Netlify > Deploys.

### Presentación en línea (12 nov 2026)
- Decisión: presentación en línea con link, dentro del mismo sitio de Netlify: `lima-jardin-redesa.netlify.app/presentacion` (no se usa link de otra plataforma para no delatar con qué se hizo).
- Archivos: `LimaJardin_REDESA_Netlify_v2\presentacion\` (index.html, plano.jpg, visor.jpg); usa las imágenes de `..\renders\`. El visor tiene botón "Ver presentación".
- 14 diapositivas: portada (acceso noche), el desarrollo (aérea + datos), plano de distribución, acceso, avenida, parque lineal, casa club y alberca, área verde 1, área verde 2, recorrido 3D, qué incluye, puntos a validar (calle de acceso 1.0/3.0/2.0, alberca 15×5 vs 18×4, donación, camino de acceso), siguientes pasos (revisión, aprobación, ajustes, entrega final) + servicios adicionales sin precio (video para redes, 360°, video animado), contacto con WhatsApp.
- Cada diapositiva lleva pie "REDESA · Propuesta" y la leyenda. En compu: flechas, clic, deslizar, pantalla completa (F). En celular vertical se ve como página que se desplaza.
- Decisión: el video queda como servicio adicional, no se incluye en este paquete.

### Ajustes al visor 3D (12 nov 2026, noche)
- Banquetas reconstruidas por manzana (desde `blocks` del plano, en coordenadas u/v): adoquín 1.8 m + franja verde 1.0 m, esquinas a escuadra, adoquín alineado con la calle, guarnición. Sin banqueta en lados contra la barda, parques o el bulevar.
- Se quitó la ciclovía y la tira de cantera de la avenida (la foto de avenida no la tiene). Etiqueta "Ciclovía" eliminada.
- Sobrantes de 1 m dentro de las manzanas (lotes de 171 m² de 9 m de frente) ahora con pasto.
- Banquetas del bulevar de acceso arrancan en u = 266.2 para cerrar la esquina con la calle transversal.
- Botón "Etiquetas" en la columna derecha + interruptores "Nombres de amenidades" y "Números de lote"; en celular arrancan ocultas.
- Cuadro de título retráctil (pastilla "Lima Jardín"); en celular se retrae a los 4 s o al tocar el modelo.
- Protecciones: difuminado al perder el foco o cambiar de app, tecla Imprimir pantalla (y Cmd+Shift+3/4/5 en Mac), sin clic derecho ni arrastrar imágenes. También en la presentación. No impiden capturas al 100 %.
- Panel sin difuminado de fondo (corrige la parte baja en blanco con "Atardecer" en Chrome).
- Presentación: el escalón de 1 m en la manzana 1 (F2 171 m² 9 m vs F1 200 m² 10 m, viene así del plano) agregado a "Puntos a validar".
- Respaldo: `versiones_sitio\index_v3_antes_banquetas.html`.

### Buscador y lotes (12 nov 2026, 19:00)
- Botón "Etiquetas" solo quita/pone nombres de amenidades (en celular arrancan ocultas). Números de lote fijos y siempre visibles; se quitó su interruptor.
- Etiqueta de lote: "L-4" + "F2 · 171 m²" (la numeración se repite en cada fracción).
- Buscador (lupa en la columna derecha): acepta "4", "F2 L4", "F2 M1 L4"; lista con fracción, manzana y m²; al tocar vuela al lote, lo resalta parpadeando y abre la ficha.
- Ficha con botón "Compartir lote": en celular abre compartir del teléfono; en compu copia el link `lima-jardin-redesa.netlify.app/#F2-M1-L4`, que abre el visor directo en ese lote.
- Filtro por tamaño: solo si el cliente lo pide.
- Presentación diapositiva 10 actualizada (buscador y link por lote). Respaldo: `versiones_sitio\index_v4_antes_buscador.html`.

### Hospedaje en Cloudflare (12 nov 2026, 20:00)
- Netlify gratis (300 créditos/mes, 15 por deploy, pausa al acabarse) no alcanzaba. Vercel gratis no permite uso comercial.
- Sitio movido a Cloudflare (Workers con archivos estáticos, gratis, sin límite de visitas): **https://lima-jardin-redesa.redesa.workers.dev** y **/presentacion**. Subdominio de la cuenta: `redesa`.
- Para actualizar: Cloudflare > Compute > Workers & Pages > lima-jardin-redesa > New deployment > arrastrar la carpeta `LimaJardin_REDESA_Netlify_v2`.
- Cuando el cliente pague: dominio propio (p. ej. limajardin.mx) conectado al proyecto, o subir la carpeta a una cuenta de Cloudflare de REDESA.
- Visor: las fotos de los puntos se muestran completas (contain) con la cámara 3D ajustada al encuadre; antes se recortaban en pantallas anchas.

### Avenida 10 m y revisión de calles (12 nov 2026, 20:20)
- Avenida de 10 m en todo su largo (bordes de manzana F2/F3 movidos de v 41/29 a 40/30 solo para banquetas; lotes sin cambio; el metro sobrante con pasto). Agregado a "Puntos a validar" de la presentación (en el plano F2 y F3 tienen 12 m).
- Parques (parque lineal y área verde 1) con banqueta donde dan a calle, para que los remates de calle queden a escuadra (p. ej. calle u 158-170 que llega a la barda).
- Regla general: palmas, árboles y luminarias que caían en el arroyo se mueven automáticamente al pasto o banqueta más cercana (3 movidos, 0 quitados).
- Respaldo: `versiones_sitio\index_v5_antes_avenida10m.html`.
- (20:30) Fotos de los puntos regresan a pantalla llena (cover, sin franjas); botón "Pantalla completa" en el visor de fotos (en monitores 16:9 se ve la foto entera). No aparece en iPhone porque Safari no lo permite.
- (20:35) Junto a la plaza fuente: solo 2 palmas sobre pasto (u 106.6 y 109.8), sin jacaranda. Árboles de calle que caían en el arroyo ahora se quitan (no se mueven al parque).
- (20:40) Botón de pantalla completa también en la columna de botones del visor (arriba de la lupa).
- (20:50) Vuelo sobre el desarrollo: acelera en 1.2 s, velocidad constante y frena 3 s al final (antes tardaba en arrancar). Botón 'Etiquetas' quitado; los nombres de amenidades solo se activan en Capas y vienen ocultos. Nota: al guardar en la MSI usar siempre un nombre nuevo en el archivo intermedio y verificar con md5 (la herramienta llegó a escribir versiones viejas).
- (21:12) Se probó usar fotos verticales en celular y se descartó (recortaba demasiado). Regresa a como estaba: en celular vertical la foto horizontal completa. Las verticales quedaron en `versiones_sitio\renders_verticales_descartado`.
- (13 nov, 11:00) PDF para el cliente: `ENTREGA_CLIENTE (con marca de agua)\Lima_Jardin_Residencial_Propuesta_REDESA.pdf` (30 págs, 21 MB): presentación (13 diapositivas) + galería de 14 imágenes con marca + página de verticales + contacto. Metadatos con autor Cristian Delgado Salcedo, sin menciones de IA. Fuentes Inter (Google Fonts no accesible al generar).
- (11:15) PDF actualizado a 33 págs: después de la diapositiva del recorrido 3D se agregaron vista general 3D, plano de lotes (dibujado desde site.json con número, m² y fracción, con marca) y página con link al recorrido. Plano suelto: `ENTREGA_CLIENTE (con marca de agua)\REDESA_LimaJardin_plano_lotes.png`.
- (11:35) Panel derecho ocultable en computadora (pestaña con flecha en su orilla); se oculta solo durante el vuelo y vuelve al terminar. Vuelo sobre el desarrollo ahora ≈2 min y recorre todo: acceso, avenida, área verde 1 y temazcal, fracción 1, área verde 2, fracción 2, parque lineal (terraza, fuente, alberca, casa club, juegos), fracción 3 y vista final.
- (11:55) Columna de controles: se oculta durante el vuelo (junto con la brújula) y tiene un botón con flecha arriba para plegarla/desplegarla en cualquier momento.
- (12:15) Modo grabación del vuelo: abrir `.../?grabar` en una compu con buena tarjeta de video; graba intro (3.5 s) + vuelo 2 min + cierre con contacto (5.5 s) a 1280x720 30 fps, con marca de agua, leyenda y nombre de zona, y descarga LimaJardin_Recorrido3D.mp4. Pendiente: usuario genera el video, lo pone en la carpeta del proyecto; se comprime a <25 MB para subirlo al sitio (/video) y se agrega página con link en el PDF.
