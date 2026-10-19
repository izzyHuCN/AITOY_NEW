from pathlib import Path
import argparse
import hashlib
import json
import re

parser = argparse.ArgumentParser()
parser.add_argument('--pcm', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
metadata = json.loads((args.pcm / 'index.json').read_text('utf-8'))
blob = (args.pcm / 'audio.pcm').read_bytes()
assert (metadata['sample_rate'], metadata['channels'], metadata['bits_per_sample'], metadata['encoding']) == (16000, 1, 16, 's16le')
rows = []
end = 0
for row in metadata['records']:
    assert re.fullmatch('[A-Za-z0-9_-]{1,64}', row['id'])
    assert row['offset'] == end and row['size'] > 0 and row['size'] % 2 == 0
    data = blob[row['offset']:row['offset'] + row['size']]
    assert len(data) == row['size'] and hashlib.sha256(data).hexdigest() == row['sha256']
    end += row['size']
    rows.append('    {"%s", %du, %du},' % (row['id'], row['offset'], row['size']))
assert end == len(blob)
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text('#pragma once\n#include <string_view>\n#include <cstddef>\n'
    'struct PcmRow { std::string_view id; std::size_t offset, size; };\n'
    'inline constexpr PcmRow pcm_index[] = {\n' + '\n'.join(rows) + '\n};\n', 'utf-8')
