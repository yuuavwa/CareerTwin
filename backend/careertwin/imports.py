import io
import json
import zipfile
import subprocess
import sys
from pathlib import PurePosixPath


def extract(filename, content, max_size=2*1024*1024):
    path = PurePosixPath(filename.replace('\\','/'))
    if path.name != filename or '..' in path.parts or filename.startswith('.'):
        raise ValueError('文件名不安全')
    if not content or len(content)>max_size:
        raise ValueError('文件为空或超过 2 MiB')
    suffix = path.suffix.lower()
    try:
        if suffix in ('.txt','.md'):
            text = content.decode('utf-8-sig')
        elif suffix == '.pdf':
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted or len(reader.pages)>60:
                raise ValueError('不接受加密 PDF 或超过 60 页的文档')
            text = '\n'.join(page.extract_text() or '' for page in reader.pages)
        elif suffix == '.docx':
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if sum(f.file_size for f in archive.infolist())>12*1024*1024:
                    raise ValueError('DOCX 解压大小超限')
            from docx import Document
            doc = Document(io.BytesIO(content))
            text = '\n'.join([p.text for p in doc.paragraphs]+[' | '.join(c.text for c in row.cells) for t in doc.tables for row in t.rows])
        else:
            raise ValueError('仅支持 TXT、Markdown、可提取文字的 PDF 和 DOCX，不做 OCR')
    except ImportError as exc:
        raise ValueError('解析依赖未安装，请安装 backend/requirements.txt') from exc
    except (ValueError, UnicodeError, zipfile.BadZipFile):
        raise ValueError('文件解析失败；请检查编码、文件格式及大小')
    except Exception as exc:
        raise ValueError('文件解析失败；请使用可提取文本的文档') from exc
    if not text.strip():
        raise ValueError('未提取到文本；不支持扫描件或 OCR')
    if len(text)>100000:
        raise ValueError('提取文本超过 100000 字符，请拆分文件')
    return text.strip()


def import_document(store, filename, content, settings):
    if len(content)>settings.max_upload: raise ValueError('文件超过大小限制')
    try:
        response=subprocess.run([sys.executable,'-m','careertwin.parse_worker',filename],input=content,capture_output=True,timeout=20,check=False)
        result=json.loads(response.stdout)
        if response.returncode or 'error' in result: raise ValueError('文件解析失败或资源超限')
        text=result['text']
    except (subprocess.TimeoutExpired,ValueError,KeyError) as exc:
        raise ValueError('文件解析失败或资源超限；请拆分文档或改用文本') from exc
    # Never assert generated structure as fact. Administrator edits structured records.
    return store.save(kind='source_document',title=filename,body=text,
                      data={'source_name':filename,'confirmed':False,'extraction':'文本已提取，需管理员建立结构化档案并审核'})


def publish_resume(store):
    archive = store.resume()
    # Cached complete snapshot; API revalidates current authorized source set before serving.
    return store.save(kind='resume',title='标准简历',body='完整已发布职业档案快照',data=archive,
                      visibility='public',status='published',demo=archive['demo'])
