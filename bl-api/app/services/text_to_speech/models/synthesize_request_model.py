from pydantic import BaseModel, Field

# Modelo de solicitud
class SynthesizeRequest(BaseModel):
    text_to_synthesize: str = Field(
		...,
		title="Texto a sintetizar",
		description="Texto que se desea convertir a voz.",
        example="Hola, ¿cómo estás?"
	)