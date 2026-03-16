"""Quick diagnostic for Gemini API connectivity."""
import time, sys, os

print("=== GEMINI API DIAGNOSTIC ===", flush=True)

import google.generativeai as genai

key = os.getenv("GEMINI_API_KEY", "")
model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
print(f"API Key present: {bool(key)} (len={len(key)})", flush=True)
print(f"Model: {model_name}", flush=True)

genai.configure(api_key=key)

# Test 1: List models (no generation, just API auth)
print("\n--- Test 1: List models (auth check) ---", flush=True)
start = time.time()
try:
    models = [m.name for m in genai.list_models() if "gemini" in m.name.lower()]
    elapsed = time.time() - start
    print(f"OK ({elapsed:.1f}s): Found {len(models)} models", flush=True)
    for m in models[:5]:
        print(f"  - {m}", flush=True)
except Exception as e:
    elapsed = time.time() - start
    print(f"FAIL ({elapsed:.1f}s): {type(e).__name__}: {e}", flush=True)

# Test 2: Simple text generation with timeout
print("\n--- Test 2: Text generation (timeout=15s) ---", flush=True)
model = genai.GenerativeModel(model_name)
start = time.time()
try:
    resp = model.generate_content(
        "Responde solo: OK",
        generation_config={"max_output_tokens": 10},
        request_options={"timeout": 15},
    )
    elapsed = time.time() - start
    print(f"OK ({elapsed:.1f}s): {repr(resp.text)}", flush=True)
except Exception as e:
    elapsed = time.time() - start
    print(f"FAIL ({elapsed:.1f}s): {type(e).__name__}: {e}", flush=True)

# Test 3: Image analysis (simulating what the pipeline does)
print("\n--- Test 3: Image analysis (timeout=30s) ---", flush=True)
test_frames_dir = "/tmp/frames"
test_image = None
for root, dirs, files in os.walk(test_frames_dir):
    for f in files:
        if f.endswith(".jpg"):
            test_image = os.path.join(root, f)
            break
    if test_image:
        break

if test_image:
    print(f"Using test image: {test_image}", flush=True)
    from PIL import Image
    img = Image.open(test_image)
    start = time.time()
    try:
        resp = model.generate_content(
            ["Describe briefly what you see.", img],
            generation_config={"max_output_tokens": 100},
            request_options={"timeout": 30},
        )
        elapsed = time.time() - start
        print(f"OK ({elapsed:.1f}s): {repr(resp.text[:200])}", flush=True)
    except Exception as e:
        elapsed = time.time() - start
        print(f"FAIL ({elapsed:.1f}s): {type(e).__name__}: {e}", flush=True)
else:
    print("SKIP: No test images found in /tmp/frames", flush=True)

print("\n=== DIAGNOSTIC COMPLETE ===", flush=True)
