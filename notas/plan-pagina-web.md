# Plan de la página web de La Feria

Borrador 1 — 12 de diciembre de 2026.
Este documento es para decidir, todavía no para programar.
Lo ya decidido está marcado **DECIDIDO** y resumido en el §13.

---

## 1. Qué queremos

Una tienda en línea que **vende** (eso es lo primero) y que además tiene una
**pestaña de clientes** donde la gente que ya compra en la tienda entra con su
número y ve precios especiales, ofertas, juegos y sus pedidos.

El POS es el dueño de la verdad: productos, stock, precios, costos y clientes
nacen ahí. La web es una vitrina y un buzón de pedidos.

---

## 2. Qué ya tenemos en el POS (sirve tal cual)

| Lo que hay | Dónde | Sirve para |
|---|---|---|
| Cliente: nombre, teléfono, DNI, dirección, activo, fecha de alta | `clientes` | Identificar y contactar |
| Historial de compras por cliente | `ventas` + `venta_detalle` | Niveles y recomendaciones |
| Ranking: total comprado, nº de compras, última compra | `ranking_clientes.py` | Niveles de cliente, listo |
| Costo exacto por unidad (6 decimales) y costo del momento de cada venta | `productos.costo`, `venta_detalle.costo_unitario` | Calcular el piso del descuento |
| Dos precios: unidad y por mayor (guardado por unidad) | `productos` | Precio web |
| Stock por producto | `productos.stock` | Qué se puede ofrecer |
| Crédito en cuotas | `credito_cuotas` | «Mis deudas» en la web |
| Envíos (Olva, Shalom, domicilio, guía) | `envios` | «Dónde va mi pedido» |
| WhatsApp a un cliente desde el POS | `whatsapp.py` | Avisos de pedido |
| Datos de la tienda (nombre, dirección, teléfono) | `tienda_ajustes` | Cabecera de la web |

**Base de prueba del proyecto hoy:** 18 clientes (todos con teléfono, 1 con
DNI), 406 ventas, 81 productos. Falta saber las cifras de la base real de
`C:\LaFeria` — eso lo dices tú, yo no la abro.

---

## 3. Lo que falta (brechas reales)

1. **No hay fotos de productos.** Una web de ropa sin foto no vende. Tampoco
   hay descripción, ni talla, ni color.
2. **No hay variantes.** `productos` es plano: un código = un producto. Un polo
   en S/M/L y 3 colores hoy serían 9 productos sueltos o uno solo sin detalle.
3. **No hay correo ni contraseña del cliente**, ni nada que sirva para que
   entre solo. El teléfono es lo único que tenemos de todos.
4. **No hay permiso registrado** del cliente para usar sus datos (ver §9).
5. **La base es SQLite en una sola PC.** La web no puede leerla desde internet.
6. **La nota de venta no es comprobante electrónico** (ver §10).

---

## 4. Arquitectura propuesta

Tres piezas, y una sola dirección para los datos importantes:

```
  PC de la tienda                   Internet
┌───────────────────┐         ┌──────────────────────────┐
│  POS La Feria     │  sube   │  Base en la nube         │
│  SQLite local     │ ──────► │  (Postgres)              │
│  (dueño de todo)  │         │  catálogo + clientes +   │
│                   │ ◄────── │  pedidos + puntos        │
└───────────────────┘  baja   └──────────────────────────┘
        ▲                                 ▲
        │ pestaña nueva                   │
   «Tienda en línea»              ┌───────────────┐
   (pedidos por atender)          │  Página web   │
                                  │  (Next.js)    │
                                  └───────────────┘
```

**Sube el POS** (cada pocos minutos, o al guardar): productos publicados, foto,
precio, stock, niveles de cada cliente.
**Baja el POS**: pedidos nuevos y datos que el cliente corrigió de sí mismo.

**Por qué así y no una base en la nube para todo:** si la tienda se queda sin
internet, tiene que poder seguir vendiendo. Con la base local eso está
garantizado; con una base en la nube, un corte de internet cierra la tienda.
El precio de esta decisión es que el stock de la web va con unos minutos de
atraso (se arregla en §7).

