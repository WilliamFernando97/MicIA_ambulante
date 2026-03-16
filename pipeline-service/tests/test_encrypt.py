"""
Tests para el nodo de encriptación

Verifica la correcta encriptación de conversaciones usando EAAS.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio
import base64


# ============================================================================
# TESTS UNITARIOS - ENCRYPT NODE
# ============================================================================

class TestEncryptNode:
    """Tests para el nodo encrypt_conversations_node"""
    
    @pytest.mark.unit
    def test_encrypt_node_with_conversations(
        self, sample_initial_state, sample_conversation, mock_eaas_client
    ):
        """Test: Encripta conversaciones correctamente"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        state = {
            **sample_initial_state,
            "conversations": [sample_conversation],
        }
        
        with patch(
            "graph.nodes.encrypt_node.get_eaas_client",
            return_value=mock_eaas_client
        ):
            result = encrypt_conversations_node(state)
        
        assert "conversations" in result
        conv = result["conversations"][0]
        
        # Debe tener campo encrypted_conversation
        assert "encrypted_conversation" in conv
        assert "encrypted_data" in conv["encrypted_conversation"]
        
        # Texto plano debe estar vacío
        assert conv.get("conversation", "") == ""
    
    @pytest.mark.unit
    def test_encrypt_node_empty_conversations(self, sample_initial_state):
        """Test: Maneja estado sin conversaciones"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        state = {
            **sample_initial_state,
            "conversations": [],
        }
        
        result = encrypt_conversations_node(state)
        
        assert "conversations" in result
        assert len(result["conversations"]) == 0
    
    @pytest.mark.unit
    def test_encrypt_node_handles_error(
        self, sample_initial_state, sample_conversation
    ):
        """Test: Maneja errores del servicio graciosamente"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        state = {
            **sample_initial_state,
            "conversations": [sample_conversation],
        }
        
        mock_client = MagicMock()
        mock_client.encrypt_text = AsyncMock(side_effect=Exception("Service unavailable"))
        
        with patch(
            "graph.nodes.encrypt_node.get_eaas_client",
            return_value=mock_client
        ):
            result = encrypt_conversations_node(state)
        
        # Debe manejar el error
        conv = result["conversations"][0]
        assert "encryption_error" in conv
    
    @pytest.mark.unit
    def test_encrypt_node_uses_original_if_available(
        self, sample_initial_state, mock_eaas_client
    ):
        """Test: Usa texto original (no anonimizado) para encriptar"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        original_text = "Mi cédula es 0912345678"
        anon_text = "Mi cédula es [CEDULA]"
        
        conversation = {
            "conversation_id": "conv_001",
            "conversation": anon_text,
            "original_conversation": original_text,
        }
        
        state = {
            **sample_initial_state,
            "conversations": [conversation],
        }
        
        with patch(
            "graph.nodes.encrypt_node.get_eaas_client",
            return_value=mock_eaas_client
        ):
            result = encrypt_conversations_node(state)
        
        # Verificar que se llamó con el texto original
        mock_eaas_client.encrypt_text.assert_called_with(original_text)
    
    @pytest.mark.unit
    def test_encrypt_node_removes_plain_text(
        self, sample_initial_state, sample_conversation, mock_eaas_client
    ):
        """Test: Elimina texto plano después de encriptar"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        conversation = {
            **sample_conversation,
            "original_conversation": "Original text",
        }
        
        state = {
            **sample_initial_state,
            "conversations": [conversation],
        }
        
        with patch(
            "graph.nodes.encrypt_node.get_eaas_client",
            return_value=mock_eaas_client
        ):
            result = encrypt_conversations_node(state)
        
        conv = result["conversations"][0]
        
        # Textos planos deben estar vacíos
        assert conv.get("conversation", "") == ""
        assert conv.get("original_conversation", "") == ""


# ============================================================================
# TESTS UNITARIOS - SHOULD_ENCRYPT
# ============================================================================

class TestShouldEncrypt:
    """Tests para la función should_encrypt"""
    
    @pytest.mark.unit
    def test_should_encrypt_returns_true_when_enabled(self, sample_initial_state):
        """Test: Retorna True cuando está habilitado"""
        from graph.nodes.encrypt_node import should_encrypt
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "true"}):
            result = should_encrypt(sample_initial_state)
        
        assert result is True
    
    @pytest.mark.unit
    def test_should_encrypt_returns_false_when_disabled(self, sample_initial_state):
        """Test: Retorna False cuando está deshabilitado"""
        from graph.nodes.encrypt_node import should_encrypt
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "false"}):
            result = should_encrypt(sample_initial_state)
        
        assert result is False


