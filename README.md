# queso_db2

Proyecto de la última competencia de Base de Datos 2: **inventario de prendas**
de una tienda de ropa, hecho con **Flask**, **Jinja2**, **Bootstrap 5** y
**MongoDB**. Permite registrar, listar, buscar/filtrar, ver, editar y eliminar
prendas. Amplía el repositorio base Python-Flask-MongoDB.

## Videos de presentación

- [HU-20 a HU-22 · Demostración de Edward Mancilla](https://youtu.be/ZH4mnmj7o50) — Registro de entradas y salidas, historial de movimientos y reposición de prendas con Flask y MongoDB Atlas.
- [HU-12 a HU-19 · Demostración del equipo Queso](https://youtu.be/SYLkMLx04xE) — Estados de stock, imágenes, orden del inventario, notificaciones y reportes.

## Requisitos

| Herramienta | Versión recomendada |
|-------------|---------------------|
| Python      | 3.10 o superior     |
| MongoDB Community Server | 6.0 o superior |
| Git         | cualquiera          |

Bootstrap se carga desde un CDN, así que el navegador necesita conexión a
internet para ver los estilos.

## Instalación

1. Clona el repositorio y entra en la carpeta:

   ```bash
   git clone https://github.com/loubcrpompom-cmyk/queso_db2.git
   cd queso_db2
   ```

2. Crea y activa un entorno virtual:

   ```powershell
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   ```bash
   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Instala las dependencias (definidas en `requirements.txt`):

   ```bash
   python -m pip install -r requirements.txt
   ```

## Configuración de MongoDB

La aplicación necesita un servidor MongoDB accesible. Elige una opción:

- **MongoDB instalado en tu equipo**: instala
  [MongoDB Community Server](https://www.mongodb.com/try/download/community)
  y asegúrate de que el servicio esté iniciado (en Windows se inicia solo como
  servicio; en Linux: `sudo systemctl start mongod`).
- **Docker** (sin instalar nada más):

  ```bash
  docker run -d --name mongo-queso -p 27017:27017 -v mongo-queso-data:/data/db mongo:7
  ```

- **MongoDB Atlas** (en la nube): crea un clúster y copia su cadena de conexión
  en `MONGO_URI`.

Por defecto se usa `mongodb://localhost:27017/`, la base `queso_db2` y la
colección `products`; **no hay que crearlas**, MongoDB las crea al guardar la
primera prenda. Para usar otro servidor o base, copia `.env.example` como
`.env` junto a `app.py` y edita:

```env
MONGO_URI=mongodb://localhost:27017/
MONGO_DB=queso_db2
```

Los datos quedan guardados en MongoDB, por lo que siguen disponibles aunque
reinicies Flask.

## Ejecución

Con MongoDB en marcha y el entorno virtual activo:

```bash
python app.py
```

Abre <http://localhost:4000/products> en el navegador. Si MongoDB no está
disponible, la aplicación muestra un aviso claro en lugar de fallar.

## Rutas del inventario

| Vista | Ruta | Métodos | Plantilla |
|-------|------|---------|-----------|
| Listado y filtros | `/products` | GET | `index.html` |
| Reposición | `/products/restock` | GET | `restock.html` |
| Registro | `/products/new` | GET, POST | `new.html` |
| Ficha de la prenda | `/products/<id>` | GET | `details.html` |
| Historial de movimientos | `/products/<id>/movements` | GET | `movements.html` |
| Edición | `/products/<id>/edit` | GET, POST | `edit.html` |
| Confirmar eliminación | `/products/<id>/delete` | GET, POST | `delete.html` |
| Registrar movimiento | `/products/<id>/movements/new` | GET, POST | `movement.html` |

En la parte superior del listado se muestra un **resumen del inventario**
(prendas registradas, unidades en stock y prendas agotadas). Se calcula con
todas las prendas en cada visita, así que se actualiza solo al registrar,
editar o eliminar.

La ruta `/` redirige al listado. Desde el menú superior y los botones de cada
vista se llega a todas las pantallas sin escribir direcciones.

Filtros del listado (parámetros de la URL): `name`, `category`, `min_price` y
`max_price`.

Orden del listado (parámetro `sort`, se combina con los filtros):
`name_asc` (nombre de A a Z), `price_asc` (precio de menor a mayor) y
`price_desc` (precio de mayor a menor). Ejemplo:
`/products?category=Camisas&sort=price_desc`.

## HU-21 · Historial por prenda

Desde la ficha abre **Historial de movimientos**. El listado muestra primero
los movimientos más recientes con fecha UTC, tipo, motivo, cantidad y saldos.
Los filtros `?type=entrada` y `?type=salida` actúan sobre el arreglo
`movements` de la prenda seleccionada. MongoDB filtra y ordena los resultados
con `$filter` y `$sortArray`. Una prenda anterior a la HU-20 empieza sin historial.

## Estructura del proyecto

```text
queso_db2/
├── app.py               # Punto de entrada: crea la app Flask y registra las rutas
├── routes.py            # Rutas del CRUD (Blueprint "products")
├── product.py           # Lógica de productos: modelo, validaciones y filtros
├── repository.py        # Acceso a datos: consultas a la colección products
├── database.py          # Conexión a MongoDB (lee MONGO_URI y MONGO_DB)
├── requirements.txt     # Dependencias de Python
├── .env.example         # Plantilla de configuración
├── static/
│   ├── css/styles.css   # Estilos propios
│   └── img/prenda-sin-imagen.png  # Imagen por defecto
└── templates/           # Plantillas Jinja2 (todas extienden base.html)
    ├── base.html        # Layout con Bootstrap, menú y breadcrumbs
    ├── index.html       # Listado, búsqueda y filtros
    ├── _summary.html    # Tarjetas del resumen del inventario
    ├── new.html         # Registro
    ├── details.html     # Ficha
    ├── edit.html        # Edición
    ├── delete.html      # Confirmación de eliminación
    ├── product_not_found.html
    └── db_error.html    # MongoDB no disponible
```

## HU-22 · Reposición

Configura el mínimo al registrar o editar una prenda. Si se deja vacío o
la prenda no tiene este campo, se usan 5 unidades. El valor 0 desactiva
la reposición para esa prenda. El indicador general de stock bajo de HU-12
se mantiene independiente del mínimo personalizado.

Abre **Reposición** en el menú. MongoDB compara el stock con el mínimo
de cada prenda y ordena los faltantes de mayor a menor. Al alcanzar el
mínimo, la prenda desaparece de la próxima consulta sin actualizar otra lista.

## Modelo de datos

Cada documento de la colección `products` tiene:

| Campo | Tipo | Regla |
|-------|------|-------|
| `name` | texto | obligatorio |
| `description` | texto | obligatorio |
| `price` | Decimal128 | número mayor a 0 |
| `stock` | entero | 0 o mayor |
| `min_stock` | entero | mínimo de reposición, 5 por defecto |
| `category` | texto | obligatorio |
| `image` | texto | opcional; si se indica debe ser una URL `http`/`https` (si queda vacía se muestra `static/img/prenda-sin-imagen.png`) |

## HU-20 · Entradas y salidas

Al crear una prenda se indica el stock inicial. Después, desde la ficha,
elige **Registrar movimiento**, indica el tipo, la cantidad entera positiva
y un motivo de hasta 250 caracteres. La edición general conserva el saldo.

MongoDB actualiza `stock` y agrega a `movements` el tipo, la cantidad, el
motivo, la fecha UTC y ambos saldos en una operación sobre la prenda.
Si otra operación cambió el saldo durante el registro, se pide revisarlo.
Una salida superior al disponible se rechaza. Al llegar a cero se genera
la notificación de agotado. El historial pertenece a la prenda y se elimina
con ella. Para historiales muy grandes conviene separar los movimientos
en una colección y usar transacciones.

Con MongoDB local activo, ejecuta `python -m unittest discover -s tests -v`.
Las pruebas usan bases temporales en 127.0.0.1 (puerto `TEST_MONGO_PORT`,
por defecto 27017), independientes del archivo `.env`.

## Solución de problemas

- **"No se pudo conectar con MongoDB"**: el servicio no está iniciado o
  `MONGO_URI` es incorrecta. Inícialo y recarga la página.
- **`python` no se reconoce** (Windows): usa `py` en su lugar, por ejemplo
  `py -m venv venv`.
- **Puerto 4000 ocupado**: cambia el valor de `port` al final de `app.py`.
