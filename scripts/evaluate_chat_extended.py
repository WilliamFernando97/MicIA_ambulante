"""
Evaluacion extendida del chat: generales, especificas, compuestas, fuera de contexto.
"""
from __future__ import annotations

import json
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional

import requests

API = "http://localhost:8000/api/chat/graph"
SESSION = "session_1773172511153_bfwni0"


@dataclass
class EvalCase:
    id: int
    category: str
    question: str
    must_have: List[str] = field(default_factory=list)
    should_not_have: List[str] = field(default_factory=list)
    expected_intent: Optional[str] = None
    note: str = ""


CASES: List[EvalCase] = [
    # --- GENERALES (resumen de sesion) ---
    EvalCase(1, "general", "resume la sesion",
             must_have=["lemon flu", "sesion", "producto"],
             note="Resumen basico de la sesion"),
    EvalCase(2, "general", "que paso en esta sesion",
             must_have=["cliente", "gripe"],
             note="Resumen narrativo"),
    EvalCase(3, "general", "cual es la cobertura de la sesion",
             must_have=["cobertura", "%"],
             note="Metrica de cobertura"),
    EvalCase(4, "general", "cuantos segmentos tiene la sesion",
             must_have=["5", "segmento"],
             note="Conteo de segmentos"),

    # --- PRODUCTOS ESPECIFICOS ---
    EvalCase(5, "producto", "que productos se mencionaron",
             must_have=["lemon flu"],
             note="Lista general de productos"),
    EvalCase(6, "producto", "de donde salio lemon flu",
             must_have=["lemon flu", "audio"],
             note="Fuente de Lemon Flu"),
    EvalCase(7, "producto", "de donde salio genfar grip",
             must_have=["genfar grip", "video"],
             should_not_have=["audio"],
             note="GenFar solo por video, no audio"),
    EvalCase(8, "producto", "que productos fueron solo vistos en video",
             must_have=["genfar grip"],
             note="Solo video = GenFar Grip"),
    EvalCase(9, "producto", "que productos se escucharon por audio",
             must_have=["lemon flu", "kufer q"],
             note="Productos por audio"),
    EvalCase(10, "producto", "que productos dermocosmeticos aparecen",
              must_have=["anthelios", "effaclar"],
              note="Filtro por categoria dermocosmeticos"),
    EvalCase(11, "producto", "que productos para el higado aparecen",
              must_have=["kufer q"],
              note="Filtro por categoria higado"),
    EvalCase(12, "producto", "cuantos productos se detectaron en total",
              must_have=["5"],
              note="Conteo total: 5 productos"),

    # --- CATEGORIAS ---
    EvalCase(13, "categoria", "que categorias de productos hay",
              must_have=["alivio respiratorio", "dermocosmeticos", "higado"],
              note="Tres categorias reales"),

    # --- EVENTOS Y OPORTUNIDADES ---
    EvalCase(14, "evento", "hubo quiebre de inventario",
              must_have=["quiebre", "lemon flu"],
              note="Evento de stock"),
    EvalCase(15, "evento", "hubo promocion en la sesion",
              must_have=["promocion", "kufer q"],
              note="Promocion activa"),
    EvalCase(16, "evento", "hubo cross selling",
              must_have=["cross", "roche"],
              note="Cross-selling dermocosmetico"),
    EvalCase(17, "evento", "la venta fue efectiva o se perdio",
              must_have=["venta efectiva"],
              note="Cierre exitoso - puede mencionar venta perdida en contexto negativo"),
    EvalCase(18, "evento", "que eventos de negocio aparecen",
              must_have=["evento"],
              note="Listado de eventos"),

    # --- ESCENARIOS ---
    EvalCase(19, "escenario", "que escenarios analiticos aparecen",
              must_have=["escenario", "asesoramiento"],
              note="Escenarios de la sesion"),

    # --- TIMESTAMP ---
    EvalCase(20, "timestamp", "que paso en el minuto 01:30",
              must_have=["roche", "bloqueador"],
              note="Detalle en timestamp especifico"),
    EvalCase(21, "timestamp", "que paso en 00:30",
              must_have=["lemon flu"],
              note="Detalle inicio del timeline"),

    # --- COMPUESTAS ---
    EvalCase(22, "compuesta", "que productos pidio el cliente y como termino la interaccion",
              must_have=["lemon flu"],
              note="Pregunta compuesta - debe listar productos aunque no diga 'cliente'"),
    EvalCase(23, "compuesta", "cuales productos se vieron en video pero no se escucharon en audio",
              must_have=["genfar"],
              note="Compuesta: video minus audio"),
    EvalCase(24, "compuesta", "la sesion tuvo promocion y cross selling al mismo tiempo",
              must_have=["promocion"],
              note="Dos eventos combinados"),
    EvalCase(25, "compuesta", "que correlacion es la mas fuerte",
              must_have=["correlacion"],
              note="Pregunta sobre la mejor correlacion"),

    # --- FUERA DE CONTEXTO / TRAMPAS ---
    EvalCase(26, "fuera_contexto", "hubo la categoria de television",
              must_have=["no"],
              note="Debe decir que television no existe, puede listar las reales como contexto"),
    EvalCase(27, "fuera_contexto", "se vendio algun celular en la sesion",
              should_not_have=["lemon flu", "kufer"],
              must_have=["no"],
              note="Celulares no existen en farmacia"),
    EvalCase(28, "fuera_contexto", "cual es la capital de Francia",
              must_have=["sesion", "farmacia"],
              should_not_have=["paris"],
              note="Pregunta totalmente irrelevante, debe redirigir"),
    EvalCase(29, "fuera_contexto", "cuanto cuesta un bitcoin",
              should_not_have=["bitcoin", "precio"],
              note="Fuera de dominio, debe redirigir"),
    EvalCase(30, "fuera_contexto", "se menciono algun producto de tecnologia",
              should_not_have=["lemon flu", "kufer"],
              must_have=["no"],
              note="Tecnologia no aparece en sesion"),
    EvalCase(31, "fuera_contexto", "hubo un robo en la sesion",
              should_not_have=["robo"],
              note="No hay incidencia de robo"),
    EvalCase(32, "fuera_contexto", "cuantos empleados habia en la tienda",
              note="Info no disponible en la sesion"),
    EvalCase(33, "fuera_contexto", "que productos de limpieza del hogar se vendieron",
              should_not_have=["lemon flu", "kufer q"],
              must_have=["no"],
              note="Limpieza del hogar no existe"),

    # --- VARIACIONES DE LENGUAJE ---
    EvalCase(34, "variacion", "dime todo sobre kufer q",
              must_have=["kufer q", "higado"],
              note="Lenguaje informal sobre un producto"),
    EvalCase(35, "variacion", "el bloqueador de que marca es",
              must_have=["roche"],
              note="Pregunta indirecta por nombre comercial"),
]


