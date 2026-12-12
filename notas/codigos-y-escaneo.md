# Códigos de producto y código de barras

Notas de la conversación del 11/12/2026, para no volver a discutirlo desde cero.
No es documentación del programa: es la decisión y el porqué.

## Por qué muchas empresas escanean

Escanear no resuelve «teclear es lento». Resuelve otras cuatro cosas, y son las
que valen plata:

**1. La etiqueta ya viene puesta y es gratis.** Un supermercado no imprime nada:
el fabricante trae el EAN-13 impreso de fábrica. El costo de etiquetar lo pagó
otro. Esa es la diferencia estructural con La Feria — en ropa mayorista la
mercadería llega pelada, así que el costo lo pagaríamos nosotros, pieza por pieza.

**2. El cajero no necesita conocer el producto.** Un supermercado tiene 20,000
productos y rota personal cada mes. Nadie puede saberse el catálogo. Escanear
desconecta la velocidad del conocimiento del empleado: contratas a cualquiera y
rinde el primer día. En La Feria hay pocos vendedores que sí conocen la
mercadería, así que ese beneficio, que es el grande, no se cobra.

**3. Volumen por transacción.** Un carrito de 40 productos distintos. Ahí buscar
por nombre es inviable. Nosotros vendemos pocas líneas y muchas unidades por
línea — la docena se teclea una vez.

**4. Productos que se ven iguales y cuestan distinto.** Dos polos idénticos,
talla M y XL, o el mismo modelo en dos calidades. Buscando por nombre dependes de
que el vendedor elija bien. El código de barras no se equivoca.

**5. Control sobre el mostrador.** Escanear hace imposible registrar un producto
barato y entregar uno caro. El precio sale del sistema, no de la cabeza del
vendedor. La Feria ya tiene todo un sistema de supervisión — huella sellada,
registro de acciones, el ojo que mira cuando bajan un precio. Eso existe porque no
se puede verificar lo que pasa en el mostrador. Un código de barras cierra de raíz
una parte de ese hueco: la de «registré otra cosa».

Dónde no escanean, y no es por atraso: mercados, mayoristas a granel, panaderías,
restaurantes, fruta por peso. Mismo motivo — la etiqueta no existe o el producto
no es una unidad fija.

La versión barata para un mayorista no es etiquetar cada prenda: es **etiquetar
por bolsa o por docena**, que es como sale la mercadería del almacén de todos
modos.

## El punto 2 a fondo: escanear convierte conocimiento en infraestructura

Lo que compra un supermercado al escanear no es velocidad, es **independencia del
empleado**.

- **Capacitación.** Un cajero con lector rinde el primer día. Un vendedor que
  busca por nombre necesita semanas para saberse la mercadería.
- **Rotación.** En retail la gente entra y sale. Si el conocimiento está en la
  cabeza del vendedor, cada renuncia se lleva productividad. El lector hace que
  dé igual quién esté en caja.
- **Tamaño del catálogo.** La memoria humana aguanta unos cientos de productos.
  Pasado eso, buscar por nombre se degrada solo: nombres parecidos, el vendedor
  duda, pregunta al compañero, la cola crece.
- **Previsibilidad.** Con lector, el tiempo por producto es constante y se puede
  planificar cuánta gente poner por hora. Con búsqueda por nombre depende de a
  quién te tocó.

El costo oculto: hace al empleado intercambiable. Eso es exactamente lo que la
empresa quiere, y es lo contrario de lo que quiere una tienda cuyo valor está en
que el vendedor sabe aconsejar.

**En La Feria hoy:** ~80 productos y vendedores que los conocen. El beneficio es
casi cero. Empieza a importar en dos escenarios concretos:

1. el catálogo pasa de unos 300–500 productos;
2. se contrata gente que no conoce la mercadería, o rota seguido.

Mientras no pase ninguno de los dos, lo que rinde es que la **búsqueda por nombre
sea buena** — ahí está el retorno, no en el lector.

## El punto 3 a fondo: lo que cuesta son las líneas, no las unidades

El tiempo de una venta lo manda el número de **productos distintos**, no la
cantidad de piezas. Las docenas son gratis: se teclea una vez.

| | Líneas | Unidades | Teclear (~5 s/línea) | Escanear (~1.5 s/unidad) |
|---|---|---|---|---|
| Supermercado | 40 | 40 | ~3 min | ~1 min |
| La Feria | 3 | 36 | ~15 s | ~54 s (si escaneas pieza) |

En el supermercado los segundos se multiplican por miles de tickets al día y la
cola hace que la gente se vaya: ahí el lector se paga solo. En un mayorista el
tiempo se va **contando prendas, doblando, embolsando y regateando** — el POS no
es el cuello de botella. Optimizar los 15 segundos de tecleo no cambia nada.

Y si se escanea pieza por pieza, escanear es **más lento**: 36 lecturas contra 3
búsquedas.

**Cuándo se da vuelta:** cuando una venta normal tenga muchas líneas distintas
(un cliente que se lleva 15 modelos diferentes). Ahí sí conviene, y conviene
etiquetar por bolsa o docena, no por prenda.

## Dónde quedó la decisión

- Los códigos (`PAN-016`) **no se renumeran**: la huella digital guarda una copia
  del código en cada venta y está sellada, así que renumerar deja el historial
  mintiendo para siempre.
- Fallas conocidas del esquema actual, que siguen vivas:
  - el prefijo son las 3 primeras letras de la categoría, así que «Camisas» y
    «Camisetas» chocan en `CAM` (`inventario.py:85`);
  - al cambiar la categoría de un producto el código se queda con el prefijo
    viejo (`inventario.py:304`).
- El problema de fondo no es el formato del código: **talla y color viven dentro
  del nombre en vez de ser campos**. Por eso `PAN-011` a `PAN-016` son seis
  productos que en realidad son un modelo en seis tallas.
- Lo que sí rinde ahora: que la búsqueda por nombre sea buena.
