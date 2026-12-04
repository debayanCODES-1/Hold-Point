"""Author the bundled synthetic audio from text using a local eSpeak NG library."""

import argparse
import ctypes
import wave
from pathlib import Path

from .generate import DATA_DIR, write_json


SCRIPTS = {
    "warehouse-query": (
        ("Where is ITEM-011?", "Where is item zero one one?"),
    ),
    "site-walk-01": (
        ("Mechanical site walk, East Wing, level three.", None),
        ("Mechanical lead: Keep CH-03 in the L3 plant room per drawing M-301.",
         "Mechanical lead. Keep C H zero three in the level three plant room per drawing M three oh one."),
    ),
    "site-walk-02": (
        ("Follow-up site walk at the East Wing plant rooms.", None),
        ("Owner call at 10:42: Swap CH-04 to the L3 plant room. PO revision to follow.",
         "Owner call at ten forty two. Swap C H zero four to the level three plant room. P O revision to follow."),
    ),
}

AUDIO_OUTPUT_SYNCHRONOUS = 2
INITIALIZE_DONT_EXIT = 0x8000
CHARACTER_POSITION = 1
UTF8_WITH_END_PAUSE = 1 | 0x1000
SPEECH_RATE = 1
PCM_CALLBACK = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p
)


def synthesize(library: Path, data_dir: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    voice = ctypes.CDLL(str(library.resolve()))
    voice.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    voice.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
    voice.espeak_SetParameter.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    voice.espeak_SetSynthCallback.argtypes = [PCM_CALLBACK]
    voice.espeak_SetSynthCallback.restype = None
    voice.espeak_Synth.argtypes = [
        ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
        ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_uint), ctypes.c_void_p,
    ]

    sample_rate = voice.espeak_Initialize(AUDIO_OUTPUT_SYNCHRONOUS, 0,
                                         str(data_dir.resolve()).encode(), INITIALIZE_DONT_EXIT)
    if sample_rate <= 0:
        raise RuntimeError(f"eSpeak NG could not load voice data from {data_dir}")
    sample_width = ctypes.sizeof(ctypes.c_short)
    gap_frames = sample_rate // 4
    gap = bytes(gap_frames * sample_width)
    pcm = bytearray()

    @PCM_CALLBACK
    def collect_audio(samples, count, _events):
        if samples and count:
            pcm.extend(ctypes.string_at(samples, count * sample_width))
        return 0

    transcripts = {}
    try:
        if voice.espeak_SetVoiceByName(b"en-us") or voice.espeak_SetParameter(SPEECH_RATE, 145, 0):
            raise RuntimeError("eSpeak NG could not configure the English voice")
        voice.espeak_SetSynthCallback(collect_audio)
        for clip, script in SCRIPTS.items():
            segments = []
            frames_written = 0
            with wave.open(str(output / f"{clip}.wav"), "wb") as recording:
                recording.setnchannels(1)
                recording.setsampwidth(sample_width)
                recording.setframerate(sample_rate)
                for text, spoken in script:
                    pcm.clear()
                    utterance = (spoken or text).encode()
                    result = voice.espeak_Synth(utterance, len(utterance) + 1, 0, CHARACTER_POSITION,
                                                0, UTF8_WITH_END_PAUSE, None, None)
                    if result or not pcm:
                        raise RuntimeError(f"eSpeak NG could not synthesize {clip}")
                    recording.writeframesraw(pcm)
                    recording.writeframesraw(gap)
                    end_frame = frames_written + len(pcm) // sample_width
                    segments.append({
                        "text": text,
                        "t_start": round(frames_written / sample_rate, 3),
                        "t_end": round(end_frame / sample_rate, 3),
                    })
                    frames_written = end_frame + gap_frames
            transcripts[clip] = segments
    finally:
        voice.espeak_Terminate()
    write_json(output / "transcripts.json", transcripts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, help="Directory containing espeak-ng-data")
    args = parser.parse_args()
    synthesize(args.library, args.data_dir or args.library.parent, DATA_DIR / "tts")


if __name__ == "__main__":
    main()
