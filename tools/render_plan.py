"""Windows Word export + the document skill's PNG renderer; no desktop LibreOffice used."""
from pathlib import Path
import importlib.util
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
skill=Path(r'C:\Users\26922\.codex\plugins\cache\openai-primary-runtime\documents\26.1015.12040\skills\documents\render_docx.py')
spec=importlib.util.spec_from_file_location('document_skill_renderer',skill)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def word_pdf(input_path,user_profile,convert_tmp_dir,stem,verbose=False):
    out=Path(convert_tmp_dir)/(stem+'.pdf')
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',
        str(ROOT/'tools/Export-WordPdf.ps1'),'-InputDocx',str(input_path),'-PdfPath',str(out)],
        capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode or not out.exists():
        raise RuntimeError('Native Word PDF export failed: '+result.stdout+result.stderr)
    return str(out),'Exported by a dedicated native Word instance on Windows'

module.convert_to_pdf=word_pdf
sys.argv=[str(skill),str(ROOT/'docs/中文兔子本地优先软件框架实施计划.docx'),
          '--output_dir',str(ROOT/'state/docx-render'),'--dpi','150']
module.main()
