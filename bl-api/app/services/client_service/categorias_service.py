"""
Servicio para gestión de categorías.
"""
from typing import List, Dict, Any, Optional
from .categorias_models import OFFICIAL_CATEGORIES


class CategoriasService:
    """Servicio para operaciones con categorías."""
    
    @staticmethod
    def get_all_categorias() -> List[Dict[str, Any]]:
        """
        Obtiene todas las categorías en orden oficial.
        
        Returns:
            Lista de categorías ordenadas
        """
        return OFFICIAL_CATEGORIES
    
    @staticmethod
    def get_categoria_by_codigo(codigo: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene una categoría específica por su código.
        
        Args:
            codigo: Código de la categoría (ej: 'productos')
            
        Returns:
            Categoría encontrada o None
        """
        for cat in OFFICIAL_CATEGORIES:
            if cat["codigo"] == codigo:
                return cat
        return None
    
    @staticmethod
    def get_categorias_by_codigos(codigos: List[str]) -> List[Dict[str, Any]]:
        """
        Obtiene múltiples categorías por sus códigos.
        
        Args:
            codigos: Lista de códigos de categorías
            
        Returns:
            Lista de categorías encontradas en orden oficial
        """
        return [
            cat for cat in OFFICIAL_CATEGORIES 
            if cat["codigo"] in codigos
        ]
    
    @staticmethod
    def validate_codigo(codigo: str) -> bool:
        """
        Valida si un código de categoría existe.
        
        Args:
            codigo: Código a validar
            
        Returns:
            True si el código es válido, False en caso contrario
        """
        return any(cat["codigo"] == codigo for cat in OFFICIAL_CATEGORIES)
    
    @staticmethod
    def get_codigos_validos() -> List[str]:
        """
        Obtiene lista de todos los códigos válidos.
        
        Returns:
            Lista de códigos
        """
        return [cat["codigo"] for cat in OFFICIAL_CATEGORIES]