### Con qué se hace (DECIDIDO)

| Pieza | Con qué | Por qué |
|---|---|---|
| La web | **React** sobre **Next.js** | React es lo que querías; Next.js te da las páginas de producto listas para Google y el servidor en el mismo proyecto |
| Dónde vive | **Vercel** | Es gratis para empezar y ya lo tienes a mano |
| Estilos | **CSS** con Tailwind | HTML y CSS normales, sin inventar nada |
| Base de la nube | **Postgres** (Neon o Supabase) | SQL, el mismo idioma que ya hablas con SQLite |
| Fotos | Vercel Blob o Supabase Storage | Las fotos no van en la base |
| Puente POS ↔ nube | Python en el POS, **JSON** por HTTPS | El POS ya es Python; JSON es lo que entiende la web |

El puente es un módulo nuevo, `app/servicios/nube.py`, que habla por HTTPS con
una llave; no se mete con nada de lo que ya funciona, y si no hay internet,
calla y reintenta después.

---

## 5. Datos nuevos (y dónde van)

**En el POS** (tablas nuevas, nada que romper):

- `producto_web`: `producto_id`, `publicado`, `titulo`, `descripcion`,
  `talla`, `color`, `foto` (archivo), `orden`.
- `cliente_web`: `cliente_id`, `permiso_datos` (sí/no y fecha), `nivel`,
  `puntos`, `bloqueado`.
- `pedido_web`: pedido bajado de la nube, antes de volverse venta.

**Solo en la nube** (no ensucian la contabilidad): puntos, juegos, cupones,
carritos, visitas, sesiones.

**Lo que NUNCA sube a la nube:** costos, ganancia, gastos, caja, deudas a
proveedores, accesos, huella. La nube recibe el precio final del cliente, no
cómo se calculó.

---

## 6. Niveles de cliente y descuentos (el corazón del pedido)

### Los niveles salen solos del historial

Ya tenemos `ranking_clientes`. Propuesta de niveles automáticos, calculados
sobre los **últimos 12 meses**:

| Nivel | Cómo se gana | Descuento máximo |
|---|---|---|
| Nuevo | recién se registra | 0 % |
| Bronce | 1 compra | 3 % |
| Plata | 3 compras o S/ 1 000 | 7 % |
| Oro | 8 compras o S/ 4 000 | 12 % |
| **Socio** | lo pones tú a mano | hasta el piso (§6.2) |

Los números son de ejemplo: los decides tú en Configuración, no van fijos en
el código. El nivel se recalcula una vez al día.

### 6.2 El piso: «vender a mi costo» sin perder plata

Querías poder llegar a recibir solo el costo del producto. Ojo con esto,
porque «costo» no es solo lo que te costó el producto:

```
piso = costo del producto
     + comisión de cobro
     + lo que te cueste el envío si lo pagas tú
     + lo que devuelvas en puntos de ese pedido
```

Si vendes exactamente al `costo`, **pierdes** la comisión. Por eso el programa
debe calcular el piso completo y **nunca** dejar que un descuento, un cupón o
un juego baje de ahí, aunque se junten varios.

**DECIDIDO:** el piso es `costo + comisión + 2 %`, y tú puedes bajarlo a
`costo exacto` solo marcando «acepto vender sin ganancia» en ese producto.

Y una buena noticia por cobrar con QR de BCP (§10): **la comisión es casi
cero**, no el 4 % de una pasarela. En la práctica tu piso queda en
`costo + 2 %`, que es casi vender al costo pelado sin perder plata. La
comisión se guarda como un número que tú cambias en Configuración, para que
el día que uses pasarela el piso suba solo.

### 6.3 Reglas de los descuentos (para que no se peleen entre sí)

1. Se aplica **el mejor** descuento, no la suma: nivel, cupón y oferta no se
   acumulan salvo que tú lo permitas producto por producto.
2. El precio por mayor y el descuento de nivel **no se juntan** (el mayorista
   ya tiene su precio).
