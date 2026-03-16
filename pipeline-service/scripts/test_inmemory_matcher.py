"""
Tests the InMemoryProductMatcher fallback using the same CLIP model
the pipeline uses. Simulates what product_match_node does.
"""
import sys, os
sys.path.insert(0, "/app")

os.environ["MILVUS_HOST"] = "milvus_does_not_exist"

from app.services.milvus_client import get_milvus_client, close_milvus_client

close_milvus_client()
client = get_milvus_client()

print(f"\nClient type: {type(client).__name__}")
print(f"Connected: {client.is_connected()}")
print(f"Stats: {client.get_collection_stats()}")

import torch
from transformers import CLIPProcessor, CLIPModel

model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
model.eval()

test_queries = [
    "protector solar bloqueador SPF50 La Roche Posay Anthelios sunscreen bottle",
    "Effaclar crema tratamiento facial acne skin cream tube",
    "Mela B3 serum despigmentante antimanchas facial serum bottle",
    "Kufer Q Cirro hepatoprotector higado sobres medicine box",
    "Iltux HCT olmesartan hidroclorotiazida antihipertensivo medicine box pills",
    "bottle of water plastic",
    "keyboard computer electronics",
]

for query in test_queries:
    text = f"a pharmacy product: {query}"
    inputs = processor(text=[text], return_tensors="pt", padding=True, truncation=True)
    with torch.no_grad():
        output = model.get_text_features(**inputs)
    if isinstance(output, torch.Tensor):
        feats = output
    elif hasattr(output, "pooler_output") and output.pooler_output is not None:
        feats = output.pooler_output
    else:
        feats = output[0]
    feats = feats / feats.norm(dim=-1, keepdim=True)
    emb = feats[0].cpu().numpy().tolist()

    results = client.search_products(embedding=emb, top_k=3, threshold=0.5)
    print(f"\nQuery: '{query[:60]}'")
    if results:
        for i, r in enumerate(results, 1):
            print(f"  #{i} score={r['similarity_score']:.4f} SKU={r['sku']} | {r['nombre'][:50]} | {r['marca']}")
    else:
        print("  (no match above threshold)")
