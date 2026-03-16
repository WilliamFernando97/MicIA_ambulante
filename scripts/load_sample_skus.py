#!/usr/bin/env python3
"""
Script para Cargar SKUs de Ejemplo a Milvus

Este script carga productos de farmacia de ejemplo a la base de datos vectorial.

Modos de operación:
1. --from-yaml: Cargar desde archivo YAML de configuración
2. --from-images: Cargar desde carpeta de imágenes
3. --generate-synthetic: Generar embeddings sintéticos para pruebas

Uso:
    python scripts/load_sample_skus.py --from-yaml config/productos_farmacia.yaml
    python scripts/load_sample_skus.py --from-images ./data/productos/
    python scripts/load_sample_skus.py --generate-synthetic --count 100
    
Variables de entorno:
    MILVUS_HOST: Host de Milvus (default: localhost)
    MILVUS_PORT: Puerto de Milvus (default: 19530)
    MILVUS_COLLECTION: Nombre de colección (default: productos_farmacia)
"""

import os
import sys
import argparse
import logging
import json
import random
from typing import Dict, Any, List, Optional
from pathlib import Path

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Fix encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Configuración
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = int(os.getenv("MILVUS_PORT", "19530"))
MILVUS_COLLECTION = os.getenv("MILVUS_COLLECTION", "productos_farmacia")

# Dimensión del embedding CLIP
EMBEDDING_DIM = 512


# ============================================================================
# PRODUCTOS DE EJEMPLO PARA FARMACIA
# ============================================================================