3. Todo descuento se guarda en la venta con su motivo («Oro −12 %»), para que
   en los reportes se vea cuánto te costó el programa de clientes.
4. Tope mensual opcional: «no más de S/ X en descuentos al mes».

---

## 7. Cómo entra un pedido de la web al POS

El riesgo real: vender por web algo que acaban de vender en el mostrador.

**Solución: el pedido web no descuenta stock, lo reserva.**

1. El cliente pide en la web → el pedido llega a una pestaña nueva del POS,
   **«Tienda en línea»**, con un número grande de pendientes.
2. Quien atiende abre el pedido, ve si hay la mercadería, y pulsa
   **«Confirmar pedido»** → recién ahí se vuelve una venta normal, descuenta
   stock e imprime la nota.
3. Si falta algo: **«Avisar al cliente»** manda el WhatsApp con lo que sí hay.
4. **Lo que se publica en la web es stock menos un colchón** que tú eliges
   (por ejemplo «no ofrecer los últimos 3»), para que casi nunca pase.

Así nadie tiene que confiar en que dos bases estén exactamente iguales, y la
persona que atiende sigue mandando: el programa no vende solo.

---

## 8. Cómo entra el cliente a la web

Del cliente solo tenemos el **teléfono**, así que ese es la llave:

1. El cliente escribe su celular.
2. Le llega un código de 6 números por WhatsApp o SMS.
3. Si ese número ya está en `clientes`, entra y **ve todo su historial y su
   nivel desde el primer día** (esto es lo valioso que ninguna tienda nueva
   puede copiar).
4. Si no está, se crea como cliente nuevo y aparece en el POS marcado
   «vino de la web».

Sin contraseñas que olvidar. Mandar el código sí necesita un servicio de pago
(WhatsApp Business API o un SMS peruano); es el único gasto fijo mensual
inevitable de esta parte. Hay que cotizarlo antes de prometer nada.

---

## 9. Permiso del cliente y datos personales (importante)

En Perú los datos de tus clientes están bajo la **Ley 29733**. Tener el
teléfono de alguien porque te compró **no** te autoriza a usarlo para
promociones. Vas a necesitar:

1. **Pedir permiso, y guardarlo.** Una casilla en el POS al crear o editar un
   cliente: «Acepta recibir ofertas por WhatsApp», con fecha. Y que se pueda
   quitar.
2. **Una pantalla de privacidad simple en la web** (qué guardas, para qué, cómo
   te lo pide alguien que quiere salir).
3. **Camino de salida:** «ya no quiero ofertas» en cada mensaje, y que el POS
   lo respete solo.
4. **Mínimo necesario:** el DNI no hace falta para la web; no lo subas a la
   nube salvo que lo exija un comprobante.
5. **Registrar el banco de datos** ante la Autoridad de Protección de Datos
   Personales si vas a hacer marketing con él. Esto hay que consultarlo con un
   contador o abogado, no conmigo.

**Lo bueno:** como la web es solo tuya (§11), en la nube hay clientes tuyos y
de nadie más. Los clientes de las tiendas que te compren el POS se quedan en
la PC de cada una y no son tu problema — siempre que el puente a la nube viaje
apagado, que es justo lo que dice el §11.

---

## 10. Cómo cobra la web (DECIDIDO: QR de BCP)

La web cobra con tu **QR de BCP** (Yape / Plin). Nada de pasarela por ahora.

### Cómo funciona, paso a paso

1. El cliente arma su pedido y llega a «Pagar».
2. La web le muestra **tu QR** y el monto exacto, con el número de pedido.
3. El cliente paga desde su app y **sube la captura** (o escribe el código de
   operación de 6 cifras).
4. El pedido entra al POS, a la pestaña **«Tienda en línea»**, marcado
   **«Pago por confirmar»**, con la captura a la vista.
5. Quien atiende mira la app del banco, ve que el dinero llegó, y pulsa
   **«Pago confirmado»**. Recién ahí se vuelve venta y descuenta stock.
6. Si no llegó: **«Avisar al cliente»** por WhatsApp.

