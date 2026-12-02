# queso_db2
proyecto ultima competencia base de datos 2

## Ejecutar el inventario

Con MongoDB local en ejecución, instala las dependencias y ejecuta Flask:

```powershell
python -m pip install -r requirements.txt
python app.py
```

Abre http://localhost:4000/products. La aplicación usa la base `queso_db2`
y la colección `products`. Para usar otro servidor o base, configura
`MONGO_URI` y `MONGO_DB` en un archivo `.env` junto a `app.py`.