SAMPLE_PRODUCTS = [
    # Medicamentos
    {
        "sku": "MED-001",
        "nombre": "Paracetamol 500mg - Caja 20 tabletas",
        "categoria": "Medicamentos",
        "subcategoria": "Analgésicos",
        "marca": "Genfar",
        "precio": 3.50,
        "descripcion": "Analgésico y antipirético para dolor y fiebre"
    },
    {
        "sku": "MED-002",
        "nombre": "Ibuprofeno 400mg - Caja 10 tabletas",
        "categoria": "Medicamentos",
        "subcategoria": "Antiinflamatorios",
        "marca": "MK",
        "precio": 4.25,
        "descripcion": "Antiinflamatorio no esteroideo para dolor e inflamación"
    },
    {
        "sku": "MED-003",
        "nombre": "Omeprazol 20mg - Caja 14 cápsulas",
        "categoria": "Medicamentos",
        "subcategoria": "Gastrointestinales",
        "marca": "Genfar",
        "precio": 5.80,
        "descripcion": "Inhibidor de bomba de protones para acidez gástrica"
    },
    {
        "sku": "MED-004",
        "nombre": "Loratadina 10mg - Caja 10 tabletas",
        "categoria": "Medicamentos",
        "subcategoria": "Antihistamínicos",
        "marca": "Bayer",
        "precio": 6.50,
        "descripcion": "Antihistamínico para alergias"
    },
    {
        "sku": "MED-005",
        "nombre": "Amoxicilina 500mg - Caja 21 cápsulas",
        "categoria": "Medicamentos",
        "subcategoria": "Antibióticos",
        "marca": "Genfar",
        "precio": 8.90,
        "descripcion": "Antibiótico de amplio espectro"
    },
    
    # Cuidado Personal
    {
        "sku": "CP-001",
        "nombre": "Crema Dental Colgate Triple Acción 75ml",
        "categoria": "Cuidado Personal",
        "subcategoria": "Higiene Bucal",
        "marca": "Colgate",
        "precio": 2.80,
        "descripcion": "Pasta dental con triple acción anticaries"
    },
    {
        "sku": "CP-002",
        "nombre": "Jabón Dove Original 90g",
        "categoria": "Cuidado Personal",
        "subcategoria": "Jabones",
        "marca": "Dove",
        "precio": 1.95,
        "descripcion": "Jabón hidratante con 1/4 de crema humectante"
    },
    {
        "sku": "CP-003",
        "nombre": "Shampoo Head & Shoulders 375ml",
        "categoria": "Cuidado Personal",
        "subcategoria": "Cuidado Capilar",
        "marca": "Head & Shoulders",
        "precio": 7.50,
        "descripcion": "Shampoo anticaspa"
    },
    {
        "sku": "CP-004",
        "nombre": "Desodorante Rexona Men 150ml",
        "categoria": "Cuidado Personal",
        "subcategoria": "Desodorantes",
        "marca": "Rexona",
        "precio": 4.80,
        "descripcion": "Desodorante aerosol 48 horas protección"
    },
    
    # Vitaminas y Suplementos
    {
        "sku": "VIT-001",
        "nombre": "Vitamina C 1000mg - Frasco 30 tabletas",
        "categoria": "Vitaminas",
        "subcategoria": "Vitaminas",
        "marca": "Centrum",
        "precio": 12.90,
        "descripcion": "Suplemento de vitamina C para sistema inmune"
    },
    {
        "sku": "VIT-002",
        "nombre": "Complejo B - Frasco 60 cápsulas",
        "categoria": "Vitaminas",
        "subcategoria": "Vitaminas",
        "marca": "Nature Made",
        "precio": 15.50,
        "descripcion": "Complejo vitamínico B para energía"
    },
    {
        "sku": "VIT-003",
        "nombre": "Omega 3 Fish Oil - Frasco 90 cápsulas",
        "categoria": "Vitaminas",
        "subcategoria": "Suplementos",
        "marca": "Nature Made",
        "precio": 18.90,
        "descripcion": "Aceite de pescado omega 3 para salud cardiovascular"
    },
    
    # Bebés y Niños
    {
        "sku": "BB-001",
        "nombre": "Pañales Huggies Talla M - Paquete 40 unidades",
        "categoria": "Bebés",
        "subcategoria": "Pañales",
        "marca": "Huggies",
        "precio": 14.50,
        "descripcion": "Pañales desechables para bebés 6-11 kg"
    },
    {
        "sku": "BB-002",
        "nombre": "Leche Similac 1 - Lata 400g",
        "categoria": "Bebés",
        "subcategoria": "Fórmulas",
        "marca": "Similac",
        "precio": 16.80,
        "descripcion": "Fórmula infantil 0-6 meses"
    },
    {
        "sku": "BB-003",
        "nombre": "Toallitas Húmedas Huggies - Paquete 80 unidades",
        "categoria": "Bebés",
        "subcategoria": "Toallitas",
        "marca": "Huggies",
        "precio": 4.20,
        "descripcion": "Toallitas húmedas para bebés"
    },
    
    # Primeros Auxilios
    {
        "sku": "PA-001",
        "nombre": "Alcohol Antiséptico 70% - Frasco 250ml",
        "categoria": "Primeros Auxilios",
        "subcategoria": "Antisépticos",
        "marca": "JGB",
        "precio": 2.50,
        "descripcion": "Alcohol para desinfección"
    },
    {
        "sku": "PA-002",
        "nombre": "Curitas Adhesivas - Caja 100 unidades",
        "categoria": "Primeros Auxilios",
        "subcategoria": "Vendajes",
        "marca": "Curaplast",
        "precio": 3.80,
        "descripcion": "Banditas adhesivas surtidas"
    },
    {
        "sku": "PA-003",
        "nombre": "Algodón - Paquete 100g",
        "categoria": "Primeros Auxilios",
        "subcategoria": "Algodón",
        "marca": "JGB",
        "precio": 1.90,
        "descripcion": "Algodón absorbente para uso médico"
    },
    {
        "sku": "PA-004",
        "nombre": "Termómetro Digital",
        "categoria": "Primeros Auxilios",
        "subcategoria": "Instrumentos",
        "marca": "Omron",
        "precio": 8.50,
        "descripcion": "Termómetro digital de medición rápida"
    },
    
    # Cosméticos
    {
        "sku": "COS-001",
        "nombre": "Protector Solar SPF 50 - Frasco 120ml",
        "categoria": "Cosméticos",
        "subcategoria": "Protección Solar",
        "marca": "Eucerin",
        "precio": 22.90,
        "descripcion": "Protector solar alto factor"
    },
    {
        "sku": "COS-002",
        "nombre": "Crema Hidratante Nivea 200ml",
        "categoria": "Cosméticos",
        "subcategoria": "Cremas",
        "marca": "Nivea",
        "precio": 9.50,
        "descripcion": "Crema hidratante corporal"
    },
]


