"""
Genera embeddings CLIP para los 13 productos de prueba y los guarda
en un JSON que el InMemoryProductMatcher usara como fallback cuando
Milvus no este disponible.

Ejecutar dentro del container pipeline-service:
  docker exec micia_pipeline_service python scripts/load_test_products.py
"""

import json
import os
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PRODUCTS = [
    {"sku": "SKU-GFG-040", "nombre": "GENFAR GRIP SOBRES", "categoria": "ALIVIO RESPIRATORIO", "subcategoria": "ANTIGRIPALES", "marca": "GENFAR", "precio": 0.0, "descripcion": "GenFar Grip en sobres para alivio de gripe, resfriado y malestar general, producto respiratorio de mostrador"},
    {"sku": "SKU-LF-001", "nombre": "LEMON FLU SOBRES", "categoria": "ALIVIO RESPIRATORIO", "subcategoria": "ANTIGRIPALES", "marca": "LEMON FLU", "precio": 0.0, "descripcion": "Lemon Flu en sobres para alivio de gripe, resfriado y sintomas nocturnos, alternativa respiratoria en farmacia"},
    {"sku": "69065", "nombre": "PROT-SOLAR ANTHELIOS UVMUNE 400 FLUIDE INVISIBLE SPF50x50ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "PROTECTORES Y BLOQUEADORES SOLARES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Protector solar Anthelios UVMUNE 400 Fluide Invisible SPF50, filtros UVA UVB, crema facial, marca La Roche Posay"},
    {"sku": "69066", "nombre": "PROT-SOLAR ANTHELIOS UVMUNE 400 C-FLUID SPF50x50ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "PROTECTORES Y BLOQUEADORES SOLARES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Protector solar Anthelios UVMUNE 400 Color Fluid SPF50 con color, filtros UVA UVB, crema facial, marca La Roche Posay"},
    {"sku": "70739", "nombre": "PROT-SOLAR ANTHELIOS UVMUNE 400 F-OIL CONTROL SPF50x50ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "PROTECTORES Y BLOQUEADORES SOLARES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Protector solar Anthelios UVMUNE 400 Oil Control SPF50, control de grasa, bloqueador solar facial, marca La Roche Posay"},
    {"sku": "62097", "nombre": "CREMA EFFACLAR LRPOSAY DUO FPS30x40ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "TRATAMIENTOS FACIALES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Crema Effaclar Duo con FPS30, tratamiento anti-imperfecciones, niacinamida, acido salicilico, cuidado facial piel grasa, marca La Roche Posay"},
    {"sku": "75166", "nombre": "SERUM LRPOSAY MELA B3x30ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "TRATAMIENTOS FACIALES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Serum Mela B3 despigmentante antimanchas, retinol y vitamina B3 niacinamida, tratamiento facial, marca La Roche Posay"},
    {"sku": "75171", "nombre": "CORRECTOR LRPOSAY MELA B3x40ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "TRATAMIENTOS FACIALES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Corrector Mela B3 con proteccion solar, despigmentante antimanchas con FPS, crema facial, marca La Roche Posay"},
    {"sku": "75363", "nombre": "GEL MELA B3 MICRO-PEELING LA ROCHE POSAYx200ML", "categoria": "DERMOCOSMETICOS", "subcategoria": "TRATAMIENTOS FACIALES", "marca": "LA ROCHE POSAY", "precio": 0.0, "descripcion": "Gel Mela B3 Micro-Peeling limpiador exfoliante, despigmentante, tratamiento facial antimanchas, marca La Roche Posay"},
    {"sku": "65768", "nombre": "KUFER-Q CIRRO POL-SOL-ORALx3000/1500/100MGx10", "categoria": "CUIDADO DEL HIGADO", "subcategoria": "TERAPIA HEPATICA", "marca": "KUFER-Q CIRRO", "precio": 0.0, "descripcion": "Kufer-Q Cirro sobres polvo solucion oral, L-ornitina L-aspartato, L-arginina, butirato de calcio, hepatoprotector, cirrosis hepatica, cuidado del higado"},
    {"sku": "07275", "nombre": "KUFER Q-ECV CAPx250/30/20/100MGx20", "categoria": "CUIDADO DEL HIGADO", "subcategoria": "TERAPIA HEPATICA", "marca": "KUFER Q-ECV", "precio": 0.0, "descripcion": "Kufer Q-ECV capsulas, silimarina, coenzima Q10, vitamina C, resveratrol, hepatoprotector, proteccion del higado"},
    {"sku": "07281", "nombre": "KUFER Q-R CAPx170/30MGx30", "categoria": "CUIDADO DEL HIGADO", "subcategoria": "TERAPIA HEPATICA", "marca": "KUFER Q-R", "precio": 0.0, "descripcion": "Kufer Q-R capsulas, silimarina y coenzima Q10, hepatoprotector, regeneracion hepatica, cuidado del higado"},
    {"sku": "06436", "nombre": "ILTUX HCT COM-RECx20/12.5MGx28", "categoria": "SALUD CARDIOVASCULAR", "subcategoria": "ANTAGONISTAS DE ANGIOTENSINA II COMBINADOS", "marca": "ILTUX HCT", "precio": 0.0, "descripcion": "Iltux HCT 20/12.5mg comprimidos recubiertos, olmesartan medoxomilo e hidroclorotiazida, antihipertensivo, presion arterial, salud cardiovascular"},
    {"sku": "06437", "nombre": "ILTUX HCT COM-RECx40/25MGx28", "categoria": "SALUD CARDIOVASCULAR", "subcategoria": "ANTAGONISTAS DE ANGIOTENSINA II COMBINADOS", "marca": "ILTUX HCT", "precio": 0.0, "descripcion": "Iltux HCT 40/25mg comprimidos recubiertos, olmesartan medoxomilo e hidroclorotiazida, antihipertensivo, presion arterial alta, salud cardiovascular"},
    {"sku": "06438", "nombre": "ILTUX HCT COM-RECx40/12.5MGx28", "categoria": "SALUD CARDIOVASCULAR", "subcategoria": "ANTAGONISTAS DE ANGIOTENSINA II COMBINADOS", "marca": "ILTUX HCT", "precio": 0.0, "descripcion": "Iltux HCT 40/12.5mg comprimidos recubiertos, olmesartan medoxomilo e hidroclorotiazida, antihipertensivo, hipertension, salud cardiovascular"},
]

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "config", "productos_embeddings.json")


def main():
    logger.info("=" * 60)
    logger.info("GENERACION DE EMBEDDINGS CLIP PARA PRODUCTOS DE PRUEBA")
    logger.info(f"Productos: {len(PRODUCTS)}")
    logger.info("=" * 60)

    import torch
    from transformers import CLIPProcessor, CLIPModel

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"Dispositivo: {device}")

    model_name = "openai/clip-vit-base-patch32"
    logger.info(f"Cargando modelo {model_name}...")
    model = CLIPModel.from_pretrained(model_name)
    processor = CLIPProcessor.from_pretrained(model_name)
    model = model.to(device)
    model.eval()
    logger.info("Modelo CLIP cargado")

    results = []
    for i, p in enumerate(PRODUCTS):
        text = f"a pharmacy product: {p['descripcion']}"
        inputs = processor(text=[text], return_tensors="pt", padding=True, truncation=True)
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            output = model.get_text_features(**inputs)

        if isinstance(output, torch.Tensor):
            feats = output
        elif hasattr(output, "pooler_output") and output.pooler_output is not None:
            feats = output.pooler_output
        elif hasattr(output, "text_embeds"):
            feats = output.text_embeds
        else:
            feats = output[0]

        feats = feats / feats.norm(dim=-1, keepdim=True)
        emb = feats[0].cpu().numpy().tolist()

        product_with_emb = {**p, "embedding": emb}
        results.append(product_with_emb)
        logger.info(f"  [{i+1}/{len(PRODUCTS)}] SKU={p['sku']} | {p['nombre'][:55]}... OK")

    out = os.path.abspath(OUTPUT_PATH)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"products": results, "embedding_dim": 512, "model": model_name}, f, ensure_ascii=False)

    logger.info(f"\nGuardado en: {out}")
    logger.info(f"Productos con embeddings: {len(results)}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
