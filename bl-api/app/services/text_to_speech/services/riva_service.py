import riva.client
import io
import wave
from retry import retry

SAMPLE_RATE = 44100

# Generar síntesis de voz
custom_dict = {
    "NVIDIA": "en-VID-ee-uh",
    "Riva": "REE-vah"
}

@retry(tries=5, delay=2)
def riva_service(riva_host: str, text: str) -> io.BytesIO:
    RIVA_AUTH = riva.client.Auth(uri=riva_host)
    riva_client = riva.client.SpeechSynthesisService(RIVA_AUTH)

    response = riva_client.synthesize( 
        language_code='es-US',
        encoding=riva.client.AudioEncoding.LINEAR_PCM,
        sample_rate_hz=SAMPLE_RATE,
        voice_name='Spanish-US.Female-1',
        text=text
        #custom_dictionary=custom_dict
    )
    
    buffer = io.BytesIO()

    with wave.open(buffer, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframesraw(response.audio)

    buffer.seek(0)
    return buffer