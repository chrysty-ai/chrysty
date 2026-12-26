# Licences

The kit is ours, under the MIT licence, and installs nothing else. The [senses](../skills/chrysty/senses.md) are an extra:
they use open-source work of others. All of it may be used in a product that you sell. This page is not legal advice.

## What a product that you sell must do

- **Name the makers.** Put this page, or its two tables, in the "About" of your app or in your manual.
- **Its own voice** (Supertonic 3) asks for more. Your own terms must contain the list of uses that its licence forbids,
  such as harming someone, pretending to be somebody else, or giving medical advice, and whoever has your product gets a
  copy of [that licence](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE). What it says must be known as a
  machine's voice. You don't want this? Leave `speaker` out: it notices everything all the same, and says nothing by itself.
- **A camera and a microphone in somebody's home** have rules of their own in most countries. Say plainly what your
  product looks for, and that nothing leaves it for that.

## The models

`chrysty senses` gets them from their makers' own pages, once, and checks each file. `chrysty senses --licences` prints
this list.

| What it does | Who made it | Licence |
| --- | --- | --- |
| A body, full | Google (MediaPipe) | Apache 2.0 |
| A body, for a slower board | Google (MediaPipe) | Apache 2.0 |
| Hands | Google (MediaPipe) | Apache 2.0 |
| A face | Google (MediaPipe) | Apache 2.0 |
| 80 things | YOLOX tiny (Megvii) | Apache 2.0 |
| 80 things, on a graphics or an AI chip | YOLOX s (Megvii) | Apache 2.0 |
| Any word: a name, "lights off" | Next-gen Kaldi (sherpa-onnx), learnt from GigaSpeech | Apache 2.0 |
| 527 sounds | CED tiny (Dinkel and others, 2023) | Apache 2.0 |
| When someone speaks | Silero VAD | MIT |
| English words, with no cloud | Moonshine tiny (Useful Sensors) | MIT |
| Words in 99 languages, with no cloud | Whisper base (OpenAI) | MIT |
| Words in 25 languages, with no cloud, for a board with 8 GB | Parakeet TDT 0.6B v3 (NVIDIA) | CC BY 4.0 |
| A voice in 31 languages, with no cloud | Supertonic 3 (Supertone) | OpenRAIL-M |

The code that the makers of CED tiny trained it with is under the GPL. The kit doesn't use that code, only the model.

## The packages

`chrysty[senses]` installs them.

| Package | What for | Licence |
| --- | --- | --- |
| mediapipe | A body, hands, a face | Apache 2.0 |
| onnxruntime, or its version for your chip | Things | MIT |
| sherpa-onnx, sentencepiece | Words, sounds, and its own voice | Apache 2.0 |
| livekit | Takes its own voice out of what it hears. Nothing else of it is used, and no service | Apache 2.0 |
| sounddevice | The microphone and the loudspeaker | MIT |
| opencv, numpy | Pictures and numbers | Apache 2.0, BSD |

NVIDIA's own libraries (CUDA) have NVIDIA's licence. On the board itself, for talking with no internet:
[Ollama](https://ollama.com) is under the MIT licence, and Qwen3 1.7B (Alibaba) under Apache 2.0.
