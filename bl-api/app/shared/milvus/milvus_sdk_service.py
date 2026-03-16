# app/shared/milvus/milvus_sdk_service.py

from fastapi import HTTPException
from pymilvus import MilvusClient, CollectionSchema
from typing import Any, Dict, List, Optional
from app.services.auth_service.models import AuthorizedUser

class MilvusService:
    def __init__(self, authorized_client: AuthorizedUser):
        info = authorized_client.client_info
        resource = next((r for r in info.get("appResources", []) if r["name"] == "Milvus"), None)
        if not resource:
            raise HTTPException(500, "Milvus resource not configured")

        self.client = MilvusClient(
            uri=resource["host"],
            user=resource["user"],
            password=resource["password"],
            server_name=resource["serverName"],
            timeout=resource["timeout"],
            db_name=resource["dbName"],
        )

    def create_collection(
        self,
        collection_name: str,
        *,
        schema: Optional[CollectionSchema] = None,
        dimension: Optional[int] = None,
        metric_type: Optional[str] = None,
        id_type: Optional[str] = None,
        auto_id: Optional[bool] = None,
        primary_field_name: Optional[str] = None,
        vector_field_name: Optional[str] = None,
        consistency_level: Optional[str] = None,
    ) -> None:
        try:
            self.client.create_collection(
                collection_name=collection_name,
                schema=schema,
                dimension=dimension,
                metric_type=metric_type,
                id_type=id_type,
                auto_id=auto_id,
                primary_field_name=primary_field_name,
                vector_field_name=vector_field_name,
                consistency_level=consistency_level,
            )
        except Exception as e:
            raise HTTPException(500, f"create_collection error: {e}")

    def describe_collection(self, collection_name: str) -> Dict[str, Any]:
        try:
            return self.client.describe_collection(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"describe_collection error: {e}")

    def drop_collection(self, collection_name: str) -> None:
        try:
            self.client.drop_collection(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"drop_collection error: {e}")

    def has_collection(self, collection_name: str) -> bool:
        try:
            return self.client.has_collection(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"has_collection error: {e}")

    def list_collections(self) -> List[str]:
        try:
            return self.client.list_collections()
        except Exception as e:
            raise HTTPException(500, f"list_collections error: {e}")

    def get_collection_stats(self, collection_name: str) -> Dict[str, Any]:
        try:
            return self.client.get_collection_stats(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"get_collection_stats error: {e}")

    def get_collection_load_state(
        self,
        collection_name: str,
        partition_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        try:
            return self.client.get_collection_load_state(
                collection_name=collection_name,
                partition_names=partition_names,
            )
        except Exception as e:
            raise HTTPException(500, f"get_collection_load_state error: {e}")

    def load_collection(self, collection_name: str) -> None:
        try:
            self.client.load_collection(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"load_collection error: {e}")

    def release_collection(self, collection_name: str) -> None:
        try:
            self.client.release_collection(collection_name=collection_name)
        except Exception as e:
            raise HTTPException(500, f"release_collection error: {e}")

    def rename_collection(
        self,
        collection_name: str,
        new_collection_name: str,
        new_db_name: Optional[str] = None,
    ) -> None:
        try:
            self.client.rename_collection(
                collection_name=collection_name,
                new_collection_name=new_collection_name,
                new_db_name=new_db_name,
            )
        except Exception as e:
            raise HTTPException(500, f"rename_collection error: {e}")

    def prepare_index_params(self) -> Any:
        try:
            return self.client.prepare_index_params()
        except Exception as e:
            raise HTTPException(500, f"prepare_index_params error: {e}")

    def create_index(
        self,
        collection_name: str,
        field_name: str,
        index_name: str,
        params: Dict[str, Any],
    ) -> None:
        try:
            self.client.create_index(
                collection_name=collection_name,
                field_name=field_name,
                index_name=index_name,
                params=params,
            )
        except Exception as e:
            raise HTTPException(500, f"create_index error: {e}")

    def describe_index(self, collection_name: str, field_name: str) -> Dict[str, Any]:
        try:
            return self.client.describe_index(
                collection_name=collection_name,
                field_name=field_name,
            )
        except Exception as e:
            raise HTTPException(500, f"describe_index error: {e}")

    def drop_index(self, collection_name: str, field_name: str) -> None:
        try:
            self.client.drop_index(
                collection_name=collection_name,
                field_name=field_name,
            )
        except Exception as e:
            raise HTTPException(500, f"drop_index error: {e}")

    def insert(
        self,
        collection_name: str,
        records: List[Dict[str, Any]],
        partition_name: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> List[int]:
        try:
            return self.client.insert(
                collection_name=collection_name,
                records=records,
                partition_name=partition_name,
                timeout=timeout,
            )
        except Exception as e:
            raise HTTPException(500, f"insert error: {e}")

    def query(
        self,
        collection_name: str,
        expr: str,
        output_fields: Optional[List[str]] = None,
        partition_names: Optional[List[str]] = None,
        timeout: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        try:
            return self.client.query(
                collection_name=collection_name,
                expr=expr,
                output_fields=output_fields,
                partition_names=partition_names,
                timeout=timeout,
            )
        except Exception as e:
            raise HTTPException(500, f"query error: {e}")

    def search(
        self,
        collection_name: str,
        data: List[List[float]],
        limit: int,
        expr: Optional[str] = None,
        param: Optional[Dict[str, Any]] = {},
        partition_names: Optional[List[str]] = None,
        output_fields: Optional[List[str]] = None,
        timeout: Optional[float] = None,
        anns_field: str = "",
        filter: Optional[Dict[str, Any]] = "",
    ) -> Any:
        try:
            return self.client.search(
                collection_name=collection_name,
                data=data,
                anns_field=anns_field,
                #param=param,
                limit=limit,
                #expr=expr,
                filter=filter,
                partition_names=partition_names,
                output_fields=output_fields,
                timeout=timeout,
            )
        except Exception as e:
            raise HTTPException(500, f"search error: {e}")
