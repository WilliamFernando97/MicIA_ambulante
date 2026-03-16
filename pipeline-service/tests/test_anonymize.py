"""
Tests para el nodo de anonimización

Verifica la correcta anonimización de datos sensibles en conversaciones.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio


# ============================================================================
# TESTS UNITARIOS - ANONYMIZE NODE
# ============================================================================

class TestAnonymizeNode:
    """Tests para el nodo anonymize_node"""
    
    @pytest.mark.unit
    def test_anonymize_node_with_conversations(
        self, sample_initial_state, sample_conversation, mock_anon_client
    ):
        """Test: Anonimiza conversaciones correctamente"""
        from graph.nodes.anonymize_node import anonymize_node
        
        # Preparar estado con conversaciones
        state = {
            **sample_initial_state,
            "conversations": [sample_conversation],
        }
        
        with patch(
            "graph.nodes.anonymize_node.get_anon_client",
            return_value=mock_anon_client
        ):
            result = anonymize_node(state)
        
        # Verificar que se procesó
        assert "conversations" in result
        assert len(result["conversations"]) == 1
        
        # Verificar que se llamó al servicio
        mock_anon_client.anonymize_text.assert_called()
    
    @pytest.mark.unit
    def test_anonymize_node_empty_conversations(self, sample_initial_state):
        """Test: Maneja estado sin conversaciones"""
        from graph.nodes.anonymize_node import anonymize_node
        
        state = {
            **sample_initial_state,
            "conversations": [],
        }
        
        result = anonymize_node(state)
        
        # Debe retornar sin error
        assert "conversations" in result
        assert len(result["conversations"]) == 0
    
    @pytest.mark.unit
    def test_anonymize_node_skips_short_text(
        self, sample_initial_state, mock_anon_client
    ):
        """Test: Omite textos muy cortos"""
        from graph.nodes.anonymize_node import anonymize_node
        
        state = {
            **sample_initial_state,
            "conversations": [
                {"conversation_id": "conv_001", "conversation": "Ok"},
            ],
        }
        
        with patch(
            "graph.nodes.anonymize_node.get_anon_client",
            return_value=mock_anon_client
        ):
            result = anonymize_node(state)
        
        # No debe llamar al servicio para texto corto
        mock_anon_client.anonymize_text.assert_not_called()
    
    @pytest.mark.unit
    def test_anonymize_node_handles_error(
        self, sample_initial_state, sample_conversation
    ):
        """Test: Maneja errores del servicio graciosamente"""
        from graph.nodes.anonymize_node import anonymize_node
        
        state = {
            **sample_initial_state,
            "conversations": [sample_conversation],
        }
        
        # Mock que lanza excepción
        mock_client = MagicMock()
        mock_client.anonymize_text = AsyncMock(side_effect=Exception("Service unavailable"))
        
        with patch(
            "graph.nodes.anonymize_node.get_anon_client",
            return_value=mock_client
        ):
            result = anonymize_node(state)
        
        # Debe manejar el error y continuar
        assert "conversations" in result
        # Debe agregar error info a la conversación
        conv = result["conversations"][0]
        assert "anonymization_error" in conv
    
    @pytest.mark.unit
    def test_anonymize_node_preserves_original(
        self, sample_initial_state, sample_conversation, mock_anon_client
    ):
        """Test: Preserva texto original para encriptación posterior"""
        from graph.nodes.anonymize_node import anonymize_node
        
        original_text = sample_conversation["conversation"]
        
        state = {
            **sample_initial_state,
            "conversations": [sample_conversation],
        }
        
        with patch(
            "graph.nodes.anonymize_node.get_anon_client",
            return_value=mock_anon_client
        ):
            result = anonymize_node(state)
        
        conv = result["conversations"][0]
        # Debe guardar el original
        assert "original_conversation" in conv
        assert conv["original_conversation"] == original_text


# ============================================================================
# TESTS UNITARIOS - SHOULD_ANONYMIZE
# ============================================================================

class TestShouldAnonymize:
    """Tests para la función should_anonymize"""
    
    @pytest.mark.unit
    def test_should_anonymize_returns_true_when_enabled(self, sample_initial_state):
        """Test: Retorna True cuando está habilitado"""
        from graph.nodes.anonymize_node import should_anonymize
        
        with patch.dict("os.environ", {"ANON_ENABLED": "true"}):
            result = should_anonymize(sample_initial_state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_should_anonymize_returns_false_when_disabled(self, sample_initial_state):
        """Test: Retorna False cuando está deshabilitado"""
        from graph.nodes.anonymize_node import should_anonymize
        
        with patch.dict("os.environ", {"ANON_ENABLED": "false"}):
            result = should_anonymize(sample_initial_state)
        
        assert result is False


# ============================================================================
# TESTS UNITARIOS - ANON CLIENT
# ============================================================================

class TestAnonymizationClient:
    """Tests para el cliente de anonimización"""
    
    @pytest.mark.unit
    def test_client_initialization(self):
        """Test: Cliente se inicializa correctamente"""
        from app.services.anon_client import AnonymizationClient
        
        with patch.dict("os.environ", {
            "ANON_SERVICE_URL": "http://test:8080",
            "ANON_ENABLED": "true",
        }):
            client = AnonymizationClient()
        
        assert client.anon_service_url == "http://test:8080"
        assert client.enabled is True
    
    @pytest.mark.unit
    def test_client_disabled_returns_original(self):
        """Test: Cliente deshabilitado retorna texto original"""
        from app.services.anon_client import AnonymizationClient
        
        with patch.dict("os.environ", {"ANON_ENABLED": "false"}):
            client = AnonymizationClient()
        
        # Ejecutar
        result = asyncio.run(client.anonymize_text("Test text with 0912345678"))
        
        assert result["redacted_text"] == "Test text with 0912345678"
        assert result["stats"]["num_spans"] == 0
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_client_calls_service(self):
        """Test: Cliente llama al servicio correctamente"""
        from app.services.anon_client import AnonymizationClient
        import httpx
        
        with patch.dict("os.environ", {"ANON_ENABLED": "true"}):
            client = AnonymizationClient()
        
        # Mock httpx
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "redacted_text": "Mi cédula es [CEDULA]",
            "spans": [{"start": 13, "end": 21, "type": "cedula"}],
            "stats": {"num_spans": 1},
        }
        mock_response.raise_for_status = MagicMock()
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            result = await client.anonymize_text("Mi cédula es 0912345678")
        
        assert "[CEDULA]" in result["redacted_text"]


# ============================================================================
# TESTS DE INTEGRACIÓN CON DATOS REALES
# ============================================================================

class TestAnonymizeIntegration:
    """Tests de integración para anonimización"""
    
    @pytest.mark.integration
    def test_anonymize_pii_patterns(self, sample_initial_state, mock_anon_client):
        """Test: Detecta patrones de PII comunes"""
        from graph.nodes.anonymize_node import anonymize_node
        
        # Conversación con múltiples tipos de PII
        conversation = {
            "conversation_id": "conv_pii_test",
            "conversation": """
