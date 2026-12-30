import io
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel

    return WhisperModel(
        os.getenv("WHISPER_MODEL", "tiny"), device="cpu", compute_type="int8"
    )


def transcribe(data, language=None):
    import av
    import numpy as np

    samples = []
    size = 0
    with av.open(io.BytesIO(data), options={"protocol_whitelist": "pipe"}) as stream:
        if stream.format.name.split(",")[0] not in {
            "ogg",
            "wav",
            "mp3",
            "matroska",
            "mov",
            "flac",
            "aac",
        }:
            raise ValueError()
        convert = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in stream.decode(audio=0):
            for part in convert.resample(frame):
                size += part.samples
                if size > 16000 * 60:
                    raise ValueError()
                samples.append(part.to_ndarray().flatten())
    audio = np.concatenate(samples).astype(np.float32) / 32768
    segments, _ = model().transcribe(
        audio, language=language, beam_size=3, condition_on_previous_text=False
    )
    text = " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.75).strip()
    if not 0 < len(text) <= 500:
        raise ValueError()
    return text
