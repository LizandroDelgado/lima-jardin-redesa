# Prompts de Gemini para el acabado hiperrealista (Lima Jardín)

Actualizado: 9 nov 2026, 22:00.

## Avance
Terminadas (en `imagenes_gemini_finales`): aérea, parque lineal, terraza y asadores, temazcal, terraza mirador (atardecer), terraza mirador de noche, zona infantil, área verde 1 (`club`), plaza fuente (`calle`).
Faltan: acceso principal, avenida principal, alberca principal.

## Método que funciona
1. Abre un chat nuevo por vista.
2. Sube 3 imágenes en este orden:
   - el render limpio de `Documentos\LimaJardin_REDESA\renders` (sin marca de agua),
   - la foto final de la terraza (`terraza.jpg`, referencia de luz, pasto y bancas),
   - la foto final del temazcal (`temazcal.jpg`, referencia de palmas de coco y montañas redondeadas).
3. Pega el prompt "Vuelve a fotografiar" + la línea de la vista.
4. Corrige en el mismo chat con máximo 2 o 3 puntos por mensaje.
5. Si la vista va de noche: primero logra la foto de día o de atardecer y luego, en el mismo chat, pide "la misma foto de noche" (prompt de noche).
6. Descarga en resolución completa (las buenas salen de 2576 × 1438).
7. Si una corrección empeora la imagen, quédate con la versión anterior; no le des más de 3 vueltas.
8. Revisa de cerca antes de aprobar: Gemini a veces pinta manchas o grafiti en bardas.

Errores que comete Gemini y cómo pedirlos:
- Agua de alberca negra → "agua turquesa cristalina con el fondo visible".
- Convierte pisos en pasto → nombra las superficies duras que NO debe tocar.
- Montañas picudas → "cerros redondeados y suaves con selva, como la sierra de Nayarit".
- Barda manchada → "barda nueva y limpia, recién pintada color crema".
- Camastros o bancas falsos → "camastros de teca con respaldo inclinado y colchonetas blancas de tela gruesa con costuras" / "bancas de teca con patas de metal negro".
- Sombrilla atravesando camastro → "cada sombrilla va clavada ENTRE dos camastros".
- Árboles color otoño → "árboles verdes y tropicales con jacarandas lilas y primaveras amarillas".
- Chorros de fuente que parecen tubos → "reemplaza tubos y metal por agua real".
- Palmas tipo peine: casi nunca lo corrige; no insistir.

## Prompt "Vuelve a fotografiar" (pasada 1)
Vuelve a fotografiar la primera imagen como una foto real tomada por un fotógrafo profesional de arquitectura con cámara Sony A7R IV. Mantén la misma composición, el mismo encuadre y el mismo diseño: todos los edificios, albercas, muebles, caminos, bardas, palmas y árboles en las mismas posiciones, formas y cantidades. No agregues ni quites construcciones ni objetos.

Usa la segunda imagen como referencia de la luz, el pasto verde recién cortado y el mobiliario de madera, y la tercera como referencia de las palmas de coco reales y las montañas redondeadas con selva. No copies su diseño.

Pasto verde bien cuidado sin parches secos. Agua de alberca turquesa cristalina. Barda limpia y nueva. Jacarandas con flor lila, primaveras amarillas y bugambilias reales con hojas verdes. Afuera de la barda solo campo de cultivo. Sin texto, logotipos, personas ni autos. Indistinguible de una foto real.

## Línea por vista (pegar al final)
- Acceso principal (`acceso`): Atardecer dorado (luego se pasa a noche). El letrero dice exactamente LIMA JARDÍN: no cambies, deformes ni reescribas las letras. Muro de estuco con marco luminoso, jardinera de cantera con plantas tropicales, caseta de vigilancia con techo oscuro y lamas de madera, bolardos y palmas reales. (Si deforma el letrero, se pegan las letras originales del render encima.)
- Avenida principal (`avenida`): Atardecer dorado. Camellón con dos filas de palmas reales, pastos ornamentales, lavanda y luces de piso; jacarandas moradas y primaveras amarillas; lotes vacíos con pasto a los lados. No conviertas el pavimento ni las banquetas en pasto. Al fondo campo abierto, sin selva junto a la barda.
- Alberca principal (`alberca`): Atardecer. Alberca de agua turquesa con deck de madera, camastros de teca con colchonetas blancas y mesitas, sombrillas gris oscuro con poste de madera. Al fondo, la casa club de vidrio con techo de teja de barro a cuatro aguas. Barda forrada de piedra.

## Prompt de noche (pasada 2, mismo chat, después de tener la foto de día)
Perfecto. Ahora haz exactamente esta misma fotografía pero de noche, en hora azul, unos 30 minutos después de la puesta de sol. No cambies nada del diseño, los objetos, los materiales ni el encuadre: solo la iluminación.
- Cielo azul profundo con un último resplandor violeta en el horizonte; montañas en silueta oscura.
- Alberca iluminada desde adentro con luz turquesa brillante, reflejándose en el piso.
- Series de luces, bolardos, luminarias y letreros encendidos con luz cálida.
- Fogateros encendidos iluminando las bancas.
- Luz cálida suave saliendo de ventanas y puertas.
- Palmas y árboles en penumbra, ligero grano de foto nocturna, colores naturales.
Que se vea como una foto real de un resort de noche.

## Prompt de corrección (ejemplo)
Muy bien, conserva todo. Corrige solo esto:
1. ...
2. ...
Mismo encuadre, misma luz, mismos objetos.
