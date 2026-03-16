"""
Tests para los nodos de fusión

Verifica la fusión de productos audio-video, clasificación de compras
y detección de oportunidades.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import json


# ============================================================================
# TESTS UNITARIOS - PRODUCT FUSION NODE
# ============================================================================

class TestProductFusionNode:
    """Tests para el nodo product_fusion_node"""
    
    @pytest.mark.unit
    def test_product_fusion_node_with_both_sources(
        self,
        sample_initial_state,
        sample_audio_analysis,
        sample_video_analysis,
        mock_llm_client,
    ):
        """Test: Fusiona productos de audio y video"""
        from graph.nodes.fusion_nodes import product_fusion_node
        
        # Configurar respuesta del LLM
        fusion_response = {
            "productos_fusionados": [
                {
                    "nombre": "Paracetamol 500mg",
                    "fuente": "ambos",
                    "tipo_compra": "solicitado_verbalmente",
                },
                {
                    "nombre": "Agua Mineral",
                    "fuente": "solo_video",
                    "tipo_compra": "compra_impulsiva",
                },
            ],
            "metricas": {
                "total_productos": 2,
                "solicitados_verbalmente": 1,
                "compras_impulsivas": 1,
                "solo_audio": 0,
            },
        }
        
        mock_llm_client.chat.completions.create.return_value.choices[0].message.tool_calls = [
            MagicMock(function=MagicMock(arguments=json.dumps(fusion_response)))
        ]
        
        state = {
            **sample_initial_state,
            "audio_analysis": sample_audio_analysis,
            "video_analysis": sample_video_analysis,
        }
        
        with patch("graph.nodes.fusion_nodes.llm_client", mock_llm_client):
            result = product_fusion_node(state)
        
        assert "fused_products" in result
        assert "fusion_metrics" in result
        assert len(result["fused_products"]) == 2
    
    @pytest.mark.unit
    def test_product_fusion_node_only_audio(
        self, sample_initial_state, sample_audio_analysis
    ):
        """Test: Clasifica como solo_audio cuando no hay video"""
        from graph.nodes.fusion_nodes import product_fusion_node
        
        state = {
            **sample_initial_state,
            "audio_analysis": sample_audio_analysis,
            "video_analysis": {},
        }
        
        result = product_fusion_node(state)
        
        assert "fused_products" in result
        # Todos deben ser solo_audio
        for product in result["fused_products"]:
            assert product["fuente"] == "solo_audio"
    
    @pytest.mark.unit
    def test_product_fusion_node_only_video(
        self, sample_initial_state, sample_video_analysis
    ):
        """Test: Clasifica como compra_impulsiva cuando no hay audio"""
        from graph.nodes.fusion_nodes import product_fusion_node
        
        state = {
            **sample_initial_state,
            "audio_analysis": {},
            "video_analysis": sample_video_analysis,
        }
        
        result = product_fusion_node(state)
        
        assert "fused_products" in result
        # Los tomados por cliente deben ser compra_impulsiva
        for product in result["fused_products"]:
            assert product["fuente"] == "solo_video"
    
    @pytest.mark.unit
    def test_product_fusion_node_no_products(self, sample_initial_state):
        """Test: Maneja estado sin productos"""
        from graph.nodes.fusion_nodes import product_fusion_node
        
        state = {
            **sample_initial_state,
            "audio_analysis": {},
            "video_analysis": {},
        }
        
        result = product_fusion_node(state)
        
        assert result["fused_products"] == []
        assert result["fusion_metrics"]["total_productos"] == 0


# ============================================================================
# TESTS UNITARIOS - PURCHASE CLASSIFIER NODE
# ============================================================================

class TestPurchaseClassifierNode:
    """Tests para el nodo purchase_classifier_node"""
    
    @pytest.mark.unit
    def test_purchase_classifier_node_success(
        self,
        sample_initial_state,
        sample_fused_products,
        sample_conversation,
        sample_video_analysis,
        mock_llm_client,
    ):
        """Test: Clasifica compras correctamente"""
        from graph.nodes.fusion_nodes import purchase_classifier_node
        
        classification_response = {
            "clasificacion_compras": [
                {
                    "producto": "Paracetamol 500mg",
                    "tipo_venta": "venta_directa",
                    "iniciativa": "cliente",
                    "evaluacion_asesor": {
                        "ofrecio_opciones": True,
                        "explico_beneficios": False,
                    },
                },
                {
                    "producto": "Agua Mineral",
                    "tipo_venta": "compra_impulsiva",
                    "iniciativa": "cliente",
                    "evaluacion_asesor": {},
                },
            ],
            "resumen_venta": {
                "tipo_predominante": "venta_directa",
            },
        }
        
        mock_llm_client.chat.completions.create.return_value.choices[0].message.tool_calls = [
            MagicMock(function=MagicMock(arguments=json.dumps(classification_response)))
        ]
        
        state = {
            **sample_initial_state,
            "fused_products": sample_fused_products,
            "conversations": [sample_conversation],
            "video_analysis": sample_video_analysis,
        }
        
        with patch("graph.nodes.fusion_nodes.llm_client", mock_llm_client):
            result = purchase_classifier_node(state)
        
        assert "purchase_classification" in result
        assert len(result["purchase_classification"]) == 2
    
    @pytest.mark.unit
    def test_purchase_classifier_node_no_products(self, sample_initial_state):
        """Test: Maneja estado sin productos"""
        from graph.nodes.fusion_nodes import purchase_classifier_node
        
        state = {
            **sample_initial_state,
            "fused_products": [],
        }
        
        result = purchase_classifier_node(state)
        
        assert result["purchase_classification"] == []


# ============================================================================
# TESTS UNITARIOS - OPPORTUNITY DETECTOR NODE
# ============================================================================

class TestOpportunityDetectorNode:
    """Tests para el nodo opportunity_detector_node"""
    
    @pytest.mark.unit
    def test_opportunity_detector_node_success(
        self,
        sample_initial_state,
        sample_fused_products,
        sample_audio_analysis,
        mock_llm_client,
    ):
        """Test: Detecta oportunidades correctamente"""
        from graph.nodes.fusion_nodes import opportunity_detector_node
        
        opportunity_response = {
            "oportunidades": [
                {
                    "tipo": "cross_selling_perdido",
                    "prioridad": "media",
                    "descripcion": "No ofreció protector gástrico con Paracetamol",
                    "producto_relacionado": "Paracetamol 500mg",
                    "producto_sugerido": "Protector gástrico",
                    "impacto_estimado_usd": 5.00,
                    "accion_recomendada": "Ofrecer protector gástrico con analgésicos",
                },
            ],
            "aspectos_positivos": [
                {
                    "tipo": "saludo",
                    "descripcion": "Saludo cordial al inicio",
                },
            ],
            "score_oportunidad": {
                "total_oportunidades": 1,
                "valor_perdido_estimado": 5.00,
                "prioridad_general": "media",
            },
        }
        
        mock_llm_client.chat.completions.create.return_value.choices[0].message.tool_calls = [
            MagicMock(function=MagicMock(arguments=json.dumps(opportunity_response)))
        ]
        
        state = {
            **sample_initial_state,
            "fused_products": sample_fused_products,
            "purchase_classification": [
                {"producto": "Paracetamol 500mg", "tipo_venta": "venta_directa"},
            ],
            "audio_analysis": sample_audio_analysis,
        }
        
        with patch("graph.nodes.fusion_nodes.llm_client", mock_llm_client):
            result = opportunity_detector_node(state)
        
        assert "opportunities" in result
        assert "positive_aspects" in result
        assert len(result["opportunities"]) == 1
        assert result["opportunities"][0]["tipo"] == "cross_selling_perdido"
    
    @pytest.mark.unit
    def test_opportunity_detector_node_no_products(self, sample_initial_state):
        """Test: Maneja estado sin productos"""
        from graph.nodes.fusion_nodes import opportunity_detector_node
        
        state = {
            **sample_initial_state,
            "fused_products": [],
        }
        
        result = opportunity_detector_node(state)
        
        assert result["opportunities"] == []
        assert result["positive_aspects"] == []


# ============================================================================
# TESTS UNITARIOS - FINAL CONSOLIDATION NODE
# ============================================================================

class TestFinalConsolidationNode:
    """Tests para el nodo final_consolidation_node"""
    
    @pytest.mark.unit
    def test_final_consolidation_node_success(
        self,
        sample_initial_state,
        sample_fused_products,
        sample_audio_analysis,
        sample_video_analysis,
    ):
        """Test: Consolida análisis final correctamente"""
        from graph.nodes.fusion_nodes import final_consolidation_node
        
        state = {
            **sample_initial_state,
            "conversations": [{"conversation_id": "conv_001"}],
            "audio_analysis": sample_audio_analysis,
            "video_analysis": sample_video_analysis,
            "fused_products": sample_fused_products,
            "fusion_metrics": {"total_productos": 2},
            "purchase_classification": [],
            "opportunities": [
                {"tipo": "cross_selling_perdido", "impacto_estimado_usd": 5.00},
            ],
            "positive_aspects": [],
        }
        
        result = final_consolidation_node(state)
        
        assert "final_analysis" in result
        final = result["final_analysis"]
        
        assert final["session_id"] == sample_initial_state["session_id"]
        assert "audio_summary" in final
        assert "video_summary" in final
        assert "fusion" in final
        assert "metricas_globales" in final
    
    @pytest.mark.unit
    def test_final_consolidation_node_calculates_metrics(
        self, sample_initial_state, sample_fused_products
    ):
        """Test: Calcula métricas globales correctamente"""
        from graph.nodes.fusion_nodes import final_consolidation_node
        
        # Productos con diferentes tipos
        products = [
            {"tipo_compra": "solicitado_verbalmente", "fuente": "ambos"},
            {"tipo_compra": "compra_impulsiva", "fuente": "solo_video"},
            {"tipo_compra": "solicitado_sin_ver", "fuente": "solo_audio"},
        ]
        
        state = {
            **sample_initial_state,
            "fused_products": products,
            "opportunities": [
                {"impacto_estimado_usd": 5.00},
                {"impacto_estimado_usd": 3.50},
            ],
        }
        
        result = final_consolidation_node(state)
        
        metrics = result["final_analysis"]["metricas_globales"]
        
        assert metrics["total_productos"] == 3
        assert metrics["compras_impulsivas"] == 1
        assert metrics["solicitados_verbalmente"] == 1
        assert metrics["solo_audio"] == 1
        assert metrics["solo_video"] == 1
        assert metrics["valor_perdido_estimado_usd"] == 8.50


# ============================================================================
# TESTS UNITARIOS - CONDITIONAL FUNCTIONS
# ============================================================================

class TestFusionConditionalFunctions:
    """Tests para funciones condicionales de fusión"""
    
    @pytest.mark.unit
    def test_should_run_fusion_with_audio(self, sample_initial_state, sample_audio_analysis):
        """Test: Retorna True cuando hay audio_analysis"""
        from graph.nodes.fusion_nodes import should_run_fusion
        
        state = {
            **sample_initial_state,
            "audio_analysis": sample_audio_analysis,
        }
        
        result = should_run_fusion(state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_should_run_fusion_with_video(self, sample_initial_state, sample_video_analysis):
        """Test: Retorna True cuando hay video_analysis"""
        from graph.nodes.fusion_nodes import should_run_fusion
        
        state = {
            **sample_initial_state,
            "video_analysis": sample_video_analysis,
        }
        
        result = should_run_fusion(state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_should_run_fusion_without_analyses(self, sample_initial_state):
        """Test: Retorna False sin análisis"""
        from graph.nodes.fusion_nodes import should_run_fusion
        
        state = {
            **sample_initial_state,
            "audio_analysis": None,
            "video_analysis": None,
        }
        
        result = should_run_fusion(state)
        
        assert result is False
    
    @pytest.mark.unit
    def test_has_fused_products_true(self, sample_initial_state, sample_fused_products):
        """Test: Retorna True cuando hay productos fusionados"""
        from graph.nodes.fusion_nodes import has_fused_products
        
        state = {
            **sample_initial_state,
            "fused_products": sample_fused_products,
        }
        
        result = has_fused_products(state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_has_fused_products_false(self, sample_initial_state):
        """Test: Retorna False sin productos"""
        from graph.nodes.fusion_nodes import has_fused_products
        
        state = {
            **sample_initial_state,
            "fused_products": [],
        }
        
        result = has_fused_products(state)
        
        assert result is False


# ============================================================================
# TESTS DE INTEGRACIÓN - BUSINESS RULES
# ============================================================================

class TestBusinessRulesIntegration:
    """Tests de integración con reglas de negocio"""
    
    @pytest.mark.integration
    def test_cross_sell_rules_paracetamol(self):
        """Test: Reglas de cross-sell para paracetamol"""
        from config.business_rules import get_cross_sell_suggestions
        
        suggestions = get_cross_sell_suggestions("paracetamol")
        
        assert "protector_gastrico" in suggestions
        assert "agua" in suggestions
    
    @pytest.mark.integration
    def test_cross_sell_rules_antibiotico(self):
        """Test: Reglas de cross-sell para antibiótico"""
        from config.business_rules import get_cross_sell_suggestions
        
        suggestions = get_cross_sell_suggestions("amoxicilina")
        
        assert "probiotico" in suggestions
    
    @pytest.mark.integration
    def test_product_category_detection(self):
        """Test: Detección de categoría de producto"""
        from config.business_rules import get_product_category
        
        assert get_product_category("Paracetamol 500mg") == "analgesicos"
        assert get_product_category("Vitamina C 1000mg") == "vitaminas"
        assert get_product_category("Jabón líquido") == "higiene_personal"
    
    @pytest.mark.integration
    def test_lost_opportunity_value(self):
        """Test: Cálculo de valor de oportunidad perdida"""
        from config.business_rules import calculate_lost_opportunity_value
        
        value = calculate_lost_opportunity_value(
            "paracetamol",
            ["protector_gastrico", "agua"]
        )
        
        # Debe ser suma de precios promedio
        assert value > 0

