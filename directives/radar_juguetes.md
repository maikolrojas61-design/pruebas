# Radar de juguetes: especificación (v3)

v3 (12 dic 2026): incorpora el backtest de 8 casos (`execution/backtest_huella.py`) y el caso The Toy Investor. Cambios marcados con **[v3]**.

## 1. Objetivo

Anticipar qué juguetes van a subir de precio **antes** de que pase, y comprarlos **online a precio de lista** mientras todavía hay stock. Guardarlos y venderlos cuando escaseen.

Es el método de The Toy Investor: él ya sabía que un juguete iba a tener demanda alta y que no lo iban a volver a fabricar. Compró cuando todavía era fácil y barato.

### Lo que NO es

La v1 detectaba juguetes que **ya** subieron. Ese es el momento equivocado. Cuando Keepa muestra la subida, ya no hay stock barato en ningún lado, ni online ni en tiendas. Esos casos sirven para otra cosa: aprender (ver sección 6).

### Negocio

T&M Commerce LLC (Elkhart, Indiana). Vende en Amazon, Walmart, eBay y TikTok Shop. Compra online, sin ir a tiendas físicas.

## 2. Caso de referencia

Marvel Legends Spider-Man 3, ASIN B0D9ZZBBGR:
- Amazon la vendía a $32.99 hasta marzo 2026. **Ese era el momento de compra.**
- Después Amazon dejó de venderla.
- Los vendedores bajaron de 37 a 5.
- El precio subió escalonado a $90-$105.
- Siguió vendiendo 200+ al mes.

La pregunta del radar: ¿qué se veía en este producto en diciembre 2025 o enero 2026 que permitía predecirlo?

**[v3] Lo que muestra Keepa (historial completo en `data/backtest/raw/B0D9ZZBBGR.json`):**
- Vendedores: pico de 38 en nov 2025, luego 28 (dic), 16 (mar), 12-17 (abr-may), 4-5 (dic 2026).
- Amazon intermitente desde dic 2025. Última venta a $32.99 el 19 mar 2026.
- Precio NEW: $51 plano de abril a agosto, $65 en otoño, $105 la semana antes de *Avengers: Doomsday* (18 dic 2026).
- Ventas/mes bajaron a 100 en abr-jun 2026. El filtro de 200+ lo habría descartado.

**[v3] El caso The Toy Investor (post en X, 11 dic 2026):** compró 500+ unidades a $28 en mayo 2026, cuando en Amazon ya costaba $51. Compró fuera de Amazon. Sus razones: escaneo facial de Tobey Maguire, cabeza alternativa nunca fabricada, catalizador Doomsday, personaje simbionte. Todas cualitativas.

## 3. Lógica de predicción

Un juguete sube cuando se cumplen tres cosas a la vez. El radar busca productos donde las tres se están formando, no donde ya se cumplieron.

| Capa | Pregunta | Por qué importa |
|---|---|---|
| A. Fin de producción | ¿Lo van a dejar de fabricar pronto? | Sin reposición, la oferta solo baja |
| B. Demanda que dura | ¿La gente lo va a seguir queriendo después? | Si la demanda muere con la moda, no hay subida |
| C. Oferta secándose | ¿Ya empieza a faltar? | Confirma que A está pasando |

Si solo está C, ya es tarde (eso hacía la v1). Si solo está B, es un juguete popular que se repone. El punto dulce es **A + B, con C apenas empezando**.

## 4. Señales

### Capa A. Fin de producción (fuentes externas, búsqueda semanal)

- **LEGO:** listas de retiro (LEGO.com "Retiring soon", fechas de salida en Brickset). Conecta con el arbitraje de LEGO EOL que ya hacemos.
- **Hasbro / Mattel:** "final wave", cierre de línea, cambio de empaque o de escala, anuncios en Hasbro Pulse y Mattel Creations.
- **Ventana de película:** las líneas ligadas a un estreno suelen dejar de producirse unos meses después. Ejemplo: figuras de una película que ya salió de cines. (Hipótesis a validar con el backtest.)
- **Edad del producto:** la mayoría de líneas de figuras viven entre 12 y 24 meses. Usar `listedSince` de Keepa. (Hipótesis.)
- **Liquidación online:** cuando Walmart.com, Target.com o Amazon rebajan fuerte un coleccionable con licencia, muchas veces es porque ya no habrá más. Es señal de fin y a la vez la mejor compra.