def generate_synthetic_embedding() -> List[float]:
    """Generar embedding sintético para pruebas."""
    import numpy as np
    
    # Generar vector aleatorio y normalizar
    vec = np.random.randn(EMBEDDING_DIM).astype(np.float32)
    vec = vec / np.linalg.norm(vec)
    
    return vec.tolist()


def connect_to_milvus() -> bool:
    """Conectar a Milvus."""
    try:
        from pymilvus import connections, utility
        
        logger.info(f"Conectando a Milvus en {MILVUS_HOST}:{MILVUS_PORT}...")
        connections.connect(
            alias="default",
            host=MILVUS_HOST,
            port=MILVUS_PORT,
        )
        
        # Verificar que la colección existe
        if not utility.has_collection(MILVUS_COLLECTION):
            logger.error(f"[ERROR] Colección '{MILVUS_COLLECTION}' no existe")
            logger.error("Ejecutar primero: python scripts/init_milvus_collection.py")
            return False
        
        logger.info("[OK] Conectado a Milvus")
        return True
        
    except ImportError:
        logger.error("[ERROR] pymilvus no instalado")
        return False
    except Exception as e:
        logger.error(f"[ERROR] No se pudo conectar a Milvus: {e}")
        return False


def load_collection():
    """Cargar colección en memoria."""
    from pymilvus import Collection
    collection = Collection(MILVUS_COLLECTION)
    collection.load()
    return collection


def insert_products(products: List[Dict[str, Any]], use_clip: bool = False) -> int:
    """
    Insertar productos en Milvus.
    
    Args:
        products: Lista de productos a insertar
        use_clip: Si True, genera embeddings con CLIP; si False, usa sintéticos
        
    Returns:
        Número de productos insertados
    """
    from pymilvus import Collection
    
    collection = Collection(MILVUS_COLLECTION)
    
    # Preparar datos en columnas
    skus = []
    nombres = []
    categorias = []
    subcategorias = []
    marcas = []
    precios = []
    descripciones = []
    embeddings = []
    
    clip_service = None
    if use_clip:
        try:
            # Agregar path al PYTHONPATH
            sys.path.insert(0, str(Path(__file__).parent.parent / "pipeline-service"))
            from app.services.clip_service import get_clip_service
            clip_service = get_clip_service()
            logger.info("[OK] CLIP service cargado")
        except Exception as e:
            logger.warning(f"[WARN] No se pudo cargar CLIP: {e}")
            logger.warning("Usando embeddings sintéticos")
    
    for p in products:
        # Generar embedding
        if clip_service and p.get("image_path"):
            emb = clip_service.get_image_embedding(p["image_path"])
            if not emb:
                emb = generate_synthetic_embedding()
        elif clip_service:
            # Usar texto del producto para generar embedding
            text = f"{p['nombre']} {p.get('descripcion', '')}"
            emb = clip_service.get_text_embedding(text)
            if not emb:
                emb = generate_synthetic_embedding()
        else:
            emb = generate_synthetic_embedding()
        
        skus.append(p.get("sku", ""))
        nombres.append(p.get("nombre", ""))
        categorias.append(p.get("categoria", ""))
        subcategorias.append(p.get("subcategoria", ""))
        marcas.append(p.get("marca", ""))
        precios.append(float(p.get("precio", 0.0)))
        descripciones.append(p.get("descripcion", ""))
        embeddings.append(emb)
    
    # Insertar en batch
    data = [
        skus,
        nombres,
        categorias,
        subcategorias,
        marcas,
        precios,
        descripciones,
        embeddings,
    ]
    
    result = collection.insert(data)
    
    # Flush para persistir
    collection.flush()
    
    return len(result.primary_keys)


