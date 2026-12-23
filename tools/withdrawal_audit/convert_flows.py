"""Copy legacy daily withdrawal exports with updated flow names. Leave sources intact."""
import argparse
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile


def convert(source):
    with source.open('rb') as src:
        header = src.readline()
        if header.count(b'__original') != 19 or header.count(b'__adjusted') != 19 or b'__raw' in header:
            raise ValueError('Expected legacy 19-point withdrawal export: ' + str(source))
        dest = source.parent / 'processed_flows' / source.name
        dest.parent.mkdir(exist_ok=True)
        if dest.exists():
            raise FileExistsError(dest)
        with NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            tmp.write(header.replace(b'__original', b'__raw').replace(b'__adjusted', b'__original'))
            shutil.copyfileobj(src, tmp)
        Path(tmp.name).rename(dest)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', type=Path, nargs='+')
    for path in parser.parse_args().files:
        print(convert(path))