### Capa B. Demanda que dura (Keepa + criterio)

- Ventas altas y estables: `monthlySold` 200+ y ranking sin caída fuerte en 90 días.
- Coleccionable para adultos (Marvel Legends, Hot Wheels premium, S.H.Figuarts, Hammond Collection, LEGO de adultos).
- Licencia fuerte con contenido nuevo en camino (película, serie o videojuego confirmado en los próximos 12 meses).
- Personajes "ancla" de la línea (protagonista, villano principal), no relleno.
- Muchas reseñas y buena calificación.

### Capa C. Oferta empezando a secarse (Keepa, diario)

- Amazon empieza a quedarse sin stock **a ratos**: sin stock 10% a 50% en 30 días, no 90%+.
- El número de vendedores nuevos baja respecto a hace 30 o 60 días.
- El precio de Amazon sigue en lista o abajo. Todavía se puede comprar barato.

## 5. Etapas

| Etapa | Regla de partida (a calibrar) | Acción |
|---|---|---|
| VIGILAR | Capa B fuerte, sin señal clara de A ni C | Agregar a seguimiento en Keepa (`tracking_add`) |
| COMPRAR AHORA | Capas A y B presentes, C empezando, y precio de compra online ≤ lista | Comprar online. Precio máximo y cantidad sugerida |
| BUSCAR FUERA **[v3]** | Precio en Amazon ya > 1.4 x lista o Amazon fuera 80%+, demanda viva | Buscar stock a lista en Walmart, Target, BBTS, Entertainment Earth, distribuidores. Si hay, es COMPRAR AHORA con la diferencia de precio como margen |
| TARDE | Precio > 1.4 x lista en Amazon **y** sin stock barato en ningún canal | No comprar. Guardar como caso de estudio |

### Filtro de partida para Keepa (COMPRAR AHORA)

Invierte la lógica de la v1, que buscaba Amazon ya agotado:

```json
{
  "rootCategory": [165793011],
  "buyBoxIsAmazon": true,
  "outOfStockPercentage90_lte": 50,
  "monthlySold_gte": 100,
  "current_SALES_lte": 50000,
  "avg90_NEW_gte": 1500,
  "sort": [["current_SALES", "asc"]]
}
```

**[v3]** Se quitó `current_COUNT_NEW_lte: 25` (Spider-Man tenía 37 vendedores en el momento de compra) y `monthlySold` bajó a 100 (LEGO Rocket Mech vendía 50/mes y Spider-Man 100/mes meses antes de saltar). Lo que importa es la **tendencia** de vendedores, que Keepa sí da en la serie COUNT_NEW de `get_price_history`.

Después, en código:
- Precio actual de Amazon ≤ 1.05 x LISTPRICE.
- `listedSince` entre 12 y 30 meses. **[v3]** En el backtest, los saltos llegaron entre 14 y 29 meses después del lanzamiento.
- Marca con licencia (lista blanca: Mattel, Hasbro, LEGO, Bandai, Jazwares, Funko, Spin Master, Disney, Nintendo, McFarlane, NECA, Jada...). Descartar genéricos.
- Descartar "Amazon Exclusive" solo si no se puede comprar en Amazon hoy.
- Deduplicar por `parentAsin`.

Los segmentos e IDs de categoría de la v1 se mantienen (ver anexo).

## 6. Conocimiento acumulado

Este es el corazón del sistema. La meta es que el radar aprenda qué rasgos predicen una subida.

### Historial propio

Guardar cada día, por ASIN en seguimiento: precio de Amazon, precio NEW, vendedores, ranking, % sin stock y ventas/mes. **[v3]** Corrección: Keepa sí da el historial de vendedores (serie COUNT_NEW). El historial propio sigue sirviendo para precios de otros canales, que Keepa no tiene. No puede vivir en `.tmp/` (no se regenera) ni solo en el contenedor (es efímero).

### Backtest con casos que ya subieron

Tomar productos que ya se movieron y mirar cómo se veían 3 a 9 meses antes del salto. Pedir su historial con `get_price_history`. Buscar qué tenían en común.

Casos para empezar (de la corrida del 12 dic 2026):