def load_from_yaml(yaml_path: str, use_clip: bool = False) -> int:
    """Cargar productos desde archivo YAML."""
    try:
        import yaml
        
        with open(yaml_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        products = data.get("productos", [])
        logger.info(f"Cargando {len(products)} productos desde YAML...")
        
        return insert_products(products, use_clip)
        
    except ImportError:
        logger.error("[ERROR] PyYAML no instalado. Ejecutar: pip install pyyaml")
        return 0
    except Exception as e:
        logger.error(f"Error cargando YAML: {e}")
        return 0


def load_from_images(images_dir: str) -> int:
    """
    Cargar productos desde carpeta de imágenes.
    
    Estructura esperada:
        images_dir/
            categoria1/
                producto1.jpg
                producto2.jpg
            categoria2/
                ...
    """
    try:
        from app.services.clip_service import get_clip_service
        
        clip_service = get_clip_service()
        
        images_path = Path(images_dir)
        products = []
        
        for category_dir in images_path.iterdir():
            if not category_dir.is_dir():
                continue
            
            categoria = category_dir.name
            
            for img_file in category_dir.glob("*.jpg"):
                # Generar embedding
                embedding = clip_service.get_image_embedding(str(img_file))
                
                if embedding:
                    products.append({
                        "sku": f"IMG-{img_file.stem}",
                        "nombre": img_file.stem.replace("_", " ").title(),
                        "categoria": categoria,
                        "subcategoria": "",
                        "marca": "",
                        "precio": 0.0,
                        "descripcion": f"Producto detectado de imagen: {img_file.name}",
                        "embedding": embedding,
                    })
        
        logger.info(f"Cargando {len(products)} productos desde imágenes...")
        return insert_products(products, use_clip=False)  # Ya tienen embedding
        
    except Exception as e:
        logger.error(f"Error cargando imágenes: {e}")
        return 0


def load_sample_products(use_clip: bool = False) -> int:
    """Cargar productos de ejemplo predefinidos."""
    logger.info(f"Cargando {len(SAMPLE_PRODUCTS)} productos de ejemplo...")
    return insert_products(SAMPLE_PRODUCTS, use_clip)


def print_summary():
    """Imprimir resumen de productos cargados."""
    from pymilvus import Collection
    
    collection = Collection(MILVUS_COLLECTION)
    
    print("\n" + "=" * 60)
    print("RESUMEN DE CARGA")
    print("=" * 60)
    print(f"Colección: {MILVUS_COLLECTION}")
    print(f"Total de productos: {collection.num_entities}")
    
    # Mostrar categorías
    print("\nCategorías cargadas:")
    for cat in set(p["categoria"] for p in SAMPLE_PRODUCTS):
        count = sum(1 for p in SAMPLE_PRODUCTS if p["categoria"] == cat)
        print(f"  - {cat}: {count} productos")
    
    print("\n" + "=" * 60)


def main():
    """Función principal."""
    parser = argparse.ArgumentParser(
        description="Cargar SKUs de farmacia a Milvus"
    )
    parser.add_argument(
        "--from-yaml",
        type=str,
        help="Cargar desde archivo YAML"
    )
    parser.add_argument(
        "--from-images",
        type=str,
        help="Cargar desde carpeta de imágenes"
    )
    parser.add_argument(
        "--generate-synthetic",
        action="store_true",
        help="Usar embeddings sintéticos (para pruebas)"
    )
    parser.add_argument(
        "--use-clip",
        action="store_true",
        help="Usar CLIP para generar embeddings reales"
    )
    parser.add_argument(
        "--samples-only",
        action="store_true",
        help="Cargar solo productos de ejemplo predefinidos"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("CARGA DE SKUs A MILVUS")
    print("=" * 60 + "\n")
    
    # 1. Conectar a Milvus
    if not connect_to_milvus():
        sys.exit(1)
    
    # 2. Cargar colección
    try:
        load_collection()
        logger.info("[OK] Colección cargada en memoria")
    except Exception as e:
        logger.error(f"[ERROR] No se pudo cargar colección: {e}")
        sys.exit(1)
    
    # 3. Cargar productos según modo
    inserted = 0
    
    if args.from_yaml:
        inserted = load_from_yaml(args.from_yaml, args.use_clip)
    elif args.from_images:
        inserted = load_from_images(args.from_images)
    else:
        # Por defecto, cargar productos de ejemplo
        inserted = load_sample_products(args.use_clip)
    
    if inserted > 0:
        logger.info(f"[OK] {inserted} productos insertados")
        print_summary()
    else:
        logger.warning("[WARN] No se insertaron productos")
    
    print("\n[OK] Carga completada!")
    print("\nPróximos pasos:")
    print("1. Verificar: python scripts/verify_fase2.py")
    print("2. Probar búsqueda vectorial en el pipeline")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
