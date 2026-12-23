"""Narração: gravações por cena, voz do Windows e montagem da faixa de áudio."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg

from core import config

RATE = 48000  # amostras por segundo da faixa final (mono, 16 bits)

# Vozes pt-BR do Piper. As três informam licença CC0 no MODEL_CARD.
PIPER_VOICES = {"pt_BR-faber-medium": "Faber", "pt_BR-cadu-medium": "Cadu", "pt_BR-jeff-medium": "Jeff"}

# Voz do próprio Windows: offline e sem instalar nada. Texto e saída vão por
# variáveis de ambiente para o roteiro nunca ser interpretado como comando.
POWERSHELL = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'pt-BR' } | Select-Object -First 1
if (-not $v) { exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.Rate = [int]$env:TNR_RATE
$s.SetOutputToWaveFile($env:TNR_OUT)
$s.Speak([IO.File]::ReadAllText($env:TNR_TEXT, [Text.Encoding]::UTF8))
$s.Dispose()
"""


def folder(project_id: int) -> Path:
    return config.DATA_DIR / "narration" / str(project_id)


def find(project_id: int, key: str) -> Path | None:
    return next((p for p in folder(project_id).glob(f"{key}.*") if p.suffix != ".txt"), None)


def is_outdated(project_id: int, key: str, text: str) -> bool:
    """A frase mudou depois da gravação?"""
    note = folder(project_id) / f"{key}.txt"
    return note.exists() and note.read_text(encoding="utf-8") != text


def save(project_id: int, key: str, content: bytes, suffix: str, text: str) -> None:
    target = folder(project_id)
    target.mkdir(parents=True, exist_ok=True)
    new = target / f"novo{suffix.lower()}"
    new.write_bytes(content)
    try:
        if not decode(new):
            raise ValueError("O áudio está vazio.")
        delete(project_id, key)
        new.replace(target / f"{key}{suffix.lower()}")
    finally:
        new.unlink(missing_ok=True)
    (target / f"{key}.txt").write_text(text, encoding="utf-8")


def delete(project_id: int, key: str) -> None:
    for path in folder(project_id).glob(f"{key}.*"):
        path.unlink()


def delete_all(project_id: int) -> None:
    shutil.rmtree(folder(project_id), ignore_errors=True)


def copy_all(source_id: int, target_id: int) -> None:
    if folder(source_id).exists():
        shutil.copytree(folder(source_id), folder(target_id), dirs_exist_ok=True)


def decode(path: Path) -> bytes:
    """Converte qualquer áudio em amostras brutas no formato da faixa final."""
    result = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", str(path),
         "-vn", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
        capture_output=True)
    if result.returncode != 0:
        raise ValueError(f"Não foi possível ler o áudio '{path.name}'.")
    return result.stdout


def spoken(text: str) -> str:
    """Ajusta o texto para a fala. As legendas continuam com o texto original."""
    def money(match):
        reais = int(match[1].replace(".", ""))
        cents = int(match[2] or 0)
        said = f"{reais} {'real' if reais == 1 else 'reais'}"
        return f"{said} e {cents} centavos" if cents else said

    text = re.sub(r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?", money, text)
    lines = [line.strip(" -•*\t") for line in text.splitlines()]
    text = " ".join(line if line[-1] in ".!?:;," else line + "." for line in lines if line)
    text = re.sub(r"\s+[-–—|]\s+", ", ", text)  # travessão vira pausa curta
    return re.sub(r"[#*_•]", " ", text).strip()


def voices_folder() -> Path:
    return config.DATA_DIR / "voices"


def piper_installed(voice: str) -> bool:
    return all((voices_folder() / f"{voice}{ext}").exists() for ext in (".onnx", ".onnx.json"))


def download_piper(voice: str) -> None:
    """Baixa a voz uma única vez. Depois funciona sem internet."""
    try:
        from piper_tts.download_voices import download_voice

        voices_folder().mkdir(parents=True, exist_ok=True)
        download_voice(voice, voices_folder())
    except ImportError as error:
        raise ValueError(f"O Piper não carregou. Rode o iniciar.bat de novo. {error}") from None
    except Exception as error:  # rede, disco ou servidor: mostra o motivo na tela
        raise ValueError(f"Não foi possível baixar a voz. Verifique a internet. {error}") from None


def synthesize_piper(text: str, output: Path, voice: str, speed: int = 0) -> Path:
    if voice not in PIPER_VOICES or not piper_installed(voice):
        raise ValueError("Baixe a voz do Piper antes de usar.")
    try:
        from piper_tts import PiperVoice, SynthesisConfig

        model = PiperVoice.load(voices_folder() / f"{voice}.onnx")
        settings = SynthesisConfig(length_scale=1.1 ** -speed, sentence_silence=0.35)
        with wave.open(str(output), "wb") as target:
            model.synthesize_wav(spoken(text), target, syn_config=settings)
    except Exception as error:  # o motor lança vários tipos de erro
        raise ValueError(f"O Piper falhou: {error}") from None
    return output


def synthesize(text: str, output: Path, speed: int = 0) -> Path:
    """Gera um WAV com a voz pt-BR do Windows. speed vai de -5 a 5."""
    if sys.platform != "win32":
        raise ValueError("A voz artificial usa a voz do Windows e só funciona nele.")
    source = output.with_suffix(".texto")
    source.write_text(spoken(text), encoding="utf-8")
    env = dict(os.environ, TNR_TEXT=str(source), TNR_OUT=str(output), TNR_RATE=str(speed))
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", POWERSHELL],
                            env=env, capture_output=True, timeout=120,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode == 3:
        raise ValueError("Nenhuma voz em português (Brasil) encontrada. No Windows: Configurações > "
                         "Hora e idioma > Fala > Adicionar vozes. Se continuar, use Minha voz ou Só legendas.")
    if result.returncode != 0 or not output.exists():
        detail = result.stderr.decode(errors="replace").strip()[-300:]
        raise ValueError(f"A voz do Windows falhou. {detail}")
    return output


def write_track(parts: list[tuple[Path | None, int]], output: Path, lead: int) -> None:
    """Une os áudios. Cada parte ocupa exatamente o número de amostras da sua cena."""
    with wave.open(str(output), "wb") as track:
        track.setparams((1, 2, RATE, 0, "NONE", ""))
        for path, samples in parts:
            audio = (b"\x00\x00" * lead + decode(path)) if path else b""
            track.writeframes(audio[: samples * 2].ljust(samples * 2, b"\x00"))