| ASIN | Producto | Lista → hoy |
|---|---|---|
| B0D9ZZBBGR | Marvel Legends Spider-Man 3 | $32.99 → $90-$105 |
| B0BBYNX3HJ | LEGO Marvel Rocket Mech 76243 | $14.99 → $38.99 |
| B0CNKRXFFC | Total Anime Izuku Midoriya | $19.99 → $54.95 |
| B08TTS7VP3 | Gabby's Dollhouse Deluxe Figure Set | $20.99 → $50.46 |
| B0BRT95MDZ | Spidey 4-Pack die-cast | $19.99 → $34.99 |
| B0CMGGWT58 | Monster High Lagoona Blue | $26.99 → $55.00 |
| B0DLGTVMX3 | Hot Wheels 80th 5-Pack | $6.75 → $27.98 |
| B0CTRZMLZQ | Marvel Legends Deadpool | $24.99 → $54.00 |

Incluir también casos que **no** subieron (Disney Princess Classic Doll, Disney Medium Soft Toy). Sin contraejemplos, el modelo ve patrones que no existen.

Con 20 a 30 casos de cada lado se pueden calibrar los umbrales de la sección 5. Hoy son hipótesis.

**[v3] Selección sin sesgo:** los contraejemplos no se eligen a mano. Se toma un universo (p. ej. juguetes con licencia lanzados en el mismo periodo, mismo segmento) y se marca después cuáles subieron.

**[v3] Resultados del primer backtest (8 casos, sin contraejemplos todavía):** ver `.tmp/backtest_huella.md` (se regenera con el script).
- En los 7 casos válidos, los vendedores tocaron un pico y cayeron entre 27% y 96% antes del salto.
- 5 de 7 saltos cayeron entre el 20 de enero y el 24 de abril: el reabastecimiento después de Navidad que no llega.
- Tras el último día barato en Amazon, el salto llegó en una mediana de 26 días (rango 0 a 123). En Amazon la ventana es corta: hay que comprar antes, en el cuarto trimestre, cuando Amazon ya está intermitente.
- Amazon con stock 27% a 80% del tiempo 3 a 6 meses antes en 4 casos. En otros 2, Amazon ya se había ido y vendían terceros a lista.
- Deadpool (B0CTRZMLZQ) no es caso de compra: nunca hubo ventana barata en Amazon después del lanzamiento.

**[v3] Precisión de la huella (`execution/precision_huella.py`, 12 dic 2026):** universo sin sesgo de 12 ASINs (2023-24, ≥300 reseñas) más los 8 casos.
- La caída de vendedores sola no sirve: en el universo dio 18 señales y solo 1 terminó en salto (Infinity Gauntlet 76191).
- Con Amazon intermitente (stock 20% a 80% en 90 días): 3 de 4 señales en los casos ganadores terminaron en salto, y 0 señales en el universo. La muestra es chica, pero Amazon intermitente es lo que separa. **Regla: sin Amazon intermitente no hay señal.**
- Los LEGO del universo casi nunca los vende Amazon. Suben despacio después del retiro (Megalodon 42134: $27 a $74 en 2,5 años) y no dan "salto". Para LEGO se usa otra regla: fecha de retiro + precio de compra ≤ 60% del RRP.
- Las señales se evalúan del 15 de enero al 30 de abril. En Navidad se ignoran.
- **% de stock de Amazon:** usar `outOfStockPercentage90` de `get_products`, no la serie submuestreada de `get_price_history` con 30 puntos. Con 30 puntos el Technic Aston Martin daba 70% de stock y en realidad tenía 91% (14 dic 2026).

**[v3] Capa B cualitativa (a construir):** puntaje leído del título y descripción: escaneo facial o likeness de actor, primera versión de ese personaje o traje, personaje ancla, simbionte o variante popular, accesorios únicos. Más un calendario de catalizadores (estrenos de película, serie o videojuego a 3-12 meses).

### Bitácora de compras

Registrar cada compra: ASIN, fecha, precio, cantidad, canal. Y después, fecha y precio de venta. Así medimos si las señales funcionan con dinero real.

## 7. Canales de compra online

Por orden de preferencia:
1. Amazon (vendido por Amazon, a lista o menos).
2. Walmart.com y Target.com, incluida su liquidación.
3. Tiendas oficiales: LEGO.com, Hasbro Pulse, Mattel Creations, shopDisney.
4. Otros: Entertainment Earth, BigBadToyStore (preventas y líneas de coleccionista).