**Por qué el paso 5 es a mano:** BCP no le avisa a un programa cuando alguien
paga con QR; para eso hace falta una cuenta empresa y un convenio con el banco.
Mientras tanto, la persona que atiende confirma. Es un clic y además es tu
defensa contra capturas falsas, que en Perú son el problema número uno de
vender por QR. No programes nada que dé el pedido por pagado solo con la
captura.

### Ventajas de empezar así

- Sin comisión (el piso del §6.2 queda en `costo + 2 %`).
- Sin pagos mensuales de pasarela, sin contratos, sin aprobación de nadie.
- Funciona desde el día uno.

### Lo que hay que saber de SUNAT

Dijiste que todavía no puedes contar con un contador. Te lo pongo derecho y sin
vueltas, porque es tu plata y tu riesgo, no el mío:

- Cobrar por QR **no es ilegal ni irregular**: es un medio de pago como el
  efectivo. Lo que SUNAT mira es que cada venta tenga su comprobante.
- La **nota de venta** que hoy imprime el POS **no es comprobante electrónico**.
  Para la tienda física eso es un tema viejo y conocido tuyo; cobrando por QR
  en la web, cada cobro queda registrado en el banco con fecha y monto, así que
  el rastro es más claro que en el mostrador.
- Yo no voy a construir nada que esconda ventas, y tampoco lo necesitas: el
  diseño de arriba funciona igual declares o no declares. Lo que sí hago es
  **dejar el camino listo**: el pedido web guarda todo lo que una boleta
  electrónica necesita (cliente, DNI si lo hay, productos, IGV separado), de
  modo que el día que tengas contador se prenda con un interruptor, sin
  rehacer nada.
- **Esto no es asesoría tributaria.** Lo de «a veces no alcanza para el IGV» es
  una decisión tuya y tiene consecuencias que solo un contador te puede medir
  (multas, el régimen que te toca, el RUS). Cuando puedas, consúltalo.

### Dónde se guarda el QR

Como la web es solo tuya (§11), el QR es siempre el tuyo. Aun así se guarda en
`tienda_ajustes` de la base, **no dentro del programa**: así lo cambias desde
Configuración el día que cambies de cuenta, sin recompilar nada, y nunca viaja
en el instalador que le vendes a otra tienda.

---

## 11. La web es tuya y de nadie más (DECIDIDO)

**El POS se vende. La web no.** Es solo para tu tienda, conectada solo a tu POS.

Eso simplifica bastante:

- **Sin `tienda_id`** en la base de la nube, sin llaves por tienda, sin
  dominios por cliente. Es una sola tienda y se programa como tal.
- **Sin el problema del §9** de tener datos de clientes ajenos: en la nube solo
  hay clientes tuyos.
- El QR de cobro, el nombre y la dirección salen igual de `tienda_ajustes`,
  pero porque ya estaban ahí, no por la web.

### Pero ojo con esto (importante)

El puente a la nube es código **dentro del POS**, y el POS sí lo vendes. Si ese
módulo viaja compilado en el `.exe` que le entregas a otra tienda, **tu
dirección de internet y tu llave de la nube viajan ahí dentro**. Un `.exe` de
PyInstaller se abre con herramientas gratuitas: cualquiera que te compre el
programa podría sacar esa llave y escribir en la base de tu web — publicar
productos, borrar clientes, lo que sea.

Tres reglas para que eso no pase, decididas desde ahora:

1. **La llave nunca va en el código ni en el instalador.** Va en un archivo
   suelto de tu PC (como `ajustes.json`, que ya está en `.gitignore`), y si no
   existe, el puente simplemente no se enciende.
2. **El puente viaja apagado.** Mismo programa para todos, pero sin llave no
   hace nada y ni siquiera muestra la pestaña «Tienda en línea». La otra tienda
   no se entera de que existe.
3. **La llave de la nube solo puede hacer lo justo:** subir catálogo y bajar
   pedidos. Nada de borrar ni de leer otra cosa. Si algún día se filtra, el
   daño está acotado.

