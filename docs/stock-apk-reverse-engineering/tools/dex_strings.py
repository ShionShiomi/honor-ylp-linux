import struct, sys

def utf8_from_dex_uleb(b, i):
    # uleb128 value (note: dex string_data_item length is uleb128 utf16_size)
    r=0; s=0
    while True:
        c=b[i]; i+=1; r |= (c & 0x7f) << s
        if not c & 0x80: break
        s += 7
    return r, i

def dex_strings(path):
    b=open(path,'rb').read()
    if b[:4] != b'dex\n': return []
    n=struct.unpack_from('<I', b, 0x38)[0]
    off=struct.unpack_from('<I', b, 0x3c)[0]
    out=[]
    for k in range(n):
        so=struct.unpack_from('<I', b, off+4*k)[0]
        _, j = utf8_from_dex_uleb(b, so)
        e=b.find(b'\x00', j)
        raw=b[j:e]
        try: s=raw.decode('utf-8','replace')
        except: s=raw.decode('latin1')
        out.append(s)
    return out

if __name__=='__main__':
    for p in sys.argv[1:]:
        for s in dex_strings(p):
            print(s.replace('\n','\\n'))