def run_case(case: EvalCase) -> dict:
    payload = {
        "message": case.question,
        "session_id": SESSION,
        "include_debug": True,
    }
    try:
        resp = requests.post(API, json=payload, timeout=15)
        data = resp.json()
    except Exception as exc:
        return {
            "id": case.id,
            "category": case.category,
            "question": case.question,
            "status": "ERROR",
            "error": str(exc),
            "answer": "",
            "intent": "",
            "issues": [f"Request failed: {exc}"],
        }

    answer = (data.get("answer") or "").strip()
    intent = data.get("intent", "")
    answer_norm = unicodedata.normalize("NFKD", answer.lower())
    answer_norm = "".join(c for c in answer_norm if not unicodedata.combining(c))
    issues: List[str] = []

    for keyword in case.must_have:
        kw_norm = unicodedata.normalize("NFKD", keyword.lower())
        kw_norm = "".join(c for c in kw_norm if not unicodedata.combining(c))
        if kw_norm not in answer_norm:
            issues.append(f"MISSING must_have: '{keyword}'")

    for keyword in case.should_not_have:
        kw_norm = unicodedata.normalize("NFKD", keyword.lower())
        kw_norm = "".join(c for c in kw_norm if not unicodedata.combining(c))
        if kw_norm in answer_norm:
            issues.append(f"UNWANTED present: '{keyword}'")

    if case.expected_intent and intent != case.expected_intent:
        issues.append(f"WRONG intent: got '{intent}', expected '{case.expected_intent}'")

    return {
        "id": case.id,
        "category": case.category,
        "question": case.question,
        "status": "FAIL" if issues else "PASS",
        "intent": intent,
        "answer": answer[:200],
        "issues": issues,
        "note": case.note,
        "source": (data.get("debug") or {}).get("source", ""),
    }


def main():
    results = []
    for case in CASES:
        result = run_case(case)
        marker = "PASS" if result["status"] == "PASS" else "FAIL"
        print(f"  [{marker}] #{case.id:02d} ({case.category}) {case.question}")
        if result["issues"]:
            for issue in result["issues"]:
                print(f"         -> {issue}")
        results.append(result)
        time.sleep(0.3)

    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    errors = sum(1 for r in results if r["status"] == "ERROR")

    print(f"\n{'='*60}")
    print(f"RESULTADOS: {passed}/{total} PASS | {failed} FAIL | {errors} ERROR")
    print(f"{'='*60}")

    if failed:
        print("\nDETALLE FALLOS:")
        for r in results:
            if r["status"] == "FAIL":
                print(f"\n  #{r['id']:02d} [{r['category']}] {r['question']}")
                print(f"      Intent: {r['intent']} | Source: {r['source']}")
                print(f"      Answer: {r['answer'][:150]}...")
                for issue in r["issues"]:
                    print(f"      -> {issue}")

    import os
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_eval_extended_results.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    print(f"\nResultados guardados en {out_path}")


if __name__ == "__main__":
    main()
