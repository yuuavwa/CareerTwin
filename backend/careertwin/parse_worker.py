"""Isolated text extraction worker. No repository code is ever executed here."""
import json
import sys


def main():
    if sys.platform=='linux':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,384*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(12,12))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    from .imports import extract
    try:
        content=sys.stdin.buffer.read(2*1024*1024+1)
        text=extract(sys.argv[1],content)
        print(json.dumps({'text':text},ensure_ascii=False))
    except Exception:
        print(json.dumps({'error':'文件解析失败，请检查格式、编码、大小；扫描件不支持 OCR'}))
        raise SystemExit(1)


if __name__=='__main__':main()
