import json
from dataclasses import dataclass
from typing import List

import requests


API_URL = "http://localhost:8000/api/chat/graph"
SESSION_ID = "session_1773172511153_bfwni0"


@dataclass
class EvalCase:
    question: str
    must_have: List[str]
    should_not_have: List[str]
    note: str


CASES = [
    EvalCase(
        question="que categorias de productos fueron mencionadas",
        must_have=["ALIVIO RESPIRATORIO", "CUIDADO DEL HIGADO", "DERMOCOSMETICOS"],
        should_not_have=[],
        note="Debe responder categorías, no solo nombres de productos.",
    ),
    EvalCase(
        question="que productos se mencionaron en esta sesion",
        must_have=["Lemon Flu", "Kufer Q", "La Roche-Posay Anthelios", "La Roche-Posay Effaclar Mat"],
        should_not_have=[],
        note="Debe listar productos principales de la historia.",
    ),
    EvalCase(
        question="que producto alternativo se ofrecio por falta de stock",
        must_have=["Lemon Flu", "alternativa"],
        should_not_have=[],
        note="Debe identificar la resolución del incidente.",
    ),
    EvalCase(
        question="hubo quiebre de inventario",
        must_have=["stock", "Lemon Flu"],
        should_not_have=[],
        note="Debe reconocer el evento de quiebre de inventario.",
    ),
    EvalCase(
        question="hubo promocion en la sesion",
        must_have=["promoción", "Kufer Q"],
        should_not_have=[],
        note="Debe reconocer promoción mencionada.",
    ),
    EvalCase(
        question="hubo cross selling",
        must_have=["cross", "Anthelios", "Effaclar"],
        should_not_have=[],
        note="Debe reconocer venta complementaria dermocosmética.",
    ),
    EvalCase(
        question="la venta fue efectiva o se perdio",
        must_have=["venta efectiva"],
        should_not_have=[],
        note="Debe clasificar correctamente el cierre comercial.",
    ),
    EvalCase(
        question="que paso con la gripe al inicio",
        must_have=["gripe", "Lemon Flu"],
        should_not_have=[],
        note="Debe resumir inicio y resolución del dolor principal.",
    ),
    EvalCase(
        question="que paso en el minuto 01:30",
        must_have=["01:24", "01:52", "La Roche-Posay Anthelios", "La Roche-Posay Effaclar Mat"],
        should_not_have=[],
        note="Debe ubicar el segmento dermocosmético real persistido en la sesión.",
    ),
    EvalCase(
        question="que escenarios analiticos aparecen",
        must_have=["Consultas y Asesoramiento", "Disponibilidad y Busqueda", "Procesamiento de Pagos"],
        should_not_have=[],
        note="Debe listar escenarios reales persistidos.",
    ),
    EvalCase(
        question="que eventos de negocio aparecen",
        must_have=["Alternativa ofrecida", "Quiebre de inventario", "Promoción mencionada", "Venta efectiva"],
        should_not_have=[],
        note="Debe listar eventos de negocio, no un resumen genérico.",
    ),
    EvalCase(
        question="que productos fueron solo vistos en video",
        must_have=["GenFar Grip"],
        should_not_have=[],
        note="Debe diferenciar evidencia visual sin mención de audio.",
    ),
    EvalCase(
        question="que productos se escucharon por audio",
        must_have=["Lemon Flu", "Kufer Q", "Anthelios", "Effaclar"],
        should_not_have=[],
        note="Debe recuperar productos mencionados en audio.",
    ),
    EvalCase(
        question="de donde salio lemon flu",
        must_have=["audio", "video", "correlación"],
        should_not_have=[],
        note="Debe responder la fuente/provenance del producto.",
    ),
    EvalCase(
        question="de donde salio genfar grip",
        must_have=["video"],
        should_not_have=[],
        note="Debe responder que entra por video/contexto visual.",
    ),
    EvalCase(
        question="que productos dermocosmeticos aparecen",
        must_have=["Anthelios", "Effaclar", "DERMOCOSMETICOS"],
        should_not_have=[],
        note="Debe filtrar por categoría.",
    ),
    EvalCase(
        question="que productos para el higado aparecen",
        must_have=["Kufer Q", "CUIDADO DEL HIGADO"],
        should_not_have=[],
        note="Debe conectar producto con categoría.",
    ),
    EvalCase(
        question="el cliente compro cuatro productos",
        must_have=["cuatro productos", "venta efectiva"],
        should_not_have=[],
        note="Debe reconocer el cierre del caso curado.",
    ),
    EvalCase(
        question="que producto estaba defectuoso",
        must_have=["defectuoso", "no hay stock"],
        should_not_have=[],
        note="Hoy no existe el nombre exacto del producto defectuoso, pero sí la incidencia.",
    ),
    EvalCase(
        question="que productos aparecen en el cierre comercial",
        must_have=["Anthelios", "Effaclar"],
        should_not_have=[],
        note="Debe identificar el segmento final.",
    ),
]


def evaluate_case(case: EvalCase) -> dict:
    response = requests.post(
        API_URL,
        json={
            "message": case.question,
            "session_id": SESSION_ID,
            "include_debug": True,
        },
        timeout=30,
    )
    payload = response.json()
    answer = payload.get("answer", "")
    normalized = answer.lower()

    missing = [item for item in case.must_have if item.lower() not in normalized]
    forbidden = [item for item in case.should_not_have if item.lower() in normalized]
    ok = response.status_code == 200 and not missing and not forbidden

    return {
        "ok": ok,
        "status_code": response.status_code,
        "question": case.question,
        "intent": payload.get("intent"),
        "missing": missing,
        "forbidden": forbidden,
        "note": case.note,
        "answer": answer,
    }


def main() -> None:
    results = [evaluate_case(case) for case in CASES]
    passed = sum(1 for item in results if item["ok"])
    total = len(results)

    print("=" * 80)
    print(f"Evaluacion chat ground truth | session_id={SESSION_ID}")
    print(f"Aciertos: {passed}/{total}")
    print("=" * 80)

    for index, item in enumerate(results, start=1):
        status = "OK" if item["ok"] else "FAIL"
        print(f"[{index:02d}] {status} | intent={item['intent']} | {item['question']}")
        if item["missing"]:
            print(f"     missing: {', '.join(item['missing'])}")
        if item["forbidden"]:
            print(f"     forbidden: {', '.join(item['forbidden'])}")
        print(f"     note: {item['note']}")
        print(f"     answer: {item['answer']}")

    print("=" * 80)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