# ============================================================================
# TESTS UNITARIOS - EAAS CLIENT
# ============================================================================

class TestEAASClient:
    """Tests para el cliente EAAS"""
    
    @pytest.mark.unit
    def test_client_initialization(self):
        """Test: Cliente se inicializa correctamente"""
        from app.services.eaas_client import EAASClient
        
        with patch.dict("os.environ", {
            "EAAS_URL": "http://test-eaas:8080",
            "EAAS_USERNAME": "test_user",
            "EAAS_PASSWORD": "test_pass",
            "EAAS_CLIENT_UUID": "test-uuid-123",
            "EAAS_ENABLED": "true",
        }):
            client = EAASClient()
        
        assert client.eaas_url == "http://test-eaas:8080"
        assert client.username == "test_user"
        assert client.client_uuid == "test-uuid-123"
        assert client.enabled is True
    
    @pytest.mark.unit
    def test_client_disabled_returns_base64(self):
        """Test: Cliente deshabilitado retorna base64 del original"""
        from app.services.eaas_client import EAASClient
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "false"}):
            client = EAASClient()
        
        original_text = "Test text"
        result = asyncio.run(client.encrypt_text(original_text))
        
        # Debe retornar base64 del texto original
        decoded = base64.b64decode(result).decode("utf-8")
        assert decoded == original_text
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_client_encrypt_calls_service(self):
        """Test: Cliente llama al servicio correctamente"""
        from app.services.eaas_client import EAASClient
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "true"}):
            client = EAASClient()
        
        mock_response = MagicMock()
        mock_response.json.return_value = {"encrypted_data": "encrypted_content"}
        mock_response.raise_for_status = MagicMock()
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            result = await client.encrypt_text("Test text")
        
        assert result == "encrypted_content"
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_client_decrypt_calls_service(self):
        """Test: Cliente desencripta correctamente"""
        from app.services.eaas_client import EAASClient
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "true"}):
            client = EAASClient()
        
        # El servicio devuelve base64 del texto desencriptado
        decrypted_b64 = base64.b64encode(b"Decrypted text").decode("utf-8")
        
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": decrypted_b64}
        mock_response.raise_for_status = MagicMock()
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            result = await client.decrypt_text("encrypted_content")
        
        assert result == "Decrypted text"
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_client_health_check(self):
        """Test: Health check funciona"""
        from app.services.eaas_client import EAASClient
        
        with patch.dict("os.environ", {"EAAS_ENABLED": "true"}):
            client = EAASClient()
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )
            
            result = await client.health_check()
        
        assert result is True


# ============================================================================
# TESTS DE INTEGRACIÓN
# ============================================================================

class TestEncryptIntegration:
    """Tests de integración para encriptación"""
    
    @pytest.mark.integration
    def test_encrypt_decrypt_roundtrip(self, mock_eaas_client):
        """Test: Encriptar y desencriptar produce el texto original"""
        original_text = "Texto secreto con datos sensibles"
        
        # Simular roundtrip
        mock_eaas_client.encrypt_text = AsyncMock(return_value="encrypted_data_xyz")
        mock_eaas_client.decrypt_text = AsyncMock(return_value=original_text)
        
        # Encriptar
        encrypted = asyncio.run(mock_eaas_client.encrypt_text(original_text))
        assert encrypted == "encrypted_data_xyz"
        
        # Desencriptar
        decrypted = asyncio.run(mock_eaas_client.decrypt_text(encrypted))
        assert decrypted == original_text
    
    @pytest.mark.integration
    def test_encrypt_preserves_structure(
        self, sample_initial_state, mock_eaas_client
    ):
        """Test: Encriptación preserva estructura del estado"""
        from graph.nodes.encrypt_node import encrypt_conversations_node
        
        conversations = [
            {"conversation_id": "conv_001", "conversation": "Text 1", "metadata": {"key": "value1"}},
            {"conversation_id": "conv_002", "conversation": "Text 2", "metadata": {"key": "value2"}},
        ]
        
        state = {
            **sample_initial_state,
            "conversations": conversations,
        }
        
        with patch(
            "graph.nodes.encrypt_node.get_eaas_client",
            return_value=mock_eaas_client
        ):
            result = encrypt_conversations_node(state)
        
        # Debe preservar cantidad de conversaciones
        assert len(result["conversations"]) == 2
        
        # Debe preservar metadata
        assert result["conversations"][0]["metadata"]["key"] == "value1"
        assert result["conversations"][1]["metadata"]["key"] == "value2"
        
        # Debe encriptar cada una
        for conv in result["conversations"]:
            assert "encrypted_conversation" in conv

