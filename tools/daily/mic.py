# SPDX-License-Identifier: GPL-2.0-only
"""Extend only the verified WCD capture card and the MM3 PCM capabilities."""
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import tempfile


def board(linux, src, pin, *, landscape=False):
    dtb = src / 'board.dtb'
    old = ('AMIC1', 'MIC BIAS1', 'AMIC3', 'MIC BIAS3',
           'TX SWR_INPUT4', 'ADC1_OUTPUT', 'TX SWR_INPUT9', 'ADC4_OUTPUT')
    new = (*old[:4], 'AMIC5', 'MIC BIAS4', *old[4:6], 'TX SWR_INPUT5', 'ADC2_OUTPUT', *old[6:])

    def read(node, prop, fmt='s'):
        return sp.check_output(['fdtget', '-t', fmt, dtb, node, prop], text=True).strip()

    def routes():
        return bytes.fromhex(''.join(x.zfill(2) for x in read('/sound', 'audio-routing', 'bx').split()))

    base = ('d36d6e70ef0aa6840a9e957241c58ba68aa74437e8fba941675913a816ebb5f1'
            if pin['entry'] == 'ylp-joint-1226' else
            '000d922076124a3be4154b477db95f01588e596eedcc6d535c186121ac9f33ce')
    if landscape:
        assert pin['entry'] == 'ylp-joint-1226'
        base = '5ecd348ad25c7ac5376cf6995cc183e524c700dd969c22bc4b14e796ddbe0d02'
    assert sha256(dtb.read_bytes()).hexdigest() == base
    assert read('/sound', 'model') == 'YLP-W00-Mic1'
    assert routes() == ('\0'.join(old) + '\0').encode()
    for bias in (1, 3, 4):
        assert read('/audio-codec', f'qcom,micbias{bias}-microvolt', 'u') == '2700000'
    assert read('/soc@0/soundwire@7630000/codec@0,3', 'qcom,tx-port-mapping', 'u') == '3 4 3 4'
    link = '/sound/wcd-capture-dai-link'
    assert read(link + '/cpu', 'sound-dai', 'u').split()[1] == '120'
    assert read(link + '/codec', 'sound-dai', 'x').split() == [
        read('/audio-codec', 'phandle', 'x'), '1',
        read('/soc@0/soundwire@7630000', 'phandle', 'x'), '0',
        read('/soc@0/codec@6ae0000', 'phandle', 'x'), '0']
    overlay = linux / 'arch/arm64/boot/dts/qcom' / pin['overlay']
    with tempfile.TemporaryDirectory(dir=src) as tmp:
        dtbo, expected = Path(tmp) / 'mic.dtbo', Path(tmp) / 'expected.dtb'
        sp.run(['dtc', '-@', '-I', 'dts', '-O', 'dtb', '-o', dtbo, overlay], check=True)
        expected.write_bytes(dtb.read_bytes())
        sp.run(['fdtoverlay', '-i', expected, '-o', dtb, dtbo], check=True)
        sp.run(['fdtput', '-t', 's', expected, '/sound', 'audio-routing', *new], check=True)
        dump = ['dtc', '-qq', '-s', '-I', 'dtb', '-O', 'dts']
        assert sp.check_output([*dump, dtb]) == sp.check_output([*dump, expected])
    assert routes() == ('\0'.join(new) + '\0').encode()
    print('PASS WCD BIAS1/3/4, DP map, BE120 and isolated audio-routing change')
