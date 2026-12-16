$ErrorActionPreference = 'Stop'
$source = (Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*PCB*.docx' | Where-Object { !$_.Name.StartsWith('~') } | Select-Object -First 1).FullName
$proof = Join-Path $env:TEMP 'DeepPCB_Word_20261216'
New-Item -ItemType Directory -Path $proof -Force | Out-Null
$app = New-Object -ComObject Word.Application
try {
    $app.Visible = $false
    $app.DisplayAlerts = 0
    $doc = $app.Documents.Open($source,$false,$true,$false)
    $doc.Repaginate()
    $doc.ExportAsFixedFormat((Join-Path $proof 'proof.pdf'),17)
    Write-Output "$proof : $($doc.ComputeStatistics(2)) pages, $($doc.Tables.Count) tables, $($doc.InlineShapes.Count) images, $($doc.Footnotes.Count) notes"
} finally {
    if ($doc) { $doc.Close(0) }
    $app.Quit()
}
