from pathlib import Path
import hashlib
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PcmAssetTests(unittest.TestCase):
    def test_all_recordings_have_complete_verified_pcm(self):
        source = json.loads((ROOT/'demo/factory/assets.json').read_text('utf-8'))
        index = json.loads((ROOT/'demo/pcm/index.json').read_text('utf-8'))
        audio = (ROOT/'demo/pcm/audio.pcm').read_bytes()
        self.assertEqual((index['sample_rate'], index['channels'], index['bits_per_sample']), (16000,1,16))
        self.assertEqual(set(source), {r['id'] for r in index['records']})
        offset = 0
        for row in index['records']:
            self.assertEqual(row['offset'], offset)
            self.assertEqual(row['source_sha256'], source[row['id']]['sha256'])
            clip = audio[offset:offset+row['size']]
            self.assertEqual(len(clip), row['size'])
            self.assertEqual(len(clip) % 2, 0)
            self.assertEqual(hashlib.sha256(clip).hexdigest(), row['sha256'])
            self.assertGreater(max(clip), 0)
            offset += row['size']
        self.assertEqual(offset, len(audio))