El reporte debe decir dónde está hoy el precio más bajo, si se puede averiguar.

**[v3]** 5. Distribuidores y mayoristas: las tiendas online limitan cuántas unidades vende cada cliente. Para volumen (500 unidades como The Toy Investor) hace falta este canal. Hipótesis, sin confirmar.

## 8. Reporte diario

En español, frases cortas, sin guiones largos, menos de 550 palabras.
1. **COMPRAR AHORA** (máximo 5): producto, ASIN, link, precio online hoy vs lista, señales A/B/C que cumple, venta esperada y plazo, neto estimado, precio máximo y cantidad.
2. **VIGILAR** (máximo 5): una línea y qué señal falta.
3. **Aprendizaje del día:** un caso TARDE y qué rasgo tenía antes de subir.
4. Recomendación comprometida o "hoy no hay compra clara".

### Ganancia estimada

- Compra = precio online hoy (no LISTPRICE).
- Venta esperada = hipótesis conservadora (p. ej. 1.6 x lista), hasta tener datos del backtest.
- Neto = venta - comisión (`referralFeePercentage`) - FBA (`fbaPickAndPackFee`) - compra - costo de almacenaje por los meses de espera.

El plazo importa: un juguete que sube 60% en 12 meses compite con otros usos del dinero.

## 9. Riesgos

- **Relanzamientos:** Hasbro y Mattel a veces reeditan figuras populares. Eso tumba el precio.
- **Capital inmovilizado:** la ganancia llega en meses. Hay que pagar almacenaje FBA o guardar en bodega.
- **Restricciones de marca en Amazon:** algunas marcas exigen aprobación para vender.
- **Señal falsa en diciembre:** los picos navideños parecen escasez. Usar datos de 180 días.
- **El precio listado no es precio vendido:** confirmar con ventas reales de eBay antes de comprar volumen.
- **[v3] Picos de un día:** el 12 dic 2026 varios casos mostraron caída de vendedores y subida de precio el mismo día. Los saltos se miden con 60 días sostenidos, fuera de temporada navideña y fuera de los primeros 90 días de lanzamiento.

## Anexo A. Keepa vía MCP

Servidor `keppa_prueba`.
- `product_finder`: 10 tokens + 1 por cada 100 ASINs.
- `get_products`: 1 token por producto, máximo 20 por llamada. Usar `statsDays: 180`.
- `get_price_history`: para el backtest.
- `tracking_add` y `tracking_get_notifications`: para la lista VIGILAR.
- Recarga: 5 tokens por minuto. Los tokens expiran a los 60 minutos. Saldo típico: 300.
- Nunca pedir `offers` ni `buybox` en la corrida diaria (son caros).
- En código conviene llamar la API de Keepa directo y guardar en SQLite.
- **[v3]** No hay clave de API en `.env` todavía. Puente: llamar `get_price_history` vía MCP y extraer los resultados del transcript con `execution/extraer_historiales_transcript.py`. La API de Keepa pasa la clave como parámetro `key` en la URL, no en un header.
- **[v3]** `get_price_history` con `days: 1095`, `maxPointsPerSeries: 80` y 6 series cuesta 1 token por ASIN.

## Anexo B. Segmentos

| Segmento | ID |
|---|---|
| Figuras de acción | 2514571011 |
| Sets de construcción | 166099011 |
| Muñecas | 3245219011 |
| Playsets | 2491296011 |
| Juegos de mesa | 166225011 |
| Peluches | 11350121011 |
| Estatuas y coleccionables | 2514596011 |
| Carritos y vehículos | 23642774011 |
| Dinosaurios | 19431261011 |
| Resto de juguetes | sin `categories_include`, con `categories_exclude` de todos los anteriores |

Rotación de página: `P = día del mes % 3`.

## Anexo C. Lecciones de la v1 (12 dic 2026)

- El LISTPRICE de Keepa suele estar viejo. Usar el mayor entre LISTPRICE y el AMAZON avg180.
- Las familias de variantes (mismo `parentAsin`) llenan los cupos. Deduplicar.
- El segmento "Resto" trae casi solo genéricos. Filtrar por marca.
- Disney Store vende en su propia web. Que Amazon no lo venda no significa escasez.