Lo más limpio de todo sería un segundo instalador sin el puente, pero eso es
mantener dos programas: no vale la pena. Con las tres reglas de arriba alcanza.

---

## 12. Fases

**Fase 0 — Preparar el POS (2 a 3 semanas).** Nada visible todavía.
Fotos y descripción de productos, variantes (talla/color), casilla de permiso
del cliente, niveles calculados, piso de precio. Todo esto sirve igual aunque
la web se atrase.

**Fase 1 — Catálogo que se mira (2 semanas).** Web pública: productos, fotos,
precios, buscador, «pedir por WhatsApp». Sin cuentas ni pagos. Ya vende.

**Fase 2 — Pedidos y cobro por QR (3 a 4 semanas).** Carrito, QR de BCP con el
monto, captura del pago, pedido que llega al POS, pestaña «Tienda en línea»,
confirmación del pago a mano, reserva de stock, aviso por WhatsApp.

**Fase 3 — La pestaña de clientes (3 semanas).** Entrada con el celular, su
historial, su nivel, sus precios, sus cuotas, sus envíos.

**Fase 4 — Boleta electrónica (cuando tengas contador).** El interruptor del
§10: los datos ya están guardados desde la Fase 2.

**Fase 5 — Juegos y enganche.** Puntos, ruleta, sorteos, cupones de
cumpleaños, «te falta poco para Oro». Esto es lo más divertido y lo que más
tarde debe venir: sin catálogo y pedidos funcionando, no sirve de nada.

---

## 13. Decisiones

### Ya decididas (12 de diciembre de 2026)

1. **Alcance:** una sola web, la tuya, conectada solo a tu POS. No se vende
   (el POS sí). Sin `tienda_id` ni nada multi-tienda, pero el puente a la nube
   viaja **apagado** en el programa que vendes. (§11)
   **Con qué:** React sobre Next.js en Vercel, Postgres, JSON por HTTPS. (§4)
2. **Cobro:** QR de BCP, con confirmación del pago a mano en el POS. (§10)
3. **Piso del descuento:** `costo + comisión + 2 %`, con casilla «acepto vender
   sin ganancia» por producto. (§6.2)

### Todavía te tocan a ti

4. ¿Qué niveles y qué descuentos máximos? (§6.1 — los números de la tabla son
   de ejemplo)
5. ¿Quién le toma las fotos a la mercadería, y cuándo? (sin esto no hay Fase 1)
6. ¿Cuánto puedes pagar al mes? (dominio ~S/ 50 al año, hosting puede ser
   gratis al inicio, y el código por WhatsApp/SMS del §8 es el único gasto
   fijo real: hay que cotizarlo)
7. ¿Quién atiende los pedidos web, y en qué horario? (alguien tiene que
   confirmar los pagos del §10)
8. ¿Cuántos clientes y productos hay en la base real de `C:\LaFeria`? Para
   dimensionar, dímelo tú; yo no la abro.

---

## 14. Riesgos

| Riesgo | Qué hacemos |
|---|---|
| Vender online lo que ya no hay | Colchón de stock + confirmación a mano (§7) |
| Descuentos que se comen la ganancia | Piso duro, no acumulables, tope mensual (§6) |
| Multa o problema por datos de clientes | Permiso registrado desde la Fase 0 (§9) |
| Número de WhatsApp bloqueado | No automatizar WhatsApp Web; API oficial o SMS |
| Sin internet en la tienda | La base sigue siendo local; solo se atrasa la web |
| Las fotos nunca se toman y la web se queda vacía | Fase 1 no arranca hasta tener 30 productos con foto |
| Se filtran costos o ganancia | A la nube nunca sube costo ni margen (§5) |
| Capturas de pago falsas | Nadie da un pedido por pagado sin mirar la app del banco (§10) |
| Tu llave de la nube dentro del .exe que vendes | La llave va en un archivo de tu PC; el puente viaja apagado (§11) |
| Otra tienda descubre o toca tu web | Sin llave no hay pestaña ni conexión; la llave solo sube catálogo y baja pedidos (§11) |
