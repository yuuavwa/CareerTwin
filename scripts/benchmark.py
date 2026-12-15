"""Synthetic local Store benchmark; never a target-server/HTTP/real-data claim."""
import argparse
import json
import platform
import resource
import statistics
import tempfile
import time
from careertwin.db import Store

parser=argparse.ArgumentParser()
parser.add_argument('--records',type=int,default=1000)
args=parser.parse_args()
with tempfile.TemporaryDirectory() as directory:
    store=Store(directory)
    for i in range(args.records):
        store.save(id=f'benchmark_{i}',kind='experience',title=f'演示季度记录 {i}',
                   body='Python FastAPI SQLite 中文全文检索与权限设计。'*12,
                   visibility='public',status='published',demo=True)
    results={}
    for name,fn in [('search',lambda:store.search('中文全文检索 Python')),('resume',store.resume)]:
        elapsed=[]
        for _ in range(30):
            begin=time.perf_counter();fn();elapsed.append((time.perf_counter()-begin)*1000)
        results[name]={'p50_ms':round(statistics.median(elapsed),2),'p95_ms':round(sorted(elapsed)[int(len(elapsed)*.95)-1],2)}
    results.update(kind='synthetic_local_store_only',records=args.records,python=platform.python_version(),
                   cpu_visible=__import__('os').cpu_count(),peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),
                   database_mib=round(store.path.stat().st_size/1024**2,2),limitations='No HTTP, no model, no real material, not a 2C4G machine')
    print(json.dumps(results,ensure_ascii=False,indent=2))