ASESOR: Buenos días, ¿me da su cédula?
CLIENTE: Claro, es 0912345678.
ASESOR: ¿Y su número de teléfono?
CLIENTE: 0991234567.
ASESOR: Perfecto, su factura irá a nombre de Juan Pérez.
CLIENTE: Exacto, mi correo es juan.perez@email.com.
""",
        }
        
        # Configurar mock para devolver texto anonimizado
        mock_anon_client.anonymize_text = AsyncMock(return_value={
            "redacted_text": """
ASESOR: Buenos días, ¿me da su cédula?
CLIENTE: Claro, es [CEDULA].
ASESOR: ¿Y su número de teléfono?
CLIENTE: [TELEFONO].
ASESOR: Perfecto, su factura irá a nombre de [NOMBRE].
CLIENTE: Exacto, mi correo es [EMAIL].
""",
            "spans": [
                {"type": "cedula"},
                {"type": "telefono"},
                {"type": "nombre"},
                {"type": "email"},
            ],
            "stats": {"num_spans": 4, "categories": {
                "cedula": 1, "telefono": 1, "nombre": 1, "email": 1
            }},
        })
        
        state = {
            **sample_initial_state,
            "conversations": [conversation],
        }
        
        with patch(
            "graph.nodes.anonymize_node.get_anon_client",
            return_value=mock_anon_client
        ):
            result = anonymize_node(state)
        
        conv = result["conversations"][0]
        
        # Verificar que se anonimizaron los datos
        assert "[CEDULA]" in conv["conversation"]
        assert "[TELEFONO]" in conv["conversation"]
        assert "[NOMBRE]" in conv["conversation"]
        assert "[EMAIL]" in conv["conversation"]
        
        # Verificar estadísticas
        assert conv["anonymization_stats"]["num_spans"] == 4

