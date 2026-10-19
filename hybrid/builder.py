"""Offline content build. No network, model call or TTS synthesis."""
import json
from pathlib import Path
from .catalog import compile_catalog
from .packs import canonical, digest, sign, MAX_PACK_BYTES

def write_bundle(directory, role, locale, version, records, audio: dict, private_key,
                 provenance='hand-authored test fixture'):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    blob = bytearray()
    index = {}
    for name, data in sorted(audio.items()):
        if len(blob)+len(data)>MAX_PACK_BYTES:
            raise ValueError('recordings exceed device profile')
        if not name or '/' in name or '\\' in name or not data.startswith(b'OggS'):
            raise ValueError('invalid audio input')
        codec = 'ogg_opus' if b'OpusHead' in data[:128] else 'ogg_vorbis' if b'vorbis' in data[:128] else ''
        if not codec:
            raise ValueError('unsupported recorded audio header')
        index[name] = {'offset':len(blob),'bytes':len(data),'sha256':digest(data),'codec':codec}
        blob.extend(data)
    if any(r.audio_id not in index for r in records):
        raise ValueError('answer has no prerecorded audio')
    files = {'catalog.bin':compile_catalog(role,locale,version,records),
             'audio.pak':bytes(blob),'assets.json':canonical(index)}
    manifest = {'schema':1,'firmware_abi':1,'role':role,'locale':locale,'version':version,
                'provenance':provenance,'content_stage':'prototype_not_production_approved',
                'files':{k:{'bytes':len(v),'sha256':digest(v)} for k,v in files.items()}}
    for name,data in files.items():
        (directory/name).write_bytes(data)
    (directory/'manifest.json').write_bytes(canonical(manifest))
    (directory/'manifest.sig').write_text(sign(manifest,private_key),encoding='ascii')
    return manifest
