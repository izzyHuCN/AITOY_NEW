param([Parameter(Mandatory=$true)][string]$InputDocx,[Parameter(Mandatory=$true)][string]$PdfPath)
$ErrorActionPreference='Stop'
$word=$null;$document=$null;$owned=$false
try {
    $word=New-Object -ComObject Word.Application
    if ($word.Documents.Count -ne 0) { throw 'Word实例中已有文档，不接管该实例。' }
    $owned=$true
    $word.Visible=$false
    $word.DisplayAlerts=0
    $document=$word.Documents.Open($InputDocx,$false,$true,$false)
    $document.ExportAsFixedFormat($PdfPath,17)
} finally {
    [object]$noSave=0
    try {
        if ($document) { $document.Close([ref]$noSave); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($document) }
    } finally {
        if ($word -and $owned) { $word.Quit([ref]$noSave); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
    }
}
if (!(Test-Path -LiteralPath $PdfPath)) { throw 'Word PDF导出失败' }
